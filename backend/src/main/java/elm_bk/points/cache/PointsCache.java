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
import java.util.function.Supplier;

@Component
@RequiredArgsConstructor
@Slf4j
public class PointsCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    @Value("${app.integrations.redis.enabled:false}")
    private boolean enabled;

    public String version(long userId) {
        if(!enabled)return null;
        try{return value("points:version:"+userId)+":"+value("points:policy:version");}
        catch(RuntimeException exception){log.debug("Redis不可用，降级数据库",exception);return null;}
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
            String version=value("points:policy:version");
            String key="points:policy:"+version;
            String cached=redis.opsForValue().get(key);
            if(cached!=null)return json.readValue(cached,PointsPolicy.class);
            var policy=database.get();
            redis.opsForValue().set(key,json.writeValueAsString(policy),Duration.ofMinutes(5));
            return policy;
        }catch(Exception exception){log.debug("积分比例缓存不可用",exception);return database.get();}
    }

    public void evict(long userId) {afterCommit(()->increment("points:version:"+userId));}
    public void evictPolicy() {afterCommit(()->increment("points:policy:version"));}

    private void increment(String key) {
        if(!enabled)return;
        try{redis.opsForValue().increment(key);}catch(RuntimeException exception){log.debug("缓存失效失败，等待短TTL刷新",exception);}
    }



    private String value(String key) {String version=redis.opsForValue().get(key);return version==null?"0":version;}

    private void afterCommit(Runnable action) {
        if(TransactionSynchronizationManager.isSynchronizationActive())TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization(){@Override public void afterCommit(){action.run();}});
        else action.run();
    }
}
