package elm_bk.evolution;

import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import elm_bk.monitoring.MonitoringService;
import elm_bk.monitoring.MonitoringService.Rule;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import elm_bk.result.HttpResult;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.service.WalletService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/admin/evolution")
@PreAuthorize("hasAuthority('ADMIN')")
@RequiredArgsConstructor
public class EvolutionAdminController {
    private final EvolutionAdminService admin;
    private final PointsMallService mall;
    private final WalletService wallets;
    private final PointsService points;
    private final MonitoringService monitoring;

    @GetMapping("/policies")
    public HttpResult<Policies> policies() {
        return HttpResult.success(new Policies(wallets.policy(), points.policy()));
    }

    @PutMapping("/wallet-policy")
    public HttpResult<WalletPolicy> walletPolicy(@Valid @RequestBody WalletPolicy policy) {
        admin.saveWalletPolicy(policy);
        return HttpResult.success(policy);
    }

    @PutMapping("/points-policy")
    public HttpResult<PointsPolicy> pointsPolicy(@Valid @RequestBody PointsPolicy policy) {
        admin.savePointsPolicy(policy);
        return HttpResult.success(policy);
    }

    @GetMapping("/points-rules")
    public HttpResult<List<PointsRule>> rules() {
        return HttpResult.success(admin.rules());
    }

    @PostMapping("/points-rules")
    public HttpResult<Void> addRule(@Valid @RequestBody PointsRule rule) {
        admin.saveRule(null, rule);
        return HttpResult.success();
    }

    @PutMapping("/points-rules/{id}")
    public HttpResult<Void> editRule(@PathVariable long id, @Valid @RequestBody PointsRule rule) {
        admin.saveRule(id, rule);
        return HttpResult.success();
    }

    @DeleteMapping("/points-rules/{id}")
    public HttpResult<Void> deleteRule(@PathVariable long id) {
        admin.deleteRule(id);
        return HttpResult.success();
    }

    @GetMapping("/products")
    public HttpResult<List<PointsMallService.ProductView>> products() {
        return HttpResult.success(mall.products(true));
    }

    @PostMapping("/products")
    public HttpResult<Void> addProduct(@Valid @RequestBody EvolutionAdminService.ProductRequest product) {
        admin.saveProduct(null, product);
        return HttpResult.success();
    }

    @PutMapping("/products/{id}")
    public HttpResult<Void> editProduct(@PathVariable long id,
                                        @Valid @RequestBody EvolutionAdminService.ProductRequest product) {
        admin.saveProduct(id, product);
        return HttpResult.success();
    }

    @DeleteMapping("/products/{id}")
    public HttpResult<Void> deleteProduct(@PathVariable long id) {
        admin.deleteProduct(id);
        return HttpResult.success();
    }

    @GetMapping("/events")
    public HttpResult<List<EvolutionAdminService.EventView>> events() {
        return HttpResult.success(admin.statuses());
    }

    @GetMapping("/events/page")
    public HttpResult<EvolutionAdminService.EventPage> eventPage(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) Long beforeId,
            @RequestParam(defaultValue = "20") int limit) {
        return HttpResult.success(admin.eventPage(status, beforeId, limit));
    }

    @PostMapping("/events/{id}/retry")
    public HttpResult<Void> retry(@PathVariable long id) {
        admin.retry(id);
        return HttpResult.success();
    }

    @GetMapping("/monitoring")
    public HttpResult<MonitoringService.Dashboard> monitoring() {
        return HttpResult.success(monitoring.dashboard());
    }

    @PutMapping("/monitoring-rules")
    public HttpResult<Void> monitorRules(@Valid @RequestBody RuleRequest request) {
        monitoring.configure(request.rules().stream().map(RuleInput::toRule).toList());
        return HttpResult.success();
    }

    public record Policies(WalletPolicy wallet, PointsPolicy points) {}

    public record RuleRequest(@NotNull @Size(max = 100) List<@NotNull @Valid RuleInput> rules) {}

    // 区分漏填、显式零阈值和主动禁用。通过校验后才替换整组规则。
    public record RuleInput(@NotBlank @Size(max = 200) String endpoint, @NotBlank String metric,
                            @NotNull @DecimalMin("0") @DecimalMax("1000000") Double threshold,
                            @JsonDeserialize(using = ExactIntegerDeserializer.class)
                            @NotNull @Min(1) @Max(86400) Integer cooldownSeconds,
                            @NotNull Boolean enabled) {
        Rule toRule() {
            return new Rule(endpoint, metric, threshold, cooldownSeconds, enabled);
        }
    }
}
