package elm_bk.wallet.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.mapper.AssetMapper;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.repository.WalletRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class WalletService {
    private final WalletRepository wallets;
    private final PolicyRepository policies;
    private final AssetMapper assets;
    private final elm_bk.loyalty.service.MembershipService memberships;
    private final elm_bk.points.service.PointsEventService pointEvents;
    @Value("${app.demo.enabled:false}")
    private boolean demoEnabled;

    public WalletPolicy policy() {
        return policies.get("wallet", WalletPolicy.class, WalletPolicy.defaults());
    }

    @Transactional
    public Snapshot snapshot(String ownerType, long ownerId) {
        var wallet = wallets.lock(wallets.ensure(ownerType, ownerId));
        wallet.accrueInterest(policy(), LocalDate.now());
        wallets.save(wallet);
        BigDecimal credit = "USER".equals(ownerType) ? creditLimit(ownerId) : BigDecimal.ZERO;
        return new Snapshot(wallet, credit, credit.subtract(wallet.getDebt()).max(BigDecimal.ZERO), policy());
    }

    @Transactional
    public List<WalletRepository.Transaction> history(String ownerType, long ownerId, int limit) {
        return wallets.history(wallets.ensure(ownerType, ownerId), Math.max(1, Math.min(100, limit)));
    }

    @Transactional
    public Snapshot recharge(long userId, BigDecimal amount, String requestKey) {
        if (!demoEnabled) throw new APIException("模拟充值仅在课程演示环境开放");
        return mutate("USER", userId, "RECHARGE", amount, requestKey);
    }

    @Transactional
    public Snapshot withdraw(String ownerType, long ownerId, BigDecimal amount, String requestKey) {
        return mutate(ownerType, ownerId, "WITHDRAW", amount, requestKey);
    }

    @Transactional
    public Snapshot repay(long userId, BigDecimal amount, String requestKey) {
        assets.ensure(userId);assets.lockByUserId(userId);
        return mutate("USER", userId, "REPAY", amount, requestKey);
    }

    private Snapshot mutate(String ownerType, long ownerId, String type, BigDecimal amount, String requestKey) {
        amount = VirtualWallet.positiveMoney(amount);
        String key = type + ":" + ownerType + ":" + ownerId + ":" + RequestKeys.require(requestKey);
        var wallet = wallets.lock(wallets.ensure(ownerType, ownerId));
        var previous = wallets.findLocked(key);
        if (previous != null) {
            if (previous.amount().compareTo(amount) != 0) throw new APIException("同一请求编号不能用于不同金额");
            return snapshot(ownerType, ownerId);
        }
        var policy = policy();
        wallet.accrueInterest(policy, LocalDate.now());
        BigDecimal debtBefore=wallet.getDebt();
        BigDecimal fee = BigDecimal.ZERO;
        BigDecimal bonus = BigDecimal.ZERO;
        switch (type) {
            case "RECHARGE" -> bonus = wallet.recharge(amount, policy);
            case "WITHDRAW" -> {
                var result = withdrawFrom(wallet, amount, policy);
                fee = result.fee();
                bonus = result.reclaimedBonus();
            }
            case "REPAY" -> wallet.repay(amount);
            default -> throw new IllegalArgumentException("Unknown wallet operation");
        }
        wallets.save(wallet);
        if("REPAY".equals(type))wallets.reduceLoans(wallet.getId(),debtBefore.subtract(wallet.getDebt()));
        wallets.record(key, type, "RECHARGE".equals(type) ? null : wallet.getId(),
                "RECHARGE".equals(type) ? wallet.getId() : null, amount, fee, bonus, BigDecimal.ZERO, null, "COMPLETED");
        if("REPAY".equals(type))pointEvents.enqueue(ownerId,"REPAY",key,amount);
        return snapshot(ownerType, ownerId);
    }

    private VirtualWallet.Withdrawal withdrawFrom(VirtualWallet wallet, BigDecimal amount, WalletPolicy policy) {
        return wallet.withdraw(amount, policy);
    }

    @Transactional
    public void payOrder(long userId, long businessId, long orderId, BigDecimal amount) {
        if (amount.signum() == 0) return;
        long buyerId = wallets.ensure("USER", userId);
        long sellerId = wallets.ensure("BUSINESS", businessId);
        var pair = wallets.lockPair(buyerId, sellerId);
        var buyer = pair.stream().filter(wallet -> wallet.getId() == buyerId).findFirst().orElseThrow();
        var seller = pair.stream().filter(wallet -> wallet.getId() == sellerId).findFirst().orElseThrow();
        String key = "ORDER:" + orderId;
        var previous = wallets.findLocked(key);
        if (previous != null) {
            if (previous.amount().compareTo(amount) != 0 || !previous.fromWalletId().equals(buyerId)
                    || !previous.toWalletId().equals(sellerId)) throw new APIException("订单支付信息不一致");
            return;
        }
        buyer.accrueInterest(policy(), LocalDate.now());
        var debit = buyer.pay(amount, creditLimit(userId), LocalDate.now());
        if(debit.borrowed().signum()>0)wallets.openLoan(buyerId,key,debit.borrowed(),buyer.getDebtSince().plusDays(policy().graceDays()),policy().dailyInterestRate());
        seller.receiveFrozen(amount);
        wallets.save(buyer);
        wallets.save(seller);
        wallets.record(key, "PAYMENT", buyerId, sellerId, amount, BigDecimal.ZERO,
                debit.bonus(), debit.borrowed(), orderId, "FROZEN");
    }

    @Transactional
    public void completeOrder(long orderId) {
        var payment = wallets.find("ORDER:" + orderId);
        if (payment == null) return;
        var seller = wallets.lock(payment.toWalletId());
        payment = wallets.findLocked("ORDER:" + orderId);
        if (!"FROZEN".equals(payment.status())) return;
        seller.release(payment.amount());
        wallets.save(seller);
        wallets.mark(payment.businessKey(), "COMPLETED");
    }

    @Transactional
    public void refundOrder(long userId, long orderId, BigDecimal legacyAmount) {
        var payment = wallets.find("ORDER:" + orderId);
        if (payment == null) {
            if (legacyAmount.signum() <= 0) return;
            var buyer = wallets.lock(wallets.ensure("USER", userId));
            String key = "LEGACY_REFUND:" + orderId;
            if (wallets.findLocked(key) != null) return;
            buyer.refund(legacyAmount, BigDecimal.ZERO, BigDecimal.ZERO);
            wallets.save(buyer);
            wallets.record(key, "REFUND", null, buyer.getId(), legacyAmount, BigDecimal.ZERO,
                    BigDecimal.ZERO, BigDecimal.ZERO, orderId, "COMPLETED");
            return;
        }
        var pair = wallets.lockPair(payment.fromWalletId(), payment.toWalletId());
        payment = wallets.findLocked("ORDER:" + orderId);
        if ("REFUNDED".equals(payment.status())) return;
        if (!"FROZEN".equals(payment.status())) throw new APIException("已结算货款不能重复取消");
        var buyer = byId(pair, payment.fromWalletId());
        var seller = byId(pair, payment.toWalletId());
        seller.removeFrozen(payment.amount());
        buyer.accrueInterest(policy(), LocalDate.now());
        BigDecimal previousDebt=buyer.getDebt();
        buyer.refund(payment.amount(), payment.borrowed(), payment.bonus());
        wallets.reduceLoans(buyer.getId(),previousDebt.subtract(buyer.getDebt()),"ORDER:"+orderId);
        wallets.save(buyer);
        wallets.save(seller);
        wallets.mark(payment.businessKey(), "REFUNDED");
        wallets.record("REFUND:" + orderId, "REFUND", seller.getId(), buyer.getId(), payment.amount(),
                BigDecimal.ZERO, payment.bonus(), payment.borrowed(), orderId, "COMPLETED");
    }

    private VirtualWallet byId(List<VirtualWallet> pair, long id) {
        return pair.stream().filter(wallet -> wallet.getId() == id).findFirst().orElseThrow();
    }

    private BigDecimal creditLimit(long userId) {
        var asset = assets.findByUserId(userId);
        return asset != null && asset.getMembershipExpire() != null && asset.getMembershipExpire().isAfter(LocalDateTime.now())
                ? memberships.status(userId).tier().creditLimit() : BigDecimal.ZERO;
    }

    public record Snapshot(VirtualWallet wallet, BigDecimal creditLimit, BigDecimal availableCredit, WalletPolicy policy) {}

    @Transactional
    public List<WalletRepository.Loan> loans(long userId){return wallets.loans(wallets.ensure("USER",userId));}
    @Transactional
    public void payMembership(long userId,BigDecimal amount,String requestKey) {
        long buyerId=wallets.ensure("USER",userId),platformId=wallets.ensure("PLATFORM",1);
        var pair=wallets.lockPair(buyerId,platformId);
        String key="MEMBERSHIP:"+userId+":"+requestKey;
        var previous=wallets.findLocked(key);
        if(previous!=null){if(previous.amount().compareTo(amount)!=0)throw new APIException("会员支付请求金额不一致");return;}
        var buyer=byId(pair,buyerId);var platform=byId(pair,platformId);
        var debit=buyer.pay(amount,BigDecimal.ZERO,LocalDate.now());
        platform.receiveFrozen(amount);platform.release(amount);
        wallets.save(buyer);wallets.save(platform);
        wallets.record(key,"MEMBERSHIP",buyerId,platformId,amount,BigDecimal.ZERO,debit.bonus(),BigDecimal.ZERO,null,"COMPLETED");
    }
}
