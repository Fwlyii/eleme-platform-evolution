package elm_bk.evolution;

import elm_bk.monitoring.AlertChannel;
import elm_bk.monitoring.ApiMetrics;
import elm_bk.monitoring.MonitoringConfiguration;
import elm_bk.monitoring.MonitoringService;
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;

class MonitoringAsyncIsolationTest {
    private static class MutableClock extends Clock {
        private Instant current = Instant.parse("2026-11-16T00:00:00Z");

        void advance(long seconds) {
            current = current.plusSeconds(seconds);
        }

        @Override
        public ZoneId getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(ZoneId zone) {
            return this;
        }

        @Override
        public Instant instant() {
            return current;
        }
    }

    @Test
    void slowChannelDoesNotDelayEvaluationOrPeerChannels() throws Exception {
        var clock = new MutableClock();
        var metrics = new ApiMetrics(clock);
        var releaseSlow = new CountDownLatch(1);
        var fastDelivered = new CountDownLatch(1);
        AlertChannel slowChannel = alert -> {
            try {
                releaseSlow.await(5, TimeUnit.SECONDS);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        };
        AlertChannel fastChannel = alert -> fastDelivered.countDown();

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            var service = new MonitoringService(
                    metrics,
                    List.of(new MonitoringConfiguration().tpsCondition()),
                    List.of(slowChannel, fastChannel),
                    mock(PolicyRepository.class),
                    executor
            );
            service.configure(List.of(new MonitoringService.Rule("*", "TPS", 1, 60, true)));
            metrics.record("GET /api/v1/wallet/me", 200, 4_000_000);
            metrics.record("GET /api/v1/wallet/me", 200, 6_000_000);
            clock.advance(1);

            long startedNanos = System.nanoTime();
            service.evaluate();
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos);

            assertTrue(elapsedMs < 500, "evaluate() should not block on slow channels");
            assertTrue(fastDelivered.await(2, TimeUnit.SECONDS), "peer channel should receive alert");
        } finally {
            releaseSlow.countDown();
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    @Test
    void failedAndRejectedDispatchesUpdateDeliveryCounters() {
        var clock = new MutableClock();
        var metrics = new ApiMetrics(clock);
        AlertChannel failing = alert -> {
            throw new IllegalStateException("channel unavailable");
        };
        AlertChannel healthy = alert -> {};
        var directService = new MonitoringService(
                metrics,
                List.of(new MonitoringConfiguration().tpsCondition()),
                List.of(failing, healthy),
                mock(PolicyRepository.class)
        );
        directService.configure(List.of(new MonitoringService.Rule("*", "TPS", 1, 60, true)));
        metrics.record("GET /api/v1/orders", 200, 1_000_000);
        metrics.record("GET /api/v1/orders", 200, 1_000_000);
        clock.advance(1);
        directService.evaluate();

        assertEquals(1, directService.deliveryStats().dispatched());
        assertEquals(1, directService.deliveryStats().failed());
        assertEquals(0, directService.deliveryStats().dropped());

        Executor rejecting = task -> {
            throw new RejectedExecutionException("queue saturated");
        };
        var saturatedService = new MonitoringService(
                metrics,
                List.of(new MonitoringConfiguration().tpsCondition()),
                List.of(healthy),
                mock(PolicyRepository.class),
                rejecting
        );
        saturatedService.configure(List.of(new MonitoringService.Rule("*", "TPS", 1, 1, true)));
        metrics.record("GET /api/v1/orders", 200, 1_000_000);
        metrics.record("GET /api/v1/orders", 200, 1_000_000);
        clock.advance(2);
        saturatedService.evaluate();
        assertEquals(1, saturatedService.deliveryStats().dropped());
    }
}
