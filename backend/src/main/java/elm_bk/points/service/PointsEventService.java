package elm_bk.points.service;

import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class PointsEventService {
    private final PointsEventRepository events;
    private final PointsRepository rules;
    private final PointsService points;
    private final elm_bk.loyalty.service.MarketingService marketing;
    private final elm_bk.loyalty.service.MembershipService memberships;

    @Transactional
    public void enqueue(long userId, String source, String key, BigDecimal amount) {
        events.enqueue(userId, source, key, amount);
    }

    @Transactional
    public void process(long id) {
        var event = events.lock(id);
        if (!"PENDING".equals(event.status())) return;
        if(java.util.Set.of("LIKE","COLLECT","REPAY").contains(event.source())) {
            memberships.behavior(event.userId(),event.source(),event.eventKey());events.done(id);return;
        }
        Long orderId=event.eventKey().matches("ORDER_REWARD:[0-9]+")?Long.valueOf(event.eventKey().substring("ORDER_REWARD:".length())):null;
        var order=orderId==null?null:events.order(orderId);
        if(order!=null&&java.util.Set.of("REFUNDED","CANCELLED").contains(String.valueOf(order.get("payment_status")))){events.done(id);return;}
        LocalDateTime now = event.createdAt();
        rules.rules().stream().filter(rule -> rule.enabled() && rule.source().equals(event.source()))
                .filter(rule -> rule.startsAt() == null || !now.isBefore(rule.startsAt()))
                .filter(rule -> rule.endsAt() == null || now.isBefore(rule.endsAt()))
                .filter(rule -> event.amount().compareTo(rule.minimumAmount()) >= 0)
                .findFirst().ifPresent(rule -> {
                    int reward="ORDER".equals(event.source())?marketing.orderPoints(event.userId(),event.amount(),rule.pointsPerYuan(),rule.fixedPoints(),orderId,now):rule.calculate(event.amount());
                    boolean frozen=order!=null&&((Number)order.get("order_state")).intValue()!=7;
                    if(frozen)points.awardFrozen(event.userId(),reward,rule.validityDays(),event.source(),event.eventKey(),rule.name());
                    else points.award(event.userId(),reward,rule.validityDays(),event.source(),event.eventKey(),rule.name());
                });
        events.done(id);
    }
}
