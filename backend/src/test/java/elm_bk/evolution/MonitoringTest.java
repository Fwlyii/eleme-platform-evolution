package elm_bk.evolution;

import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.monitoring.*;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class MonitoringTest {
    @Test
    void filterGroupsResourceIdsAndBoundsUnknownRoutesAndMethods() throws Exception {
        var clock=new MutableClock();var metrics=new ApiMetrics(clock);var filter=new ApiMetricsFilter(metrics);
        for(String id:List.of("1","2")) {
            var request=new org.springframework.mock.web.MockHttpServletRequest("GET","/api/orders/"+id);
            filter.doFilter(request,new org.springframework.mock.web.MockHttpServletResponse(),(incoming,outgoing)->
                    incoming.setAttribute(org.springframework.web.servlet.HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,"/api/orders/{id}"));
        }
        var unknown=new org.springframework.mock.web.MockHttpServletRequest("UNSUPPORTED","/api/missing");
        filter.doFilter(unknown,new org.springframework.mock.web.MockHttpServletResponse(),(incoming,outgoing)->{
            incoming.setAttribute(org.springframework.web.servlet.HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,"/**");
            ((jakarta.servlet.http.HttpServletResponse)outgoing).setStatus(404);
        });
        clock.advance(1);
        assertEquals(2,metrics.snapshots().size());
        assertEquals(2,metrics.snapshots().get(0).totalRequests());
        assertEquals("OTHER /api/UNMATCHED",metrics.snapshots().get(1).endpoint());
        assertEquals(1,metrics.snapshots().get(1).totalErrors());
    }

    @Test
    void completedSecondTpsAndWindowExpireWithoutLosingCumulativeTotals() {
        var clock=new MutableClock();var metrics=new ApiMetrics(clock);
        metrics.record("GET /api/orders/{id}",200,10000000);
        metrics.record("GET /api/orders/{id}",500,30000000);
        clock.advance(1);
        var snapshot=metrics.snapshots().get(0);
        assertEquals(2,snapshot.tps());assertEquals(.5,snapshot.errorRate());assertEquals(20,snapshot.averageLatencyMs());
        clock.advance(61);snapshot=metrics.snapshots().get(0);
        assertEquals(0,snapshot.tps());assertEquals(0,snapshot.peakTps());assertEquals(2,snapshot.totalRequests());
    }

    @Test
    void currentTrafficDoesNotRemoveTheOldestOfSixtyCompletedSeconds() {
        var clock=new MutableClock();var metrics=new ApiMetrics(clock);
        metrics.record("GET /api/test",500,30000000);
        clock.advance(60);
        metrics.record("GET /api/test",200,10000000);
        var snapshot=metrics.snapshots().get(0);
        assertEquals(1,snapshot.history().get(0));
        assertEquals(1.0/60,snapshot.averageTps());
        assertEquals(1,snapshot.errorRate());
        assertEquals(30,snapshot.averageLatencyMs());
        clock.advance(1);
        snapshot=metrics.snapshots().get(0);
        assertEquals(1,snapshot.tps());
        assertEquals(0,snapshot.errorRate());
        assertEquals(10,snapshot.averageLatencyMs());
    }

    @Test
    void alertUsesStrictThresholdAndCooldownAndAllowsAdditionalChannels() {
        var clock=new MutableClock();var metrics=new ApiMetrics(clock);var channel=mock(AlertChannel.class);
        AlertCondition condition=new AlertCondition(){public String metric(){return "TPS";}public double value(ApiMetrics.Snapshot snapshot){return snapshot.tps();}};
        var service=new MonitoringService(metrics,List.of(condition),List.of(channel),mock(PolicyRepository.class));
        service.configure(List.of(new MonitoringService.Rule("*","TPS",1,60,true)));
        metrics.record("GET /api/test",200,1);clock.advance(1);service.evaluate();
        assertTrue(service.dashboard().alerts().isEmpty());
        metrics.record("GET /api/test",200,1);metrics.record("GET /api/test",200,1);clock.advance(1);
        service.evaluate();service.evaluate();
        assertEquals(1,service.dashboard().alerts().size());verify(channel,times(1)).send(any());
    }

    @Test
    void standaloneServerServesHtmlAndJsonOnItsOwnPort() throws Exception {
        var monitoring=mock(MonitoringService.class);
        when(monitoring.dashboard()).thenReturn(new MonitoringService.Dashboard(Instant.now(),List.of(),List.of(),List.of()));
        var server=new SimpleHttpServer(monitoring,new ObjectMapper().findAndRegisterModules());
        ReflectionTestUtils.setField(server,"host","127.0.0.1");ReflectionTestUtils.setField(server,"port",0);
        server.start();
        try {
            var client=HttpClient.newHttpClient();
            var html=client.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+server.port()+"/apistat")).build(),HttpResponse.BodyHandlers.ofString());
            assertEquals(200,html.statusCode());assertTrue(html.body().contains("API 运行监控"));
            var json=client.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+server.port()+"/apistat/data")).build(),HttpResponse.BodyHandlers.ofString());
            assertEquals(200,json.statusCode());assertTrue(json.body().contains("\"endpoints\":[]"));
        }finally{server.stop();}
    }

    private static class MutableClock extends Clock {
        private Instant current=Instant.parse("2026-11-16T00:00:00Z");
        void advance(long seconds){current=current.plusSeconds(seconds);}
        public ZoneId getZone(){return ZoneOffset.UTC;}
        public Clock withZone(ZoneId zone){return this;}
        public Instant instant(){return current;}
    }

    @Test
    void delayedEvaluationChecksSkippedSecondsAndIsolatesFailingChannels() {
        var clock = new MutableClock();
        var metrics = new ApiMetrics(clock);
        AlertChannel broken = alert -> { throw new IllegalStateException("simulated channel failure"); };
        var healthy = mock(AlertChannel.class);
        var service = new MonitoringService(metrics, List.of(new MonitoringConfiguration().tpsCondition()),
                List.of(broken, healthy), mock(PolicyRepository.class));
        service.configure(List.of(new MonitoringService.Rule("*", "TPS", 1, 1, true)));
        metrics.record("GET /api/test", 200, 1);
        metrics.record("GET /api/test", 200, 1);
        clock.advance(3);
        service.evaluate();
        assertEquals(0, service.dashboard().endpoints().get(0).tps());
        assertEquals(2, service.dashboard().alerts().get(0).actual());
        clock.advance(2);
        service.evaluate();
        verify(healthy, times(1)).send(any());
    }
}
