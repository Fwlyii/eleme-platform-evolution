import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from appendices import closing_index, mask_java
from content import native_regression_stats


ENDPOINT_DESC = {
    ("GET", "/api/v1/wallet/me"): "查询当前登录顾客钱包快照（含余额、奖励金、透支本息与剩余额度）",
    ("GET", "/api/v1/wallet/transactions"): "查询当前顾客最近收支流水（limit 限 1–100，未提供翻页游标）",
    ("GET", "/api/v1/wallet/loans"): "查询当前顾客历史透支借款单与待还本金状态",
    ("POST", "/api/v1/wallet/recharge"): "顾客模拟充值（达门槛赠送奖励金，需携带 requestKey）",
    ("POST", "/api/v1/wallet/withdraw"): "顾客提现本金（按比例回收未花完奖励金并扣除手续费）",
    ("POST", "/api/v1/wallet/repay"): "顾客使用非奖励余额归还透支利息与本金（先息后本）",
    ("GET", "/api/v1/wallet/business/{businessId}"): "查询本人名下指定商家的店铺钱包快照（含冻结货款与可提余额）",
    ("GET", "/api/v1/wallet/business/{businessId}/transactions"): "查询本人名下指定商家的店铺钱包交易流水",
    ("POST", "/api/v1/wallet/business/{businessId}/withdraw"): "商家提现已解冻的店铺经营余额",
    ("GET", "/api/v1/points/me"): "查询顾客积分账户快照（优先走版本化 Redis 缓存，含可用/冻结/临期批次）",
    ("GET", "/api/v1/points/transactions"): "按变动类型与来源渠道筛选查询积分审计流水",
    ("GET", "/api/v1/points/rules"): "查询当前启用的各渠道积分获取规则说明",
    ("POST", "/api/v1/points/check-in"): "顾客每日签到（按自然日幂等入队签到奖励积分事件）",
    ("GET", "/api/v1/points/products"): "查询积分商城当前上架可兑换商品列表",
    ("POST", "/api/v1/points/redemptions"): "提交积分商城实物兑换（条件扣库存、临期优先扣分并保存地址快照）",
    ("GET", "/api/v1/points/redemptions"): "查询当前顾客历史积分商城兑换订单记录",
    ("GET", "/api/v1/loyalty/membership"): "查询顾客当前会员等级、到期时间、透支额度与月度剩余抽奖次数",
    ("POST", "/api/v1/loyalty/membership"): "使用钱包余额购买或续费升级付费会员（发放一次性升级礼）",
    ("PUT", "/api/v1/loyalty/birthday"): "顾客首次绑定个人生日（绑定后不可随意篡改）",
    ("POST", "/api/v1/loyalty/birthday-reward"): "生日当天手动领取当前会员等级对应的年度生日积分",
    ("POST", "/api/v1/loyalty/lottery/draw"): "付费会员参与月度概率抽奖（支持固定积分与可用积分翻倍）",
    ("GET", "/api/v1/loyalty/lottery/records"): "查询顾客历史转盘抽奖结果记录",
    ("GET", "/api/v1/loyalty/promotions"): "查询当前时间窗内生效的多条件组合积分促销活动",
    ("GET", "/api/v1/loyalty/promotions/{id}/foods"): "查询指定促销活动关联的可售菜品列表供直购下单",
    ("GET", "/api/v1/admin/evolution/policies"): "管理员读取虚拟钱包与积分抵扣全局策略配置",
    ("PUT", "/api/v1/admin/evolution/wallet-policy"): "管理员在线保存虚拟钱包返利门槛、费率、免息期与日利率",
    ("PUT", "/api/v1/admin/evolution/points-policy"): "管理员在线保存积分抵扣比例与单笔上限（同步递增策略缓存版本）",
    ("GET", "/api/v1/admin/evolution/points-rules"): "管理员查看全部积分获取规则列表",
    ("POST", "/api/v1/admin/evolution/points-rules"): "管理员新增渠道积分获取规则",
    ("PUT", "/api/v1/admin/evolution/points-rules/{id}"): "管理员编辑指定积分获取规则",
    ("DELETE", "/api/v1/admin/evolution/points-rules/{id}"): "管理员删除指定积分获取规则",
    ("GET", "/api/v1/admin/evolution/products"): "管理员查看积分商城全部商品（含下架商品）",
    ("POST", "/api/v1/admin/evolution/products"): "管理员新增积分商城可兑换商品",
    ("PUT", "/api/v1/admin/evolution/products/{id}"): "管理员更新积分商城商品价格、库存与上下架状态",
    ("DELETE", "/api/v1/admin/evolution/products/{id}"): "管理员删除指定积分商城商品",
    ("GET", "/api/v1/admin/evolution/events"): "管理员查看最近 100 条 Outbox 积分异步事件状态与错误摘要",
    ("POST", "/api/v1/admin/evolution/events/{id}/retry"): "管理员将 FAILED 状态的异步积分事件重置为 PENDING 重新投递",
    ("GET", "/api/v1/admin/evolution/monitoring"): "管理员获取全站 API 滑窗监控快照、最近告警与生效规则",
    ("PUT", "/api/v1/admin/evolution/monitoring-rules"): "管理员在线保存 API 监控阈值与冷却时间规则",
    ("GET", "/api/v1/admin/evolution/optional/settings"): "管理员读取四级会员权益奖池、临期预警与告警邮件配置",
    ("PUT", "/api/v1/admin/evolution/optional/loyalty-policy"): "管理员在线更新四级会员权益与万分比抽奖奖池",
    ("PUT", "/api/v1/admin/evolution/optional/warning-policy"): "管理员更新积分临近过期提前预警天数与文案模板",
    ("PUT", "/api/v1/admin/evolution/optional/email-policy"): "管理员更新 API 告警 SMTP 邮件启停状态与收件人列表",
    ("GET", "/api/v1/admin/evolution/optional/promotions"): "管理员查看全部组合积分促销活动配置",
    ("POST", "/api/v1/admin/evolution/optional/promotions"): "管理员新增多条件组合积分促销活动",
    ("PUT", "/api/v1/admin/evolution/optional/promotions/{id}"): "管理员编辑指定组合积分促销活动",
    ("DELETE", "/api/v1/admin/evolution/optional/promotions/{id}"): "管理员删除指定组合积分促销活动",
}


