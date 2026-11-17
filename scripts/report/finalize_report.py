import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import docx
import pypdf
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

import base_report as base
from appendices import api_appendix, closing_index, dto_appendix, evidence_appendix, mask_java, schema_appendix, test_appendix
from review_notes import review_blocks


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
TEMP = Path(os.environ.get('REPORT_WORK', '/tmp/eleme-report-assets'))


def source_method(relative, name):
    text = (ROOT / relative).read_text()
    masked = mask_java(text)
    match = re.search(r'(?:public|private|protected)\s+[^;{}=]+?\b' + re.escape(name) + r'\s*\(', masked)
    if match is None:
        raise ValueError(f'Method {name} missing from {relative}')
    start = masked.index('{', match.start())
    return text[match.start():closing_index(masked, start)]


def collect_evidence():
    destination = ASSETS / 'evidence'
    destination.mkdir(parents=True, exist_ok=True)
    if not (TEMP / 'evidence/backend-final.log').exists():
        for filename in ['backend-summary.txt', 'frontend-summary.txt', 'browser-historical.log', 'faults-historical.log', 'native-summary.txt']:
            assert (destination / filename).exists(), f'Missing saved evidence: {filename}'
        return
    backend = (TEMP / 'evidence/backend-final.log').read_text()
    frontend = (TEMP / 'evidence/frontend-final.log').read_text()
    assert 'BUILD SUCCESS' in backend and 'Failures: 0, Errors: 0, Skipped: 4' in backend
    assert '# pass 243' in frontend and '# fail 0' in frontend
    backend_lines = [line for line in backend.splitlines() if any(term in line for term in ['Tests run:', 'BUILD SUCCESS', 'Total time:', 'Finished at:'])]
    (destination / 'backend-summary.txt').write_text('\n'.join(backend_lines) + '\n')
    (destination / 'frontend-summary.txt').write_text('\n'.join(line for line in frontend.splitlines() if line.startswith('# ') and any(term in line for term in ['tests ', 'pass ', 'fail ', 'skipped ', 'duration_ms '])) + '\n')
    original = Path('/tmp/eleme-native')
    for original_name, saved_name in [('browser.log', 'browser-historical.log'), ('faults.log', 'faults-historical.log'), ('native-final-tests.log', 'native-historical.log')]:
        shutil.copy2(original / original_name, destination / saved_name)
    native = (destination / 'native-historical.log').read_text()
    excerpts = [line for line in native.splitlines() if any(term in line for term in ['NativeInfrastructureJourneyTest', 'EvolutionJourneyTest', 'OrderNameSnapshotJourneyTest']) and any(term in line for term in ['Starting ', 'Started ', 'Found @SpringBootConfiguration'])]
    (destination / 'native-summary.txt').write_text('历史来源：2026-11-16 native-final-tests.log。此文件采用静默 Maven 日志，未保留完整 Surefire 总结；不据此声称本次重跑 79 项。\n' + '\n'.join(excerpts[:9]) + '\n')
    shutil.copy2(TEMP / 'mysql-audit.txt', destination / 'mysql-audit-historical.txt')
    xml_dir = destination / 'junit'
    xml_dir.mkdir(exist_ok=True)
    for file in (ROOT / 'backend/target/surefire-reports').glob('TEST-*.xml'):
        tree = ET.parse(file)
        suite = tree.getroot()
        for element in list(suite):
            if element.tag in ['properties', 'system-out', 'system-err']:
                suite.remove(element)
            elif element.tag == 'testcase':
                for child in list(element):
                    if child.tag in ['system-out', 'system-err']:
                        element.remove(child)
        tree.write(xml_dir / file.name, encoding='utf-8', xml_declaration=True)


