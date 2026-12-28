package elm_bk.loyalty.repository;

import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class ExpiryNoticeRepository {
    private final JdbcTemplate jdbc;

    public List<ExpiringBatch> findDue(LocalDateTime now, LocalDateTime through, int limit) {
        return jdbc.query("""
                SELECT b.id, b.user_id, b.remaining, b.expires_at FROM points_batch b
                WHERE b.remaining > 0 AND b.expires_at > ? AND b.expires_at <= ?
                  AND NOT EXISTS (
                      SELECT 1 FROM points_expiry_notice n
                      WHERE n.user_id = b.user_id AND n.batch_id = b.id
                  )
                ORDER BY b.expires_at, b.id LIMIT ?
                """, (rs, index) -> new ExpiringBatch(
                rs.getLong("id"), rs.getLong("user_id"), rs.getInt("remaining"),
                rs.getObject("expires_at", LocalDateTime.class)), now, through, limit);
    }

    public boolean claim(ExpiringBatch batch) {
        // 扫描后已用掉或刚过期的批次不发旧提醒。剩余数量变化的批次等下次扫描。
        return jdbc.update("""
                INSERT IGNORE INTO points_expiry_notice(user_id, batch_id)
                SELECT user_id, id FROM points_batch
                WHERE id = ? AND user_id = ? AND remaining = ? AND expires_at > ?
                """, batch.id(), batch.userId(), batch.remaining(), LocalDateTime.now()) == 1;
    }

    public void notifyUser(long userId, int type, String content) {
        jdbc.update("""
                INSERT INTO notification(user_id, notification_type, notification_content,
                                         audit_result, is_read, create_time, is_deleted)
                VALUES(?, ?, ?, 0, 0, CURRENT_TIMESTAMP, 0)
                """, userId, type, content);
    }

    public record ExpiringBatch(long id, long userId, int remaining, LocalDateTime expiresAt) {}
}
