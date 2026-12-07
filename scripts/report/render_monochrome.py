import hashlib
import html
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
SOURCES = ASSETS / 'diagram-sources'
OUTPUT = ASSETS / 'diagrams'
FONT = 'Noto Sans CJK SC'


def quote(value):
    return json.dumps(str(value), ensure_ascii=False)


class Diagram:
    def __init__(self, name, direction='TB', ranksep='0.52', nodesep='0.35', margin='0.17,0.11', node_font=16, edge_font=14):
        self.name = name
        self.lines = [
            'digraph diagram {',
            f'graph [rankdir={direction}, bgcolor="white", pad="0.16", nodesep="{nodesep}", ranksep="{ranksep}", splines=polyline, outputorder=edgesfirst, fontname="{FONT}"];',
            f'node [shape=box, fontname="{FONT}", fontsize={node_font}, color="black", fontcolor="black", penwidth=1.0, margin="{margin}"];',
            f'edge [fontname="{FONT}", fontsize={edge_font}, color="black", fontcolor="black", arrowsize=0.75, penwidth=0.9];',
        ]

    def node(self, identifier, label, shape='box', **attributes):
        values = {'label': label, 'shape': shape, **attributes}
        self.lines.append(quote(identifier) + ' [' + ','.join(f'{key}={quote(value)}' for key, value in values.items()) + '];')
        return self

    def class_box(self, identifier, title, fields=(), methods=(), stereotype=None):
        heading = (html.escape(stereotype) + '<BR/>' if stereotype else '') + '<B>' + html.escape(title) + '</B>'
        rows = ['<TR><TD ALIGN="CENTER">' + heading + '</TD></TR>']
        for items in (fields, methods):
            if items:
                rows.append('<TR><TD ALIGN="LEFT">' + '<BR ALIGN="LEFT"/>'.join(html.escape(item) for item in items) + '<BR ALIGN="LEFT"/></TD></TR>')
        self.lines.append(quote(identifier) + ' [shape=plain, label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="8">' + ''.join(rows) + '</TABLE>>];')
        return self

    def edge(self, source, target, label='', **attributes):
        if attributes.get('style') == 'dashed' and 'arrowhead' not in attributes:
            attributes['arrowhead'] = 'vee'
        values = {'label': label, **attributes}
        self.lines.append(quote(source) + ' -> ' + quote(target) + ' [' + ','.join(f'{key}={quote(value)}' for key, value in values.items()) + '];')
        return self

    def rank(self, *identifiers):
        self.lines.append('{rank=same;' + ';'.join(map(quote, identifiers)) + ';}')
        return self

    def flow(self, steps):
        for identifier, label, shape in steps:
            self.node(identifier, label, shape, **({'style': 'rounded'} if shape == 'box' else {}))
        for first, second in zip(steps, steps[1:]):
            self.edge(first[0], second[0])
        return self

    def write(self):
        source = SOURCES / (self.name + '.dot')
        source.write_text('\n'.join(self.lines + ['}']) + '\n')
        for extension in ('svg', 'pdf', 'png'):
            command = ['dot', '-T' + extension]
            if extension == 'png':
                command.append('-Gdpi=220')
            subprocess.run([*command, str(source), '-o', str(OUTPUT / (self.name + '.' + extension))], check=True, capture_output=True)


def use_case(name, actors, cases, links):
    diagram = Diagram(name, 'LR')
    for identifier, label in actors:
        diagram.node(identifier, '«actor»\n' + label, 'box')
    diagram.lines.append('subgraph cluster_system { label="系统边界"; color="black"; fontname="' + FONT + '"; fontsize=16;')
    for identifier, label in cases:
        diagram.node(identifier, label, 'ellipse')
    diagram.lines.append('}')
    for source, target in links:
        diagram.edge(source, target, arrowhead='none')
    return diagram


