package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.LoyaltyPolicy;
import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.repository.ExpiryNoticeRepository;
import elm_bk.wallet.domain.WalletPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.test.context.support.WithMockUser;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WithMockUser(username = "buyer", authorities = "USER")
class QuoteAndStockJourneyTest extends EvolutionFixture {
    private static final String PRODUCTS = "/api/v1/admin/evolution/products/30";
    private static final String REDEEM = "/api/v1/points/redemptions";
    private static final String MEMBERSHIP = "/api/v1/loyalty/membership";
    private static final String RECHARGE = "/api/v1/wallet/recharge";

    @Test
    @WithMockUser(username = "admin", authorities = "ADMIN")
    void staleAdminFormCannotRestockASoldOutItem() throws Exception {
        points.award(1, 500, 30, "ACTIVITY", "stock_grant", "活动");
        mall.redeem(1, 30, 20, "stock_redeem_1");
        mvc.perform(put(PRODUCTS).contentType("application/json").content(editBody(1, 1)))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PRODUCT_CHANGED"));
        assertEquals(0, stock());
        assertThrows(APIException.class, () -> mall.redeem(1, 30, 20, "stock_redeem_2"));
        assertEquals(1, mall.history(1).size());
        assertEquals(400, points.snapshot(1).available());

        mvc.perform(put(PRODUCTS).contentType("application/json").content(editBody(0, 2)))
                .andExpect(status().isOk());
        assertEquals(2, stock());
        assertEquals("餐具套装", mall.products(true).get(0).name());
    }

    @Test
    @WithMockUser(username = "admin", authorities = "ADMIN")
    void missingOrStaleOriginalCannotOverwriteAnotherEditorsPriceOrListing() throws Exception {
        mvc.perform(put(PRODUCTS).contentType("application/json").content("""
                {"id":30,"name":"旧表单","pointsCost":100,"stock":9,"enabled":true}
                """)).andExpect(status().isConflict());
        changeProduct("餐具", 180);
        mvc.perform(put(PRODUCTS).contentType("application/json").content(editBody(1, 1)))
                .andExpect(status().isConflict());
        assertEquals(180, mall.products(true).get(0).pointsCost());
        changeProduct("餐具", 100);
        adminService.deleteProduct(30);
        mvc.perform(put(PRODUCTS).contentType("application/json").content(editBody(1, 1)))
                .andExpect(status().isConflict());
        assertTrue(mall.products(false).isEmpty());
    }

    @Test
    @WithMockUser(username = "admin", authorities = "ADMIN")
    void missingProductFieldsCannotSilentlyClearStockOrDisableListing() throws Exception {
        String request = editBody(1, 1);
        for (String field : List.of("\"stock\":1,", "\"enabled\":true,")) {
            mvc.perform(put(PRODUCTS).contentType("application/json").content(request.replaceFirst(field, "")))
                    .andExpect(status().isBadRequest());
            assertEquals(1, stock());
            assertEquals("餐具", mall.products(false).get(0).name());
        }
    }

