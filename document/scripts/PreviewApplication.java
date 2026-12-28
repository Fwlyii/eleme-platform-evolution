import elm_bk.ElmBkApplication;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.PointsEventService;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import elm_bk.wallet.service.WalletService;
import elm_bk.monitoring.MonitoringService;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import org.springframework.boot.SpringApplication;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;


public class PreviewApplication {
    public static void main(String[] args) {
        var context = SpringApplication.run(ElmBkApplication.class, args);
        var jdbc = context.getBean(JdbcTemplate.class);
        var password = context.getBean(PasswordEncoder.class)
                .encode(System.getenv("REPORT_PREVIEW_PASSWORD"));
        for (String authority : new String[]{"USER", "BUSINESS", "ADMIN"}) {
            jdbc.update("INSERT INTO authority(name) VALUES(?)", authority);
        }
        String[] usernames = {"report_user", "report_seller", "report_admin"};
        String[] authorities = {"USER", "BUSINESS", "ADMIN"};
        for (int index = 0; index < usernames.length; index++) {
            long userId = index + 1;
            jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(?,?,?,1,0)",
                    userId, usernames[index], password);
            jdbc.update("INSERT INTO person(id,first_name,last_name) VALUES(?,?,?)",
                    userId, "演示", "同学");
            jdbc.update("INSERT INTO user_authority(user_id,authority_name) VALUES(?,?)",
                    userId, authorities[index]);
        }
        jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price) VALUES(10,2,'报告演示餐厅',0,0)");
        jdbc.update("INSERT INTO delivery_address(id,user_id,address,contact_name,contact_tel,is_deleted) VALUES(20,1,'校内演示地址','演示同学','13800000000',0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points,membership_expire) VALUES(1,0,0,?)",
                LocalDateTime.now().plusDays(30));
        jdbc.update("INSERT INTO loyalty_profile(user_id,membership_level) VALUES(1,'SILVER')");
        jdbc.update("INSERT INTO orders(id,business_id,customer_id,address_id,order_state,order_total,delivery_price,payment_status) VALUES(100,10,1,20,1,1200,0,'PAID')");
        jdbc.update("INSERT INTO points_product(id,name,points_cost,stock,enabled) VALUES(100,'环保餐具套装',200,100,true)");
        var rules = context.getBean(PointsRepository.class);
        rules.saveRule(null, new PointsRule(null, "订单基础积分", "ORDER", BigDecimal.ONE,
                0, BigDecimal.ZERO, 30, 10, null, null, true));
        var wallet = context.getBean(WalletService.class);
        wallet.recharge(1, new BigDecimal("1000"), "report_recharge_1");
        wallet.payOrder(1, 10, 100, new BigDecimal("1200"));
        var points = context.getBean(PointsService.class);
        points.award(1, 300, 1, "ACTIVITY", "REPORT_NEAR_EXPIRY", "临期批次演示");
        points.award(1, 500, 30, "REVIEW", "REPORT_REVIEW", "评价奖励演示");
        context.getBean(PointsMallService.class).redeem(1, 100, 20, "report_redemption_1");
        var events = context.getBean(PointsEventService.class);
        events.enqueue(1, "ORDER", "ORDER_REWARD:100", new BigDecimal("1200"));
        events.process(jdbc.queryForObject("SELECT id FROM points_event WHERE event_key='ORDER_REWARD:100'", Long.class));
        events.enqueue(1, "ACTIVITY", "REPORT_PENDING_EVENT", BigDecimal.ZERO);
        if (Boolean.parseBoolean(System.getenv("REPORT_PREVIEW_REDESIGN"))) {
            jdbc.update("INSERT INTO food(id,business_id,food_name,food_price) VALUES(310,10,'招牌鸡腿饭',30)");
            jdbc.update("INSERT INTO orders(id,business_id,customer_id,address_id,order_state,order_total,delivery_price,payment_status,order_date,address_snapshot,contact_name_snapshot,contact_tel_snapshot) VALUES(101,10,1,20,0,30,0,'PENDING',CURRENT_TIMESTAMP,'校内演示地址','演示同学','13800000000')");
            jdbc.update("INSERT INTO orderdetailet(order_id,food_id,quantity,food_price,food_name_snapshot) VALUES(101,310,1,30,'招牌鸡腿饭')");
        }
        if (Boolean.parseBoolean(System.getenv("REPORT_PREVIEW_REVIEW"))) {
            // Separate customers keep the last-item test and the zero-balance test independent.
            for (int id : new int[]{4, 5}) {
                jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(?,?,?,1,0)",
                        id, "report_case_" + id, password);
                jdbc.update("INSERT INTO person(id,first_name,last_name) VALUES(?, '演示','同学')", id);
                jdbc.update("INSERT INTO user_authority(user_id,authority_name) VALUES(?,'USER')", id);
                jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(?,0,0)", id);
            }
            jdbc.update("INSERT INTO delivery_address(id,user_id,address,contact_name,contact_tel,is_deleted) VALUES(21,4,'校园一号楼','演示同学','13800000000',0)");
            jdbc.update("INSERT INTO points_product(id,name,points_cost,stock,enabled) VALUES(101,'餐具',100,1,true)");
            points.award(4, 80, 1, "REVIEW", "REVIEW_LAST", "评价奖励");
            points.award(4, 100, 30, "ORDER", "ORDER_LAST", "订单奖励");
            jdbc.update("INSERT INTO business(id,user_id,business_name,start_price,delivery_price) VALUES(11,2,'结算演示餐厅',0,0)");
            jdbc.update("INSERT INTO orders(id,business_id,customer_id,order_state,order_total,delivery_price,payment_status) VALUES(1034,11,5,1,54.59,0,'PAID')");
            wallet.recharge(5, new BigDecimal("100"), "fund_settlement");
            wallet.payOrder(5, 11, 1034, new BigDecimal("54.59"));
            var monitor = context.getBean(MonitoringService.class);
            System.out.println("REPORT_PREVIEW_READY");
            // Only the local capture process can advance these isolated scenarios.
            var commands = new java.util.Scanner(System.in);
            while (commands.hasNextLine()) {
                var command = commands.nextLine();
                switch (command) {
                    case "settle" -> wallet.completeOrder(1034);
                    case "arm" -> monitor.configure(java.util.List.of(
                            new MonitoringService.Rule("GET /api/user", "TPS", 1, 60, true)));
                    case "evaluate" -> monitor.evaluate();
                    default -> throw new IllegalArgumentException("Unknown preview scenario");
                }
                System.out.println("REPORT_DONE " + command);
            }
            context.close();
        } else {
            System.out.println("REPORT_PREVIEW_READY");
        }
    }
}
