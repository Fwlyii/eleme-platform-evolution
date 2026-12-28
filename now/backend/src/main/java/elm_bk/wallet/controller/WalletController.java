package elm_bk.wallet.controller;

import elm_bk.result.HttpResult;
import elm_bk.service.CurrentUserService;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletOwnerType;
import elm_bk.wallet.domain.WalletPolicy;
import elm_bk.wallet.service.BusinessWalletAccess;
import elm_bk.wallet.service.WalletService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

@RestController
@RequestMapping("/api/v1/wallet")
@RequiredArgsConstructor
public class WalletController {
    private final WalletService wallets;
    private final CurrentUserService current;
    private final BusinessWalletAccess access;

    @GetMapping("/me")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletView> me() {
        return HttpResult.success(WalletView.from(wallets.snapshot(WalletOwnerType.USER, current.requireUserId())));
    }

    @GetMapping("/summary")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<LedgerSummaryView> summary() {
        return HttpResult.success(LedgerSummaryView.from(
                wallets.ledgerSummary(WalletOwnerType.USER, current.requireUserId())
        ));
    }

    @GetMapping("/transactions")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<List<TransactionView>> transactions(@RequestParam(required = false) String type,
                                                          @RequestParam(required = false) Long beforeId,
                                                          @RequestParam(defaultValue = "30") int limit) {
        return HttpResult.success(
                wallets.history(WalletOwnerType.USER, current.requireUserId(), type, beforeId, limit).stream()
                        .map(TransactionView::from).toList()
        );
    }

    @GetMapping("/transactions/page")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<TransactionPageView> transactionsPage(@RequestParam(required = false) String type,
                                                            @RequestParam(required = false) Long beforeId,
                                                            @RequestParam(defaultValue = "20") int limit) {
        return HttpResult.success(TransactionPageView.from(
                wallets.historyPage(WalletOwnerType.USER, current.requireUserId(), type, beforeId, limit)
        ));
    }

    @GetMapping("/loans")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<List<LoanView>> loans(@RequestParam(required = false) String status,
                                            @RequestParam(required = false) Long beforeId,
                                            @RequestParam(defaultValue = "100") int limit) {
        return HttpResult.success(wallets.loans(current.requireUserId(), status, beforeId, limit).stream()
                .map(LoanView::from).toList());
    }

    @GetMapping("/recharge/preview")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<RechargePreviewView> rechargePreview(@RequestParam BigDecimal amount) {
        var quote = wallets.previewRecharge(amount);
        return HttpResult.success(new RechargePreviewView(quote.reward(), quote.rechargeThreshold(), quote.rewardRate()));
    }

    @PostMapping("/recharge")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletView> recharge(@Valid @RequestBody RechargeRequest request) {
        return HttpResult.success(WalletView.from(
                wallets.recharge(current.requireUserId(), request.amount(), request.requestKey(), request.expectedBonus())
        ));
    }

    @PostMapping("/withdraw")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletView> withdraw(@Valid @RequestBody WithdrawalRequest request) {
        return HttpResult.success(WalletView.from(
                wallets.withdraw(WalletOwnerType.USER, current.requireUserId(), request.amount(),
                        request.requestKey(), request.confirmation())
        ));
    }

    @GetMapping("/withdraw/preview")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WithdrawalPreviewView> withdrawPreview(@RequestParam BigDecimal amount) {
        return HttpResult.success(WithdrawalPreviewView.from(
                wallets.previewWithdrawal(WalletOwnerType.USER, current.requireUserId(), amount)
        ));
    }

    @PostMapping("/repay")
    @PreAuthorize("hasAuthority('USER')")
    public HttpResult<WalletView> repay(@Valid @RequestBody MoneyRequest request) {
        return HttpResult.success(WalletView.from(
                wallets.repay(current.requireUserId(), request.amount(), request.requestKey())
        ));
    }

