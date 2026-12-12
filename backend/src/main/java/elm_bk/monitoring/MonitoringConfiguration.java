package elm_bk.monitoring;

import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.function.ToDoubleFunction;

@Configuration
@Slf4j
public class MonitoringConfiguration {
    @Bean
    public AlertCondition tpsCondition() {
        return new AlertCondition() {
            public String metric() { return "TPS"; }

            public double value(ApiMetrics.Snapshot snapshot) { return snapshot.tps(); }

            @Override
            public double valueSince(ApiMetrics.Snapshot snapshot, int completedSeconds) {
                // 调度延迟时只检查尚未评估的完整秒，避免旧峰值反复触发告警。
                var history = snapshot.history();
                int start = Math.max(0, history.size() - completedSeconds);
                return history.subList(start, history.size()).stream().mapToLong(Long::longValue).max().orElse(0);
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
    AlertChannel loggingAlertChannel() {
        return alert -> log.warn("API告警 endpoint={} metric={} actual={} threshold={}",
                alert.endpoint(), alert.metric(), alert.actual(), alert.threshold());
    }

    private AlertCondition condition(String metric, ToDoubleFunction<ApiMetrics.Snapshot> measurement) {
        return new AlertCondition() {
            public String metric() { return metric; }
            public double value(ApiMetrics.Snapshot snapshot) { return measurement.applyAsDouble(snapshot); }
        };
    }
}
