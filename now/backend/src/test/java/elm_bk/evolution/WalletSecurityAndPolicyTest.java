package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.service.WalletService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:wallet_security;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=always",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class WalletSecurityAndPolicyTest {
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private WalletService wallets;
    @Autowired
    private EvolutionAdminService adminService;
    @Autowired
    private MockMvc mvc;

    @BeforeEach
    void seed() {
        for (String table : List.of("wallet_loan", "wallet_transaction", "virtual_wallet",
                "user_asset", "business", "users")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0),(2,'seller','unused',1,0),(3,'other_seller','unused',1,0)");
        jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price) VALUES(10,2,'主营餐厅',0,0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
    }

    @Test
    @WithMockUser(username = "seller", authorities = "BUSINESS")
    void merchantOwnerCanReadBusinessLedgerSummary() throws Exception {
        wallets.recharge(1L, new BigDecimal("200.00"), "merchant_sum_r1");
        wallets.payOrder(1L, 10L, 801L, new BigDecimal("88.00"));
        wallets.payOrder(1L, 10L, 802L, new BigDecimal("42.00"));
        wallets.completeOrder(801L);

        mvc.perform(get("/api/v1/wallet/business/10/summary"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.balance").value(88.0))
                .andExpect(jsonPath("$.data.withdrawablePrincipal").value(88.0))
                .andExpect(jsonPath("$.data.frozen").value(42.0));
    }

    @Test
    @WithMockUser(username = "other_seller", authorities = "BUSINESS")
    void nonOwnerMerchantIsBlockedFromReadingBusinessSummary() throws Exception {
        mvc.perform(get("/api/v1/wallet/business/10/summary"))
                .andExpect(status().isForbidden());
    }

    @Test
    void walletPolicyPrecisionGuardRejectsInvalidScaleAndAcceptsValidPolicy() {
        WalletPolicy badScale = new WalletPolicy(
                new BigDecimal("1000.005"), new BigDecimal("0.10"), new BigDecimal("0.10"),
                new BigDecimal("1000.00"), 30, new BigDecimal("0.0005")
        );
        assertThrows(APIException.class, () -> adminService.saveWalletPolicy(badScale));

        WalletPolicy badRateScale = new WalletPolicy(
                new BigDecimal("1000.00"), new BigDecimal("0.10125"), new BigDecimal("0.10"),
                new BigDecimal("1000.00"), 30, new BigDecimal("0.0005")
        );
        assertThrows(APIException.class, () -> adminService.saveWalletPolicy(badRateScale));

        WalletPolicy valid = new WalletPolicy(
                new BigDecimal("500.00"), new BigDecimal("0.08"), new BigDecimal("0.05"),
                new BigDecimal("2000.00"), 45, new BigDecimal("0.0004")
        );
        adminService.saveWalletPolicy(valid);
        assertEquals(new BigDecimal("500.00"), wallets.policy().rechargeThreshold());
        assertEquals(45, wallets.policy().graceDays());
    }
}
