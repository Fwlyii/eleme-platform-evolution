package elm_bk.points.messaging;

import org.springframework.amqp.core.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@ConditionalOnProperty(name="app.integrations.rabbitmq.enabled",havingValue="true")
public class PointsMessageConfiguration {
    public static final String EXCHANGE="eleme.points.events";
    public static final String QUEUE="eleme.points.awards";

    @Bean
    Declarables pointsTopology() {
        var exchange=new DirectExchange(EXCHANGE,true,false);
        var deadExchange=new DirectExchange("eleme.points.dead",true,false);
        var queue=QueueBuilder.durable(QUEUE).deadLetterExchange(deadExchange.getName()).deadLetterRoutingKey("failed").build();
        var deadQueue=new Queue("eleme.points.failed",true);
        return new Declarables(exchange,deadExchange,queue,deadQueue,
                BindingBuilder.bind(queue).to(exchange).with("award"),BindingBuilder.bind(deadQueue).to(deadExchange).with("failed"));
    }
}
