package elm_bk.points.service;

import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.time.LocalDateTime;

@Component
@RequiredArgsConstructor
@Slf4j
@ConditionalOnProperty(name="app.points.worker.enabled", havingValue="true", matchIfMissing=true)
public class PointsScheduler {
    private final PointsEventRepository events;
    private final PointsRepository repository;
    private final PointsEventService processor;
    private final PointsService points;
    private final org.springframework.beans.factory.ObjectProvider<elm_bk.points.messaging.PointsMessageBridge> messaging;

    @Scheduled(initialDelay=5000, fixedDelay=1000)
    public void consume() {
        for (int count = 0; count < 50; count++) {
            Long id = events.nextId();
            if (id == null) return;
            try {
                var bridge=messaging.getIfAvailable();
                if(bridge!=null&&bridge.publish(id))continue;
                processor.process(id);
            } catch (Exception exception) {
                events.failed(id, exception.getClass().getSimpleName() + ": " + exception.getMessage());
                log.warn("积分事件处理失败 id={}", id, exception);
            }
        }
    }

    @Scheduled(initialDelay=10000, fixedDelay=60000)
    public void expire() {
        for (Long userId : repository.expiredUsers(LocalDateTime.now())) points.expire(userId);
    }
}
