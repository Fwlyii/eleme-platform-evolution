#!/usr/bin/env python3
"""
Master Report Generator (Plan A):
Generates comprehensive DOCX (with native Word Heading 1/2/3 styles) and PDF
exceeding both reference reports combined in depth, schema/API completeness,
visual richness (86 illustrations), and source-verifiable technical details.
"""
import html
import os
import re
import subprocess
from pathlib import Path
from PIL import Image

import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "docs" / "report-assets"
DIAG = ASSETS / "diagrams"
SCRN = ASSETS / "screens"
OUT_DOCX = REPO / "docs" / "软件工程中级实践-饿了吧平台演进实验报告.docx"
OUT_PDF = REPO / "docs" / "软件工程中级实践-饿了吧平台演进实验报告.pdf"
OUT_HTML = ASSETS / "report_master.html"

COLUMN_SEMANTICS = {
    ("platform_policy", "policy_key"): "策略配置主键（wallet / points / loyalty / monitoring / monitoring-email / expiry-warning）",
    ("platform_policy", "policy_value"): "JSON 格式序列化的策略配置详情文本",
    ("virtual_wallet", "id"): "虚拟钱包全局唯一自增主键，用于 lockPair(minId,maxId) 防死锁排序",
    ("virtual_wallet", "owner_type"): "账户归属类型：USER（顾客）、BUSINESS（商家）、PLATFORM（平台收益账户）",
    ("virtual_wallet", "owner_id"): "对应归属实体 ID（users.id 或 business.id）",
    ("virtual_wallet", "balance"): "钱包可用总余额（含不可提现奖励金 bonus，2 位小数）",
    ("virtual_wallet", "frozen"): "商家待确认收货冻结货款金额（仅商家账户累积，收货后转入 balance）",
    ("virtual_wallet", "bonus"): "充值返利所得不可提现奖励金余额（提现时按比例回收，不可用于还款）",
    ("virtual_wallet", "debt"): "会员透支未还本金总额（支付时优先扣除余额，不足部分走可用额度透支）",
    ("virtual_wallet", "interest"): "累计逾期利息（8 位小数中间精度，避免复利前过早舍入丢失精度）",
    ("virtual_wallet", "debt_since"): "当前债务周期首次发生透支的日期，用于推算免息截止日",
    ("virtual_wallet", "interest_date"): "最近一次计息结算日期，用于增量累加逾期天数利息",
    ("wallet_transaction", "id"): "钱包交易流水自增主键",
    ("wallet_transaction", "business_key"): "全局唯一业务幂等键（如 ORDER:1035、RECHARGE:USER:3:<key>）",
    ("wallet_transaction", "type"): "流水类型：RECHARGE / WITHDRAW / PAYMENT / REFUND / REPAY / MEMBERSHIP",
    ("wallet_transaction", "from_wallet_id"): "出账钱包 ID（充值外部入账时为 NULL）",
    ("wallet_transaction", "to_wallet_id"): "入账钱包 ID（提现/还款外部出账时为 NULL）",
    ("wallet_transaction", "amount"): "交易主金额（2 位小数，正数）",
    ("wallet_transaction", "fee"): "手续费金额（提现时按 withdrawalFeeRate 向上取整记录）",
    ("wallet_transaction", "bonus"): "关联奖励金额（充值时为获赠奖励，提现时为按比例回收奖励，支付时为消费奖励）",
    ("wallet_transaction", "borrowed"): "本次支付中使用会员透支额度的借款金额",
    ("wallet_transaction", "order_id"): "关联订单 ID（订单支付/退款/解冻关联，非订单操作为 NULL）",
    ("wallet_transaction", "status"): "交易状态：FROZEN（支付冻结商家货款）/ COMPLETED / REFUNDED",
    ("wallet_transaction", "created_at"): "流水创建时间戳",
    ("points_account", "user_id"): "顾客用户 ID（关联 users.id），用于积分操作前的账户级存在性保障",
    ("points_batch", "id"): "积分批次自增主键（FIFO 扣减的次级排序键）",
    ("points_batch", "user_id"): "积分所属用户 ID",
    ("points_batch", "original_points"): "该批次初始发放积分数量",
    ("points_batch", "remaining"): "该批次当前尚未消耗且未过期的剩余可用积分",
    ("points_batch", "expires_at"): "批次失效时间戳（FIFO 优先扣减 expires_at 最早的未过期批次）",
    ("points_batch", "source"): "积分来源渠道：ORDER / REVIEW / ACTIVITY / BIRTHDAY / MEMBERSHIP / LOTTERY / REPAY / LEGACY",
    ("points_batch", "reference_key"): "发放幂等业务键，防止同一事件重复生成积分批次",
    ("points_operation", "id"): "积分变更审计流水自增主键",
    ("points_operation", "user_id"): "用户 ID",
    ("points_operation", "kind"): "流水类型：EARN / DEDUCT / REFUND / REFUND_EXPIRED / EXPIRE / REDEEM / FREEZE / UNFREEZE_CANCEL",
    ("points_operation", "reference_key"): "关联业务幂等键（联合 uk_points_operation 保证操作唯一记录）",
    ("points_operation", "points_delta"): "积分变化量（入账/退回为正，抵扣/兑换/过期清零为负）",
    ("points_operation", "description"): "面向用户展示的可读中文流水说明",
    ("points_operation", "created_at"): "流水记录时间戳",
    ("points_allocation", "user_id"): "用户 ID",
    ("points_allocation", "reference_key"): "订单抵扣业务键（ORDER_DEDUCT:<orderId>）",
    ("points_allocation", "batch_id"): "被扣减的来源积分批次 ID（外键关联 points_batch.id）",
    ("points_allocation", "amount"): "从该批次扣减的积分数，用于取消订单时原批次有效期精准退回",
    ("points_rule", "id"): "积分规则自增主键",
    ("points_rule", "name"): "规则名称（如“完成订单奖励”“订单评价奖励”“每日签到”）",
    ("points_rule", "source"): "触发来源：ORDER / REVIEW / ACTIVITY / REPAY",
    ("points_rule", "points_per_yuan"): "按实付金额每元折算积分数（支持 4 位小数）",
    ("points_rule", "fixed_points"): "单次固定奖励积分（如评价固定 +10 分、签到 +5 分）",
    ("points_rule", "minimum_amount"): "触发规则所需的最低消费金额门槛",
    ("points_rule", "validity_days"): "所获积分的有效天数（用于计算 expires_at）",
    ("points_rule", "priority"): "同来源多规则存在时的优先级（高优先级优先匹配）",
    ("points_rule", "starts_at"): "规则生效起始时间（NULL 表示立即生效）",
    ("points_rule", "ends_at"): "规则失效结束时间（NULL 表示长期有效）",
    ("points_rule", "enabled"): "规则启用开关（TRUE 启用 / FALSE 停用）",
    ("points_event", "id"): "Outbox 事件自增主键",
    ("points_event", "event_key"): "全局唯一事件键（如 ORDER_REWARD:1035、CHECKIN:3:2026-11-17）",
    ("points_event", "user_id"): "目标用户 ID",
    ("points_event", "source"): "事件来源类型：ORDER / REVIEW / ACTIVITY / REPAY",
    ("points_event", "amount"): "关联订单或还款金额（用于按规则计算奖励分值）",
    ("points_event", "status"): "事件状态：PENDING / RETRYING / DONE / FAILED",
    ("points_event", "attempts"): "已重试投递或处理次数",
    ("points_event", "next_attempt_at"): "指数退避下一次允许重试的时间戳",
    ("points_event", "last_error"): "最近一次处理异常堆栈摘要（便于管理端排查）",
    ("points_event", "created_at"): "事件入库时间戳",
    ("points_product", "id"): "积分商城商品自增主键",
    ("points_product", "name"): "兑换商品名称",
    ("points_product", "points_cost"): "兑换单件商品所需可用积分",
    ("points_product", "stock"): "剩余可兑换库存（使用条件更新 stock >= 1 防超卖）",
    ("points_product", "enabled"): "商品上架状态",
    ("points_redemption", "id"): "兑换订单自增主键",
    ("points_redemption", "user_id"): "兑换顾客 ID",
    ("points_redemption", "product_id"): "兑换商品 ID",
    ("points_redemption", "address_id"): "选择的收货地址 ID（强制校验归属当前用户且未删除）",
    ("points_redemption", "product_name"): "兑换瞬间商品名称快照",
    ("points_redemption", "points_cost"): "兑换瞬间消耗积分快照",
    ("points_redemption", "request_key"): "前端幂等请求键（uk_redemption_request 防连击重复兑换）",
    ("points_redemption", "address_snapshot"): "兑换瞬间联系人、电话与详细收货地址文本快照",
    ("points_redemption", "created_at"): "兑换时间戳",
    ("loyalty_profile", "user_id"): "用户 ID（外键关联 users.id）",
    ("loyalty_profile", "membership_level"): "会员等级：NORMAL / SILVER / GOLD / DIAMOND",
    ("loyalty_profile", "birthday"): "用户绑定的生日日期（用于自然年生日赠分与校验）",
    ("loyalty_reward_claim", "user_id"): "用户 ID",
    ("loyalty_reward_claim", "source"): "一次性/周期奖励类型：TIER_BONUS / BIRTHDAY",
    ("loyalty_reward_claim", "reference_key"): "去重凭证键（如等级名 GOLD 或年份 2026）",
    ("membership_purchase", "user_id"): "购买会员的顾客 ID",
    ("membership_purchase", "request_key"): "购买/续费幂等请求键",
    ("membership_purchase", "membership_level"): "本次购入的目标会员等级",
    ("membership_purchase", "amount"): "实付钱包购买费用",
    ("membership_purchase", "expires_at"): "本次购入后的目标会员有效期截止时间",
    ("points_frozen_reward", "id"): "冻结奖励记录主键",
    ("points_frozen_reward", "user_id"): "受益用户 ID",
    ("points_frozen_reward", "amount"): "待收货解冻的奖励积分数",
    ("points_frozen_reward", "source"): "来源（通常为 ORDER）",
    ("points_frozen_reward", "reference_key"): "唯一关联业务键（ORDER:<orderId>）",
    ("points_frozen_reward", "expires_at"): "解冻后将继承的目标积分有效期",
    ("points_expiry_notice", "user_id"): "已预警用户 ID",
    ("points_expiry_notice", "batch_id"): "已发送预警通知的批次 ID（联合主键防止同一批次重复告警）",
    ("wallet_loan", "id"): "透支借款单自增主键",
    ("wallet_loan", "wallet_id"): "借款所属用户钱包 ID",
    ("wallet_loan", "payment_key"): "触发本次透支的支付业务键（ORDER:<orderId>）",
    ("wallet_loan", "principal"): "该笔借款原始本金",
    ("wallet_loan", "outstanding"): "该笔借款当前尚未归还的剩余本金",
    ("wallet_loan", "borrowed_on"): "借款发生日期",
    ("wallet_loan", "due_date"): "免息期截止日期（borrowed_on + graceDays）",
    ("wallet_loan", "daily_rate"): "借款生效时锁定的逾期日利率（8 位小数）",
    ("wallet_loan", "status"): "借款单状态：PENDING / PARTIAL / REPAID / REFUNDED",
    ("points_lottery_draw", "id"): "抽奖记录主键",
    ("points_lottery_draw", "user_id"): "抽奖用户 ID",
    ("points_lottery_draw", "month_key"): "自然月标识（yyyy-MM，用于按月统计已抽次数）",
    ("points_lottery_draw", "request_key"): "幂等抽奖请求键（防止重复扣减月度配额）",
    ("points_lottery_draw", "membership_level"): "抽奖当时用户有效会员等级",
    ("points_lottery_draw", "prize_name"): "抽中奖品名称（支持配置“谢谢参与”与各档积分奖）",
    ("points_lottery_draw", "points_awarded"): "本次抽奖实际发放的积分数",
    ("points_lottery_draw", "created_at"): "抽奖时间戳",
    ("points_promotion", "id"): "组合促销活动自增主键",
    ("points_promotion", "name"): "活动名称（如“钻石会员满200双倍积分”）",
    ("points_promotion", "description"): "首页卡片与活动页展示的规则说明文案",
    ("points_promotion", "minimum_level"): "参与活动的最低会员等级要求（NORMAL ~ DIAMOND）",
    ("points_promotion", "minimum_amount"): "订单实付最小金额门槛",
    ("points_promotion", "maximum_amount"): "订单实付最大金额上限（NULL 表示不封顶）",
    ("points_promotion", "food_ids"): "JSON 数组形式的指定参与菜品 ID 列表（[] 表示全场商品）",
    ("points_promotion", "multiplier"): "命中活动后赋予的积分倍率（支持 3 位小数）",
    ("points_promotion", "priority"): "活动匹配优先级（同订单命中多个活动时取最高优先级）",
    ("points_promotion", "starts_at"): "活动开始时间",
    ("points_promotion", "ends_at"): "活动结束时间",
    ("points_promotion", "enabled"): "活动上下线状态开关",
}


def parse_migration_tables():
    tables = []
    for mig_tag, path in [
        ("007_platform_evolution.sql", REPO / "backend/db/migrations/007_platform_evolution.sql"),
        ("008_optional_features.sql", REPO / "backend/db/migrations/008_optional_features.sql"),
    ]:
        sql = path.read_text(encoding="utf-8")
        for m in re.finditer(r"CREATE TABLE IF NOT EXISTS\s+(\w+)\s*\((.*?)\)\s*;", sql, re.S):
            tname = m.group(1)
            body = m.group(2)
            cols = []
            constraints = []
            for raw_line in body.splitlines():
                line = raw_line.strip().rstrip(",")
                if not line:
                    continue
                upper = line.upper()
                if upper.startswith(("PRIMARY KEY", "UNIQUE KEY", "KEY ", "FOREIGN KEY", "CONSTRAINT")):
                    constraints.append(line)
                    continue
                parts = line.split(None, 2)
                cname = parts[0]
                rest = line[len(cname):].strip()
                type_match = re.match(r"([A-Z]+(?:\([^)]+\))?)\s*(.*)", rest, re.I)
                ctype = type_match.group(1) if type_match else rest
                cmods = type_match.group(2) if type_match else ""
                nullable = "NOT NULL" if "NOT NULL" in cmods.upper() else ("PK / NOT NULL" if "PRIMARY KEY" in cmods.upper() else "NULL 允许")
                default_m = re.search(r"DEFAULT\s+([^\s]+(?:\s+[^\s]+)?)", cmods, re.I)
                default_val = default_m.group(1) if default_m else ("AUTO_INCREMENT" if "AUTO_INCREMENT" in cmods.upper() else "—")
                key_tag = "PK" if "PRIMARY KEY" in cmods.upper() else ("UNIQUE" if "UNIQUE" in cmods.upper() else "—")
                sem = COLUMN_SEMANTICS.get((tname, cname), f"{tname}.{cname} 业务字段")
                cols.append((cname, ctype, nullable, default_val, key_tag, sem))
            tables.append((mig_tag, tname, cols, constraints))
    return tables
