package elm_bk.monitoring;

import elm_bk.evolution.PolicyRepository;
import elm_bk.exception.APIException;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import java.time.Instant;
import java.util.*;

@Service
@RequiredArgsConstructor
@Slf4j
public class MonitoringService {
    private final ApiMetrics metrics;
    private final List<AlertCondition> conditions;
    private final List<AlertChannel> channels;
    private final PolicyRepository policies;
    private volatile List<Rule> rules = List.of(new Rule("*", "TPS", 100, 60, true));
    private final Map<String, Long> lastSent = new HashMap<>();
    private Long lastEvaluation;
    private final Deque<Alert> alerts = new ArrayDeque<>();

    @EventListener(ApplicationReadyEvent.class)
    public void load() {
        try {
            var saved = policies.get("monitoring", Rule[].class, rules.toArray(Rule[]::new));
            rules = List.of(saved);
        } catch (org.springframework.dao.DataAccessException exception) {
            log.warn("监控使用默认规则，请检查007数据库迁移是否已执行");
        }
    }

    public List<Rule> rules() { return rules; }

    public synchronized void configure(List<Rule> next) {
        if (next.size() > 100) throw new APIException("告警规则不能超过100条");
        Set<String> keys = new HashSet<>();
        for (Rule rule : next) {
            if (conditions.stream().noneMatch(condition -> condition.metric().equals(rule.metric()))) {
                throw new APIException("不支持的告警指标");
            }
            if (!keys.add(rule.endpoint() + ":" + rule.metric())) throw new APIException("告警规则重复");
            if ("ERROR_RATE".equals(rule.metric()) && rule.threshold() > 1) throw new APIException("错误率阈值不能超过1");
        }
        policies.save("monitoring", next);
        rules = List.copyOf(next);
        lastSent.clear();
        lastEvaluation = metrics.sample().second();
    }

    @Scheduled(initialDelay=5000, fixedDelay=1000)
    public void evaluate() {
        // 外部通知可能阻塞，发送期间允许运营端更新规则。
        for (var alert : collectAlerts()) {
            for (var channel : channels) {
                try {
                    channel.send(alert);
                } catch (RuntimeException exception) {
                    log.error("API告警通道失败", exception);
                }
            }
        }
    }

    private synchronized List<Alert> collectAlerts() {
        List<Alert> pending = new ArrayList<>();
        var sample = metrics.sample();
        long now = sample.second();
        long elapsed = lastEvaluation == null ? 60 : now - lastEvaluation;
        if (elapsed <= 0) return List.of();
        lastEvaluation = now;
        int completedSeconds = (int) Math.min(60, elapsed);
        for (var snapshot : sample.snapshots()) {
            for (Rule rule : rules) {
                if (!rule.enabled() || !("*".equals(rule.endpoint()) || rule.endpoint().equals(snapshot.endpoint()))) continue;
                var condition = conditions.stream().filter(candidate -> candidate.metric().equals(rule.metric())).findFirst().orElse(null);
                if (condition == null) continue;
                double actual = condition.valueSince(snapshot, completedSeconds);
                if (actual <= rule.threshold()) continue;
                String key = snapshot.endpoint() + ":" + rule.metric();
                Long previous = lastSent.get(key);
                if (previous != null && now - previous < rule.cooldownSeconds()) continue;
                lastSent.put(key, now);
                var alert = new Alert(Instant.ofEpochSecond(now), snapshot.endpoint(), rule.metric(), actual, rule.threshold());
                synchronized (alerts) {
                    alerts.addFirst(alert);
                    while (alerts.size() > 200) alerts.removeLast();
                }
                pending.add(alert);
            }
        }
        return pending;
    }

    public Dashboard dashboard() {
        List<Alert> recent;
        synchronized (alerts) { recent = List.copyOf(alerts); }
        return new Dashboard(Instant.now(), metrics.snapshots(), recent, rules);
    }

    public record Rule(@NotBlank @Size(max=200) String endpoint, @NotBlank String metric,
                       @DecimalMin("0") @DecimalMax("1000000") double threshold,
                       @Min(1) @Max(86400) int cooldownSeconds, boolean enabled) {}
    public record Alert(Instant time, String endpoint, String metric, double actual, double threshold) {}
    public record Dashboard(Instant time, List<ApiMetrics.Snapshot> endpoints, List<Alert> alerts, List<Rule> rules) {}
}