def sequence(name, participants, messages):
    width = max(820, len(participants) * 230)
    height = 135 + len(messages) * 70
    positions = [115 + index * 230 for index in range(len(participants))]
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                '<rect width="100%" height="100%" fill="white"/>',
                '<defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L9,4 L0,8" fill="none" stroke="black" stroke-width="1.3"/></marker></defs>',
                f'<g font-family="{FONT}" font-size="21" fill="black" stroke-width="1.1">']
    for position, label in zip(positions, participants):
        elements += [f'<rect x="{position-100}" y="15" width="200" height="52" fill="white" stroke="black"/>',
                     f'<text x="{position}" y="48" text-anchor="middle">{html.escape(label)}</text>',
                     f'<line x1="{position}" y1="67" x2="{position}" y2="{height-15}" stroke="black" stroke-dasharray="7,5"/>']
    for index, (source, target, label, reply) in enumerate(messages):
        left, right = positions[source], positions[target]
        top = 115 + index * 70
        dash = ' stroke-dasharray="6,4"' if reply else ''
        if source == target:
            elements.append(f'<path d="M{left},{top} h75 v25 h-75" fill="none" stroke="black" marker-end="url(#arrow)"/>')
            label_x = left - 12 if source == len(participants) - 1 else left + 12
            anchor = 'end' if source == len(participants) - 1 else 'start'
            elements.append(f'<text x="{label_x}" y="{top-13}" text-anchor="{anchor}">{html.escape(label)}</text>')
        else:
            elements.append(f'<line x1="{left}" y1="{top}" x2="{right}" y2="{top}" stroke="black"{dash} marker-end="url(#arrow)"/>')
            elements.append(f'<text x="{(left+right)/2}" y="{top-13}" text-anchor="middle">{html.escape(label)}</text>')
    elements.extend(['</g>', '</svg>'])
    source = SOURCES / (name + '.svg')
    source.write_text('\n'.join(elements))
    (OUTPUT / (name + '.svg')).write_text(source.read_text())
    subprocess.run(['rsvg-convert', '-f', 'pdf', '-o', str(OUTPUT / (name + '.pdf')), str(source)], check=True)
    subprocess.run(['rsvg-convert', '-f', 'png', '-z', '2.5', '-o', str(OUTPUT / (name + '.png')), str(source)], check=True)


