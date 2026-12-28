package elm_bk.evolution;

import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.points.cache.PointsCache;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.service.PointsQueryService;
import elm_bk.points.service.PointsService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.test.util.ReflectionTestUtils;

import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class PointsCacheRecoveryTest {
    private final StringRedisTemplate redis = mock(StringRedisTemplate.class);
    @SuppressWarnings("unchecked")
    private final ValueOperations<String, String> values = mock(ValueOperations.class);
    private final ObjectMapper json = new ObjectMapper().findAndRegisterModules();
    private final PointsCache cache = new PointsCache(redis, json);
    private final PointsService database = mock(PointsService.class);
    private final PointsQueryService queries = new PointsQueryService(database, cache);
    private final AtomicLong policyVersion = new AtomicLong();

    @BeforeEach
    void prepare() throws Exception {
        ReflectionTestUtils.setField(cache, "enabled", true);
        when(redis.opsForValue()).thenReturn(values);
        when(values.get("points:policy:version")).thenAnswer(i -> Long.toString(policyVersion.get()));
        when(values.increment("points:policy:version")).thenAnswer(i -> policyVersion.incrementAndGet());
        when(values.get("points:account:1:0:0")).thenReturn(json.writeValueAsString(snapshot(454)));
        when(database.snapshot(1)).thenReturn(snapshot(459));
    }

    private PointsService.Snapshot snapshot(int balance) {
        return new PointsService.Snapshot(balance, 0, List.of(), PointsPolicy.defaults());
    }

    @Test
    void firstReadAfterCheckInUsesNewBalance() {
        assertEquals(454, queries.snapshot(1).available());
        verifyNoInteractions(database);
        when(values.increment("points:version:1")).thenThrow(new IllegalStateException("offline"));
        cache.evict(1);
        assertEquals(459, queries.snapshot(1).available());
        verify(database).snapshot(1);
    }

    @Test
    void failedPolicyRefreshBypassesStaleRateUntilRecovery() throws Exception {
        var updated = new PointsPolicy(50, new BigDecimal("0.20"));
        when(values.get("points:policy:0")).thenReturn(json.writeValueAsString(PointsPolicy.defaults()));
        doThrow(new IllegalStateException("offline"), new IllegalStateException("still offline"))
                .doAnswer(i -> policyVersion.incrementAndGet()).when(values).increment("points:policy:version");
        assertEquals(100, cache.policy(() -> updated).pointsPerYuan());
        cache.evictPolicy();
        assertEquals(50, cache.policy(() -> updated).pointsPerYuan());
        assertEquals(50, cache.policy(() -> updated).pointsPerYuan());
        assertEquals("0:1", cache.version(1));
    }

    @Test
    void refreshDoesNotClearANewerInvalidation() {
        when(values.increment("points:version:1")).thenThrow(new IllegalStateException("offline"));
        cache.evict(1);
        doAnswer(i -> {
            long version = policyVersion.incrementAndGet();
            cache.evict(1);
            return version;
        }).doAnswer(i -> policyVersion.incrementAndGet()).when(values).increment("points:policy:version");
        assertEquals("0:1", cache.version(1));
        assertEquals("0:2", cache.version(1));
        assertEquals("0:2", cache.version(1));
    }
}
