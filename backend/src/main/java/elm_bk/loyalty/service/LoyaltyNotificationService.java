package elm_bk.loyalty.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.loyalty.domain.ExpiryWarningPolicy;
import elm_bk.loyalty.repository.ExpiryNoticeRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class LoyaltyNotificationService {
    private static final String EXPIRY_WARNING_POLICY_KEY = "expiry-warning";
    private static final int EXPIRY_NOTIFICATION_TYPE = 6;
    private static final int MAX_SCAN_BATCH_SIZE = 500;

    private final ExpiryNoticeRepository notices;
    private final PolicyRepository policies;

    public ExpiryWarningPolicy policy() {
        return policies.get(EXPIRY_WARNING_POLICY_KEY, ExpiryWarningPolicy.class, ExpiryWarningPolicy.defaults());
    }

    @Transactional
    public void warnExpiring() {
        var policy = policy();
        if (!policy.enabled()) {
            return;
        }
        LocalDateTime now = LocalDateTime.now();
        var batches = notices.findDue(now, now.plusDays(policy.daysAhead()), MAX_SCAN_BATCH_SIZE);
        for (var batch : batches) {
            if (!notices.claim(batch)) continue;
            String content = policy.template()
                    .replace("{points}", Integer.toString(batch.remaining()))
                    .replace("{expiresAt}", batch.expiresAt().toString().replace('T', ' '));
            notices.notifyUser(batch.userId(), EXPIRY_NOTIFICATION_TYPE, content);
        }
    }
}