REPLACEMENTS = {
    'RingBucket': '时间桶',
    '环形桶': '滑动时间桶',
    '树状桶': '有序时间桶',
    'eleme.points.exchange': 'eleme.points.events',
    'eleme.points.queue': 'eleme.points.awards',
    'eleme.points.dlq': 'eleme.points.failed',
    'PointsMessagingTopology': 'PointsMessageConfiguration',
    'Topic Exchange': 'Direct Exchange',
    'Topic 持久队列': 'Direct 持久队列',
    '每 5 秒评估': '启动延迟 5 秒、之后每轮延迟 1 秒评估',
    '每 5s 评估': '延迟 1 秒逐轮评估',
    '30 秒原子熔断器': '30 秒投递熔断窗口',
    'PointsEventService 引入 30 秒': 'PointsMessageBridge 引入 30 秒',
    'PointsEventService 自动进入 30 秒': 'PointsMessageBridge 自动进入 30 秒',
    '白银(50)/黄金(100)/钻石(200)': '白银(100)/黄金(200)/钻石(300)',
    '50/100/200 分': '100/200/300 分',
    '生日绑定与年度领分': '生日首次绑定与年度当日领分',
    '绑定 / 更新个人生日': '绑定个人生日（设定后不可更改）',
    'DEDuct': 'SPEND',
    'DEDUCT': 'SPEND',
    'REFUND_EXPIRED': 'REFUND',
    'UNFREEZE_CANCEL': 'REVOKE',
    'PENDING / RETRYING / DONE / FAILED': 'PENDING / DONE / FAILED',
    '指数退避下一次允许重试': '固定五秒退避下一次允许重试',
    '三级会员/抽奖/促销': '三级会员、抽奖与促销',
    '生产级': '课程演进实现的',
    '根除死锁': '降低已覆盖路径的死锁风险',
    '彻底消除并发互转死锁': '通过固定锁序规避相反加锁顺序',
    '100% 兼容可用': '保留原接口并通过现有回归用例',
    '100% 业务可用': '在已测试故障场景下回退数据库处理',
    '若事务提交成功：触发 afterCommit()': '若事务提交成功：触发 afterCommit()',
    '发放等级奖励（50/100/200 分）': '发放等级奖励（100/200/300 分）',
    '所有新增与重构演进接口统一采用': '演进模块主体接口采用',
    '可扩展告警规则与通知通道 + 独立只读进程展示': '可扩展告警规则与通知通道 + 独立端口展示',
    '校验会员有效且当前月份匹配生日月份': '校验当前为生日当天，按当前有效等级发分',
    '保留最高等级并累加有效期': '拒绝降级购买，续费累加有效期',
    '初始化与 001~008 迁移': '003、005、007、008 指定迁移',
    '后端 Maven 全量回归测试实录': '后端 Maven 全量回归日志节选排版图',
    '前端 243 项单元测试与生产打包实录': '前端 243 项单元测试日志节选（构建另按历史结果注明）',
    '真实 MySQL/Redis/RabbitMQ 79 项全链路与 7 项故障注入实录': '历史七项故障注入日志节选排版图（未在本次重跑）',
    '积分商城兑换实物礼品与地址快照历史记录实景': '积分商城商品与地址选择入口实景（此图未展示兑换成功凭证）',
    '订单详情、积分抵扣明细与配送状态实景': '待支付订单详情与商品、收货信息实景',
    'Outbox 异步积分事件状态监控与人工重试面板': '积分规则与兑换商品管理运行页面（事件能力见接口和测试证据）',
    '积分到期提前预警天数与 SMTP 邮件通道配置': '会员权益与抽奖配置页面运行态（预警实现见源码与测试）',
    '全部写操作基于': '演进控制器通过',
    '无警告报错完整产出dist': '存在体积与依赖提示，未出现构建错误，完整产出dist',
    '（0 错误）': '（有体积提示，无编译错误）',
    '未过期批次，已过期批次不复活': '未过期批次，已过期批次不复活',
    '先息后本且禁止使用奖励金': '先息后本且禁止使用奖励金',
}


def clean_text(text):
    for old, new in REPLACEMENTS.items():
        text = text.replace(old, new)
    text = text.replace('与可选 SMTP 邮件', '')
    text = text.replace('单机内存 60 秒环形桶', '单机内存 60 秒有序时间桶')
    text = text.replace('启动时自动执行新增数据库迁移', '部署时执行指定数据库增量迁移')
    text = text.replace('按 priority DESC 动态计算', '按 priority DESC 查询后选择首条匹配')
    text = text.replace('去重站内信与可选 SMTP 邮件', '去重站内信')
    text = text.replace('去重站内信站内信', '去重站内信')
    text = text.replace('积分临近到期提醒邮件', 'API 告警邮件')
    text = text.replace('积分到期提前预警天数与 SMTP 邮件通道配置', '积分到期站内信预警与独立 API 邮件告警配置')
    text = text.replace('定时过期清理与多通道临近到期预警', '定时过期清理与临近到期站内信预警')
    text = text.replace('白银/黄金/钻石付费开通与续费；保留最高等级与累加有效期', '白银/黄金/钻石付费开通与续费；拒绝降级购买，续费累加有效期')
    text = text.replace('会员付费开通/续费保留最高有效等级并叠加周期', '会员付费开通/续费拒绝降级购买并叠加周期')
    text = text.replace('模拟签名', '示例签名')
    return text


