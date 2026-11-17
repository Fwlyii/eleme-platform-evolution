package elm_bk.loyalty.controller;

import elm_bk.evolution.PolicyRepository;
import elm_bk.loyalty.domain.*;
import elm_bk.loyalty.repository.LoyaltyRepository;
import elm_bk.loyalty.service.*;
import elm_bk.monitoring.EmailAlertChannel;
import elm_bk.monitoring.EmailAlertPolicy;
import elm_bk.result.HttpResult;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/admin/evolution/optional")
@RequiredArgsConstructor
@PreAuthorize("hasAuthority('ADMIN')")
public class LoyaltyAdminController {
    private final MembershipService memberships;
    private final MarketingService marketing;
    private final LoyaltyRepository loyalty;
    private final LoyaltyNotificationService warnings;
    private final EmailAlertChannel email;
    private final PolicyRepository policies;

    @GetMapping("/settings")
    public HttpResult<?> settings(){return HttpResult.success(new Settings(memberships.policy(),warnings.policy(),email.policy()));}
    @PutMapping("/loyalty-policy")
    public HttpResult<?> loyalty(@Valid @RequestBody LoyaltyPolicy policy){memberships.configure(policy);return HttpResult.success();}
    @PutMapping("/warning-policy")
    public HttpResult<?> warning(@Valid @RequestBody ExpiryWarningPolicy policy){policies.save("expiry-warning",policy);return HttpResult.success();}
    @PutMapping("/email-policy")
    public HttpResult<?> email(@Valid @RequestBody EmailAlertPolicy policy){policies.save("monitoring-email",policy);return HttpResult.success();}
    @GetMapping("/promotions")
    public HttpResult<?> promotions(){return HttpResult.success(loyalty.promotions());}
    @PostMapping("/promotions")
    public HttpResult<?> add(@Valid @RequestBody Promotion promotion){marketing.save(null,promotion);return HttpResult.success();}
    @PutMapping("/promotions/{id}")
    public HttpResult<?> edit(@PathVariable long id,@Valid @RequestBody Promotion promotion){marketing.save(id,promotion);return HttpResult.success();}
    @DeleteMapping("/promotions/{id}")
    public HttpResult<?> delete(@PathVariable long id){loyalty.deletePromotion(id);return HttpResult.success();}

    public record Settings(LoyaltyPolicy loyalty,ExpiryWarningPolicy warning,EmailAlertPolicy email) {}
}
