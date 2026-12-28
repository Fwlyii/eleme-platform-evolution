package elm_bk.points.service;

import elm_bk.points.cache.PointsCache;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class PointsQueryService {
    private final PointsService points;
    private final PointsCache cache;

    public PointsService.Snapshot snapshot(long userId) {
        String version=cache.version(userId);
        var cached=cache.get(userId,version);
        if(cached!=null)return cached;
        var snapshot=points.snapshot(userId);
        cache.put(userId,version,snapshot);
        return snapshot;
    }
}
