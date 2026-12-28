package elm_bk.evolution;

import elm_bk.loyalty.service.MembershipService;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import elm_bk.wallet.service.WalletService;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties={
        "spring.datasource.url=${evolution.test.jdbc-url:jdbc:h2:mem:evolution;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000}",
        "spring.datasource.driver-class-name=${evolution.test.jdbc-driver:org.h2.Driver}",
        "spring.datasource.username=${evolution.test.jdbc-user:sa}", "spring.datasource.password=${evolution.test.jdbc-password:}",
        "spring.sql.init.mode=${evolution.test.init-mode:always}",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
abstract class EvolutionFixture {
    @Autowired JdbcTemplate jdbc;
    @Autowired WalletService wallets;
    @Autowired PointsService points;
    @Autowired PointsRepository rules;
    @Autowired PointsMallService mall;
    @Autowired MockMvc mvc;
    @Autowired MembershipService memberships;
    @Autowired EvolutionAdminService adminService;

    @BeforeEach
    void seed() {
        for (String table : List.of("loyalty_profile","loyalty_reward_claim","membership_purchase","points_lottery_draw","points_promotion","points_expiry_notice","points_frozen_reward","wallet_loan","notification","wallet_transaction","virtual_wallet","points_allocation","points_batch","points_operation",
                "points_account","points_event","points_redemption","points_rule","points_product","user_asset_ledger",
                "user_coupon","user_asset","order_status_history","orderdetailet","orders","cart","food","delivery_address",
                "business","user_authority","person","users")) jdbc.update("DELETE FROM " + table);
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0),(2,'seller','unused',1,0)");
        jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price,is_deleted) "
                + "VALUES(10,2,'测试餐厅',0,0,0)");
        jdbc.update("INSERT INTO delivery_address(id,user_id,address,contact_name,contact_tel,is_deleted) VALUES(20,1,'校园一号楼','张同学','13800000000',0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
        rules.saveRule(null, new PointsRule(null,"订单基础积分","ORDER",BigDecimal.ONE,0,BigDecimal.ZERO,30,0,null,null,true));
        jdbc.update("INSERT INTO points_product(id,name,points_cost,stock,enabled) VALUES(30,'餐具',100,1,TRUE)");
    }
}
