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

    def fig(path_obj, cap, w=6.0):
        add(("fig", verify_fig(path_obj), cap, w))

    def fig_pair(p1, c1, p2, c2):
        add(("fig_pair", verify_fig(p1), c1, verify_fig(p2), c2))

    def fig_trio(p1, c1, p2, c2, p3, c3):
        add(("fig_trio", verify_fig(p1), c1, verify_fig(p2), c2, verify_fig(p3), c3))

    def wrap_fig(path_obj, cap, width_ratio, side, paras):
        add(("wrap_fig", verify_fig(path_obj), cap, width_ratio, side, paras))

    def fig_text(path_obj, cap, side, box_title, items, fig_ratio=0.52):
        add(("fig_text", verify_fig(path_obj), cap, side, box_title, items, fig_ratio))

    def fig_table(path_obj, cap, headers, rows, side="left", fig_ratio=0.46):
        add(("fig_table", verify_fig(path_obj), cap, headers, rows, side, fig_ratio))

    # ==================== 第 1 章 ====================
    add(("h1", "第 1 章 引言与需求分析"))

    add(("h2", "1.1 小组与仓库信息"))
    add(("p", "本实践由天津大学软件学院 2024 级软件工程专业第十组完成，严格依据《26271-软件工程中级实践-任务书》要求，在前期《软件工程综合实践》既有成果“轻量外卖平台（饿了吧 1.0）”（上游基线仓库 `https://github.com/Fwlyii/lightweight-takeout-platform.git`，commit `6ddb2199`）的基础上开展全栈平台演进开发。系统在完整保留顾客、商家、骑手与管理员四端原有订餐、配送、评价、AI 客服与基础治理能力的同时，于演进主仓库 `main` 分支完成代码架构重构、基于 **DDD 充血模型**的虚拟钱包系统、批次有效期的积分与忠诚度营销系统、高可用异步缓存基础设施（Redis + RabbitMQ）以及可扩展的 API 运行监控告警与独立 HTTP 看板服务。"))
    add(("p", "下表所列成员姓名、学号与 Git 标识引自上游第十组结题报告（`docs/final.pdf`）与 Git 提交历史，并按各成员既定主责方向承接本次平台演进协同（演进主仓库当前已记录 `Fwlyii` 的基线导入提交 `f00f7e7`，后续演进代码与完整实验报告在统一工作区与 `main` 分支持续推进集成）。"))
    add(("compact_table",
         ["项目 / 成员", "学号 / GitHub 与 Git 标识", "仓库与演进分工概要"],
         [
             ["演进主仓库 / 基线", "第十组主仓库（Fwlyii 托管）", "主仓库 `eleme-platform-evolution`（`main` 分支）；上游基线 `lightweight-takeout-platform`（`6ddb2199`）"],
             ["范文丽（组长）", "3024244438 · `Fwlyii`", "统筹架构演进、前端四端页面与路由守卫改造、数据看板展示、代码整合与报告汇总"],
             ["李承文", "3024232129 · `apolloil`", "负责后端分层重构、DDD 虚拟钱包领域模型、唯一结算门面与积分营销规则协同"],
             ["赵紫怡", "3024244137 · `iStarrySummer`", "负责 19 张增量数据表结构与迁移脚本核对、字段字典、API 契约整理与文档校对"],
             ["仲禹潼", "3024244140 · `Zhong Yutong`", "负责前后端自动化测试矩阵组织、边界条件与回归验证、四端联调验收与评审核查"],
         ],
         "表 1-1 小组成员、仓库溯源与演进分工概要"))

    add(("h2", "1.2 项目背景、基线诊断与演进目标"))
    add(("h4", "基线系统工程痛点诊断"))
    add(("p", "饿了吧 1.0 基线虽已打通四端基本业务闭环，但对照《设计模式之美》提出的高质量代码标准（*可读、可维护、可扩展、可测试、可复用*）以及任务书要求的金融化、营销化、可观测化演进目标，原有代码暴露出四个突出痛点："))
    add(("bullets", [
        "**资产结算逻辑散落耦合**：原 `OrderServiceImpl` 同时内联下单计算、优惠券核销与简单积分增减，而人工取消、超时关闭、确认收货分别维护独立资产回滚分支，多路径状态极易失步。",
        "**缺少资金担保与信用模型**：基线仅有简单数字余额，缺乏独立双钱包流水、充值返利与提现按比例回收防“薅羊毛”机制，也不具备支付货款冻结（担保交易）、会员透支额度与逾期日息模型。",
        "**积分缺乏生命周期追踪**：原积分仅为单表整型增减，既无法实现临近过期优先抵扣（FIFO）与退款不延寿防护，也缺乏待收货冻结奖励、DB Outbox 异步发奖与 Redis 缓存优化。",
        "**缺乏运行期 API 可观测性**：原有服务无法按路由模板实时统计 60 秒窗口内的 TPS、平均延迟与错误率，也缺少动态阈值评估、防风暴冷却、多通道告警与独立隔离端口看板。",
    ]))

    add(("h4", "平台演进总体目标与规范化改造"))
    wrap_fig(
        DIAG / "ev-git-repo-structure.png",
        "图 1-1 规范化工程仓库目录结构与前后端模块职责对照",
        0.46,
        "right",
        [
            "本次演进确立**“唯一结算门面 + 充血模型 + 批次账务 + 异步保底 + 扩展监控”**五大原则，将代码规整为 `backend/`、`frontend/`、`docs/`、`scripts/` 四大标准根区，并以自动化扫描脚本固化十八条架构防退化检查规则，保障持续演进质量。",
            "演进改造坚持*兼容性优先与增量可控*：对于外部客户端仍依赖的旧个人资产入口，通过适配器模式委托至新域服务以保证存量测试零中断；对于所有涉及资金与积分状态变更的新增能力，则严格收口至领域模型与统一事务门面，确保核心账务不变量在并发与异常故障场景下始终成立。",
        ]
    )

    add(("h2", "1.3 核心领域概念与演进术语界定"))
    add(("p", "为保证架构设计、代码实现与测试验收口径完全统一，下文在正文及附录中统一采用以下核心概念与技术边界："))
    add(("h4", "资金账务与充血领域概念"))
    add(("p", "**DDD 充血模型（Rich Domain Model）**以 `VirtualWallet` 聚合根为载体，将资金算术与状态校验内聚于实体方法，服务层仅编排锁序与仓储落库；**担保冻结结算（Escrow Frozen Settlement）**指顾客支付后货款暂存商家 `frozen` 字段，确认收货释放至可用 `balance`，取消则从 `frozen` 扣回；**按比例回收奖励（Proportional Bonus Reclaim）**限定提现仅能提取可提现本金 `principal = balance - bonus`，并按 `ceil(bonus * amount / principal)` 同步回收关联奖励，彻底封堵充值套利漏洞。"))
    add(("h4", "积分账务与高可用基础设施概念"))
    add(("p", "**FIFO 批次扣减**严格按 `points_batch.expires_at ASC, id ASC` 优先消耗临近过期积分，并通过 `points_allocation` 记录来源实现*退款原效期回退*（已过期批次不复活）；**事务型发件箱（DB Outbox）**将积分事件与订单主事务同库提交，随后借助 RabbitMQ Direct 持久队列异步投递并配合 30 秒熔断与调度兜底；**版本化 Cache-Aside** 在读时记录版本号、写时于 `TransactionSynchronization.afterCommit()` 递增版本，杜绝脏缓存回填；**路由模板滑动窗口**利用 `BEST_MATCHING_PATTERN` 去参归并路径，以 60 秒 `NavigableMap` 时间桶实时刻画接口吞吐与异常态势。"))

    add(("h2", "1.4 演进需求分析与四端业务闭环"))
    add(("p", "依据任务书要求，我们将平台演进需求划分为代码重构治理、虚拟钱包资金、积分与忠诚度营销、API 运行监控四大纵向业务域（共 15 项可追踪需求项 `RF-01..MN-01`，完整编号追踪矩阵见 **附录 F.1**）。系统在全角色维度形成完整的价值闭环：顾客端打通“充值返利—下单积分抵扣/透支支付—收货解锁积分—评价异步获分—商城兑换/会员抽奖”；商家端聚焦“待收货冻款监管—出餐履约—经营款提现”；管理端统筹全局策略、规则、促销与告警治理；运维视角则通过独立回环看板实时观测系统健康度。"))
    fig(DIAG / "diag-usecase.png", "图 1-2 饿了吧平台演进四角色全系统用例图", 5.8)
    fig_pair(DIAG / "diag-wallet-usecase.png", "图 1-3 虚拟钱包子系统 UML 用例图",
             DIAG / "diag-points-usecase.png", "图 1-4 积分与忠诚度营销子系统 UML 用例图")
    fig_pair(DIAG / "diag-monitoring-usecase.png", "图 1-5 API 运行监控告警子系统 UML 用例图",
             DIAG / "diag-order-activity.png", "图 1-6 订单支付、货款与积分冻结、确认收货与取消退款 UML 活动图")
    fig(DIAG / "diag-order-state-machine.png", "图 1-7 订单生命周期状态机与资金/积分联动流转图", 5.8)

    # ==================== 第 2 章 ====================
    add(("h1", "第 2 章 代码重构、设计原则与设计模式实践"))

    add(("h2", "2.1 演进重构总体策略与架构防退化治理"))
    add(("p", "遵循《代码重构》与《阿里巴巴 Java 开发手册》对高内聚、低耦合、可测试与可演进工程的规范要求，我们对饿了吧 1.0 基线代码实施了系统性依赖诊断与边界重构，核心演进能力按领域边界拆分为 `wallet`、`points`、`loyalty`、`monitoring`、`evolution` 五个高内聚包。"))
    fig_text(
        DIAG / "diag-refactoring-before-after.png",
        "图 2-1 演进重构前后依赖结构与分层解耦对比图",
        "left",
        "本次重构的三项核心工程守则",
        [
            "**防腐兼容不破旧契约**：保留 `AssetController` 与 `AssetService` 适配器委托新域服务，确保存量测试与旧接口零中断。",
            "**核心结算单一收敛**：废除散落多处的资产回滚分支，全部收口至唯一门面 `OrderSettlementService`。",
            "**架构规则脚本化守护**：通过 18 条自动化检查拦截跨端跳转、客户端伪传 `userId` 与魔法数字回归。",
        ],
        0.54,
    )
    add(("h4", "从扁平脚本向领域包与统一门面演进"))
    add(("p", "在基线代码整理阶段，我们首先消除了历史路径散落、重复控制器以及硬编码演示参数，继而将订单支付、人工取消、超时关闭与确认收货四条路径上的资产操作全部收口至 `OrderSettlementService`。与此同时，前端清理了组件内直连 `axios` 与魔法数字状态比较，统一收口至演进接口模块与 `meta.role` 路由守卫，使前后端分层边界在静态扫描层面即具备自我保护能力。"))
    fig(DIAG / "diag-class-domain-overview.png", "图 2-2 平台演进后端六大业务包与核心组件依赖全景图", 5.8)

    add(("h2", "2.2 面向对象设计原则（SOLID）工程落地"))
    add(("p", "与传统的“在 Service 中堆砌面向过程脚本”不同，本次重构将面向对象设计原则系统性贯彻到领域建模、异步边界与监控扩展接口中，使核心模块天然具备可单测、可替换与可扩展的工程品质："))
    add(("h4", "单一职责（SRP）与开闭原则（OCP）"))
    add(("p", "钱包拆分为锁序编排的 `WalletService` 与充血领域 `VirtualWallet`，积分拆分为账务、查询、商城与事件服务；监控层面向 `MetricEvaluator` 与 `AlertChannel` 编程，支持指标与告警通道无侵入扩展。"))
    add(("h4", "里氏替换、接口隔离（ISP）与依赖倒置（DIP）"))
    add(("p", "对内将订单结算收敛为语义清晰的 `settlePayment`、`completeOrder` 与 `cancelOrder` 门面方法，对前端按角色隔离视图与 DTO。*依赖倒置原则*体现在业务服务与中间件解耦：积分发奖依托 `PointsEventService` 与 `PointsMessageBridge`，缓存依托 `PointsCache`，使核心业务逻辑与 Redis/RabbitMQ 启停解耦。"))

    add(("h2", "2.3 核心设计模式选型与应用剖析"))
    fig_text(
        DIAG / "diag-refactoring-patterns.png",
        "图 2-3 本项目应用的七大核心设计模式与代码落点图谱",
        "right",
        "模式协同解决的核心工程难题",
        [
            "**门面模式**：`OrderSettlementService` 协调钱包冻款、积分抵扣与冻结奖励，保证四路径状态同步。",
            "**充血聚合 + 策略模式**：`VirtualWallet` 承载资金规则；`MetricEvaluator` 与规则优先级链解耦多维策略。",
            "**发件箱 + 熔断代理**：`PointsMessageBridge` 与 `PointsCache` 在中间件异常时自动回源与补偿。",
            "**观察者/多通道扩展**：`AlertChannel` 隔离各告警通道异常，实现单个通道失败不牵连全局。",
        ],
        0.54,
    )
    add(("p", "如 **图 2-3** 所示，设计模式均对应具体工程风险：通过**事务后回调**绑定缓存失效时机，并通过**不可变 Record DTO** 隔离外部视图契约与领域聚合，防止越权参数污染核心状态。"))

    add(("h2", "2.4 重构前后工程质量与核心门面实现"))
    wrap_fig(
        DIAG / "ev-arch-repo-check.png",
        "图 2-4 仓库规范检查与 18 条架构防退化自动扫描实录",
        0.46,
        "left",
        [
            "为防止后续迭代回退，持续验证脚本内置全仓架构守卫，每次改动后自动扫描伪造状态翻转、跨端混跳与客户端伪传 `userId`，同步核验迁移与契约一致性。",
            "如 `OrderSettlementService.settlePayment` 所示，统一门面将优惠券、积分抵扣、双钱包冻款及发件箱入队纳入同一本地事务，任一步异常均整体回滚，消除多路径状态撕裂。",
        ]
    )
    add(("compact_table",
         ["重构维度", "饿了吧 1.0 基线痛点", "平台演进重构后方案", "可验证质量收益"],
         [
             ["目录与规范", "前后端命名散落、绝对路径未校验", "规整为四大标准根目录并建检查脚本", "跨环境可移植性通过"],
             ["结算门面", "订单内联资产逻辑、多路径重复实现", "收敛至 `OrderSettlementService` 门面", "多路径并发回滚全绿"],
             ["领域与分层", "贫血字段、缺失防薅与 8 位计息不变量", "建立 `VirtualWallet` 充血聚合与四分服务", "领域逻辑脱离 DB 单测"],
             ["前端与契约", "组件直连、魔法状态、跨端切换混杂", "统一 API 封装、`meta.role` 与防重键", "18 项检查 + 243 单测绿"],
         ],
         "表 2-1 平台演进代码重构前后质量对比"))
    add(("code", "唯一结算门面核心协调逻辑（OrderSettlementService.settlePayment 节选）", """// 运行期由 finalize_report.py 自动同步为当前仓库源码原文"""))

    # ==================== 第 3 章 ====================
    add(("h1", "第 3 章 系统架构、数据库与接口详细设计"))

    add(("h2", "3.1 平台总体四层技术架构"))
    add(("p", "平台演进版严格遵循前后端分离与横向三层（Controller / Service / Repository）协同的工程架构：前端基于 **Vue 3.2 + Vue Router 4 + Axios** 构建四端响应式界面，除首页外其余路由全部按需懒加载，生产态由 Nginx 同源反代 `/api` 与 `/ws`；后端基于 **Java 17 + Spring Boot 3.4.6 + Spring Security (JWT)**，并采取 *MyBatis 与 Spring JDBC 混合持久化策略*——传统列表查询沿用 MyBatis，而高频资金锁表与积分 FIFO 批次更新采用显式 SQL JDBC 精确控制锁序与事务边界。"))
    fig_table(
        DIAG / "diag-architecture.png",
        "图 3-1 饿了吧平台演进总体四层系统架构图",
        ["架构分层", "核心技术栈与关键职责"],
        [
            ["表现接入层", "Vue 3.2 + Router 4 + Axios + Nginx；四端 `meta.role` 守卫、`requestKey` 幂等防连击与同源代理"],
            ["安全观测层", "Spring Security + JJWT + `ApiMetricsFilter`；无状态鉴权、方法级权限隔离与全站请求采点"],
            ["业务领域层", "Spring Boot 3.4.6 + `OrderSettlementService` + `VirtualWallet` + `Points*` + `Loyalty*` + `MonitoringService`"],
            ["缓存消息存储层", "MySQL 8 (InnoDB) + Redis (版本化 Cache-Aside) + RabbitMQ (Direct/DLQ) + DB Outbox 本地事件兜底"],
        ],
        "left",
        0.46,
    )

    add(("h2", "3.2 模块纵向切分与异步交互机制"))
    add(("h4", "集中式积分边界与事务发件箱异步解耦"))
    add(("p", "对照任务书第 3 部分关于“模块划分方式”的工程对比，如果将积分规则分散到订单、评价、签到等业务模块中维护，极易导致规则重复与数据口径分裂。因此本系统采用**第三种集中式划分方案**：上游业务系统仅在事务内向积分系统投递标准化事件（`source`、`eventKey`、`userId`、`amount`），由积分系统集中掌管规则优先级、有效期计算、批次扣减与过期预警，并通过 `points_event` 发件箱结合 RabbitMQ 实现异步削峰与故障保底。"))
    fig(DIAG / "diag-outbox-sequence.png", "图 3-2 DB Outbox + RabbitMQ 异步积分与 Redis Cache-Aside 容错时序图", 5.8)

    add(("h4", "版本化缓存、死信拓扑与无状态鉴权防线"))
    add(("p", "在中间件高可用交互上，系统围绕*“先提交数据库、再递增缓存版本”*与*“Broker 不可用自动转入 30 秒熔断并由调度器接管”*构建双保险；在安全拦截链上，所有演进接口均先经过 JWT 无状态过滤器解析用户身份，再由 `@PreAuthorize` 校验证书角色，并在商家、地址、订单等资源访问点实施严格的数据库归属二次校验。"))
    fig_pair(DIAG / "diag-redis-cache-aside.png", "图 3-3 Redis Cache-Aside 事务后失效与版本化容错降级流程图",
             DIAG / "diag-rabbitmq-outbox-topology.png", "图 3-4 RabbitMQ 持久化队列/死信拓扑与 DB Outbox 防重放图")
    wrap_fig(
        DIAG / "diag-api-auth-security.png",
        "图 3-5 JWT 无状态鉴权、方法级权限隔离与实体归属校验时序图",
        0.52,
        "left",
        [
            "如 **图 3-5** 所示，任何携带伪造 `userId` 的请求均无法绕过服务端零信任防线：顾客端全部个人资产、地址兑换与积分流水接口均从 `CurrentUserService` 解析当前 JWT 主体；商家端对 `/business/{businessId}` 的访问除要求具备 `BUSINESS` 角色外，还必须查询 `BusinessMapper` 验证 `business.userId == currentUserId`，彻底杜绝跨店越权查询或恶意提现。",
            "全局异常处理器 `GlobalExceptionHandler` 将未授权访问、参数校验异常、领域业务拒绝统一映射为规范化的 `HttpResult<T>` 错误响应，既避免内部 SQL 堆栈泄露，也为前端提供了稳定可预期的错误边界展示依据。",
        ]
    )

    add(("h2", "3.3 数据库增量演进设计（四大表域与 19 张核心表）"))
    add(("p", "在保持饿了吧 1.0 原有基础业务表结构完整性的前提下，系统通过 `007_platform_evolution.sql`（11 张核心表）与 `008_optional_features.sql`（8 张忠诚度与扩展表）共增量演进 **19 张数据表**。为防止繁冗的字段字典挤占正文篇幅，全部 19 张表的逐字段数据类型、非空约束与语义说明已系统归档于 **附录 A**，索引策略与仓储 SQL 访问审查归档于 **附录 B**，正文仅展示全局 E-R 关系与四大业务表域的协同设计。"))
    fig_text(
        DIAG / "diag-er-schema.png",
        "图 3-6 平台演进新增数据库 19 张核心表 E-R 关系图",
        "left",
        "19 张演进表四大域职责划分",
        [
            "**钱包账务域（3 张）**：`virtual_wallet`、`wallet_transaction`、`wallet_loan`，支撑双钱包方向流水与逐笔透支追踪。",
            "**积分生命周期域（6 张）**：`points_account`、`points_batch`、`points_operation`、`points_allocation`、`points_frozen_reward`、`points_expiry_notice`。",
            "**会员与营销域（7 张）**：`loyalty_profile`、`loyalty_reward_claim`、`membership_purchase`、`points_product`、`points_redemption`、`points_lottery_draw`、`points_promotion`。",
            "**规则与事件治理域（3 张）**：`platform_policy`、`points_rule`、`points_event`（本地事务发件箱）。",
        ],
        0.54,
    )

    add(("h2", "3.4 后端 RESTful API 架构与核心契约设计"))
    add(("h4", "统一响应信封、版本前缀与幂等契约"))
    add(("p", "演进模块主体接口采用 `/api/v1/` 版本化前缀与 `HttpResult<T>` 统一响应信封（包含 `success`、`code`、`message`、`data`），并接入 SpringDoc OpenAPI / Swagger UI 自动生成交互式接口文档。所有资金变动与高频兑换接口均强制要求前端传入 `requestKey`（8~80 位合法字符）：*同一用户同操作同键同参数重放时幂等返回既有结果，同键篡改金额或目标参数则明确拒绝*，从而妥善应对弱网重试与连击问题。"))
    add(("h4", "四大控制器职责划分与独立监控接口"))
    add(("p", "后端新增入口清晰划分为顾客钱包控制器（`WalletController`，含商家店铺资金通道）、积分与商城控制器（`PointsController`）、会员抽奖与促销控制器（`LoyaltyController`）以及双管理后台控制器（`EvolutionAdminController` 与 `LoyaltyAdminController`），并保持与原 `AssetController`、`OrderController`、`ReviewController` 的平滑联动；此外由 JDK `SimpleHttpServer` 在独立端口暴露只读监控看板 `/apistat` 与 `/apistat/data`。全量 47 个演进端点的速查总表与逐端点源码契约见 **附录 C**，全部 Java Record 请求/响应 DTO 定义见 **附录 D**。"))
    fig_pair(SCRN / "ui-swagger-evolution.png", "图 3-7 后端 Swagger UI (/swagger-ui) 演进模块接口总览实景",
             SCRN / "ui-swagger-wallet-detail.png", "图 3-8 Swagger UI：虚拟钱包控制器 (WalletController) 接口契约实景")
    fig_pair(SCRN / "ui-swagger-points-detail.png", "图 3-9 Swagger UI：积分控制器 (PointsController) 接口契约实景",
             SCRN / "ui-swagger-admin-detail.png", "图 3-10 Swagger UI：运营管理控制器 (EvolutionAdminController) 接口契约实景")
    add(("code", "请求/响应契约示例：钱包快照、充值与提现异常响应", """// 运行期由 finalize_report.py 自动补充说明"""))

    add(("h2", "3.5 前端四端交互与路由隔离设计"))
    add(("p", "前端基于 Vue Router 4 构建覆盖顾客、商家、骑手、管理四端的单页应用体系，通过路由元信息 `meta.role` 与前置导航守卫严格隔离各端入口，彻底消除基线版本中跨端混跳与未授权暴露风险。前端零散请求统一收口至标准演进 API 模块与 `requestKey` 生成器，完整九大核心演进路由映射矩阵见 **附录 F.2**。"))
    fig_text(
        DIAG / "diag-frontend-role-guards.png",
        "图 3-11 前端四端路由权限隔离守卫与统一演进 API 服务封装架构",
        "right",
        "前端工程化改造四大要点",
        [
            "**强角色守卫**：`meta.role` 与登录态角色不匹配时自动拦截并重定向至所属门户。",
            "**零信任用户身份**：移除普通用户端主动传递 `userId` 的旧写法，完全依赖服务端 JWT 解析。",
            "**前端公式同步**：结算积分整步长上限与提现奖励回收预览公式与后端领域层严格一致。",
            "**多主题变量治理**：全量页面统一使用主题 CSS 变量，支持三套皮肤无硬编码色值切换。",
        ],
        0.54,
    )
    add(("code", "前端演进接口契约与积分抵扣步长裁剪（实际接口封装节选）", """// 运行期由 finalize_report.py 自动替换"""))

    # ==================== 第 4 章 ====================
    add(("h1", "第 4 章 核心模块设计与实现"))

    add(("h2", "4.1 虚拟钱包 DDD 充血模型与并发防死锁"))
    add(("h4", "领域金额精度与强不变量防线"))
    add(("p", "虚拟钱包领域聚合根位于 `elm_bk.wallet.domain.VirtualWallet`。全部资金计算统一采用 `BigDecimal`：可用余额 `balance`、待收货冻款 `frozen`、不可提现奖励 `bonus` 与未还本金 `debt` 严格保持 **2 位小数**，而逾期累计利息 `interest` 保留 **8 位小数**中间精度，仅在展示或还款冲抵瞬间按 `RoundingMode.HALF_UP` 结算至分。每次领域状态变更末尾均执行 `verify()` 强不变量自检（确保各资金字段非负且 `bonus <= balance`），从领域模型根部杜绝异常负值或奖励金越界。"))
    fig(DIAG / "diag-wallet-class.png", "图 4-1 虚拟钱包 DDD 充血模型核心类图", 5.8)

    add(("h4", "充值返利、提现按比例回收与双向锁序防死锁"))
    add(("p", "充值达到 `rechargeThreshold` 后按 `rewardRate` 向下取整赠送 `bonus`；提现时先核算可提现本金 `principal = balance - bonus`，超额即抛业务异常，合法则按 `ceil(bonus * amount / principal)` 向上取整回收对应比例奖励金再扣减提现手续费。在订单双钱包流转中，`WalletService.payOrder()` 与 `refundOrder()` 严格对买卖双方钱包 ID 取 `Math.min` 与 `Math.max` 按升序执行 `SELECT ... FOR UPDATE` 行锁；*在 MySQL 默认 REPEATABLE READ 隔离级别下，拿到商家锁后强制二次调用 `findLocked()` 重读交易状态*，既规避相反锁序死锁，又彻底阻断并发重复解冻或退款。"))
    fig_pair(DIAG / "diag-wallet-recharge-withdraw-activity.png", "图 4-2 虚拟钱包充值返利与提现按比例回收奖励 UML 活动图",
             DIAG / "diag-wallet-overdraft-state.png", "图 4-3 会员透支借款状态机与 8 位小数计息/还款流转图")
    fig(DIAG / "diag-wallet-sequence.png", "图 4-4 订单双钱包原子支付、冻结解冻与取消退款时序图", 5.8)

    add(("p", "顾客与商家端钱包前端界面与领域状态实时联动：**图 4-5 至图 4-7** 展示了顾客从资产聚合中心进入我的钱包并执行满千元充值触发 10% 返利的即时变化；**图 4-8 至图 4-10** 则依次呈现提现实时预估手续费与奖励回收、透支借款明细与先息后本还款，以及商家端对“待收货冻结货款”与“可提现经营余额”的清晰隔离展示。"))
    fig_trio(SCRN / "ui-assets-hub.png", "图 4-5 顾客端“钱包与优惠”资产聚合入口",
             SCRN / "ui-wallet-customer.png", "图 4-6 顾客端“我的钱包”初始状态与透支面板",
             SCRN / "ui-wallet-recharge-done.png", "图 4-7 顾客端满 1000 元充值返利 100 元实景")
    fig_trio(SCRN / "ui-wallet-withdraw-preview.png", "图 4-8 提现实时预估手续费与奖励回收提示",
             SCRN / "ui-wallet-overdraft-repay.png", "图 4-9 顾客端透支归还交互与借款筛选实景",
             SCRN / "ui-wallet-merchant.png", "图 4-10 商家端“店铺资金账户”冻款与余额实景")
    add(("code", "VirtualWallet 充血领域方法与 WalletService 防死锁核心源码", """// 运行期由 finalize_report.py 自动替换"""))

    add(("h2", "4.2 积分批次账务、商城兑换与忠诚度营销"))
    add(("h4", "FIFO 批次消耗、退款原效期回滚与冻结解锁"))
    add(("p", "积分系统由 `PointsService`、`PointsQueryService`、`PointsMallService`、`PointsEventService` 与 `PointsScheduler` 协同构成。订单抵扣时校验抵扣积分为 `pointsPerYuan` 整数倍且不超过 `maxDiscountRate` 上限，随后按 `expires_at ASC, id ASC` 逐批消耗未过期批次并记录 `points_allocation`；订单取消退款时回溯分配记录恢复尚未过期的原批次（**已过期批次不再复活延寿**）。订单支付产生的消费奖励暂存于 `points_frozen_reward`，待确认收货通过 `UNFREEZE` 转正，取消订单则写入 `REVOKE` 撤销。"))
    fig(DIAG / "diag-points-class.png", "图 4-11 积分管理、会员营销与异步缓存协同核心类图", 5.8)
    fig_pair(DIAG / "diag-points-fifo-activity.png", "图 4-12 积分批次 FIFO 临近过期优先抵扣与退款回滚 UML 活动图",
             DIAG / "diag-points-expiry-activity.png", "图 4-13 积分定时过期清理与临近到期预警活动图")

    add(("h4", "积分商城原子兑换、三级会员、并发抽奖与组合促销"))
    add(("p", "积分商城 `PointsMallService.redeem()` 在单事务内校验收货地址归属、以 `WHERE id = ? AND enabled = TRUE AND stock >= 1` 原子扣减库存，并固化不可变收货地址快照，同时依靠 `(user_id, request_key)` 唯一索引阻断并发重复扣分。忠诚度营销模块实现白银/黄金/钻石三级付费开通与续费（*拒绝有效高阶会员低价降级购买*），利用 `loyalty_reward_claim` 保证一次性等级赠分（100/200/300 分）与年度生日当天奖励不重复发放；月度抽奖通过行锁串行校验自然月配额杜绝超发，组合促销则按 `priority DESC` 查询匹配首个生效高优活动并实时渲染于首页横幅。"))
    fig_pair(DIAG / "diag-points-mall-sequence.png", "图 4-14 积分商城原子兑换与地址快照时序图",
             DIAG / "diag-loyalty-promotion-activity.png", "图 4-15 付费会员续费、月度抽奖防超发与组合促销活动图")

    add(("p", "以下 5 组紧凑三联屏依次呈现了顾客从积分查询、每日签到、商城礼品兑换、浏览首页促销与参与会员抽奖，到加购下单、历史订单跟踪与个人生态中心的全流程实机交互界面："))
    fig_trio(SCRN / "ui-points-center.png", "图 4-16 顾客端“我的积分”中心实景",
             SCRN / "ui-points-checkin-batches.png", "图 4-17 每日签到入账与多批次有效期列表",
             SCRN / "ui-points-redeem-done.png", "图 4-18 积分商城兑换与地址选择入口实景")
    fig_trio(SCRN / "ui-home-promotions.png", "图 4-19 首页顶部积分促销活动实时横幅",
             SCRN / "ui-promotions-catalog.png", "图 4-20 积分促销活动中心与限定商品直购",
             SCRN / "ui-membership-lottery.png", "图 4-21 会员中心付费续费与月度概率抽奖")
    fig_trio(SCRN / "ui-membership-birthday.png", "图 4-22 会员中心个人生日绑定与年度领分",
             SCRN / "ui-business-detail-cart.png", "图 4-23 顾客端店铺菜品浏览与购物车加购",
             SCRN / "ui-customer-cart.png", "图 4-24 顾客端独立购物车与多商家分单结算")
    fig_trio(SCRN / "ui-order-list-customer.png", "图 4-25 顾客端历史订单列表与多状态标签",
             SCRN / "ui-order-detail-customer.png", "图 4-26 顾客端待支付订单详情与收货信息",
             SCRN / "ui-customer-favorites.png", "图 4-27 顾客端我的收藏列表（JWT 确定归属）")
    fig_trio(SCRN / "ui-customer-profile.png", "图 4-28 顾客端个人中心与钱包优惠/主题入口",
             SCRN / "ui-customer-preferences.png", "图 4-29 顾客端多套主题皮肤与消费偏好设置",
             SCRN / "ui-customer-aichat.png", "图 4-30 顾客端 AI 智能客服与菜品推荐助手")
    add(("code", "积分 FIFO 扣减、退款按原效期回滚与冻结奖励解冻源码（PointsService.java 节选）", """// 运行期由 finalize_report.py 自动替换"""))

    add(("h2", "4.3 高可用中间件：Redis Cache-Aside 与 RabbitMQ Outbox"))
    add(("h4", "事务提交后版本化缓存失效机制"))
    add(("p", "开启 Redis 缓存（`app.integrations.redis.enabled=true`）后，`PointsCache` 为用户积分账户维护 `points:account:{userId}:{userVer}:{policyVer}` 版本化快照，TTL 上限 30 秒且不晚于最早批次失效时间。写事务通过 `TransactionSynchronizationManager.afterCommit()` 在数据库真正提交后才递增版本号，读路径回填缓存前复检版本号是否仍与读取初期一致，从而在并发读写场景下彻底拦截旧快照回填。"))
    add(("h4", "持久化 Direct 队列、死信隔离与 30 秒熔断保底"))
    add(("p", "`PointsMessageConfiguration` 声明持久化 Direct 交换机 `eleme.points.events`、主队列 `eleme.points.awards`（开启 Publisher Confirms 与 `mandatory=true`）及死信队列 `eleme.points.failed`。当 RabbitMQ Broker 断连或确认超时时，`PointsMessageBridge` 立即触发 **30 秒投递熔断窗口**跳过阻塞等待，依托本地同事务落库的 `points_event` 发件箱由 `PointsScheduler`（每轮 5 秒退避重试、上限 10 次）完成兜底发奖，并在消费者入口以 `FOR UPDATE` 锁定事件行复查订单状态，杜绝重复入账或取消后补分。"))
    add(("code", "Redis 版本化 Cache-Aside 与事务提交后失效实现（PointsCache.java 节选）", """// 运行期由 finalize_report.py 自动替换"""))

    add(("h2", "4.4 运营配置中心与四端协同管理后台"))
    add(("p", "针对任务书“规则非固定、需具备在线动态治理能力”的要求，管理端打造了 `/admin/evolution`（钱包策略、积分规则与商城、API 监控阈值）与 `/admin/loyalty`（会员权益、万分比抽奖奖池、组合促销、预警策略）两大运营台，所有配置动态持久化至 `platform_policy` 与规则表并主动刷新缓存。同时商家端接单出餐、骑手端抢单配送与全端统一登录页共同构成完整闭环。"))
    fig_trio(SCRN / "ui-admin-evolution-wallet.png", "图 4-31 演进后台：虚拟钱包返利/费率/透支治理",
             SCRN / "ui-admin-evolution-points.png", "图 4-32 演进后台：积分规则、兑换比例与商品",
             SCRN / "ui-admin-evolution-monitor.png", "图 4-33 演进后台：API 监控阈值与告警面板")
    fig_trio(SCRN / "ui-admin-loyalty-membership.png", "图 4-34 忠诚度后台：分级会员价格/额度/倍率",
             SCRN / "ui-admin-loyalty-lottery.png", "图 4-35 忠诚度后台：月度抽奖万分比奖池配置",
             SCRN / "ui-admin-loyalty-promo.png", "图 4-36 忠诚度后台：多条件组合促销活动管理")
    fig_pair(SCRN / "ui-admin-home.png", "图 4-37 管理员工作台首页与全站治理导航实景",
             SCRN / "ui-admin-evolution-events.png", "图 4-38 管理员：积分规则与商品管理运行态（事件重试见接口测试）")
    fig_pair(SCRN / "ui-admin-loyalty-warnings.png", "图 4-39 管理员：会员权益与抽奖配置运行态（预警参数见源码测试）",
             SCRN / "ui-admin-users.png", "图 4-40 管理员账号权限与启用状态治理实景")
    fig_pair(SCRN / "ui-admin-businesses.png", "图 4-41 管理员入驻商家信息管理实景",
             SCRN / "ui-admin-riders.png", "图 4-42 管理员骑手资质审核与运力管理实景")
    fig_trio(SCRN / "ui-merchant-business.png", "图 4-43 商家端店铺经营中心入口",
             SCRN / "ui-merchant-orders.png", "图 4-44 商家端接单制作与出餐流转",
             SCRN / "ui-merchant-reviews.png", "图 4-45 商家端顾客评价查看与互动")
    fig_pair(SCRN / "ui-rider-dashboard.png", "图 4-46 骑手端待抢单与配送任务实时工作台实景",
             SCRN / "ui-login-page.png", "图 4-47 全端统一登录页（含角色选择与后端端校验）实景")

    add(("h2", "4.5 可扩展 API 监控告警与独立 SimpleHttpServer"))
    add(("h4", "路径模板收敛、60 秒有序时间桶与多通道告警隔离"))
    add(("p", "参考《设计模式之美》的经典监控设计，`ApiMetricsFilter` 拦截全站 `/api/**` 请求并优先读取 Spring `BEST_MATCHING_PATTERN_ATTRIBUTE` 将路径参数归并为接口模板（未命中路由统一归至 `/api/UNMATCHED`），防止恶意探测撑爆内存。`ApiMetrics` 为各模板维护 60 秒 `NavigableMap<Long, Bucket>` 有序时间桶，精确统计瞬时 TPS、60 秒平均 TPS、峰值 TPS、平均延迟与 `>=400` 错误率；`MonitoringService` 在启动延迟 5 秒后每轮间隔 1 秒评估启用规则，采用严格大于判定与 CAS 原子冷却戳防告警风暴，并逐一调用日志、管理员 `type=7` 站内信与 `EmailAlertChannel`（单通道异常独立隔离）。"))
    fig(DIAG / "diag-monitoring-class.png", "图 4-48 API 运行监控与可扩展告警模块核心类图", 5.8)
    fig(DIAG / "diag-monitoring-pipeline.png", "图 4-49 API 监控采集、告警评估与独立 HTTP 服务架构图", 5.8)

    add(("h4", "独立守护线程 SimpleHttpServer 与多通道实测凭证"))
    add(("p", "当 `app.monitoring.server.enabled=true` 时，系统使用 JDK 内置 `HttpServer` 在 `127.0.0.1:8888`（2 守护线程隔离）提供只读 GET 端点 `/apistat` 与 `/apistat/data`，内嵌自动轮询与 SVG 可视化图表，即便在业务 Tomcat 线程池高负载饱和时，监控看板仍可保持独立、低延迟的实时响应。"))
    wrap_fig(
        DIAG / "ev-smtp-alert-mail.png",
        "图 4-50 真实捕获的 SMTP API 告警邮件渲染凭证（mailbox.jsonl 解码）",
        0.50,
        "right",
        [
            "如 **图 4-50** 所示，当管理员在后台开启运行时邮件开关并将某接口 TPS 或错误率阈值调低后，短时间并发压测会触发 `EmailAlertChannel` 向指定运维收件箱投递中文告警邮件（包含触发接口模板、当前观测值、设定阈值与时间戳），同时站内信与监控页面底部记录同步刷新。",
            "需要说明的是，该邮件能力受*应用环境变量开关*与*后台运行时策略*双重约束，专用于 API 异常态势通知，不与积分临近到期站内信预警混用；**图 4-51 至图 4-53** 进一步展示了独立监控页面指标汇总、底部告警记录与管理员站内信实景。",
        ]
    )
    fig_trio(SCRN / "ui-apistat-overview.png", "图 4-51 独立看板 /apistat 指标汇总表",
             SCRN / "ui-apistat-alerts.png", "图 4-52 /apistat 底部告警触发记录面板",
             SCRN / "ui-admin-notifications.png", "图 4-53 管理员站内信 API 告警 (type=7)")

    # ==================== 第 5 章 ====================
    add(("h1", "第 5 章 全层次测试验证、真实联调与故障容错验收"))

    add(("h2", "5.1 四层验证金字塔与运行证据口径"))
    add(("p", "为避免纯 H2 内存数据库与 Mock 测试掩盖 MySQL 隔离级别锁快照、JDBC 时间精度及真实消息中间件断连问题，我们建设了覆盖**领域/切片单元测试、真实中间件集成测试、Chrome 浏览器端到端验收以及进程级故障注入**的四层质量防线。同时本报告严格区隔*生成前实时复测结果*与*历史原生联调保存日志*，确保每项数据均具备可复核的 XML 或原始日志溯源。"))
    fig(DIAG / "diag-test-summary.png", "图 5-1 全层次自动化测试、真实中间件联调与容错验收总览", 5.8)
    add(("callout", "关于无 Docker 原生等价环境联调说明",
         "因当前宿主机操作账户尚未加入 docker 用户组，未直接运行 docker compose up；我们严格按照 docker-compose.demo.yml 完全一致的网络端口与拓扑，在宿主机原生拉起 MySQL 8.0.46、Redis 6.0.16、RabbitMQ 4.1.8、本地 SMTP 服务与 Chrome 无头浏览器完成了全部真实服务测试、端到端验收与故障注入实验（Redis 6.0.16 与 Compose 定义的 Redis 7.4 在本系统所用的 string/incr/TTL 指令集上行为完全兼容）。"))

    add(("h2", "5.2 自动化回归、真实联调与故障注入汇总"))
    add(("p", "在本次报告生成前实时复测中，后端默认 Maven 回归运行 **398 项用例**（其中 **394 项通过**，4 项原生基础设施测试按条件跳过，0 失败、0 错误），前端 Node 原生测试套件 **243 / 243 全部通过**，仓库规范与 18 项架构防退化检查全绿。此外，基于真实 MySQL 8.0.46、Redis 6.0.16、RabbitMQ 4.1.8 保留的 `2026-11-16` 历史验收实录完整覆盖了 79 项全链路集成用例、11 项 Playwright 浏览器交互用例与 7 项进程级故障注入实验。全部代表性场景矩阵及 58 个真实 `@Test` 方法源码索引与原始断言均详见 **附录 E**，原始日志摘要归档于 **附录 G**。"))
    add(("compact_table",
         ["验证层级 / 执行工具", "运行环境与覆盖规模", "通过情况与证据口径"],
         [
             ["后端默认回归 (`./mvnw test`)", "JDK 17 + H2 + MockMvc（58 个测试类）", "本次复测：运行 398 项，394 通过，4 原生跳过，0 失败"],
             ["前端单测与构建 (`npm test/build`)", "Node v22 原生测试 + Vue CLI 生产构建", "本次复测：243 / 243 通过，完整产出 `dist`（有体积提示，无错误）"],
             ["仓库与架构静态守卫", "`check-repository.mjs` & `check-architecture.sh`", "仓库规范检查通过 + 18 / 18 架构规则通过"],
             ["真实中间件全链路 (`ELEME_NATIVE_TESTS`)", "真实 MySQL 8 + Redis 6 + RabbitMQ 4", "历史实录（2026-11-16）：79 项全链路（含 4 项原生基础设施用例）"],
             ["Playwright 端到端 & 进程故障注入", "真实 Chrome 浏览器 & 启停 Redis/MQ/Java", "历史实录（2026-11-16）：11 项 E2E + 7 项故障注入（FI-01~FI-07）全绿"],
         ],
         "表 5-1 全层次测试验证、真实联调与历史验收口径总览"))
    fig_pair(DIAG / "ev-test-backend-mvn.png", "图 5-2 后端 Maven 全量回归日志节选排版图（398 项运行 0 失败）",
             DIAG / "ev-test-frontend-node.png", "图 5-3 前端 243 项单元测试日志节选（构建另按历史结果注明）")
    fig_pair(DIAG / "ev-test-native-infra.png", "图 5-4 历史七项故障注入日志节选排版图（未在本次重跑）",
             DIAG / "ev-mysql-ledger-audit.png", "图 5-5 联调后直接查询 MySQL 8.0.46 账务表的真实落库核账实录")

    add(("h2", "5.3 关键容错与端到端业务闭环剖析"))
    add(("h4", "四端全链路端到端验证重点"))
    add(("p", "Playwright 端到端验收围绕“角色隔离、资金守恒、异步入账、回滚一致性与多通道告警”展开：验证顾客从首页促销直购出发，默认勾选整百积分抵扣并触发会员透支完成支付后，商家端 `/merchant/wallet` 立即计入冻结货款；随后经商家出餐、骑手送达、顾客确认收货瞬间完成货款解冻与消费积分转正；若改走取消订单路径，则准确执行“先冲抵借款再退余额、抵扣积分按原有效期恢复、冻结奖励撤销”的全量回滚。"))
    add(("h4", "中间件断连降级与幂等防重放验证"))
    add(("p", "在故障注入实验中，运行态强行停止 `redis-server` 后积分查询与生日奖励无缝回源 MySQL，重启后依据版本号重建最新缓存；停止 RabbitMQ Broker 后每日签到经 30 秒熔断窗口直接落库 `points_event(PENDING)` 并由调度器保底入账；重放已标记 `DONE` 的 AMQP 消息时消费者锁定事件行直接幂等确认跳过，实现**基础设施故障期间核心业务不中断、恢复后账务零重发**。"))

    # ==================== 第 6 章 ====================
    add(("h1", "第 6 章 部署与运维指南"))

    add(("h2", "6.1 Docker Compose 一键演示部署与原生拓扑对照"))
    add(("p", "项目根目录提供完整的 `docker-compose.demo.yml` 七容器编排文件（`mysql`、`migrate`、`redis`、`rabbitmq`、`mailpit`、`backend`、`frontend`）。在安全设计上，所有宿主机暴露端口默认绑定本地回环 `127.0.0.1`，且由 `ensure-demo-env.sh` 强制生成 64 位随机 `JWT_SECRET`，杜绝弱默认密钥或端口公网裸露风险。"))
    fig_text(
        DIAG / "diag-deploy-topology.png",
        "图 6-1 Docker Compose 七容器编排与宿主机原生等价联调部署拓扑图",
        "left",
        "核心服务端口与回环安全对照",
        [
            "**前端入口**：Compose `18081` / 原生 `28081`（同源反代 `/api` 与 `/ws`）。",
            "**后端 & Swagger**：Compose `18080` / 原生 `28080`。",
            "**独立监控看板**：`127.0.0.1:8888/apistat` / 原生 `28888/apistat`。",
            "**Mailpit & RabbitMQ**：邮件收件箱 `18025`（原生 SMTP `21025`）；MQ 控制台 `15672`（原生 `25679`）。",
            "**MySQL & Redis**：内部容器网络 `3306 / 6379`（原生 `23306 / 26379`）。",
        ],
        0.54,
    )
    fig(DIAG / "ev-compose-yaml-overview.png", "图 6-2 docker-compose.demo.yml 七容器健康探测与启动依赖链路", 5.8)

    add(("h2", "6.2 环境配置治理与存量数据库平滑升级"))
    add(("h4", "分层配置开关与演示隔离"))
    add(("p", "系统通过环境变量精细控制外部集成能力与演示边界：例如 `APP_DEMO_ENABLED` 控制是否开放模拟充值与宽松兜底支付（生产环境强制关闭）；`POINTS_REDIS_ENABLED` 与 `POINTS_RABBITMQ_ENABLED` 允许在轻量部署时独立降级为纯数据库模式；`API_MONITOR_ENABLED` 与 `API_ALERT_EMAIL_ENABLED` 则结合后台运行时策略共同控制独立看板与 SMTP 告警邮件通道。完整环境变量字典与默认值说明见 **附录 F.3**。"))
    add(("h4", "基于既有 1.0 数据库的幂等增量升级"))
    add(("p", "在已有饿了吧 1.0 存量 MySQL 数据库上升级部署时，切忌直接覆盖数据目录，而应按序执行 `003`、`005`、`007`、`008` 增量迁移脚本（Compose `migrate` 容器已预置该顺序，应用首次访问也会完成基础初始化校验），即可在完整保留历史用户、店铺、菜品与订单档案的同时无缝启用全部平台演进能力。"))
    add(("code", "标准一键演示部署与健康核验命令", """# 1. 拉取演进主分支代码并生成本地随机密钥（写入 .env，已配置 .gitignore 忽略）
git clone --branch main https://github.com/Fwlyii/eleme-platform-evolution.git
cd eleme-platform-evolution
bash scripts/ensure-demo-env.sh

# 2. 编排启动完整七容器演示环境（migrate 完成增量迁移后退出）
docker compose -f docker-compose.demo.yml up -d --build
docker compose -f docker-compose.demo.yml ps -a"""))

    # ==================== 第 7 章 ====================
    add(("h1", "第 7 章 问题排查、实践反思与总结"))

    add(("h2", "7.1 联调中定位并解决的关键工程问题"))
    add(("p", "从单元测试向真实 MySQL 8、Redis、RabbitMQ 与浏览器全链路推进的过程中，团队定位并从根因上修复了 6 项具有典型工程代表性的并发与一致性隐患："))
    add(("h4", "并发隔离级别与缓存脏写治理（PR-01 ~ PR-03）"))
    add(("p", "**PR-01 MySQL REPEATABLE READ 快照重读**：先读后锁易导致并发重复解冻，我们在 `WalletService.completeOrder` 与 `refundOrder` 获取商家行锁后强制二次 `findLocked()` 重读。**PR-02 提现回收边界**在 `VirtualWallet.withdraw()` 严格以 `principal = balance - bonus` 作分母向上取整并末尾 `verify()`。**PR-03 Redis 脏回填**通过在 `PointsCache` 注册 `afterCommit()` 递增版本并写前校验予以根治。"))
    add(("h4", "中间件阻塞、监控内存膨胀与历史测试兼容（PR-04 ~ PR-06）"))
    add(("p", "**PR-04 RabbitMQ 断连拖慢下单响应**：在 `PointsMessageBridge` 引入 **30 秒投递熔断窗口**，发生投递异常后立即回退至已落库的 `points_event` 发件箱由调度器接管补偿，避免阻塞前端请求。**PR-05 路由模板聚合缺失导致监控内存膨胀**：强制优先读取 Spring `BEST_MATCHING_PATTERN_ATTRIBUTE` 归并路径参数，并将未匹配探测统一收敛至 `/api/UNMATCHED`。**PR-06 旧测试迁移缺口**：补全测试环境增量迁移清单与前端支付桩，使全量回归测试达成 0 失败。"))
    add(("compact_table",
         ["问题编号", "故障现象与真实根因", "根因级修复方案与回归验证"],
         [
             ["PR-01", "REPEATABLE READ 隔离级别先读后锁导致并发重复结算", "获取商家行锁后强制二次 `findLocked()` 重读流水，经并发集成测试回归通过"],
             ["PR-02", "极端部分提现下奖励金回收分母偏差风险", "领域方法强制以 `principal = balance - bonus` 向上取整回收并末尾 `verify()`"],
             ["PR-03", "事务内部删缓存引起并发读线程将旧库值回填 Redis", "`PointsCache` 改为 `afterCommit()` 递增版本号 + 回填前版本一致复检"],
             ["PR-04", "RabbitMQ Broker 宕机时同步 Confirm 阻塞下单接口", "`PointsMessageBridge` 引入 30s 熔断窗口，兜底交由本地 DB Outbox 调度补偿"],
             ["PR-05", "原始带参 URI 导致监控窗口指标碎片膨胀", "按 Spring 路由模板归并指标，未知路径收敛至 `/api/UNMATCHED`"],
             ["PR-06", "1.0 历史测试基线缺少新表与新积分步长适配", "补齐测试迁移脚本并同步更新前端支付测试桩，后端 394 + 前端 243 全绿"],
         ],
         "表 7-1 关键工程根因问题排查与修复汇总"))

    add(("h2", "7.2 实践反思与系统能力边界"))
    add(("h4", "真实中间件与充血领域模型的工程启示"))
    add(("p", "**真实中间件联调不可替代**：虽然 H2 + MockMvc 能以极高速度反馈业务逻辑错误，但 InnoDB 行锁与快照读交互、JDBC 时间字段截断、AMQP 断连重连退避以及浏览器响应式布局裁切，唯有依托真实 MySQL + Redis + RabbitMQ + Playwright 全链路才能充分暴露。另一方面，让 `VirtualWallet` 充血聚合承载所有资金算术与不变量校验、而 `WalletService` 专注锁序与持久化，使领域单测编写成本显著下降，也从代码结构上有效防范了跨模块直接改写数据库表所引发的账务状态撕裂隐患。"))
    add(("h4", "清晰坦诚的系统能力边界"))
    add(("p", "作为课程演进成果，本系统充值、提现与支付均属于模拟账务，未接入真实银行或微信/支付宝验签回调；API 监控基于单机 60 秒有序时间桶实现，未来集群化可外置迁移至 Redis 或 Prometheus。"))

    add(("h2", "7.3 总结与未来展望"))
    add(("p", "本次实践围绕“饿了吧 1.0”完成了任务书要求的四大核心任务及全部选做扩展能力：落地前后端分层边界重构与 18 条架构防退化守卫、DDD 虚拟钱包与透支计息、FIFO 批次积分与忠诚度营销、Redis/RabbitMQ 高可用异步机制及独立监控告警看板。"))
    add(("p", "未来可进一步接入 OpenTelemetry 链路追踪、持久化时序监控指标与第三方支付沙箱验签。"))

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