def build_sections():
    blocks = []
    add = blocks.append

    def verify_fig(path_obj):
        assert path_obj.exists(), f"Missing figure file: {path_obj}"
        return path_obj

    def fig(path_obj, cap, w=6.2):
        add(("fig", verify_fig(path_obj), cap, w))

    def fig_pair(p1, c1, p2, c2):
        add(("fig_pair", verify_fig(p1), c1, verify_fig(p2), c2))

    # ==================== 第 1 章 ====================
    add(("h1", "第 1 章 引言与需求分析"))

    add(("h2", "1.1 小组与仓库信息"))
    add(("p", "本实践由天津大学软件学院 2024 级软件工程专业第十组完成，严格依据《26271-软件工程中级实践-任务书》要求，在课程《软件工程综合实践》既有成果“轻量外卖平台（饿了吧 1.0）”（上游基线仓库 https://github.com/Fwlyii/lightweight-takeout-platform.git，commit 6ddb2199）的基础上进行全栈平台演进开发。系统在完整保留顾客、商家、骑手、管理员四端原有订餐、配送、评价、AI 客服与基础治理能力的同时，在演进主仓库 main 分支上完成代码架构重构、基于 DDD 充血模型的虚拟钱包系统、批次有效期的积分与忠诚度营销系统、高可用异步缓存基础设施（Redis + RabbitMQ）以及可扩展的 API 运行监控告警与独立 HTTP 看板服务。下表成员姓名、学号与 Git 标识引自上游第十组《软件工程综合实践》结题报告（docs/final.pdf）与 Git 提交历史，并按各成员既定主责方向承接本次演进协同（演进主仓库当前已记录 Fwlyii 的基线导入提交 f00f7e7，其余演进工作在未推送的工作区及文档中持续协同）。"))
    add(("table",
         ["项目 / 成员", "学号 / GitHub 与 Git 标识", "仓库与分支信息", "核心负责模块与演进分工"],
         [
             ["演进开发主仓库", "第十组主仓库（Fwlyii 名下托管）", "https://github.com/Fwlyii/eleme-platform-evolution.git（分支：main）", "代码重构、虚拟钱包、积分与营销系统、API 监控、数据库迁移、全层次测试与实验报告"],
             ["上游基线仓库", "第十组基线（Fwlyii 名下托管）", "https://github.com/Fwlyii/lightweight-takeout-platform.git（commit 6ddb2199）", "饿了吧 1.0 四端业务基础代码与初始化数据基线（记录于 docs/UPSTREAM.md 溯源）"],
             ["范文丽", "学号：3024244438\nGit：Fwlyii（Fan Wenli / 18034603389fwl@gmail.com，上游曾用 18034603389@163.com）", "eleme-platform-evolution main 分支（导入提交 f00f7e7）与全栈集成", "统筹平台架构演进、前端四端页面与路由改造、数据看板展示、代码整合与实验报告汇总（延续上游前端/看板主责）"],
             ["李承文", "学号：3024232129\nGit：apolloil（Chengwen / 177824407+apolloil@users.noreply.github.com，曾用 lawfinal73@gmail.com）", "同一主仓库 main 分支协同（按第十组既定主责承接）", "负责后端分层重构、DDD 虚拟钱包领域模型、订单统一结算门面与积分营销规则协同（延续上游后端/红包积分主责）"],
             ["赵紫怡", "学号：3024244137\nGit：iStarrySummer（2595099572@qq.com，上游历史提交曾用名 mao）", "同一主仓库 main 分支协同（按第十组既定主责承接）", "负责 19 张演进数据表结构与迁移脚本核对、字段字典与 API 契约梳理及文档校对（延续上游数据库/AI 主责）"],
             ["仲禹潼", "学号：3024244140\nGit：Zhong Yutong（z317218@qq.com）", "同一主仓库 main 分支协同（按第十组既定主责承接）", "负责前后端测试矩阵组织、边界条件与回归验证、四端联调验收及交叉评审材料核查（延续上游测试/高德地图主责）"],
         ]))

    add(("h2", "1.2 项目背景、基线诊断与演进目标"))
    add(("p", "在上一课程“饿了吧 1.0”中，平台已经具备多角色 JWT 认证、商家与菜品检索、购物车下单、模拟支付、商家接单备餐、骑手抢单配送、订单评价、站内通知以及 AI 点餐助手等业务雏形。然而对照《设计模式之美》高质量代码特征（可读、可维护、可扩展、可测试、可复用）与任务书提出的平台金融化、营销化、可观测化演进目标，基线系统存在四个典型工程痛点："))
    add(("bullets", [
        "1. 结算逻辑散落与耦合严重：OrderServiceImpl 同时承担下单计算、优惠券核销、简陋积分扣减与状态变更，而取消订单、超时取消、确认收货各自维护独立的资产回滚或发放代码，极易出现多路径状态不一致与资金账务偏差。",
        "2. 缺少真正的资金沉淀与担保信用模型：原系统无独立的虚拟钱包账户，无法支持充值阶梯返利与提现按比例回收防“薅羊毛”机制，缺乏订单支付货款冻结（担保交易）、确认收货解冻，也不支持会员消费透支、30 天免息与逾期按日计息。",
        "3. 积分缺乏生命周期追踪与异步高并发能力：原积分仅为单表整型增减，没有分批次有效期（FIFO 临近过期优先抵扣）、退款不延寿防护（已过期积分不复活）、冻结待收货奖励，也没有基于 DB Outbox + RabbitMQ 的异步解耦与 Redis 缓存优化。",
        "4. 缺乏全站 API 运行期可观测性与告警能力：原系统无法统计每个接口模板的实时 TPS、平均耗时与错误率，也缺乏动态阈值配置、告警防风暴冷却、多通道通知及独立隔离端口可视化看板。",
    ]))
    add(("p", "因此，本次演进确立“唯一结算门面 + 领域充血模型 + 批次账务追踪 + 持久异步保底 + 扩展监控告警”五大核心架构原则，在保留原有四端全部功能且保证存量 1.0 测试全部通过的前提下，交付生产级可验证的外卖演进平台。"))
    fig(DIAG / "ev-git-repo-structure.png", "图 1-1 规范化工程仓库目录结构与前后端模块职责对照", 6.2)

    add(("h2", "1.3 核心术语与缩略语"))
    add(("table",
         ["术语 / 缩略语", "英文全称 / 技术载体", "在本平台演进中的工程语义与约束"],
         [
             ["DDD 充血模型", "Domain-Driven Design Rich Domain Model", "VirtualWallet 领域类同时持有余额/冻款/奖励/透支字段及充值、提现、支付、计息、还款方法与 verify() 强不变量校验，Service 仅编排锁序与仓储落库"],
             ["担保冻结结算", "Escrow Frozen Settlement", "顾客钱包支付后订单总额立即计入商家钱包 frozen 字段，确认收货时释放至可提现 balance，取消订单时从 frozen 扣除并精准退回买家"],
             ["按比例回收奖励", "Proportional Bonus Reclaim", "提现时仅允许提取可提现本金 principal = balance - bonus，并按 ceil(bonus * amount / principal) 同步扣减关联奖励金，堵死充值套利漏洞"],
             ["FIFO 批次扣减", "First-Expired-First-Out Points Batching", "按 points_batch.expires_at ASC, id ASC 顺序优先消耗最早到期的未过期批次，并记录 points_allocation 支持退款原效期回退"],
             ["DB Outbox 模式", "Transactional Outbox Pattern", "业务操作与积分事件写入 points_event 处于同一本地数据库事务中；由 RabbitMQ 异步投递并在 Broker 故障时通过定时轮询保底执行"],
             ["Cache-Aside + 版本防护", "Cache-Aside with Version Fencing", "读时先取版本号 v0 再回源 MySQL，写时在 TransactionSynchronization.afterCommit() 递增版本并删缓存，杜绝脏数据回填"],
             ["API 路由模板窗口", "Best-Matching Pattern Sliding Window", "基于 Spring MVC BEST_MATCHING_PATTERN 对请求路径去参归并（如 /api/v1/wallet/business/{businessId}），使用 60 秒 NavigableMap 窗口统计 TPS/延迟/错误率"],
             ["业务幂等请求键", "Idempotency Request Key", "充值、提现、还款、会员购买、月度抽奖、积分兑换等写接口均强制或支持传入 requestKey，结合数据库 UNIQUE 约束确保并发重试不重复入账"],
         ]))

    add(("h2", "1.4 详细需求分析与业务建模"))
    add(("p", "依据任务书第 2 章与第 3 章要求，我们将平台演进需求划分为四个纵向业务域（代码重构治理域、虚拟钱包资金域、积分与忠诚度营销域、API 运行监控运维域），并在下表中详尽列出每个需求项的触发条件、约束规则、异常边界与验收标准："))
    add(("table",
         ["模块域", "需求编号与名称", "核心业务规则与异常边界约束", "参与角色"],
         [
             ["代码重构", "RF-01 唯一订单结算门面", "下单支付、超时取消、人工取消、确认收货全部收敛至 OrderSettlementService；禁止其它 Service 直接改写钱包余额与积分批次", "系统内部"],
             ["代码重构", "RF-02 前端服务契约化与守卫", "抽离 src/api/evolution.js 与 requestKey 工具；router meta.role 阻断跨端跳转；18 条架构防退化脚本拦截违规回归", "全四端"],
             ["虚拟钱包", "WL-01 充值与可配置阶梯返利", "充值金额 >= rechargeThreshold 时按 rewardRate 向下取整赠送不可提现奖励金 bonus，存入可用 balance；同 requestKey 幂等", "顾客/管理员"],
             ["虚拟钱包", "WL-02 提现手续费与奖励回收", "校验提现额 <= principal (balance - bonus)；按 withdrawalFeeRate 向上取整收手续费，并按 bonus*amount/principal 向上取整回收", "顾客/商家"],
             ["虚拟钱包", "WL-03 双钱包原子支付与冻结", "支付按 lockPair(minId,maxId) 锁定买卖双方钱包；买家扣款(优先扣奖励与余额，不足走透支)，卖家增加 frozen 冻款，写 FROZEN 流水", "顾客/商家"],
             ["虚拟钱包", "WL-04 确认收货解冻与取消退款", "收货时释放商家冻款至 balance；取消已支付订单先扣减商家 frozen，再按原构成先冲抵对应借款再退余额与奖励", "顾客/商家"],
             ["虚拟钱包", "WL-05 会员透支、免息计息与还款", "有效白银/黄金/钻石会员享有分级透支额度；超 30 天免息期按 8 位小数日利率计息；还款先息后本且禁止使用奖励金", "顾客/管理员"],
             ["积分系统", "PT-01 冻结奖励与异步事件", "支付订单通过 Outbox 写入 points_frozen_reward；收货转入可用批次，取消则撤销；评价/签到/还款通过 Outbox 异步发分", "顾客/MQ"],
             ["积分系统", "PT-02 规则优先级与策略配置", "支持 ORDER/REVIEW/ACTIVITY/REPAY 多来源规则，按 priority、起止时间与最低消费门槛自动匹配；全局配置兑换比例与最大抵扣占比", "管理员"],
             ["积分系统", "PT-03 FIFO 批次抵扣与退款回滚", "结算默认勾选积分抵扣且支持纯现金；整步长校验且不超过 maxDiscountRate；退款退回未过期原批次，已过期批次不复活", "顾客"],
             ["积分系统", "PT-04 积分商城与地址校验", "商品上架/库存维护；兑换校验地址归属当前用户与库存 >=1 原子扣减，记录 request_key 幂等与收货地址快照", "顾客/管理员"],
             ["积分系统", "PT-05 定时过期与到期预警", "定时任务清理到期批次清零落账；临近过期按配置提前天数发送去重站内信与可选 SMTP 邮件", "系统/顾客"],
             ["忠诚度营销", "LY-01 付费会员与一次性赠分", "白银/黄金/钻石付费开通与续费；保留最高等级与累加有效期；一次性发放等级奖励（50/100/200 分）与年度生日礼", "顾客/管理员"],
             ["忠诚度营销", "LY-02 月度抽奖与组合促销", "按等级授予每月抽奖次数上限，万分比奖池并发锁库防超发；支持时段/金额/等级/指定菜品多条件促销及首页展示", "顾客/管理员"],
             ["API 监控", "MN-01 全接口采集与扩展告警", "Filter 拦截 /api/** 采集 60s 滑动窗口 TPS/延迟/错误率；支持阈值+冷却时间+日志/站内信/SMTP 邮件多通道告警", "系统/管理员"],
             ["API 监控", "MN-02 独立 SimpleHttpServer", "绑定 127.0.0.1:8888 提供 /apistat 独立可视化监控页（表格+SVG趋势图+告警记录），不受业务容器阻塞", "运维/管理员"],
         ]))

    fig(DIAG / "diag-usecase.png", "图 1-2 饿了吧平台演进四角色全系统用例图", 6.2)
    fig_pair(DIAG / "diag-wallet-usecase.png", "图 1-3 虚拟钱包子系统 UML 用例图",
             DIAG / "diag-points-usecase.png", "图 1-4 积分与忠诚度营销子系统 UML 用例图")
    fig_pair(DIAG / "diag-monitoring-usecase.png", "图 1-5 API 运行监控告警子系统 UML 用例图",
             DIAG / "diag-order-activity.png", "图 1-6 订单支付、货款与积分冻结、确认收货与取消退款 UML 活动图")
    fig(DIAG / "diag-order-state-machine.png", "图 1-7 订单生命周期状态机与资金/积分联动流转图", 6.2)

    # ==================== 第 2 章 ====================
    add(("h1", "第 2 章 代码重构、设计原则与设计模式实践"))

    add(("h2", "2.1 演进重构总体策略与前后对比"))
    add(("p", "遵循《代码重构》与《阿里巴巴 Java 开发手册》对高内聚、低耦合、可测试、可演进工程的规范要求，我们对饿了吧 1.0 基线代码进行了依赖诊断与边界整理：将原本混杂在根目录与旧工程路径中的代码统一规整至 backend/、frontend/、docs/、scripts/ 标准结构，消除重复控制器与硬编码演示参数，并将核心演进能力按领域边界拆分为 wallet、points、loyalty、monitoring、evolution 五个高内聚包。"))
    fig(DIAG / "diag-refactoring-before-after.png", "图 2-1 演进重构前后依赖结构与分层解耦对比图", 6.2)
    fig(DIAG / "diag-class-domain-overview.png", "图 2-2 平台演进后端六大业务包与核心组件依赖全景图", 6.2)
    add(("p", "本次重构坚持“防腐兼容、核心收敛、增量可控”三原则：对外部客户端仍在使用的旧资产接口（/api/v1/assets/*），保留 AssetController 与 AssetService 作为轻量适配器委托至新域服务，确保原有基线测试用例与前端页面零中断；而对于所有订单支付、取消、超时关闭、配送完成后的资金积分变更，一律废除旧服务中的散落实现，强制收敛至唯一事务门面 OrderSettlementService。"))
    add(("table",
         ["重构维度", "基线（饿了吧 1.0）痛点", "演进重构后方案与所在文件", "工程收益验证"],
         [
             ["仓库目录与工程规范", "前后端名称 elm_bk/elmclient 散落，路径与文档引用未统一校验", "规范化为 backend/、frontend/、docs/、scripts/，新增 check-repository.mjs 自动扫描", "消除个人绝对路径，Compose 与原生环境一致可移植"],
             ["订单资产结算入口", "OrderServiceImpl 内联余额/优惠券/简化积分逻辑，取消/超时重复实现", "抽离 OrderSettlementService 统一 settlePayment / cancelOrder / awardCompletionPoints", "多入口回滚 100% 一致，OrderSettlementRollbackTest 验证通过"],
             ["钱包贫血转充血", "仅有简陋数字余额，缺少冻结、返利、回收、透支计息不变量", "建立 VirtualWallet 充血领域类 + WalletPolicy 值对象 + 领域记录类", "单测可直接脱离数据库验证边界算术与不变量"],
             ["积分单表转批次账务", "仅单列整数加减，不支持有效期、过期清理与退款防延寿", "拆分 PointsService / PointsQueryService / PointsMallService / PointsEventService", "支持 FIFO 批次追踪、Outbox 重试与 Redis 缓存隔离"],
             ["前端接口与路由治理", "组件内直连 axios、魔法数字状态、跨端切换入口混杂", "统一 src/api/evolution.js 与 meta.role 路由守卫，清理 18 项架构坏味道", "check-architecture.sh 18/18 与前端 243 项单测全绿"],
         ]))

    add(("h2", "2.2 面向对象设计原则（SOLID）落地方案"))
    add(("p", "本次开发将面向对象设计原则系统性贯彻到后端领域建模与前端组件解耦中，下表列出六大核心原则在本项目中的具体落地点与反例规避策略："))
    add(("table",
         ["设计原则", "核心工程含义", "在本项目中的落地类 / 模块", "规避的反模式"],
         [
             ["单一职责原则 (SRP)", "每个类/服务只承担单一维度的变化原因", "WalletService（锁序与仓储协调）、VirtualWallet（资金数学与不变量）、PointsMallService（兑换库存与地址快照）、PointsEventService（Outbox 事件投递）", "避免出现数千行的上帝 OrderServiceImpl"],
             ["开闭原则 (OCP)", "对扩展开放，对修改关闭", "elm_bk.monitoring.AlertCondition（TPS/LATENCY_MS/ERROR_RATE）与 AlertChannel（Log/Site/Email）；PointsRule/PointsPromotion 动态规则表", "新增告警指标或邮件/企微/钉钉通知时无需改动 MonitoringService 调度主循环"],
             ["里氏替换原则 (LSP)", "子类/接口实现可无缝替换父类型且不破坏契约", "所有 AlertChannel 实现类均通过通道级 try-catch 隔离故障；Redis 缓存实现与直连回源路径向 PointsQueryService 暴露一致 Snapshot 契约", "避免某一通道抛出异常导致其余告警通道失效或主流程中断"],
             ["接口隔离原则 (ISP)", "客户端不应被迫依赖不需要的接口方法", "拆分 PointsQueryService（高并发读）与 PointsService（写账务）、LoyaltyController（用户活动）与 LoyaltyAdminController（后台治理）", "避免后台运维权限方法混入普通顾客控制层引起越权面扩大"],
             ["依赖倒置原则 (DIP)", "高层业务逻辑依赖抽象接口而非底层中间件细节", "MonitoringService 仅注入 List<AlertCondition> 与 List<AlertChannel>；PointsEventService 通过开关解耦 RabbitTemplate 与定时轮询", "消除业务核心对特定 MQ 客户端或邮件 SDK 的强绑定"],
             ["迪米特法则 & 合成复用", "最少知识原则，优先组合而非继承", "OrderSettlementService 不直接操作钱包字段与积分批次行，仅通过 Service 门面交互；VirtualWallet 组合 WalletPolicy 值对象与 Withdrawal/Debit 记录", "杜绝跨包直接修改底层表状态造成不变量被绕过"],
         ]))

    add(("h2", "2.3 核心设计模式应用剖析"))
    fig(DIAG / "diag-refactoring-patterns.png", "图 2-3 代码重构、SOLID 原则与设计模式全景映射图", 6.2)
    add(("table",
         ["设计模式", "在本项目中的具体实现类", "解决的核心工程问题", "关键代码协作机制"],
         [
             ["DDD 充血领域模型", "VirtualWallet + WalletPolicy + Withdrawal / Debit", "保证余额、奖励、冻款、透支、8位小数利息等财务状态始终满足非负与资金守恒不变量", "业务方法修改状态后末尾统一调用 private verify()；Service 只负责加锁、落库与审计"],
             ["门面模式 (Facade)", "OrderSettlementService", "统一订单支付、取消退款、收货解冻多模块联动的复杂协调入口", "在单一 @Transactional 边界内按序锁 user_asset → 积分 → 钱包 → 优惠券 → 写 Outbox"],
             ["策略模式 (Strategy)", "AlertCondition、PointsRule 优先级匹配、PointsPromotion 匹配器", "将易变的监控判断指标、积分发奖公式、会员等级权益与组合促销规则解耦为可插拔策略", "Spring 自动收集所有 AlertCondition Bean；规则按 priority DESC 动态计算"],
             ["观察者 / 发布订阅", "AlertChannel 多通道广播 + RabbitMQ Topic Exchange", "实现告警多通道异步分派以及订单/评价事件与积分入账的异步解耦", "MonitoringService 触发后遍历 List<AlertChannel>；PointsEventService 提交后发布 AMQP 消息"],
             ["事务发件箱 + 幂等键", "PointsEventService + points_event + RequestKeys", "防止本地数据库事务提交与 MQ 消息发送双写不一致，以及网络超时重放导致的重复入账", "同事务落库 PENDING 事件，由 requestKey / eventKey 唯一索引保证精确一次"],
             ["适配器模式 (Adapter)", "AssetService / AssetController", "向原饿了吧 1.0 前端旧测试或兼容路径提供统一资产视图", "内部转发至 WalletService 与 PointsQueryService，消除双份账本分叉"],
             ["模板 / 过滤器链", "ApiMetricsFilter (OncePerRequestFilter)", "对全站 /api/ 请求实现零侵入耗时采集与路由模板归并", "doFilterInternal 记录纳秒耗时与 HTTP 状态码，在 finally 中投递至 ApiMetrics"],
         ]))

    add(("code", "唯一结算门面与严格锁序关键实现（OrderSettlementService.java 节选）", """@Transactional
public void settlePayment(Order order, Long userId, String requestedMethod,
                          Integer requestedPoints, Long couponId) {
    String method = normalizePaymentMethod(requestedMethod);
    boolean wallet = "wallet".equals(method);
    int points = normalizePoints(requestedPoints);
    BigDecimal orderAmount = zero(order.getOrderTotal());

    UserCoupon coupon = validateCoupon(couponId, userId, order, orderAmount);
    BigDecimal couponDiscount = couponDiscount(coupon, order, orderAmount);
    BigDecimal afterCoupon = orderAmount.subtract(couponDiscount).max(BigDecimal.ZERO);

    lockAssets(userId); // 固定先锁顾客 user_asset，杜绝跨模块互锁
    BigDecimal pointDiscount = pointsService.useForOrder(userId, order.getId(), points, afterCoupon);
    BigDecimal payable = afterCoupon.subtract(pointDiscount)
            .max(BigDecimal.ZERO).setScale(2, RoundingMode.HALF_UP);
    deductWallet(order, userId, wallet, payable);
    consumeCoupon(coupon, order.getId());

    ordersMapper.updateOrderPayment(order.getId(), payable, wallet ? "WALLET" : "SIMULATED", points, wallet, userId);
    pointsEvents.enqueue(userId, "ORDER", "ORDER_REWARD:" + order.getId(), payable);
}"""))

    add(("h2", "2.4 架构防退化与安全边界约束"))
    add(("p", "为避免后续多人协作或二次重构引入历史坏味道（如越权传参 userId、伪造前端兜底数据、魔法数字状态、硬编码路径等），仓库在 scripts/ 目录下固化了两道自动化门禁脚本："))
    add(("bullets", [
        "1. scripts/check-architecture.sh：包含 18 条正则与语义防线，强制检查活跃前端页面不绕过统一接口服务、登录端角色经后端校验、禁止在接口失败时伪造成功数据或模拟商品、禁止生产代码残留 console.log 等。",
        "2. scripts/check-repository.mjs：自动检查 README 与 docs/ 下所有 Markdown 相对链接有效性、docker-compose.demo.yml 挂载路径与端口回环绑定安全性、以及不允许出现开发者本机绝对路径。",
    ]))
    fig_pair(DIAG / "diag-frontend-role-guards.png", "图 2-4 Vue 3 四端路由守卫、懒加载与统一接口契约图",
             DIAG / "ev-arch-repo-check.png", "图 2-5 仓库规范静态扫描与 18 条架构防退化校验实录")

    # ==================== 第 3 章 ====================
    add(("h1", "第 3 章 系统架构、数据库与接口详细设计"))

    add(("h2", "3.1 平台总体技术架构与技术栈选型"))
    add(("p", "平台演进版本采用前后端分离的四层架构：前端基于 Vue 3.2 + Vue Router 4 + Axios 构建响应式界面，首页以外页面全量按路由懒加载，生产态由 Nginx 托管并通过同源 /api 与 /ws 反向代理至后端；后端基于 Java 17 + Spring Boot 3.4.6 + Spring Security (JWT) + MyBatis + Spring JDBC 混合持久化构建（高频交易与行级锁账务采用显式 SQL JDBC 精确控制锁序与字段语义），并按需集成 Redis（Cache-Aside）与 RabbitMQ（持久化解耦队列）以及独立运行的 JDK SimpleHttpServer 监控服务。"))
    fig(DIAG / "diag-architecture.png", "图 3-1 饿了吧平台演进总体系统架构图", 6.2)
    add(("table",
         ["架构分层", "核心技术与版本", "核心职责与代表组件"],
         [
             ["表现与接入层", "Vue 3.2 / Vue Router 4 / Axios / Nginx", "四端门户页面渲染、meta.role 守卫、requestKey 幂等防连击、同源反代与独立监控 HTML 页面"],
             ["安全与观测层", "Spring Security + JJWT + ApiMetricsFilter", "无状态 JWT 鉴权、@PreAuthorize 角色隔离（USER/BUSINESS/RIDER/ADMIN）、全量 /api/ 请求采点"],
             ["业务与领域层", "Spring Boot 3.4.6 + DDD 充血域 + 门面", "OrderSettlementService 结算协调、VirtualWallet 充血校验、PointsService FIFO 账务、Loyalty 营销、MonitoringService 告警引擎"],
             ["缓存与消息层", "Redis / RabbitMQ / DB Outbox", "积分账户版本化缓存、Topic 持久队列 + DLX 死信交换机、30s 熔断降级与本地事件表兜底"],
             ["持久化存储层", "MySQL 8.0 (InnoDB) + MyBatis + JdbcTemplate", "原有业务基线表 + 007/008 迁移新增 19 张核心表，严格外键、唯一键与行级悲观锁保障"],
         ]))

    add(("h2", "3.2 模块纵向切分与异步交互设计"))
    add(("p", "针对任务书第 3 部分关于“模块划分方式”与“异步交互解耦”的设计指导，本系统采取“集中式积分系统 + 唯一结算门面 + 事务型发件箱异步解耦”架构：订单、评价、签到、还款等上游业务不直接计算积分规则与操作批次表，而是只向积分系统投递标准化事件（source、eventKey、userId、amount），由积分系统集中维护规则、优先级、有效期与批次扣减，并通过 DB Outbox 与 RabbitMQ 实现毫秒级异步入账与故障保底。"))
    fig(DIAG / "diag-outbox-sequence.png", "图 3-2 DB Outbox + RabbitMQ 异步积分与 Redis Cache-Aside 容错时序图", 6.2)
    fig_pair(DIAG / "diag-redis-cache-aside.png", "图 3-3 Redis Cache-Aside 事务后失效与版本化容错降级流程图",
             DIAG / "diag-rabbitmq-outbox-topology.png", "图 3-4 RabbitMQ 持久化队列/死信拓扑与 DB Outbox 防重放图")
    fig(DIAG / "diag-api-auth-security.png", "图 3-5 JWT 无状态鉴权、方法级权限隔离与实体归属校验时序图", 6.2)

    add(("h2", "3.3 数据库增量演进设计（19 张新增核心表逐表字典）"))
    add(("p", "系统在保持原有基础业务表（users、business、food、orders、orderdetailet、deliveryaddress、cart、notifications 等）结构完整性的前提下，通过 backend/db/migrations/007_platform_evolution.sql（11 张必做核心表）与 008_optional_features.sql（8 张扩展增强表）共增量演进 19 张数据表，且由应用启动迁移器与 Docker migrate 容器在幂等检查后自动执行。"))
    fig(DIAG / "diag-er-schema.png", "图 3-6 平台演进新增数据库 19 张核心表 E-R 关系图", 6.2)

    mig_tables = parse_migration_tables()
    overview_rows = []
    for mig_tag, tname, cols, constraints in mig_tables:
        pk_or_uk = [c for c in constraints if any(k in c.upper() for k in ("PRIMARY", "UNIQUE"))]
        if not pk_or_uk:
            pk_or_uk = [f"{c[0]} ({c[4]})" for c in cols if c[4] in ("PK", "UNIQUE")]
        overview_rows.append([mig_tag, tname, str(len(cols)), "；".join(pk_or_uk[:2]) if pk_or_uk else "id (PK)"])

    add(("table",
         ["所属迁移脚本", "数据表名", "字段数", "核心主键 / 唯一约束"],
         overview_rows))

    add(("p", "以下逐表列出全部 19 张新增核心表的完整字段结构、数据类型、非空约束、默认值、键约束及业务语义说明："))
    for idx, (mig_tag, tname, cols, constraints) in enumerate(mig_tables, 1):
        add(("h3", f"3.3.{idx} 表 `{tname}`（来自 {mig_tag}）"))
        rows = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in cols]
        add(("table", ["字段名", "数据类型", "非空约束", "默认值 / 自增", "键标识", "业务语义说明"], rows))
        if constraints:
            add(("p", f"索引与外键约束：{ '；'.join(constraints) }。"))

    add(("h2", "3.4 后端 RESTful API 接口详细设计"))
    add(("p", "所有新增与重构演进接口统一采用 `/api/v1/` 版本化前缀与 `HttpResult<T>` 标准响应信封（`{ success, code, message, data }`），并接入 SpringDoc OpenAPI / Swagger UI 自动生成交互式接口文档；同时全部写操作基于 `@PreAuthorize` 方法级鉴权与实体归属校验。全局异常处理器 `GlobalExceptionHandler` 将业务异常、参数校验失败、未授权与越权访问统一映射为结构化错误码与中文提示。"))
    fig_pair(SCRN / "ui-swagger-evolution.png", "图 3-7 后端 Swagger UI (/swagger-ui) 演进模块接口总览实景",
             SCRN / "ui-swagger-wallet-detail.png", "图 3-8 Swagger UI：虚拟钱包控制器 (WalletController) 接口契约实景")
    fig_pair(SCRN / "ui-swagger-points-detail.png", "图 3-9 Swagger UI：积分控制器 (PointsController) 接口契约实景",
             SCRN / "ui-swagger-admin-detail.png", "图 3-10 Swagger UI：运营管理控制器 (EvolutionAdminController) 接口契约实景")

    add(("h3", "3.4.1 虚拟钱包子系统接口（WalletController：/api/v1/wallet）"))
    add(("table",
         ["接口名称", "HTTP 方法与路径", "权限要求", "请求参数 / Body 校验", "响应数据与核心逻辑说明"],
         [
             ["查询个人钱包快照", "GET /api/v1/wallet/me", "USER", "无（JWT 解析 currentUserId）", "返回 Snapshot：wallet（余额/冻款/奖励/透支/8位利息）、policy、当前可用透支额度与应还截止日"],
             ["查询个人交易流水", "GET /api/v1/wallet/transactions", "USER", "Query: limit (默认 30，钳制 1~100)", "按 id 倒序返回最近流水（含出账/入账钱包 ID、手续费、关联奖励与透支借款额）"],
             ["查询个人透支借款", "GET /api/v1/wallet/loans", "USER", "无", "返回名下所有 wallet_loan 借款明细（原借款额、未还本金、借款日、免息截止日、状态）"],
             ["模拟充值并获返利", "POST /api/v1/wallet/recharge", "USER", "Body: { amount > 0, requestKey } (@Valid)", "仅演示模式开放；按 requestKey 幂等；先计息再满额返利写入 bonus，记录 RECHARGE 流水"],
             ["顾客账户余额提现", "POST /api/v1/wallet/withdraw", "USER", "Body: { amount > 0, requestKey } (@Valid)", "校验 amount <= balance - bonus；按比例回收关联奖励并扣手续费，记录 WITHDRAW 流水"],
             ["会员透支本息还款", "POST /api/v1/wallet/repay", "USER", "Body: { amount > 0, requestKey } (@Valid)", "仅可用本金可还；先扣利息再按借款 id 核销本金，成功后异步触发 REPAY 积分奖励事件"],
             ["查询商家店铺钱包", "GET /api/v1/wallet/business/{businessId}", "BUSINESS", "Path: businessId（校验名下所有权）", "校验 currentUserId == business.userId 后返回店铺可用余额与待收货冻结货款金额"],
             ["查询商家钱包流水", "GET /api/v1/wallet/business/{businessId}/transactions", "BUSINESS", "Path: businessId（限查最近 50 条）", "返回该店铺参与的订单支付冻结、收货解冻、退款与商家提现完整流水"],
             ["商家经营款提现", "POST /api/v1/wallet/business/{businessId}/withdraw", "BUSINESS", "Path: businessId + { amount, requestKey }", "校验店铺归属与可提现余额（冻结货款不可提现），按费率扣手续费完成提现"],
         ]))
    add(("code", "请求/响应契约示例：钱包快照、充值与提现异常响应", """// 1. POST /api/v1/wallet/recharge 请求体
{ "amount": 1000.00, "requestKey": "0f2a56b220cb68dca273fcd5b1cb879d" }

// 2. HttpResult<WalletService.Snapshot> 成功响应体
{
  "success": true, "code": "OK", "message": "success",
  "data": {
    "wallet": { "id": 1, "balance": 3356.38, "frozen": 0.00, "bonus": 300.00, "debt": 0.00, "interest": 0.00000000 },
    "policy": { "rechargeThreshold": 1000.00, "rewardRate": 0.10, "withdrawalFeeRate": 0.10, "memberCreditLimit": 1000.00, "graceDays": 30, "dailyInterestRate": 0.0005 },
    "creditLimit": 1000.00, "availableCredit": 1000.00
  }
}

// 3. POST /api/v1/wallet/withdraw 提现额超过可提现本金时的业务拦截响应
{ "success": false, "code": "BUSINESS_ERROR", "data": null, "message": "可提现本金不足，奖励金和冻结资金不可提现" }"""))

    add(("h3", "3.4.2 积分管理与商城接口（PointsController：/api/v1/points）"))
    add(("table",
         ["接口名称", "HTTP 方法与路径", "权限要求", "请求参数 / Body 校验", "响应数据与核心逻辑说明"],
         [
             ["查询积分账户快照", "GET /api/v1/points/me", "USER", "无（优先命中 Redis Cache-Aside）", "返回 available/expiringSoon/batches/policy/frozen/total/frozenBatches"],
             ["查询积分变更流水", "GET /api/v1/points/transactions", "USER", "Query: kind, source, limit (默认 30)", "支持按流水类型（EARN/SPEND/REFUND/EXPIRE/UNFREEZE/REVOKE）和渠道筛选历史记录"],
             ["查询生效积分规则", "GET /api/v1/points/rules", "USER", "无", "仅返回 enabled=true 的活跃赚分规则列表，供积分中心展示赚取指南"],
             ["每日签到异步领分", "POST /api/v1/points/check-in", "USER", "无（后端生成 CHECKIN:uid:date 幂等键）", "通过 Outbox + RabbitMQ 异步发放每日签到积分；同自然日重复点击仅入账一次"],
             ["浏览积分商城商品", "GET /api/v1/points/products", "USER", "无", "返回当前所有已上架（enabled=true）的可兑换商品及实时库存与所需分值"],
             ["积分兑换实物礼品", "POST /api/v1/points/redemptions", "USER", "Body: { productId > 0, addressId > 0, requestKey }", "校验地址归属、FIFO 扣减积分批次、stock>=1 原子减库存并持久化地址快照"],
             ["查询历史兑换记录", "GET /api/v1/points/redemptions", "USER", "无", "返回用户历史兑换礼品名称、消耗分值与当时的收货地址快照"],
         ]))
    add(("code", "请求/响应契约示例：积分快照与商城兑换凭证", """// 1. GET /api/v1/points/me 响应体示例
{
  "success": true, "code": "OK",
  "data": {
    "available": 591, "expiringSoon": 0, "frozen": 0, "total": 591,
    "policy": { "pointsPerYuan": 100, "maxDiscountRate": 0.20 },
    "batches": [
      { "id": 8, "originalPoints": 5, "remaining": 5, "source": "ACTIVITY", "expiresAt": "2026-12-02T04:57:36" },
      { "id": 1, "originalPoints": 1200, "remaining": 410, "source": "LEGACY", "expiresAt": "2026-12-16T13:39:03" }
    ]
  }
}

// 2. POST /api/v1/points/redemptions 请求体与兑换记录快照
// Req: { "productId": 1, "addressId": 1, "requestKey": "2bd2ed7f-2179-4569-8f48-0386e3eca3de" }
// Res: { "id": 1, "productName": "环保餐具套装", "pointsCost": 200, "addressSnapshot": "演示顾客 13800000003 天津大学北洋园校区 45 教 A 区" }"""))

    add(("h3", "3.4.3 忠诚度营销与促销接口（LoyaltyController：/api/v1/loyalty）"))
    add(("table",
         ["接口名称", "HTTP 方法与路径", "权限要求", "请求参数 / Body 校验", "响应数据与核心逻辑说明"],
         [
             ["查询会员与权益状态", "GET /api/v1/loyalty/membership", "USER", "无", "返回当前有效会员等级、有效期、透支额度、积分倍率、生日设置及本月剩余抽奖次数"],
             ["付费开通 / 续费会员", "POST /api/v1/loyalty/membership", "USER", "Body: { level, requestKey } (@NotNull/@NotBlank)", "从顾客钱包扣款转入 PLATFORM 钱包；保留最高等级并累加有效期；首次达级发放一次性赠分"],
             ["绑定 / 更新个人生日", "PUT /api/v1/loyalty/birthday", "USER", "Body: { birthday } (@PastOrPresent)", "保存用户生日，用于当年当月触发或领取生日专属积分奖励"],
             ["领取年度生日奖励", "POST /api/v1/loyalty/birthday-reward", "USER", "无", "校验会员有效且当前月份匹配生日月份，通过 loyalty_reward_claim 保证每年仅领一次"],
             ["参与月度概率抽奖", "POST /api/v1/loyalty/lottery/draw", "USER", "Body: { requestKey } (@NotBlank)", "行锁串行化校验当月剩余次数与 requestKey 幂等，按万分比奖池抽中并立即入账积分"],
             ["查询个人抽奖记录", "GET /api/v1/loyalty/lottery/records", "USER", "无", "按时间倒序返回抽中奖品名称、入账积分与月度归属"],
             ["查询当前有效促销活动", "GET /api/v1/loyalty/promotions", "USER", "无", "过滤 enabled=true 且在起止时间窗内的多条件组合促销活动，按 priority 排序"],
             ["查询促销关联商品", "GET /api/v1/loyalty/promotions/{id}/foods", "USER", "Path: id (促销活动 ID)", "解析活动 food_ids 白名单返回可立即购买的关联店铺菜品列表"],
         ]))
    add(("code", "请求/响应契约示例：付费会员开通与月度抽奖返回", """// POST /api/v1/loyalty/membership 请求 & 响应
// Req: { "level": "GOLD", "requestKey": "1135a9b4e33ebdfc22116c6e0971cb40" }
{ "success": true, "data": { "level": "GOLD", "expiresAt": "2026-12-16T13:39:04", "creditLimit": 1000.00, "pointsMultiplier": 1.50, "remainingDraws": 2 } }

// POST /api/v1/loyalty/lottery/draw 请求 & 响应
// Req: { "requestKey": "draw-202611-001" }
{ "success": true, "data": { "prizeName": "幸运 30 积分", "pointsAwarded": 30, "remainingDraws": 1 } }"""))

    add(("h3", "3.4.4 管理员演进配置与监控接口（EvolutionAdminController & LoyaltyAdminController）"))
    add(("table",
         ["接口名称", "HTTP 方法与路径", "权限要求", "请求参数 / Body 校验", "响应数据与核心逻辑说明"],
         [
             ["读取全局钱包/积分策略", "GET /api/v1/admin/evolution/policies", "ADMIN", "无", "返回当前生效的 WalletPolicy 与 PointsPolicy 全部参数"],
             ["更新钱包规则策略", "PUT /api/v1/admin/evolution/wallet-policy", "ADMIN", "Body: WalletPolicy (@Valid 数值范围校验)", "更新充值门槛、返利比例、提现费率、免息天数、信用上限与透支日利率"],
             ["更新积分全局策略", "PUT /api/v1/admin/evolution/points-policy", "ADMIN", "Body: PointsPolicy (@Valid)", "更新 pointsPerYuan 与 maxDiscountRate 并主动失效 Redis 策略缓存"],
             ["积分规则 CRUD", "GET/POST/PUT/DELETE /api/v1/admin/evolution/points-rules[/{id}]", "ADMIN", "Body: PointsRule（校验 endsAt > startsAt）", "管理 ORDER / REVIEW / ACTIVITY / REPAY 规则、优先级与有效期天数"],
             ["商城商品 CRUD", "GET/POST/PUT/DELETE /api/v1/admin/evolution/products[/{id}]", "ADMIN", "Body: Product（名称、积分价、库存、上下架）", "管理积分兑换商品目录与库存补货"],
             ["Outbox 事件与重试", "GET /events & POST /events/{id}/retry", "ADMIN", "Path: id (事件 ID)", "查看最近异步积分事件状态并支持对失败/挂起事件人工立即补偿重试"],
             ["监控看板与规则配置", "GET /monitoring & PUT /monitoring-rules", "ADMIN", "Body: { rules: List<Rule> } (最多 100 条)", "拉取全量 60s 窗口 API 指标与告警记录；动态生效 TPS / LATENCY_MS / ERROR_RATE 阈值"],
             ["忠诚度后台全局设置", "GET /optional/settings & PUT loyalty/warning/email-policy", "ADMIN", "Body: LoyaltyPolicy / ExpiryWarningPolicy / EmailAlertPolicy", "配置三级付费会员价格/额度/倍率/奖池、过期提前预警天数与 SMTP 邮件告警开关及收件人"],
             ["组合促销活动 CRUD", "GET/POST/PUT/DELETE /optional/promotions[/{id}]", "ADMIN", "Body: Promotion（等级/金额区间/菜品列表/倍率）", "上线、编辑、下线限时多条件组合积分促销活动"],
         ]))

    add(("h3", "3.4.5 兼容旧资产接口、订单结算联动与独立监控端点"))
    add(("table",
         ["端点归属", "HTTP 方法与路径", "核心用途与工程说明"],
         [
             ["AssetController（兼容层）", "GET /api/v1/assets/me, /coupons, /ledger, /spending-stats", "为原有个人中心及存量测试保留统一资产聚合读取接口，底层委托新钱包与积分服务"],
             ["AssetController（兼容层）", "POST /api/v1/assets/recharge, /welcome-coupon, /membership", "保持旧版个人中心演示充值与新人礼券领取向后兼容"],
             ["OrderController（结算联动）", "POST /api/orders/submit & PUT /api/orders/status", "统一下单结算与状态流转：支付触发 settlePayment，确认收货触发 awardCompletionPoints，取消触发 cancelOrder"],
             ["ReviewController（评价发奖）", "POST /api/reviews", "顾客提交订单评价成功后，通过 PointsEventService.enqueue 入队 REVIEW_REWARD 异步发奖事件"],
             ["SimpleHttpServer（独立端口）", "GET http://127.0.0.1:8888/apistat & /apistat/data", "JDK 内置轻量 HTTP 服务，仅接受 GET 请求，输出无缓存实时 JSON 快照与纯静态自包含可视化监控页面"],
         ]))

    add(("h2", "3.5 前端四端交互与路由设计"))
    add(("p", "前端基于 Vue Router 4 构建了覆盖顾客端、商家端、骑手端与管理端的完整单页应用体系，严格通过路由元信息 meta.role 与前置导航守卫隔离不同身份端，避免历史版本中“普通用户页切商家”“商家异常误跳用户端”等跨端混杂问题。同时将原页面中的零散 API 调用全部收口至 src/api/evolution.js 与对应模块 API 封装，结合 requestKey 生成器保证用户连击不产生重复交易。"))
    add(("table",
         ["所属角色端", "核心新增 / 重构路由路径", "对应视图组件", "核心交互功能与状态协同"],
         [
             ["顾客端 (USER)", "/assets", "Assets.vue", "个人资产聚合枢纽：展示钱包余额、可用积分、会员等级、优惠券并快速路由各子中心"],
             ["顾客端 (USER)", "/wallet", "Wallet.vue", "余额/冻款/奖励/透支概览、充值返利、提现实时预估手续费与奖励回收、透支借款表与还款"],
             ["顾客端 (USER)", "/points", "Points.vue", "总分/冻结分/可用分、批次有效期展示、每日签到、流水筛选、商城商品兑换与历史快照"],
             ["顾客端 (USER)", "/membership", "Membership.vue", "白银/黄金/钻石开通续费、生日绑定与年度领分、月度概率抽奖面板与中奖明细"],
             ["顾客端 (USER)", "/promotions", "Promotions.vue", "实时在架组合积分促销列表、点击展开限定活动商品并一键“立即购买”进入确认下单"],
             ["顾客端 (USER)", "/payment", "Payment.vue", "默认自动勾选并计算积分整步长最大抵扣（支持取消改为纯现金/钱包支付）、钱包/模拟支付切换"],
             ["商家端 (BUSINESS)", "/merchant/wallet", "Wallet.vue (复用)", "商家专属资金视图：只读待收货冻结货款、可提现经营款提现、全量订单入账/解冻/退款共享流水"],
             ["管理端 (ADMIN)", "/admin/evolution", "AdminEvolution.vue", "三标签运营台：钱包参数治理、积分规则/商城/Outbox 事件重试、API 监控阈值与告警面板"],
             ["管理端 (ADMIN)", "/admin/loyalty", "AdminLoyalty.vue", "三标签扩展台：四级会员权益编辑、万分比抽奖奖池配置、组合促销管理及过期预警/SMTP 邮件开关"],
         ]))
    add(("code", "前端演进接口契约与积分抵扣步长裁剪（src/api/evolution.js & Payment.vue 逻辑摘要）", """// 统一演进 API 契约（全部经 axios 拦截器自动注入 Bearer JWT，禁止上传 userId）
export const walletApi = {
  me: () => request.get('/api/v1/wallet/me'),
  transactions: (limit = 30) => request.get('/api/v1/wallet/transactions', { params: { limit } }),
  recharge: (amount, requestKey) => request.post('/api/v1/wallet/recharge', { amount, requestKey }),
  withdraw: (amount, requestKey) => request.post('/api/v1/wallet/withdraw', { amount, requestKey }),
  repay: (amount, requestKey) => request.post('/api/v1/wallet/repay', { amount, requestKey }),
};

// 结算页按比例步长计算本单最大合法抵扣积分数
const step = Math.max(1, Number(pointsPolicy.pointsPerYuan || 100));
const maxByAmount = Math.floor(afterCouponYuan * Number(pointsPolicy.maxDiscountRate || 0.2) * step);
const maxUsablePoints = Math.floor(Math.min(availablePoints, maxByAmount) / step) * step;"""))
    # ==================== 第 4 章 ====================
    add(("h1", "第 4 章 核心模块设计与实现"))

    add(("h2", "4.1 虚拟钱包 DDD 充血模型与并发防死锁"))
    add(("p", "虚拟钱包领域核心位于 elm_bk.wallet.domain.VirtualWallet。所有金额计算统一采用 BigDecimal（禁止 float/double 浮点误差），其中可用余额 balance、冻结货款 frozen、不可提现奖励 bonus 与欠款本金 debt 均严格保留 2 位小数，而逾期累计利息 interest 保留 8 位小数（RoundingMode.UNNECESSARY 构造校验），仅在展示或还款冲抵瞬间按 RoundingMode.HALF_UP 四舍五入至 2 位小数，消除多日小额计息过早截断导致的精度误差。"))
    fig(DIAG / "diag-wallet-class.png", "图 4-1 虚拟钱包 DDD 充血模型核心类图", 6.2)
    fig_pair(DIAG / "diag-wallet-recharge-withdraw-activity.png", "图 4-2 虚拟钱包充值返利与提现按比例回收奖励 UML 活动图",
             DIAG / "diag-wallet-overdraft-state.png", "图 4-3 会员透支借款状态机与 8 位小数计息/还款流转图")
    fig(DIAG / "diag-wallet-sequence.png", "图 4-4 订单双钱包原子支付、冻结解冻与取消退款时序图", 6.2)

    add(("p", "领域不变量与并发核心实现细节如下："))
    add(("bullets", [
        "1. 强不变量防线（VirtualWallet.verify）：每次领域状态变更结束均自检 balance >= 0、frozen >= 0、bonus >= 0、debt >= 0、interest >= 0 以及 bonus <= balance，确保任何路径下“不可提现奖励金”都不会超过当前账户总余额。",
        "2. 防薅羊毛回收公式：提现时首先算出可提现本金 principal = balance.subtract(bonus)；若 amount > principal 立即抛业务异常拒绝；随后按 reclaimed = bonus.multiply(amount).divide(principal, 2, RoundingMode.UP).min(bonus) 向上取整回收对应比例奖励金，再按向上取整费率扣减提现手续费。",
        "3. 严格防死锁双向加锁与重读：WalletService.payOrder() 与 refundOrder() 通过 WalletRepository.lockPair(a, b) 对两个钱包 ID 取 Math.min 与 Math.max 按升序执行 SELECT ... FOR UPDATE；在 MySQL 默认 REPEATABLE READ 隔离级别下，拿到行锁后必重新查询最新交易状态，防止并发重放读到过期一致性视图。",
        "4. 透支优先冲抵与先息后本：下单支付使用透支额度时记录 wallet_loan；若订单随后取消退款，WalletService.refundOrder() 先用退款额冲抵该笔订单关联的未还借款本金再退回现金与原抵扣奖励；主动还款时则先全额结清截至当日的 8 位小数利息，再按借款单主键顺序逐笔核销本金。",
    ]))

    add(("code", "VirtualWallet 充血模型核心方法实现（VirtualWallet.java 节选）", """public BigDecimal recharge(BigDecimal amount, WalletPolicy policy) {
    amount = positiveMoney(amount);
    BigDecimal reward = amount.compareTo(policy.rechargeThreshold()) >= 0
            ? amount.multiply(policy.rewardRate()).setScale(2, RoundingMode.DOWN) : money(BigDecimal.ZERO);
    balance = balance.add(amount).add(reward);
    bonus = bonus.add(reward);
    verify();
    return reward;
}

public Withdrawal withdraw(BigDecimal amount, WalletPolicy policy) {
    amount = positiveMoney(amount);
    BigDecimal principal = balance.subtract(bonus);
    if (amount.compareTo(principal) > 0) throw new APIException("可提现本金不足，奖励金和冻结资金不可提现");
    BigDecimal reclaimed = principal.signum() == 0 ? money(BigDecimal.ZERO)
            : bonus.multiply(amount).divide(principal, 2, RoundingMode.UP).min(bonus);
    BigDecimal fee = amount.multiply(policy.withdrawalFeeRate()).setScale(2, RoundingMode.UP).min(amount);
    balance = balance.subtract(amount).subtract(reclaimed);
    bonus = bonus.subtract(reclaimed);
    verify();
    return new Withdrawal(amount.subtract(fee), fee, reclaimed);
}

public Debit pay(BigDecimal amount, BigDecimal creditLimit, LocalDate today) {
    amount = positiveMoney(amount);
    BigDecimal borrowed = amount.subtract(balance).max(BigDecimal.ZERO);
    if (debt.add(borrowed).compareTo(creditLimit.max(debt)) > 0) throw new APIException("钱包余额与可用透支额度不足");
    BigDecimal usedBonus = amount.min(bonus);
    balance = balance.subtract(amount).max(BigDecimal.ZERO);
    bonus = bonus.subtract(usedBonus);
    if (borrowed.signum() > 0 && debt.signum() == 0) { debtSince = today; interestDate = today; }
    debt = debt.add(borrowed);
    verify();
    return new Debit(borrowed, usedBonus);
}

public void accrueInterest(WalletPolicy policy, LocalDate today) {
    if (debt.signum() == 0) return;
    LocalDate from = debtSince.plusDays(policy.graceDays());
    if (interestDate != null && interestDate.isAfter(from)) from = interestDate;
    long days = Math.max(0, ChronoUnit.DAYS.between(from, today));
    if (days > 0) {
        interest = interest.add(debt.multiply(policy.dailyInterestRate()).multiply(BigDecimal.valueOf(days))
                .setScale(8, RoundingMode.HALF_UP));
    }
    interestDate = today;
    verify();
}"""))

    add(("code", "WalletService 双向排序加锁与加锁后二次重读实现（WalletService.java 节选）", """@Transactional
public void payOrder(long userId, long businessId, long orderId, BigDecimal amount) {
    if (amount.signum() == 0) return;
    long buyerId = wallets.ensure("USER", userId);
    long sellerId = wallets.ensure("BUSINESS", businessId);
    var pair = wallets.lockPair(buyerId, sellerId); // 内部严格按 min(id), max(id) 升序加 FOR UPDATE 行锁
    var buyer = pair.stream().filter(w -> w.getId() == buyerId).findFirst().orElseThrow();
    var seller = pair.stream().filter(w -> w.getId() == sellerId).findFirst().orElseThrow();
    String key = "ORDER:" + orderId;
    var previous = wallets.findLocked(key);
    if (previous != null) {
        if (previous.amount().compareTo(amount) != 0) throw new APIException("订单支付信息不一致");
        return;
    }
    buyer.accrueInterest(policy(), LocalDate.now());
    var debit = buyer.pay(amount, creditLimit(userId), LocalDate.now());
    if (debit.borrowed().signum() > 0) {
        wallets.openLoan(buyerId, key, debit.borrowed(), buyer.getDebtSince().plusDays(policy().graceDays()), policy().dailyInterestRate());
    }
    seller.receiveFrozen(amount);
    wallets.save(buyer);
    wallets.save(seller);
    wallets.record(key, "PAYMENT", buyerId, sellerId, amount, BigDecimal.ZERO, debit.bonus(), debit.borrowed(), orderId, "FROZEN");
}"""))

    fig_pair(SCRN / "ui-assets-hub.png", "图 4-5 顾客端“钱包与优惠”统一资产聚合入口实景",
             SCRN / "ui-wallet-customer.png", "图 4-6 顾客端“我的钱包”初始状态与透支借款面板实景")
    fig_pair(SCRN / "ui-wallet-recharge-done.png", "图 4-7 顾客端执行满 1000 元充值后返利 100 元奖励金实时状态",
             SCRN / "ui-wallet-withdraw-preview.png", "图 4-8 顾客端选择模拟提现时实时预估到账、手续费与奖励回收提示")
    fig_pair(SCRN / "ui-wallet-overdraft-repay.png", "图 4-9 顾客端透支归还交互与借款记录筛选实景",
             SCRN / "ui-wallet-merchant.png", "图 4-10 商家端“店铺资金账户”实景（待收货冻结货款与可提现余额）")

    add(("h2", "4.2 积分批次账务、商城兑换与忠诚度营销"))
    add(("p", "积分系统由 PointsService、PointsQueryService、PointsMallService、PointsEventService 及 PointsScheduler 协同构成，并与 Loyalty 模块（MembershipService、MembershipPurchaseService、MarketingService、LoyaltyNotificationService）深度配合，形成完整的获取—抵扣—兑换—过期—营销闭环。"))
    fig(DIAG / "diag-points-class.png", "图 4-11 积分管理、会员营销与异步缓存协同核心类图", 6.2)
    fig_pair(DIAG / "diag-points-fifo-activity.png", "图 4-12 积分批次 FIFO 临近过期优先抵扣与退款回滚 UML 活动图",
             DIAG / "diag-points-expiry-activity.png", "图 4-13 积分定时过期清理与多通道临近到期预警活动图")
    fig_pair(DIAG / "diag-points-mall-sequence.png", "图 4-14 积分商城原子兑换与地址快照时序图",
             DIAG / "diag-loyalty-promotion-activity.png", "图 4-15 付费会员续费、月度抽奖防超发与组合促销活动图")

    add(("bullets", [
        "1. FIFO 批次消耗与防退款刷延寿：PointsService.useForOrder() 校验抵扣积分必须为 pointsPerYuan（默认 100）整数倍且不超订单 maxDiscountRate（默认 20%），随后严格按 WHERE expires_at > NOW() AND remaining > 0 ORDER BY expires_at ASC, id ASC 顺序逐批扣减，并记录 points_allocation。取消订单退款时遍历原分配记录：若原批次未过期则直接恢复 remaining（过期时间不变）；若已过期则不再复活分值。",
        "2. 订单冻结奖励与收货解冻：顾客支付订单后，Outbox 事件异步生成 points_frozen_reward；顾客在积分中心可实时看到冻结积分；确认收货时 OrderSettlementService 调用 settleReward(..., true) 将冻结奖励解冻转为可用批次；若取消订单则调用 settleReward(..., false) 写入 REVOKE 流水并删除冻结记录。",
        "3. 积分商城幂等原子兑换：PointsMallService.redeem() 强制校验收货地址确属当前下单用户且未被删除，然后通过 WHERE id = ? AND enabled = TRUE AND stock >= 1 原子扣减库存，按 FIFO 消耗可用积分并落库不可变收货地址快照，同时依靠 uk_redemption_request(user_id, request_key) 阻断重复扣分。",
        "4. 会员权益、抽奖与组合促销：会员付费开通/续费保留最高有效等级并叠加周期，借助 loyalty_reward_claim 保证白银(50)/黄金(100)/钻石(200)一次性等级赠分与年度生日奖励不重复领取；月度抽奖通过行锁用户资产并统计 month_key 已抽次数杜绝并发超发；多条件组合促销按 priority DESC 匹配会员等级、订单实付区间与限定菜品列表，同步在首页横幅与活动页动态展示。",
    ]))

    add(("code", "积分 FIFO 扣减、退款按原效期回滚与冻结奖励解冻源码（PointsService.java 节选）", """@Transactional
public BigDecimal useForOrder(long userId, long orderId, int amount, BigDecimal payable) {
    var policy = policy();
    if (amount < 0 || amount % policy.pointsPerYuan() != 0) throw new APIException("抵扣积分必须是兑换比例的整数倍");
    BigDecimal discount = BigDecimal.valueOf(amount).divide(BigDecimal.valueOf(policy.pointsPerYuan()), 2, RoundingMode.DOWN);
    if (discount.compareTo(payable.multiply(policy.maxDiscountRate())) > 0) throw new APIException("超过本单积分抵扣上限");
    if (amount > 0) consume(userId, amount, "ORDER:" + orderId, "订单支付积分抵扣");
    return discount;
}

@Transactional
public void refundOrder(long userId, long orderId, int legacyPoints) {
    lockAndExpire(userId);
    String reference = "ORDER:" + orderId;
    if (points.operation(userId, "REFUND", reference) != null) return;
    var allocations = points.allocations(userId, reference);
    int restored = 0;
    for (var batch : allocations) {
        if (batch.expiresAt().isAfter(LocalDateTime.now())) {
            points.change(batch.id(), batch.remaining());
            restored += batch.remaining();
        }
    }
    points.log(userId, "REFUND", reference, restored, "订单退款；已过有效期的抵扣积分不恢复");
    cache.evict(userId);
}"""))

    fig_pair(SCRN / "ui-points-center.png", "图 4-16 顾客端“我的积分”中心实景（总分/冻结分/可用分与规则）",
             SCRN / "ui-points-checkin-batches.png", "图 4-17 顾客端每日签到入账与多来源积分批次有效期列表实景")
    fig_pair(SCRN / "ui-points-redeem-done.png", "图 4-18 顾客端积分商城兑换实物礼品与地址快照历史记录实景",
             SCRN / "ui-home-promotions.png", "图 4-19 首页顶部积分促销活动实时横幅展示实景")
    fig_pair(SCRN / "ui-promotions-catalog.png", "图 4-20 积分促销活动中心与限定商品一键购买实景",
             SCRN / "ui-membership-lottery.png", "图 4-21 会员中心付费开通续费与月度概率抽奖实景")
    fig_pair(SCRN / "ui-membership-birthday.png", "图 4-22 会员中心个人生日绑定与年度专属奖励领取状态实景",
             SCRN / "ui-business-detail-cart.png", "图 4-23 顾客端店铺菜品浏览与购物车加购实景")
    fig_pair(SCRN / "ui-checkout-points-wallet.png", "图 4-24 结算页默认开启积分整步长抵扣与钱包支付实景",
             SCRN / "ui-checkout-cash-only.png", "图 4-25 结算页取消勾选积分抵扣（切换为纯现金/钱包支付）对比实景")
    fig_pair(SCRN / "ui-order-list-customer.png", "图 4-26 顾客端历史订单列表与多状态标签实景",
             SCRN / "ui-order-detail-customer.png", "图 4-27 顾客端订单详情、积分抵扣明细与配送状态实景")
    fig_pair(SCRN / "ui-customer-cart.png", "图 4-28 顾客端独立购物车与多商家分单结算界面实景",
             SCRN / "ui-customer-favorites.png", "图 4-29 顾客端我的收藏列表实景（由登录态确定归属）")

    add(("h2", "4.3 高可用中间件：Redis Cache-Aside 与 RabbitMQ Outbox"))
    add(("p", "针对高并发积分账户查询与大促异步发奖需求，系统可选开启 Redis（app.integrations.redis.enabled=true）与 RabbitMQ（app.integrations.rabbitmq.enabled=true），且在关闭或基础设施故障时保持 100% 业务可用："))
    add(("bullets", [
        "1. Redis 版本化 Cache-Aside：PointsCache 为用户积分账户维护版本组合键 points:account:{userId}:{userVer}:{policyVer}，TTL 上限 30 秒且不晚于最早批次过期时间。写事务中通过 TransactionSynchronizationManager.afterCommit() 在提交后才调用 INCR 递增版本号；读取回填前先记录 version，写入前复检 !version.equals(version(userId)) 则放弃回填，彻底杜绝并发读写脏缓存。",
        "2. RabbitMQ 持久拓扑与死信保底：PointsMessagingTopology 声明持久化 Topic Exchange（eleme.points.exchange）、持久化主队列（eleme.points.queue，启用 Publisher Confirms 与 mandatory=true）以及死信交换机/死信队列（eleme.points.dlq）。消费者处理异常拒绝消息时不直接无限重入主队列，而是路由至死信队列并记录 last_error 供后台重试。",
        "3. 30 秒熔断器与 Outbox 轮询兜底：当 RabbitMQ Broker 断连或发布超时，PointsEventService 自动进入 30 秒熔断保护期跳过同步阻塞等待，此时事件已安全持久化在本地 MySQL points_event(status='PENDING') 中，PointsScheduler 定时轮询直接接管补偿发奖；待 MQ 恢复后自动重连恢复实时异步投递，且消费者入口以 FOR UPDATE 锁定事件行并复查订单未被取消/退款，彻底杜绝重复入账或退款后补发。",
    ]))

    add(("code", "Redis 版本化 Cache-Aside 与事务提交后失效实现（PointsCache.java 节选）", """public void put(long userId, String version, PointsService.Snapshot snapshot) {
    if (version == null) return;
    try {
        long ttl = 30;
        for (var batch : snapshot.batches())
            ttl = Math.min(ttl, Duration.between(LocalDateTime.now(), batch.expiresAt()).getSeconds());
        for (var batch : snapshot.frozenBatches())
            ttl = Math.min(ttl, Duration.between(LocalDateTime.now(), batch.expiresAt()).getSeconds());
        if (ttl <= 0 || !version.equals(version(userId))) return; // 版本已被并发写更新则放弃回填
        redis.opsForValue().set("points:account:" + userId + ":" + version,
                json.writeValueAsString(snapshot), Duration.ofSeconds(ttl));
    } catch (Exception exception) { log.debug("积分缓存写入失败", exception); }
}

public void evict(long userId) { afterCommit(() -> increment("points:version:" + userId)); }"""))

    add(("h2", "4.4 运营配置中心与四端协同管理后台"))
    add(("p", "为满足任务书“规则非固定、应具备动态配置能力”及全角色闭环协同要求，系统为管理员打造了 /admin/evolution（核心演进规则）与 /admin/loyalty（会员营销与通知治理）两大后台模块，并与原有的顾客、商家、骑手、管理员日常页面形成完整四端联动："))
    fig_pair(SCRN / "ui-admin-evolution-wallet.png", "图 4-30 运营中心：虚拟钱包返利门槛、提现费率与透支计息参数配置",
             SCRN / "ui-admin-evolution-points.png", "图 4-31 运营中心：积分全局抵扣规则、规则 CRUD 与商品管理")
    fig_pair(SCRN / "ui-admin-evolution-events.png", "图 4-32 运营中心：Outbox 异步积分事件状态监控与人工重试面板",
             SCRN / "ui-admin-evolution-monitor.png", "图 4-33 运营中心：API 实时指标监控表格与告警阈值编辑")
    fig_pair(SCRN / "ui-admin-loyalty-membership.png", "图 4-34 忠诚度后台：白银/黄金/钻石三级会员费率、额度与倍率配置",
             SCRN / "ui-admin-loyalty-lottery.png", "图 4-35 忠诚度后台：月度抽奖万分比概率奖池配置页面")
    fig_pair(SCRN / "ui-admin-loyalty-promo.png", "图 4-36 忠诚度后台：多条件组合促销活动管理页面",
             SCRN / "ui-admin-loyalty-warnings.png", "图 4-37 忠诚度后台：积分到期提前预警天数与 SMTP 邮件通道配置")
    fig_pair(SCRN / "ui-admin-home.png", "图 4-38 管理员工作台首页与治理导航实景",
             SCRN / "ui-admin-users.png", "图 4-39 管理员账号权限与启用状态治理实景")
    fig_pair(SCRN / "ui-admin-businesses.png", "图 4-40 管理员入驻商家信息管理实景",
             SCRN / "ui-admin-riders.png", "图 4-41 管理员骑手资质审核与运力管理实景")
    fig_pair(SCRN / "ui-merchant-business.png", "图 4-42 商家端店铺经营中心与多模块入口实景",
             SCRN / "ui-merchant-orders.png", "图 4-43 商家端订单接单、制作与出餐流转实景")
    fig_pair(SCRN / "ui-merchant-reviews.png", "图 4-44 商家端顾客评价查看与互动实景",
             SCRN / "ui-rider-dashboard.png", "图 4-45 骑手端待抢单与配送任务实时工作台实景")
    fig_pair(SCRN / "ui-customer-notifications.png", "图 4-46 顾客端消息中心（含积分临近过期站内提醒）实景",
             SCRN / "ui-customer-profile.png", "图 4-47 顾客端个人中心与钱包优惠/主题入口实景")
    fig_pair(SCRN / "ui-customer-preferences.png", "图 4-48 顾客端主题皮肤与消费偏好设置实景",
             SCRN / "ui-login-page.png", "图 4-49 全端统一登录页（含角色选择与后端端校验）实景")
    fig(SCRN / "ui-customer-aichat.png", "图 4-50 顾客端 AI 智能客服与菜品推荐助手实景", 3.1)

    add(("h2", "4.5 可扩展 API 监控告警与独立 SimpleHttpServer"))
    add(("p", "参考《设计模式之美》中“非侵入式采集 + 可扩展告警规则与通知通道 + 独立只读进程展示”的经典架构思想，我们在 elm_bk.monitoring 包下完整实现了生产级 API 运行监控系统："))
    fig(DIAG / "diag-monitoring-class.png", "图 4-51 API 运行监控与可扩展告警模块核心类图", 6.2)
    fig(DIAG / "diag-monitoring-pipeline.png", "图 4-52 API 监控采集、告警评估与独立 HTTP 服务架构图", 6.2)
    add(("bullets", [
        "1. 路由模板去参聚合：ApiMetricsFilter 拦截全站请求，优先通过 HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE 提取 REST 模板路径（如将 /api/v1/wallet/business/12 聚合为 GET /api/v1/wallet/business/{businessId}），对于未匹配到路由的异常探测统一归并至 /api/UNMATCHED，避免恶意 URL 扫描撑爆内存中的 ConcurrentHashMap。",
        "2. 60 秒 NavigableMap 滑动窗口：ApiMetrics 为每个接口模板维护 NavigableMap<Long, Bucket> buckets（每桶对应 1 个自然秒），通过 synchronized 轻量窗口同步累加请求数、总耗时、>=400 错误数并及时清理超过 60 秒的过期桶，按当前窗口实时计算瞬时 TPS、60 秒平均 TPS、平均延迟与错误率。",
        "3. CAS 冷却防告警风暴与多通道隔离：MonitoringService 每 5 秒评估全部启用规则，命中阈值时使用 lastSent.putIfAbsent / replace CAS 原子更新最近告警时间戳，确保同一 (endpoint, metric) 在 cooldownSeconds 冷却期内只发送一次；随后循环调用所有 AlertChannel（日志、管理员 type=7 站内信、SMTP 邮件），单通道异常由 try-catch 捕获记录而不影响其余通道。",
        "4. 独立端口 SimpleHttpServer：在 app.monitoring.server.enabled=true 时使用 JDK 自带 com.sun.net.httpserver.HttpServer 绑定至 127.0.0.1:8888（守护线程池 2 线程隔离），对外暴露 /apistat（纯静态单页 HTML + 内嵌 SVG 柱状趋势图、自动 3 秒轮询）与 /apistat/data（JSON 实时看板数据），即便业务 Tomcat 线程高压也依然保持响应流畅。",
    ]))

    add(("code", "API 60 秒滑动窗口与独立端口服务核心源码（ApiMetrics.java & SimpleHttpServer.java 节选）", """// ApiMetrics.Window：60 秒滑动桶统计与自动淘汰
synchronized Snapshot snapshot(String endpoint, long second) {
    buckets.headMap(second - 60, false).clear();
    long count = 0, failed = 0, nanos = 0, peak = 0;
    List<Long> history = new ArrayList<>();
    for (long tick = second - 60; tick < second; tick++) {
        var bucket = buckets.get(tick);
        long value = bucket == null ? 0 : bucket.count;
        history.add(value);
        count += value;
        if (bucket != null) { failed += bucket.errors; nanos += bucket.nanos; }
        peak = Math.max(peak, value);
    }
    var previous = buckets.get(second - 1);
    return new Snapshot(endpoint, total, errors, previous == null ? 0 : previous.count, peak,
            count / 60.0, count == 0 ? 0 : failed / (double) count,
            count == 0 ? 0 : nanos / 1000000.0 / count, history);
}

// SimpleHttpServer：绑定 127.0.0.1:8888 提供只读 /apistat 与 /apistat/data
server = HttpServer.create(new InetSocketAddress(host, port), 32);
server.createContext("/apistat", exchange -> {
    if (!"GET".equals(exchange.getRequestMethod())) respond(exchange, 405, "text/plain", ...);
    else if ("/apistat/data".equals(exchange.getRequestURI().getPath()))
        respond(exchange, 200, "application/json", json.writeValueAsBytes(monitoring.dashboard()));
    else if ("/apistat".equals(exchange.getRequestURI().getPath()))
        respond(exchange, 200, "text/html", page);
});"""))

    fig_pair(SCRN / "ui-apistat-overview.png", "图 4-53 独立监控页 127.0.0.1:8888/apistat 顶部实时概览与路由汇总表实景",
             SCRN / "ui-apistat-chart.png", "图 4-54 独立监控页 /apistat 路由 TPS / 延迟实时图表可视化实景")
    fig_pair(SCRN / "ui-apistat-alerts.png", "图 4-55 独立监控页 /apistat 底部告警触发记录面板实景",
             SCRN / "ui-admin-notifications.png", "图 4-56 管理员登录站内信收件箱收到的真实 API 告警消息 (type=7) 实景")
    fig(DIAG / "ev-smtp-alert-mail.png", "图 4-57 真实捕获的 SMTP API 告警邮件渲染凭证（mailbox.jsonl 原始报文解码）", 6.2)
    # ==================== 第 5 章 ====================
    add(("h1", "第 5 章 全层次测试验证、真实联调与故障容错验收"))

    add(("h2", "5.1 验证体系与真实基础设施说明"))
    add(("p", "为克服单纯依赖 H2 内存数据库与 Mock 桩无法发现 MySQL 行锁顺序死锁、TIMESTAMP/DATE 时区映射偏差以及真实 Redis/RabbitMQ 断连重放问题的工程盲区，我们建设了从底层单测到真实中间件联调、真实浏览器端到端验收以及极端故障注入的 6 层质量防线："))
    fig(DIAG / "diag-test-summary.png", "图 5-1 全层次自动化测试、真实中间件联调与容错验收总览", 6.2)
    add(("callout", "关于无 Docker 原生等价环境联调说明",
         "因当前宿主机操作账户尚未加入 docker 用户组，未直接运行 docker compose up；我们严格按照 docker-compose.demo.yml 完全一致的网络端口与拓扑，在宿主机原生拉起 MySQL 8.0.46、Redis 6.0.16、RabbitMQ 4.1.8、本地 SMTP 服务与 Chrome 无头浏览器完成了全部真实服务测试、端到端验收与故障注入实验（Redis 6.0.16 与 Compose 定义的 Redis 7.4 在本系统所用的 string/incr/TTL 指令集上行为完全兼容）。"))

    add(("h2", "5.2 后端、前端与真实基础设施自动化测试结果"))
    add(("table",
         ["测试层级 / 执行命令", "运行环境与测试规模", "实测结果（全部通过）", "重点验证范围"],
         [
             ["后端默认回归套件 (./mvnw test)", "JDK 17 + H2 + MockMvc（58 个测试类，关闭独立监控端口）", "运行 398 项：394 通过，0 失败，0 错误（4 项原生基础设施测试按条件跳过）", "VirtualWallet 领域算术与不变量、积分 FIFO 批次与退款、订单结算回滚、监控滑动窗口、认证与接口契约"],
             ["真实服务全链路套件 (scripts/test-native-services.sh)", "ELEME_NATIVE_TESTS=true + 真实 MySQL 8.0.46 + Redis 6.0.16 + RabbitMQ 4.1.8", "79 / 79 全部通过（EvolutionJourney 36 + OrderNameSnapshot 39 + NativeInfrastructure 4）", "真实 InnoDB 行锁并发抢单与并发抽奖限额、跨表事务回滚、RabbitMQ 死信队列确认、Redis 版本缓存失效"],
             ["前端单元测试与构建 (npm test & npm run build)", "Node v22 原生测试运行器 + Vue CLI 生产构建", "243 / 243 全部通过，生产打包成功（0 错误）", "接口契约清理、路由角色守卫、积分整百步长计算、钱包与支付联动、忠诚度视图逻辑、主题变量约束"],
             ["仓库规范与架构防退化扫描", "scripts/check-repository.mjs & scripts/check-architecture.sh", "仓库检查通过 + 18 / 18 架构规则通过", "文档链接有效性、Compose 挂载与可移植路径、禁止伪造本地数据、禁止硬编码测试用户与魔法状态码"],
         ]))

    fig_pair(DIAG / "ev-test-backend-mvn.png", "图 5-2 后端 Maven 全量回归测试实录（398 项运行 0 失败）",
             DIAG / "ev-test-frontend-node.png", "图 5-3 前端 243 项单元测试与生产打包实录")
    fig_pair(DIAG / "ev-test-native-infra.png", "图 5-4 真实 MySQL/Redis/RabbitMQ 79 项全链路与 7 项故障注入实录",
             DIAG / "ev-mysql-ledger-audit.png", "图 5-5 联调后直接查询 MySQL 8.0.46 账务表的真实落库核账实录")

    add(("h3", "5.2.1 后端核心单元、并发与事务回滚测试用例明细（18 项代表性用例）"))
    add(("table",
         ["用例编号", "所属测试类 / 领域", "前置条件与测试输入步骤", "预期结果与实测状态"],
         [
             ["BE-WL-01", "VirtualWalletDomainTest / 充值返利", "构造默认策略（满1000赠10%），先后充值 500.00 与 1000.00", "500元不返利(bonus=0)；1000元返利100.00，余额1600.00且verify()通过"],
             ["BE-WL-02", "VirtualWalletDomainTest / 提现防薅", "钱包余额1100.00（含100.00奖励金），先请求提现1050.00再请求提现500.00", "提现1050抛“可提现本金不足”；提现500按比例回收50.00奖励金并扣50.00手续费"],
             ["BE-WL-03", "VirtualWalletDomainTest / 订单支付", "会员可用额度1000，余额30.00（含10.00奖励金），支付订单金额100.00", "优先扣光30.00余额（含10.00 bonus），透支借款70.00，记录debtSince=today"],
             ["BE-WL-04", "VirtualWalletDomainTest / 逾期计息", "存在1000.00欠款，分别在第30天（免息边界）与第35天调用accrueInterest", "第30天interest=0.00000000；第35天精准按5天*0.0005累加2.50000000（8位精度）"],
             ["BE-WL-05", "VirtualWalletDomainTest / 还款先息后本", "待还本金100.00、利息2.50、奖励金20.00，本金150.00；尝试用奖励金还款并部分还50.00", "先全额结清2.50利息，剩余47.50冲减本金至52.50；超本金还款被拦截"],
             ["BE-WL-06", "EvolutionJourneyTest / 并发防死锁", "两个钱包互相并发转账支付与退款，并同时触发同一订单completeOrder与cancelOrder", "lockPair(minId,maxId)无死锁；拿到锁后二次findLocked()确保状态只流转一次"],
             ["BE-WL-07", "WalletServiceTest / 幂等键保护", "同一requestKey先提交充值100，随后用同key提交充值200", "首次成功入账；同金额重放幂等返回当前快照；不同金额同key抛出冲突异常"],
             ["BE-PT-01", "PointsServiceTest / FIFO批次扣减", "先后写入3天过期(100分)与30天过期(200分)两批积分，下单抵扣150分", "先扣光3天过期批次100分，再从30天批次扣50分，points_allocation记录两条明细"],
             ["BE-PT-02", "PointsServiceTest / 退款防延寿", "承接上例，分别模拟3天批次过期前取消订单与过期后取消订单", "未过期时原批次恢复100分；已过期后3天批次不复活，仅恢复有效批次50分"],
             ["BE-PT-03", "PointsServiceTest / 整步长与上限", "订单实付100元（上限20%=2000分），请求抵扣150分或3000分", "150分非100整数倍被拒；3000分超20%上限被拒；2000分成功抵扣20.00元"],
             ["BE-PT-04", "PointsMallServiceTest / 防超卖与地址", "库存为1时2线程并发兑换；并用他人的addressId提交兑换请求", "仅1个线程stock>=1更新成功；传入他人addressId立即被拒绝，地址快照准确保存"],
             ["BE-PT-05", "PointsServiceTest / 定时过期清理", "插入过期时间戳为1小时前的批次与冻结奖励，触发expire(userId)", "自动扣减为0并记录EXPIRE流水，同时事务提交后清除Redis缓存"],
             ["BE-LY-01", "EvolutionJourneyTest / 会员续费等级", "用户已为DIAMOND剩10天，购买SILVER 30天", "会员等级保持最高的DIAMOND不降级，有效期在原剩余时间上正确累加"],
             ["BE-LY-02", "EvolutionJourneyTest / 一次性与生日奖", "重复购买同等级会员并同年两次调用birthdayReward", "loyalty_reward_claim唯一键拦截，等级赠分与年度生日礼均只发放一次"],
             ["BE-LY-03", "EvolutionJourneyTest / 月度抽奖并发", "月度限额2次，6个并发线程使用不同requestKey同时抽奖", "锁user_asset行串行校验当月已抽次数，最终精确成功2次、拒绝4次"],
             ["BE-LY-04", "MarketingServiceTest / 组合促销", "配置两个时间重叠但优先级不同的满额促销与指定菜品促销", "严格按priority DESC匹配符合等级、实付区间与foodIds的高优促销倍率"],
             ["BE-MN-01", "MonitoringServiceTest / 冷却与扩展", "模拟TPS超阈值触发告警，随后10秒冷却期内再次评估并注入故障通道", "冷却期内仅触发1次告警不刷屏；一个AlertChannel抛异常不影响其余通道发送"],
             ["BE-TX-01", "OrderSettlementRollbackTest / 原子回滚", "在settlePayment事务末尾模拟数据库异常中断", "订单、商家冻款、买家余额、借款、积分批次与Outbox事件全量回滚零残留"],
         ]))

    add(("h3", "5.2.2 前端单元测试与契约安全测试用例明细（12 项代表性用例）"))
    add(("table",
         ["用例编号", "前端测试套件", "验证内容与输入场景", "预期结果与实测状态"],
         [
             ["FE-01", "accountApi / authContract", "验证账号查询与登录请求携带所选登录端role并交给后端校验", "无条件放行漏洞已清除，登录契约严格匹配（PASS）"],
             ["FE-02", "apiContractCleanup", "扫描全部生产源码是否仍调用已废弃的GET写接口或伪造取消接口", "零违规调用，全部通过统一API契约转发（PASS）"],
             ["FE-03", "orderStatusAndAssets", "检查订单页不再直接比较魔法数字状态码，使用统一状态映射", "语义清晰且多状态显示与操作按钮映射准确（PASS）"],
             ["FE-04", "pointsDeductionCalc", "给定不同订单金额、可用积分、pointsPerYuan与maxDiscountRate", "自动按step向下取整计算合法最大抵扣分值，不超过可用上限（PASS）"],
             ["FE-05", "walletPreviewMath", "在前端充值/提现面板模拟不同本金与bonus组合计算预估回收", "与后端VirtualWallet.withdraw向上取整回收逻辑保持一致（PASS）"],
             ["FE-06", "merchantIsolation", "检查商家页面及导航栏不存在跨端切换按钮，失效时不误跳用户端", "严格跳回商家登录上下文（PASS）"],
             ["FE-07", "userIdZeroTrust", "扫描普通用户页面与通知/收藏/地址请求是否客户端伪传userId", "全部改为由JWT登录态在服务端推导currentUserId（PASS）"],
             ["FE-08", "adminErrorBoundary", "模拟管理端接口返回500或业务失败时的前端UI状态处理", "保留错误提示，绝不伪造本地成功数据翻转状态（PASS）"],
             ["FE-09", "themeCssVariables", "扫描全量Vue组件样式是否硬编码平台蓝而非使用主题CSS变量", "light / warm / mint 三套皮肤切换一致性校验通过（PASS）"],
             ["FE-10", "loyaltyViewLogic", "校验会员权益展示、抽奖配额禁用态与促销商品跳转参数传递", "状态计算准确、无配额时禁用重复提交（PASS）"],
             ["FE-11", "routeRoleGuard", "验证Router守卫对meta.role（user/merchant/rider/admin）的拦截逻辑", "跨端路由被精准拦截并重定向至对应门户（PASS）"],
             ["FE-12", "productionBuildCheck", "执行npm run build全量编译打包并检查chunk与资源完整性", "所有视图与静态资源无警告报错完整产出dist（PASS）"],
         ]))

    add(("h2", "5.3 Playwright 真实浏览器端到端验收（11 项全通过）"))
    add(("p", "使用真实 Chrome 浏览器与 Playwright 驱动导入完整演示种子库后的线上全栈运行态，执行 11 项覆盖四端交互与落库核账的端到端验收用例："))
    add(("table",
         ["编号", "端到端验收场景", "浏览器操作与 API/DB 核验步骤", "实测验收结果"],
         [
             ["E2E-01", "四端角色登录与路由边界", "分别以 demo_user、demo_merchant、demo_rider、demo_admin 登录并尝试访问跨端路由", "四端各自顺利登录进入对应门户；顾客尝试打开 /admin/evolution 被守卫重定向拦截"],
             ["E2E-02", "充值返利与提现回收前端联动", "在 /wallet 充值 1000 元确认后切换至提现输入 200 元", "余额实时增至 1100 元（含 100 bonus），提现预览精准展示手续费与按比例回收奖励金额"],
             ["E2E-03", "付费会员续费与一次性赠分", "在 /membership 连续点击开通并同 requestKey 重放请求", "有效期成功累加，仅首次达级发放对应等级奖励分，重放请求不重复扣款或发奖"],
             ["E2E-04", "月度概率抽奖与实时记录", "在 /membership 点击抽奖按钮并查询抽奖历史与积分余额", "剩余抽奖次数实时减 1，中奖记录立即刷新且积分余额同步增加"],
             ["E2E-05", "促销选购 + 积分抵扣 + 透支支付", "从首页促销横幅进入 /promotions 点击立即购买，勾选积分抵扣并使用钱包支付", "订单提交成功，买家钱包扣款（含可用额度借款），商家 /merchant/wallet 显示待收货冻结货款"],
             ["E2E-06", "商家出餐 + 骑手送达 + 顾客收货", "商家端接单出餐、骑手端接单送达、顾客点击确认收货", "确认收货瞬间商家冻结货款转入可提现余额，顾客冻结消费积分转入可用批次"],
             ["E2E-07", "订单评价奖励经 RabbitMQ 异步入账", "顾客提交已完成订单评价后刷新积分中心", "评价写入 Outbox 经真实 RabbitMQ 队列消费入账 +10 分且状态变为 DONE"],
             ["E2E-08", "已支付订单取消全量回滚", "新建订单钱包支付后立即取消订单，核查钱包、借款单、积分与冻款", "商家冻款清零，买家先冲抵借款后退回余额，抵扣积分按原有效期退回，冻结奖励撤销"],
             ["E2E-09", "积分商城幂等兑换与地址校验", "在 /points 选择环保餐具套装提交兑换并核对历史快照", "商品库存减 1，扣减 200 分，兑换记录准确保存收货人/手机/详细地址快照"],
             ["E2E-10", "后台规则配置实时生效校验", "管理员在 /admin/evolution 与 /admin/loyalty 修改阈值/促销/奖池并保存刷新", "MySQL platform_policy 与策略表持久化更新，再次打开页面与顾客端规则即时同步"],
             ["E2E-11", "低阈值压测触发多通道真实告警", "调低 TPS/ERROR_RATE 阈值并并发压测 4 秒，同步检查 /apistat、管理站内信与 SMTP 邮箱", "/apistat 渲染峰值图表与告警记录，管理员站内信收到 type=7 通知，mailbox.jsonl 捕获真实 UTF-8 邮件"],
         ]))

    add(("h2", "5.4 中间件故障注入与灾备恢复验证（7 项全通过）"))
    add(("p", "通过真实进程级启停 Redis 与 RabbitMQ 以及重启后端 Java 服务，验证系统在基础设施异常情况下的降级保底与幂等防重放能力："))
    add(("table",
         ["故障场景编号", "故障注入操作与验证步骤", "观测到的系统容错与恢复行为"],
         [
             ["FI-01 Redis 宕机降级", "运行态强行停止 redis-server 进程，随后立即访问 /api/v1/points/me 并领取生日奖励", "PointsCache 捕获 RedisConnectionFailureException 并回源 MySQL，前端查询与奖励入账零报错"],
             ["FI-02 Redis 重启自愈", "重新拉起 redis-server 并先在数据库产生一笔积分变动，再发起查询请求", "首次查询自动回源并依据最新版本号向 Redis 重建最新快照，无旧值污染"],
             ["FI-03 RabbitMQ 宕机降级", "停止 RabbitMQ Broker 后触发每日签到 /api/v1/points/check-in", "投递异常触发 30 秒熔断保护，Outbox 事件安全落库 PENDING，PointsScheduler 定时轮询保底完成发奖"],
             ["FI-04 RabbitMQ 恢复重连", "重新启动 RabbitMQ Broker 后观察应用日志与后续签到事件", "Spring AMQP 监听容器在重连退避窗口后自动恢复连接并恢复毫秒级异步消费"],
             ["FI-05 持久化消息抗重启", "停止消费者时向持久化队列投递 NATIVE_DURABLE 消息，随后重启 RabbitMQ 进程", "持久化交换机与队列完整保留磁盘消息，重启后队列深度未归零"],
             ["FI-06 应用重启精确一次消费", "重新启动后端应用进程并检查历史会员状态与积压持久化消息消费情况", "应用重启后直接从 MySQL 恢复会员状态，积压 AMQP 消息被顺利消费且仅入账一次"],
             ["FI-07 重放消息防重复入账", "人工向队列重复投递已标记为 DONE 的同一 event_key 消息", "消费者锁定 points_event 行检测到 status == DONE，直接幂等确认跳过，积分零重复发放"],
         ]))

    # ==================== 第 6 章 ====================
    add(("h1", "第 6 章 部署与运维指南"))

    add(("h2", "6.1 Docker Compose 一键演示部署与原生拓扑对照"))
    add(("p", "项目根目录提供完整的 docker-compose.demo.yml 七容器编排文件（mysql、migrate、redis、rabbitmq、mailpit、backend、frontend），所有宿主机暴露端口默认绑定本地回环 127.0.0.1，且强制校验强随机 JWT_SECRET，避免弱默认密钥或公网裸露风险。"))
    fig(DIAG / "diag-deploy-topology.png", "图 6-1 Docker Compose 七容器编排与宿主机原生等价联调部署拓扑图", 6.2)
    fig(DIAG / "ev-compose-yaml-overview.png", "图 6-2 docker-compose.demo.yml 七容器健康探测与启动依赖链路", 6.2)
    add(("code", "标准一键演示部署与健康核验命令", """# 1. 拉取演进主分支代码
git clone --branch main https://github.com/Fwlyii/eleme-platform-evolution.git
cd eleme-platform-evolution

# 2. 生成本地强随机 JWT_SECRET 与初始演示密钥（写入 .env，已配置 .gitignore 忽略）
bash scripts/ensure-demo-env.sh

# 3. 编排启动完整演示环境（migrate 自动完成初始化与 001~008 迁移后退出）
docker compose -f docker-compose.demo.yml up -d --build
docker compose -f docker-compose.demo.yml ps -a"""))

    add(("table",
         ["服务 / 演进功能入口", "Compose 默认映射地址", "无 Docker 原生等价端口", "核心用途与安全说明"],
         [
             ["顾客 / 商家 / 骑手 / 管理端前端", "http://localhost:18081/index", "http://127.0.0.1:28081/index", "Nginx / Node 托管 Vue 3 产物，同源反代 /api 与 /ws"],
             ["后端核心 API 与 Swagger", "http://localhost:18080/swagger-ui/index.html", "http://127.0.0.1:28080/swagger-ui/index.html", "Spring Boot 3 业务服务，包含全部核心与扩展接口"],
             ["独立 API 监控看板", "http://127.0.0.1:8888/apistat", "http://127.0.0.1:28888/apistat", "内嵌 SimpleHttpServer，只读输出表格、SVG 趋势图与告警历史"],
             ["Mailpit 告警演示收件箱", "http://localhost:18025", "本地 SMTP 端口 21025 (mailbox.jsonl)", "接收 API 阈值告警邮件与积分临近到期提醒邮件"],
             ["RabbitMQ 管理控制台", "http://localhost:15672", "原生端口 25679", "查看 eleme.points.exchange、主队列与死信队列状态"],
             ["MySQL 8 & Redis 缓存", "内部容器网络 (mysql:3306 / redis:6379)", "原生端口 23306 / 26379", "核心 InnoDB 事务账本与版本化 Cache-Aside 缓存"],
         ]))

    add(("h2", "6.2 关键环境变量、演示账号与旧库平滑升级"))
    add(("table",
         ["环境变量", "默认值 / 建议值", "工程作用与生效模块"],
         [
             ["JWT_SECRET", "由 ensure-demo-env.sh 生成 64 位随机串", "JWT 签名密钥；未设置或过短时应用拒绝启动以保障安全"],
             ["APP_DEMO_ENABLED", "演示环境 true / 生产 false", "控制是否开放 /wallet/recharge 模拟充值与宽松支付兜底"],
             ["POINTS_REDIS_ENABLED / REDIS_HOST / REDIS_PORT", "true / redis / 6379", "控制积分账户与策略 Redis Cache-Aside 开关；关闭或故障自动回源 MySQL"],
             ["POINTS_RABBITMQ_ENABLED / RABBITMQ_*", "true / rabbitmq / 5672", "控制 Outbox 事件是否通过 RabbitMQ 异步投递，关闭时走数据库轮询补偿"],
             ["API_MONITOR_ENABLED / HOST / PORT", "true / 127.0.0.1 / 8888", "控制独立 SimpleHttpServer 监控端口启停与回环绑定地址"],
             ["API_ALERT_EMAIL_ENABLED / SMTP_*", "true / mailpit / 1025", "控制告警邮件通道（同时受管理员后台 EmailAlertPolicy 运行时总开关约束）"],
         ]))
    add(("p", "若在已有饿了吧 1.0 存量 MySQL 数据库上升级部署，请勿直接覆盖数据目录，仅需依次执行 backend/db/migrations/001~008 八个幂等增量迁移脚本（或直接开启默认配置启动应用，由迁移组件自动按序补齐 19 张演进表与默认策略种子），随后即可在不丢失历史订单与用户资料的前提下启用全部演进能力。"))

    # ==================== 第 7 章 ====================
    add(("h1", "第 7 章 问题排查、实践反思与总结"))

    add(("h2", "7.1 开发与真实联调中定位并解决的关键根因问题"))
    add(("p", "在从单元测试向真实 MySQL 8、Redis 6、RabbitMQ 4 与真实浏览器全链路推进的过程中，我们定位并从根因上修复了 6 项具有典型工程代表性的隐蔽问题："))
    add(("table",
         ["问题编号与现象", "真实根因定位", "根因级修复方案与回归验证"],
         [
             ["PR-01 MySQL REPEATABLE READ 并发重读旧状态", "在 REPEATABLE READ 默认隔离级别下，事务开启后先于加锁读取了钱包交易表，拿到行锁后未重新读取，导致并发重复完成订单仍读到旧 FROZEN 状态", "在 WalletService.completeOrder 与 refundOrder 拿到商家钱包悲观锁后强制二次调用 findLocked() 重新读交易记录，通过 EvolutionJourneyTest 并发回归"],
             ["PR-02 提现回收奖励分母精度与边界校验", "若直接以总余额代替可提现本金作分母或未在领域层校验 bonus <= balance，存在极端部分提现后剩余本金不足以覆盖奖励或重复扣除的风险", "在 VirtualWallet.withdraw() 严格以 principal = balance - bonus 为分母向上取整回收，并统一在末尾调用 verify() 校验不变量"],
             ["PR-03 事务未提交时提前失效 Redis 导致旧值回填", "若在 @Transactional 方法内部直接 DEL Redis 键，并发读线程会在事务提交前把旧库数据重新写入缓存", "在 PointsCache 中通过 TransactionSynchronizationManager 注册 afterCommit() 回调递增版本号并清理缓存，且读路径回填前校验版本一致"],
             ["PR-04 RabbitMQ Broker 断连拖慢下单响应", "Broker 宕机时同步等待 Publisher Confirm 会阻塞下单主线程并引发前端超时", "在 PointsEventService 引入 30 秒原子熔断器：发布异常立即降级返回，依赖已落库的 DB Outbox 由 PointsScheduler 自动兜底补偿"],
             ["PR-05 路由模板聚合缺失导致 /apistat 内存膨胀", "直接用带路径参数的原始 URI（如 /business/1、/business/2）做 Map Key 会造成指标碎片化与内存增长", "优先读取 Spring HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE 归并路径模板，并将未知路径统一收敛至 /api/UNMATCHED"],
             ["PR-06 生产构建环境端口与旧测试迁移缺口", "原订单历史测试仅初始化 1.0 基础表，合并结算门面后触发找不到新表；前端多处旧测试桩仍按 1.0 比例断言积分", "补充测试环境迁移清单并统一升级前端支付测试桩，使后端 394 项与前端 243 项回归全绿"],
         ]))

    add(("h2", "7.2 实践反思与系统能力边界"))
    add(("bullets", [
        "1. 真实中间件联调不可替代：虽然 H2 + MockMvc 能以 36 秒高速反馈逻辑错误，但隔离级别锁快照、JDBC LocalDateTime 精度截断、AMQP 断连重连退避与浏览器响应式布局裁切，只有靠真实 MySQL + Redis + RabbitMQ + Playwright 才能暴露。",
        "2. 充血模型与门面协同的性价比：让 VirtualWallet 承载所有资金算术、而 Service 专注锁序与持久化，使领域逻辑的单测编写成本大幅下降，同时有效防范了跨模块直接改表导致的不变量破坏。",
        "3. 明确的系统边界：本系统作为课程演进实践项目，所有资金充值、提现与支付均属于课程演示模拟账务，未接入真实银行网关或微信/支付宝服务端异步验签回调（已明确在代码中拦截未接入渠道）；同时监控聚合窗口为单机内存 60 秒树状桶，若未来扩展为多实例集群部署，可将窗口计数迁移至 Redis 或 Prometheus + Grafana。",
    ]))

    add(("h2", "7.3 总结与未来展望"))
    add(("p", "本次《软件工程中级实践》围绕“饿了吧 1.0”开展的系统级平台演进，全面实现了任务书要求的四大核心任务及全部选做扩展能力：完成了前后端解耦重构与 18 条架构防退化治理；构建了基于 DDD 充血模型与双向有序锁防死锁的虚拟钱包与会员透支计息体系；落地了支持批次 FIFO 抵扣、退款原效期保留、DB Outbox + RabbitMQ 异步发奖、Redis 版本化缓存以及三级会员/抽奖/促销的积分与忠诚度系统；打造了零侵入、支持多策略与多通道扩展的 API 运行监控告警体系及独立 SimpleHttpServer 看板，并通过 394 项后端默认回归、79 项真实中间件测试、243 项前端单测、11 项浏览器端到端验收与 7 项故障注入实验的全面检验。"))
    add(("p", "未来可在现有架构之上进一步演进：接入微服务分布式链路追踪（OpenTelemetry）、将监控指标按时间序列持久化以支持周/月维度容量规划、引入真实第三方支付回调沙箱验签，并构建基于历史消费偏好的智能促销推荐引擎。"))

    return blocks


