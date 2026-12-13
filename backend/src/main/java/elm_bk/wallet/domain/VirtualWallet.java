package elm_bk.wallet.domain;

import elm_bk.exception.APIException;
import lombok.Getter;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

@Getter
public class VirtualWallet {
    private final long id;
    private BigDecimal balance;
    private BigDecimal frozen;
    private BigDecimal bonus;
    private BigDecimal debt;
    private BigDecimal interest;
    private LocalDate debtSince;
    private LocalDate interestDate;

    public VirtualWallet(long id, BigDecimal balance, BigDecimal frozen, BigDecimal bonus,
                         BigDecimal debt, BigDecimal interest, LocalDate debtSince, LocalDate interestDate) {
        this.id = id;
        this.balance = money(balance);
        this.frozen = money(frozen);
        this.bonus = money(bonus);
        this.debt = money(debt);
        this.interest = interest.setScale(8, RoundingMode.UNNECESSARY);
        this.debtSince = debtSince;
        this.interestDate = interestDate;
        verify();
    }

    public BigDecimal recharge(BigDecimal amount, WalletPolicy policy) {
        amount = positiveMoney(amount);
        BigDecimal reward = amount.compareTo(policy.rechargeThreshold()) >= 0
                ? amount.multiply(policy.rewardRate()).setScale(2, RoundingMode.DOWN) : money(BigDecimal.ZERO);
        balance = balance.add(amount).add(reward);
        bonus = bonus.add(reward);
        verify();
        return reward;
    }

    public Withdrawal withdraw(BigDecimal amount, WalletPolicy policy) {
        WithdrawalPreview preview = previewWithdrawal(amount, policy);
        balance = preview.remainingBalance();
        bonus = preview.remainingBonus();
        verify();
        return new Withdrawal(preview.netReceived(), preview.fee(), preview.reclaimedBonus());
    }

    public WithdrawalPreview previewWithdrawal(BigDecimal amount, WalletPolicy policy) {
        BigDecimal requested = positiveMoney(amount);
        BigDecimal principal = withdrawablePrincipal();
        if (requested.compareTo(principal) > 0) {
            throw new APIException("可提现本金不足，奖励金和冻结资金不可提现");
        }
        BigDecimal reclaimed = principal.signum() == 0
                ? money(BigDecimal.ZERO)
                : bonus.multiply(requested).divide(principal, 2, RoundingMode.UP).min(bonus);
        BigDecimal fee = requested.multiply(policy.withdrawalFeeRate()).setScale(2, RoundingMode.UP).min(requested);
        BigDecimal remainingBalance = balance.subtract(requested).subtract(reclaimed);
        BigDecimal remainingBonus = bonus.subtract(reclaimed);
        return new WithdrawalPreview(
                requested, principal, fee, reclaimed, requested.subtract(fee), remainingBalance, remainingBonus
        );
    }

    public Debit pay(BigDecimal amount, BigDecimal creditLimit, LocalDate today) {
        amount = positiveMoney(amount);
        BigDecimal borrowed = amount.subtract(balance).max(BigDecimal.ZERO);
        if (debt.add(borrowed).compareTo(creditLimit.max(debt)) > 0) throw new APIException("钱包余额与可用透支额度不足");
        BigDecimal usedBonus = amount.min(bonus);
        balance = balance.subtract(amount).max(BigDecimal.ZERO);
        bonus = bonus.subtract(usedBonus);
        if (borrowed.signum() > 0 && debt.signum() == 0) {
            debtSince = today;
            interestDate = today;
        }
        debt = debt.add(borrowed);
        verify();
        return new Debit(borrowed, usedBonus);
    }

    public void receiveFrozen(BigDecimal amount) {
        frozen = frozen.add(positiveMoney(amount));
        verify();
    }

    public void release(BigDecimal amount) {
        removeFrozen(amount);
        balance = balance.add(amount);
        verify();
    }

    public void removeFrozen(BigDecimal amount) {
        amount = positiveMoney(amount);
        if (frozen.compareTo(amount) < 0) throw new APIException("订单冻结金额不足");
        frozen = frozen.subtract(amount);
    }

    public void refund(BigDecimal amount, BigDecimal borrowed, BigDecimal returnedBonus) {
        amount = positiveMoney(amount);
        BigDecimal repaid = debt.min(borrowed).min(amount);
        debt = debt.subtract(repaid);
        balance = balance.add(amount.subtract(repaid));
        bonus = bonus.add(returnedBonus);
        clearDebtDate();
        verify();
    }

    public void accrueInterest(WalletPolicy policy, LocalDate today) {
        // 时钟回拨或晚到的结算不能将计息游标向前重置。
        if (debt.signum() == 0 || (interestDate != null && !today.isAfter(interestDate))) return;
        LocalDate from = debtSince.plusDays(policy.graceDays());
        if (interestDate != null && interestDate.isAfter(from)) from = interestDate;
        long days = Math.max(0, ChronoUnit.DAYS.between(from, today));
        if (days > 0) {
            interest = interest.add(debt.multiply(policy.dailyInterestRate()).multiply(BigDecimal.valueOf(days))
                    .setScale(8, RoundingMode.HALF_UP));
        }
        interestDate = today;
        verify();
    }

    public void repay(BigDecimal amount) {
        amount = positiveMoney(amount);
        if (amount.compareTo(balance.subtract(bonus)) > 0) throw new APIException("还款需要足够的非奖励余额");
        if (amount.compareTo(debt.add(getInterest())) > 0) throw new APIException("还款金额超过待还本息");
        BigDecimal interestPaid = amount.min(getInterest());
        interest = interest.subtract(interestPaid);
        debt = debt.subtract(amount.subtract(interestPaid));
        balance = balance.subtract(amount);
        if (debt.signum() == 0 && getInterest().signum() == 0) interest = BigDecimal.ZERO;
        clearDebtDate();
        verify();
    }

    private void clearDebtDate() {
        if (debt.signum() == 0) {
            debtSince = null;
            interestDate = null;
        }
    }

    public BigDecimal getInterest() { return interest.setScale(2, RoundingMode.DOWN); }

    public BigDecimal accruedInterest() { return interest; }

    public BigDecimal withdrawablePrincipal() {
        return balance.subtract(bonus);
    }

    public BigDecimal totalDue() {
        return debt.add(getInterest());
    }

    private void verify() {
        if (balance.signum() < 0 || frozen.signum() < 0 || bonus.signum() < 0 || debt.signum() < 0
                || interest.signum() < 0 || bonus.compareTo(balance) > 0) {
            throw new IllegalStateException("钱包资金状态不一致");
        }
    }

    public static BigDecimal positiveMoney(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0 || amount.scale() > 2
                || amount.compareTo(new BigDecimal("1000000")) > 0) {
            throw new APIException("金额须大于0、不超过1000000元，且最多两位小数");
        }
        return money(amount);
    }

    private static BigDecimal money(BigDecimal amount) {
        return amount.setScale(2, RoundingMode.UNNECESSARY);
    }

    public record Debit(BigDecimal borrowed, BigDecimal bonus) {}
    public record Withdrawal(BigDecimal received, BigDecimal fee, BigDecimal reclaimedBonus) {}
    public record WithdrawalPreview(BigDecimal requestedAmount, BigDecimal withdrawablePrincipal,
                                    BigDecimal fee, BigDecimal reclaimedBonus, BigDecimal netReceived,
                                    BigDecimal remainingBalance, BigDecimal remainingBonus) {}
}
