package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.service.WalletService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:wallet_preview;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=always",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class WalletWithdrawalPreviewTest {
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private WalletService wallets;
    @Autowired
    private MockMvc mvc;

    @BeforeEach
    void seed() {
        for (String table : List.of("wallet_loan", "wallet_transaction", "virtual_wallet",
                "user_asset", "business", "users")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
    }

    @Test
    void domainPreviewMatchesActualWithdrawalWithoutMutatingWallet() {
        var wallet = new VirtualWallet(
                1L, new BigDecimal("1100.00"), BigDecimal.ZERO, new BigDecimal("100.00"),
                BigDecimal.ZERO, BigDecimal.ZERO, null, null
        );
        var policy = WalletPolicy.defaults();

        var preview = wallet.previewWithdrawal(new BigDecimal("400.00"), policy);
        assertEquals(new BigDecimal("1100.00"), wallet.getBalance());
        assertEquals(new BigDecimal("100.00"), wallet.getBonus());
        assertEquals(new BigDecimal("1000.00"), preview.withdrawablePrincipal());
        assertEquals(new BigDecimal("40.00"), preview.fee());
        assertEquals(new BigDecimal("40.00"), preview.reclaimedBonus());
        assertEquals(new BigDecimal("360.00"), preview.netReceived());
        assertEquals(new BigDecimal("660.00"), preview.remainingBalance());
        assertEquals(new BigDecimal("60.00"), preview.remainingBonus());

        var settled = wallet.withdraw(new BigDecimal("400.00"), policy);
        assertEquals(preview.fee(), settled.fee());
        assertEquals(preview.reclaimedBonus(), settled.reclaimedBonus());
        assertEquals(preview.netReceived(), settled.received());
        assertEquals(preview.remainingBalance(), wallet.getBalance());
        assertEquals(preview.remainingBonus(), wallet.getBonus());

        assertThrows(APIException.class, () -> wallet.previewWithdrawal(new BigDecimal("600.01"), policy));
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void zeroNetWithdrawalRejectsPreviewAndDirectSubmissionWithoutDebitingWallet() throws Exception {
        wallets.recharge(1L, new BigDecimal("1000.00"), "tiny_withdraw_seed");

        mvc.perform(get("/api/v1/wallet/withdraw/preview").param("amount", "0.01"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PARAM_VERIFIED_FAILED"));
        mvc.perform(post("/api/v1/wallet/withdraw").contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"amount":0.01,"requestKey":"tiny_withdraw_try",
                                 "expectedNetReceived":0,"expectedReclaimedBonus":0.01}
                                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("PARAM_VERIFIED_FAILED"));

        var wallet = wallets.snapshot("USER", 1L).wallet();
        assertEquals(new BigDecimal("1100.00"), wallet.getBalance());
        assertEquals(new BigDecimal("100.00"), wallet.getBonus());
        assertEquals(1, jdbc.queryForObject("SELECT COUNT(*) FROM wallet_transaction", Integer.class));
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void withdrawPreviewEndpointCalculatesWithoutCreatingTransactions() throws Exception {
        wallets.recharge(1L, new BigDecimal("1000.00"), "preview_seed_01");

        mvc.perform(get("/api/v1/wallet/withdraw/preview").param("amount", "400"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.requestedAmount").value(400.0))
                .andExpect(jsonPath("$.data.withdrawablePrincipal").value(1000.0))
                .andExpect(jsonPath("$.data.fee").value(40.0))
                .andExpect(jsonPath("$.data.reclaimedBonus").value(40.0))
                .andExpect(jsonPath("$.data.netReceived").value(360.0))
                .andExpect(jsonPath("$.data.remainingBalance").value(660.0))
                .andExpect(jsonPath("$.data.remainingBonus").value(60.0));

        assertEquals(1, jdbc.queryForObject("SELECT COUNT(*) FROM wallet_transaction", Integer.class));
    }
}
