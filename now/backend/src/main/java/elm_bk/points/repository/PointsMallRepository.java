package elm_bk.points.repository;

import elm_bk.exception.APIException;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class PointsMallRepository {
    private final JdbcTemplate jdbc;

    public List<Product> products(boolean admin) {
        return jdbc.query("SELECT * FROM points_product WHERE enabled=TRUE OR ?=TRUE ORDER BY id",
                (row, index) -> new Product(row.getLong("id"), row.getString("name"), row.getInt("points_cost"),
                        row.getInt("stock"), row.getBoolean("enabled")), admin);
    }

    public void save(Long id, Product product) {
        if (id == null) {
            jdbc.update("INSERT INTO points_product(name,points_cost,stock,enabled) VALUES(?,?,?,?)",
                    product.name(), product.pointsCost(), product.stock(), product.enabled());
        } else if (jdbc.update("UPDATE points_product SET name=?,points_cost=?,stock=?,enabled=? WHERE id=?",
                product.name(), product.pointsCost(), product.stock(), product.enabled(), id) != 1) {
            throw new APIException("兑换商品不存在");
        }
    }

    public void delete(long id) {
        jdbc.update("UPDATE points_product SET enabled=FALSE WHERE id=?", id);
    }

    public Product lock(long id) {
        var rows = jdbc.query("SELECT * FROM points_product WHERE id=? FOR UPDATE", (row, index) ->
                new Product(row.getLong("id"), row.getString("name"), row.getInt("points_cost"),
                        row.getInt("stock"), row.getBoolean("enabled")), id);
        if (rows.isEmpty()) throw new APIException("兑换商品不存在");
        return rows.get(0);
    }

    public void takeStock(long id) {
        if (jdbc.update("UPDATE points_product SET stock=stock-1 WHERE id=? AND enabled=TRUE AND stock>0", id) != 1) {
            throw new APIException("PRODUCT_UNAVAILABLE", "商品已下架或库存不足");
        }
    }

    public Redemption previous(long userId, String key) {
        var rows = jdbc.query("SELECT id,product_id,address_id,product_name,points_cost,address_snapshot,created_at FROM points_redemption "
                        + "WHERE user_id=? AND request_key=?", (row, index) -> new Redemption(row.getLong("id"), row.getLong("product_id"),
                        row.getLong("address_id"), row.getString("product_name"), row.getInt("points_cost"), row.getString("address_snapshot"),
                        row.getObject("created_at",java.time.LocalDateTime.class)), userId, key);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public String address(long userId, long addressId) {
        var addresses = jdbc.queryForList("SELECT CONCAT(contact_name,' ',contact_tel,' ',address) FROM delivery_address "
                + "WHERE id=? AND user_id=? AND (is_deleted IS NULL OR is_deleted=0)", String.class, addressId, userId);
        if (addresses.isEmpty()) throw new APIException("请选择自己的有效收货地址");
        return addresses.get(0);
    }

    public void redeem(long userId, Product product, long addressId, String key, String address) {
        jdbc.update("INSERT INTO points_redemption(user_id,product_id,address_id,product_name,points_cost,request_key,address_snapshot) VALUES(?,?,?,?,?,?,?)",
                userId, product.id(), addressId, product.name(), product.pointsCost(), key, address);
    }

    public List<Redemption> history(long userId) {
        return jdbc.query("SELECT * FROM points_redemption WHERE user_id=? ORDER BY id DESC LIMIT 100", (row, index) ->
                new Redemption(row.getLong("id"), row.getLong("product_id"), row.getLong("address_id"), row.getString("product_name"), row.getInt("points_cost"),
                        row.getString("address_snapshot"), row.getObject("created_at",java.time.LocalDateTime.class)), userId);
    }

    public record Product(Long id, @NotBlank @Size(max=100) String name, @Min(1) @Max(1000000) int pointsCost,
                          @Min(0) @Max(1000000) int stock, boolean enabled) {}
    public record Redemption(long id, long productId, long addressId, String productName, int pointsCost,
                             String addressSnapshot, java.time.LocalDateTime createdAt) {}
}
