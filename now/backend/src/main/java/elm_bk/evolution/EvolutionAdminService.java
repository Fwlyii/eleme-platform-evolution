package elm_bk.evolution;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.exception.APIException;
import elm_bk.points.cache.PointsCache;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsMallRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.wallet.domain.WalletPolicy;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
@RequiredArgsConstructor
public class EvolutionAdminService {
    private final PolicyRepository policies;
    private final PointsRepository rules;
    private final PointsMallRepository mall;
    private final PointsEventRepository events;
    private final PointsCache cache;

    public void saveWalletPolicy(WalletPolicy policy) {
        if (policy.rechargeThreshold().scale() > 2 || policy.memberCreditLimit().scale() > 2) {
            throw new APIException("钱包门槛与授信额度最多支持两位小数");
        }
        if (policy.rewardRate().scale() > 4 || policy.withdrawalFeeRate().scale() > 4
                || policy.dailyInterestRate().scale() > 6) {
            throw new APIException("钱包比例与利率超出允许精度范围");
        }
        policies.save("wallet", policy);
    }

    @Transactional
    public void savePointsPolicy(PointsPolicy policy) {
        policies.save("points", policy);
        cache.evictPolicy();
    }

    public List<PointsRule> rules() {
        return rules.rules();
    }

    public void saveRule(Long id, PointsRule rule) {
        // 评价、签到没有支付金额，正数门槛会让这两种规则永远无法命中。
        if (!"ORDER".equals(rule.source()) && rule.minimumAmount().signum() != 0) {
            throw new APIException("PARAM_VERIFIED_FAILED", "评价和签到的最低实付必须为 0 元");
        }
        // 与 points_rule 中的 DECIMAL 精度一致。允许不改变数值的末尾零。
        if (rule.pointsPerYuan().stripTrailingZeros().scale() > 4) {
            throw new APIException("PARAM_VERIFIED_FAILED", "每元积分最多保留四位小数");
        }
        if (rule.minimumAmount().stripTrailingZeros().scale() > 2) {
            throw new APIException("PARAM_VERIFIED_FAILED", "最低实付最多保留两位小数");
        }
        if (rule.startsAt() != null && rule.endsAt() != null && !rule.endsAt().isAfter(rule.startsAt())) {
            throw new APIException("规则结束时间必须晚于开始时间");
        }
        rules.saveRule(id, rule);
    }

    public void deleteRule(long id) {
        rules.deleteRule(id);
    }

    @Transactional
    public void saveProduct(Long id, ProductRequest request) {
        if (id != null) {
            // 锁定商品后检查编辑时的原值，避免旧表单覆盖期间的兑换、改价或下架。
            var current = mall.lock(id);
            var original = request.original();
            if (original == null || !original.matches(current)) {
                throw new APIException("PRODUCT_CHANGED", "商品信息或库存已变化，请刷新后重新编辑");
            }
        }
        mall.save(id, new PointsMallRepository.Product(id, request.name(), request.pointsCost(),
                request.stock(), request.enabled()));
    }

    public void deleteProduct(long id) {
        mall.delete(id);
    }

    public List<EventView> statuses() {
        return events.statuses().stream().map(EventView::from).toList();
    }

    public EventPage eventPage(String status, Long beforeId, int limit) {
        String filter = status == null || status.isBlank() ? null : status.trim();
        if (filter != null && !List.of("FAILED", "PENDING", "DONE").contains(filter)) {
            throw new APIException("PARAM_VERIFIED_FAILED", "积分事件状态无效");
        }
        if (beforeId != null && beforeId <= 0) {
            throw new APIException("PARAM_VERIFIED_FAILED", "事件游标必须为正数");
        }
        int size = Math.min(100, Math.max(1, limit));
        var rows = events.statuses(filter, beforeId, size + 1);
        boolean hasMore = rows.size() > size;
        var items = rows.stream().limit(size).map(EventView::from).toList();
        return new EventPage(items, hasMore, hasMore ? items.get(size - 1).id() : null);
    }

    public void retry(long id) {
        if (!events.retry(id)) {
            throw new APIException("事件不存在或不处于失败状态");
        }
    }

    public record ProductRequest(Long id, @NotBlank @Size(max = 100) String name,
                                 @JsonDeserialize(using = ExactIntegerDeserializer.class)
                                 @NotNull @Min(1) @Max(1000000) Integer pointsCost,
                                 @JsonDeserialize(using = ExactIntegerDeserializer.class)
                                 @NotNull @Min(0) @Max(1000000) Integer stock,
                                 @NotNull Boolean enabled,
                                 @Valid ProductState original) {}

    public record ProductState(@NotBlank @Size(max = 100) String name,
                               @JsonDeserialize(using = ExactIntegerDeserializer.class) @NotNull Integer pointsCost,
                               @JsonDeserialize(using = ExactIntegerDeserializer.class) @NotNull Integer stock,
                               @NotNull Boolean enabled) {
        boolean matches(PointsMallRepository.Product row) {
            return name.equals(row.name()) && pointsCost == row.pointsCost()
                    && stock == row.stock() && enabled == row.enabled();
        }
    }

    public record EventPage(List<EventView> items, boolean hasMore, Long nextBeforeId) {}

    public record EventView(long id, String eventKey, String status, int attempts, String lastError) {
        static EventView from(PointsEventRepository.EventStatus row) {
            return new EventView(row.id(), row.eventKey(), row.status(), row.attempts(), row.lastError());
        }
    }
}
