package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletPolicy;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDate;

import static org.junit.jupiter.api.Assertions.*;

class WalletBoundaryTest {
    private VirtualWallet emptyWallet() {
        return new VirtualWallet(
                1L, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO,
                BigDecimal.ZERO, BigDecimal.ZERO, null, null
        );
    }

    @Test
    void rechargeThresholdIncludesExactBoundary() {
        var wallet = emptyWallet();
        var policy = WalletPolicy.defaults();
        assertEquals(new BigDecimal("0.00"), wallet.recharge(new BigDecimal("999"), policy));
        assertEquals(new BigDecimal("100.00"), wallet.recharge(new BigDecimal("1000"), policy));
        assertEquals(new BigDecimal("2099.00"), wallet.getBalance());
    }

    @Test
    void partialWithdrawalReclaimsBonusProportionally() {
        var wallet = new VirtualWallet(
                1L, new BigDecimal("1100"), BigDecimal.ZERO, new BigDecimal("100"),
                BigDecimal.ZERO, BigDecimal.ZERO, null, null
        );
        var result = wallet.withdraw(new BigDecimal("400"), WalletPolicy.defaults());
        assertEquals(new BigDecimal("40.00"), result.reclaimedBonus());
        assertEquals(new BigDecimal("360.00"), result.received());
        assertEquals(new BigDecimal("60.00"), wallet.getBonus());
    }

    @Test
    void merchantConfirmationReleasesOnlyConfirmedOrderAmount() {
        var wallet = emptyWallet();
        wallet.receiveFrozen(new BigDecimal("70"));
        assertThrows(APIException.class, () -> wallet.withdraw(BigDecimal.ONE, WalletPolicy.defaults()));
        wallet.release(new BigDecimal("50"));
        assertEquals(new BigDecimal("50.00"), wallet.getBalance());
        assertEquals(new BigDecimal("20.00"), wallet.getFrozen());
    }

    @Test
    void mixedPaymentRefundOffsetsBorrowedPrincipalFirst() {
        var wallet = emptyWallet();
        wallet.recharge(new BigDecimal("20"), WalletPolicy.defaults());
        var debit = wallet.pay(new BigDecimal("50"), new BigDecimal("100"), LocalDate.of(2026, 1, 1));
        wallet.refund(new BigDecimal("50"), debit.borrowed(), debit.bonus());
        assertEquals(new BigDecimal("0.00"), wallet.getDebt());
        assertEquals(new BigDecimal("20.00"), wallet.getBalance());
        assertNull(wallet.getDebtSince());
    }

    @Test
    void outOfOrderInterestSettlementNeverMovesCursorBackwards() {
        var wallet = emptyWallet();
        var policy = WalletPolicy.defaults();
        var start = LocalDate.of(2026, 1, 1);
        wallet.pay(new BigDecimal("100.00"), new BigDecimal("100.00"), start);
        wallet.accrueInterest(policy, start.plusDays(32));
        wallet.accrueInterest(policy, start.plusDays(31));
        wallet.accrueInterest(policy, start.plusDays(32));
        assertEquals(new BigDecimal("0.10"), wallet.getInterest());
        assertEquals(start.plusDays(32), wallet.getInterestDate());
    }

    @Test
    void partialRepaymentSettlesInterestBeforePrincipal() {
        var wallet = emptyWallet();
        var policy = WalletPolicy.defaults();
        var start = LocalDate.of(2026, 1, 1);
        wallet.pay(new BigDecimal("100"), new BigDecimal("100"), start);
        wallet.accrueInterest(policy, start.plusDays(32));
        wallet.recharge(new BigDecimal("10"), policy);
        wallet.repay(new BigDecimal("10"));
        assertEquals(new BigDecimal("0.00"), wallet.getInterest());
        assertEquals(new BigDecimal("90.10"), wallet.getDebt());
    }

    @Test
    void legacyDebtWithoutLoanDetailsUsesAccountCycleAndCurrentRate() {
        var wallet = emptyWallet();
        var initialPolicy = WalletPolicy.defaults();
        var updatedPolicy = new WalletPolicy(
                initialPolicy.rechargeThreshold(), initialPolicy.rewardRate(), initialPolicy.withdrawalFeeRate(),
                initialPolicy.memberCreditLimit(), initialPolicy.graceDays(), new BigDecimal("0.0010")
        );
        LocalDate day1 = LocalDate.of(2026, 1, 1);
        wallet.pay(new BigDecimal("100.00"), new BigDecimal("500.00"), day1);
        wallet.pay(new BigDecimal("100.00"), new BigDecimal("500.00"), day1.plusDays(10));
        assertEquals(day1, wallet.getDebtSince());
        wallet.accrueInterest(initialPolicy, day1.plusDays(31));
        assertEquals(new BigDecimal("0.10"), wallet.getInterest());
        wallet.accrueInterest(updatedPolicy, day1.plusDays(32));
        assertEquals(new BigDecimal("0.30"), wallet.getInterest());
    }
}
