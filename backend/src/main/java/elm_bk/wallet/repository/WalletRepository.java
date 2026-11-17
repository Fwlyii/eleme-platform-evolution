package elm_bk.wallet.repository;

import elm_bk.wallet.domain.VirtualWallet;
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

    public void openLoan(long walletId,String key,BigDecimal amount,LocalDate due,BigDecimal rate) {
        jdbc.update("INSERT INTO wallet_loan(wallet_id,payment_key,principal,outstanding,borrowed_on,due_date,daily_rate) VALUES(?,?,?,?,?,?,?)",walletId,key,amount,amount,LocalDate.now(),due,rate);
    }

    public void reduceLoans(long walletId,BigDecimal amount) {
        reduceLoans(walletId,amount,"");
    }

    public void reduceLoans(long walletId,BigDecimal amount,String preferredPayment) {
        if(amount.signum()<=0)return;
        var loans=jdbc.queryForList("SELECT id,outstanding FROM wallet_loan WHERE wallet_id=? AND outstanding>0 ORDER BY CASE WHEN payment_key=? THEN 0 ELSE 1 END,id FOR UPDATE",walletId,preferredPayment);
        for(var row:loans) {
            BigDecimal reduction=((BigDecimal)row.get("outstanding")).min(amount);
            BigDecimal remaining=((BigDecimal)row.get("outstanding")).subtract(reduction);
            jdbc.update("UPDATE wallet_loan SET outstanding=?,status=? WHERE id=?",remaining,remaining.signum()==0?"REPAID":"PENDING",row.get("id"));
            amount=amount.subtract(reduction);if(amount.signum()==0)break;
        }
    }

    public List<Loan> loans(long walletId) {
        return jdbc.query("SELECT * FROM wallet_loan WHERE wallet_id=? ORDER BY id DESC LIMIT 100",(row,index)->new Loan(row.getLong("id"),row.getString("payment_key"),row.getBigDecimal("principal"),row.getBigDecimal("outstanding"),row.getDate("borrowed_on").toLocalDate(),row.getDate("due_date").toLocalDate(),row.getBigDecimal("daily_rate"),row.getBigDecimal("outstanding").signum()==0?"REPAID":row.getDate("due_date").toLocalDate().isBefore(LocalDate.now())?"OVERDUE":"PENDING"),walletId);
    }

    public record Loan(long id,String paymentKey,BigDecimal principal,BigDecimal outstanding,LocalDate borrowedOn,LocalDate dueDate,BigDecimal dailyRate,String status) {}

    public long ensure(String ownerType, long ownerId) {
        var existing = jdbc.queryForList("SELECT id FROM virtual_wallet WHERE owner_type=? AND owner_id=?", Long.class, ownerType, ownerId);
        if (!existing.isEmpty()) return existing.get(0);
        BigDecimal initial = BigDecimal.ZERO;
        if ("USER".equals(ownerType)) {
            var balances = jdbc.queryForList("SELECT balance FROM user_asset WHERE user_id=?", BigDecimal.class, ownerId);
            if (!balances.isEmpty()) initial = balances.get(0);
        }
        jdbc.update("INSERT INTO virtual_wallet(owner_type,owner_id,balance) VALUES(?,?,?) "
                + "ON DUPLICATE KEY UPDATE owner_id=VALUES(owner_id)", ownerType, ownerId, initial);
        return jdbc.queryForObject("SELECT id FROM virtual_wallet WHERE owner_type=? AND owner_id=? FOR UPDATE",
                Long.class, ownerType, ownerId);
    }

    public VirtualWallet lock(long id) {
        return jdbc.queryForObject("SELECT * FROM virtual_wallet WHERE id=? FOR UPDATE", this::wallet, id);
    }

    public List<VirtualWallet> lockPair(long first, long second) {
        return jdbc.query("SELECT * FROM virtual_wallet WHERE id IN (?,?) ORDER BY id FOR UPDATE", this::wallet, first, second);
    }

    public void save(VirtualWallet wallet) {
        jdbc.update("UPDATE virtual_wallet SET balance=?,frozen=?,bonus=?,debt=?,interest=?,debt_since=?,interest_date=? WHERE id=?",
                wallet.getBalance(), wallet.getFrozen(), wallet.getBonus(), wallet.getDebt(), wallet.accruedInterest(),
                wallet.getDebtSince(), wallet.getInterestDate(), wallet.getId());
    }

    public Transaction find(String key) {
        var rows = jdbc.query("SELECT * FROM wallet_transaction WHERE business_key=?", this::transaction, key);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public Transaction findLocked(String key) {
        var rows = jdbc.query("SELECT * FROM wallet_transaction WHERE business_key=? FOR UPDATE", this::transaction, key);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public void record(String key, String type, Long from, Long to, BigDecimal amount,
                       BigDecimal fee, BigDecimal bonus, BigDecimal borrowed, Long orderId, String status) {
        jdbc.update("INSERT INTO wallet_transaction(business_key,type,from_wallet_id,to_wallet_id,amount,fee,bonus,borrowed,order_id,status) "
                        + "VALUES(?,?,?,?,?,?,?,?,?,?)", key, type, from, to, amount, fee, bonus, borrowed, orderId, status);
    }

    public void mark(String key, String status) {
        jdbc.update("UPDATE wallet_transaction SET status=? WHERE business_key=?", status, key);
    }

    public List<Transaction> history(long walletId, int limit) {
        return jdbc.query("SELECT * FROM wallet_transaction WHERE from_wallet_id=? OR to_wallet_id=? ORDER BY id DESC LIMIT ?",
                this::transaction, walletId, walletId, limit);
    }

    private VirtualWallet wallet(ResultSet row, int index) throws SQLException {
        return new VirtualWallet(row.getLong("id"), row.getBigDecimal("balance"), row.getBigDecimal("frozen"),
                row.getBigDecimal("bonus"), row.getBigDecimal("debt"), row.getBigDecimal("interest"),
                date(row, "debt_since"), date(row, "interest_date"));
    }

    private LocalDate date(ResultSet row, String name) throws SQLException {
        var value = row.getDate(name);
        return value == null ? null : value.toLocalDate();
    }

    private Transaction transaction(ResultSet row, int index) throws SQLException {
        return new Transaction(row.getLong("id"), row.getString("business_key"), row.getString("type"),
                row.getObject("from_wallet_id", Long.class), row.getObject("to_wallet_id", Long.class),
                row.getBigDecimal("amount"), row.getBigDecimal("fee"), row.getBigDecimal("bonus"), row.getBigDecimal("borrowed"),
                row.getObject("order_id", Long.class), row.getString("status"), row.getObject("created_at",LocalDateTime.class));
    }

    public record Transaction(long id, String businessKey, String type, Long fromWalletId, Long toWalletId,
                              BigDecimal amount, BigDecimal fee, BigDecimal bonus, BigDecimal borrowed,
                              Long orderId, String status, LocalDateTime createdAt) {}
}
