package elm_bk.monitoring;

import elm_bk.evolution.PolicyRepository;
import elm_bk.exception.APIException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.*;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicLong;

@Service
@Slf4j
public class MonitoringService {
    private static final int MAX_RULE_COUNT = 100;
    private static final java.util.regex.Pattern ENDPOINT = java.util.regex.Pattern.compile(
            "(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|OTHER) /api/[^\\s?#]+");
    private static final int MAX_RECENT_ALERTS = 200;

    private final ApiMetrics metrics;
    private final List<AlertCondition> conditions;
    private final List<AlertChannel> channels;
    private final PolicyRepository policies;
    private final Executor alertExecutor;

    private volatile List<Rule> rules = List.of(new Rule("*", "TPS", 100, 60, true));
    private final Map<String, Long> lastSent = new HashMap<>();
    private Long lastEvaluation;
    private final Deque<Alert> alerts = new ArrayDeque<>();
    private final AtomicLong dispatchedCount = new AtomicLong();
    private final AtomicLong failedCount = new AtomicLong();
    private final AtomicLong droppedCount = new AtomicLong();

    public MonitoringService(ApiMetrics metrics, List<AlertCondition> conditions,
                             List<AlertChannel> channels, PolicyRepository policies) {
        this(metrics, conditions, channels, policies, Runnable::run);
    }

    @Autowired
    public MonitoringService(ApiMetrics metrics, List<AlertCondition> conditions,
                             List<AlertChannel> channels, PolicyRepository policies,
                             @Qualifier("alertDispatchExecutor") Executor alertExecutor) {
        this.metrics = metrics;
        this.conditions = conditions;
        this.channels = channels;
        this.policies = policies;
        this.alertExecutor = alertExecutor;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void load() {
        try {
            var saved = policies.get("monitoring", Rule[].class, rules.toArray(Rule[]::new));
            rules = List.of(saved);
        } catch (org.springframework.dao.DataAccessException exception) {
            log.warn("监控使用默认规则，请检查007数据库迁移是否已执行");
        }
    }

    public List<Rule> rules() {
        return rules;
    }

    public synchronized void configure(List<Rule> next) {
        if (next.size() > MAX_RULE_COUNT) {
            throw new APIException("告警规则不能超过100条");
        }
        Set<String> keys = new HashSet<>();
        for (Rule rule : next) {
            if (rule.endpoint() == null || (!"*".equals(rule.endpoint())
                    && !ENDPOINT.matcher(rule.endpoint()).matches())) {
                throw new APIException("接口应填写 * 或请求方法和路由模板，如 GET /api/orders/detail，请勿填写查询参数");
            }
            if (conditions.stream().noneMatch(condition -> condition.metric().equals(rule.metric()))) {
                throw new APIException("不支持的告警指标");
            }
            if (!keys.add(rule.endpoint() + ":" + rule.metric())) {
                throw new APIException("告警规则重复");
            }
            if ("ERROR_RATE".equals(rule.metric()) && rule.threshold() > 1) {
                throw new APIException("错误率阈值不能超过1");
            }
        }
        policies.save("monitoring", next);
        rules = List.copyOf(next);
        lastSent.clear();
        lastEvaluation = metrics.sample().second();
    }

    @Scheduled(initialDelay = 5000, fixedDelay = 1000)
    public void evaluate() {
        for (var alert : collectAlerts()) {
            for (var channel : channels) {
                dispatch(alert, channel);
            }
        }
    }

    private void dispatch(Alert alert, AlertChannel channel) {
        try {
            alertExecutor.execute(() -> {
                try {
                    channel.send(alert);
                    dispatchedCount.incrementAndGet();
                } catch (RuntimeException exception) {
                    failedCount.incrementAndGet();
                    log.error("API告警通道失败 channel={}", channel.getClass().getSimpleName(), exception);
                }
            });
        } catch (RejectedExecutionException exception) {
            droppedCount.incrementAndGet();
            log.warn("API告警队列已满，丢弃通知 endpoint={} metric={} channel={}",
                    alert.endpoint(), alert.metric(), channel.getClass().getSimpleName());
        }
    }

    private synchronized List<Alert> collectAlerts() {
        List<Alert> pending = new ArrayList<>();
        var sample = metrics.sample();
        long now = sample.second();
        long elapsed = lastEvaluation == null ? 60 : now - lastEvaluation;
        if (elapsed <= 0) {
            return List.of();
        }
        lastEvaluation = now;
        int completedSeconds = (int) Math.min(60, elapsed);
        var activeRules = rules.stream().filter(Rule::enabled).toList();
        Set<String> explicit = new HashSet<>();
        for (Rule rule : activeRules) {
            if (!"*".equals(rule.endpoint())) explicit.add(rule.endpoint() + ":" + rule.metric());
        }
        for (var snapshot : sample.snapshots()) {
            for (Rule rule : activeRules) {
                String key = snapshot.endpoint() + ":" + rule.metric();
                if ("*".equals(rule.endpoint())) {
                    if (explicit.contains(key)) continue;
                } else if (!rule.endpoint().equals(snapshot.endpoint())) {
                    continue;
                }
                var condition = conditions.stream()
                        .filter(candidate -> candidate.metric().equals(rule.metric()))
                        .findFirst()
                        .orElse(null);
                if (condition == null) {
                    continue;
                }
                double actual = condition.valueSince(snapshot, completedSeconds);
                if (actual <= rule.threshold()) {
                    continue;
                }
                Long previous = lastSent.get(key);
                if (previous != null && now - previous < rule.cooldownSeconds()) {
                    continue;
                }
                lastSent.put(key, now);
                var alert = new Alert(Instant.ofEpochSecond(now), snapshot.endpoint(),
                        rule.metric(), actual, rule.threshold());
                synchronized (alerts) {
                    alerts.addFirst(alert);
                    while (alerts.size() > MAX_RECENT_ALERTS) {
                        alerts.removeLast();
                    }
                }
                pending.add(alert);
            }
        }
        return pending;
    }

    public DeliveryStats deliveryStats() {
        return new DeliveryStats(dispatchedCount.get(), failedCount.get(), droppedCount.get());
    }

    public Dashboard dashboard() {
        List<Alert> recent;
        synchronized (alerts) {
            recent = List.copyOf(alerts);
        }
        return new Dashboard(Instant.now(), metrics.snapshots(), recent, rules);
    }

    public record DeliveryStats(long dispatched, long failed, long dropped) {}

    public record Rule(String endpoint, String metric, double threshold, int cooldownSeconds, boolean enabled) {
        // 新保存及从数据库加载的规则使用同一规范，路由本身保留大小写。
        public Rule {
            if (endpoint != null) {
                String[] parts = endpoint.strip().split("\\s+", 2);
                endpoint = parts.length == 2
                        ? parts[0].toUpperCase(Locale.ROOT) + " " + parts[1]
                        : parts[0];
            }
        }
    }

    public record Alert(Instant time, String endpoint, String metric, double actual, double threshold) {}

    public record Dashboard(Instant time, List<ApiMetrics.Snapshot> endpoints, List<Alert> alerts, List<Rule> rules) {}
}
