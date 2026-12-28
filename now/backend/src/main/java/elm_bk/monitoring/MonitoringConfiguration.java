package elm_bk.monitoring;

import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.ToDoubleFunction;

@Configuration
@Slf4j
public class MonitoringConfiguration {
    @Bean(name = "alertDispatchExecutor", destroyMethod = "shutdownNow")
    public ExecutorService alertDispatchExecutor() {
        AtomicInteger sequence = new AtomicInteger(1);
        return new ThreadPoolExecutor(
                2,
                4,
                60L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(256),
                runnable -> {
                    Thread thread = new Thread(runnable, "api-alert-dispatch-" + sequence.getAndIncrement());
                    thread.setDaemon(true);
                    return thread;
                },
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Bean
    public AlertCondition tpsCondition() {
        return new AlertCondition() {
            @Override
            public String metric() {
                return "TPS";
            }

            @Override
            public double value(ApiMetrics.Snapshot snapshot) {
                return snapshot.tps();
            }

            @Override
            public double valueSince(ApiMetrics.Snapshot snapshot, int completedSeconds) {
                var history = snapshot.history();
                int start = Math.max(0, history.size() - completedSeconds);
                return history.subList(start, history.size()).stream()
                        .mapToLong(Long::longValue)
                        .max()
                        .orElse(0);
            }
        };
    }

    @Bean
    AlertCondition errorRateCondition() {
        return condition("ERROR_RATE", ApiMetrics.Snapshot::errorRate);
    }

    @Bean
    AlertCondition latencyCondition() {
        return condition("LATENCY_MS", ApiMetrics.Snapshot::averageLatencyMs);
    }

    @Bean
    public AlertCondition maxLatencyCondition() {
        return condition("MAX_LATENCY_MS", ApiMetrics.Snapshot::maxLatencyMs);
    }

    @Bean
    AlertChannel loggingAlertChannel() {
        return alert -> log.warn("API告警 endpoint={} metric={} actual={} threshold={}",
                alert.endpoint(), alert.metric(), alert.actual(), alert.threshold());
    }

    private AlertCondition condition(String metric, ToDoubleFunction<ApiMetrics.Snapshot> measurement) {
        return new AlertCondition() {
            @Override
            public String metric() {
                return metric;
            }

            @Override
            public double value(ApiMetrics.Snapshot snapshot) {
                return measurement.applyAsDouble(snapshot);
            }
        };
    }
}