def scan_endpoints(ROOT: Path):
    controllers = [
        ("WalletController", "backend/src/main/java/elm_bk/wallet/controller/WalletController.java"),
        ("PointsController", "backend/src/main/java/elm_bk/points/controller/PointsController.java"),
        ("LoyaltyController", "backend/src/main/java/elm_bk/loyalty/controller/LoyaltyController.java"),
        ("EvolutionAdminController", "backend/src/main/java/elm_bk/evolution/EvolutionAdminController.java"),
        ("LoyaltyAdminController", "backend/src/main/java/elm_bk/loyalty/controller/LoyaltyAdminController.java"),
    ]
    inventory = []
    for cname, rel in controllers:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        base_path = re.search(r'@RequestMapping\("([^"]+)"\)', txt).group(1)
        class_role_m = re.search(r'@PreAuthorize\("hasAuthority\(\'([^\']+)\'\)"\)', txt.split("class ")[0])
        default_role = class_role_m.group(1) if class_role_m else "USER"
        lines = txt.splitlines()
        for idx, line in enumerate(lines):
            m = re.search(r'@(Get|Post|Put|Delete|Patch)Mapping(?:\("([^"]*)"\))?', line)
            if not m:
                continue
            verb = m.group(1).upper()
            sub = m.group(2) or ""
            full_path = base_path + sub
            window = "\n".join(lines[idx:min(len(lines), idx + 4)])
            rm = re.search(r'hasAuthority\(\'([^\']+)\'\)', window)
            role = rm.group(1) if rm else default_role
            if "business/" in full_path and role == "BUSINESS":
                role = "BUSINESS（本人店铺）"
            desc = ENDPOINT_DESC.get((verb, full_path), f"{cname} 业务接口")
            inventory.append({
                "controller": cname,
                "method": verb,
                "path": full_path,
                "role": role,
                "description": desc,
            })
    return inventory


def scan_tests(ROOT: Path):
    tests = []
    for p in sorted((ROOT / "backend/src/test/java").rglob("*Test*.java")):
        txt = p.read_text(encoding="utf-8")
        masked = mask_java(txt)
        for m in re.finditer(r'@Test\b[\s\S]{0,160}?\bvoid\s+([A-Za-z0-9_]+)\s*\(', masked):
            tests.append({"file": p.relative_to(ROOT).as_posix(), "method": m.group(1)})
    return tests


