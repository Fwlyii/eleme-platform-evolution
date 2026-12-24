package elm_bk.points.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.exception.APIException;
import elm_bk.points.cache.PointsCache;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class PointsService {
    private final PointsRepository points;
    private final PolicyRepository policies;
    private final PointsCache cache;

    public List<PointsRule> enabledRules() {
        return points.rules().stream().filter(PointsRule::enabled).toList();
    }

    public PointsPolicy policy() {
        return cache.policy(() -> policies.get("points", PointsPolicy.class, PointsPolicy.defaults()));
    }

    @Transactional
    public Snapshot snapshot(long userId) {
        lockAndExpire(userId);
        var batches = points.batches(userId).stream().map(Batch::from).toList();
        long available = batches.stream().mapToLong(Batch::remaining).sum();
        LocalDateTime cutoff = LocalDateTime.now().plusDays(3);
        long expiring = batches.stream()
                .filter(batch -> !batch.expiresAt().isAfter(cutoff))
                .mapToLong(Batch::remaining).sum();
        var frozenBatches = points.frozen(userId).stream().map(FrozenBatch::from).toList();
        long frozen = frozenBatches.stream().mapToLong(FrozenBatch::amount).sum();
        return new Snapshot(available, expiring, batches, policy(), frozen, available + frozen, frozenBatches);
    }

    @Transactional
    public void award(long userId, int amount, int validityDays, String source, String reference, String description) {
        lockAndExpire(userId);
        if (points.operation(userId, "EARN", reference) != null) return;
        if (amount <= 0) return;
        points.add(userId, amount, LocalDateTime.now().plusDays(validityDays), source, reference);
        points.log(userId, "EARN", source, reference, amount, description);
        cache.evict(userId);
    }

    @Transactional
    public BigDecimal useForOrder(long userId, long orderId, int amount, BigDecimal payable) {
        var policy = policy();
        if (amount < 0 || amount % policy.pointsPerYuan() != 0) {
            throw new APIException("QUOTE_CHANGED", "抵扣积分必须是兑换比例的整数倍");
        }
        BigDecimal discount = BigDecimal.valueOf(amount)
                .divide(BigDecimal.valueOf(policy.pointsPerYuan()), 2, RoundingMode.DOWN);
        if (discount.compareTo(payable.multiply(policy.maxDiscountRate())) > 0) {
            throw new APIException("QUOTE_CHANGED", "超过本单积分抵扣上限");
        }
        if (amount > 0) consume(userId, amount, "ORDER:" + orderId, "订单支付积分抵扣");
        return discount;
    }

    @Transactional
    public void consume(long userId, int amount, String reference, String description) {
        if (amount <= 0) throw new APIException("使用积分必须大于0");
        lockAndExpire(userId);
        Integer previous = points.operation(userId, "SPEND", reference);
        if (previous != null) {
            if (previous != -amount) throw new APIException("同一请求编号的积分数量不一致");
            return;
        }
        var batches = points.batches(userId);
        if (batches.stream().mapToLong(PointsRepository.Batch::remaining).sum() < amount) throw new APIException("积分余额不足");
        int pending = amount;
        for (var batch : batches) {
            int consumed = Math.min(pending, batch.remaining());
            points.change(batch.id(), -consumed);
            points.allocate(userId, reference, batch.id(), consumed);
            pending -= consumed;
            if (pending == 0) break;
        }
        String source = reference.startsWith("ORDER:") ? "ORDER" : reference.startsWith("MALL:") ? "MALL" : null;
        points.log(userId, "SPEND", source, reference, -amount, description);
        cache.evict(userId);
    }

    @Transactional
    public void refundOrder(long userId, long orderId, int legacyPoints) {
        lockAndExpire(userId);
        String reference = "ORDER:" + orderId;
        if (points.operation(userId, "REFUND", reference) != null) return;
        var allocations = points.allocations(userId, reference);
        int restored = 0;
        for (var batch : allocations) {
            if (batch.expiresAt().isAfter(LocalDateTime.now())) {
                points.change(batch.id(), batch.remaining());
                restored += batch.remaining();
            }
        }
        if (allocations.isEmpty() && points.operation(userId, "SPEND", reference) == null && legacyPoints > 0) {
            points.add(userId, legacyPoints, LocalDateTime.now().plusDays(30), "LEGACY_REFUND", "REFUND:" + orderId);
            restored = legacyPoints;
        }
        points.log(userId, "REFUND", "ORDER", reference, restored, "订单退款；已过有效期的抵扣积分不恢复");
        cache.evict(userId);
    }

    @Transactional
    public void expire(long userId) {
        lockAndExpire(userId);
    }

    @Transactional
    public List<Operation> history(long userId, String kind, String source, int limit) {
        return history(userId, kind, source, null, limit);
    }

    @Transactional
    public List<Operation> history(long userId, String kind, String source, Long beforeId, int limit) {
        return historyPage(userId, kind, source, beforeId, limit).items();
    }

    @Transactional
    public OperationPage historyPage(long userId, String kind, String source, Long beforeId, int limit) {
        lockAndExpire(userId);
        int clamped = Math.min(100, Math.max(1, limit));
        String normalizedKind = kind == null || kind.isBlank() ? null : kind;
        String normalizedSource = source == null || source.isBlank() ? null : source;
        List<PointsRepository.Operation> rows = points.history(
                userId, normalizedKind, normalizedSource, beforeId, clamped + 1
        );
        boolean hasMore = rows.size() > clamped;
        var items = rows.stream().limit(clamped).map(Operation::from).toList();
        Long nextBeforeId = hasMore && !items.isEmpty() ? items.get(items.size() - 1).id() : null;
        return new OperationPage(items, hasMore, nextBeforeId);
    }

    private void lockAndExpire(long userId) {
        int legacy = points.ensureAndLock(userId);
        LocalDateTime now = LocalDateTime.now();
        boolean changed = legacy > 0;
        if (legacy > 0) {
            String key = "LEGACY:" + userId;
            points.add(userId, legacy, now.plusDays(30), "LEGACY", key);
            points.log(userId, "EARN", "LEGACY", key, legacy, "迁入原有积分，有效期30天");
        }
        for (var batch : points.batches(userId)) {
            if (!batch.expiresAt().isAfter(now)) {
                points.change(batch.id(), -batch.remaining());
                points.log(userId, "EXPIRE", batch.source(), "BATCH:" + batch.id(), -batch.remaining(), "积分到期作废");
                changed = true;
            }
        }
        for (var frozen : points.frozen(userId)) {
            if (!frozen.expiresAt().isAfter(now)) {
                points.deleteFrozen(frozen.id());
                points.log(userId, "EXPIRE", frozen.source(), "FROZEN:" + frozen.id(), -frozen.amount(), "冻结积分到期作废");
                changed = true;
            }
        }
        if (changed) cache.evict(userId);
    }

    @Transactional
    public void awardFrozen(long userId, int amount, int validityDays, String source,
                            String reference, String description) {
        lockAndExpire(userId);
        if (amount <= 0 || points.operation(userId, "EARN", reference) != null) return;
        points.freeze(userId, amount, LocalDateTime.now().plusDays(validityDays), source, reference);
        points.log(userId, "EARN", source, reference, amount, description + "（确认收货后解冻）");
        cache.evict(userId);
    }

    @Transactional
    public void settleReward(long userId, long orderId, boolean completed) {
        lockAndExpire(userId);
        String reference = "ORDER_REWARD:" + orderId;
        String kind = completed ? "UNFREEZE" : "REVOKE";
        if (points.operation(userId, kind, reference) != null) return;

        int amount = 0;
        for (var batch : points.frozen(userId)) {
            if (!batch.referenceKey().equals(reference)) continue;
            if (completed) {
                points.add(userId, batch.amount(), batch.expiresAt(), batch.source(), reference);
            }
            points.deleteFrozen(batch.id());
            amount += batch.amount();
        }
        if (amount == 0) return;
        points.log(userId, kind, "ORDER", reference, completed ? 0 : -amount,
                completed ? "确认收货，积分解冻" : "取消订单，撤销冻结奖励");
        cache.evict(userId);
    }

    public record Batch(long id, long userId, int remaining, LocalDateTime expiresAt, String source) {
        static Batch from(PointsRepository.Batch row) {
            return new Batch(row.id(), row.userId(), row.remaining(), row.expiresAt(), row.source());
        }
    }

    public record FrozenBatch(long id, int amount, String source, String referenceKey, LocalDateTime expiresAt) {
        static FrozenBatch from(PointsRepository.FrozenBatch row) {
            return new FrozenBatch(row.id(), row.amount(), row.source(), row.referenceKey(), row.expiresAt());
        }
    }

    public record Operation(long id, String kind, int pointsDelta, String description, LocalDateTime createdAt) {
        static Operation from(PointsRepository.Operation row) {
            return new Operation(row.id(), row.kind(), row.pointsDelta(), row.description(), row.createdAt());
        }
    }

    public record OperationPage(List<Operation> items, boolean hasMore, Long nextBeforeId) {}

    public record Snapshot(long available, long expiringSoon, List<Batch> batches, PointsPolicy policy,
                           long frozen, long total, List<FrozenBatch> frozenBatches) {
        public Snapshot(long available, long expiringSoon, List<Batch> batches, PointsPolicy policy) {
            this(available, expiringSoon, batches, policy, 0, available, List.of());
        }
    }
}
