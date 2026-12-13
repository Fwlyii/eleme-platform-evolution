package elm_bk.wallet.service;

import elm_bk.evolution.PolicyRepository;
import elm_bk.evolution.RequestKeys;
import elm_bk.exception.APIException;
import elm_bk.loyalty.service.MembershipService;
import elm_bk.mapper.AssetMapper;
import elm_bk.points.service.PointsEventService;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletLoanStatus;
import elm_bk.wallet.domain.WalletOwnerType;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.domain.WalletTransactionStatus;
import elm_bk.wallet.domain.WalletTransactionType;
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
    private static final String WALLET_POLICY_KEY = "wallet";
    private static final long PLATFORM_OWNER_ID = 1L;
    private static final int MIN_PAGE_SIZE = 1;
    private static final int MAX_PAGE_SIZE = 100;

    private final WalletRepository wallets;
    private final PolicyRepository policies;
    private final AssetMapper assets;
    private final MembershipService memberships;
    private final PointsEventService pointEvents;

    @Value("${app.demo.enabled:false}")
    private boolean demoEnabled;

    public WalletPolicy policy() {
        return policies.get(WALLET_POLICY_KEY, WalletPolicy.class, WalletPolicy.defaults());
    }

    @Transactional
    public Snapshot snapshot(String ownerType, long ownerId) {
        return snapshot(WalletOwnerType.fromCode(ownerType), ownerId);
    }

    @Transactional
    public Snapshot snapshot(WalletOwnerType ownerType, long ownerId) {
        var wallet = wallets.lock(wallets.ensure(ownerType, ownerId));
        WalletPolicy policy = policy();
        wallet.accrueInterest(policy, LocalDate.now());
        wallets.save(wallet);
        BigDecimal credit = ownerType == WalletOwnerType.USER ? creditLimit(ownerId) : BigDecimal.ZERO;
        BigDecimal availableCredit = credit.subtract(wallet.getDebt()).max(BigDecimal.ZERO);
        return new Snapshot(wallet, credit, availableCredit, policy);
    }

    @Transactional
    public LedgerSummary ledgerSummary(WalletOwnerType ownerType, long ownerId) {
        var snap = snapshot(ownerType, ownerId);
        var wallet = snap.wallet();
        return new LedgerSummary(
                wallet.getId(),
                wallet.getBalance(),
                wallet.getBonus(),
                wallet.withdrawablePrincipal(),
                wallet.getFrozen(),
                wallet.getDebt(),
                wallet.getInterest(),
                wallet.totalDue(),
                snap.creditLimit(),
                snap.availableCredit()
        );
    }

    @Transactional
    public List<TransactionSummary> history(String ownerType, long ownerId, int limit) {
        return history(WalletOwnerType.fromCode(ownerType), ownerId, null, null, limit);
    }

    @Transactional
    public List<TransactionSummary> history(WalletOwnerType ownerType, long ownerId, int limit) {
        return history(ownerType, ownerId, null, null, limit);
    }

    @Transactional
    public List<TransactionSummary> history(WalletOwnerType ownerType, long ownerId,
                                            String typeCode, Long beforeId, int limit) {
        return historyPage(ownerType, ownerId, typeCode, beforeId, limit).items();
    }

    @Transactional
    public TransactionPage historyPage(WalletOwnerType ownerType, long ownerId,
                                       String typeCode, Long beforeId, int limit) {
        int clamped = Math.max(MIN_PAGE_SIZE, Math.min(MAX_PAGE_SIZE, limit));
        WalletTransactionType type = WalletTransactionType.parseOptional(typeCode);
        long walletId = wallets.ensure(ownerType, ownerId);
        List<TransactionSummary> rows = wallets.history(walletId, type, beforeId, clamped + 1).stream()
                .map(TransactionSummary::from)
                .toList();
        boolean hasMore = rows.size() > clamped;
        List<TransactionSummary> items = hasMore ? rows.subList(0, clamped) : rows;
        Long nextBeforeId = hasMore && !items.isEmpty() ? items.get(items.size() - 1).id() : null;
        return new TransactionPage(items, hasMore, nextBeforeId);
    }

    @Transactional
    public Snapshot recharge(long userId, BigDecimal amount, String requestKey) {
        if (!demoEnabled) {
            throw new APIException("模拟充值仅在课程演示环境开放");
        }
        return mutate(WalletOwnerType.USER, userId, WalletTransactionType.RECHARGE, amount, requestKey);
    }

    @Transactional
    public Snapshot withdraw(String ownerType, long ownerId, BigDecimal amount, String requestKey) {
        return withdraw(WalletOwnerType.fromCode(ownerType), ownerId, amount, requestKey);
    }

    @Transactional
    public Snapshot withdraw(WalletOwnerType ownerType, long ownerId, BigDecimal amount, String requestKey) {
        return mutate(ownerType, ownerId, WalletTransactionType.WITHDRAW, amount, requestKey);
    }

    @Transactional
    public VirtualWallet.WithdrawalPreview previewWithdrawal(WalletOwnerType ownerType, long ownerId,
                                                             BigDecimal amount) {
        var snap = snapshot(ownerType, ownerId);
        return snap.wallet().previewWithdrawal(amount, snap.policy());
    }

    @Transactional
    public Snapshot repay(long userId, BigDecimal amount, String requestKey) {
        assets.ensure(userId);
        assets.lockByUserId(userId);
        return mutate(WalletOwnerType.USER, userId, WalletTransactionType.REPAY, amount, requestKey);
    }

    private Snapshot mutate(WalletOwnerType ownerType, long ownerId, WalletTransactionType type,
                            BigDecimal amount, String requestKey) {
        BigDecimal normalizedAmount = VirtualWallet.positiveMoney(amount);
        String key = type.name() + ":" + ownerType.name() + ":" + ownerId + ":" + RequestKeys.require(requestKey);
        var wallet = wallets.lock(wallets.ensure(ownerType, ownerId));
        var previous = wallets.findLocked(key);
        if (previous != null) {
            if (previous.amount().compareTo(normalizedAmount) != 0) {
                throw new APIException("同一请求编号不能用于不同金额");
            }
            return snapshot(ownerType, ownerId);
        }
        var policy = policy();
        wallet.accrueInterest(policy, LocalDate.now());
        BigDecimal debtBefore = wallet.getDebt();
        BigDecimal fee = BigDecimal.ZERO;
        BigDecimal bonus = BigDecimal.ZERO;
        switch (type) {
            case RECHARGE -> bonus = wallet.recharge(normalizedAmount, policy);
            case WITHDRAW -> {
                var result = wallet.withdraw(normalizedAmount, policy);
                fee = result.fee();
                bonus = result.reclaimedBonus();
            }
            case REPAY -> wallet.repay(normalizedAmount);
            default -> throw new IllegalArgumentException("Unknown wallet operation: " + type);
        }
        wallets.save(wallet);
        if (type == WalletTransactionType.REPAY) {
            wallets.reduceLoans(wallet.getId(), debtBefore.subtract(wallet.getDebt()));
        }
        Long fromWalletId = type == WalletTransactionType.RECHARGE ? null : wallet.getId();
        Long toWalletId = type == WalletTransactionType.RECHARGE ? wallet.getId() : null;
        wallets.record(
                key, type, fromWalletId, toWalletId, normalizedAmount,
                fee, bonus, BigDecimal.ZERO, null, WalletTransactionStatus.COMPLETED
        );
        if (type == WalletTransactionType.REPAY) {
            pointEvents.enqueue(ownerId, WalletTransactionType.REPAY.name(), key, normalizedAmount);
        }
        return snapshot(ownerType, ownerId);
    }

    @Transactional
    public void payOrder(long userId, long businessId, long orderId, BigDecimal amount) {
        if (amount.signum() == 0) {
            return;
        }
        long buyerId = wallets.ensure(WalletOwnerType.USER, userId);
        long sellerId = wallets.ensure(WalletOwnerType.BUSINESS, businessId);
        var pair = wallets.lockPair(buyerId, sellerId);
        var buyer = byId(pair, buyerId);
        var seller = byId(pair, sellerId);
        String key = "ORDER:" + orderId;
        var previous = wallets.findLocked(key);
        if (previous != null) {
            if (previous.amount().compareTo(amount) != 0
                    || !previous.fromWalletId().equals(buyerId)
                    || !previous.toWalletId().equals(sellerId)) {
                throw new APIException("订单支付信息不一致");
            }
            return;
        }
        WalletPolicy policy = policy();
        LocalDate today = LocalDate.now();
        buyer.accrueInterest(policy, today);
        var debit = buyer.pay(amount, creditLimit(userId), today);
        if (debit.borrowed().signum() > 0) {
            wallets.openLoan(
                    buyerId, key, debit.borrowed(),
                    buyer.getDebtSince().plusDays(policy.graceDays()),
                    policy.dailyInterestRate()
            );
        }
        seller.receiveFrozen(amount);
        wallets.save(buyer);
        wallets.save(seller);
        wallets.record(
                key, WalletTransactionType.PAYMENT, buyerId, sellerId, amount,
                BigDecimal.ZERO, debit.bonus(), debit.borrowed(), orderId, WalletTransactionStatus.FROZEN
        );
    }

    @Transactional
    public void completeOrder(long orderId) {
        var payment = wallets.find("ORDER:" + orderId);
        if (payment == null) {
            return;
        }
        var seller = wallets.lock(payment.toWalletId());
        payment = wallets.findLocked("ORDER:" + orderId);
        if (!WalletTransactionStatus.FROZEN.name().equals(payment.status())) {
            return;
        }
        seller.release(payment.amount());
        wallets.save(seller);
        wallets.mark(payment.businessKey(), WalletTransactionStatus.COMPLETED);
    }

    @Transactional
    public void refundOrder(long userId, long orderId, BigDecimal legacyAmount) {
        var payment = wallets.find("ORDER:" + orderId);
        if (payment == null) {
            if (legacyAmount.signum() <= 0) {
                return;
            }
            var buyer = wallets.lock(wallets.ensure(WalletOwnerType.USER, userId));
            String key = "LEGACY_REFUND:" + orderId;
            if (wallets.findLocked(key) != null) {
                return;
            }
            buyer.refund(legacyAmount, BigDecimal.ZERO, BigDecimal.ZERO);
            wallets.save(buyer);
            wallets.record(
                    key, WalletTransactionType.REFUND, null, buyer.getId(), legacyAmount,
                    BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, orderId, WalletTransactionStatus.COMPLETED
            );
            return;
        }
        var pair = wallets.lockPair(payment.fromWalletId(), payment.toWalletId());
        payment = wallets.findLocked("ORDER:" + orderId);
        if (WalletTransactionStatus.REFUNDED.name().equals(payment.status())) {
            return;
        }
        if (!WalletTransactionStatus.FROZEN.name().equals(payment.status())) {
            throw new APIException("已结算货款不能重复取消");
        }
        var buyer = byId(pair, payment.fromWalletId());
        var seller = byId(pair, payment.toWalletId());
        seller.removeFrozen(payment.amount());
        buyer.accrueInterest(policy(), LocalDate.now());
        BigDecimal previousDebt = buyer.getDebt();
        buyer.refund(payment.amount(), payment.borrowed(), payment.bonus());
        wallets.reduceLoans(buyer.getId(), previousDebt.subtract(buyer.getDebt()), "ORDER:" + orderId);
        wallets.save(buyer);
        wallets.save(seller);
        wallets.mark(payment.businessKey(), WalletTransactionStatus.REFUNDED);
        wallets.record(
                "REFUND:" + orderId, WalletTransactionType.REFUND, seller.getId(), buyer.getId(), payment.amount(),
                BigDecimal.ZERO, payment.bonus(), payment.borrowed(), orderId, WalletTransactionStatus.COMPLETED
        );
    }

    @Transactional
    public List<LoanSummary> loans(long userId) {
        return loans(userId, null, null, MAX_PAGE_SIZE);
    }

    @Transactional
    public List<LoanSummary> loans(long userId, Long beforeId, int limit) {
        return loans(userId, null, beforeId, limit);
    }

    @Transactional
    public List<LoanSummary> loans(long userId, String statusCode, Long beforeId, int limit) {
        int clamped = Math.max(MIN_PAGE_SIZE, Math.min(MAX_PAGE_SIZE, limit));
        WalletLoanStatus expectedStatus = WalletLoanStatus.parseOptional(statusCode);
        long walletId = wallets.ensure(WalletOwnerType.USER, userId);
        return wallets.loans(walletId, beforeId, clamped).stream()
                .map(LoanSummary::from)
                .filter(row -> expectedStatus == null || expectedStatus.name().equals(row.status()))
                .toList();
    }

    @Transactional
    public void payMembership(long userId, BigDecimal amount, String requestKey) {
        long buyerId = wallets.ensure(WalletOwnerType.USER, userId);
        long platformId = wallets.ensure(WalletOwnerType.PLATFORM, PLATFORM_OWNER_ID);
        var pair = wallets.lockPair(buyerId, platformId);
        String key = "MEMBERSHIP:" + userId + ":" + requestKey;
        var previous = wallets.findLocked(key);
        if (previous != null) {
            if (previous.amount().compareTo(amount) != 0) {
                throw new APIException("会员支付请求金额不一致");
            }
            return;
        }
        var buyer = byId(pair, buyerId);
        var platform = byId(pair, platformId);
        var debit = buyer.pay(amount, BigDecimal.ZERO, LocalDate.now());
        platform.receiveFrozen(amount);
        platform.release(amount);
        wallets.save(buyer);
        wallets.save(platform);
        wallets.record(
                key, WalletTransactionType.MEMBERSHIP, buyerId, platformId, amount,
                BigDecimal.ZERO, debit.bonus(), BigDecimal.ZERO, null, WalletTransactionStatus.COMPLETED
        );
    }

    private VirtualWallet byId(List<VirtualWallet> pair, long id) {
        return pair.stream().filter(wallet -> wallet.getId() == id).findFirst().orElseThrow();
    }

    private BigDecimal creditLimit(long userId) {
        var asset = assets.findByUserId(userId);
        if (asset != null && asset.getMembershipExpire() != null
                && asset.getMembershipExpire().isAfter(LocalDateTime.now())) {
            return memberships.status(userId).tier().creditLimit();
        }
        return BigDecimal.ZERO;
    }

    public record Snapshot(VirtualWallet wallet, BigDecimal creditLimit,
                           BigDecimal availableCredit, WalletPolicy policy) {}

    public record LedgerSummary(long walletId, BigDecimal balance, BigDecimal bonus,
                                BigDecimal withdrawablePrincipal, BigDecimal frozen,
                                BigDecimal debt, BigDecimal interest, BigDecimal totalDue,
                                BigDecimal creditLimit, BigDecimal availableCredit) {}

    public record TransactionSummary(long id, String businessKey, String type, Long fromWalletId, Long toWalletId,
                                     BigDecimal amount, BigDecimal fee, BigDecimal bonus, BigDecimal borrowed,
                                     Long orderId, String status, LocalDateTime createdAt) {
        static TransactionSummary from(WalletRepository.Transaction row) {
            return new TransactionSummary(
                    row.id(), row.businessKey(), row.type(), row.fromWalletId(), row.toWalletId(),
                    row.amount(), row.fee(), row.bonus(), row.borrowed(), row.orderId(), row.status(), row.createdAt()
            );
        }
    }

    public record TransactionPage(List<TransactionSummary> items, boolean hasMore, Long nextBeforeId) {}

    public record LoanSummary(long id, String paymentKey, BigDecimal principal, BigDecimal outstanding,
                              LocalDate borrowedOn, LocalDate dueDate, BigDecimal dailyRate, String status) {
        static LoanSummary from(WalletRepository.Loan row) {
            return new LoanSummary(
                    row.id(), row.paymentKey(), row.principal(), row.outstanding(),
                    row.borrowedOn(), row.dueDate(), row.dailyRate(), row.status()
            );
        }
    }
}
