package elm_bk.monitoring;

import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.function.ToDoubleFunction;

@Configuration
@Slf4j
public class MonitoringConfiguration {
    @Bean
    AlertCondition tpsCondition() {
        return condition("TPS", ApiMetrics.Snapshot::tps);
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