def fix_table_parser():
    original = base.parse_migration_tables
    def parse():
        tables = original()
        corrected = []
        for migration, name, fields, constraints in tables:
            source = (ROOT / 'backend/db/migrations' / migration).read_text()
            body = re.search(r'CREATE TABLE IF NOT EXISTS\s+' + name + r'\s*\((.*?)\)\s*;', source, re.S).group(1)
            rows = []
            for field_name, field_type, nullable, default, key, meaning in fields:
                line = next(line.strip().rstrip(',') for line in body.splitlines() if re.match(re.escape(field_name) + r'\s', line.strip()))
                default_match = re.search(r"DEFAULT\s+('[^']*'|\S+)", line)
                default = default_match.group(1) if default_match else ('AUTO_INCREMENT' if 'AUTO_INCREMENT' in line else '—')
                keys = [key] if key != '—' else []
                for constraint in constraints:
                    if re.search(r'\b' + field_name + r'\b', constraint):
                        keys.append('PK' if constraint.upper().startswith('PRIMARY') else 'UK' if constraint.upper().startswith('UNIQUE') else 'FK' if constraint.upper().startswith('FOREIGN') else 'INDEX')
                if 'PK' in keys:
                    nullable = 'NOT NULL（主键）'
                if name == 'wallet_loan' and field_name == 'status':
                    meaning = 'PENDING 或 REPAID；页面按到期日推导逾期标签，退款核销通过未还本金变化表示。'
                if name == 'loyalty_reward_claim' and field_name == 'source':
                    meaning = '会员去重来源，如 MEMBERSHIP、BIRTHDAY 与 LIKE/COLLECT/REPAY 行为来源。'
                rows.append((field_name, field_type, nullable, default, '/'.join(dict.fromkeys(keys)) or '—', clean_text(meaning)))
            corrected.append((migration, name, rows, constraints))
        return corrected
    base.parse_migration_tables = parse


