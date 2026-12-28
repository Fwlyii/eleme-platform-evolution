package elm_bk.wallet.repository;

import elm_bk.wallet.domain.VirtualWallet;
import elm_bk.wallet.domain.WalletLoanStatus;
import elm_bk.wallet.domain.WalletOwnerType;
import elm_bk.wallet.domain.WalletTransactionStatus;
import elm_bk.wallet.domain.WalletTransactionType;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class WalletRepository {
    private final JdbcTemplate jdbc;

    public void openLoan(long walletId, String key, BigDecimal amount, LocalDate due, BigDecimal rate) {
        jdbc.update(
                "INSERT INTO wallet_loan(wallet_id,payment_key,principal,outstanding,borrowed_on,due_date,daily_rate) "
                        + "VALUES(?,?,?,?,?,?,?)",
                walletId, key, amount, amount, LocalDate.now(), due, rate
        );
    }

    public List<VirtualWallet.LoanBalance> lockOutstandingLoans(long walletId) {
        return jdbc.query("""
                SELECT payment_key, outstanding, due_date, daily_rate
                FROM wallet_loan WHERE wallet_id = ? AND outstanding > 0
                ORDER BY id FOR UPDATE
                """, (rs, row) -> new VirtualWallet.LoanBalance(
                rs.getString("payment_key"), rs.getBigDecimal("outstanding"),
                rs.getDate("due_date").toLocalDate(), rs.getBigDecimal("daily_rate")), walletId);
    }

    public List<LegacyBorrowing> lockLegacyBorrowingsFrom(long walletId, long paymentId) {
        // 已结清的明细也必须排除，否则可能把其他历史欠款误记到已还清的订单上。
        return jdbc.query("""
                SELECT t.id, t.borrowed
                FROM wallet_transaction t
                WHERE t.from_wallet_id = ? AND t.id >= ? AND t.type = 'PAYMENT'
                  AND t.borrowed > 0 AND t.status <> 'REFUNDED'
                  AND NOT EXISTS (SELECT 1 FROM wallet_loan l WHERE l.payment_key = t.business_key)
                ORDER BY t.id DESC FOR UPDATE
                """, (rs, row) -> new LegacyBorrowing(rs.getLong("id"), rs.getBigDecimal("borrowed")),
                walletId, paymentId);
    }

    public record LegacyBorrowing(long paymentId, BigDecimal borrowed) {}

    public void updateOutstanding(long walletId, String paymentKey, BigDecimal remaining) {
        var status = remaining.signum() == 0 ? WalletLoanStatus.REPAID : WalletLoanStatus.PENDING;
        int changed = jdbc.update("""
                UPDATE wallet_loan SET outstanding = ?, status = ?
                WHERE wallet_id = ? AND payment_key = ? AND outstanding > 0
                """, remaining, status.name(), walletId, paymentKey);
        if (changed != 1) throw new IllegalStateException("借款记录状态不一致");
    }

    public List<Loan> loans(long walletId) {
        return loans(walletId, null, 100);
    }

    public List<Loan> loans(long walletId, Long beforeId, int limit) {
        return loans(walletId, null, beforeId, limit);
    }

    public List<Loan> loans(long walletId, WalletLoanStatus status, Long beforeId, int limit) {
        // 逾期状态随日期变化，筛选和返回值使用同一个业务日期。
        String filter = status == null ? null : status.name();
        return jdbc.query("""
                SELECT * FROM (
                    SELECT l.*, CASE WHEN outstanding = 0 THEN 'REPAID'
                                     WHEN due_date < ? THEN 'OVERDUE'
                                     ELSE 'PENDING' END AS loan_status
                    FROM wallet_loan l WHERE wallet_id = ? AND (? IS NULL OR id < ?)
                ) loans
                WHERE (? IS NULL OR loan_status = ?)
                ORDER BY id DESC LIMIT ?
                """, this::loan, LocalDate.now(), walletId, beforeId, beforeId, filter, filter, limit);
    }

    public long ensure(WalletOwnerType ownerType, long ownerId) {
        String typeCode = ownerType.name();
        var existing = jdbc.queryForList(
                "SELECT id FROM virtual_wallet WHERE owner_type=? AND owner_id=?",
                Long.class, typeCode, ownerId
        );
        if (!existing.isEmpty()) {
            return existing.get(0);
        }
        BigDecimal initial = BigDecimal.ZERO;
        if (ownerType == WalletOwnerType.USER) {
            var balances = jdbc.queryForList(
                    "SELECT balance FROM user_asset WHERE user_id=?",
                    BigDecimal.class, ownerId
            );
            if (!balances.isEmpty()) {
                initial = balances.get(0);
            }
        }
        jdbc.update(
                "INSERT INTO virtual_wallet(owner_type,owner_id,balance) VALUES(?,?,?) "
                        + "ON DUPLICATE KEY UPDATE owner_id=VALUES(owner_id)",
                typeCode, ownerId, initial
        );
        return jdbc.queryForObject(
                "SELECT id FROM virtual_wallet WHERE owner_type=? AND owner_id=? FOR UPDATE",
                Long.class, typeCode, ownerId
        );
    }

    public VirtualWallet lock(long id) {
        return jdbc.queryForObject(
                "SELECT * FROM virtual_wallet WHERE id=? FOR UPDATE",
                this::wallet, id
        );
    }

    public List<VirtualWallet> lockPair(long first, long second) {
        return jdbc.query(
                "SELECT * FROM virtual_wallet WHERE id IN (?,?) ORDER BY id FOR UPDATE",
                this::wallet, first, second
        );
    }

    public void save(VirtualWallet wallet) {
        jdbc.update(
                "UPDATE virtual_wallet SET balance=?,frozen=?,bonus=?,debt=?,interest=?,debt_since=?,interest_date=? WHERE id=?",
                wallet.getBalance(), wallet.getFrozen(), wallet.getBonus(), wallet.getDebt(),
                wallet.accruedInterest(), wallet.getDebtSince(), wallet.getInterestDate(), wallet.getId()
        );
    }

    public Transaction find(String key) {
        var rows = jdbc.query(
                "SELECT * FROM wallet_transaction WHERE business_key=?",
                this::transaction, key
        );
        return rows.isEmpty() ? null : rows.get(0);
    }

    public Transaction findLocked(String key) {
        var rows = jdbc.query(
                "SELECT * FROM wallet_transaction WHERE business_key=? FOR UPDATE",
                this::transaction, key
        );
        return rows.isEmpty() ? null : rows.get(0);
    }

    public void record(String key, WalletTransactionType type, Long from, Long to, BigDecimal amount,
                       BigDecimal fee, BigDecimal bonus, BigDecimal borrowed, Long orderId,
                       WalletTransactionStatus status) {
        jdbc.update(
                "INSERT INTO wallet_transaction(business_key,type,from_wallet_id,to_wallet_id,amount,fee,bonus,borrowed,order_id,status) "
                        + "VALUES(?,?,?,?,?,?,?,?,?,?)",
                key, type.name(), from, to, amount, fee, bonus, borrowed, orderId, status.name()
        );
    }

    public void mark(String key, WalletTransactionStatus status) {
        jdbc.update(
                "UPDATE wallet_transaction SET status=? WHERE business_key=?",
                status.name(), key
        );
    }

    public List<Transaction> history(long walletId, int limit) {
        return history(walletId, null, null, limit);
    }

    public List<Transaction> history(long walletId, WalletTransactionType type, Long beforeId, int limit) {
        String typeCode = type == null ? null : type.name();
        return jdbc.query(
                "SELECT * FROM wallet_transaction "
                        + "WHERE (from_wallet_id=? OR to_wallet_id=?) "
                        + "AND (? IS NULL OR type=?) "
                        + "AND (? IS NULL OR id < ?) "
                        + "ORDER BY id DESC LIMIT ?",
                this::transaction,
                walletId, walletId, typeCode, typeCode, beforeId, beforeId, limit
        );
    }

    private VirtualWallet wallet(ResultSet row, int index) throws SQLException {
        return new VirtualWallet(
                row.getLong("id"),
                row.getBigDecimal("balance"),
                row.getBigDecimal("frozen"),
                row.getBigDecimal("bonus"),
                row.getBigDecimal("debt"),
                row.getBigDecimal("interest"),
                date(row, "debt_since"),
                date(row, "interest_date")
        );
    }

    private Loan loan(ResultSet row, int index) throws SQLException {
        BigDecimal outstanding = row.getBigDecimal("outstanding");
        LocalDate dueDate = row.getDate("due_date").toLocalDate();
        return new Loan(
                row.getLong("id"),
                row.getString("payment_key"),
                row.getBigDecimal("principal"),
                outstanding,
                row.getDate("borrowed_on").toLocalDate(),
                dueDate,
                row.getBigDecimal("daily_rate"),
                row.getString("loan_status")
        );
    }

    private LocalDate date(ResultSet row, String name) throws SQLException {
        var value = row.getDate(name);
        return value == null ? null : value.toLocalDate();
    }

    private Transaction transaction(ResultSet row, int index) throws SQLException {
        return new Transaction(
                row.getLong("id"),
                row.getString("business_key"),
                row.getString("type"),
                row.getObject("from_wallet_id", Long.class),
                row.getObject("to_wallet_id", Long.class),
                row.getBigDecimal("amount"),
                row.getBigDecimal("fee"),
                row.getBigDecimal("bonus"),
                row.getBigDecimal("borrowed"),
                row.getObject("order_id", Long.class),
                row.getString("status"),
                row.getObject("created_at", LocalDateTime.class)
        );
    }

    public record Loan(long id, String paymentKey, BigDecimal principal, BigDecimal outstanding,
                       LocalDate borrowedOn, LocalDate dueDate, BigDecimal dailyRate, String status) {}

    public record Transaction(long id, String businessKey, String type, Long fromWalletId, Long toWalletId,
                              BigDecimal amount, BigDecimal fee, BigDecimal bonus, BigDecimal borrowed,
                              Long orderId, String status, LocalDateTime createdAt) {}
}
