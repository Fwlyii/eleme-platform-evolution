package elm_bk.loyalty.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.loyalty.domain.ExpiryWarningPolicy;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class LoyaltyNotificationService {
    private static final String EXPIRY_WARNING_POLICY_KEY = "expiry-warning";
    private static final int EXPIRY_NOTIFICATION_TYPE = 6;
    private static final int MAX_SCAN_BATCH_SIZE = 500;

    private final JdbcTemplate jdbc;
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
        var rows = jdbc.queryForList(
                "SELECT id,user_id,remaining,expires_at FROM points_batch b "
                        + "WHERE remaining>0 AND expires_at>? AND expires_at<=? "
                        + "AND NOT EXISTS(SELECT 1 FROM points_expiry_notice n "
                        + "WHERE n.user_id=b.user_id AND n.batch_id=b.id) "
                        + "ORDER BY expires_at,id LIMIT ?",
                now, now.plusDays(policy.daysAhead()), MAX_SCAN_BATCH_SIZE
        );
        for (var row : rows) {
            long userId = ((Number) row.get("user_id")).longValue();
            long batchId = ((Number) row.get("id")).longValue();
            int inserted = jdbc.update(
                    "INSERT IGNORE INTO points_expiry_notice(user_id,batch_id) VALUES(?,?)",
                    userId, batchId
            );
            if (inserted != 1) {
                continue;
            }
            String content = policy.template()
                    .replace("{points}", row.get("remaining").toString())
                    .replace("{expiresAt}", row.get("expires_at").toString());
            jdbc.update(
                    "INSERT INTO notification(user_id,notification_type,notification_content,audit_result,is_read,create_time,is_deleted) "
                            + "VALUES(?,?,?,0,0,CURRENT_TIMESTAMP,0)",
                    userId, EXPIRY_NOTIFICATION_TYPE, content
            );
        }
    }
}
