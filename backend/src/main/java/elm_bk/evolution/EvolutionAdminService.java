package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.points.cache.PointsCache;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsMallRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.wallet.domain.WalletPolicy;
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
        if (rule.startsAt() != null && rule.endsAt() != null && !rule.endsAt().isAfter(rule.startsAt())) {
            throw new APIException("规则结束时间必须晚于开始时间");
        }
        rules.saveRule(id, rule);
    }

    public void deleteRule(long id) {
        rules.deleteRule(id);
    }

    public void saveProduct(Long id, ProductRequest request) {
        mall.save(id, new PointsMallRepository.Product(id, request.name(), request.pointsCost(),
                request.stock(), request.enabled()));
    }

    public void deleteProduct(long id) {
        mall.delete(id);
    }

    public List<EventView> statuses() {
        return events.statuses().stream().map(row -> new EventView(row.id(), row.eventKey(),
                row.status(), row.attempts(), row.lastError())).toList();
    }

    public void retry(long id) {
        if (!events.retry(id)) {
            throw new APIException("事件不存在或不处于失败状态");
        }
    }

    public record ProductRequest(Long id, @NotBlank @Size(max = 100) String name,
                                 @Min(1) @Max(1000000) int pointsCost,
                                 @Min(0) @Max(1000000) int stock, boolean enabled) {}

    public record EventView(long id, String eventKey, String status, int attempts, String lastError) {}
}
