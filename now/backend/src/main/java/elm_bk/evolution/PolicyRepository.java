package elm_bk.evolution;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
@RequiredArgsConstructor
public class PolicyRepository {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public <T> T get(String key, Class<T> type, T fallback) {
        var rows = jdbc.queryForList("SELECT policy_value FROM platform_policy WHERE policy_key=?", String.class, key);
        if (rows.isEmpty()) return fallback;
        try {
            return json.readValue(rows.get(0), type);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Invalid policy: " + key, exception);
        }
    }

    public void save(String key, Object value) {
        try {
            jdbc.update("INSERT INTO platform_policy(policy_key,policy_value) VALUES(?,?) "
                    + "ON DUPLICATE KEY UPDATE policy_value=VALUES(policy_value)", key, json.writeValueAsString(value));
        } catch (JsonProcessingException exception) {
            throw new IllegalArgumentException("Invalid policy", exception);
        }
    }
}
