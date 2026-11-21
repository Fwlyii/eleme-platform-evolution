import re
import xml.etree.ElementTree as ET
from pathlib import Path
from appendices import closing_index, mask_java


ENDPOINT_DESC = {
    ("GET", "/api/v1/wallet/me"): "查询当前登录顾客钱包快照（含余额、奖励金、透支本息与剩余额度）",
    ("GET", "/api/v1/wallet/transactions"): "分页查询当前顾客钱包收支交易流水",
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
    ("POST", "/api/v1/points/redemptions"): "提交积分商城实物兑换（条件扣库存、FIFO 扣分并保存地址快照）",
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
            tests.append({"file": str(p.relative_to(ROOT)), "method": m.group(1)})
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
             ["Redis 缓存", "`points:policy:{pVer}` / `points:policy:version`", "TTL 5 分钟；修改策略后自增版本", "缓存积分抵扣比例与单笔抵扣上限，修改后全站旧比例瞬时失效"],
             ["RabbitMQ", "`eleme.points.events`（Direct Exchange）", "持久化交换机（`PointsMessageConfiguration`）", "接收路由键 `award` 的异步积分事件编号并开启发布确认"],
             ["RabbitMQ", "`eleme.points.awards`（主消费队列）", "持久化队列，绑定死信交换机 `eleme.points.dlx`", "由 `PointsMessageBridge.consume` 监听并委派 `PointsEventService` 落账"],
             ["RabbitMQ", "`eleme.points.failed`（死信队列）", "接收 `AmqpRejectAndDontRequeueException` 消息", "归档非法载荷或单次消费异常拒绝的消息，配合 `points_event` 重试"],
             ["`platform_policy`", "`wallet` / `points` / `loyalty`", "JSON 持久化（`PolicyRepository`）", "分别保存钱包返利透支参数、积分抵扣比例、四级会员权益与奖池"],
             ["`platform_policy`", "`monitoring` / `monitoring-email` / `expiry-warning`", "JSON 持久化，支持后台在线热更新", "分别保存 API 告警规则列表、SMTP 收件人策略与临期积分站内信模板"],
         ]))

    # =========================================================================
    # 附录 D 关键源码补录
    # =========================================================================
    add(("h1", "附录 D 关键源码补录"))
    add(("p", "正文第 2 章与第 4 章已结合架构流程图给出了各模块的关键业务方法片段；本附录补充收录虚拟钱包充血领域模型 `VirtualWallet.java`、请求幂等键校验工具 `RequestKeys.java` 与监控扩展装配类 `MonitoringConfiguration.java` 的完整源码，便于整体走查领域不变量自检与开闭原则扩展实现。"))

    add(("code",
         "backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java（完整源码）",
         (ROOT / "backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java").read_text(encoding="utf-8").strip()))
    add(("code",
         "backend/src/main/java/elm_bk/evolution/RequestKeys.java（完整源码）",
         (ROOT / "backend/src/main/java/elm_bk/evolution/RequestKeys.java").read_text(encoding="utf-8").strip()))
    add(("code",
         "AlertCondition.java & AlertChannel.java — 监控指标与告警通道扩展接口",
         (ROOT / "backend/src/main/java/elm_bk/monitoring/AlertCondition.java").read_text(encoding="utf-8").strip()
         + "\n\n"
         + (ROOT / "backend/src/main/java/elm_bk/monitoring/AlertChannel.java").read_text(encoding="utf-8").strip()))
    add(("code",
         "backend/src/main/java/elm_bk/monitoring/MonitoringConfiguration.java（完整源码）",
         (ROOT / "backend/src/main/java/elm_bk/monitoring/MonitoringConfiguration.java").read_text(encoding="utf-8").strip()))

    tests = scan_tests(ROOT)
    return blocks, endpoints, tests
