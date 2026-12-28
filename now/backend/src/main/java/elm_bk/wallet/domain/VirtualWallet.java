package elm_bk.wallet.domain;

import elm_bk.exception.APIException;
import lombok.Getter;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.List;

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

    public static BigDecimal rechargeReward(BigDecimal amount, WalletPolicy policy) {
        BigDecimal principal = positiveMoney(amount);
        return principal.compareTo(policy.rechargeThreshold()) >= 0
                ? principal.multiply(policy.rewardRate()).setScale(2, RoundingMode.DOWN) : money(BigDecimal.ZERO);
    }

    public BigDecimal recharge(BigDecimal amount, WalletPolicy policy) {
        return recharge(amount, policy, null);
    }

    public BigDecimal recharge(BigDecimal amount, WalletPolicy policy, BigDecimal expectedBonus) {
        BigDecimal reward = rechargeReward(amount, policy);
        if (expectedBonus != null && reward.compareTo(expectedBonus) != 0) {
            throw new APIException("QUOTE_CHANGED", "充值奖励已变化，请重新确认");
        }
        balance = balance.add(amount).add(reward);
        bonus = bonus.add(reward);
        verify();
        return reward;
    }

    public Withdrawal withdraw(BigDecimal amount, WalletPolicy policy) {
        return withdraw(amount, policy, null);
    }

    public Withdrawal withdraw(BigDecimal amount, WalletPolicy policy, WithdrawalConfirmation confirmation) {
        WithdrawalPreview preview = previewWithdrawal(amount, policy);
        if (confirmation != null && (preview.netReceived().compareTo(confirmation.netReceived()) != 0
                || preview.reclaimedBonus().compareTo(confirmation.reclaimedBonus()) != 0)) {
            throw new APIException("QUOTE_CHANGED", "提现到账金额或回收奖励已变化，请重新确认");
        }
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
        BigDecimal fee = requested.multiply(policy.withdrawalFeeRate()).setScale(2, RoundingMode.UP);
        BigDecimal netReceived = requested.subtract(fee);
        if (netReceived.signum() <= 0) {
            throw new APIException("PARAM_VERIFIED_FAILED", "扣除手续费后到账金额须大于 0 元，请提高提现金额");
        }
        BigDecimal reclaimed = bonus.multiply(requested).divide(principal, 2, RoundingMode.UP).min(bonus);
        BigDecimal remainingBalance = balance.subtract(requested).subtract(reclaimed);
        BigDecimal remainingBonus = bonus.subtract(reclaimed);
        return new WithdrawalPreview(
                requested, principal, fee, reclaimed, netReceived, remainingBalance, remainingBonus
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
        accrueInterest(List.of(), policy, today);
    }

    public void accrueInterest(List<LoanBalance> loans, WalletPolicy policy, LocalDate today) {
        // 每次改变本金前先结息。所有明细共享游标，但各自使用借款时记录的到期日与日利率。
        if (debt.signum() == 0 || (interestDate != null && !today.isAfter(interestDate))) return;
        BigDecimal unallocated = debt;
        BigDecimal accrued = BigDecimal.ZERO;
        for (var loan : loans) {
            accrued = accrued.add(interestFor(loan.outstanding(), loan.dueDate(), loan.dailyRate(), today));
            unallocated = unallocated.subtract(loan.outstanding());
        }
        if (unallocated.signum() < 0) throw new IllegalStateException("借款明细超过钱包待还本金");
        // 旧账户可能只有汇总欠款，没有对应的借款明细。
        if (unallocated.signum() > 0) {
            accrued = accrued.add(interestFor(unallocated, debtSince.plusDays(policy.graceDays()),
                    policy.dailyInterestRate(), today));
        }
        interest = interest.add(accrued.setScale(8, RoundingMode.HALF_UP));
        interestDate = today;
        verify();
    }

    private BigDecimal interestFor(BigDecimal principal, LocalDate dueDate, BigDecimal rate, LocalDate today) {
        LocalDate from = interestDate != null && interestDate.isAfter(dueDate) ? interestDate : dueDate;
        long days = Math.max(0, ChronoUnit.DAYS.between(from, today));
        return principal.multiply(rate).multiply(BigDecimal.valueOf(days));
    }

    public void repay(BigDecimal amount) {
        amount = positiveMoney(amount);
        if (amount.compareTo(balance.subtract(bonus)) > 0) throw new APIException("还款需要足够的非奖励余额");
        if (amount.compareTo(debt.add(getInterest())) > 0) throw new APIException("还款金额超过待还本息");
        BigDecimal interestPaid = amount.min(getInterest());
        interest = interest.subtract(interestPaid);
        debt = debt.subtract(amount.subtract(interestPaid));
        balance = balance.subtract(amount);
        clearDebtDate();
        verify();
    }

    private void clearDebtDate() {
        if (debt.signum() == 0) {
            if (getInterest().signum() == 0) interest = BigDecimal.ZERO;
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

    public record LoanBalance(String paymentKey, BigDecimal outstanding, LocalDate dueDate, BigDecimal dailyRate) {}

    public record Debit(BigDecimal borrowed, BigDecimal bonus) {}
    public record Withdrawal(BigDecimal received, BigDecimal fee, BigDecimal reclaimedBonus) {}
    public record WithdrawalConfirmation(BigDecimal netReceived, BigDecimal reclaimedBonus) {}
    public record WithdrawalPreview(BigDecimal requestedAmount, BigDecimal withdrawablePrincipal,
                                    BigDecimal fee, BigDecimal reclaimedBonus, BigDecimal netReceived,
                                    BigDecimal remainingBalance, BigDecimal remainingBonus) {}
}
