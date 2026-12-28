package elm_bk.evolution;

import elm_bk.exception.APIException;
import elm_bk.points.domain.PointsRule;
import elm_bk.points.repository.PointsRepository;
import elm_bk.points.service.PointsMallService;
import elm_bk.points.service.PointsService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:points_boundary;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.sql.init.mode=always",
        "spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql",
        "app.demo.enabled=true"
})
@AutoConfigureMockMvc
@ActiveProfiles("auth-test")
class PointsBoundaryAndPaginationTest {
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private PointsService points;
    @Autowired
    private PointsRepository rules;
    @Autowired
    private PointsMallService mall;
    @Autowired
    private MockMvc mvc;

    @BeforeEach
    void seed() {
        for (String table : List.of("points_frozen_reward", "points_allocation", "points_batch",
                "points_operation", "points_account", "points_event", "points_redemption",
                "points_rule", "points_product", "user_asset", "delivery_address", "users")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("DELETE FROM platform_policy WHERE policy_key<>'evolution_initialized'");
        jdbc.update("INSERT INTO users(id,username,password,activated,is_deleted) VALUES(1,'buyer','unused',1,0)");
        jdbc.update("INSERT INTO delivery_address(id,user_id,address,contact_name,contact_tel,is_deleted) VALUES(20,1,'校园一号楼','张同学','13800000000',0),(21,1,'校园二号楼','张同学','13800000000',0)");
        jdbc.update("INSERT INTO user_asset(user_id,balance,points) VALUES(1,0,0)");
        rules.saveRule(null, new PointsRule(
                null, "订单基础积分", "ORDER", BigDecimal.ONE, 0, BigDecimal.ZERO, 30, 0, null, null, true
        ));
        jdbc.update("INSERT INTO points_product(id,name,points_cost,stock,enabled) VALUES(30,'餐具',100,1,TRUE),(31,'下架礼盒',100,1,FALSE)");
    }

    @Test
    void expiredHistoryKeepsItsSourceAfterFrozenRowsAreRemoved() {
        points.award(1, 12, 1, "REVIEW", "review-1", "评价");
        points.awardFrozen(1, 23, 1, "ORDER", "ORDER_REWARD:42", "订单");
        jdbc.update("UPDATE points_batch SET expires_at=?", LocalDateTime.now().minusMinutes(1));
        jdbc.update("UPDATE points_frozen_reward SET expires_at=?", LocalDateTime.now().minusMinutes(1));
        points.expire(1);

        assertEquals(-23, points.history(1, "EXPIRE", "ORDER", 10).get(0).pointsDelta());
        assertEquals(-12, points.history(1, "EXPIRE", "REVIEW", 10).get(0).pointsDelta());
        assertTrue(points.history(1, "EXPIRE", "ACTIVITY", 10).isEmpty());
        jdbc.update("UPDATE points_operation SET source=NULL WHERE kind='EXPIRE'");
        assertEquals(1, points.history(1, "EXPIRE", "REVIEW", 10).size());
        assertEquals(1, points.history(1, "EXPIRE", "ORDER", 10).size());
    }

    @Test
    void deductsEarliestExpiringBatchesFirstAndSkipsExpiredAllocationsOnRefund() {
        points.award(1L, 100, 30, "ORDER", "grant_long_001", "长期积分");
        points.award(1L, 80, 1, "REVIEW", "grant_short_001", "短期积分");
        points.consume(1L, 120, "ORDER:504", "订单抵扣");

        var allocations = rules.allocations(1L, "ORDER:504");
        assertEquals(2, allocations.size());
        assertEquals("REVIEW", allocations.get(0).source());
        assertEquals(80, allocations.get(0).remaining());
        assertEquals("ORDER", allocations.get(1).source());
        assertEquals(40, allocations.get(1).remaining());
        assertEquals(60, points.snapshot(1L).available());

        jdbc.update("UPDATE points_batch SET expires_at=? WHERE reference_key='grant_short_001'",
                LocalDateTime.now().minusHours(1));
        points.refundOrder(1L, 504L, 120);
        points.refundOrder(1L, 504L, 120);
        assertEquals(40, rules.operation(1L, "REFUND", "ORDER:504"));
        assertEquals(100, points.snapshot(1L).available());
    }

    @Test
    void rejectsExcessDeductionAndEnforcesFrozenRevocationIdempotency() {
        points.award(1L, 1000, 30, "ACTIVITY", "limit_seed_001", "活动积分");
        assertThrows(APIException.class,
                () -> points.useForOrder(1L, 601L, 300, new BigDecimal("10.00")));
        assertEquals(1000, points.snapshot(1L).available());
        assertEquals(new BigDecimal("2.00"),
                points.useForOrder(1L, 602L, 200, new BigDecimal("10.00")));

        points.awardFrozen(1L, 16, 30, "ORDER", "ORDER_REWARD:1035", "订单奖励");
        points.settleReward(1L, 1035L, false);
        points.settleReward(1L, 1035L, false);
        assertEquals(-16, rules.operation(1L, "REVOKE", "ORDER_REWARD:1035"));
        assertEquals(0, points.snapshot(1L).frozen());
    }

    @Test
    void enforcesMallIdempotencyAndRejectsDisabledProducts() {
        points.award(1L, 200, 30, "ACTIVITY", "mall_seed_001", "兑换测试积分");
        var first = mall.redeem(1L, 30L, 20L, "mall_key_0001");
        assertEquals(first.id(), mall.redeem(1L, 30L, 20L, "mall_key_0001").id());
        assertThrows(APIException.class, () -> mall.redeem(1L, 30L, 21L, "mall_key_0001"));
        assertEquals(100, points.snapshot(1L).available());

        assertThrows(APIException.class, () -> mall.redeem(1L, 31L, 20L, "mall_key_0002"));
        assertEquals(100, points.snapshot(1L).available());
        assertEquals(1, jdbc.queryForObject("SELECT stock FROM points_product WHERE id=31", Integer.class));
    }

    @Test
    @WithMockUser(username = "buyer", authorities = "USER")
    void cursorPaginationTraversesPointsOperations() throws Exception {
        points.award(1L, 10, 30, "ACTIVITY", "page_seed_001", "签到1");
        points.award(1L, 20, 30, "ACTIVITY", "page_seed_002", "签到2");
        points.award(1L, 30, 30, "ACTIVITY", "page_seed_003", "签到3");

        var first = points.historyPage(1L, null, null, null, 2);
        assertEquals(2, first.items().size());
        assertTrue(first.hasMore());
        assertNotNull(first.nextBeforeId());

        var second = points.historyPage(1L, null, null, first.nextBeforeId(), 2);
        assertEquals(1, second.items().size());
        assertFalse(second.hasMore());

        mvc.perform(get("/api/v1/points/transactions/page").param("limit", "2"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items.length()").value(2))
                .andExpect(jsonPath("$.data.hasMore").value(true));
    }

    @Test
    void pointsServiceResultsDoNotExposePersistenceRecords() {
        for (var type : List.of(PointsService.class, PointsService.Snapshot.class, PointsService.OperationPage.class)) {
            for (var method : type.getDeclaredMethods()) {
                if (java.lang.reflect.Modifier.isPublic(method.getModifiers())) {
                    assertFalse(method.getGenericReturnType().getTypeName().contains(PointsRepository.class.getName()),
                            method::toGenericString);
                }
            }
        }
    }
}
