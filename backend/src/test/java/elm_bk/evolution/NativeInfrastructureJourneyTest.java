package elm_bk.evolution;

import elm_bk.points.cache.PointsCache;
import elm_bk.points.messaging.PointsMessageBridge;
import elm_bk.points.messaging.PointsMessageConfiguration;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.service.PointsEventService;
import elm_bk.points.service.PointsQueryService;
import elm_bk.points.service.PointsService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties={
        "spring.datasource.url=${native.test.jdbc-url:jdbc:mysql://127.0.0.1:23306/eleme_infrastructure_test?allowPublicKeyRetrieval=true&useSSL=false&characterEncoding=UTF-8}",
        "spring.datasource.driver-class-name=com.mysql.cj.jdbc.Driver",
        "spring.datasource.username=${native.test.jdbc-user:eleme_native}",
        "spring.datasource.password=${NATIVE_DB_PASSWORD}",
        "spring.sql.init.mode=never",
        "app.integrations.redis.enabled=true",
        "spring.data.redis.host=${native.test.redis-host:127.0.0.1}",
        "spring.data.redis.port=${native.test.redis-port:26379}",
        "spring.data.redis.database=${native.test.redis-database:14}",
        "app.integrations.rabbitmq.enabled=true",
        "spring.rabbitmq.host=${native.test.rabbit-host:127.0.0.1}",
        "spring.rabbitmq.port=${native.test.rabbit-port:25679}",
        "spring.rabbitmq.username=${native.test.rabbit-user:eleme_native}",
        "spring.rabbitmq.password=${NATIVE_RABBIT_PASSWORD}",
        "spring.rabbitmq.virtual-host=${native.test.rabbit-vhost:eleme-native-test}",
        "app.points.worker.enabled=false",
        "app.monitoring.server.enabled=false"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
@EnabledIfEnvironmentVariable(named="ELEME_NATIVE_TESTS",matches="true")
class NativeInfrastructureJourneyTest {
    @Autowired JdbcTemplate jdbc;
    @Autowired PointsService points;
    @Autowired PointsQueryService queries;
    @Autowired PointsCache cache;
    @Autowired PointsEventService events;
    @Autowired PointsEventRepository outbox;
    @Autowired PointsMessageBridge bridge;
    @Autowired RabbitTemplate rabbit;
    @Autowired StringRedisTemplate redis;
    @Autowired MockMvc mvc;
    private long userId;

    @BeforeEach
    void createIsolatedAccount() throws Exception {
        try(var connection=jdbc.getDataSource().getConnection()) {
            assertEquals("eleme_infrastructure_test",connection.getCatalog());
        }
        String username="native_"+UUID.randomUUID().toString().replace("-","");
        jdbc.update("INSERT INTO users(username,password,activated,is_deleted) VALUES(?,'unused',1,0)",username);
        userId=jdbc.queryForObject("SELECT id FROM users WHERE username=?",Long.class,username);
    }

    private void await(BooleanSupplier condition) throws InterruptedException {
        long deadline=System.nanoTime()+Duration.ofSeconds(15).toNanos();
        while(!condition.getAsBoolean()) {
            if(System.nanoTime()>=deadline)fail("真实服务未在15秒内达到预期状态");
            TimeUnit.MILLISECONDS.sleep(50);
        }
    }

    private long event(long owner,String key) {
        events.enqueue(owner,"ACTIVITY",key,BigDecimal.ZERO);
        return jdbc.queryForObject("SELECT id FROM points_event WHERE event_key=?",Long.class,key);
    }

    @Test
    void confirmedRabbitPublicationIsConsumedAndDuplicateDeliveryCannotAwardTwice() throws Exception {
        long id=event(userId,"NATIVE_RABBIT:"+userId);
        assertTrue(bridge.publish(id));
        await(()->"DONE".equals(jdbc.queryForObject("SELECT status FROM points_event WHERE id=?",String.class,id)));
        assertEquals(5,points.snapshot(userId).available());
        assertTrue(bridge.publish(id));
        rabbit.execute(channel->{channel.queueDeclarePassive(PointsMessageConfiguration.QUEUE);return null;});
        await(()->rabbit.execute(channel->channel.queueDeclarePassive(PointsMessageConfiguration.QUEUE).getMessageCount())==0);
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_operation WHERE user_id=? AND kind='EARN'",Integer.class,userId));
    }

    @Test
    void malformedMessageIsRoutedToRealDeadLetterQueue() {
        String payload="malformed-"+UUID.randomUUID();
        rabbit.convertAndSend(PointsMessageConfiguration.EXCHANGE,"award",payload);
        assertEquals(payload,rabbit.receiveAndConvert("eleme.points.failed",15000));
    }

    @Test
    void failedConsumerTransactionRollsBackAndCanBeRetriedAfterRepair() throws Exception {
        long missingUser=userId+1000000L;
        long id=event(missingUser,"NATIVE_RETRY:"+userId);
        assertTrue(bridge.publish(id));
        assertEquals(Long.toString(id),rabbit.receiveAndConvert("eleme.points.failed",15000));
        assertEquals("PENDING",jdbc.queryForObject("SELECT status FROM points_event WHERE id=?",String.class,id));
        assertEquals(1,jdbc.queryForObject("SELECT attempts FROM points_event WHERE id=?",Integer.class,id));
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM points_account WHERE user_id=?",Integer.class,missingUser));
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(?,?,'unused',1,0)",missingUser,"native_repaired_"+userId);
        assertTrue(bridge.publish(id));
        await(()->"DONE".equals(jdbc.queryForObject("SELECT status FROM points_event WHERE id=?",String.class,id)));
        assertEquals(5,points.snapshot(missingUser).available());
    }

    @Test
    @WithMockUser(authorities="ADMIN")
    void realRedisCacheInvalidatesAfterPointWritesAndPolicyChanges() throws Exception {
        points.award(userId,100,30,"ACTIVITY","NATIVE_CACHE:"+userId,"原始积分");
        assertEquals(100,queries.snapshot(userId).available());
        String firstVersion=cache.version(userId);
        String key="points:account:"+userId+":"+firstVersion;
        assertNotNull(redis.opsForValue().get(key));
        Long ttl=redis.getExpire(key,TimeUnit.SECONDS);
        assertNotNull(ttl);assertTrue(ttl>0&&ttl<=30);
        points.award(userId,15,30,"ACTIVITY","NATIVE_CACHE_MORE:"+userId,"追加积分");
        assertNotEquals(firstVersion,cache.version(userId));
        assertEquals(115,queries.snapshot(userId).available());
        String beforePolicy=cache.version(userId);
        mvc.perform(put("/api/v1/admin/evolution/points-policy").contentType("application/json")
                .content("{\"pointsPerYuan\":10,\"maxDiscountRate\":0.5}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true));
        assertNotEquals(beforePolicy,cache.version(userId));
        assertEquals(10,queries.snapshot(userId).policy().pointsPerYuan());
    }
}