def sanitize(blocks):
    output = []
    invalid_test_names = ['VirtualWalletDomainTest', 'PointsServiceTest', 'PointsMallServiceTest', 'WalletServiceTest', 'MonitoringServiceTest', 'OrderSettlementRollbackTest', 'MarketingServiceTest']
    for block in blocks:
        kind = block[0]
        if kind == 'code':
            title = block[1]
            if '请求/响应契约示例' in title:
                examples = [('h3', title + '（结构以附录 C 的真实 record 为准）'), ('p', '接口成功码为 OK，成功 message 为 null；无细分代码的 APIException 返回 HTTP 409 与 WITHOUT_ERROR_CODE。请求金额使用十进制元，请求键为 8—80 位字母、数字、下划线或短横线。示意请求：POST /api/v1/wallet/recharge，JSON 为 {"amount":1000.00,"requestKey":"report_example_001"}；商城请求为 {"productId":1,"addressId":1,"requestKey":"report_example_002"}。这是请求构造说明，没有在生成报告时执行转账。')]
                output.extend(examples)
                continue
            if 'VirtualWallet' in title:
                relative = 'backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java'
                output.append(('code', title + '（原文）', '\n\n'.join(source_method(relative, method) for method in ['recharge', 'withdraw', 'pay', 'accrueInterest'])))
                continue
            if 'WalletService' in title:
                output.append(('code', title + '（原文）', source_method('backend/src/main/java/elm_bk/wallet/service/WalletService.java', 'payOrder')))
                continue
            if 'PointsService.java' in title:
                relative = 'backend/src/main/java/elm_bk/points/service/PointsService.java'
                output.append(('code', title + '（原文）', '\n\n'.join(source_method(relative, method) for method in ['useForOrder', 'refundOrder'])))
                continue
            if 'PointsCache.java' in title:
                relative = 'backend/src/main/java/elm_bk/points/cache/PointsCache.java'
                output.append(('code', title + '（原文）', '\n\n'.join(source_method(relative, method) for method in ['put', 'evict', 'afterCommit'])))
                continue
            if '唯一结算门面' in title:
                output.append(('code', title + '（原文）', source_method('backend/src/main/java/elm_bk/service/OrderSettlementService.java', 'settlePayment')))
                continue
            if '前端演进接口' in title:
                source = (ROOT / 'frontend/src/api/evolution.js')
                if not source.exists():
                    source = ROOT / 'frontend/src/services/evolutionApi.js'
                if source.exists():
                    output.append(('code', f'{source.relative_to(ROOT)} 实际接口封装（节选）', '\n'.join(source.read_text().splitlines()[:45])))
                continue
        if kind == 'table' and any(name in str(block) for name in invalid_test_names):
            output.append(('p', '后端代表性测试以附录 D 的实际测试类、方法与本次 JUnit XML 对照为准；该附录记录领域资金校验、批次退款、并发抽奖、缓存竞态及监控窗口等断言。'))
            continue
        if kind == 'table' and 'FE-01' in str(block):
            rows = []
            for file in sorted((ROOT / 'frontend/tests').glob('*.test.mjs')):
                if any(term in file.name for term in ['evolution', 'loyalty', 'api-contract', 'auth', 'payment', 'theme']):
                    names = re.findall(r"\btest\(['\"]([^'\"]+)", file.read_text())
                    rows.append([str(file.relative_to(ROOT)), '；'.join(names[:4])])
            output.append(('table', ['前端真实测试文件', '实际 test 名称摘录（完整 243 项见日志）'], rows))
            continue
        if kind == 'table' and 'E2E-01' in str(block):
            historical = (ASSETS / 'evidence/browser-historical.log').read_text().splitlines()
            output.append(('table', ['历史验收序号', '2026-11-16 保存的原始 PASS 日志（本次未重跑）'], [[str(index), line] for index, line in enumerate(historical, 1)]))
            continue
        if kind == 'table' and '79 / 79 全部通过' in str(block):
            block = (kind, block[1], [[cell.replace('79 / 79 全部通过（EvolutionJourney 36 + OrderNameSnapshot 39 + NativeInfrastructure 4）', '历史会话报告 79 / 79；本次未重跑。保留原始服务日志，但其静默输出没有完整 Surefire 汇总。').replace('58 个测试类', '以本次 JUnit XML 类计数为准') for cell in row] for row in block[2]])
        if kind == 'table' and 'BE-' in str(block):
            continue
        if kind == 'p' and '严格按照 docker-compose' in block[1]:
            block = (kind, '历史联调以相同模块拓扑启动了原生 MySQL 8.0.46、Redis 6.0.16、RabbitMQ 4.1.8、本地 SMTP 与 Chrome，但不等同于直接执行 Compose 镜像验证。原生端口与 Compose 映射不同，见部署对照；本次只重跑默认前后端测试，历史 79 项原生服务规模与 11/7 项验收记录按日期分列。')
        if kind == 'callout':
            block = (kind, block[1], '历史服务联调采用原生进程及隔离数据库，版本、端口与容器配置存在差异。2026-11-17 本次复核重新运行默认后端和前端套件；原生 79 项规模来自历史会话，当前保留日志为静默模式，未重跑该套件，也不将历史 PASS 当作本次新执行结果。')
        if kind == 'p' and '启动迁移器' in block[1]:
            block = (kind, block[1].replace('且由应用启动迁移器与 Docker migrate 容器在幂等检查后自动执行', '迁移由部署脚本与 Compose migrate 服务执行，应用自身不包含启动自动迁移器'))
        if kind == 'p' and '默认配置启动应用' in block[1]:
            block = (kind, '已有数据库升级前先备份 schema 与数据，核对已执行的迁移，再按依赖执行缺少的 SQL。Compose migrate 实际挂载并执行 003、005、007、008；基础 schema 与种子由 MySQL 新目录初始化时导入。应用启动本身不自动扫描并执行迁移。请勿对生产库直接导入演示种子，勿把删除数据目录作为升级步骤。')
        if kind == 'p' and '全部新增' in block[1]:
            block = (kind, block[1])
        def transform(value):
            if isinstance(value, str):
                return clean_text(value)
            if isinstance(value, (tuple, list)):
                return type(value)(transform(part) for part in value)
            return value
        cleaned = transform(block)
        if kind == 'fig_pair' and all('/diagrams/' in str(cleaned[index]) for index in [1, 3]):
            output.extend([('fig', cleaned[1], cleaned[2], 6.2), ('fig', cleaned[3], cleaned[4], 6.2)])
        else:
            output.append(cleaned)
    return output


