package elm_bk.points.messaging;

import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.service.PointsEventService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
@Slf4j
@ConditionalOnProperty(name="app.integrations.rabbitmq.enabled",havingValue="true")
public class PointsMessageBridge {
    private final RabbitTemplate rabbit;
    private final PointsEventRepository events;
    private final PointsEventService processor;
    private volatile long retryAfter;

    public boolean publish(long id) {
        if(System.currentTimeMillis()<retryAfter)return false;
        try {
            rabbit.invoke(operations->{
                operations.convertAndSend(PointsMessageConfiguration.EXCHANGE,"award",Long.toString(id));
                operations.waitForConfirmsOrDie(3000);
                return true;
            });
            events.published(id);
            return true;
        }catch(RuntimeException exception){
            retryAfter=System.currentTimeMillis()+30000;
            log.warn("RabbitMQ不可用，积分事件降级至数据库消费者；30秒后重新连接");
            return false;
        }
    }

    @RabbitListener(queues=PointsMessageConfiguration.QUEUE)
    public void consume(String payload) {
        long id;
        try{id=Long.parseLong(payload);}catch(NumberFormatException exception){throw new AmqpRejectAndDontRequeueException("非法积分事件编号",exception);}
        try{processor.process(id);}
        catch(RuntimeException exception){
            events.failed(id,exception.getClass().getSimpleName()+": "+exception.getMessage());
            throw new AmqpRejectAndDontRequeueException("积分事件处理失败，将通过事件表重试",exception);
        }
    }
}
