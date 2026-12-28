package elm_bk.loyalty.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.loyalty.domain.ExpiryWarningPolicy;
import elm_bk.loyalty.domain.LoyaltyPolicy;
import elm_bk.loyalty.domain.Promotion;
import elm_bk.monitoring.EmailAlertChannel;
import elm_bk.monitoring.EmailAlertPolicy;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
@RequiredArgsConstructor
public class LoyaltyAdminService {
    private static final String EXPIRY_WARNING_POLICY_KEY = "expiry-warning";
    private static final String MONITORING_EMAIL_POLICY_KEY = "monitoring-email";

    private final MembershipService memberships;
    private final MarketingService marketing;
    private final LoyaltyNotificationService warnings;
    private final EmailAlertChannel emailChannel;
    private final PolicyRepository policies;

    public SettingsView settings() {
        return new SettingsView(memberships.policy(), warnings.policy(), emailChannel.policy());
    }

    public void saveLoyaltyPolicy(LoyaltyPolicy policy) {
        memberships.configure(policy);
    }

    public void saveWarningPolicy(ExpiryWarningPolicy policy) {
        policies.save(EXPIRY_WARNING_POLICY_KEY, policy);
    }

    public void saveEmailPolicy(EmailAlertPolicy policy) {
        policies.save(MONITORING_EMAIL_POLICY_KEY, policy);
    }

    public List<Promotion> promotions() {
        return marketing.allPromotions();
    }

    public void savePromotion(Long id, Promotion promotion) {
        marketing.save(id, promotion);
    }

    public void deletePromotion(long id) {
        marketing.delete(id);
    }

    public record SettingsView(LoyaltyPolicy loyalty, ExpiryWarningPolicy warning, EmailAlertPolicy email) {}
}
