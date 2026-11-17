package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.monitoring.MonitoringService;
import elm_bk.monitoring.MonitoringService.Rule;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsMallRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.PointsService;
import elm_bk.result.HttpResult;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.service.WalletService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.util.List;

@RestController
@RequestMapping("/api/v1/admin/evolution")
@PreAuthorize("hasAuthority('ADMIN')")
@RequiredArgsConstructor
public class EvolutionAdminController {
    private final PolicyRepository policies;
    private final WalletService wallets;
    private final PointsService points;
    private final PointsRepository rules;
    private final PointsMallRepository mall;
    private final PointsEventRepository events;
    private final MonitoringService monitoring;
    private final elm_bk.points.cache.PointsCache pointsCache;

    @GetMapping("/policies")
    public HttpResult<?> policies() { return HttpResult.success(new Policies(wallets.policy(), points.policy())); }

    @PutMapping("/wallet-policy")
    public HttpResult<?> walletPolicy(@Valid @RequestBody WalletPolicy policy) {
        policies.save("wallet", policy);
        return HttpResult.success(policy);
    }

    @PutMapping("/points-policy")
    public HttpResult<?> pointsPolicy(@Valid @RequestBody PointsPolicy policy) {
        policies.save("points", policy);
        pointsCache.evictPolicy();
        return HttpResult.success(policy);
    }

    @GetMapping("/points-rules")
    public HttpResult<?> rules() { return HttpResult.success(rules.rules()); }

    @PostMapping("/points-rules")
    public HttpResult<?> addRule(@Valid @RequestBody PointsRule rule) {
        validateDates(rule); rules.saveRule(null, rule); return HttpResult.success();
    }

    @PutMapping("/points-rules/{id}")
    public HttpResult<?> editRule(@PathVariable long id, @Valid @RequestBody PointsRule rule) {
        validateDates(rule); rules.saveRule(id, rule); return HttpResult.success();
    }

    @DeleteMapping("/points-rules/{id}")
    public HttpResult<?> deleteRule(@PathVariable long id) { rules.deleteRule(id); return HttpResult.success(); }

    @GetMapping("/products")
    public HttpResult<?> products() { return HttpResult.success(mall.products(true)); }

    @PostMapping("/products")
    public HttpResult<?> addProduct(@Valid @RequestBody PointsMallRepository.Product product) {
        mall.save(null, product); return HttpResult.success();
    }

    @PutMapping("/products/{id}")
    public HttpResult<?> editProduct(@PathVariable long id, @Valid @RequestBody PointsMallRepository.Product product) {
        mall.save(id, product); return HttpResult.success();
    }

    @DeleteMapping("/products/{id}")
    public HttpResult<?> deleteProduct(@PathVariable long id) { mall.delete(id); return HttpResult.success(); }

    @GetMapping("/events")
    public HttpResult<?> events() { return HttpResult.success(events.statuses()); }

    @PostMapping("/events/{id}/retry")
    public HttpResult<?> retry(@PathVariable long id) { events.retry(id); return HttpResult.success(); }

    @GetMapping("/monitoring")
    public HttpResult<?> monitoring() { return HttpResult.success(monitoring.dashboard()); }

    @PutMapping("/monitoring-rules")
    public HttpResult<?> monitorRules(@Valid @RequestBody RuleRequest request) {
        monitoring.configure(request.rules()); return HttpResult.success();
    }

    private void validateDates(PointsRule rule) {
        if (rule.startsAt() != null && rule.endsAt() != null && !rule.endsAt().isAfter(rule.startsAt())) {
            throw new APIException("规则结束时间必须晚于开始时间");
        }
    }

    public record Policies(WalletPolicy wallet, PointsPolicy points) {}
    public record RuleRequest(@jakarta.validation.constraints.NotNull @Size(max=100) List<@Valid Rule> rules) {}
}
