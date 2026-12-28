package elm_bk.loyalty.repository;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import elm_bk.exception.APIException;
import elm_bk.loyalty.domain.*;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;

@Repository
@RequiredArgsConstructor
public class LoyaltyRepository {
    private final JdbcTemplate jdbc;

    private final ObjectMapper json;

    public Profile profile(long userId,boolean lock) {
        var rows=jdbc.query("SELECT p.*,a.membership_expire FROM loyalty_profile p LEFT JOIN user_asset a ON a.user_id=p.user_id "
                +"WHERE p.user_id=?"+(lock?" FOR UPDATE":""),(row,index)->new Profile(userId,
                MembershipLevel.valueOf(row.getString("membership_level")),row.getDate("birthday")==null?null:row.getDate("birthday").toLocalDate(),
                row.getObject("membership_expire",LocalDateTime.class)),userId);
        if(!rows.isEmpty())return rows.get(0);
        var expiry=jdbc.query("SELECT membership_expire FROM user_asset WHERE user_id=?",(row,index)->row.getObject("membership_expire",LocalDateTime.class),userId);
        LocalDateTime until=expiry.isEmpty()?null:expiry.get(0);
        return new Profile(userId,until!=null&&until.isAfter(LocalDateTime.now())?MembershipLevel.SILVER:MembershipLevel.NORMAL,null,until);
    }

    public void lock(long userId) {
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(?,0,0) ON DUPLICATE KEY UPDATE user_id=VALUES(user_id)",userId);
        jdbc.queryForObject("SELECT user_id FROM user_asset WHERE user_id=? FOR UPDATE",Long.class,userId);
        jdbc.update("INSERT INTO loyalty_profile(user_id,membership_level) VALUES(?,?) ON DUPLICATE KEY UPDATE user_id=VALUES(user_id)",userId,profile(userId,false).level().name());
        profile(userId,true);
    }

    public void activate(long userId,MembershipLevel level,LocalDateTime expiry) {
        jdbc.update("UPDATE loyalty_profile SET membership_level=? WHERE user_id=?",level.name(),userId);
        jdbc.update("INSERT INTO user_asset(user_id,balance,points,membership_expire) VALUES(?,0,0,?) "
                +"ON DUPLICATE KEY UPDATE membership_expire=VALUES(membership_expire)",userId,expiry);
    }

    public void birthday(long userId,LocalDate birthday) {
        jdbc.update("UPDATE loyalty_profile SET birthday=? WHERE user_id=?",birthday,userId);
    }

    public boolean claim(long userId,String source,String reference) {
        return jdbc.update("INSERT IGNORE INTO loyalty_reward_claim(user_id,source,reference_key) VALUES(?,?,?)",userId,source,reference)==1;
    }

    public int draws(long userId,YearMonth month) {
        return jdbc.queryForObject("SELECT COUNT(*) FROM points_lottery_draw WHERE user_id=? AND month_key=?",Integer.class,userId,month.toString());
    }

    public Draw draw(long userId,String key) {
        var rows=jdbc.query("SELECT * FROM points_lottery_draw WHERE user_id=? AND request_key=?",(row,index)->new Draw(row.getLong("id"),row.getString("request_key"),row.getString("membership_level"),row.getString("prize_name"),row.getInt("points_awarded"),row.getObject("created_at",LocalDateTime.class)),userId,key);
        return rows.isEmpty()?null:rows.get(0);
    }

    public List<Draw> draws(long userId) {
        return jdbc.query("SELECT * FROM points_lottery_draw WHERE user_id=? ORDER BY id DESC LIMIT 100",(row,index)->
                new Draw(row.getLong("id"),row.getString("request_key"),row.getString("membership_level"),row.getString("prize_name"),
                        row.getInt("points_awarded"),row.getObject("created_at",LocalDateTime.class)),userId);
    }

    public Draw saveDraw(long userId,String key,MembershipLevel level,String name,int awarded) {
        jdbc.update("INSERT INTO points_lottery_draw(user_id,month_key,request_key,membership_level,prize_name,points_awarded) VALUES(?,?,?,?,?,?)",
                userId,YearMonth.now().toString(),key,level.name(),name,awarded);
        return draw(userId,key);
    }

