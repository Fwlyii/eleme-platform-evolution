package elm_bk.points.cache;

import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.points.domain.PointsPolicy;
import elm_bk.points.service.PointsService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

@Component
@RequiredArgsConstructor
@Slf4j
public class PointsCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    @Value("${app.integrations.redis.enabled:false}")
    private boolean enabled;
    private static final String POLICY_VERSION = "points:policy:version";
    // 只有提交后更新版本失败时才需要恢复。不同失败使用不同标记，避免清除并发写入留下的新标记。
    private final AtomicReference<Object> pending = new AtomicReference<>();

    public String version(long userId) {
        if (!enabled) return null;
        try {
            return value("points:version:" + userId) + ":" + policyVersion();
        } catch (RuntimeException exception) {
            log.debug("Redis不可用，降级数据库", exception);
            return null;
        }
    }

    public PointsService.Snapshot get(long userId,String version) {
        if(version==null)return null;
        try {
            String cached=redis.opsForValue().get("points:account:"+userId+":"+version);
            return cached==null?null:json.readValue(cached,PointsService.Snapshot.class);
        }catch(Exception exception){log.debug("积分缓存读取失败",exception);return null;}
    }

    public void put(long userId,String version,PointsService.Snapshot snapshot) {
        if(version==null)return;
        try {
            long ttl=30;
            for(var batch:snapshot.batches())ttl=Math.min(ttl,Duration.between(LocalDateTime.now(),batch.expiresAt()).getSeconds());
            for(var batch:snapshot.frozenBatches())ttl=Math.min(ttl,Duration.between(LocalDateTime.now(),batch.expiresAt()).getSeconds());
            if(ttl<=0||!version.equals(version(userId)))return;
            redis.opsForValue().set("points:account:"+userId+":"+version,json.writeValueAsString(snapshot),Duration.ofSeconds(ttl));
        }catch(Exception exception){log.debug("积分缓存写入失败",exception);}
    }

    public PointsPolicy policy(Supplier<PointsPolicy> database) {
        if(!enabled)return database.get();
        try {
            String version = policyVersion();
            String key="points:policy:"+version;
            String cached=redis.opsForValue().get(key);
            if(cached!=null)return json.readValue(cached,PointsPolicy.class);
            var policy=database.get();
            redis.opsForValue().set(key,json.writeValueAsString(policy),Duration.ofMinutes(5));
            return policy;
        }catch(Exception exception){log.debug("积分比例缓存不可用",exception);return database.get();}
    }

    public void evict(long userId) {afterCommit(()->increment("points:version:"+userId));}
    public void evictPolicy() {afterCommit(()->increment(POLICY_VERSION));}

    private void increment(String key) {
        if (!enabled) return;
        try {
            redis.opsForValue().increment(key);
        } catch (RuntimeException exception) {
            pending.set(new Object());
            log.debug("积分缓存待刷新", exception);
        }
    }

    private String policyVersion() {
        Object marker = pending.get();
        if (marker != null) {
            // 账户和策略共用这个版本。失败时让调用方查库，后续读取再试。
            redis.opsForValue().increment(POLICY_VERSION);
            pending.compareAndSet(marker, null);
        }
        return value(POLICY_VERSION);
    }

    private String value(String key) {String version=redis.opsForValue().get(key);return version==null?"0":version;}

    private void afterCommit(Runnable action) {
        if(TransactionSynchronizationManager.isSynchronizationActive())TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization(){@Override public void afterCommit(){action.run();}});
        else action.run();
    }
}