def build_diagrams():
    diagrams = []
    add = diagrams.append

    diagram = Diagram('diag-repo-structure', ranksep='0.34', nodesep='0.28', margin='0.16,0.10')
    diagram.node('root', 'eleme-platform-evolution', style='rounded')
    for identifier, label in [('backend', 'backend\nSpring Boot 3'), ('frontend', 'frontend\nVue 3'), ('docs', 'docs\n报告与证据')]:
        diagram.node(identifier, label, style='rounded')
    for identifier, label in [('wallet', 'wallet\n资金'), ('points', 'points\n积分'), ('loyalty', 'loyalty\n会员营销'), ('monitoring', 'monitoring\n监控告警'), ('evolution', 'evolution\n运营配置')]:
        diagram.node(identifier, label, style='rounded')
    for target in ['backend', 'frontend', 'docs']:
        diagram.edge('root', target)
    for identifier in ['wallet', 'points', 'loyalty', 'monitoring', 'evolution']:
        diagram.edge('backend', identifier)
    diagram.rank('backend', 'frontend', 'docs')
    diagram.rank('wallet', 'points', 'loyalty', 'monitoring', 'evolution')
    add(diagram)

    diagram = Diagram('diag-architecture')
    for identifier, label in [('ui', 'Vue 3 页面\n顾客 / 商家 / 骑手 / 管理员'), ('api', 'Controller\n认证与请求校验'), ('service', '应用服务\n结算 / 钱包 / 积分 / 营销'), ('domain', '领域对象\nVirtualWallet / PointsRule'), ('repository', 'Repository / Mapper\n账务与配置持久化'), ('db', 'MySQL\n账户、批次与事务发件箱'), ('infra', 'Redis / RabbitMQ\n查询缓存 / 异步通知'), ('monitor', '监控模块\n指标、告警与独立看板')]:
        diagram.node(identifier, label)
    for source, target in [('ui', 'api'), ('api', 'service'), ('service', 'domain'), ('service', 'repository'), ('repository', 'db'), ('service', 'infra'), ('api', 'monitor')]:
        diagram.edge(source, target)
    diagram.rank('domain', 'repository', 'infra')
    add(diagram)

    diagram = Diagram('diag-class-domain-overview')
    diagram.node('settlement', 'OrderSettlementService\n支付 / 取消 / 确认收货')
    for identifier, label in [('wallet', 'wallet\n资金与债务'), ('points', 'points\n批次与消费'), ('loyalty', 'loyalty\n会员与促销'), ('policy', 'evolution\n规则配置'), ('monitor', 'monitoring\n指标与通知')]:
        diagram.node(identifier, label)
    for target in ('wallet', 'points'):
        diagram.edge('settlement', target)
    diagram.edge('points', 'loyalty', '奖励计算')
    diagram.edge('wallet', 'policy', '读取策略')
    diagram.edge('points', 'policy', '读取策略')
    diagram.rank('wallet', 'points', 'monitor')
    add(diagram)

    diagram = Diagram('diag-refactoring-before-after', 'LR')
    for identifier, label in [('order', '订单流程\n校验合法状态'), ('facade', '结算门面\n编排本地事务'), ('wallet', '钱包服务\n资金与流水'), ('points', '积分服务\n扣分与奖励'), ('stock', '库存与优惠券\n核销或回退')]:
        diagram.node(identifier, label)
    diagram.edge('order', 'facade')
    for target in ('wallet', 'points', 'stock'):
        diagram.edge('facade', target)
    add(diagram)

    diagram = Diagram('diag-refactoring-patterns')
    for identifier, label in [('facade', '门面\nOrderSettlementService'), ('adapter', '适配\nAssetServiceImpl'), ('strategy', '策略\nAlertCondition / AlertChannel'), ('domain', '领域建模\nVirtualWallet'), ('outbox', '可靠事件\npoints_event + 幂等消费'), ('cache', '缓存方案\nCache-Aside + 版本失效')]:
        diagram.node(identifier, label)
    diagram.rank('facade', 'adapter')
    diagram.rank('domain', 'strategy')
    diagram.rank('outbox', 'cache')
    diagram.edge('facade', 'domain', '组合领域行为')
    diagram.edge('adapter', 'strategy', '', style='invis')
    diagram.edge('domain', 'outbox', '', style='invis')
    diagram.edge('strategy', 'cache', '', style='invis')
    add(diagram)

    diagram = Diagram('diag-wallet-class')
    diagram.class_box('controller', 'WalletController', methods=['+ me() / transactions()', '+ recharge() / withdraw()'])
    diagram.class_box('service', 'WalletService', methods=['+ payOrder()', '+ completeOrder() / refundOrder()'])
    diagram.class_box('wallet', 'VirtualWallet', ['- balance / frozen / bonus', '- debt / interest'], ['+ recharge() / withdraw()', '+ pay() / refund() / repay()'])
    diagram.class_box('repository', 'WalletRepository', methods=['+ lockPair() / save()', '+ record() / findLocked()'])
    diagram.class_box('policy', 'WalletPolicy', ['rewardRate / withdrawalFeeRate', 'graceDays / dailyInterestRate'])
    diagram.edge('controller', 'service', '调用')
    diagram.edge('service', 'wallet', '领域行为')
    diagram.edge('service', 'repository', '持久化')
    diagram.edge('wallet', 'policy', '按策略计算', style='dashed')
    diagram.rank('wallet', 'repository')
    add(diagram)

    diagram = Diagram('diag-points-class')
    for identifier, title, lines in [
        ('events', 'PointsEventService', ['+ enqueue() / process()']),
        ('service', 'PointsService', ['+ award() / consume()', '+ refundOrder() / settleReward()']),
        ('mall', 'PointsMallService', ['+ redeem()']),
        ('repository', 'PointsRepository', ['+ batches() / allocations()', '+ change() / log()']),
        ('rule', 'PointsRule', ['+ calculate()']),
        ('mallrepo', 'PointsMallRepository', ['+ takeStock() / redeem()']),
    ]:
        diagram.class_box(identifier, title, methods=lines)
    for source, target in [('events', 'service'), ('events', 'rule'), ('mall', 'service'), ('service', 'repository'), ('mall', 'mallrepo')]:
        diagram.edge(source, target, style='dashed')
    diagram.rank('events', 'mall')
    add(diagram)

    diagram = Diagram('diag-monitoring-class')
    diagram.class_box('service', 'MonitoringService', methods=['+ evaluate()', '+ dashboard()'])
    diagram.class_box('metrics', 'ApiMetrics', methods=['+ record()', '+ snapshots()'])
    diagram.class_box('condition', 'AlertCondition', methods=['+ metric()', '+ value(snapshot)'], stereotype='«interface»')
    diagram.class_box('channel', 'AlertChannel', methods=['+ send(alert)'], stereotype='«interface»')
    diagram.node('rules', '阈值 / 冷却规则')
    diagram.node('implementations', '日志 / 站内信 / 邮件')
    for target in ('metrics', 'condition', 'channel', 'rules'):
        diagram.edge('service', target, style='dashed')
    diagram.edge('implementations', 'channel', style='dashed', arrowhead='empty')
    diagram.rank('metrics', 'condition', 'channel')
    add(diagram)

    for name, actors, cases, links in [
        ('diag-wallet-usecase', [('buyer', '顾客'), ('merchant', '商家'), ('admin', '管理员')], [('fund', '充值 / 提现 / 还款'), ('trade', '支付 / 退款'), ('query', '余额 / 流水查询'), ('settle', '冻结货款 / 收货解冻'), ('policy', '维护钱包策略')], [('buyer', 'fund'), ('buyer', 'trade'), ('buyer', 'query'), ('merchant', 'query'), ('merchant', 'settle'), ('admin', 'policy')]),
        ('diag-points-usecase', [('buyer', '顾客'), ('admin', '管理员')], [('earn', '获取积分'), ('spend', '订单抵扣 / 商品兑换'), ('query', '查询批次与流水'), ('rule', '维护规则与商品')], [('buyer', 'earn'), ('buyer', 'spend'), ('buyer', 'query'), ('admin', 'rule')]),
        ('diag-monitoring-usecase', [('admin', '管理员'), ('runtime', '业务接口')], [('observe', '查询指标与趋势'), ('rule', '维护阈值与冷却时间'), ('alert', '接收告警通知'), ('record', '采集请求统计')], [('admin', 'observe'), ('admin', 'rule'), ('admin', 'alert'), ('runtime', 'record')]),
    ]:
        add(use_case(name, actors, cases, links))

    diagram = Diagram('diag-wallet-overdraft-state', 'LR')
    diagram.node('clear', '无欠款', style='rounded')
    diagram.node('grace', '免息期内\n保留透支本金', style='rounded')
    diagram.node('overdue', '超过免息期\n累计日息', style='rounded')
    diagram.edge('clear', 'grace', '额度内透支')
    diagram.edge('grace', 'overdue', '超过免息截止日')
    diagram.edge('grace', 'clear', '还清本金')
    diagram.edge('overdue', 'clear', '先息后本还清')
    add(diagram)

    diagram = Diagram('diag-wallet-recharge-withdraw-activity')
    diagram.node('start', '', 'point')
    diagram.node('operation', '操作类型', 'diamond')
    diagram.node('recharge', '充值达门槛\n增加本金与奖励', style='rounded')
    diagram.node('withdraw', '校验可提现本金\n计算手续费与奖励回收', style='rounded')
    diagram.node('save', '保存钱包并记录流水', style='rounded')
    diagram.node('end', '', 'doublecircle', width='0.16', height='0.16', fixedsize='true')
    diagram.edge('start', 'operation')
    diagram.edge('operation', 'recharge', '充值')
    diagram.edge('operation', 'withdraw', '提现')
    diagram.edge('recharge', 'save')
    diagram.edge('withdraw', 'save')
    diagram.edge('save', 'end')
    diagram.rank('recharge', 'withdraw')
    add(diagram)

    diagram = Diagram('diag-order-activity')
    diagram.flow([('start', '', 'point'), ('check', '校验订单、优惠券与抵扣积分', 'box'), ('pay', '扣减买家资产\n冻结商家货款并写积分事件', 'box'), ('decision', '履约结果', 'diamond')])
    diagram.node('complete', '确认收货\n解冻货款与有效奖励', style='rounded')
    diagram.node('cancel', '允许阶段内取消\n退款、退券与恢复有效积分', style='rounded')
    diagram.node('end', '', 'doublecircle', width='0.16', height='0.16', fixedsize='true')
    diagram.edge('decision', 'complete', '完成')
    diagram.edge('decision', 'cancel', '取消')
    diagram.edge('complete', 'end')
    diagram.edge('cancel', 'end')
    diagram.rank('complete', 'cancel')
    add(diagram)

    diagram = Diagram('diag-order-state-machine', direction='TB', ranksep='0.38', nodesep='0.28', margin='0.10,0.06', node_font=15, edge_font=13)
    for identifier, label in [('pending', '待支付'), ('paid', '已支付 /\n待接单'), ('accepted', '制作 /\n配送中'), ('delivered', '已送达'), ('done', '已完成'), ('cancelled', '已取消 /\n已退款')]:
        diagram.node(identifier, label, style='rounded')
    for source, target, label in [('pending', 'paid', '支付成功'), ('paid', 'accepted', '商家接单'), ('accepted', 'delivered', '配送送达'), ('delivered', 'done', '确认收货 / 自动完成'), ('pending', 'cancelled', '取消 / 超时'), ('paid', 'cancelled', '接单前取消')]:
        diagram.edge(source, target, label)
    diagram.rank('pending', 'paid', 'accepted')
    diagram.rank('cancelled', 'delivered', 'done')
    add(diagram)

    diagram = Diagram('diag-points-fifo-activity', ranksep='0.30', nodesep='0.30', margin='0.15,0.09')
    diagram.flow([('start', '', 'point'), ('lock', '锁定账户并清理过期批次', 'box'), ('sort', '按到期时间与编号排序', 'box'), ('consume', '逐批扣分并记录分摊', 'box'), ('refund', '取消时查询原分摊', 'box'), ('valid', '原批次仍有效？', 'diamond')])
    diagram.node('restore', '恢复原批次与有效期', style='rounded')
    diagram.node('expired', '过期部分不恢复', style='rounded')
    diagram.edge('valid', 'restore', '是')
    diagram.edge('valid', 'expired', '否')
    diagram.rank('restore', 'expired')
    add(diagram)

    diagram = Diagram('diag-points-expiry-activity', ranksep='0.30', nodesep='0.30', margin='0.15,0.09')
    diagram.flow([('trigger', '读取账户 / 定时扫描', 'box'), ('lock', '锁定积分账户', 'box'), ('find', '查找过期批次与冻结奖励', 'box'), ('clear', '清零批次 / 删除冻结奖励', 'box'), ('log', '写入 EXPIRE 流水', 'box'), ('cache', '提交后失效缓存', 'box')])
    add(diagram)

    diagram = Diagram('diag-loyalty-promotion-activity')
    diagram.node('membership', '钱包购卡或续费\n更新等级与有效期', style='rounded')
    diagram.node('rights', '读取有效会员权益', style='rounded')
    diagram.node('draw', '月度抽奖\n锁档案并检查剩余配额', style='rounded')
    diagram.node('promotion', '订单奖励\n匹配时间、金额、等级与商品', style='rounded')
    diagram.node('award', '计算奖励并写入积分批次', style='rounded')
    diagram.edge('membership', 'rights')
    diagram.edge('rights', 'draw')
    diagram.edge('rights', 'promotion')
    diagram.edge('draw', 'award')
    diagram.edge('promotion', 'award')
    diagram.rank('draw', 'promotion')
    add(diagram)

    diagram = Diagram('diag-api-auth-security', direction='TB', ranksep='0.38', nodesep='0.26', margin='0.11,0.07', node_font=16, edge_font=16)
    for identifier, label, shape in [('request', '请求与令牌', 'box'), ('jwt', 'JWT 认证', 'box'), ('role', '角色与权限？', 'diamond'), ('owner', '校验资源归属', 'box'), ('service', '用例复核金额', 'box')]:
        diagram.node(identifier, label, shape, **({'style': 'rounded'} if shape == 'box' else {}))
    for source, target, label in [('request', 'jwt', ''), ('jwt', 'role', ''), ('role', 'owner', '是'), ('owner', 'service', '')]:
        diagram.edge(source, target, label)
    diagram.node('reject', '拒绝并返回错误', style='rounded')
    diagram.edge('role', 'reject', '否')
    diagram.rank('request', 'jwt', 'role')
    diagram.rank('reject', 'owner', 'service')
    add(diagram)

    diagram = Diagram('diag-frontend-role-guards')
    for identifier, label in [('route', '目标路由'), ('session', '登录态与 meta.role 校验'), ('login', '对应端登录页'), ('view', '授权角色页面'), ('api', '统一请求封装'), ('backend', '服务端再次授权')]:
        diagram.node(identifier, label)
    for source, target, label in [('route', 'session', ''), ('session', 'login', '未登录'), ('session', 'view', '角色符合'), ('view', 'api', ''), ('api', 'backend', '')]:
        diagram.edge(source, target, label)
    add(diagram)

    diagram = Diagram('diag-redis-cache-aside', ranksep='0.26', nodesep='0.24', margin='0.10,0.06')
    diagram.node('query', '查询积分快照')
    diagram.node('version', '读取用户版本与策略版本')
    diagram.node('hit', '对应缓存存在？', 'diamond')
    diagram.node('return', '返回缓存快照')
    diagram.node('database', '数据库清理过期并聚合')
    diagram.node('write', '版本未变时写缓存\nTTL 不晚于最近到期日')
    diagram.node('commit', '账务或策略变更提交后\n递增对应版本')
    diagram.edge('query', 'version')
    diagram.edge('version', 'hit')
    diagram.edge('hit', 'return', '是')
    diagram.edge('hit', 'database', '否 / Redis 不可用')
    diagram.edge('database', 'write')
    diagram.edge('commit', 'version', '后续查询切换版本', style='dashed')
    diagram.rank('return', 'database')
    add(diagram)

    diagram = Diagram('diag-rabbitmq-outbox-topology', ranksep='0.34', nodesep='0.26', margin='0.12,0.08')
    for identifier, label in [('outbox', 'points_event\nPENDING / DONE / FAILED'), ('exchange', 'events 交换机\n持久化'), ('queue', 'awards 队列\n待消费事件编号'), ('consumer', '积分消费者\n回查事件并幂等落账'), ('dead', 'failed 队列\n死信'), ('poll', '数据库轮询\n失败重试与手动恢复')]:
        diagram.node(identifier, label)
    for source, target, label in [('outbox', 'exchange', '事件编号 / 发布确认'), ('exchange', 'queue', 'award'), ('queue', 'consumer', '投递'), ('queue', 'dead', '拒绝且不重入队'), ('outbox', 'poll', '消息不可用时'), ('poll', 'consumer', '回退处理')]:
        diagram.edge(source, target, label)
    add(diagram)

    diagram = Diagram('diag-monitoring-pipeline')
    for identifier, label in [('filter', '请求过滤器\n方法 / 模板 / 状态 / 耗时'), ('metrics', '完整秒统计\nTPS / 延迟 / 错误率'), ('evaluation', '阈值与冷却评估'), ('channel', '日志 / 站内信 / 邮件'), ('server', 'SimpleHttpServer\n只读表格与趋势')]:
        diagram.node(identifier, label)
    for source, target in [('filter', 'metrics'), ('metrics', 'evaluation'), ('evaluation', 'channel'), ('metrics', 'server')]:
        diagram.edge(source, target)
    add(diagram)

    diagram = Diagram('diag-deploy-topology')
    for identifier, label in [('browser', '浏览器'), ('frontend', 'frontend\nVue 静态资源'), ('backend', 'backend\n业务 API + 独立监控'), ('mysql', 'mysql\n账户与事件'), ('redis', 'redis\n积分缓存'), ('rabbit', 'rabbitmq\n异步事件'), ('mail', 'mailpit\n演示收件箱'), ('migration', 'migrate\n一次性增量迁移')]:
        diagram.node(identifier, label)
    diagram.edge('browser', 'frontend')
    diagram.edge('frontend', 'backend', 'HTTP')
    for target in ('mysql', 'redis', 'rabbit', 'mail'):
        diagram.edge('backend', target)
    diagram.edge('migration', 'mysql', '执行迁移')
    diagram.rank('mysql', 'redis', 'rabbit', 'mail')
    add(diagram)

    diagram = Diagram('diag-er-schema')
    for identifier, title, fields in [
        ('user', 'users', ['PK id']), ('wallet', 'virtual_wallet', ['PK id', 'UK owner_type, owner_id']),
        ('transaction', 'wallet_transaction', ['PK id / UK business_key', 'from_wallet_id / to_wallet_id']),
        ('loan', 'wallet_loan', ['PK id / UK payment_key', 'wallet_id']),
        ('account', 'points_account', ['PK user_id']), ('batch', 'points_batch', ['PK id', 'user_id / expires_at']),
        ('allocation', 'points_allocation', ['user_id / reference_key', 'batch_id / amount']),
    ]:
        diagram.class_box(identifier, title, fields=fields)
    diagram.edge('user', 'wallet', 'USER 钱包', style='dashed', arrowhead='none')
    for source, target, label in [('wallet', 'transaction', '出账或入账'), ('wallet', 'loan', '借款'), ('user', 'account', '积分账户'), ('account', 'batch', '批次'), ('batch', 'allocation', '消费分摊')]:
        diagram.edge(source, target, label, arrowhead='none')
    diagram.rank('wallet', 'account')
    diagram.rank('transaction', 'batch')
    diagram.rank('loan', 'allocation')
    diagram.edge('transaction', 'loan', style='invis')
    add(diagram)

    diagram = Diagram('diag-test-summary')
    for identifier, label in [('rules', '领域规则测试\n金额 / 有效期 / 完整秒'), ('transactions', 'H2 集成与并发测试\n回滚 / 幂等 / 库存 / 配额'), ('frontend', '前端测试与构建\n交互 / 权限 / 契约'), ('native', '本机原生服务补测\nMySQL / Redis / RabbitMQ'), ('browser', '浏览器业务链验收\n操作 / 截图 / 账本关联')]:
        diagram.node(identifier, label)
    diagram.edge('rules', 'transactions')
    diagram.edge('transactions', 'native')
    diagram.edge('frontend', 'browser')
    diagram.edge('native', 'browser')
    diagram.rank('rules', 'frontend')
    add(diagram)

    for diagram in diagrams:
        diagram.write()
    sequence('diag-wallet-sequence', ['订单结算', 'WalletService', '买家钱包', '商家钱包'], [
        (0, 1, 'payOrder()', False), (1, 1, '按编号锁定两个账户', False),
        (1, 2, 'pay(amount)', False), (1, 3, 'receiveFrozen(amount)', False),
        (1, 0, '保存双方与支付流水', True), (0, 1, '确认收货：completeOrder()', False),
        (1, 3, 'release(amount)', False), (1, 0, '标记 COMPLETED', True),
    ])
    sequence('diag-outbox-sequence', ['订单事务', '事件调度器', 'RabbitMQ', '积分消费者'], [
        (0, 0, '同事务写订单与 PENDING', False), (1, 0, '轮询已提交事件', False),
        (0, 1, '待处理事件编号', True), (1, 2, '发布事件编号', False),
        (2, 1, '发布确认', True), (2, 3, '投递事件编号', False),
        (3, 0, '加锁回查事件与订单', False), (3, 3, '幂等计算并写积分', False),
        (3, 0, '同事务标记 DONE', False),
    ])
    sequence('diag-points-mall-sequence', ['顾客', '兑换服务', '商品仓储', '积分服务'], [
        (0, 1, 'redeem(requestKey, addressId)', False), (1, 1, '检查幂等与地址归属', False),
        (1, 2, '锁商品并条件扣库存', False), (1, 3, '按临期顺序消费积分', False),
        (1, 2, '保存商品与地址快照', False), (1, 0, '事务成功返回兑换记录', True),
    ])