def set_cell_bg(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, border_color="CBDCE8"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="0D5C82"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_p_bottom_border(p, color="0D5C82", sz="12"):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def set_run_font(run, name="Noto Sans CJK SC", size=10.5, bold=False, color=RGBColor(0x1E, 0x29, 0x3B)):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:eastAsia'), name)
    rFonts.set(qn('w:ascii'), name)
    rFonts.set(qn('w:hAnsi'), name)


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("第 ")
    set_run_font(r1, size=8.5, color=RGBColor(0x64, 0x74, 0x8B))
    fldSimple = OxmlElement('w:fldSimple')
    fldSimple.set(qn('w:instr'), 'PAGE')
    p._p.append(fldSimple)
    r2 = p.add_run(" 页 / 共 ")
    set_run_font(r2, size=8.5, color=RGBColor(0x64, 0x74, 0x8B))
    fldSimple2 = OxmlElement('w:fldSimple')
    fldSimple2.set(qn('w:instr'), 'NUMPAGES')
    p._p.append(fldSimple2)
    r3 = p.add_run(" 页")
    set_run_font(r3, size=8.5, color=RGBColor(0x64, 0x74, 0x8B))

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("《软件工程中级实践》实验报告 · 饿了吧平台演进实践")
    set_run_font(hr, size=8.5, color=RGBColor(0x64, 0x74, 0x8B))


def configure_heading_styles(doc):
    for level, size, color, sb, sa in [
        ("Heading 1", 16, RGBColor(0x0B, 0x4F, 0x75), 14, 6),
        ("Heading 2", 13, RGBColor(0x0D, 0x5C, 0x82), 11, 4),
        ("Heading 3", 11, RGBColor(0x16, 0x4E, 0x63), 8, 3),
    ]:
        st = doc.styles[level]
        st.font.name = "Noto Sans CJK SC"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = color
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True
        rPr = st._element.get_or_add_rPr()
        rFonts = rPr.find(qn('w:rFonts'))
        if rFonts is None:
            rFonts = OxmlElement('w:rFonts')
            rPr.insert(0, rFonts)
        rFonts.set(qn('w:eastAsia'), "Noto Sans CJK SC")
        rFonts.set(qn('w:ascii'), "Noto Sans CJK SC")
        rFonts.set(qn('w:hAnsi'), "Noto Sans CJK SC")


def generate_docx(blocks):
    doc = Document()
    configure_heading_styles(doc)
    sec = doc.sections[0]
    sec.top_margin = Cm(2.1)
    sec.bottom_margin = Cm(2.1)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True
    add_page_number_footer(sec)

    normal = doc.styles['Normal']
    normal.font.name = "Noto Sans CJK SC"
    normal.font.size = Pt(10.5)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(32)
    r = p.add_run("2026-2027 学年第 1 学期 · 天津大学软件学院课程实践（第十组）")
    set_run_font(r, size=12, bold=True, color=RGBColor(0x0D, 0x5C, 0x82))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("《软件工程中级实践》实验报告")
    set_run_font(r, size=26, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(20)
    r = p.add_run("题目：基于“饿了吧 1.0”的平台演进开发实践\n（代码重构 · 虚拟钱包 · 积分与会员营销系统 · API 运行监控告警）")
    set_run_font(r, size=13, color=RGBColor(0x33, 0x41, 0x55))

    cover_rows = [
        ("学院 / 专业 / 年级", "天津大学 · 软件学院 · 软件工程（2024 级 · 第十组）"),
        ("代码演进主仓库", "https://github.com/Fwlyii/eleme-platform-evolution.git（分支：main）"),
        ("上游基线仓库", "https://github.com/Fwlyii/lightweight-takeout-platform.git（commit 6ddb2199）"),
        ("小组成员与 Git 账号", "3024244438 范文丽（Fwlyii / 18034603389fwl@gmail.com）\n3024232129 李承文（apolloil / Chengwen）\n3024244137 赵紫怡（iStarrySummer / 2595099572@qq.com）\n3024244140 仲禹潼（Zhong Yutong / z317218@qq.com）"),
        ("成员分工概要", "范文丽：全栈集成、前端四端与看板；李承文：后端架构、钱包与积分营销；\n赵紫怡：数据库迁移、字段字典与文档；仲禹潼：回归验证、边界测试与验收"),
        ("完成日期", "2026 年 11 月 17 日"),
    ]
    ctbl = doc.add_table(rows=len(cover_rows), cols=2)
    ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(ctbl, "B8D4E3")
    for idx, (k, v) in enumerate(cover_rows):
        row = ctbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(1.85)
        c1.width = Inches(4.65)
        set_cell_bg(c0, "EEF6FB")
        set_cell_bg(c1, "FFFFFF")
        set_cell_margins(c0, 110, 110, 140, 140)
        set_cell_margins(c1, 110, 110, 140, 140)
        r0 = c0.paragraphs[0].add_run(k)
        set_run_font(r0, size=10.5, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
        r1 = c1.paragraphs[0].add_run(v)
        set_run_font(r1, size=10.5, color=RGBColor(0x1E, 0x29, 0x3B))

    doc.add_page_break()

    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_after = Pt(12)
    tr = tp.add_run("目    录")
    set_run_font(tr, size=18, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
    add_p_bottom_border(tp)

    for b in blocks:
        if b[0] == "h1":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(b[1])
            set_run_font(r, size=11, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
        elif b[0] == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.28)
            p.paragraph_format.space_after = Pt(1.5)
            r = p.add_run(b[1])
            set_run_font(r, size=9.8, color=RGBColor(0x33, 0x41, 0x55))

    doc.add_page_break()

    first_h1 = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            if not first_h1:
                doc.add_page_break()
            first_h1 = False
            p = doc.add_heading(b[1], level=1)
            for run in p.runs:
                set_run_font(run, size=16, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
            add_p_bottom_border(p)
        elif kind == "h2":
            p = doc.add_heading(b[1], level=2)
            for run in p.runs:
                set_run_font(run, size=12.5, bold=True, color=RGBColor(0x0D, 0x5C, 0x82))
        elif kind == "h3":
            p = doc.add_heading(b[1], level=3)
            for run in p.runs:
                set_run_font(run, size=11, bold=True, color=RGBColor(0x16, 0x4E, 0x63))
        elif kind == "p":
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.42
            p.paragraph_format.space_after = Pt(5)
            r = p.add_run(b[1])
            set_run_font(r, size=10.2)
        elif kind == "bullets":
            for item in b[1]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.2)
                p.paragraph_format.line_spacing = 1.38
                p.paragraph_format.space_after = Pt(3)
                r = p.add_run("• " + item)
                set_run_font(r, size=10.0)
        elif kind == "callout":
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "7CB8D6")
            cell = tbl.rows[0].cells[0]
            cell.width = Inches(6.5)
            set_cell_bg(cell, "EEF6FB")
            set_cell_margins(cell, 110, 110, 140, 140)
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_after = Pt(3)
            r_t = cp.add_run(b[1] + "\n")
            set_run_font(r_t, size=10.2, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
            r_b = cp.add_run(b[2])
            set_run_font(r_b, size=9.6, color=RGBColor(0x1E, 0x29, 0x3B))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(3)
        elif kind == "code":
            cp = doc.add_paragraph()
            cp.paragraph_format.space_before = Pt(4)
            cp.paragraph_format.space_after = Pt(2)
            cp.paragraph_format.keep_with_next = True
            cr = cp.add_run(b[1])
            set_run_font(cr, size=9.5, bold=True, color=RGBColor(0x0D, 0x5C, 0x82))
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "CBD5E1")
            cell = tbl.rows[0].cells[0]
            cell.width = Inches(6.5)
            set_cell_bg(cell, "F4F7FA")
            set_cell_margins(cell, 90, 90, 120, 120)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.25
            r = p.add_run(b[2])
            set_run_font(r, name="DejaVu Sans Mono", size=8.4, color=RGBColor(0x0F, 0x3A, 0x56))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(3)
        elif kind == "table":
            headers, rows = b[1], b[2]
            tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "CBDCE8")
            hdr_cells = tbl.rows[0].cells
            trPr = tbl.rows[0]._tr.get_or_add_trPr()
            trPr.append(OxmlElement('w:tblHeader'))
            trPr.append(OxmlElement('w:cantSplit'))
            for j, h in enumerate(headers):
                set_cell_bg(hdr_cells[j], "0D5C82")
                set_cell_margins(hdr_cells[j], 70, 70, 90, 90)
                hdr_cells[j].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                r = hdr_cells[j].paragraphs[0].add_run(h)
                set_run_font(r, size=8.8, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
            for i, row_data in enumerate(rows):
                row_obj = tbl.rows[i + 1]
                r_trPr = row_obj._tr.get_or_add_trPr()
                r_trPr.append(OxmlElement('w:cantSplit'))
                bg = "F7FAFC" if i % 2 == 1 else "FFFFFF"
                for j, val in enumerate(row_data):
                    cell = row_obj.cells[j]
                    set_cell_bg(cell, bg)
                    set_cell_margins(cell, 55, 55, 85, 85)
                    r = cell.paragraphs[0].add_run(str(val))
                    set_run_font(r, size=8.5, bold=(j == 0), color=RGBColor(0x1E, 0x29, 0x3B))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "fig":
            _, path, cap, max_w = b
            with Image.open(path) as im:
                w_px, h_px = im.size
            aspect = h_px / w_px
            w_in = min(max_w, 4.4 / aspect if aspect > 1.25 else max_w)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(path), width=Inches(w_in))
            cp = doc.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_after = Pt(6)
            cr = cp.add_run(cap)
            set_run_font(cr, size=9.0, bold=True, color=RGBColor(0x47, 0x55, 0x69))
        elif kind == "fig_pair":
            _, p1, c1, p2, c2 = b
            tbl = doc.add_table(rows=2, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "FFFFFF")
            for idx, (ppath, cap) in enumerate([(p1, c1), (p2, c2)]):
                with Image.open(ppath) as im:
                    w_px, h_px = im.size
                aspect = h_px / w_px
                w_in = min(3.05, 3.9 / aspect if aspect > 1.25 else 3.05)
                cell = tbl.rows[0].cells[idx]
                set_cell_margins(cell, 30, 30, 40, 40)
                cp_img = cell.paragraphs[0]
                cp_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp_img.add_run().add_picture(str(ppath), width=Inches(w_in))

                cap_cell = tbl.rows[1].cells[idx]
                set_cell_margins(cap_cell, 20, 40, 40, 40)
                cp_txt = cap_cell.paragraphs[0]
                cp_txt.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cr = cp_txt.add_run(cap)
                set_run_font(cr, size=8.6, bold=True, color=RGBColor(0x47, 0x55, 0x69))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)

    doc.save(str(OUT_DOCX))
    print(f"Saved DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB)")


def generate_pdf(blocks):
    toc_items = []
    body_parts = []
    first_h1 = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            toc_items.append(f'<div class="toc-h1">{html.escape(b[1])}</div>')
            cls = ' class="chapter-start"' if not first_h1 else ""
            first_h1 = False
            body_parts.append(f"<h1{cls}>{html.escape(b[1])}</h1>")
        elif kind == "h2":
            toc_items.append(f'<div class="toc-h2">{html.escape(b[1])}</div>')
            body_parts.append(f"<h2>{html.escape(b[1])}</h2>")
        elif kind == "h3":
            body_parts.append(f"<h3>{html.escape(b[1])}</h3>")
        elif kind == "p":
            body_parts.append(f"<p>{html.escape(b[1])}</p>")
        elif kind == "bullets":
            lis = "".join(f"<li>{html.escape(x)}</li>" for x in b[1])
            body_parts.append(f"<ul>{lis}</ul>")
        elif kind == "callout":
            body_parts.append(
                f'<div class="callout"><div class="callout-title">{html.escape(b[1])}</div>'
                f'<div class="callout-body">{html.escape(b[2])}</div></div>'
            )
        elif kind == "code":
            body_parts.append(
                f'<div class="code-wrap"><div class="code-cap">{html.escape(b[1])}</div>'
                f'<pre>{html.escape(b[2])}</pre></div>'
            )
        elif kind == "table":
            headers, rows = b[1], b[2]
            ths = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
            trs = []
            for r in rows:
                tds = "".join(
                    f'<td class="{"td-key" if j == 0 else ""}">{html.escape(str(c))}</td>'
                    for j, c in enumerate(r)
                )
                trs.append(f"<tr>{tds}</tr>")
            body_parts.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>")
        elif kind == "fig":
            _, path, cap, _ = b
            body_parts.append(
                f'<figure><img src="file://{path}" alt="{html.escape(cap)}"/>'
                f'<figcaption>{html.escape(cap)}</figcaption></figure>'
            )
        elif kind == "fig_pair":
            _, p1, c1, p2, c2 = b
            body_parts.append(
                f'<div class="fig-pair">'
                f'<figure><img src="file://{p1}" alt="{html.escape(c1)}"/><figcaption>{html.escape(c1)}</figcaption></figure>'
                f'<figure><img src="file://{p2}" alt="{html.escape(c2)}"/><figcaption>{html.escape(c2)}</figcaption></figure>'
                f'</div>'
            )

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
  @page {{ size: A4; margin: 20mm 16mm 20mm 16mm; }}
  @page :first {{ margin: 0; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", "WenQuanYi Micro Hei", sans-serif;
    color: #1e293b; font-size: 10pt; line-height: 1.56; margin: 0;
  }}
  .cover {{
    height: 296mm; padding: 34mm 22mm 20mm; display: flex; flex-direction: column; align-items: center;
    background: linear-gradient(180deg, #f5fafe 0%, #ffffff 42%, #f8fbfe 100%); page-break-after: always;
  }}
  .cover-kicker {{ font-size: 12pt; font-weight: 700; color: #0d5c82; letter-spacing: 0.8px; margin-bottom: 18px; }}
  .cover-title {{ font-size: 26pt; font-weight: 800; color: #0b4f75; margin-bottom: 14px; text-align: center; }}
  .cover-sub {{ font-size: 12.5pt; color: #334155; text-align: center; line-height: 1.65; margin-bottom: 24px; }}
  .cover-table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
  .cover-table td {{ border: 1px solid #b8d4e3; padding: 10px 14px; font-size: 9.8pt; line-height: 1.5; }}
  .cover-table td:first-child {{ width: 28%; background: #eef6fb; font-weight: 700; color: #0b4f75; }}
  .cover-table td:last-child {{ background: #ffffff; color: #1e293b; }}

  .toc-page {{ page-break-after: always; }}
  .toc-title {{
    font-size: 18pt; font-weight: 700; color: #0b4f75; text-align: center;
    border-bottom: 2px solid #0d5c82; padding-bottom: 8px; margin-bottom: 12px;
  }}
  .toc-h1 {{ font-size: 10.5pt; font-weight: 700; color: #0b4f75; margin-top: 6px; }}
  .toc-h2 {{ font-size: 9.2pt; color: #334155; padding-left: 20px; margin-top: 2px; }}

  h1 {{
    font-size: 15.5pt; font-weight: 700; color: #0b4f75;
    border-bottom: 2px solid #0d5c82; padding-bottom: 5px;
    margin: 14px 0 10px 0; break-after: avoid;
  }}
  h1.chapter-start {{ page-break-before: always; }}
  h2 {{ font-size: 12.2pt; font-weight: 700; color: #0d5c82; margin: 14px 0 6px 0; break-after: avoid; }}
  h3 {{ font-size: 10.6pt; font-weight: 700; color: #164e63; margin: 10px 0 4px 0; break-after: avoid; }}
  p {{ margin: 0 0 7px 0; text-align: justify; }}
  ul {{ margin: 4px 0 10px 0; padding-left: 20px; }}
  li {{ margin-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 7px 0 11px 0; font-size: 8.4pt; line-height: 1.4; }}
  th {{ background: #0d5c82; color: #ffffff; font-weight: 700; text-align: left; padding: 6px 7px; border: 1px solid #0d5c82; }}
  td {{ padding: 5px 7px; border: 1px solid #cbdce8; vertical-align: top; word-break: break-word; }}
  tbody tr:nth-child(even) {{ background: #f7fafc; }}
  tr {{ break-inside: avoid; }}
  .td-key {{ font-weight: 700; color: #0f172a; }}
  .callout {{
    background: #eef6fb; border: 1px solid #7cb8d6; border-left: 4px solid #0d5c82;
    border-radius: 6px; padding: 10px 14px; margin: 10px 0; break-inside: avoid;
  }}
  .callout-title {{ font-weight: 700; color: #0b4f75; margin-bottom: 4px; }}
  .callout-body {{ font-size: 9.4pt; }}
  .code-wrap {{ margin: 8px 0 12px 0; break-inside: auto; }}
  .code-cap {{ font-size: 9.2pt; font-weight: 700; color: #0d5c82; margin-bottom: 3px; }}
  pre {{
    background: #f4f7fa; border: 1px solid #d1dce5; border-radius: 6px; padding: 9px 11px; margin: 0;
    white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.1pt; line-height: 1.38; color: #0f3a56;
  }}
  figure {{ margin: 9px 0 11px 0; text-align: center; break-inside: avoid; }}
  figure img {{ max-width: 100%; max-height: 390px; width: auto; height: auto; border: 1px solid #dce6ee; border-radius: 6px; }}
  figcaption {{ margin-top: 4px; font-size: 8.6pt; font-weight: 700; color: #475569; }}
  .fig-pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 9px 0 11px 0; break-inside: avoid; align-items: start; }}
  .fig-pair figure {{ margin: 0; }}
  .fig-pair img {{ max-height: 360px; width: auto; max-width: 100%; }}
</style>
</head>
<body>
  <section class="cover">
    <div class="cover-kicker">2026-2027 学年第 1 学期 · 天津大学软件学院课程实践（第十组）</div>
    <div class="cover-title">《软件工程中级实践》实验报告</div>
    <div class="cover-sub">
      题目：基于“饿了吧 1.0”的平台演进开发实践<br/>
      （代码重构 · 虚拟钱包 · 积分与会员营销系统 · API 运行监控告警）
    </div>
    <table class="cover-table">
      <tr><td>学院 / 专业 / 年级</td><td>天津大学 · 软件学院 · 软件工程（2024 级 · 第十组）</td></tr>
      <tr><td>代码演进主仓库</td><td>https://github.com/Fwlyii/eleme-platform-evolution.git（分支：main）</td></tr>
      <tr><td>上游基线仓库</td><td>https://github.com/Fwlyii/lightweight-takeout-platform.git（commit 6ddb2199）</td></tr>
      <tr><td>小组成员与 Git 账号</td><td>3024244438 范文丽（Fwlyii / 18034603389fwl@gmail.com）<br/>3024232129 李承文（apolloil / Chengwen）<br/>3024244137 赵紫怡（iStarrySummer / 2595099572@qq.com）<br/>3024244140 仲禹潼（Zhong Yutong / z317218@qq.com）</td></tr>
      <tr><td>成员分工概要</td><td>范文丽：全栈集成、前端四端与看板；李承文：后端架构、钱包与积分营销；<br/>赵紫怡：数据库迁移、字段字典与文档；仲禹潼：回归验证、边界测试与验收</td></tr>
      <tr><td>完成日期</td><td>2026 年 11 月 17 日</td></tr>
    </table>
  </section>

  <section class="toc-page">
    <div class="toc-title">目    录</div>
    {"".join(toc_items)}
  </section>

  {"".join(body_parts)}
</body>
</html>"""

    OUT_HTML.write_text(html_doc, encoding="utf-8")

    js_code = f"""
const {{ chromium }} = require(process.env.REPORT_PLAYWRIGHT || 'playwright');
(async () => {{
  const browser = await chromium.launch({{ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true }});
  try {{
    const page = await browser.newPage();
    await page.goto('file://{OUT_HTML}', {{ waitUntil: 'load' }});
    await page.evaluate(() => document.fonts.ready);
    await page.pdf({{
      path: '{OUT_PDF}',
      format: 'A4',
      printBackground: true,
      displayHeaderFooter: true,
      headerTemplate: '<div style="width:100%;font-size:8px;color:#64748b;text-align:right;padding-right:16mm;font-family:Noto Sans CJK SC,sans-serif;">《软件工程中级实践》实验报告 · 饿了吧平台演进实践</div>',
      footerTemplate: '<div style="width:100%;font-size:8px;color:#64748b;text-align:center;font-family:Noto Sans CJK SC,sans-serif;">第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</div>',
      margin: {{ top: '20mm', right: '16mm', bottom: '20mm', left: '16mm' }}
    }});
  }} finally {{
    await browser.close();
  }}
}})();
"""
    subprocess.run(
        [os.environ.get("REPORT_NODE", "node"), "-e", js_code],
        capture_output=True, text=True, check=True
    )
    print(f"Saved PDF:  {OUT_PDF} ({OUT_PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    blocks = build_sections()
    generate_docx(blocks)
    generate_pdf(blocks)
