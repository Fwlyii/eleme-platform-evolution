package elm_bk.points.service;

import elm_bk.constant.OrderStatus;
import elm_bk.loyalty.service.MarketingService;
import elm_bk.loyalty.service.MembershipService;
import elm_bk.points.domain.PointsReward;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Objects;
import java.util.Set;

@Service
@RequiredArgsConstructor
public class PointsEventService {
    private static final String STATUS_PENDING = "PENDING";
    private static final String ORDER_REWARD_PREFIX = "ORDER_REWARD:";
    private static final Set<String> BEHAVIOR_SOURCES = Set.of("LIKE", "COLLECT", "REPAY");
    private static final Set<String> NON_REWARDABLE_PAYMENT_STATUSES = Set.of("REFUNDED", "CANCELLED");

    private final PointsEventRepository events;
    private final PointsRepository rules;
    private final PointsService points;
    private final MarketingService marketing;
    private final MembershipService memberships;

    @Transactional
    public void enqueue(long userId, String source, String key, BigDecimal amount) {
        if (events.exists(key)) return;
        PointsReward reward = calculateReward(userId, source, key, amount, LocalDateTime.now());
        events.enqueue(userId, source, key, amount, reward);
    }

    @Transactional
    public void process(long id) {
        var event = events.lock(id);
        if (!STATUS_PENDING.equals(event.status())) {
            return;
        }
        Long orderId = parseRewardOrderId(event.eventKey());
        var order = orderId == null ? null : events.order(orderId);
        if (order != null && NON_REWARDABLE_PAYMENT_STATUSES.contains(String.valueOf(order.get("payment_status")))) {
            events.done(id);
            return;
        }
        // 只有升级前已入队的事件缺少快照。零奖励也是确定的结果。
        PointsReward reward = event.reward() != null ? event.reward()
                : calculateReward(event.userId(), event.source(), event.eventKey(), event.amount(), event.createdAt());
        if (BEHAVIOR_SOURCES.contains(event.source())) {
            memberships.behavior(event.userId(), event.source(), event.eventKey(), reward);
        } else if (reward.points() > 0) {
            boolean frozen = order != null && !Objects.equals(
                    ((Number) order.get("order_state")).intValue(), OrderStatus.COMPLETED.getCode());
            if (frozen) {
                points.awardFrozen(event.userId(), reward.points(), reward.validityDays(),
                        event.source(), event.eventKey(), reward.description());
            } else {
                points.award(event.userId(), reward.points(), reward.validityDays(),
                        event.source(), event.eventKey(), reward.description());
            }
        }
        events.done(id);
    }

    private PointsReward calculateReward(long userId, String source, String key, BigDecimal amount,
                                         LocalDateTime occurredAt) {
        if (BEHAVIOR_SOURCES.contains(source)) {
            return memberships.behaviorReward(userId, source);
        }
        return rules.rules().stream()
                .filter(rule -> rule.enabled() && rule.source().equals(source))
                .filter(rule -> rule.startsAt() == null || !occurredAt.isBefore(rule.startsAt()))
                .filter(rule -> rule.endsAt() == null || occurredAt.isBefore(rule.endsAt()))
                .filter(rule -> amount.compareTo(rule.minimumAmount()) >= 0)
                .findFirst()
                .map(rule -> {
                    int points = "ORDER".equals(source)
                            ? marketing.orderPoints(userId, amount, rule.pointsPerYuan(),
                                    rule.fixedPoints(), parseRewardOrderId(key), occurredAt)
                            : rule.calculate(amount);
                    return new PointsReward(points, rule.validityDays(), rule.name());
                })
                .orElse(PointsReward.NONE);
    }

    private Long parseRewardOrderId(String eventKey) {
        if (eventKey != null && eventKey.matches("ORDER_REWARD:[0-9]+")) {
            return Long.valueOf(eventKey.substring(ORDER_REWARD_PREFIX.length()));
        }
        return null;
    }
}