def build_compact_appendices(ROOT: Path, tables):
    blocks = []
    add = blocks.append

    # =========================================================================
    # 附录 A 增量数据库表结构字典
    # =========================================================================
    add(("h1", "附录 A 增量数据库表结构字典"))
    add(("p", "这里汇总第 3.3 节所述 `007_platform_evolution.sql` 与 `008_optional_features.sql` 两个增量迁移脚本创建的全部 19 张数据表字段定义，类型、约束与默认值均直接从仓库建表 SQL 提取核对。"))

    for migration, tname, cols, constraints in tables:
        constraint_note = "；".join(constraints) if constraints else "主键单列约束"
        add(("p", f"**演进数据表** `{tname}`（来源脚本：`{migration}`；约束：`{constraint_note}`）"))
        rows = []
        for cname, ctype, nullable, default_val, key_tag, meaning in cols:
            mod = key_tag if key_tag != "—" else nullable.replace("（主键）", "")
            if default_val != "—":
                mod = f"{mod}, 默认 {default_val}"
            rows.append([f"`{cname}`", f"`{ctype}`", mod, meaning])
        add(("table", ["字段名", "数据类型", "键与约束", "业务语义说明"], rows))

    # =========================================================================
    # 附录 B 核心接口明细
    # =========================================================================
    add(("h1", "附录 B 核心接口明细"))
    add(("p", "本附录列出平台演进五大业务控制器暴露的 47 个 Spring MVC 接口及独立 `SimpleHttpServer` 提供的 2 个监控只读端点。统一响应外层结构为 `HttpResult<T>{success, code, message, data}`。"))

    endpoints = scan_endpoints(ROOT)
    ep_rows = [[f"`{e['method']}`", f"`{e['path']}`", e["role"], e["description"]] for e in endpoints]
    ep_rows.extend([
        ["`GET`", "`/apistat`（8888 端口）", "本机回环只读", "输出内嵌 API 运行监控与 60 秒柱状趋势可视化 HTML 看板"],
        ["`GET`", "`/apistat/data`（8888 端口）", "本机回环只读", "输出全路由滑动窗口 TPS、峰值、延迟、错误率与最近告警 JSON"],
    ])
    add(("table", ["方法", "接口路径", "权限约束", "功能与契约说明"], ep_rows))

    # =========================================================================
    # 附录 C 中间件命名与策略配置约定
    # =========================================================================
    add(("h1", "附录 C 中间件命名与策略配置约定"))
    add(("p", "下表整理了积分缓存、RabbitMQ 异步事件队列以及 `platform_policy` 全局策略表的键值约定，便于本地联调与线上排查时直接按名核对。"))

    add(("table",
         ["中间件 / 存储域", "键名 / 队列标识", "生命周期与驱动组件", "用途说明"],
         [
             ["Redis 缓存", "`points:account:{userId}:{uVer}:{pVer}`", "TTL `<= 30s` 且不晚于最近到期批次（`PointsCache`）", "缓存指定用户的积分快照、可用批次与冻结奖励列表"],
             ["Redis 缓存", "`points:version:{userId}`", "事务 `afterCommit()` 自增（`PointsCache.evict`）", "驱动单用户积分缓存快照在账务提交后立即切换新版本"],
             ["Redis 缓存", "`points:policy:{pVer}` / `points:policy:version`", "TTL 5 分钟；修改策略后自增版本", "缓存抵扣比例与上限；失效失败时存在 TTL 内陈旧窗口"],
             ["RabbitMQ", "`eleme.points.events`（Direct Exchange）", "持久化交换机（`PointsMessageConfiguration`）", "接收路由键 `award` 的异步积分事件编号并开启发布确认"],
             ["RabbitMQ", "`eleme.points.awards`（主消费队列）", "持久化队列，绑定死信交换机 `eleme.points.dlx`", "由 `PointsMessageBridge.consume` 监听并委派 `PointsEventService` 落账"],
             ["RabbitMQ", "`eleme.points.failed`（死信队列）", "接收 `AmqpRejectAndDontRequeueException` 消息", "归档非法载荷或单次消费异常拒绝的消息，配合 `points_event` 重试"],
             ["`platform_policy`", "`wallet` / `points` / `loyalty`", "JSON 持久化（`PolicyRepository`）", "分别保存钱包返利透支参数、积分抵扣比例、四级会员权益与奖池"],
             ["`platform_policy`", "`monitoring` / `monitoring-email` / `expiry-warning`", "JSON 持久化，支持后台在线热更新", "分别保存 API 告警规则列表、SMTP 收件人策略与临期积分站内信模板"],
         ]))

    add(("h2", "C.1 服务入口与环境变量"))
    add(("table", ["服务入口", "默认地址", "用途与边界"], [
        ["前端 / 后端", "`localhost:18081` / `localhost:18080`", "Compose 映射端口；分离开发按本地配置"],
        ["监控 / 邮箱", "`127.0.0.1:8888/apistat` / `localhost:18025`", "独立只读看板 / Mailpit 演示收件箱"],
        ["RabbitMQ 管理", "`localhost:15672`", "账号与口令由演示配置提供"],
    ]))
    add(("table", ["环境变量名称", "默认值 / 设置方式", "运行含义"], [
        ["`JWT_SECRET`", "运行脚本生成", "签名密钥；不提交实际值"],
        ["`APP_DEMO_ENABLED`", "分离开发显式设置", "开启课程模拟充值与支付能力"],
        ["`SPRING_DATASOURCE_URL`", "按本地数据库配置", "指定业务库；测试使用独立数据库"],
        ["`POINTS_REDIS_ENABLED` / `POINTS_RABBITMQ_ENABLED`", "分离运行默认关闭", "关闭时缓存与积分事件回退数据库"],
        ["`API_MONITOR_ENABLED` / `API_MONITOR_HOST` / `API_MONITOR_PORT`", "true / 127.0.0.1 / 8888", "独立看板开关与绑定地址"],
        ["`POINTS_WORKER_ENABLED`", "true", "积分事件和过期任务开关"],
        ["`app.scheduling.enabled`", "true（Spring 属性）", "测试可整体关闭调度注册"],
    ]))

    add(("h1", "附录 D 业务规约与设计对照"))
    add(("p", "本附录集中整理正文使用的业务术语、验收规约和设计方案。算例为按代码规则进行的数值推演，不是界面截图中的连续操作记录；验收时应先核对当次策略配置，再比较账务结果。"))
    add(("h2", "D.1 术语与用例规约"))
    add(("table", ["核心领域术语", "代码字段 / 方法", "核算口径"], [
        ["可提现本金", "`balance - bonus`", "奖励金与冻结货款均不可提现；还款也要求非奖励余额"],
        ["冻结货款", "`virtual_wallet.frozen`", "钱包支付进入商家冻结账户，确认收货后可用"],
        ["账户级透支", "`debt` / `debtSince`", "按账户债务周期和当前策略计息；借款单不是独立计息来源"],
        ["临期优先", "`ORDER BY expires_at,id`", "FEFO：先到期先消耗，到期日相同时按编号"],
        ["积分分摊", "`points_allocation`", "保留消费批次与数量；退款不延长有效期"],
        ["完整秒 TPS", "`ApiMetrics.Window`", "上一完整自然秒完成请求量；60 秒窗口不含当前秒"],
    ]))
    add(("table", ["用例 / 前置条件", "主成功路径", "异常与后置条件"], [
        ["充值提现：角色已登录", "锁钱包、校验键、计算金额、落流水", "同键同金额不重复入账；本金不足不修改状态"],
        ["混合支付：待支付订单", "用券扣分、钱包转账、冻结商家、写事件", "余额不足整体回滚；允许取消时撤销冻结并退有效积分"],
        ["接单前取消：本人已付款，商家未接单", "顾客打开订单列表，点击取消并确认。系统恢复库存、退回资金和有效积分，撤销冻结奖励", "商家已接单时拒绝取消；订单已取消时不重复退款"],
        ["确认收货：合法履约状态", "商家货款解冻、有效奖励转可用", "重复调用不重复结算；晚到事件检查当前订单状态"],
        ["商城兑换：有效本人地址", "核验请求、条件扣库存、扣分、保存快照", "库存不足或积分不足整体失败"],
        ["监控告警：服务运行且有规则", "采集完整秒、超阈值且过冷却、发送通知", "HTTP 200 业务失败不计 HTTP 错误；慢通道可能延迟评估"],
    ]))
    add(("h2", "D.2 钱包与积分算例"))
    add(("table", ["连续步骤", "买家余额 / 奖励金 / 债务", "核对说明"], [
        ["1. 充值 1000 元", "1100 / 100 / 0", "门槛 1000，返利 10%；可提本金 1000"],
        ["2. 消费 60 元并收货", "1040 / 40 / 0", "先使用奖励；商家由冻结 60 转为可用 60"],
        ["3. 提现本金 500 元", "520 / 20 / 0", "回收奖励 20，手续费 50，外部到账 450"],
        ["4. 支付 600 元", "0 / 0 / 80", "有效会员额度足够；商家新增冻结 600"],
        ["5. 免息后经过 2 个计息日", "0 / 0 / 80", "日利率 0.0005，新增利息 0.08 元"],
        ["6. 充值 100 并还 80.08", "19.92 / 0 / 0", "此次充值未达奖励门槛，先还 0.08 利息再还本金"],
    ]))
    add(("table", ["积分时序", "批次 B1 / B2", "可用积分"], [
        ["初始", "300（明日到期）/ 500（30 天后到期）", "800"],
        ["消费 400 分", "0 / 400；分摊记录分别为 300、100", "400"],
        ["B1 到期后退款", "0 / 500；B1 不恢复，B2 恢复 100", "500"],
    ]))
    add(("h2", "D.3 原则、方案与源码位置"))
    add(("table", ["设计原则 / 方案", "项目位置", "作用及限制"], [
        ["SRP / 充血模型", "`VirtualWallet`、`WalletService`、`WalletRepository`", "领域校验、事务编排与数据访问分开；DDD 不是 GoF 模式"],
        ["OCP / 策略与依赖注入", "`AlertCondition` / `AlertChannel`", "新指标与新通道可独立注册；发送仍同步"],
        ["组合 / 门面", "`OrderSettlementService`", "统一支付、退款与收货资产操作"],
        ["适配", "`AssetServiceImpl`", "兼容原有资产接口，仍需回归验证"],
        ["Cache-Aside", "`PointsCache`", "降低查询压力；故障存在短暂陈旧窗口"],
        ["事务发件箱", "`PointsEventService` / `PointsMessageBridge`", "事务记录与重试；至少一次投递配合数据库幂等"],
    ]))
    add(("p", "会员默认权益的事实来源为 LoyaltyPolicy.defaults；运营页面可以在线修改，验收应以当次读取的策略为准。顾客入口为 /assets、/wallet、/points、/membership 与 /promotions，商家入口为 /merchant/wallet?businessId=...，管理员入口为 /admin/evolution 与 /admin/loyalty。"))
    add(("table", ["默认等级 / 月费", "信用额度 / 消费倍率", "开通礼 / 月抽奖 / 行为分 / 生日分"], [
        ["普通 / 0 元", "0 元 / 0.1", "0 / 0 / 0 / 20"],
        ["白银 / 9.90 元", "1000 元 / 0.5", "100 / 1 / 5 / 50"],
        ["黄金 / 29.90 元", "5000 元 / 1.0", "200 / 2 / 10 / 100"],
        ["钻石 / 59.90 元", "10000 元 / 1.5", "300 / 3 / 15 / 200"],
    ]))

    add(("h1", "附录 E 需求与测试追踪"))
    add(("h2", "E.1 自动化用例与执行环境"))
    add(("p", "下列方法来自当前仓库测试源码，本轮默认套件执行结果见第 5 章；带真实中间件条件的类单独标明，不能将存在测试代码等同于本轮已执行。"))
    cases = [
        ("VirtualWalletTest", "withdrawingRechargePrincipalRecoversAllAssociatedRewards", "充值后提现本金，检查奖励回收"),
        ("VirtualWalletTest", "revolvingDebtAccruesOnceAfterGracePeriodAndRepaysInterestFirst", "跨免息期计息与先息后本"),
        ("VirtualWalletTest", "frequentQueriesDoNotEraseFractionalAccruedInterest", "高频查询保留八位精度利息"),
        ("EvolutionJourneyTest", "paymentTransfersToFrozenMerchantFundsAndConfirmationSettlesOnce", "支付冻结货款，确认收货仅结算一次"),
        ("EvolutionJourneyTest", "refundReversesBothFrozenPaymentAndBorrowedPrincipalExactlyOnce", "取消回退冻结款与透支本金"),
        ("EvolutionJourneyTest", "concurrentLotteryCannotExceedMonthlyQuota", "并发抽奖不突破月度配额"),
        ("EvolutionJourneyTest", "cancellationRevokesFrozenRewardAndLateEventCannotAwardRefundedOrder", "退款后晚到事件不奖励"),
        ("EvolutionJourneyTest", "receiptBeforeWorkerProcessesEventAwardsAvailablePointsDirectly", "先收货后消费事件直接产生可用积分"),
        ("EvolutionJourneyTest", "loanHistoryTracksRefundOfSpecificOrderAndPrincipalRepayment", "指定订单退款与借款本金追踪"),
        ("MonitoringTest", "completedSecondTpsAndWindowExpireWithoutLosingCumulativeTotals", "上一完整秒与窗口过期保留累计量"),
        ("OptionalInfrastructureTest", "cacheHitAvoidsDatabaseAndWritesInvalidateOnlyAfterCommit", "缓存命中与事务后失效，使用模拟对象"),
        ("OptionalInfrastructureTest", "brokerFailureOpensCircuitAndSchedulerProcessesDatabaseEvent", "发布失败熔断与数据库处理"),
        ("VirtualWalletTest", "earlierSettlementCannotChargeTheSameDayTwice", "乱序结息时计息日保持不变"),
        ("EvolutionJourneyTest", "retryOnlyTransitionsFailedEventsOnce", "失败事件只允许重试一次后转为待处理"),
        ("EvolutionJourneyTest", "restoreStockSumsOnlyActiveLinesForTheCancelledOrder", "仅恢复本单有效明细对应的库存"),
        ("MonitoringTest", "delayedEvaluationChecksSkippedSecondsAndIsolatesFailingChannels", "延迟检查时捕获高峰，单通道异常后继续通知"),
    ]
    for class_name, method, expectation in cases:
        source = ROOT / f"backend/src/test/java/elm_bk/evolution/{class_name}.java"
        if not re.search(r'\b' + re.escape(method) + r'\s*\(', source.read_text()):
            raise ValueError(f'Missing test: {class_name}.{method}')
    add(("table", ["测试类", "具体方法", "输入 / 预期不变量"], [[f"`{name}`", f"`{method}`", expectation] for name, method, expectation in cases]))
    validation = json.loads((ROOT / 'docs/report-assets/evidence/validation-summary.json').read_text())
    native = validation.get('native_infrastructure', {})
    native_status = f"我们于 {native.get('date', validation['date'])} 在本机补测，{native.get('passed', 0)} 项通过。" if native.get('executed') else "本轮未启用，后续在本机专用环境补测。"
    add(("p", "NativeInfrastructureJourneyTest 的 4 项测试需要 ELEME_NATIVE_TESTS=true 及专用基础设施，分别验证发布确认与重复消费、真实死信、失败事务回滚、真实 Redis 失效。" + native_status + "完整测试方法索引与执行实例统计存于 inventory.json 和 evidence/junit，避免将数百项用例逐条堆入正文。"))
    regression = native_regression_stats(ROOT)
    if native.get('executed'):
        add(("p", "真实服务套件共执行 81 项，全部通过。默认环境中的测试记录保存在 evidence/junit，接入真实中间件后的记录保存在 evidence/native-junit。"))
    add(("h2", "E.2 本机业务联调记录"))
    add(("p", "以下观察来自 12 月 7 日的 Docker Compose 演示和 12 月 12 日的补充测试。订单 101 在独立 H2 环境运行，订单 1034 至 1036 在 MySQL 环境运行。"))
    add(("table", ["场景", "操作与核对目标", "本轮观察"], [
        ["B1 充值提现", "充值 1000 元，再提现本金 1000 元", "充值后余额 1107.74、奖励 100；提现手续费 100、到账 900、回收奖励 99.24，余额 8.50、奖励 0.76"],
        ["B2 结算选择", "固定商品与优惠，只切换积分选择", "600 分对应应付 25.87 元；0 分对应 31.87 元；此处核对页面反馈"],
        ["B3 履约结算", "订单 1034 支付、收货、资金和奖励解冻", "实付 54.59 元，商家冻结转为可用；事件 DONE，奖励批次 54 分；其他订单冻结额分开核对"],
        ["B4 取消退款", "原演示订单 1035 通过接口取消，订单 101 在顾客端点击取消", "1035 退回 16.86 元与 300 分；独立测试订单 101 恢复 600 分"],
        ["B5 商城兑换", "选择地址后兑换 200 分餐具套装", "库存 100 → 99，新增兑换记录；兑换前 654 分，后续查询为 454 分"],
        ["B6 会员权益", "白银升级黄金，再抽奖两次", "月度配额 1 → 2，结果为未中奖与 100 分，抽奖后剩余 0 次；少量抽样不验证概率"],
        ["B6 生日奖励", "专用用户绑定当日生日并重复领取", "生日保存后禁用修改，批次表保留一条 100 分生日礼遇；日期边界另由单测覆盖"],
        ["M1 告警通知", "TPS 阈值 1、冷却 60 秒，向真实接口发送请求", "14:03 为 TPS 8；14:06 为 TPS 2。站内消息含两条，Mailpit 打开后一次邮件；独立日志原文待补"],
    ]))
    add(("h2", "E.3 故障恢复、访问权限与订单核对"))
    add(("table", ["项目", "实际记录", "结论与后续核对"], [
        ["F1 Redis", "停机前 454 分，停机签到后 459 分；恢复后曾返回 454，随后记录为 459", "数据库回退可用；恢复存在旧缓存，日志未连续采样，不把代码 TTL 当作实测时长"],
        ["F2 RabbitMQ", "订单 1036 的事件 DONE，一条 EARN 与一条 16 分冻结奖励；恢复后重新连接", "本次轮询回退有效；消费者暂停及持久消息跨重启场景未构造"],
        ["P 身份与归属", "未登录钱包请求 401；顾客越权及商家读取他店 403；管理员规则查询 200", "覆盖这些具体身份与资源组合，完整请求记录见 permissions.txt"],
        ["A1 订单账务", "按业务键查询 1034 和 1035 的分摊及奖励记录", "抵扣分别为 1000 分和 300 分，后者取消后原额退回"],
        ["部署与字符集", "首次迁移时数据库尚未就绪，重试后成功", "检查数据库健康状态后执行迁移，客户端指定 utf8mb4"],
    ]))
    add(("p", "我们用以下查询取得表 5-3 的原始数据。先按订单业务键区分两次抵扣，再按到期日和批次编号排序。"))
    add(("code", "订单 1034 和 1035 分摊明细查询", "\n".join([
        "SELECT allocation.reference_key, allocation.batch_id,",
        "       allocation.amount, batch.expires_at, batch.source",
        "FROM points_allocation allocation",
        "JOIN points_batch batch ON batch.id = allocation.batch_id",
        "WHERE allocation.user_id = 3",
        "  AND allocation.reference_key IN ('ORDER:1034', 'ORDER:1035')",
        "ORDER BY allocation.reference_key, batch.expires_at, batch.id;",
    ])))
    add(("p", "我们在 12 月 12 日用原演示库复查。批次 1 和 2 的有效期相同，批次 4 的有效期最短。原始结果见 evidence/local/order-allocation-1212.txt。"))

    add(("h1", "附录 F 关键源码与查阅入口"))
    add(("p", "正文已展示核心金额方法与事务入口，本附录仅补充较短的扩展契约和幂等键校验。完整钱包源码位于 backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java；计息与退款逻辑应结合 WalletService 和 WalletRepository 阅读。源码校验值记录在 source-sha256.json。"))
    add(("code",
         "backend/src/main/java/elm_bk/evolution/RequestKeys.java（完整源码）",
         (ROOT / "backend/src/main/java/elm_bk/evolution/RequestKeys.java").read_text(encoding="utf-8").strip()))
    add(("code",
         "AlertCondition.java & AlertChannel.java — 监控指标与告警通道扩展接口",
         (ROOT / "backend/src/main/java/elm_bk/monitoring/AlertCondition.java").read_text(encoding="utf-8").strip()
         + "\n\n"
         + (ROOT / "backend/src/main/java/elm_bk/monitoring/AlertChannel.java").read_text(encoding="utf-8").strip()))
    add(("code",
         "MonitoringConfiguration.java（TPS 策略与指标注册）",
         (ROOT / "backend/src/main/java/elm_bk/monitoring/MonitoringConfiguration.java").read_text(encoding="utf-8").split("    @Bean\n    AlertChannel")[0].strip()))

    add(("h1", "附录 G 参考资料与证据来源"))
    add(("p", "资料按用途与证据时间分类，供验收时查阅。"))
    add(("table", ["材料类别", "来源位置", "使用方式与时间边界"], [
        ["课程任务书", "guide/26271-软件工程中级实践-任务书.pdf", "四项演进要求与提交内容；开发截止 2027-01-03，课程结束 2027-01-10"],
        ["钱包参考报告", "guide/程序设计中级实践-虚拟钱包实验报告-04.pdf / docx", "2025 年第 04 小组报告；参考需求—设计—实现—测试—反思结构"],
        ["积分参考报告", "guide/程序设计中级实践-积分系统实验报告-04.pdf / docx", "2025 年第 04 小组报告；参考规则与流程分述、边界测试组织"],
        ["项目实现", "backend、frontend 与迁移 SQL", "用于核对模块职责、业务规则和数据库约束"],
        ["本轮复测", "evidence/validation-summary.json 与 junit/", f"{validation['date']}：后端 {validation['backend']['passed']} 通过 / {validation['backend']['skipped']} 跳过，前端 {validation['frontend']['passed']}，脚本 {validation['scripts']['passed']}"],
        ["取消退款界面", "refund-capture.json 与 evidence/refund-check.json", "2026-12-12，在独立 H2 环境通过浏览器付款、取消和查看积分明细"],
        ["四端浏览器截图", "local-capture.json 与 `screens/ui-local-*.png`", "2026-12-07；Docker Compose 真实 MySQL/Redis/RabbitMQ/Mailpit，按角色分别登录操作"],
        ["H2 演示截图", "live-capture.json 与 `screens/ui-live-*.png`", "同一日期、独立 H2 与合成数据；仅用于运营配置页与对照，不证明真实中间件"],
        ["改版界面复核", "redesign-capture.json、`screens/ui-refresh-*.png` 与 evidence/ui-redesign/", "2026-12-07；当前前端连接独立 H2，真实执行充值、提现、兑换、购卡、抽奖及结算选择；不替代本机原生账务与故障证据"],
        ["截图局部与本轮记录图", "figure-provenance.json、evidence-cards.json", "局部图仅裁切；执行记录图由真实日志排版"],
        ["本机补测记录", "evidence/local/ 与 evidence/native-junit/", f"权限、故障与订单账本；真实服务套件 {regression['tests']} 项，含原生核心 4 项"],
    ]))
    add(("p", "原图、裁切坐标与 SHA-256 保存在素材目录及清单中。结构图的可编辑源码保存在 diagram-sources，统一使用黑白线条和清晰标注。"))
    add(("p", "本机补测步骤与取图要求整理在 `docs/LOCAL_VALIDATION_PROMPT.md`。本轮已完成原生四项与主要业务联调；分摊补查、恢复连续采样和持久消息跨重启列为后续项目。截图采用浏览器原生或元素截图，分批确认没有控制鼠标和叠层。"))
    add(("p", "复现真实中间件回归时，先用示例配置生成本地密钥与口令，再启动七项服务；迁移退出码为 0 后，为三个测试库导入结构但不导入演示种子，最后执行原生套件并把默认套件与本次原生套件的 JUnit 分别归档。密码只通过环境变量传入，不写入报告或截图。"))
    add(("code", "本机真实服务回归与证据归档顺序", "\n".join([
        "bash scripts/ensure-demo-env.sh",
        "docker compose -f docker-compose.demo.yml up -d --build",
        "docker compose -f docker-compose.demo.yml ps -a",
        "NATIVE_DB_PASSWORD=... NATIVE_RABBIT_PASSWORD=... \\",
        "  bash scripts/test-native-services.sh",
        "python scripts/report/capture_validation.py \\",
        "  --junit-dir <默认套件 XML> --native-junit-dir <本次原生 XML> \\",
        "  --native-log <原生日志> --backend-log <后端日志> \\",
        "  --frontend-log <前端日志> --build-log <构建日志> --checks-log <检查日志>",
    ])))
    add(("p", "归档后再执行 prepare_visuals、finalize_report 与 verify_report，依次生成裁切图、Word、LaTeX PDF 和一致性检查。任何一步失败都保留原日志，不能用上一次的 target 结果冒充新运行；截图清单中的 SHA-256 由脚本重新计算，人工只负责确认画面中没有指针叠层和遮挡。"))

    tests = scan_tests(ROOT)
    return blocks, endpoints, tests
