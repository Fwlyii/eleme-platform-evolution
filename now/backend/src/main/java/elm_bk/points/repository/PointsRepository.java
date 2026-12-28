package elm_bk.points.repository;

import elm_bk.exception.APIException;
import elm_bk.points.domain.PointsRule;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class PointsRepository {
    private final JdbcTemplate jdbc;

    public void freeze(long userId, int amount, LocalDateTime expires, String source, String reference) {
        jdbc.update("""
                INSERT INTO points_frozen_reward(user_id, amount, source, reference_key, expires_at)
                VALUES(?, ?, ?, ?, ?)
                """, userId, amount, source, reference, expires);
    }

    public List<FrozenBatch> frozen(long userId) {
        return jdbc.query("""
                SELECT id, amount, source, reference_key, expires_at
                FROM points_frozen_reward WHERE user_id = ? ORDER BY expires_at, id FOR UPDATE
                """, (row, index) -> new FrozenBatch(
                row.getLong("id"), row.getInt("amount"), row.getString("source"),
                row.getString("reference_key"), row.getObject("expires_at", LocalDateTime.class)), userId);
    }

    public void deleteFrozen(long id) {
        jdbc.update("DELETE FROM points_frozen_reward WHERE id = ?", id);
    }

    public record FrozenBatch(long id, int amount, String source, String referenceKey, LocalDateTime expiresAt) {}

    public int ensureAndLock(long userId) {
        jdbc.update("INSERT INTO points_account(user_id) VALUES(?) ON DUPLICATE KEY UPDATE user_id=VALUES(user_id)", userId);
        jdbc.queryForObject("SELECT user_id FROM points_account WHERE user_id=? FOR UPDATE", Long.class, userId);
        if (operation(userId, "EARN", "LEGACY:" + userId) != null) return 0;
        var legacy = jdbc.queryForList("SELECT points FROM user_asset WHERE user_id=?", Integer.class, userId);
        return legacy.isEmpty() ? 0 : Math.max(0, legacy.get(0));
    }

    public List<Batch> batches(long userId) {
        return jdbc.query("SELECT * FROM points_batch WHERE user_id=? AND remaining>0 ORDER BY expires_at,id FOR UPDATE",
                this::batch, userId);
    }

    public List<Batch> allocations(long userId, String reference) {
        return jdbc.query("SELECT b.id,b.user_id,a.amount AS remaining,b.expires_at,b.source FROM points_allocation a "
                        + "JOIN points_batch b ON b.id=a.batch_id WHERE a.user_id=? AND a.reference_key=? ORDER BY b.expires_at,b.id",
                this::batch, userId, reference);
    }

    public void add(long userId, int points, LocalDateTime expires, String source, String reference) {
        jdbc.update("INSERT INTO points_batch(user_id,original_points,remaining,expires_at,source,reference_key) VALUES(?,?,?,?,?,?)",
                userId, points, points, expires, source, reference);
    }

    public void change(long batchId, int delta) {
        jdbc.update("UPDATE points_batch SET remaining=remaining+? WHERE id=?", delta, batchId);
    }

    public void allocate(long userId, String reference, long batchId, int amount) {
        jdbc.update("INSERT INTO points_allocation(user_id,reference_key,batch_id,amount) VALUES(?,?,?,?)",
                userId, reference, batchId, amount);
    }

    public Integer operation(long userId, String kind, String reference) {
        var rows = jdbc.queryForList("SELECT points_delta FROM points_operation WHERE user_id=? AND kind=? AND reference_key=? FOR UPDATE",
                Integer.class, userId, kind, reference);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public void log(long userId, String kind, String source, String reference, int delta, String description) {
        jdbc.update("INSERT INTO points_operation(user_id,kind,source,reference_key,points_delta,description) "
                + "VALUES(?,?,?,?,?,?)", userId, kind, source, reference, delta, description);
    }

    public List<Operation> history(long userId, String kind, String source, int limit) {
        return history(userId, kind, source, null, limit);
    }

    public List<Operation> history(long userId, String kind, String source, Long beforeId, int limit) {
        // 新流水直接按来源筛选。旧记录按业务键和批次追溯，兼容原有过期流水。
        return jdbc.query("""
                SELECT o.* FROM points_operation o
                WHERE o.user_id=? AND (? IS NULL OR o.kind=?) AND (? IS NULL OR o.id < ?)
                  AND (? IS NULL OR o.source=? OR (o.source IS NULL AND (
                    EXISTS (SELECT 1 FROM points_batch b WHERE b.user_id=o.user_id AND b.source=?
                            AND (b.reference_key=o.reference_key
                                 OR (o.kind='EXPIRE' AND o.reference_key=CONCAT('BATCH:',b.id))))
                    OR EXISTS (SELECT 1 FROM points_frozen_reward f WHERE f.user_id=o.user_id
                               AND f.reference_key=o.reference_key AND f.source=?)
                    OR o.reference_key LIKE CONCAT(?,':%')
                    OR (?='ORDER' AND (o.reference_key LIKE 'ORDER_REWARD:%'
                                      OR o.reference_key LIKE 'FROZEN:%'))
                  )))
                ORDER BY o.id DESC LIMIT ?
                """, (row, index) -> new Operation(row.getLong("id"), row.getString("kind"),
                row.getInt("points_delta"), row.getString("description"),
                row.getObject("created_at", LocalDateTime.class)),
                userId, kind, kind, beforeId, beforeId, source, source, source, source, source, source, limit);
    }

    public List<Long> expiredUsers(LocalDateTime now) {
        return jdbc.queryForList("SELECT user_id FROM points_batch WHERE remaining>0 AND expires_at<=? "
                + "UNION SELECT user_id FROM points_frozen_reward WHERE expires_at<=? LIMIT 100", Long.class, now, now);
    }

    public List<PointsRule> rules() {
        return jdbc.query("SELECT * FROM points_rule ORDER BY priority DESC,id", this::rule);
    }

    public void saveRule(Long id, PointsRule rule) {
        Object[] parameters = {rule.name(), rule.source(), rule.pointsPerYuan(), rule.fixedPoints(), rule.minimumAmount(),
                rule.validityDays(), rule.priority(), rule.startsAt(), rule.endsAt(), rule.enabled()};
        if (id == null) {
            jdbc.update("""
                    INSERT INTO points_rule(name, source, points_per_yuan, fixed_points, minimum_amount,
                                            validity_days, priority, starts_at, ends_at, enabled)
                    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, parameters);
        } else {
            var values = new ArrayList<>(Arrays.asList(parameters));
            values.add(id);
            if (jdbc.update("UPDATE points_rule SET name=?,source=?,points_per_yuan=?,fixed_points=?,minimum_amount=?,"
                    + "validity_days=?,priority=?,starts_at=?,ends_at=?,enabled=? WHERE id=?", values.toArray()) != 1) {
                throw new APIException("积分规则不存在");
            }
        }
    }

    public void deleteRule(long id) {
        if (jdbc.update("DELETE FROM points_rule WHERE id=?", id) != 1) {
            throw new APIException("积分规则不存在");
        }
    }

    private Batch batch(ResultSet row, int index) throws SQLException {
        return new Batch(row.getLong("id"), row.getLong("user_id"), row.getInt("remaining"),
                row.getObject("expires_at", LocalDateTime.class), row.getString("source"));
    }

    private PointsRule rule(ResultSet row, int index) throws SQLException {
        var start = row.getObject("starts_at", LocalDateTime.class);
        var end = row.getObject("ends_at", LocalDateTime.class);
        return new PointsRule(row.getLong("id"), row.getString("name"), row.getString("source"), row.getBigDecimal("points_per_yuan"),
                row.getInt("fixed_points"), row.getBigDecimal("minimum_amount"), row.getInt("validity_days"), row.getInt("priority"),
                start, end, row.getBoolean("enabled"));
    }

    public record Batch(long id, long userId, int remaining, LocalDateTime expiresAt, String source) {}
    public record Operation(long id, String kind, int pointsDelta, String description, LocalDateTime createdAt) {}
}