def word_navigation():
    document = docx.Document(base.OUT_DOCX)
    paragraphs = document.paragraphs
    toc_start = next(index for index, paragraph in enumerate(paragraphs) if paragraph.text == '目    录')
    first_heading = next(index for index, paragraph in enumerate(paragraphs) if paragraph.style.name == 'Heading 1')
    cached = paragraphs[toc_start + 1]
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    instruction = OxmlElement('w:instrText'); instruction.set(qn('xml:space'), 'preserve'); instruction.text = ' TOC \\o "1-3" \\h \\z \\u '
    separator = OxmlElement('w:fldChar'); separator.set(qn('w:fldCharType'), 'separate')
    run = OxmlElement('w:r'); run.extend([begin, instruction, separator]); cached._p.insert(0, run)
    last = paragraphs[first_heading - 2]
    end_run = OxmlElement('w:r'); end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end'); end_run.append(end); last._p.append(end_run)
    settings = document.settings.element
    update = OxmlElement('w:updateFields'); update.set(qn('w:val'), 'true'); settings.append(update)
    for section in document.sections:
        section.page_width = docx.shared.Cm(21)
        section.page_height = docx.shared.Cm(29.7)
    document.save(base.OUT_DOCX)


def stats(path):
    document = docx.Document(path)
    paragraph_chars = sum(len(paragraph.text.strip()) for paragraph in document.paragraphs)
    cell_chars = sum(len(cell.text.strip()) for table in document.tables for row in table.rows for cell in row.cells)
    xml_chars = sum(len(node.text or '') for node in document.element.iter(qn('w:t')))
    chinese = sum(len(re.findall(r'[\u4e00-\u9fff]', node.text or '')) for node in document.element.iter(qn('w:t')))
    image_ids = [node.get(qn('r:embed')) for node in document.element.iter(qn('a:blip'))]
    return {'paragraph_characters': paragraph_chars, 'table_characters': cell_chars, 'comparable_characters': paragraph_chars + cell_chars, 'xml_unique_characters': xml_chars, 'chinese_characters': chinese, 'illustrations': len(image_ids), 'unique_image_relationships': len(set(image_ids)), 'tables_including_layout': len(document.tables), 'heading_styles': dict(Counter(paragraph.style.name for paragraph in document.paragraphs if paragraph.style.name.startswith('Heading')))}


def main():
    collect_evidence()
    fix_table_parser()
    base.DIAG = ASSETS / 'diagrams'
    base.SCRN = ASSETS / 'screens'
    def persist(value):
        if isinstance(value, Path) and value.suffix == '.png':
            if value.is_relative_to(ASSETS):
                assert value.exists()
                return value
            target = ASSETS / value.relative_to(TEMP)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(value, target)
            return target
        if isinstance(value, (tuple, list)):
            return type(value)(persist(part) for part in value)
        return value
    raw = [persist(block) for block in base.build_sections()]
    blocks = sanitize(raw)
    api_blocks, api_inventory = api_appendix(ROOT)
    test_blocks, test_inventory = test_appendix(ROOT)
    blocks += review_blocks() + api_blocks + schema_appendix(ROOT, base.parse_migration_tables()) + dto_appendix(ROOT) + test_blocks + evidence_appendix(ASSETS)
    figures = []
    for block in blocks:
        if block[0] == 'fig':
            pairs = [(block[1], block[2])]
        elif block[0] == 'fig_pair':
            pairs = [(block[1], block[2]), (block[3], block[4])]
        else:
            continue
        for path, caption in pairs:
            figures.append({'path': str(path.relative_to(ROOT)), 'caption': caption, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'kind': '运行页面截图' if '/screens/' in str(path) else '日志排版图' if path.name.startswith('ev-') and any(term in path.name for term in ['test-', 'smtp-', 'mysql-', 'arch-']) else '设计示意图'})
    manifest = {'date': '2026-11-17', 'endpoints': api_inventory, 'tests': test_inventory, 'figures': figures}
    (ASSETS / 'inventory.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    base.generate_docx(blocks)
    word_navigation()
    base.generate_pdf(blocks)
    html_file = base.OUT_HTML
    text = html_file.read_text()
    text = text.replace('.code-wrap { margin: 8px 0 12px 0; break-inside: avoid; }', '.code-wrap { margin: 8px 0 12px 0; break-inside: auto; }')
    text = text.replace('word-break: break-all;', 'overflow-wrap: anywhere; word-break: break-word;')
    text = text.replace('word-break: break-word;', 'overflow-wrap: anywhere; word-break: break-word;')
    html_file.write_text(text)
    summary = {'current': stats(base.OUT_DOCX), 'references': {file.stem: stats(file) for file in sorted((ROOT / 'guide').glob('*.docx'))}, 'pdf_pages': len(pypdf.PdfReader(base.OUT_PDF).pages), 'api_endpoints': len(api_inventory), 'test_methods': len(test_inventory)}
    (ASSETS / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