INLINE_TOKEN_RE = re.compile(r'(`[^`]+`|\*\*[^*\n]+?\*\*|\*[^\s*\n](?:[^*\n]*?[^\s*])?\*)')


def add_formatted_runs(p, text, size=10.2, base_bold=False, color=RGBColor(0x1E, 0x29, 0x3B)):
    tokens = INLINE_TOKEN_RE.split(str(text))
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('`') and tok.endswith('`') and len(tok) >= 2:
            r = p.add_run(tok[1:-1])
            set_run_font(r, name="DejaVu Sans Mono", size=max(8.5, size - 0.8), bold=base_bold, color=RGBColor(0x0F, 0x3A, 0x56))
        elif tok.startswith('**') and tok.endswith('**') and len(tok) >= 4:
            r = p.add_run(tok[2:-2])
            set_run_font(r, size=size, bold=True, color=color)
        elif tok.startswith('*') and tok.endswith('*') and len(tok) >= 3:
            r = p.add_run(tok[1:-1])
            set_run_font(r, size=size, bold=base_bold, color=color)
            r.italic = True
        else:
            r = p.add_run(tok)
            set_run_font(r, size=size, bold=base_bold, color=color)


def add_docx_table(doc, headers, rows, font_size=8.5):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, "CBDCE8")
    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:tblHeader'))
    trPr.append(OxmlElement('w:cantSplit'))
    for j, h in enumerate(headers):
        set_cell_bg(hdr_cells[j], "0D5C82")
        set_cell_margins(hdr_cells[j], 65, 65, 85, 85)
        hdr_cells[j].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        add_formatted_runs(hdr_cells[j].paragraphs[0], str(h), size=font_size + 0.2, base_bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    for i, row_data in enumerate(rows):
        row_obj = tbl.rows[i + 1]
        r_trPr = row_obj._tr.get_or_add_trPr()
        r_trPr.append(OxmlElement('w:cantSplit'))
        bg = "F7FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row_obj.cells[j]
            set_cell_bg(cell, bg)
            set_cell_margins(cell, 50, 50, 80, 80)
            add_formatted_runs(cell.paragraphs[0], str(val), size=font_size, base_bold=(j == 0), color=RGBColor(0x1E, 0x29, 0x3B))
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_docx_fig_row(doc, items, max_each_w, max_each_h):
    tbl = doc.add_table(rows=2, cols=len(items))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, "FFFFFF")
    for idx, (ppath, cap) in enumerate(items):
        with Image.open(ppath) as im:
            w_px, h_px = im.size
        aspect = h_px / w_px
        w_in = min(max_each_w, max_each_h / aspect if aspect > 1.15 else max_each_w)
        cell = tbl.rows[0].cells[idx]
        set_cell_margins(cell, 25, 25, 35, 35)
        cp_img = cell.paragraphs[0]
        cp_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp_img.add_run().add_picture(str(ppath), width=Inches(w_in))
        cap_cell = tbl.rows[1].cells[idx]
        set_cell_margins(cap_cell, 15, 35, 35, 35)
        cp_txt = cap_cell.paragraphs[0]
        cp_txt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cr = cp_txt.add_run(cap)
        set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x47, 0x55, 0x69))
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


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
        elif kind == "h4":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(b[1])
            set_run_font(r, size=10.5, bold=True, color=RGBColor(0x0D, 0x5C, 0x82))
        elif kind == "p":
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.42
            p.paragraph_format.space_after = Pt(5)
            add_formatted_runs(p, b[1], size=10.2)
        elif kind == "bullets":
            for item in b[1]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Inches(0.2)
                p.paragraph_format.line_spacing = 1.38
                p.paragraph_format.space_after = Pt(3)
                add_formatted_runs(p, "• " + item, size=10.0)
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
            add_formatted_runs(cp, b[2], size=9.6)
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(3)
        elif kind in ("table", "compact_table"):
            if kind == "compact_table" and len(b) > 3 and b[3]:
                cp = doc.add_paragraph()
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.space_before = Pt(4)
                cp.paragraph_format.space_after = Pt(2)
                cp.paragraph_format.keep_with_next = True
                cr = cp.add_run(b[3])
                set_run_font(cr, size=9.2, bold=True, color=RGBColor(0x33, 0x41, 0x55))
            add_docx_table(doc, b[1], b[2])
        elif kind == "code":
            _, title, body = b
            cp = doc.add_paragraph()
            cp.paragraph_format.space_before = Pt(4)
            cp.paragraph_format.space_after = Pt(2)
            cp.paragraph_format.keep_with_next = True
            cr = cp.add_run("代码/契约：" + title)
            set_run_font(cr, size=9.4, bold=True, color=RGBColor(0x0D, 0x5C, 0x82))
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "D1DCE5")
            cell = tbl.rows[0].cells[0]
            cell.width = Inches(6.5)
            set_cell_bg(cell, "F4F7FA")
            set_cell_margins(cell, 80, 80, 110, 110)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(body.strip())
            set_run_font(r, name="DejaVu Sans Mono", size=8.0, color=RGBColor(0x0F, 0x3A, 0x56))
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
            add_docx_fig_row(doc, [(p1, c1), (p2, c2)], 3.05, 3.8)
        elif kind == "fig_trio":
            _, p1, c1, p2, c2, p3, c3 = b
            add_docx_fig_row(doc, [(p1, c1), (p2, c2), (p3, c3)], 2.0, 3.1)
        elif kind == "wrap_fig":
            _, path, cap, _, side, paras = b
            tbl = doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "FFFFFF")
            fig_idx = 1 if side == "right" else 0
            txt_idx = 0 if side == "right" else 1
            c_txt = tbl.rows[0].cells[txt_idx]
            c_fig = tbl.rows[0].cells[fig_idx]
            c_txt.width = Inches(3.7)
            c_fig.width = Inches(2.8)
            set_cell_margins(c_txt, 40, 40, 60, 60)
            set_cell_margins(c_fig, 40, 40, 60, 60)
            for idx_p, para in enumerate(paras):
                tp_node = c_txt.paragraphs[0] if idx_p == 0 else c_txt.add_paragraph()
                tp_node.paragraph_format.line_spacing = 1.38
                tp_node.paragraph_format.space_after = Pt(4)
                add_formatted_runs(tp_node, para, size=9.8)
            with Image.open(path) as im:
                w_px, h_px = im.size
            aspect = h_px / w_px
            w_in = min(2.6, 3.2 / aspect if aspect > 1.15 else 2.6)
            fp = c_fig.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fp.add_run().add_picture(str(path), width=Inches(w_in))
            fcap = c_fig.add_paragraph()
            fcap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cr = fcap.add_run(cap)
            set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x47, 0x55, 0x69))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "fig_text":
            _, path, cap, side, box_title, items, _ = b
            tbl = doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "DCE6EE")
            fig_idx = 0 if side == "left" else 1
            txt_idx = 1 if side == "left" else 0
            c_fig = tbl.rows[0].cells[fig_idx]
            c_txt = tbl.rows[0].cells[txt_idx]
            c_fig.width = Inches(3.4)
            c_txt.width = Inches(3.1)
            set_cell_bg(c_txt, "EEF6FB")
            set_cell_margins(c_fig, 50, 50, 60, 60)
            set_cell_margins(c_txt, 70, 70, 90, 90)
            with Image.open(path) as im:
                w_px, h_px = im.size
            aspect = h_px / w_px
            w_in = min(3.2, 3.3 / aspect if aspect > 1.15 else 3.2)
            fp = c_fig.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fp.add_run().add_picture(str(path), width=Inches(w_in))
            fcap = c_fig.add_paragraph()
            fcap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cr = fcap.add_run(cap)
            set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x47, 0x55, 0x69))
            tp_head = c_txt.paragraphs[0]
            tp_head.paragraph_format.space_after = Pt(4)
            r_bt = tp_head.add_run(box_title)
            set_run_font(r_bt, size=9.8, bold=True, color=RGBColor(0x0B, 0x4F, 0x75))
            if isinstance(items, (list, tuple)):
                for item in items:
                    ip = c_txt.add_paragraph()
                    ip.paragraph_format.line_spacing = 1.3
                    ip.paragraph_format.space_after = Pt(2.5)
                    add_formatted_runs(ip, "• " + item, size=9.0)
            else:
                ip = c_txt.add_paragraph()
                add_formatted_runs(ip, str(items), size=9.2)
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "fig_table":
            _, path, cap, headers, rows, side, _ = b
            # Render diagram then compact table cleanly in DOCX
            with Image.open(path) as im:
                w_px, h_px = im.size
            aspect = h_px / w_px
            w_in = min(5.4, 3.8 / aspect if aspect > 1.25 else 5.4)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(path), width=Inches(w_in))
            cp = doc.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cr = cp.add_run(cap)
            set_run_font(cr, size=9.0, bold=True, color=RGBColor(0x47, 0x55, 0x69))
            add_docx_table(doc, headers, rows, font_size=8.6)

    doc.save(str(OUT_DOCX))
    print(f"Saved DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB)")
