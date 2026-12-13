#!/usr/bin/env python3
"""Shared report blocks, schema extraction and editable Word rendering."""
import html
import json
import os
import re
import subprocess
from pathlib import Path
from PIL import Image

import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "docs" / "report-assets"
DIAG = ASSETS / "diagrams"
SCRN = ASSETS / "screens"
OUT_DOCX = REPO / "docs" / "软件工程中级实践-饿了吧平台演进实验报告.docx"
OUT_PDF = REPO / "docs" / "软件工程中级实践-饿了吧平台演进实验报告.pdf"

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
    ("virtual_wallet", "interest"): "累计逾期单利（8 位小数中间精度，避免过早舍入）",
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
    ("points_batch", "id"): "积分批次自增主键（临期优先扣减的次级排序键）",
    ("points_batch", "user_id"): "积分所属用户 ID",
    ("points_batch", "original_points"): "该批次初始发放积分数量",
    ("points_batch", "remaining"): "该批次当前尚未消耗且未过期的剩余可用积分",
    ("points_batch", "expires_at"): "批次失效时间戳（优先扣减最早到期的未过期批次）",
    ("points_batch", "source"): "积分来源渠道：ORDER / REVIEW / ACTIVITY / BIRTHDAY / MEMBERSHIP / LOTTERY / REPAY / LEGACY",
    ("points_batch", "reference_key"): "发放幂等业务键，防止同一事件重复生成积分批次",
    ("points_operation", "id"): "积分变更审计流水自增主键",
    ("points_operation", "user_id"): "用户 ID",
    ("points_operation", "kind"): "流水类型：EARN / SPEND / REFUND / EXPIRE / UNFREEZE / REVOKE",
    ("points_operation", "reference_key"): "关联业务幂等键（联合 uk_points_operation 保证操作唯一记录）",
    ("points_operation", "points_delta"): "积分变化量（入账/退回为正，抵扣/兑换/过期清零为负）",
    ("points_operation", "description"): "面向用户展示的可读中文流水说明",
    ("points_operation", "created_at"): "流水记录时间戳",
    ("points_allocation", "user_id"): "用户 ID",
    ("points_allocation", "reference_key"): "消费业务键（订单 ORDER:<orderId> 或商城 MALL:<userId>:<key>）",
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
    ("points_event", "status"): "事件状态：PENDING / DONE / FAILED",
    ("points_event", "attempts"): "已重试投递或处理次数",
    ("points_event", "next_attempt_at"): "下次允许处理时间；失败延后 5 秒，发布成功延后 30 秒再查",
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
    ("loyalty_reward_claim", "source"): "一次性/周期奖励类型：MEMBERSHIP / BIRTHDAY / LIKE / COLLECT / REPAY",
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
    ("wallet_loan", "due_date"): "开单时按账户 debtSince 加免息天数记录的截止日期",
    ("wallet_loan", "daily_rate"): "开单时记录的日利率快照；当前账户计息未读取该字段",
    ("wallet_loan", "status"): "表内 PENDING / REPAID；查询还会按日期派生 OVERDUE",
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
def _extract_java_method(relative, name):
    from appendices import closing_index, mask_java
    text = (REPO / relative).read_text(encoding="utf-8")
    masked = mask_java(text)
    match = re.search(r'^[ \t]*(?:(?:public|private|protected|static|final|synchronized)[ \t]+)*[A-Za-z0-9_<>,.?\[\]]+[ \t]+' + re.escape(name) + r'\s*\(', masked, re.M)
    if match is None:
        raise ValueError(f"Method {name} missing from {relative}")
    start = masked.index("{", match.start())
    snippet_start = match.start()
    while snippet_start > 0:
        previous_start = text.rfind('\n', 0, snippet_start - 1) + 1
        if not text[previous_start:snippet_start].strip().startswith('@'):
            break
        snippet_start = previous_start
    return text[snippet_start:closing_index(masked, start)]


