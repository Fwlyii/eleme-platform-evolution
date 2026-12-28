package elm_bk.service.impl;

import elm_bk.loyalty.service.MembershipService;
import elm_bk.wallet.service.WalletService;
import elm_bk.points.service.PointsService;

import elm_bk.entity.User;
import elm_bk.entity.UserAsset;
import elm_bk.entity.UserCoupon;
import elm_bk.exception.APIException;
import elm_bk.mapper.AssetMapper;
import elm_bk.mapper.OrdersMapper;
import elm_bk.vo.CustomerStatsVO;
import elm_bk.service.AssetService;
import elm_bk.service.CurrentUserService;
import elm_bk.vo.AssetVO;
import elm_bk.vo.AssetLedgerVO;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class AssetServiceImpl implements AssetService {
    private final AssetMapper assetMapper;
    private final CurrentUserService currentUserService;
    private final WalletService wallets;
    private final PointsService points;
    private final MembershipService memberships;
    private final OrdersMapper ordersMapper;
    @Value("${app.demo.enabled:false}")
    private boolean demoEnabled;

    private User current() {
        return currentUserService.requireUser();
    }

    private AssetVO snapshot(Long userId) {
        assetMapper.ensure(userId);
        UserAsset asset = assetMapper.findByUserId(userId);
        LocalDateTime expire = asset.getMembershipExpire();
        return new AssetVO(wallets.snapshot("USER", userId).wallet().getBalance(),
                (int) Math.min(Integer.MAX_VALUE, points.snapshot(userId).available()), expire,
                expire != null && expire.isAfter(LocalDateTime.now()),
                assetMapper.countCoupons(userId), assetMapper.countWelcomeCoupons(userId) > 0);
    }

    @Override
    @Transactional
    public AssetVO me() {
        return snapshot(current().getId());
    }

    @Override
    public CustomerStatsVO spendingStats() {
        return ordersMapper.customerSpendingStats(currentUserService.requireUserId());
    }

    @Override
    @Transactional
    public AssetVO recharge(BigDecimal amount, String requestKey, BigDecimal expectedBonus) {
        requireDemoFeature("模拟充值");
        Long userId = current().getId();
        assetMapper.ensure(userId);
        wallets.recharge(userId, amount, requestKey, expectedBonus);
        return snapshot(userId);
    }

    @Override
    @Transactional
    public AssetVO claimWelcomeCoupon() {
        Long userId = current().getId();
        assetMapper.ensure(userId);
        // 锁住该用户唯一的资产行，使“检查+领取”在并发请求下仍只成功一次。
        assetMapper.lockByUserId(userId);
        if (assetMapper.countWelcomeCoupons(userId) > 0) throw new APIException("新人券每个账号仅可领取一次");
        if (assetMapper.claimWelcomeCoupon(userId) != 1) throw new APIException("新人券领取失败，请勿重复操作");
        assetMapper.insertLedger(userId, "COUPON_GRANT", BigDecimal.ZERO, 0, "领取新人券", null);
        return snapshot(userId);
    }

    @Override
    public List<UserCoupon> availableCoupons() {
        return assetMapper.listAvailableCoupons(current().getId());
    }

    @Override
    @Transactional
    public AssetVO activateMembership() {
        requireDemoFeature("免费开通会员");
        Long userId = current().getId();
        if (memberships.activateLegacySilver(userId)) {
            assetMapper.insertLedger(userId, "MEMBERSHIP", BigDecimal.ZERO, 0, "开通30天白银会员", null);
        }
        return snapshot(userId);
    }

    @Override
    public List<AssetLedgerVO> ledger(Integer limit) {
        Long userId = current().getId();
        int safeLimit = limit == null ? 20 : Math.min(Math.max(limit, 1), 100);
        return assetMapper.listLedger(userId, safeLimit);
    }

    private void requireDemoFeature(String feature) {
        if (!demoEnabled) throw new APIException(feature + "仅在课程演示环境开放");
    }

    @Override @Transactional
    public void refundOrderAssets(Long orderId, Long userId, Integer pointsUsed, BigDecimal walletAmount) {
        if (userId == null) return;
        assetMapper.ensure(userId);
        if (walletAmount != null && walletAmount.compareTo(BigDecimal.ZERO) > 0) {
            wallets.refundOrder(userId, orderId, walletAmount);
        }
        if (pointsUsed != null && pointsUsed > 0) {
            points.refundOrder(userId, orderId, pointsUsed);
        }
    }
}
