package elm_bk.evolution;

import elm_bk.monitoring.MonitoringService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.test.context.support.WithMockUser;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WithMockUser(authorities = "ADMIN")
class AdminOperationsJourneyTest extends EvolutionFixture {
    private static final String BASE = "/api/v1/admin/evolution";
    private static final String EVENTS = BASE + "/events";
    private static final String ALERTS = BASE + "/monitoring-rules";
    private static final String PRODUCT = """
            {"name":"餐具","pointsCost":%s,"stock":%s,"enabled":true,
             "original":{"name":"餐具","pointsCost":%s,"stock":%s,"enabled":true}}
            """;
    @Autowired MonitoringService monitoring;
    @Autowired PolicyRepository policies;

    private long failed(String key) {
        jdbc.update("""
                INSERT INTO points_event(user_id,source,event_key,amount,status,attempts,last_error)
                VALUES(1,'ACTIVITY',?,0,'FAILED',10,'待重试')
                """, key);
        return jdbc.queryForObject("SELECT id FROM points_event WHERE event_key=?", Long.class, key);
    }

    @Test
    void olderFailuresRemainReachableAndCanBeRetriedOnce() throws Exception {
        long first = failed("first");
        long middle = failed("middle");
        long last = failed("last");
        for (int i = 0; i < 100; i++) {
            jdbc.update("""
                    INSERT INTO points_event(user_id,source,event_key,amount,status)
                    VALUES(1,'ACTIVITY',?,0,'DONE')
                    """, "done-" + i);
        }
        mvc.perform(get(EVENTS)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(100))
                .andExpect(jsonPath("$.data[0].eventKey").value("done-99"));
        mvc.perform(get(EVENTS + "/page?status=FAILED&limit=2"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items[0].id").value(last))
                .andExpect(jsonPath("$.data.items[1].id").value(middle))
                .andExpect(jsonPath("$.data.nextBeforeId").value(middle))
                .andExpect(jsonPath("$.data.hasMore").value(true));
        failed("arrived-during-pagination");
        mvc.perform(get(EVENTS + "/page?status=FAILED&limit=2&beforeId=" + middle))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(1))
                .andExpect(jsonPath("$.data.items[0].id").value(first))
                .andExpect(jsonPath("$.data.hasMore").value(false));
        mvc.perform(post(EVENTS + "/" + first + "/retry")).andExpect(status().isOk());
        mvc.perform(post(EVENTS + "/" + first + "/retry")).andExpect(status().isConflict());
        mvc.perform(get(EVENTS + "/page?status=PENDING"))
                .andExpect(jsonPath("$.data.items[0].id").value(first))
                .andExpect(jsonPath("$.data.items[0].attempts").value(0));
        mvc.perform(get(EVENTS + "/page?status=FAILED&beforeId=" + middle))
                .andExpect(jsonPath("$.data.items").isEmpty());
    }

    @Test
    void badFiltersAndNonPositiveCursorsAreRejected() throws Exception {
        mvc.perform(get(EVENTS + "/page?status=UNKNOWN")).andExpect(status().isBadRequest());
        mvc.perform(get(EVENTS + "/page?beforeId=0")).andExpect(status().isBadRequest());
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void eventPageIsOnlyForAdmins() throws Exception {
        mvc.perform(get(EVENTS + "/page?status=FAILED")).andExpect(status().isForbidden());
    }

    @Test
    void missingAlertSettingsCannotReplaceActiveRulesAndZeroAndFalseAreExplicit() throws Exception {
        var prior = monitoring.rules();
        try {
            String body = """
                    {"rules":[{"endpoint":"*","metric":"TPS","threshold":25,"cooldownSeconds":60,"enabled":true}]}
                    """;
            mvc.perform(put(ALERTS).contentType("application/json").content(body)).andExpect(status().isOk());
            var saved = monitoring.rules();
            for (String invalid : new String[]{
                    body.replace("\"threshold\":25,", ""), body.replace(",\"enabled\":true", ""),
                    body.replace("25", "null"), body.replace("true", "null"), body.replace("60", "60.5")
            }) {
                mvc.perform(put(ALERTS).contentType("application/json").content(invalid))
                        .andExpect(status().isBadRequest());
                assertEquals(saved, monitoring.rules());
                assertArrayEquals(saved.toArray(), policies.get("monitoring", MonitoringService.Rule[].class, null));
            }
            mvc.perform(put(ALERTS).contentType("application/json")
                            .content(body.replace("25", "0").replace("true", "false")))
                    .andExpect(status().isOk());
            monitoring.load();
            assertEquals(0, monitoring.rules().get(0).threshold());
            assertFalse(monitoring.rules().get(0).enabled());
        } finally {
            monitoring.configure(prior);
        }
    }

    @Test
    void fractionalPointsPerYuanCannotChangeTheOrderDiscount() throws Exception {
        var previous = points.policy();
        mvc.perform(put(BASE + "/points-policy").contentType("application/json")
                        .content("{\"pointsPerYuan\":10.9,\"maxDiscountRate\":0.20}"))
                .andExpect(status().isBadRequest());
        assertEquals(previous, points.policy());
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void redemptionDoesNotRoundTheConfirmedCost() throws Exception {
        points.award(1, 200, 30, "ACTIVITY", "fractional_cost", "活动");
        mvc.perform(post("/api/v1/points/redemptions").contentType("application/json").content("""
                {"productId":30,"addressId":20,"requestKey":"fractional_order",
                 "expectedPointsCost":100.9,"expectedProductName":"餐具"}
                """)).andExpect(status().isBadRequest());
        assertEquals(200, points.snapshot(1).available());
        assertEquals(1, mall.products(false).get(0).stock());
        assertTrue(mall.history(1).isEmpty());
    }

    @ParameterizedTest
    @ValueSource(strings = {"99.9,1,100,1", "100,0.9,100,1", "100,1,100.9,1", "100,1,100,1.9"})
    void fractionalProductFieldsAndOriginalValuesCannotBeTruncated(String values) throws Exception {
        String body = PRODUCT.formatted((Object[]) values.split(","));
        mvc.perform(put(BASE + "/products/30").contentType("application/json").content(body))
                .andExpect(status().isBadRequest());
        mvc.perform(post(BASE + "/products").contentType("application/json").content(body))
                .andExpect(status().isBadRequest());
        assertEquals(1, mall.products(true).size());
        assertEquals(1, mall.products(true).get(0).stock());
        assertEquals(100, mall.products(true).get(0).pointsCost());
    }
}