def build_sections():
    import chapters_1_3
    import chapters_4
    import chapters_5_7
    return (
        chapters_1_3.build_chapters_1_3(REPO, DIAG, SCRN, _extract_java_method)
        + chapters_4.build_chapter_4(REPO, DIAG, SCRN, _extract_java_method)
        + chapters_5_7.build_chapters_5_7(REPO, DIAG, SCRN, _extract_java_method)
    )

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


def set_table_borders(table, border_color="CCCCCC"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_p_bottom_border(p, color="555555", sz="12"):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def set_run_font(run, name="Noto Sans CJK SC", size=10.5, bold=False, color=RGBColor(0, 0, 0)):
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
    set_run_font(r1, size=8.5, color=RGBColor(0x55, 0x55, 0x55))
    fldSimple = OxmlElement('w:fldSimple')
    fldSimple.set(qn('w:instr'), 'PAGE')
    p._p.append(fldSimple)
    r2 = p.add_run(" 页 / 共 ")
    set_run_font(r2, size=8.5, color=RGBColor(0x55, 0x55, 0x55))
    fldSimple2 = OxmlElement('w:fldSimple')
    fldSimple2.set(qn('w:instr'), 'NUMPAGES')
    p._p.append(fldSimple2)
    r3 = p.add_run(" 页")
    set_run_font(r3, size=8.5, color=RGBColor(0x55, 0x55, 0x55))

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("《软件工程中级实践》实验报告 · 饿了吧平台演进实践")
    set_run_font(hr, size=8.5, color=RGBColor(0x55, 0x55, 0x55))


def configure_heading_styles(doc):
    for level, size, color, sb, sa in [
        ("Heading 1", 16, RGBColor(0, 0, 0), 14, 6),
        ("Heading 2", 13, RGBColor(0, 0, 0), 11, 4),
        ("Heading 3", 11, RGBColor(0, 0, 0), 8, 3),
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

    for level, size, bold, indent in [('TOC 1', 11, True, 0), ('TOC 2', 10, False, 0.7)]:
        style = doc.styles[level] if level in doc.styles else doc.styles.add_style(level, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles['Normal']
        style.font.name = 'Noto Sans CJK SC'
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.left_indent = Cm(indent)
        style.paragraph_format.space_before = Pt(6 if bold else 0)
        style.paragraph_format.space_after = Pt(2)
        style.paragraph_format.line_spacing = 1.05
        style.paragraph_format.keep_with_next = bold


INLINE_TOKEN_RE = re.compile(r'(`[^`]+`|\*\*[^*\n]+?\*\*|\*[^\s*\n](?:[^*\n]*?[^\s*])?\*)')


def add_formatted_runs(p, text, size=10.2, base_bold=False, color=RGBColor(0, 0, 0)):
    tokens = INLINE_TOKEN_RE.split(str(text))
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('`') and tok.endswith('`') and len(tok) >= 2:
            r = p.add_run(tok[1:-1])
            set_run_font(r, name="DejaVu Sans Mono", size=max(8.5, size - 0.8), bold=base_bold, color=RGBColor(0, 0, 0))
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


def add_bullet_paragraph(p, text, size=10.0):
    indent = (p.paragraph_format.left_indent or Pt(0)) + Pt(12)
    p.paragraph_format.left_indent = indent
    p.paragraph_format.first_line_indent = Pt(-12)
    p.paragraph_format.tab_stops.add_tab_stop(indent)
    marker = p.add_run('▹\t')
    set_run_font(marker, size=size, bold=True, color=RGBColor(0x00, 0x55, 0x8C))
    add_formatted_runs(p, text, size=size)


def add_docx_table(doc, headers, rows, font_size=8.5):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, "CCCCCC")
    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:tblHeader'))
    trPr.append(OxmlElement('w:cantSplit'))
    for j, h in enumerate(headers):
        hdr_cells[j].paragraphs[0].paragraph_format.keep_with_next = True
        set_cell_bg(hdr_cells[j], "F2F2F2")
        set_cell_margins(hdr_cells[j], 65, 65, 85, 85)
        hdr_cells[j].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        add_formatted_runs(hdr_cells[j].paragraphs[0], str(h), size=font_size + 0.2, base_bold=True, color=RGBColor(0, 0, 0))
    for i, row_data in enumerate(rows):
        row_obj = tbl.rows[i + 1]
        r_trPr = row_obj._tr.get_or_add_trPr()
        r_trPr.append(OxmlElement('w:cantSplit'))
        bg = "FAFAFA" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row_obj.cells[j]
            if len(rows) <= 5 and i < len(rows) - 1:
                cell.paragraphs[0].paragraph_format.keep_with_next = True
            set_cell_bg(cell, bg)
            set_cell_margins(cell, 50, 50, 80, 80)
            add_formatted_runs(cell.paragraphs[0], str(val), size=font_size, base_bold=(j == 0), color=RGBColor(0, 0, 0))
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
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(cell, 25, 25, 35, 35)
        cp_img = cell.paragraphs[0]
        cp_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp_img.paragraph_format.keep_with_next = True
        cp_img.add_run().add_picture(str(ppath), width=Inches(w_in))
        cap_cell = tbl.rows[1].cells[idx]
        set_cell_margins(cap_cell, 15, 35, 35, 35)
        cp_txt = cap_cell.paragraphs[0]
        cp_txt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cr = cp_txt.add_run(cap)
        set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x55, 0x55, 0x55))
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
    set_run_font(r, size=12, bold=True, color=RGBColor(0, 0, 0))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("《软件工程中级实践》实验报告")
    set_run_font(r, size=26, bold=True, color=RGBColor(0, 0, 0))

    cover_rows = [
        ("学院", "软件学院"),
        ("专业", "软件工程"),
        ("年级", "2024 级"),
        ("学号", "姓名"),
        ("3024244438", "范文丽"),
        ("3024232129", "李承文"),
        ("3024244137", "赵紫怡"),
        ("3024244140", "仲禹潼"),
        ("修订日期", "2026 年 12 月 13 日"),
    ]
    ctbl = doc.add_table(rows=len(cover_rows), cols=2)
    ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(ctbl, "BBBBBB")
    for idx, (k, v) in enumerate(cover_rows):
        row = ctbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(1.85)
        c1.width = Inches(4.65)
        set_cell_bg(c0, "F5F5F5")
        set_cell_bg(c1, "FFFFFF")
        set_cell_margins(c0, 110, 110, 140, 140)
        set_cell_margins(c1, 110, 110, 140, 140)
        r0 = c0.paragraphs[0].add_run(k)
        set_run_font(r0, size=10.5, bold=True, color=RGBColor(0, 0, 0))
        r1 = c1.paragraphs[0].add_run(v)
        set_run_font(r1, size=10.5, color=RGBColor(0, 0, 0))

    doc.add_page_break()

    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_after = Pt(12)
    tr = tp.add_run("目    录")
    set_run_font(tr, size=18, bold=True, color=RGBColor(0, 0, 0))
    add_p_bottom_border(tp)

    for block in blocks:
        if block[0] in ('h1', 'h2'):
            is_chapter = block[0] == 'h1'
            paragraph = doc.add_paragraph(style='TOC 1' if is_chapter else 'TOC 2')
            run = paragraph.add_run(block[1])
            set_run_font(run, size=11 if is_chapter else 10, bold=is_chapter, color=RGBColor(0, 0, 0))

    doc.add_page_break()

    first_h1 = True
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            p = doc.add_heading(b[1], level=1)
            p.paragraph_format.page_break_before = not first_h1
            first_h1 = False
            for run in p.runs:
                set_run_font(run, size=16, bold=True, color=RGBColor(0, 0, 0))
            add_p_bottom_border(p)
        elif kind == "h2":
            p = doc.add_heading(b[1], level=2)
            for run in p.runs:
                set_run_font(run, size=12.5, bold=True, color=RGBColor(0, 0, 0))
        elif kind == "h3":
            p = doc.add_heading(b[1], level=3)
            for run in p.runs:
                set_run_font(run, size=11, bold=True, color=RGBColor(0, 0, 0))
        elif kind == "h4":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(b[1])
            set_run_font(r, size=10.5, bold=True, color=RGBColor(0, 0, 0))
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
                add_bullet_paragraph(p, item, size=10.0)
        elif kind == "callout":
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "CCCCCC")
            cell = tbl.rows[0].cells[0]
            cell.width = Inches(6.5)
            set_cell_bg(cell, "F5F5F5")
            set_cell_margins(cell, 110, 110, 140, 140)
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_after = Pt(3)
            r_t = cp.add_run(b[1] + "\n")
            set_run_font(r_t, size=10.2, bold=True, color=RGBColor(0, 0, 0))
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
                set_run_font(cr, size=9.2, bold=True, color=RGBColor(0, 0, 0))
            add_docx_table(doc, b[1], b[2])
        elif kind == "code":
            _, title, body = b
            cp = doc.add_paragraph()
            cp.paragraph_format.space_before = Pt(4)
            cp.paragraph_format.space_after = Pt(2)
            cp.paragraph_format.keep_with_next = True
            cr = cp.add_run("代码/契约：" + title)
            set_run_font(cr, size=9.4, bold=True, color=RGBColor(0, 0, 0))
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "CCCCCC")
            cell = tbl.rows[0].cells[0]
            cell.width = Inches(6.5)
            set_cell_bg(cell, "F7F7F7")
            set_cell_margins(cell, 80, 80, 110, 110)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.15
            if len(body.splitlines()) <= 28:
                p.paragraph_format.keep_together = True
            r = p.add_run(body.strip())
            set_run_font(r, name="DejaVu Sans Mono", size=8.0, color=RGBColor(0, 0, 0))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "fig":
            _, path, cap, max_w, *_ = b
            with Image.open(path) as im:
                w_px, h_px = im.size
            aspect = h_px / w_px
            max_height = 6.3 if Path(path).stem.startswith('diag-') else 4.4
            if Path(path).stem.startswith('diag-'):
                manifest = json.loads((ASSETS / 'diagram-manifest.json').read_text(encoding='utf8'))
                diagram = next(item for item in manifest if item['name'] == Path(path).stem)
                max_w = min(max_w, 10.5 * diagram['width_pt'] / (72 * diagram['minimum_font_pt']))
            w_in = min(max_w, max_height / aspect)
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
            set_run_font(cr, size=9.0, bold=True, color=RGBColor(0x55, 0x55, 0x55))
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
            set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x55, 0x55, 0x55))
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
        elif kind == "fig_text":
            _, path, cap, side, box_title, items, _ = b
            tbl = doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(tbl, "CCCCCC")
            fig_idx = 0 if side == "left" else 1
            txt_idx = 1 if side == "left" else 0
            c_fig = tbl.rows[0].cells[fig_idx]
            c_txt = tbl.rows[0].cells[txt_idx]
            c_fig.width = Inches(3.4)
            c_txt.width = Inches(3.1)
            set_cell_bg(c_txt, "F5F5F5")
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
            set_run_font(cr, size=8.4, bold=True, color=RGBColor(0x55, 0x55, 0x55))
            tp_head = c_txt.paragraphs[0]
            tp_head.paragraph_format.space_after = Pt(4)
            r_bt = tp_head.add_run(box_title)
            set_run_font(r_bt, size=9.8, bold=True, color=RGBColor(0, 0, 0))
            if isinstance(items, (list, tuple)):
                for item in items:
                    ip = c_txt.add_paragraph()
                    ip.paragraph_format.line_spacing = 1.3
                    ip.paragraph_format.space_after = Pt(2.5)
                    add_bullet_paragraph(ip, item, size=9.0)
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
            set_run_font(cr, size=9.0, bold=True, color=RGBColor(0x55, 0x55, 0x55))
            add_docx_table(doc, headers, rows, font_size=8.6)

    doc.save(str(OUT_DOCX))
    print(f"Saved DOCX: {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB)")
