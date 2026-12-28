package elm_bk.service;

import elm_bk.loyalty.service.MembershipService;
import elm_bk.entity.User;
import elm_bk.entity.UserAsset;
import elm_bk.exception.APIException;
import elm_bk.mapper.AssetMapper;
import elm_bk.service.impl.AssetServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AssetServiceTest {
    private final AssetMapper mapper = mock(AssetMapper.class);
    private final CurrentUserService identity = mock(CurrentUserService.class);
    private final elm_bk.wallet.service.WalletService wallets = mock(elm_bk.wallet.service.WalletService.class);
    private final elm_bk.points.service.PointsService points = mock(elm_bk.points.service.PointsService.class);
    private final MembershipService memberships = mock(MembershipService.class);
    private final elm_bk.mapper.OrdersMapper orders = mock(elm_bk.mapper.OrdersMapper.class);
    private final AssetServiceImpl service = new AssetServiceImpl(mapper, identity, wallets, points, memberships, orders);
    private final UserAsset asset = new UserAsset();

    @BeforeEach
    void setup() {
        User user = new User();
        user.setId(7L);
        when(identity.requireUser()).thenReturn(user);
        asset.setBalance(new BigDecimal("10.00"));
        asset.setPoints(200);
        when(mapper.findByUserId(7L)).thenReturn(asset);
        when(mapper.lockByUserId(7L)).thenReturn(asset);
        var wallet = new elm_bk.wallet.domain.VirtualWallet(1L, BigDecimal.TEN, BigDecimal.ZERO, BigDecimal.ZERO,
                BigDecimal.ZERO, BigDecimal.ZERO, null, null);
        when(wallets.snapshot("USER", 7L)).thenReturn(new elm_bk.wallet.service.WalletService.Snapshot(wallet,
                BigDecimal.ZERO, BigDecimal.ZERO, elm_bk.wallet.domain.WalletPolicy.defaults()));
        when(points.snapshot(7L)).thenReturn(new elm_bk.points.service.PointsService.Snapshot(200, 0,
                java.util.List.of(), elm_bk.points.domain.PointsPolicy.defaults()));
    }

    @Test
    void couponGrantLocksAccountBeforeCheckingAndWritesLedger() {
        when(mapper.claimWelcomeCoupon(7L)).thenReturn(1);
        service.claimWelcomeCoupon();
        var ordered = inOrder(mapper);
        ordered.verify(mapper).ensure(7L);
        ordered.verify(mapper).lockByUserId(7L);
        ordered.verify(mapper).countWelcomeCoupons(7L);
        ordered.verify(mapper).claimWelcomeCoupon(7L);
        ordered.verify(mapper).insertLedger(7L, "COUPON_GRANT", BigDecimal.ZERO, 0, "领取新人券", null);
    }

    @Test
    void previouslyClaimedCouponCannotBeGrantedAgain() {
        when(mapper.countWelcomeCoupons(7L)).thenReturn(1);
        assertThrows(APIException.class, service::claimWelcomeCoupon);
        verify(mapper, never()).claimWelcomeCoupon(anyLong());
        verify(mapper, never()).insertLedger(any(), any(), any(), any(), any(), any());
    }

    @Test
    void failedCouponWriteCannotProduceSuccessfulLedger() {
        assertThrows(APIException.class, service::claimWelcomeCoupon);
        verify(mapper, never()).insertLedger(any(), any(), any(), any(), any(), any());
    }

    @Test
    void spendingStatsUseTheAuthenticatedAccount() {
        when(identity.requireUserId()).thenReturn(7L);
        var stats = new elm_bk.vo.CustomerStatsVO();
        when(orders.customerSpendingStats(7L)).thenReturn(stats);
        assertSame(stats, service.spendingStats());
        verify(orders).customerSpendingStats(7L);
    }

    @Test
    void ledgerAndCouponsUseCurrentAccountAndBoundedLimit() {
        service.ledger(null);
        service.ledger(0);
        service.ledger(1000);
        service.availableCoupons();
        verify(mapper).listLedger(7L, 20);
        verify(mapper).listLedger(7L, 1);
        verify(mapper).listLedger(7L, 100);
        verify(mapper).listAvailableCoupons(7L);
    }

    @Test
    void simulatedBenefitsAreDisabledByDefault() {
        assertThrows(APIException.class, () -> service.recharge(BigDecimal.TEN, "asset_recharge_1", BigDecimal.ZERO));
        assertThrows(APIException.class, service::activateMembership);
        verifyNoInteractions(mapper);
    }

    @Test
    void rechargePropagatesDomainValidationFailure() {
        ReflectionTestUtils.setField(service, "demoEnabled", true);
        when(wallets.recharge(eq(7L), eq(BigDecimal.ZERO), anyString(), eq(BigDecimal.ZERO))).thenThrow(new APIException("无效金额"));
        assertThrows(APIException.class, () -> service.recharge(BigDecimal.ZERO, "asset_recharge_1", BigDecimal.ZERO));
        verify(mapper, never()).addBalance(any(), any());
    }

    @Test
    void rechargeDelegatesToWalletWithoutChangingLegacyBalance() {
        ReflectionTestUtils.setField(service, "demoEnabled", true);
        BigDecimal amount = new BigDecimal("20.00");
        service.recharge(amount, "asset_recharge_1", BigDecimal.ZERO);
        verify(wallets).recharge(7L, amount, "asset_recharge_1", BigDecimal.ZERO);
        verify(mapper, never()).addBalance(any(), any());
    }

    @Test
    void activeMembershipIsNotExtendedByRepeatedRequests() {
        ReflectionTestUtils.setField(service, "demoEnabled", true);
        asset.setMembershipExpire(LocalDateTime.now().plusDays(5));
        assertTrue(service.activateMembership().isMember());
        verify(memberships).activateLegacySilver(7L);
        verify(mapper, never()).insertLedger(any(), any(), any(), any(), any(), any());
    }

    @Test
    void refundPreservesOrderReferenceForBothWalletAndPoints() {
        service.refundOrderAssets(12L, 7L, 200, BigDecimal.TEN);
        verify(wallets).refundOrder(7L, 12L, BigDecimal.TEN);
        verify(points).refundOrder(7L, 12L, 200);
    }
}
