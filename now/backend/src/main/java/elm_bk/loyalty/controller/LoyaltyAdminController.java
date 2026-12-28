package elm_bk.loyalty.controller;

import elm_bk.loyalty.domain.ExpiryWarningPolicy;
import elm_bk.loyalty.domain.LoyaltyPolicy;
import elm_bk.loyalty.domain.Promotion;
import elm_bk.loyalty.service.LoyaltyAdminService;
import elm_bk.monitoring.EmailAlertPolicy;
import elm_bk.result.HttpResult;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/admin/evolution/optional")
@RequiredArgsConstructor
@PreAuthorize("hasAuthority('ADMIN')")
public class LoyaltyAdminController {
    private final LoyaltyAdminService admin;

    @GetMapping("/settings")
    public HttpResult<Settings> settings() {
        var view = admin.settings();
        return HttpResult.success(new Settings(view.loyalty(), view.warning(), view.email()));
    }

    @PutMapping("/loyalty-policy")
    public HttpResult<Void> loyalty(@Valid @RequestBody LoyaltyPolicy policy) {
        admin.saveLoyaltyPolicy(policy);
        return HttpResult.success();
    }

    @PutMapping("/warning-policy")
    public HttpResult<Void> warning(@Valid @RequestBody ExpiryWarningPolicy policy) {
        admin.saveWarningPolicy(policy);
        return HttpResult.success();
    }

    @PutMapping("/email-policy")
    public HttpResult<Void> email(@Valid @RequestBody EmailAlertPolicy policy) {
        admin.saveEmailPolicy(policy);
        return HttpResult.success();
    }

    @GetMapping("/promotions")
    public HttpResult<List<Promotion>> promotions() {
        return HttpResult.success(admin.promotions());
    }

    @PostMapping("/promotions")
    public HttpResult<Void> add(@Valid @RequestBody Promotion promotion) {
        admin.savePromotion(null, promotion);
        return HttpResult.success();
    }

    @PutMapping("/promotions/{id}")
    public HttpResult<Void> edit(@PathVariable long id, @Valid @RequestBody Promotion promotion) {
        admin.savePromotion(id, promotion);
        return HttpResult.success();
    }

    @DeleteMapping("/promotions/{id}")
    public HttpResult<Void> delete(@PathVariable long id) {
        admin.deletePromotion(id);
        return HttpResult.success();
    }

    public record Settings(LoyaltyPolicy loyalty, ExpiryWarningPolicy warning, EmailAlertPolicy email) {}
}
