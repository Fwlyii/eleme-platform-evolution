package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletPolicy;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.time.LocalDate;
import static org.junit.jupiter.api.Assertions.*;

class VirtualWalletTest {
    private VirtualWallet empty() {
        return new VirtualWallet(1, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, null, null);
    }

    @Test
    void withdrawingRechargePrincipalRecoversAllAssociatedRewards() {
        var wallet = empty();
        wallet.recharge(new BigDecimal("1000.00"), WalletPolicy.defaults());
        var withdrawal = wallet.withdraw(new BigDecimal("1000.00"), WalletPolicy.defaults());
        assertEquals(new BigDecimal("900.00"), withdrawal.received());
        assertEquals(new BigDecimal("100.00"), withdrawal.reclaimedBonus());
        assertEquals(new BigDecimal("0.00"), wallet.getBalance());
        assertEquals(new BigDecimal("0.00"), wallet.getBonus());
    }

    @Test
    void frozenFundsCannotBeSpentOrWithdrawn() {
        var wallet = empty();
        wallet.receiveFrozen(new BigDecimal("100.00"));
        assertThrows(APIException.class, () -> wallet.withdraw(BigDecimal.ONE, WalletPolicy.defaults()));
        assertThrows(APIException.class, () -> wallet.pay(BigDecimal.ONE, BigDecimal.ZERO, LocalDate.now()));
        wallet.release(new BigDecimal("100.00"));
        assertEquals(new BigDecimal("100.00"), wallet.getBalance());
    }

    @Test
    void revolvingDebtAccruesOnceAfterGracePeriodAndRepaysInterestFirst() {
        var wallet = empty();
        LocalDate borrowedOn = LocalDate.of(2026, 1, 1);
        wallet.pay(new BigDecimal("100.00"), new BigDecimal("1000.00"), borrowedOn);
        wallet.accrueInterest(WalletPolicy.defaults(), borrowedOn.plusDays(30));
        assertEquals(new BigDecimal("0.00"), wallet.getInterest());
        wallet.accrueInterest(WalletPolicy.defaults(), borrowedOn.plusDays(32));
        wallet.accrueInterest(WalletPolicy.defaults(), borrowedOn.plusDays(32));
        assertEquals(new BigDecimal("0.10"), wallet.getInterest());
        wallet.recharge(new BigDecimal("100.10"), WalletPolicy.defaults());
        wallet.repay(new BigDecimal("100.10"));
        assertEquals(new BigDecimal("0.00"), wallet.getDebt());
        assertEquals(new BigDecimal("0.00"), wallet.getInterest());
        assertNull(wallet.getDebtSince());
    }

    @Test
    void rejectsFractionalCentsAndOverLimitDebtBeforeMutation() {
        var wallet = empty();
        assertThrows(APIException.class, () -> wallet.recharge(new BigDecimal("0.001"), WalletPolicy.defaults()));
        assertThrows(APIException.class, () -> wallet.pay(new BigDecimal("101"), new BigDecimal("100"), LocalDate.now()));
        assertEquals(new BigDecimal("0.00"), wallet.getDebt());
        assertEquals(new BigDecimal("0.00"), wallet.getBalance());
    }

    @Test
    void frequentQueriesDoNotEraseFractionalAccruedInterest() {
        var wallet=empty();
        var policy=WalletPolicy.defaults();
        var start=LocalDate.of(2026,1,1);
        wallet.pay(BigDecimal.ONE,BigDecimal.TEN,start);
        for(int day=1;day<=70;day++) wallet.accrueInterest(policy,start.plusDays(day));
        assertEquals(new BigDecimal("0.02"),wallet.getInterest());
    }

    @Test
    void earlierSettlementCannotChargeTheSameDayTwice() {
        var wallet = empty();
        var start = LocalDate.of(2026, 1, 1);
        wallet.pay(new BigDecimal("100.00"), new BigDecimal("100.00"), start);
        var policy = WalletPolicy.defaults();
        wallet.accrueInterest(policy, start.plusDays(32));
        wallet.accrueInterest(policy, start.plusDays(31));
        wallet.accrueInterest(policy, start.plusDays(32));
        assertEquals(new BigDecimal("0.10"), wallet.getInterest());
        assertEquals(start.plusDays(32), wallet.getInterestDate());
    }
}