    @GetMapping("/business/{businessId}")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<WalletView> business(@PathVariable long businessId) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(WalletView.from(wallets.snapshot(WalletOwnerType.BUSINESS, businessId)));
    }

    @GetMapping("/business/{businessId}/summary")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<LedgerSummaryView> businessSummary(@PathVariable long businessId) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(LedgerSummaryView.from(
                wallets.ledgerSummary(WalletOwnerType.BUSINESS, businessId)
        ));
    }

    @GetMapping("/business/{businessId}/transactions")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<List<TransactionView>> businessHistory(@PathVariable long businessId,
                                                             @RequestParam(required = false) String type,
                                                             @RequestParam(required = false) Long beforeId,
                                                             @RequestParam(defaultValue = "50") int limit) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(
                wallets.history(WalletOwnerType.BUSINESS, businessId, type, beforeId, limit).stream()
                        .map(TransactionView::from).toList()
        );
    }

    @GetMapping("/business/{businessId}/transactions/page")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<TransactionPageView> businessHistoryPage(@PathVariable long businessId,
                                                               @RequestParam(required = false) String type,
                                                               @RequestParam(required = false) Long beforeId,
                                                               @RequestParam(defaultValue = "20") int limit) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(TransactionPageView.from(
                wallets.historyPage(WalletOwnerType.BUSINESS, businessId, type, beforeId, limit)
        ));
    }

    @PostMapping("/business/{businessId}/withdraw")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<WalletView> businessWithdraw(@PathVariable long businessId,
                                                   @Valid @RequestBody WithdrawalRequest request) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(WalletView.from(
                wallets.withdraw(WalletOwnerType.BUSINESS, businessId, request.amount(),
                        request.requestKey(), request.confirmation())
        ));
    }

    @GetMapping("/business/{businessId}/withdraw/preview")
    @PreAuthorize("hasAuthority('BUSINESS')")
    public HttpResult<WithdrawalPreviewView> businessWithdrawPreview(@PathVariable long businessId,
                                                                     @RequestParam BigDecimal amount) {
        access.requireOwner(businessId, current.requireUserId());
        return HttpResult.success(WithdrawalPreviewView.from(
                wallets.previewWithdrawal(WalletOwnerType.BUSINESS, businessId, amount)
        ));
    }

    public record LoanView(long id, String paymentKey, BigDecimal principal, BigDecimal outstanding,
                           LocalDate borrowedOn, LocalDate dueDate, BigDecimal dailyRate, String status) {
        static LoanView from(WalletService.LoanSummary row) {
            return new LoanView(
                    row.id(), row.paymentKey(), row.principal(), row.outstanding(),
                    row.borrowedOn(), row.dueDate(), row.dailyRate(), row.status()
            );
        }
    }

    public record TransactionView(long id, String businessKey, String type, Long fromWalletId, Long toWalletId,
                                  BigDecimal amount, BigDecimal fee, BigDecimal bonus, BigDecimal borrowed,
                                  Long orderId, String status, LocalDateTime createdAt) {
        static TransactionView from(WalletService.TransactionSummary row) {
            return new TransactionView(
                    row.id(), row.businessKey(), row.type(), row.fromWalletId(), row.toWalletId(),
                    row.amount(), row.fee(), row.bonus(), row.borrowed(), row.orderId(), row.status(), row.createdAt()
            );
        }
    }

    public record TransactionPageView(List<TransactionView> items, boolean hasMore, Long nextBeforeId) {
        static TransactionPageView from(WalletService.TransactionPage page) {
            return new TransactionPageView(
                    page.items().stream().map(TransactionView::from).toList(),
                    page.hasMore(),
                    page.nextBeforeId()
            );
        }
    }

    public record LedgerSummaryView(long walletId, BigDecimal balance, BigDecimal bonus,
                                    BigDecimal withdrawablePrincipal, BigDecimal frozen,
                                    BigDecimal debt, BigDecimal interest, BigDecimal totalDue,
                                    BigDecimal creditLimit, BigDecimal availableCredit) {
        static LedgerSummaryView from(WalletService.LedgerSummary summary) {
            return new LedgerSummaryView(
                    summary.walletId(), summary.balance(), summary.bonus(), summary.withdrawablePrincipal(),
                    summary.frozen(), summary.debt(), summary.interest(), summary.totalDue(),
                    summary.creditLimit(), summary.availableCredit()
            );
        }
    }

    public record BalanceView(long id, BigDecimal balance, BigDecimal frozen, BigDecimal bonus,
                              BigDecimal debt, BigDecimal interest, LocalDate debtSince, LocalDate interestDate) {}

    public record WalletView(BalanceView wallet, BigDecimal creditLimit, BigDecimal availableCredit,
                             WalletPolicy policy) {
        static WalletView from(WalletService.Snapshot snapshot) {
            var wallet = snapshot.wallet();
            var balance = new BalanceView(
                    wallet.getId(), wallet.getBalance(), wallet.getFrozen(), wallet.getBonus(),
                    wallet.getDebt(), wallet.getInterest(), wallet.getDebtSince(), wallet.getInterestDate()
            );
            return new WalletView(balance, snapshot.creditLimit(), snapshot.availableCredit(), snapshot.policy());
        }
    }

    public record WithdrawalPreviewView(BigDecimal requestedAmount, BigDecimal withdrawablePrincipal,
                                        BigDecimal fee, BigDecimal reclaimedBonus, BigDecimal netReceived,
                                        BigDecimal remainingBalance, BigDecimal remainingBonus) {
        static WithdrawalPreviewView from(VirtualWallet.WithdrawalPreview preview) {
            return new WithdrawalPreviewView(
                    preview.requestedAmount(), preview.withdrawablePrincipal(), preview.fee(),
                    preview.reclaimedBonus(), preview.netReceived(),
                    preview.remainingBalance(), preview.remainingBonus()
            );
        }
    }

    public record WithdrawalRequest(@NotNull BigDecimal amount, String requestKey,
                                    @NotNull BigDecimal expectedNetReceived,
                                    @NotNull BigDecimal expectedReclaimedBonus) {
        VirtualWallet.WithdrawalConfirmation confirmation() {
            return new VirtualWallet.WithdrawalConfirmation(expectedNetReceived, expectedReclaimedBonus);
        }
    }

    public record RechargePreviewView(BigDecimal reward, BigDecimal rechargeThreshold, BigDecimal rewardRate) {}

    public record RechargeRequest(@NotNull BigDecimal amount, String requestKey,
                                  @NotNull BigDecimal expectedBonus) {}

    public record MoneyRequest(@NotNull BigDecimal amount, String requestKey) {}
}
