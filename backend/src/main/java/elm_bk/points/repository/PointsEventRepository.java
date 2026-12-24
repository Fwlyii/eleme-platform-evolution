package elm_bk.points.repository;

import elm_bk.points.domain.PointsReward;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Repository
@RequiredArgsConstructor
public class PointsEventRepository {
    private final JdbcTemplate jdbc;

    public boolean exists(String key) {
        return jdbc.queryForObject("SELECT COUNT(*) FROM points_event WHERE event_key=?", Integer.class, key) > 0;
    }

    public void enqueue(long userId, String source, String key, BigDecimal amount, PointsReward reward) {
        // 唯一事件键保证并发提交只保留第一次写入的奖励。
        jdbc.update("""
                INSERT IGNORE INTO points_event(event_key,user_id,source,amount,
                    reward_points,reward_validity_days,reward_description) VALUES(?,?,?,?,?,?,?)
                """, key, userId, source, amount, reward.points(), reward.validityDays(), reward.description());
    }

    public Long nextId() {
        var rows = jdbc.queryForList("""
                SELECT id FROM points_event
                WHERE status = 'PENDING' AND attempts < 10 AND next_attempt_at <= CURRENT_TIMESTAMP
                ORDER BY id LIMIT 1
                """, Long.class);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public Event lock(long id) {
        return jdbc.queryForObject("SELECT * FROM points_event WHERE id=? FOR UPDATE", (row, index) -> {
            Integer points = row.getObject("reward_points", Integer.class);
            PointsReward reward = points == null ? null : new PointsReward(points,
                    row.getInt("reward_validity_days"), row.getString("reward_description"));
            return new Event(row.getLong("id"), row.getLong("user_id"), row.getString("source"),
                    row.getString("event_key"), row.getBigDecimal("amount"), row.getString("status"),
                    row.getObject("created_at", LocalDateTime.class), reward);
        }, id);
    }

    public void done(long id) {
        jdbc.update("UPDATE points_event SET status='DONE',last_error=NULL WHERE id=?", id);
    }

    public void failed(long id, String error) {
        jdbc.update("""
                UPDATE points_event
                SET status = CASE WHEN attempts >= 9 THEN 'FAILED' ELSE 'PENDING' END,
                    attempts = attempts + 1, last_error = ?, next_attempt_at = ?
                WHERE id = ? AND status = 'PENDING'
                """, error.substring(0, Math.min(error.length(), 300)), LocalDateTime.now().plusSeconds(5), id);
    }

    public List<EventStatus> statuses() {
        return statuses(null, null, 100);
    }

    public List<EventStatus> statuses(String status, Long beforeId, int limit) {
        return jdbc.query("""
                SELECT id, event_key, status, attempts, last_error
                FROM points_event
                WHERE (? IS NULL OR status = ?) AND (? IS NULL OR id < ?)
                ORDER BY id DESC LIMIT ?
                """, (row, index) -> new EventStatus(row.getLong("id"), row.getString("event_key"), row.getString("status"),
                        row.getInt("attempts"), row.getString("last_error")),
                status, status, beforeId, beforeId, limit);
    }

    public boolean retry(long id) {
        return jdbc.update("""
                UPDATE points_event
                SET status = 'PENDING', attempts = 0, last_error = NULL, next_attempt_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'FAILED'
                """, id) == 1;
    }

    public Map<String, Object> order(long orderId) {
        var rows = jdbc.queryForList("SELECT order_state, payment_status FROM orders WHERE id = ? FOR UPDATE",
                orderId);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public void published(long id) {
        jdbc.update("UPDATE points_event SET next_attempt_at = ? WHERE id = ? AND status = 'PENDING'",
                LocalDateTime.now().plusSeconds(30), id);
    }

    public record Event(long id, long userId, String source, String eventKey, BigDecimal amount,
                        String status, LocalDateTime createdAt, PointsReward reward) {}
    public record EventStatus(long id, String eventKey, String status, int attempts, String lastError) {}
}
