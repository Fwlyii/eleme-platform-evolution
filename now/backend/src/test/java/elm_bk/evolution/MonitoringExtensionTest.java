package elm_bk.evolution;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import elm_bk.monitoring.*;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class MonitoringExtensionTest {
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
    void asyncDispatchPreventsSlowChannelFromBlockingEvaluationOrPeerChannels() throws Exception {
        var clock = new MutableClock();
        var metrics = new ApiMetrics(clock);
        var slowGate = new CountDownLatch(1);
        var fastDelivered = new CountDownLatch(1);
        AlertChannel slowChannel = alert -> {
            try {
                slowGate.await(5, TimeUnit.SECONDS);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        };
        AlertChannel fastChannel = alert -> fastDelivered.countDown();

        var executor = Executors.newFixedThreadPool(2);
        try {
            var service = new MonitoringService(
                    metrics,
                    List.of(new MonitoringConfiguration().tpsCondition()),
                    List.of(slowChannel, fastChannel),
                    mock(PolicyRepository.class),
                    executor
            );
            service.configure(List.of(new MonitoringService.Rule("*", "TPS", 1, 60, true)));
            metrics.record("GET /api/v1/wallet/me", 200, 5_000_000);
            metrics.record("GET /api/v1/wallet/me", 200, 8_000_000);
            clock.advance(1);

            long startedNanos = System.nanoTime();
            service.evaluate();
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos);

            assertTrue(elapsedMs < 500, "evaluate() should return without waiting for slow channels");
            assertTrue(fastDelivered.await(2, TimeUnit.SECONDS), "healthy channel should still receive alert promptly");
        } finally {
            slowGate.countDown();
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    @Test
    void webhookAlertChannelPostsJsonPayloadAndAuthHeaderWhenEnabled() throws Exception {
        AtomicReference<String> receivedBody = new AtomicReference<>();
        AtomicReference<String> receivedToken = new AtomicReference<>();
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/hook", exchange -> {
            receivedBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            receivedToken.set(exchange.getRequestHeaders().getFirst("X-Alert-Token"));
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });
        server.start();
        try {
            String url = "http://127.0.0.1:" + server.getAddress().getPort() + "/hook";
            PolicyRepository policies = mock(PolicyRepository.class);
            when(policies.get(eq("monitoring-webhook"), eq(WebhookAlertPolicy.class), any()))
                    .thenReturn(new WebhookAlertPolicy(true, url, 2000, "secret-token-01"));

            var channel = new WebhookAlertChannel(policies, new ObjectMapper().findAndRegisterModules());
            var alert = new MonitoringService.Alert(
                    Instant.parse("2026-12-13T12:00:00Z"),
                    "GET /api/v1/orders",
                    "MAX_LATENCY_MS",
                    640.5,
                    500.0
            );
            channel.send(alert);

            assertNotNull(receivedBody.get());
            assertTrue(receivedBody.get().contains("\"endpoint\":\"GET /api/v1/orders\""));
            assertTrue(receivedBody.get().contains("\"metric\":\"MAX_LATENCY_MS\""));
            assertEquals("secret-token-01", receivedToken.get());
        } finally {
            server.stop(0);
        }
    }

    @Test
    void metricsTrackHttp400BoundaryMaxLatencyExactEndpointAndCooldown() {
        var clock = new MutableClock();
        var metrics = new ApiMetrics(clock);
        metrics.record("GET /api/orders", 399, 10_000_000);
        metrics.record("GET /api/orders", 400, 30_000_000);
        metrics.record("GET /api/shops", 200, 5_000_000);
        clock.advance(1);

        var orderSnapshot = metrics.snapshots().stream()
                .filter(s -> s.endpoint().equals("GET /api/orders"))
                .findFirst()
                .orElseThrow();
        assertEquals(2, orderSnapshot.tps());
        assertEquals(0.5, orderSnapshot.errorRate());
        assertEquals(20.0, orderSnapshot.averageLatencyMs());
        assertEquals(30.0, orderSnapshot.maxLatencyMs());

        var config = new MonitoringConfiguration();
        var service = new MonitoringService(
                metrics,
                List.of(config.tpsCondition(), config.maxLatencyCondition()),
                List.of(alert -> {}),
                mock(PolicyRepository.class)
        );
        service.configure(List.of(
                new MonitoringService.Rule("GET /api/orders", "MAX_LATENCY_MS", 25.0, 60, true)
        ));

        metrics.record("GET /api/orders", 200, 40_000_000);
        metrics.record("GET /api/shops", 200, 80_000_000);
        clock.advance(1);
        service.evaluate();

        assertEquals(1, service.dashboard().alerts().size());
        assertEquals("GET /api/orders", service.dashboard().alerts().get(0).endpoint());
        assertEquals("MAX_LATENCY_MS", service.dashboard().alerts().get(0).metric());

        clock.advance(1);
        metrics.record("GET /api/orders", 200, 45_000_000);
        clock.advance(1);
        service.evaluate();
        assertEquals(1, service.dashboard().alerts().size(), "cooldown should suppress repeated alert");

        clock.advance(59);
        metrics.record("GET /api/orders", 200, 50_000_000);
        clock.advance(1);
        service.evaluate();
        assertEquals(2, service.dashboard().alerts().size(), "alert should re-fire after cooldown expires");
        assertEquals(2, service.deliveryStats().dispatched());
    }
}
