package elm_bk.loyalty.service;

import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.MembershipLevel;
import elm_bk.loyalty.repository.LoyaltyRepository;
import elm_bk.mapper.AssetMapper;
import elm_bk.wallet.service.WalletService;
import java.math.BigDecimal;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class MembershipPurchaseService {
    private final MembershipService memberships;
    private final LoyaltyRepository loyalty;
    private final WalletService wallets;
    private final AssetMapper assets;

    @Transactional
    public MembershipService.Status purchase(long userId, MembershipLevel level, String requestKey) {
        return purchase(userId, level, requestKey, null);
    }

    @Transactional
    public MembershipService.Status purchase(long userId, MembershipLevel level, String requestKey,
                                             BigDecimal expectedPrice) {
        String key = RequestKeys.require(requestKey);
        assets.ensure(userId);
        assets.lockByUserId(userId);
        loyalty.lock(userId);
        var previous = loyalty.purchase(userId, key);
        if (previous != null) {
            if (previous.level() != level) {
                throw new APIException("同一请求编号不能购买不同会员等级");
            }
            return memberships.status(userId);
        }
        var current = memberships.status(userId);
        if (level == MembershipLevel.NORMAL || level.ordinal() < current.level().ordinal()) {
            throw new APIException("会员不能降级购买");
        }
        var price = current.policy().tier(level).price();
        if (expectedPrice != null && price.compareTo(expectedPrice) != 0) {
            throw new APIException("QUOTE_CHANGED", "会员价格已变化，请重新确认");
        }
        if (price.signum() > 0) {
            wallets.payMembership(userId, price, key);
        }
        memberships.activate(userId, level);
        var status = memberships.status(userId);
        loyalty.savePurchase(userId, key, level, price, status.expiresAt());
        return status;
    }
}