    public List<Promotion> promotions() {
        return jdbc.query("SELECT * FROM points_promotion ORDER BY priority DESC,id",(row,index)->{
            try {
                return new Promotion(row.getLong("id"),row.getString("name"),row.getString("description"),MembershipLevel.valueOf(row.getString("minimum_level")),
                        row.getBigDecimal("minimum_amount"),row.getBigDecimal("maximum_amount"),json.readValue(row.getString("food_ids"),new TypeReference<List<Long>>(){}),
                        row.getBigDecimal("multiplier"),row.getInt("priority"),row.getObject("starts_at",LocalDateTime.class),
                        row.getObject("ends_at",LocalDateTime.class),row.getBoolean("enabled"));
            }catch(java.io.IOException exception){throw new IllegalStateException("促销商品配置无效",exception);}
        });
    }

    public void savePromotion(Long id,Promotion promotion) {
        try {
            var values=new ArrayList<Object>(Arrays.asList(promotion.name(),promotion.description(),promotion.minimumLevel().name(),promotion.minimumAmount(),
                    promotion.maximumAmount(),json.writeValueAsString(promotion.foodIds()),promotion.multiplier(),promotion.priority(),promotion.startsAt(),promotion.endsAt(),promotion.enabled()));
            if(id==null)jdbc.update("INSERT INTO points_promotion(name,description,minimum_level,minimum_amount,maximum_amount,food_ids,multiplier,priority,starts_at,ends_at,enabled) VALUES(?,?,?,?,?,?,?,?,?,?,?)",values.toArray());
            else {
                values.add(id);
                if(jdbc.update("UPDATE points_promotion SET name=?,description=?,minimum_level=?,minimum_amount=?,maximum_amount=?,food_ids=?,multiplier=?,priority=?,starts_at=?,ends_at=?,enabled=? WHERE id=?",values.toArray())!=1)throw new APIException("促销活动不存在");
            }
        }catch(com.fasterxml.jackson.core.JsonProcessingException exception){throw new IllegalArgumentException(exception);}
    }

    public void deletePromotion(long id) {jdbc.update("DELETE FROM points_promotion WHERE id=?",id);}

    public List<Long> orderFoods(long orderId) {
        return jdbc.queryForList("SELECT food_id FROM orderdetailet WHERE order_id=?",Long.class,orderId);
    }

    public List<PromotionFood> promotionFoods(List<Long> ids) {
        if(ids.isEmpty())return List.of();
        String placeholders=String.join(",",Collections.nCopies(ids.size(),"?"));
        return jdbc.query("SELECT id,business_id,food_name,food_price,food_img FROM food WHERE id IN ("+placeholders+") AND shelve_status=1 AND (is_deleted IS NULL OR is_deleted=0) ORDER BY id",
                (row,index)->new PromotionFood(row.getLong("id"),row.getLong("business_id"),row.getString("food_name"),row.getBigDecimal("food_price"),row.getString("food_img")),ids.toArray());
    }

    public record PromotionFood(long id,long businessId,String foodName,BigDecimal foodPrice,String foodImg) {}

    public List<Long> birthdayUsers() {
        return jdbc.queryForList("SELECT user_id FROM loyalty_profile WHERE birthday IS NOT NULL",Long.class);
    }

    public record Profile(long userId,MembershipLevel level,LocalDate birthday,LocalDateTime expiresAt) {
        public MembershipLevel activeLevel() {
            if (expiresAt == null || !expiresAt.isAfter(LocalDateTime.now())) return MembershipLevel.NORMAL;
            // 旧版开通接口只写到期日。已有普通档案的有效会员与无档案的有效会员享有相同权益。
            return level == MembershipLevel.NORMAL ? MembershipLevel.SILVER : level;
        }
    }
    public Purchase purchase(long userId,String key) {
        var rows=jdbc.query("SELECT * FROM membership_purchase WHERE user_id=? AND request_key=?",(row,index)->new Purchase(MembershipLevel.valueOf(row.getString("membership_level")),row.getBigDecimal("amount"),row.getObject("expires_at",LocalDateTime.class)),userId,key);
        return rows.isEmpty()?null:rows.get(0);
    }
    public void savePurchase(long userId,String key,MembershipLevel level,BigDecimal amount,LocalDateTime expiry) {
        jdbc.update("INSERT INTO membership_purchase(user_id,request_key,membership_level,amount,expires_at) VALUES(?,?,?,?,?)",userId,key,level.name(),amount,expiry);
    }
    public record Purchase(MembershipLevel level,BigDecimal amount,LocalDateTime expiresAt) {}
    public record Draw(long id,String requestKey,String level,String prizeName,int pointsAwarded,LocalDateTime createdAt) {}
}
