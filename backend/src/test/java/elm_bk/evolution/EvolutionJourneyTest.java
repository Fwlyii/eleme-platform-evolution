package elm_bk.evolution;

import elm_bk.entity.Order;
import elm_bk.exception.APIException;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsEventRepository;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.*;
import elm_bk.service.OrderSettlementService;
import elm_bk.wallet.service.WalletService;
import elm_bk.loyalty.domain.*;
import elm_bk.loyalty.service.*;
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
import java.time.LocalDateTime;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties={
        "spring.datasource.url=${evolution.test.jdbc-url:jdbc:h2:mem:evolution;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000}",
        "spring.datasource.driver-class-name=${evolution.test.jdbc-driver:org.h2.Driver}",
        "spring.datasource.username=${evolution.test.jdbc-user:sa}", "spring.datasource.password=${evolution.test.jdbc-password:}",
        "spring.sql.init.mode=${evolution.test.init-mode:always}",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class EvolutionJourneyTest {
    @Autowired JdbcTemplate jdbc;
    @Autowired WalletService wallets;
    @Autowired PointsService points;
    @Autowired PointsRepository rules;
    @Autowired PointsEventService eventService;
    @Autowired PointsEventRepository events;
    @Autowired PointsMallService mall;
    @Autowired OrderSettlementService settlement;
    @Autowired MockMvc mvc;
    @Autowired MembershipService memberships;
    @Autowired MembershipPurchaseService purchases;
    @Autowired MarketingService marketing;
    @Autowired LoyaltyNotificationService notifications;
    @Autowired PolicyRepository policies;
    @Autowired org.springframework.transaction.PlatformTransactionManager transactions;

    @BeforeEach
    void seed() {
        for (String table : List.of("loyalty_profile","loyalty_reward_claim","membership_purchase","points_lottery_draw","points_promotion","points_expiry_notice","points_frozen_reward","wallet_loan","notification","wallet_transaction","virtual_wallet","points_allocation","points_batch","points_operation",
                "points_account","points_event","points_redemption","points_rule","points_product","user_asset_ledger",
                "user_coupon","user_asset","order_status_history","orderdetailet","orders","cart","food","delivery_address",
                "business","user_authority","person","users")) jdbc.update("DELETE FROM " + table);
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0),(2,'seller','unused',1,0)");
        jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price) VALUES(10,2,'测试餐厅',0,0)");
        jdbc.update("INSERT INTO delivery_address(id,user_id,address,contact_name,contact_tel,is_deleted) VALUES(20,1,'校园一号楼','张同学','13800000000',0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
        rules.saveRule(null, new PointsRule(null,"订单基础积分","ORDER",BigDecimal.ONE,0,BigDecimal.ZERO,30,0,null,null,true));
        jdbc.update("INSERT INTO points_product(id,name,points_cost,stock,enabled) VALUES(30,'餐具',100,1,TRUE)");
    }

    @Test
    void rechargeAndWithdrawalAreIdempotentAndDoNotPermitRewardArbitrage() {
        wallets.recharge(1,new BigDecimal("1000.00"),"recharge_001");
        wallets.recharge(1,new BigDecimal("1000.00"),"recharge_001");
        assertThrows(APIException.class,()->wallets.recharge(1,new BigDecimal("999.00"),"recharge_001"));
        wallets.withdraw("USER",1,new BigDecimal("1000.00"),"withdraw_001");
        wallets.withdraw("USER",1,new BigDecimal("1000.00"),"withdraw_001");
        assertEquals(new BigDecimal("0.00"),wallets.snapshot("USER",1).wallet().getBalance());
        assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM wallet_transaction",Integer.class));
    }

    @Test
    void paymentTransfersToFrozenMerchantFundsAndConfirmationSettlesOnce() {
        wallets.recharge(1,new BigDecimal("100.00"),"recharge_002");
        wallets.payOrder(1,10,501,new BigDecimal("35.00"));
        wallets.payOrder(1,10,501,new BigDecimal("35.00"));
        assertEquals(new BigDecimal("65.00"),wallets.snapshot("USER",1).wallet().getBalance());
        assertEquals(new BigDecimal("35.00"),wallets.snapshot("BUSINESS",10).wallet().getFrozen());
        wallets.completeOrder(501); wallets.completeOrder(501);
        var seller=wallets.snapshot("BUSINESS",10).wallet();
        assertEquals(new BigDecimal("35.00"),seller.getBalance());
        assertEquals(new BigDecimal("0.00"),seller.getFrozen());
    }

    @Test
    void refundReversesBothFrozenPaymentAndBorrowedPrincipalExactlyOnce() {
        jdbc.update("UPDATE user_asset SET membership_expire=? WHERE user_id=1",LocalDateTime.now().plusDays(5));
        wallets.payOrder(1,10,502,new BigDecimal("50.00"));
        assertEquals(new BigDecimal("50.00"),wallets.snapshot("USER",1).wallet().getDebt());
        wallets.refundOrder(1,502,new BigDecimal("50.00"));
        wallets.refundOrder(1,502,new BigDecimal("50.00"));
        var buyer=wallets.snapshot("USER",1).wallet();
        assertEquals(new BigDecimal("0.00"),buyer.getDebt());
        assertEquals(new BigDecimal("0.00"),buyer.getBalance());
        assertEquals(new BigDecimal("0.00"),wallets.snapshot("BUSINESS",10).wallet().getFrozen());
    }

    @Test
    void expiredMemberCannotBorrowAndFailedTransferWritesNeitherSide() {
        jdbc.update("UPDATE user_asset SET membership_expire=? WHERE user_id=1",LocalDateTime.now().minusDays(1));
        assertThrows(APIException.class,()->wallets.payOrder(1,10,503,new BigDecimal("50.00")));
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM wallet_transaction",Integer.class));
        assertEquals(new BigDecimal("0.00"),wallets.snapshot("BUSINESS",10).wallet().getFrozen());
    }

    @Test
    void pointsUseEarliestExpiryAndRefundPreservesOriginalExpiry() {
        points.award(1,100,30,"ORDER","grant_later","长期积分");
        points.award(1,80,1,"REVIEW","grant_early","短期积分");
        points.consume(1,120,"ORDER:504","抵扣");
        var allocations = rules.allocations(1, "ORDER:504");
        assertEquals(2, allocations.size());
        assertEquals("REVIEW", allocations.get(0).source());
        assertEquals(80, allocations.get(0).remaining());
        assertEquals("ORDER", allocations.get(1).source());
        assertEquals(40, allocations.get(1).remaining());
        assertEquals(60,points.snapshot(1).available());
        assertEquals("ORDER",points.snapshot(1).batches().get(0).source());
        jdbc.update("UPDATE points_batch SET expires_at=? WHERE reference_key='grant_early'",LocalDateTime.now().minusHours(1));
        points.refundOrder(1,504,120); points.refundOrder(1,504,120);
        assertEquals(100,points.snapshot(1).available());
    }

    @Test
    void expiredBatchesCannotBeSpentAndProduceOneExpiryLedger() {
        points.award(1,100,1,"ACTIVITY","expired_grant","过期积分");
        jdbc.update("UPDATE points_batch SET expires_at=?",LocalDateTime.now().minusMinutes(1));
        assertThrows(APIException.class,()->points.consume(1,1,"spend_expired","抵扣"));
        assertEquals(0,points.snapshot(1).available());
        points.expire(1);
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_operation WHERE kind='EXPIRE'",Integer.class));
    }

    @Test
    void legacyBalanceAndPointsImportOnlyOnce() {
        jdbc.update("UPDATE user_asset SET balance=50,points=200 WHERE user_id=1");
        assertEquals(new BigDecimal("50.00"),wallets.snapshot("USER",1).wallet().getBalance());
        assertEquals(200,points.snapshot(1).available());
        wallets.payOrder(1,10,505,new BigDecimal("10.00"));
        points.consume(1,100,"legacy_spend","消费");
        assertEquals(new BigDecimal("40.00"),wallets.snapshot("USER",1).wallet().getBalance());
        assertEquals(100,points.snapshot(1).available());
    }

    @Test
    void highestPriorityTimedRuleWinsAndOutboxIsIdempotent() {
        rules.saveRule(null,new PointsRule(null,"活动双倍","ORDER",new BigDecimal("2"),0,BigDecimal.ZERO,15,20,
                LocalDateTime.now().minusHours(1),LocalDateTime.now().plusHours(1),true));
        eventService.enqueue(1,"ORDER","order_reward_001",new BigDecimal("25.90"));
        eventService.enqueue(1,"ORDER","order_reward_001",new BigDecimal("25.90"));
        long id=events.nextId(); eventService.process(id); eventService.process(id);
        assertEquals(5,points.snapshot(1).available());
        assertEquals("DONE",events.statuses().get(0).status());
    }

    @Test
    void failedCashPaymentRollsBackPreviouslyDeductedPoints() {
        points.award(1,500,30,"ORDER","grant_payment","积分");
        jdbc.update("INSERT INTO orders(id,business_id,customer_id,order_total,delivery_price,order_state) VALUES(506,10,1,20,0,0)");
        Order order=new Order();order.setId(506L);order.setBusinessId(10L);order.setCustomerId(1L);order.setOrderTotal(new BigDecimal("20.00"));
        assertThrows(APIException.class,()->settlement.settlePayment(order,1L,"wallet",100,null));
        assertEquals(500,points.snapshot(1).available());
        assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM points_operation WHERE kind='SPEND'",Integer.class));
        assertEquals("PENDING",jdbc.queryForObject("SELECT payment_status FROM orders WHERE id=506",String.class));
    }

    @Test
    void mallRedemptionDeductsStockAndPointsOnceAndRejectsWrongOwnerAddress() {
        points.award(1,300,30,"ORDER","grant_mall","积分");
        var redemption=mall.redeem(1,30,20,"redeem_001");
        assertEquals(redemption.id(),mall.redeem(1,30,20,"redeem_001").id());
        assertEquals(200,points.snapshot(1).available());
        assertThrows(APIException.class,()->mall.redeem(1,30,20,"redeem_002"));
        assertThrows(APIException.class,()->mall.redeem(2,30,20,"redeem_003"));
        assertEquals(0,jdbc.queryForObject("SELECT stock FROM points_product WHERE id=30",Integer.class));
    }

    @Test
    void concurrentPurchasesCannotOverdrawTheSameWallet() throws Exception {
        wallets.recharge(1,new BigDecimal("100.00"),"concurrent_seed");
        wallets.snapshot("BUSINESS",10);
        var executor=Executors.newFixedThreadPool(4);
        try {
            List<Future<Boolean>> results=new ArrayList<>();
            for(int index=0;index<4;index++) {
                long orderId=600+index;
                results.add(executor.submit(()->{try{wallets.payOrder(1,10,orderId,new BigDecimal("40.00"));return true;}catch(APIException exception){return false;}}));
            }
            int successful=0;
            for(var result:results)if(result.get(15,TimeUnit.SECONDS))successful++;
            assertEquals(2,successful);
            assertEquals(new BigDecimal("20.00"),wallets.snapshot("USER",1).wallet().getBalance());
            assertEquals(new BigDecimal("80.00"),wallets.snapshot("BUSINESS",10).wallet().getFrozen());
        }finally{executor.shutdownNow();}
    }

    @Test
    @WithMockUser(username="buyer",authorities="USER")
    void httpBoundaryRejectsAdminActionsAndInvalidAmounts() throws Exception {
        mvc.perform(get("/api/v1/wallet/me")).andExpect(status().isOk()).andExpect(jsonPath("$.data.wallet.balance").value(0));
        mvc.perform(get("/api/v1/admin/evolution/policies")).andExpect(status().isForbidden());
        mvc.perform(post("/api/v1/wallet/recharge").contentType("application/json").content("{\"amount\":0.001,\"requestKey\":\"invalid_amount\"}"))
                .andExpect(jsonPath("$.success").value(false));
        mvc.perform(get("/api/v1/wallet/business/10")).andExpect(status().isForbidden());
    }

    @Test
    void guestsCannotAccessAssetsOrMonitoringAdministration() throws Exception {
        mvc.perform(get("/api/v1/points/me")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/v1/admin/evolution/monitoring")).andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username="buyer",authorities="USER")
    void dailyCheckInApiEnqueuesOneRewardEvent() throws Exception {
        mvc.perform(post("/api/v1/points/check-in")).andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true));
        mvc.perform(post("/api/v1/points/check-in")).andExpect(status().isOk());
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_event WHERE source='ACTIVITY'",Integer.class));
    }

    @Test
    void mallRedemptionIsAtomicIdempotentAndCannotOversell() {
        points.award(1,200,30,"ACTIVITY","mall_grant","活动积分");
        var first=mall.redeem(1,30,20,"redeem_request_001");
        assertEquals(first.id(),mall.redeem(1,30,20,"redeem_request_001").id());
        assertEquals(100,points.snapshot(1).available());
        assertThrows(APIException.class,()->mall.redeem(1,30,20,"redeem_request_002"));
        assertEquals(100,points.snapshot(1).available());
        assertEquals(0,jdbc.queryForObject("SELECT stock FROM points_product WHERE id=30",Integer.class));
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_redemption",Integer.class));
    }

    @Test
    void foreignAddressCannotConsumeStockOrPoints() {
        points.award(1,200,30,"ACTIVITY","address_grant","活动积分");
        jdbc.update("UPDATE delivery_address SET user_id=2 WHERE id=20");
        assertThrows(APIException.class,()->mall.redeem(1,30,20,"foreign_address_001"));
        assertEquals(200,points.snapshot(1).available());
        assertEquals(1,jdbc.queryForObject("SELECT stock FROM points_product WHERE id=30",Integer.class));
    }

    @Test
    void concurrentPaymentsNeverOverdrawOrInventMerchantCredit() throws Exception {
        wallets.recharge(1,new BigDecimal("100.00"),"concurrent_fund");
        wallets.snapshot("BUSINESS",10);
        var executor=Executors.newFixedThreadPool(8);
        var gate=new CountDownLatch(1);
        List<Future<Boolean>> results=new ArrayList<>();
        try {
            for(int index=0;index<8;index++) {
                long orderId=600+index;
                results.add(executor.submit(()->{gate.await();try{wallets.payOrder(1,10,orderId,new BigDecimal("30.00"));return true;}catch(APIException exception){return false;}}));
            }
            gate.countDown();int succeeded=0;
            for(var result:results) if(result.get(20,TimeUnit.SECONDS)) succeeded++;
            assertEquals(3,succeeded);
            assertEquals(new BigDecimal("10.00"),wallets.snapshot("USER",1).wallet().getBalance());
            assertEquals(new BigDecimal("90.00"),wallets.snapshot("BUSINESS",10).wallet().getFrozen());
        }finally{executor.shutdownNow();}
    }

    @Test
    @WithMockUser(username="buyer",authorities="ADMIN")
    void adminCanConfigureRulesAndValidationRejectsInvalidRates() throws Exception {
        mvc.perform(put("/api/v1/admin/evolution/points-policy").contentType("application/json")
                .content("{\"pointsPerYuan\":10,\"maxDiscountRate\":0.5}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true));
        assertEquals(10,points.policy().pointsPerYuan());
        mvc.perform(put("/api/v1/admin/evolution/points-policy").contentType("application/json")
                .content("{\"pointsPerYuan\":0,\"maxDiscountRate\":2}"))
                .andExpect(status().isBadRequest());
        assertEquals(10,points.policy().pointsPerYuan());
    }

    @Test
    void membershipPurchaseChargesOnceAndRenewalDoesNotRepeatSignupReward() {
        wallets.recharge(1,new BigDecimal("100"),"member_funds");
        var first=purchases.purchase(1,MembershipLevel.SILVER,"member_silver");
        purchases.purchase(1,MembershipLevel.SILVER,"member_silver");
        assertEquals(new BigDecimal("90.10"),wallets.snapshot("USER",1).wallet().getBalance());
        assertEquals(100,points.snapshot(1).available());
        assertEquals(new BigDecimal("1000"),wallets.snapshot("USER",1).creditLimit());
        var renewal=purchases.purchase(1,MembershipLevel.SILVER,"member_renew");
        assertEquals(first.expiresAt().plusDays(30),renewal.expiresAt());
        assertEquals(100,points.snapshot(1).available());
        purchases.purchase(1,MembershipLevel.GOLD,"member_upgrade");
        assertEquals(300,points.snapshot(1).available());
        assertThrows(APIException.class,()->purchases.purchase(1,MembershipLevel.SILVER,"member_downgrade"));
        assertThrows(APIException.class,()->purchases.purchase(1,MembershipLevel.DIAMOND,"member_silver"));
    }

    @Test
    void failedMembershipPaymentRollsBackAllRightsAndExpiredMembershipLosesCredit() {
        assertThrows(APIException.class,()->purchases.purchase(1,MembershipLevel.DIAMOND,"member_no_funds"));
        assertEquals(MembershipLevel.NORMAL,memberships.status(1).level());
        assertEquals(0,points.snapshot(1).available());
        memberships.activate(1,MembershipLevel.DIAMOND);
        jdbc.update("UPDATE user_asset SET membership_expire=? WHERE user_id=1",LocalDateTime.now().minusDays(1));
        assertEquals(MembershipLevel.NORMAL,memberships.status(1).level());
        assertEquals(0,wallets.snapshot("USER",1).availableCredit().signum());
        assertThrows(APIException.class,()->memberships.draw(1,"expired_draw"));
    }

    private void fixedLotteryPool(int reward,BigDecimal multiplier) {
        var defaults=LoyaltyPolicy.defaults();
        memberships.configure(new LoyaltyPolicy(defaults.tiers(),30,15,List.of(
                new LoyaltyPolicy.Prize(MembershipLevel.SILVER,"测试奖",reward,multiplier,10000),
                new LoyaltyPolicy.Prize(MembershipLevel.GOLD,"测试奖",reward,multiplier,10000),
                new LoyaltyPolicy.Prize(MembershipLevel.DIAMOND,"测试奖",reward,multiplier,10000))));
    }

    @Test
    void lotteryDoublesOnlyAvailablePointsAndRetryDoesNotSpendAnotherChance() {
        fixedLotteryPool(0,new BigDecimal("2"));
        memberships.activate(1,MembershipLevel.SILVER);
        points.awardFrozen(1,500,30,"ORDER","ORDER_REWARD:999","冻结奖励");
        var result=memberships.draw(1,"lottery_double");
        assertEquals(100,result.pointsAwarded());
        assertEquals(result.id(),memberships.draw(1,"lottery_double").id());
        assertEquals(200,points.snapshot(1).available());
        assertEquals(500,points.snapshot(1).frozen());
        assertEquals(0,memberships.status(1).remainingDraws());
        assertThrows(APIException.class,()->memberships.draw(1,"lottery_extra"));
        var expiry=jdbc.queryForObject("SELECT expires_at FROM points_batch WHERE source='LOTTERY'",LocalDateTime.class);
        assertTrue(expiry.isAfter(LocalDateTime.now().plusDays(14)));
        assertTrue(expiry.isBefore(LocalDateTime.now().plusDays(16)));
    }

    @Test
    void concurrentLotteryCannotExceedMonthlyQuota() throws Exception {
        fixedLotteryPool(50,BigDecimal.ONE);memberships.activate(1,MembershipLevel.GOLD);
        var executor=Executors.newFixedThreadPool(6);var gate=new CountDownLatch(1);
        var results=new ArrayList<Future<Boolean>>();
        try {
            for(int index=0;index<6;index++){
                String key="parallel_draw_"+index;
                results.add(executor.submit(()->{gate.await();try{memberships.draw(1,key);return true;}catch(APIException exception){return false;}}));
            }
            gate.countDown();int succeeded=0;
            for(var result:results)if(result.get(20,TimeUnit.SECONDS))succeeded++;
            assertEquals(2,succeeded);
            assertEquals(300,points.snapshot(1).available());
            assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM points_lottery_draw",Integer.class));
        }finally{executor.shutdownNow();}
    }

    @Test
    void birthdayRewardIsAnnualAndBirthdayCannotBeChangedToFarmRewards() {
        memberships.activate(1,MembershipLevel.SILVER);
        LocalDate birthday=LocalDate.now().minusYears(20);
        memberships.birthday(1,birthday);memberships.claimBirthday(1);memberships.birthday(1,birthday);
        assertEquals(150,points.snapshot(1).available());
        assertThrows(APIException.class,()->memberships.birthday(1,birthday.minusDays(1)));
        assertThrows(APIException.class,()->memberships.birthday(1,LocalDate.now().plusDays(1)));
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM loyalty_reward_claim WHERE source='BIRTHDAY'",Integer.class));
    }

    @Test
    void behaviorEventsRewardEachShopOnceEvenAfterRepeatedToggleRequests() {
        memberships.activate(1,MembershipLevel.GOLD);
        for(String source:List.of("LIKE","COLLECT","REPAY")) {
            eventService.enqueue(1,source,source+":1:10",BigDecimal.ONE);
            eventService.enqueue(1,source,source+":1:10",BigDecimal.ONE);
        }
        for(var event:events.statuses()){eventService.process(event.id());eventService.process(event.id());}
        assertEquals(230,points.snapshot(1).available());
        assertEquals(3,jdbc.queryForObject("SELECT COUNT(*) FROM loyalty_reward_claim WHERE source<>'MEMBERSHIP'",Integer.class));
    }

    private void paidOrder(long id,int state) {
        jdbc.update("INSERT INTO orders(id,business_id,customer_id,order_state,order_total,delivery_price,payment_status) VALUES(?,10,1,?,100,0,'PAID')",id,state);
    }

    @Test
    void paymentRewardIsFrozenThenReleasedExactlyOnceOnReceipt() {
        paidOrder(901,1);eventService.enqueue(1,"ORDER","ORDER_REWARD:901",new BigDecimal("100"));
        long event=events.statuses().get(0).id();eventService.process(event);eventService.process(event);
        assertEquals(0,points.snapshot(1).available());assertEquals(10,points.snapshot(1).frozen());
        jdbc.update("UPDATE orders SET order_state=7 WHERE id=901");
        points.settleReward(1,901,true);points.settleReward(1,901,true);eventService.process(event);
        assertEquals(10,points.snapshot(1).available());assertEquals(0,points.snapshot(1).frozen());
    }

    @Test
    void cancellationRevokesFrozenRewardAndLateEventCannotAwardRefundedOrder() {
        paidOrder(902,1);eventService.enqueue(1,"ORDER","ORDER_REWARD:902",new BigDecimal("100"));
        eventService.process(events.statuses().get(0).id());points.settleReward(1,902,false);points.settleReward(1,902,false);
        assertEquals(0,points.snapshot(1).total());
        paidOrder(903,1);eventService.enqueue(1,"ORDER","ORDER_REWARD:903",new BigDecimal("100"));
        jdbc.update("UPDATE orders SET payment_status='REFUNDED' WHERE id=903");
        eventService.process(events.statuses().get(0).id());assertEquals(0,points.snapshot(1).total());
    }

    @Test
    void receiptBeforeWorkerProcessesEventAwardsAvailablePointsDirectly() {
        paidOrder(904,7);eventService.enqueue(1,"ORDER","ORDER_REWARD:904",new BigDecimal("100"));
        points.settleReward(1,904,true);eventService.process(events.statuses().get(0).id());
        assertEquals(10,points.snapshot(1).available());assertEquals(0,points.snapshot(1).frozen());
    }

    @Test
    void receiptAndAnotherPaymentCanShareTheSamePointsAccountAndMerchant() throws Exception {
        wallets.recharge(1,new BigDecimal("200.00"),"receipt_payment_setup");
        wallets.payOrder(1,10,906,new BigDecimal("100.00"));
        paidOrder(906,7);
        points.awardFrozen(1,10,30,"ORDER","ORDER_REWARD:906","待收货奖励");
        points.award(1,100,30,"ACTIVITY","receipt_payment_points","抵扣积分");
        Order completed=new Order();completed.setId(906L);completed.setCustomerId(1L);completed.setOrderTotal(new BigDecimal("100.00"));
        var executor=Executors.newSingleThreadExecutor();
        var started=new CountDownLatch(1);
        var receipt=new java.util.concurrent.atomic.AtomicReference<Future<?>>();
        try {
            new org.springframework.transaction.support.TransactionTemplate(transactions).executeWithoutResult(status->{
                points.consume(1,100,"ORDER:907","另一笔订单抵扣");
                receipt.set(executor.submit(()->{
                    started.countDown();
                    settlement.awardCompletionPoints(completed,1L);
                }));
                try {
                    assertTrue(started.await(5,TimeUnit.SECONDS));
                    assertThrows(TimeoutException.class,()->receipt.get().get(1,TimeUnit.SECONDS));
                } catch(InterruptedException exception) {
                    Thread.currentThread().interrupt();throw new IllegalStateException(exception);
                }
                wallets.payOrder(1,10,907,new BigDecimal("50.00"));
            });
            receipt.get().get(10,TimeUnit.SECONDS);
            assertEquals(new BigDecimal("50.00"),wallets.snapshot("USER",1).wallet().getBalance());
            var seller=wallets.snapshot("BUSINESS",10).wallet();
            assertEquals(new BigDecimal("100.00"),seller.getBalance());
            assertEquals(new BigDecimal("50.00"),seller.getFrozen());
            assertEquals(10,points.snapshot(1).available());
            assertEquals(0,points.snapshot(1).frozen());
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(15,TimeUnit.SECONDS));
        }
    }

    @Test
    void frozenExpiryIsFoundByBackgroundScanAndCannotBeReleasedLater() {
        points.awardFrozen(1,80,30,"ORDER","ORDER_REWARD:905","冻结奖励");
        jdbc.update("UPDATE points_frozen_reward SET expires_at=?",LocalDateTime.now().minusSeconds(1));
        assertTrue(rules.expiredUsers(LocalDateTime.now()).contains(1L));
        points.expire(1);points.settleReward(1,905,true);
        assertEquals(0,points.snapshot(1).total());
    }

    @Test
    void promotionRequiresAllConditionsAndOnlyHighestPriorityWins() {
        memberships.activate(1,MembershipLevel.DIAMOND);
        paidOrder(906,1);
        jdbc.update("INSERT INTO food(id,business_id,food_name,food_price) VALUES(40,10,'活动商品',100)");
        jdbc.update("INSERT INTO orderdetailet(order_id,food_id,quantity,food_price) VALUES(906,40,1,100)");
        LocalDateTime now=LocalDateTime.now();
        marketing.save(null,new Promotion(null,"满额活动","",MembershipLevel.NORMAL,BigDecimal.ZERO,null,List.of(),new BigDecimal("2"),1,null,null,true));
        marketing.save(null,new Promotion(null,"组合活动","",MembershipLevel.DIAMOND,new BigDecimal("200"),new BigDecimal("300"),List.of(40L),new BigDecimal("3"),10,now.minusDays(1),now.plusDays(1),true));
        assertEquals(900,marketing.orderPoints(1,new BigDecimal("200"),BigDecimal.ONE,0,906L,now));
        assertEquals(300,marketing.orderPoints(1,new BigDecimal("100"),BigDecimal.ONE,0,906L,now));
        assertEquals(600,marketing.orderPoints(1,new BigDecimal("200"),BigDecimal.ONE,0,null,now));
        assertEquals(600,marketing.orderPoints(1,new BigDecimal("200"),BigDecimal.ONE,0,906L,now.plusDays(2)));
    }

    @Test
    void expiryWarningIsConfigurableAndDeduplicatesEachBatch() {
        points.award(1,80,2,"ACTIVITY","warning_soon","即将到期");
        points.award(1,90,10,"ACTIVITY","warning_later","以后到期");
        notifications.warnExpiring();notifications.warnExpiring();
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM notification WHERE notification_type=6",Integer.class));
        policies.save("expiry-warning",new ExpiryWarningPolicy(true,12,30,"剩余{points}，到期{expiresAt}"));
        notifications.warnExpiring();
        assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM notification WHERE notification_type=6",Integer.class));
        assertTrue(jdbc.queryForObject("SELECT notification_content FROM notification ORDER BY id DESC LIMIT 1",String.class).startsWith("剩余90"));
    }

    @Test
    void loanHistoryTracksRefundOfSpecificOrderAndPrincipalRepayment() {
        memberships.activate(1,MembershipLevel.SILVER);
        wallets.payOrder(1,10,907,new BigDecimal("40"));wallets.payOrder(1,10,908,new BigDecimal("60"));
        wallets.refundOrder(1,908,BigDecimal.ZERO);
        assertEquals("REPAID",wallets.loans(1).get(0).status());
        assertEquals(new BigDecimal("40.00"),wallets.loans(1).get(1).outstanding());
        wallets.recharge(1,new BigDecimal("40"),"loan_repay_fund");wallets.repay(1,new BigDecimal("40"),"loan_repay_once");wallets.repay(1,new BigDecimal("40"),"loan_repay_once");
        assertTrue(wallets.loans(1).stream().allMatch(loan->loan.outstanding().signum()==0));
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_event WHERE source='REPAY'",Integer.class));
    }

    @Test
    @WithMockUser(username="buyer",authorities="USER")
    void optionalEndpointsEnforceRoleAndBirthdayValidation() throws Exception {
        mvc.perform(get("/api/v1/loyalty/membership")).andExpect(status().isOk()).andExpect(jsonPath("$.data.level").value("NORMAL"));
        mvc.perform(get("/api/v1/admin/evolution/optional/settings")).andExpect(status().isForbidden());
        mvc.perform(put("/api/v1/loyalty/birthday").contentType("application/json").content("{\"birthday\":\"2999-01-01\"}")).andExpect(status().isBadRequest());
        mvc.perform(get("/api/v1/points/transactions?kind=&source=")).andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username="buyer",authorities="USER")
    void promotionCatalogHasStableFieldsAndHidesUnsellableFoods() throws Exception {
        jdbc.update("INSERT INTO food(id,business_id,food_name,food_price,shelve_status) VALUES(40,10,'活动套餐',20,1),(41,10,'下架套餐',20,0)");
        marketing.save(null,new Promotion(null,"活动商品","",MembershipLevel.NORMAL,BigDecimal.ZERO,null,List.of(40L,41L),new BigDecimal("2"),10,null,null,true));
        long id=jdbc.queryForObject("SELECT id FROM points_promotion",Long.class);
        mvc.perform(get("/api/v1/loyalty/promotions/"+id+"/foods")).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1)).andExpect(jsonPath("$.data[0].id").value(40))
                .andExpect(jsonPath("$.data[0].businessId").value(10)).andExpect(jsonPath("$.data[0].foodName").value("活动套餐"))
                .andExpect(jsonPath("$.data[0].foodPrice").value(20));
    }

    @Test
    void optionalMigrationCanBeRepeatedWithoutDuplicatingDefaultPromotion() {
        var migration=new org.springframework.jdbc.datasource.init.ResourceDatabasePopulator(
                new org.springframework.core.io.ClassPathResource("db/migrations/008_optional_features.sql"));
        migration.execute(jdbc.getDataSource());migration.execute(jdbc.getDataSource());
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_promotion",Integer.class));
    }

    @Test
    void concurrentFirstPointAwardsImportLegacyBalanceOnlyOnce() throws Exception {
        jdbc.update("UPDATE user_asset SET points=80 WHERE user_id=1");
        var executor=Executors.newFixedThreadPool(8);var gate=new CountDownLatch(1);
        var results=new ArrayList<Future<?>>();
        try {
            for(int index=0;index<8;index++) {
                String reference="parallel_first_points_"+index;
                results.add(executor.submit(()->{gate.await();points.award(1,5,30,"ACTIVITY",reference,"并发奖励");return null;}));
            }
            gate.countDown();
            for(var result:results)result.get(20,TimeUnit.SECONDS);
            assertEquals(120,points.snapshot(1).available());
            assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM points_operation WHERE reference_key='LEGACY:1'",Integer.class));
        }finally{executor.shutdownNow();}
    }

    @Autowired EvolutionAdminService adminService;

    @Test
    void retryOnlyTransitionsFailedEventsOnce() {
        eventService.enqueue(1, "ACTIVITY", "retry-test", BigDecimal.ZERO);
        long id = events.nextId();
        assertThrows(APIException.class, () -> adminService.retry(id));
        assertThrows(APIException.class, () -> adminService.retry(-1));
        jdbc.update("UPDATE points_event SET status='FAILED', attempts=10 WHERE id=?", id);
        adminService.retry(id);
        var event = adminService.statuses().get(0);
        assertEquals("PENDING", event.status());
        assertEquals(0, event.attempts());
        assertThrows(APIException.class, () -> adminService.retry(id));
    }

    @Autowired elm_bk.mapper.FoodMapper foodMapper;

    @Test
    void restoreStockSumsOnlyActiveLinesForTheCancelledOrder() {
        jdbc.update("INSERT INTO food(id,business_id,food_name,food_price,stock) VALUES(310,10,'米饭',2,5),(311,10,'汤',3,8)");
        jdbc.update("INSERT INTO orders(id,business_id,customer_id,address_id,order_state,order_total,delivery_price) "
                + "VALUES(101,10,1,20,0,6,0),(102,10,1,20,0,2,0)");
        jdbc.update("INSERT INTO orderdetailet(order_id,food_id,quantity,food_price,food_name_snapshot,is_deleted) "
                + "VALUES(101,310,1,2,'米饭',0),(101,310,2,2,'米饭',0),(101,311,4,3,'汤',1),(102,310,1,2,'米饭',0)");
        assertEquals(1, foodMapper.restoreStockByOrder(101L));
        assertEquals(8, jdbc.queryForObject("SELECT stock FROM food WHERE id=310", Integer.class));
        assertEquals(8, jdbc.queryForObject("SELECT stock FROM food WHERE id=311", Integer.class));
    }
}
