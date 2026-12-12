package elm_bk.points.repository;

import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.math.BigDecimal;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class PointsEventRepository {
    private final JdbcTemplate jdbc;

    public void enqueue(long userId, String source, String key, BigDecimal amount) {
        if(jdbc.queryForObject("SELECT COUNT(*) FROM points_event WHERE event_key=?",Integer.class,key)>0)return;
        jdbc.update("INSERT IGNORE INTO points_event(event_key,user_id,source,amount) VALUES(?,?,?,?)", key, userId, source, amount);
    }

    public Long nextId() {
        var rows = jdbc.queryForList("SELECT id FROM points_event WHERE status='PENDING' AND attempts<10 AND next_attempt_at<=CURRENT_TIMESTAMP ORDER BY id LIMIT 1", Long.class);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public Event lock(long id) {
        return jdbc.queryForObject("SELECT * FROM points_event WHERE id=? FOR UPDATE", (row, index) ->
                new Event(row.getLong("id"), row.getLong("user_id"), row.getString("source"), row.getString("event_key"),
                        row.getBigDecimal("amount"), row.getString("status"),row.getObject("created_at",java.time.LocalDateTime.class)), id);
    }

    public void done(long id) {
        jdbc.update("UPDATE points_event SET status='DONE',last_error=NULL WHERE id=?", id);
    }

    public void failed(long id, String error) {
        jdbc.update("UPDATE points_event SET status=CASE WHEN attempts>=9 THEN 'FAILED' ELSE 'PENDING' END,attempts=attempts+1,last_error=?,next_attempt_at=? WHERE id=? AND status='PENDING'",
                error.substring(0, Math.min(error.length(), 300)), java.time.LocalDateTime.now().plusSeconds(5), id);
    }

    public List<EventStatus> statuses() {
        return jdbc.query("SELECT id,event_key,status,attempts,last_error FROM points_event ORDER BY id DESC LIMIT 100", (row, index) ->
                new EventStatus(row.getLong("id"), row.getString("event_key"), row.getString("status"),
                        row.getInt("attempts"), row.getString("last_error")));
    }

    public boolean retry(long id) {
        return jdbc.update("UPDATE points_event SET status='PENDING',attempts=0,last_error=NULL,next_attempt_at=CURRENT_TIMESTAMP WHERE id=? AND status='FAILED'", id) == 1;
    }

    public java.util.Map<String,Object> order(long orderId) {
        var rows=jdbc.queryForList("SELECT order_state,payment_status FROM orders WHERE id=? FOR UPDATE",orderId);
        return rows.isEmpty()?null:rows.get(0);
    }

    public void published(long id) {
        jdbc.update("UPDATE points_event SET next_attempt_at=? WHERE id=? AND status='PENDING'",java.time.LocalDateTime.now().plusSeconds(30),id);
    }

    public record Event(long id,long userId,String source,String eventKey,BigDecimal amount,String status,java.time.LocalDateTime createdAt) {}
    public record EventStatus(long id, String eventKey, String status, int attempts, String lastError) {}
}
