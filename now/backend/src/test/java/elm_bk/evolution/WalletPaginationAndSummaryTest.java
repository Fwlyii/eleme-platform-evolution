package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.service.MembershipService;
import elm_bk.wallet.domain.WalletOwnerType;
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

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:wallet_pagination;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=always",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class WalletPaginationAndSummaryTest {
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private WalletService wallets;
    @Autowired
    private MembershipService memberships;
    @Autowired
    private MockMvc mvc;

    @BeforeEach
    void seed() {
        for (String table : List.of("loyalty_profile", "loyalty_reward_claim", "wallet_loan",
                "wallet_transaction", "virtual_wallet", "points_batch", "points_operation",
                "points_account", "user_asset", "business", "users")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0),(2,'seller','unused',1,0)");
        jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price) VALUES(10,2,'测试餐厅',0,0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
    }

    @Test
    void loanStatusIsAppliedBeforeLimitAndOnEveryCursorPage() {
        memberships.activate(1L, MembershipLevel.SILVER);
        for (long id = 901; id <= 904; id++) {
            wallets.payOrder(1L, 10L, id, BigDecimal.TEN);
        }
        jdbc.update("UPDATE wallet_loan SET due_date=? WHERE payment_key IN ('ORDER:901','ORDER:903')",
                java.time.LocalDate.now().minusDays(1));
        jdbc.update("UPDATE wallet_loan SET due_date=? WHERE payment_key='ORDER:902'", java.time.LocalDate.now());

        var first = wallets.loans(1L, "OVERDUE", null, 1);
        assertEquals("ORDER:903", first.get(0).paymentKey());
        var next = wallets.loans(1L, "OVERDUE", first.get(0).id(), 1);
        assertEquals("ORDER:901", next.get(0).paymentKey());
        assertEquals("ORDER:902", wallets.loans(1L, "PENDING", first.get(0).id(), 1).get(0).paymentKey());
        assertTrue(wallets.loans(1L, "REPAID", null, 1).isEmpty());
    }

    @Test
    void cursorPaginationTraversesTransactionsAndFiltersByType() {
        wallets.recharge(1L, new BigDecimal("100.00"), "wallet_pg_r1");
        wallets.recharge(1L, new BigDecimal("200.00"), "wallet_pg_r2");
        wallets.withdraw(WalletOwnerType.USER, 1L, new BigDecimal("50.00"), "wallet_pg_w1");
        wallets.recharge(1L, new BigDecimal("300.00"), "wallet_pg_r3");

        var first = wallets.historyPage(WalletOwnerType.USER, 1L, null, null, 2);
        assertEquals(2, first.items().size());
        assertTrue(first.hasMore());
        assertNotNull(first.nextBeforeId());

        var second = wallets.historyPage(WalletOwnerType.USER, 1L, null, first.nextBeforeId(), 2);
        assertEquals(2, second.items().size());
        assertFalse(second.hasMore());
        assertNull(second.nextBeforeId());
        assertTrue(first.items().get(1).id() > second.items().get(0).id());

        var filtered = wallets.historyPage(WalletOwnerType.USER, 1L, "WITHDRAW", null, 10);
        assertEquals(1, filtered.items().size());
        assertEquals("WITHDRAW", filtered.items().get(0).type());
        assertFalse(filtered.hasMore());

        assertThrows(APIException.class,
                () -> wallets.historyPage(WalletOwnerType.USER, 1L, "UNKNOWN_OP", null, 10));
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void summaryAndFilteredLoanEndpointsExposeConsistentBalances() throws Exception {
        memberships.activate(1L, MembershipLevel.SILVER);
        wallets.recharge(1L, new BigDecimal("1000.00"), "wallet_sum_r1");
        wallets.payOrder(1L, 10L, 901L, new BigDecimal("1200.00"));

        mvc.perform(get("/api/v1/wallet/summary"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.balance").value(0.0))
                .andExpect(jsonPath("$.data.bonus").value(0.0))
                .andExpect(jsonPath("$.data.withdrawablePrincipal").value(0.0))
                .andExpect(jsonPath("$.data.debt").value(100.0))
                .andExpect(jsonPath("$.data.totalDue").value(100.0))
                .andExpect(jsonPath("$.data.availableCredit").value(900.0));

        mvc.perform(get("/api/v1/wallet/loans").param("status", "PENDING"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].status").value("PENDING"));

        mvc.perform(get("/api/v1/wallet/loans").param("status", "REPAID"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(0));

        mvc.perform(get("/api/v1/wallet/transactions/page").param("limit", "1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(1))
                .andExpect(jsonPath("$.data.hasMore").value(true));
    }
}
