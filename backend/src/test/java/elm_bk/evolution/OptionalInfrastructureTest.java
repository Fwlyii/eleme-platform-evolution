package elm_bk.evolution;

import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.monitoring.*;
import elm_bk.points.cache.PointsCache;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.messaging.PointsMessageBridge;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.*;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.core.RabbitOperations;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class OptionalInfrastructureTest {
    @Test
    void redisOutageFallsBackToAuthoritativeDatabase() {
        var redis=mock(StringRedisTemplate.class);
        when(redis.opsForValue()).thenThrow(new IllegalStateException("offline"));
        var cache=new PointsCache(redis,new ObjectMapper().findAndRegisterModules());
        ReflectionTestUtils.setField(cache,"enabled",true);
        var points=mock(PointsService.class);
        var snapshot=new PointsService.Snapshot(100,0,List.of(),PointsPolicy.defaults());
        when(points.snapshot(1)).thenReturn(snapshot);
        assertSame(snapshot,new PointsQueryService(points,cache).snapshot(1));
        assertEquals(PointsPolicy.defaults(),cache.policy(PointsPolicy::defaults));
        assertDoesNotThrow(()->cache.evict(1));
    }

    @Test
    @SuppressWarnings("unchecked")
    void cacheHitAvoidsDatabaseAndWritesInvalidateOnlyAfterCommit() throws Exception {
        var redis=mock(StringRedisTemplate.class);
        ValueOperations<String,String> values=mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        var json=new ObjectMapper().findAndRegisterModules();
        var cache=new PointsCache(redis,json);ReflectionTestUtils.setField(cache,"enabled",true);
        var points=mock(PointsService.class);
        var snapshot=new PointsService.Snapshot(100,0,List.of(),PointsPolicy.defaults());
        when(values.get("points:account:1:0:0")).thenReturn(json.writeValueAsString(snapshot));
        assertEquals(100,new PointsQueryService(points,cache).snapshot(1).available());
        verifyNoInteractions(points);
        TransactionSynchronizationManager.initSynchronization();
        try {
            cache.evict(1);cache.evictPolicy();
            verify(values,never()).increment(anyString());
            for(var synchronization:TransactionSynchronizationManager.getSynchronizations())synchronization.afterCommit();
            verify(values).increment("points:version:1");verify(values).increment("points:policy:version");
        }finally{TransactionSynchronizationManager.clearSynchronization();}
    }

    @Test
    @SuppressWarnings("unchecked")
    void staleReadCannotRefillCacheAfterAnotherWriteChangesGeneration() {
        var redis=mock(StringRedisTemplate.class);
        ValueOperations<String,String> values=mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(values);
        when(values.get("points:version:1")).thenReturn("2");
        var cache=new PointsCache(redis,new ObjectMapper().findAndRegisterModules());ReflectionTestUtils.setField(cache,"enabled",true);
        cache.put(1,"1:0",new PointsService.Snapshot(50,0,List.of(),PointsPolicy.defaults()));
        verify(values,never()).set(anyString(),anyString(),any(Duration.class));
    }

    @Test
    @SuppressWarnings("unchecked")
    void cachedAccountNeverOutlivesItsNearestExpiry() {
        var redis=mock(StringRedisTemplate.class);
        ValueOperations<String,String> values=mock(ValueOperations.class);when(redis.opsForValue()).thenReturn(values);
        var cache=new PointsCache(redis,new ObjectMapper().findAndRegisterModules());ReflectionTestUtils.setField(cache,"enabled",true);
        var batch=new PointsRepository.Batch(1,1,50,java.time.LocalDateTime.now().plusSeconds(5),"ACTIVITY");
        cache.put(1,"0:0",new PointsService.Snapshot(50,50,List.of(batch),PointsPolicy.defaults()));
        var duration=ArgumentCaptor.forClass(Duration.class);
        verify(values).set(eq("points:account:1:0:0"),anyString(),duration.capture());
        assertTrue(duration.getValue().getSeconds()>0&&duration.getValue().getSeconds()<=5);
    }

    @Test
    void rabbitPublisherWaitsForConfirmationBeforeDeferringOutbox() {
        var rabbit=mock(RabbitTemplate.class);var events=mock(PointsEventRepository.class);
        when(rabbit.invoke(any())).thenAnswer(invocation->{RabbitOperations.OperationsCallback<?> callback=invocation.getArgument(0);return callback.doInRabbit(rabbit);});
        var bridge=new PointsMessageBridge(rabbit,events,mock(PointsEventService.class));
        assertTrue(bridge.publish(42));
        var order=inOrder(rabbit,events);
        order.verify(rabbit).convertAndSend("eleme.points.events","award","42");
        order.verify(rabbit).waitForConfirmsOrDie(3000);order.verify(events).published(42);
    }

    @Test
    @SuppressWarnings("unchecked")
    void brokerFailureOpensCircuitAndSchedulerProcessesDatabaseEvent() {
        var rabbit=mock(RabbitTemplate.class);var events=mock(PointsEventRepository.class);var processor=mock(PointsEventService.class);
        when(rabbit.invoke(any())).thenThrow(new IllegalStateException("broker down"));
        var bridge=new PointsMessageBridge(rabbit,events,processor);
        assertFalse(bridge.publish(7));assertFalse(bridge.publish(7));verify(rabbit,times(1)).invoke(any());
        ObjectProvider<PointsMessageBridge> provider=mock(ObjectProvider.class);when(provider.getIfAvailable()).thenReturn(bridge);
        when(events.nextId()).thenReturn(7L,null);
        new PointsScheduler(events,mock(PointsRepository.class),processor,mock(PointsService.class),provider).consume();
        verify(processor).process(7);verify(events,never()).published(anyLong());
    }

    @Test
    void consumerRejectsMalformedMessageAndRecordsBusinessFailureForOutboxRetry() {
        var events=mock(PointsEventRepository.class);var processor=mock(PointsEventService.class);
        var bridge=new PointsMessageBridge(mock(RabbitTemplate.class),events,processor);
        assertThrows(AmqpRejectAndDontRequeueException.class,()->bridge.consume("not-an-id"));
        verifyNoInteractions(processor);
        doThrow(new IllegalStateException("temporary database failure")).when(processor).process(8);
        assertThrows(AmqpRejectAndDontRequeueException.class,()->bridge.consume("8"));
        verify(events).failed(eq(8L),contains("temporary database failure"));
    }

    @Test
    void emailChannelUsesConfiguredRecipientsAndCanBeDisabled() {
        var policies=mock(PolicyRepository.class);var mail=mock(JavaMailSender.class);
        var channel=new EmailAlertChannel(mail,policies);
        var enabled=new EmailAlertPolicy(true,List.of("operator@eleme.test"),"monitor@eleme.test");
        when(policies.get(eq("monitoring-email"),eq(EmailAlertPolicy.class),any())).thenReturn(enabled);
        var alert=new MonitoringService.Alert(Instant.now(),"GET /api/test","TPS",101,100);
        channel.send(alert);
        var message=ArgumentCaptor.forClass(SimpleMailMessage.class);verify(mail).send(message.capture());
        assertArrayEquals(new String[]{"operator@eleme.test"},message.getValue().getTo());
        assertTrue(message.getValue().getText().contains("101"));
        when(policies.get(eq("monitoring-email"),eq(EmailAlertPolicy.class),any())).thenReturn(new EmailAlertPolicy(false,enabled.recipients(),enabled.from()));
        channel.send(alert);verifyNoMoreInteractions(mail);
    }
}
