package elm_bk.monitoring;

import org.springframework.stereotype.Component;

import java.time.Clock;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

@Component
public class ApiMetrics {
    private final Map<String, Window> windows = new ConcurrentHashMap<>();
    private final Clock clock;

    public ApiMetrics() {
        this(Clock.systemUTC());
    }

    public ApiMetrics(Clock clock) {
        this.clock = clock;
    }

    public void record(String endpoint, int status, long durationNanos) {
        windows.computeIfAbsent(endpoint, key -> new Window())
                .record(clock.instant().getEpochSecond(), status, durationNanos);
    }

    public List<Snapshot> snapshots() {
        return sample().snapshots();
    }

    public Sample sample() {
        long second = clock.instant().getEpochSecond();
        return new Sample(second, snapshotsAt(second));
    }

    public record Sample(long second, List<Snapshot> snapshots) {}

    private List<Snapshot> snapshotsAt(long second) {
        return windows.entrySet().stream()
                .map(entry -> entry.getValue().snapshot(entry.getKey(), second))
                .sorted(Comparator.comparing(Snapshot::endpoint))
                .toList();
    }

    private static class Window {
        private final NavigableMap<Long, Bucket> buckets = new TreeMap<>();
        private long total;
        private long errors;

        synchronized void record(long second, int status, long nanos) {
            var bucket = buckets.computeIfAbsent(second, ignored -> new Bucket());
            long boundedNanos = Math.max(0, nanos);
            bucket.count++;
            total++;
            if (status >= 400) {
                bucket.errors++;
                errors++;
            }
            bucket.nanos += boundedNanos;
            bucket.maxNanos = Math.max(bucket.maxNanos, boundedNanos);
            buckets.headMap(second - 60, false).clear();
        }

        synchronized Snapshot snapshot(String endpoint, long second) {
            buckets.headMap(second - 60, false).clear();
            long count = 0;
            long failed = 0;
            long nanos = 0;
            long maxNanos = 0;
            long peak = 0;
            List<Long> history = new ArrayList<>();
            for (long tick = second - 60; tick < second; tick++) {
                var bucket = buckets.get(tick);
                long value = bucket == null ? 0 : bucket.count;
                history.add(value);
                count += value;
                if (bucket != null) {
                    failed += bucket.errors;
                    nanos += bucket.nanos;
                    maxNanos = Math.max(maxNanos, bucket.maxNanos);
                }
                peak = Math.max(peak, value);
            }
            var previous = buckets.get(second - 1);
            double averageLatencyMs = count == 0 ? 0 : nanos / 1000000.0 / count;
            double maxLatencyMs = count == 0 ? 0 : maxNanos / 1000000.0;
            return new Snapshot(
                    endpoint,
                    total,
                    errors,
                    previous == null ? 0 : previous.count,
                    peak,
                    count / 60.0,
                    count == 0 ? 0 : failed / (double) count,
                    averageLatencyMs,
                    maxLatencyMs,
                    history
            );
        }
    }

    private static class Bucket {
        long count;
        long errors;
        long nanos;
        long maxNanos;
    }

    public record Snapshot(String endpoint, long totalRequests, long totalErrors, long tps, long peakTps,
                           double averageTps, double errorRate, double averageLatencyMs,
                           double maxLatencyMs, List<Long> history) {
        public Snapshot(String endpoint, long totalRequests, long totalErrors, long tps, long peakTps,
                        double averageTps, double errorRate, double averageLatencyMs, List<Long> history) {
            this(endpoint, totalRequests, totalErrors, tps, peakTps, averageTps, errorRate,
                    averageLatencyMs, averageLatencyMs, history);
        }
    }
}
