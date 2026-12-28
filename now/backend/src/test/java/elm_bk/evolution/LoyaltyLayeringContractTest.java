package elm_bk.evolution;

import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.service.MembershipService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:loyalty_contract;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=always",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class LoyaltyLayeringContractTest {
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private MembershipService memberships;
    @Autowired
    private MockMvc mvc;

    @BeforeEach
    void seed() {
        for (String table : List.of("loyalty_profile", "loyalty_reward_claim", "membership_purchase",
                "points_lottery_draw", "points_promotion", "points_batch", "points_operation",
                "points_account", "user_asset", "users")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0),(2,'admin','unused',1,0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void loyaltyLotteryRecordsAndStatusReturnTypedPayloads() throws Exception {
        memberships.activate(1L, MembershipLevel.SILVER);
        memberships.draw(1L, "loyalty_draw_0001");

        mvc.perform(get("/api/v1/loyalty/membership"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.level").value("SILVER"))
                .andExpect(jsonPath("$.data.remainingDraws").value(0));

        mvc.perform(get("/api/v1/loyalty/lottery/records"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].requestKey").value("loyalty_draw_0001"));
    }

    @Test
    @WithMockUser(username = "admin", authorities = "ADMIN")
    void loyaltyAdminSettingsAndPoliciesReturnStructuredObjects() throws Exception {
        mvc.perform(get("/api/v1/admin/evolution/optional/settings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.loyalty.tiers.length()").value(4))
                .andExpect(jsonPath("$.data.warning.daysAhead").isNumber());

        mvc.perform(get("/api/v1/admin/evolution/policies"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.wallet.rechargeThreshold").isNumber())
                .andExpect(jsonPath("$.data.points.pointsPerYuan").isNumber());
    }
}