def main():
    SOURCES.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    build_diagrams()
    manifest = []
    for source in sorted(SOURCES.iterdir()):
        if source.suffix not in ('.dot', '.svg'):
            continue
        stem = source.stem
        svg = ET.parse(OUTPUT / (stem + '.svg')).getroot()
        bounds = list(map(float, svg.attrib['viewBox'].split()))
        factor = 0.75 if source.suffix == '.svg' else 1.0
        sizes = [float(element.attrib['font-size']) * factor for element in svg.iter() if 'font-size' in element.attrib]
        manifest.append({
            'name': stem, 'source': str(source.relative_to(ROOT)),
            'svg': str((OUTPUT / (stem + '.svg')).relative_to(ROOT)),
            'pdf': str((OUTPUT / (stem + '.pdf')).relative_to(ROOT)),
            'png': str((OUTPUT / (stem + '.png')).relative_to(ROOT)),
            'width_pt': bounds[2] * factor, 'height_pt': bounds[3] * factor,
            'minimum_font_pt': min(sizes),
            'style': 'black text and thin black lines on white; no embedded title banner',
            'sha256': {suffix: hashlib.sha256((OUTPUT / (stem + '.' + suffix)).read_bytes()).hexdigest() for suffix in ('svg', 'pdf', 'png')},
        })
    (ASSETS / 'diagram-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(f'Rendered {len(manifest)} monochrome diagrams as SVG, vector PDF and high-resolution PNG')


if __name__ == '__main__':
    main()
