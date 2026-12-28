package elm_bk.evolution;

import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.service.PointsEventService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.test.context.support.WithMockUser;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WithMockUser(authorities = "ADMIN")
class RuleConfigurationJourneyTest extends EvolutionFixture {
    private static final String WALLET = "/api/v1/admin/evolution/wallet-policy";
    private static final String RULES = "/api/v1/admin/evolution/points-rules";
    private static final String WALLET_BODY = """
            {"rechargeThreshold":1000,"rewardRate":0.1,"withdrawalFeeRate":0.1,
             "memberCreditLimit":1000,"dailyInterestRate":0.0005%s}
            """;
    private static final String RULE_BODY = """
            {"name":"积分配置测试","source":"%s","pointsPerYuan":%s,"fixedPoints":80,
             "minimumAmount":%s,"validityDays":30,"priority":99,"enabled":true}
            """;

    @Autowired PointsEventService processor;
    @Autowired PointsEventRepository events;

    @ParameterizedTest
    @ValueSource(strings = {"", ",\"graceDays\":null", ",\"graceDays\":0.5", ",\"graceDays\":-1", ",\"graceDays\":366"})
    void invalidGracePeriodDoesNotChangeSavedPolicy(String field) throws Exception {
        mvc.perform(put(WALLET).contentType("application/json").content(WALLET_BODY.formatted(",\"graceDays\":45")))
                .andExpect(status().isOk());
        mvc.perform(put(WALLET).contentType("application/json").content(WALLET_BODY.formatted(field)))
                .andExpect(status().isBadRequest());
        assertEquals(45, wallets.policy().graceDays());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 365})
    void explicitGracePeriodBoundsAreValid(int days) throws Exception {
        mvc.perform(put(WALLET).contentType("application/json").content(WALLET_BODY.formatted(",\"graceDays\":" + days)))
                .andExpect(status().isOk());
        assertEquals(days, wallets.policy().graceDays());
    }

    @ParameterizedTest
    @ValueSource(strings = {"ACTIVITY", "REVIEW"})
    void fixedRewardsCannotBeMadeUnreachableByAnAmountThreshold(String source) throws Exception {
        String invalid = RULE_BODY.formatted(source, "0", "1");
        mvc.perform(post(RULES).contentType("application/json").content(invalid))
                .andExpect(status().isBadRequest());
        assertEquals(1, rules.rules().size());
        mvc.perform(post(RULES).contentType("application/json").content(RULE_BODY.formatted(source, "0", "0")))
                .andExpect(status().isOk());
        long id = rules.rules().get(0).id();
        mvc.perform(put(RULES + "/" + id).contentType("application/json").content(invalid))
                .andExpect(status().isBadRequest());
        processor.enqueue(1, source, "CONFIG_" + source, BigDecimal.ZERO);
        processor.process(events.nextId());
        assertEquals(80, points.snapshot(1).available());
    }

    @ParameterizedTest
    @ValueSource(strings = {"\"fixedPoints\":80,", "\"priority\":99,", ",\"enabled\":true"})
    void incompleteEditCannotZeroARewardChangePriorityOrDisableARule(String field) throws Exception {
        String body = RULE_BODY.formatted("REVIEW", "0", "0");
        mvc.perform(post(RULES).contentType("application/json").content(body)).andExpect(status().isOk());
        var before = rules.rules().get(0);
        mvc.perform(put(RULES + "/" + before.id()).contentType("application/json").content(body.replace(field, "")))
                .andExpect(status().isBadRequest());
        assertEquals(before, rules.rules().get(0));
    }

    @ParameterizedTest
    @ValueSource(strings = {"fixedPoints", "priority", "validityDays"})
    void fractionalCountersCannotBeTruncated(String field) throws Exception {
        String body = RULE_BODY.formatted("ORDER", "1", "0")
                .replaceFirst("(\"" + field + "\":)\\d+", "$1" + "3.5");
        mvc.perform(post(RULES).contentType("application/json").content(body))
                .andExpect(status().isBadRequest());
        assertEquals(1, rules.rules().size());
    }

    @Test
    void excessivePrecisionCannotSilentlyRoundAnOrderRule() throws Exception {
        long id = rules.rules().get(0).id();
        mvc.perform(post(RULES).contentType("application/json").content(RULE_BODY.formatted("ORDER", "0.12345", "20")))
                .andExpect(status().isBadRequest());
        mvc.perform(put(RULES + "/" + id).contentType("application/json")
                .content(RULE_BODY.formatted("ORDER", "0.1234", "20.004")))
                .andExpect(status().isBadRequest());
        assertEquals(1, rules.rules().size());
        assertEquals(0, rules.rules().get(0).minimumAmount().signum());
        assertEquals(0, BigDecimal.ONE.compareTo(rules.rules().get(0).pointsPerYuan()));
    }

    @Test
    void representableRatesAndAmountsAreStoredExactly() throws Exception {
        mvc.perform(post(RULES).contentType("application/json")
                .content(RULE_BODY.formatted("ORDER", "0.12340", "20.010")))
                .andExpect(status().isOk());
        var saved = rules.rules().get(0);
        assertEquals(0, new BigDecimal("0.1234").compareTo(saved.pointsPerYuan()));
        assertEquals(0, new BigDecimal("20.01").compareTo(saved.minimumAmount()));
    }
}