    @Test
    void soldOutAndDelistedItemsTellTheClientToRefreshAndKeepPointsIntact() throws Exception {
        points.award(1, 500, 30, "ACTIVITY", "grant_stock", "活动");
        String body = """
                {"productId":30,"addressId":20,"requestKey":"check_availability",
                 "expectedPointsCost":100,"expectedProductName":"餐具"}
                """;
        for (int stock : List.of(0, 1)) {
            jdbc.update("UPDATE points_product SET stock=?, enabled=? WHERE id=30", stock, stock == 0);
            mvc.perform(post(REDEEM).contentType("application/json").content(body))
                    .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("PRODUCT_UNAVAILABLE"));
            assertEquals(500, points.snapshot(1).available());
            assertEquals(stock, stock());
            assertTrue(mall.history(1).isEmpty());
        }
    }

    private String editBody(int original, int next) {
        return """
                {"name":"餐具套装","pointsCost":100,"stock":%d,"enabled":true,
                 "original":{"name":"餐具","pointsCost":100,"stock":%d,"enabled":true}}
                """.formatted(next, original);
    }

    private int stock() {
        return jdbc.queryForObject("SELECT stock FROM points_product WHERE id=30", Integer.class);
    }

    private void changeProduct(String name, int price) {
        var item = mall.products(true).get(0);
        var original = new EvolutionAdminService.ProductState(item.name(), item.pointsCost(), item.stock(), item.enabled());
        adminService.saveProduct(30L, new EvolutionAdminService.ProductRequest(30L, name, price, item.stock(), true, original));
    }

    @Test
    void priceAndNameChangesRequireConfirmationBeforeRedemption() throws Exception {
        points.award(1, 500, 30, "ACTIVITY", "grant_product", "活动");
        changeProduct("餐具", 180);
        String request = """
                {"productId":30,"addressId":20,"requestKey":"check_product",
                 "expectedPointsCost":%d,"expectedProductName":"%s"}
                """;
        for (String stale : List.of(request.formatted(100, "餐具"), request.formatted(180, "旧名称"))) {
            mvc.perform(post(REDEEM).contentType("application/json").content(stale))
                    .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("QUOTE_CHANGED"));
            assertEquals(500, points.snapshot(1).available());
            assertEquals(1, stock());
            assertTrue(mall.history(1).isEmpty());
        }
        for (int i = 0; i < 2; i++) {
            mvc.perform(post(REDEEM).contentType("application/json").content(request.formatted(180, "餐具")))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.data.pointsCost").value(180));
            if (i == 0) changeProduct("新商品", 200);
        }
        assertEquals(320, points.snapshot(1).available());
        assertEquals(0, stock());
        assertEquals(1, mall.history(1).size());
    }

    @Test
    void membershipRepricingDoesNotDebitOrActivateUntilConfirmed() throws Exception {
        wallets.recharge(1, new BigDecimal("100.00"), "membership_initial");
        var old = memberships.policy();
        var tiers = old.tiers().stream().map(t -> t.level() != MembershipLevel.SILVER ? t :
                new LoyaltyPolicy.Tier(t.level(), t.name(), new BigDecimal("19.90"), t.creditLimit(),
                        t.pointsPerYuan(), t.signupPoints(), t.monthlyDraws(), t.behaviorPoints(), t.birthdayPoints()))
                .toList();
        memberships.configure(new LoyaltyPolicy(tiers, old.rewardValidityDays(), old.lotteryValidityDays(), old.prizes()));
        String request = """
                {"level":"SILVER","requestKey":"check_membership","expectedPrice":%s}
                """;
        mvc.perform(post(MEMBERSHIP).contentType("application/json").content(request.formatted("9.90")))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("QUOTE_CHANGED"));
        assertEquals(MembershipLevel.NORMAL, memberships.status(1).level());
        assertEquals(new BigDecimal("100.00"), wallets.snapshot("USER", 1).wallet().getBalance());
        assertEquals(0, points.snapshot(1).available());
        for (int i = 0; i < 2; i++) {
            mvc.perform(post(MEMBERSHIP).contentType("application/json").content(request.formatted("19.9")))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.data.level").value("SILVER"));
            if (i == 0) memberships.configure(old);
        }
        assertEquals(new BigDecimal("80.10"), wallets.snapshot("USER", 1).wallet().getBalance());
        assertEquals(1, jdbc.queryForObject("SELECT COUNT(*) FROM membership_purchase", Integer.class));
    }

    @Test
    void bothRechargePathsRequireTheCurrentBonusAndDeduplicateAfterSuccess() throws Exception {
        mvc.perform(get(RECHARGE + "/preview").param("amount", "1000"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.reward").value(100));
        var old = wallets.policy();
        adminService.saveWalletPolicy(new WalletPolicy(old.rechargeThreshold(), new BigDecimal("0.05"),
                old.withdrawalFeeRate(), old.memberCreditLimit(), old.graceDays(), old.dailyInterestRate()));
        String request = """
                {"amount":1000,"requestKey":"check_reward_1","expectedBonus":%d}
                """;
        mvc.perform(post(RECHARGE).contentType("application/json").content(request.formatted(100)))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("QUOTE_CHANGED"));
        mvc.perform(post("/api/v1/assets/recharge").param("amount", "1000").param("requestKey", "check_reward_1")
                        .param("expectedBonus", "100"))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("QUOTE_CHANGED"));
        assertTrue(wallets.history("USER", 1, 10).isEmpty());
        mvc.perform(get(RECHARGE + "/preview").param("amount", "1000"))
                .andExpect(jsonPath("$.data.reward").value(50));
        mvc.perform(post(RECHARGE).contentType("application/json").content(request.formatted(50)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.wallet.balance").value(1050));
        adminService.saveWalletPolicy(old);
        mvc.perform(post("/api/v1/assets/recharge").param("amount", "1000").param("requestKey", "check_reward_1")
                        .param("expectedBonus", "50"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.balance").value(1050));
        assertEquals(1, wallets.history("USER", 1, 10).size());
    }

    @Test
    void moneyAndPointsRequestsRejectMissingConfirmations() throws Exception {
        mvc.perform(post(RECHARGE).contentType("application/json").content("""
                {"amount":1000,"requestKey":"missing_bonus"}
                """)).andExpect(status().isBadRequest());
        mvc.perform(post(REDEEM).contentType("application/json").content("""
                {"productId":30,"addressId":20,"requestKey":"missing_cost"}
                """)).andExpect(status().isBadRequest());
        mvc.perform(post(MEMBERSHIP).contentType("application/json").content("""
                {"level":"SILVER","requestKey":"missing_price"}
                """)).andExpect(status().isBadRequest());
    }

    @Test
    void spentPointsAreNotUsedInAnExpiryReminder(@Autowired ExpiryNoticeRepository notices) {
        points.award(1, 100, 1, "ACTIVITY", "reminder_check", "活动");
        var now = LocalDateTime.now();
        var old = notices.findDue(now, now.plusDays(3), 10).get(0);
        points.consume(1, 50, "ORDER:715", "消费");
        assertFalse(notices.claim(old));
        var current = notices.findDue(now, now.plusDays(3), 10).get(0);
        assertEquals(50, current.remaining());
        assertTrue(notices.claim(current));
        assertFalse(notices.claim(current));
    }
}
