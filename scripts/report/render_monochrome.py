"""Render the report's editable SVG drawings at print and screen resolution."""
import hashlib
import html
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
SOURCES = ASSETS / 'diagram-sources'
OUTPUT = ASSETS / 'diagrams'
INK = '#252525'
LINE = '#505050'
PALE = '#eeeeee'
WHITE = '#ffffff'


class Drawing:
    def __init__(self, name, width=640, height=340):
        self.name = 'diag-' + name
        self.w, self.h = width, height
        self.parts = []
        self.smallest = 100
        self.rect(0, 0, width, height, WHITE, 'none')

    def rect(self, x, y, w, h, fill=WHITE, stroke=LINE, radius=0):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>')

    def text(self, x, y, label, size=18, bold=False, limit=0, anchor='middle'):
        self.smallest = min(size, self.smallest)
        weight = 700 if bold else 400
        self.parts.append(f'<text x="{x}" y="{y + size * .35:.2f}" text-anchor="{anchor}" '
                          f'font-weight="{weight}" font-size="{size}" data-limit="{limit}">{html.escape(label)}</text>')

    def line(self, *coords, arrow=True, dash=False, color=LINE):
        points = list(zip(coords[::2], coords[1::2]))
        path = ' '.join(f'{x},{y}' for x, y in points)
        pattern = ' stroke-dasharray="6 5"' if dash else ''
        self.parts.append(f'<polyline points="{path}" fill="none" stroke="{color}"{pattern}/>')
        if arrow:
            (a, b), (x, y) = points[-2:]
            angle = 0 if x > a else 180 if x < a else 90 if y > b else -90
            self.parts.append(f'<path transform="translate({x} {y}) rotate({angle})" d="M-9 -4 L0 0 L-9 4 Z" fill="{color}"/>')

    def box(self, x, y, w, h, label, key=False, radius=4, size=18):
        self.rect(x-w/2, y-h/2, w, h, PALE if key else WHITE, radius=radius)
        rows = label.split('|')
        for i, row in enumerate(rows):
            self.text(x, y+(i-(len(rows)-1)/2)*(size+6), row, size, i == 0 and (key or len(rows)>1), w-12)

    def fan(self, x, start, mid, end, *targets):
        self.line(x, start, x, mid, arrow=False)
        self.line(min(x, *targets), mid, max(x, *targets), mid, arrow=False)
        for t in targets:
            self.line(t, mid, t, end)

    def merge(self, left, right, start, mid, end):
        self.line(left, start, left, mid, right, mid, right, start, arrow=False)
        center = (left+right)/2
        self.line(center, mid, center, end)

    def decision(self, x, y, w, h, label):
        self.parts.append(f'<polygon points="{x-w/2},{y} {x},{y-h/2} {x+w/2},{y} {x},{y+h/2}" fill="{PALE}" stroke="{LINE}"/>')
        self.text(x, y, label, 18, True, w*.64)

    def entity(self, x, y, w, title, *rows):
        left = x-w/2
        self.rect(left, y, w, 36, PALE)
        self.text(x, y+18, title, 18, True, w-12)
        top = y+36
        for group in rows:
            items = group.split('|')
            h = 24*len(items)+12
            self.rect(left, top, w, h)
            for i, item in enumerate(items):
                self.text(left+13, top+18+i*24, item, 17, False, w-22, 'start')
            top += h
        return top

    def export(self, page):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="Arial, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
               f'fill="{INK}" stroke-width="1.5" stroke-linejoin="round">' + '\n' +
               '\n'.join(self.parts) + '\n</svg>\n')
        out = OUTPUT / self.name
        source = SOURCES / (self.name + '.svg')
        for dest in (source, out.with_suffix('.svg')):
            dest.write_text(svg, encoding='utf8', newline='\n')
        page.set_viewport_size({'width': self.w, 'height': self.h})
        page.set_content(f'<style>@page{{size:{self.w}px {self.h}px;margin:0}}body{{margin:0}}svg{{display:block}}</style>'+svg)
        problems = page.evaluate("""async () => {
            await document.fonts.ready;
            const svg = document.querySelector('svg');
            return [...svg.querySelectorAll('text')].filter(t => {
                const r = t.getBBox(), max = Number(t.dataset.limit);
                return r.x < 0 || r.y < 0 || r.x+r.width > svg.clientWidth ||
                  r.y+r.height > svg.clientHeight || (max && r.width > max);
            }).map(t => [t.textContent, t.getBBox().width, t.dataset.limit]);
        }""")
        if problems:
            raise ValueError((self.name, problems))
        page.pdf(path=out.with_suffix('.pdf'), print_background=True, prefer_css_page_size=True)
        page.screenshot(path=out.with_suffix('.png'))
        return dict(name=self.name, source=source.relative_to(ROOT).as_posix(),
                    width_pt=self.w*.75, height_pt=self.h*.75, minimum_font_pt=self.smallest*.75,
                    style='monochrome, aligned nodes and orthogonal connectors',
                    sha256={s: hashlib.sha256(out.with_suffix('.'+s).read_bytes()).hexdigest()
                            for s in ('svg', 'pdf', 'png')},
                    **{s: out.with_suffix('.'+s).relative_to(ROOT).as_posix() for s in ('svg', 'pdf', 'png')})


def requirements():
    for name, title, actors, cases in [
        ('wallet', '钱包', [('顾客', 1, 3), ('商家', 3, 4), ('管理员', 5, 5)],
         ['充值、提现与还款', '支付与退款', '查询余额和流水', '冻结与解冻货款', '维护钱包策略']),
        ('points', '积分', [('顾客', 1, 3), ('管理员', 4, 4)],
         ['获取积分', '订单抵扣与商品兑换', '查询批次和流水', '维护规则和商品']),
        ('monitoring', '接口监控', [('管理员', 1, 3), ('业务接口', 4, 4)],
         ['查看指标和趋势', '设置阈值和冷却时间', '接收告警通知', '记录请求数据'])]:
        g = Drawing(name+'-usecase', 396, 400)
        g.rect(130, 8, 258, 384)
        g.rect(130, 8, 258, 40, PALE)
        g.text(259, 28, title+'子系统', 18, True)
        step = 336/len(cases)
        def center(i):
            return 48+step*(i-.5)
        for i, label in enumerate(cases, 1):
            y = center(i)
            g.parts.append(f'<ellipse cx="259" cy="{y}" rx="114" ry="25" fill="white" stroke="{LINE}"/>')
            g.text(259, y, label)
        for actor, a, b in actors:
            y = min(342, center((a+b)/2)+5)
            if name == 'wallet' and actor == '顾客':
                y -= 20
            g.parts.append(f'<circle cx="48" cy="{y-23}" r="9" stroke="{LINE}" fill="white"/>')
            g.line(48,y-14,48,y+8,arrow=False)
            g.line(30,y-5,66,y-5,arrow=False)
            g.line(34,y+23,48,y+8,62,y+23,arrow=False)
            g.text(48,y+40,actor)
            for i in range(a,b+1):
                g.line(70,y-5,145,center(i),arrow=False)
        yield g

    g = Drawing('wallet-overdraft-state',396,400)
    for y, label in [(44,'无欠款'), (192,'免息期内|只需还本金'), (348,'超过免息期|按日计息')]:
        g.box(126,y,162,64,label,True,12)
    g.line(90,76,90,160)
    g.text(49,118,'透支')
    g.line(164,160,164,76)
    g.text(218,118,'还清本金')
    g.line(126,224,126,316)
    g.text(196,270,'免息期结束')
    g.line(207,348,346,348,346,44,207,44)
    g.text(273,326,'先息后本还清')
    yield g

    g = Drawing('points-expiry-activity',396,400)
    for i,label in enumerate(['读取账户或定时扫描','锁定积分账户','查找过期批次和冻结奖励','清零过期批次并删除过期奖励','记录 EXPIRE 流水','事务提交后使缓存失效']):
        y = 31+i*67.5
        g.box(198,y,316,46,label,i in (0,5),10)
        if i:
            g.line(198,y-44.5,198,y-23)
    yield g

    g = Drawing('order-activity',396,400)
    g.box(198,34,320,48,'校验订单、优惠券和抵扣积分',True)
    g.line(198,58,198,88)
    g.box(198,120,320,64,'扣款并冻结商家货款|写入积分事件')
    g.line(198,152,198,185)
    g.decision(198,222,170,74,'履约结果')
    for x,edge,tag,label in [(98,113,'完成','确认收货|解冻货款|发放有效奖励'),(298,283,'取消','退还货款|退回优惠券|恢复有效积分')]:
        g.line(edge,222,x,222,x,292)
        g.text(x+30,264,tag)
        g.box(x,342,180,100,label)
    yield g

    g = Drawing('order-state-machine',396,400)
    for i,label in enumerate(['待支付','已支付，待接单','制作或配送中','已送达','已完成']):
        y = 30+85*i
        g.box(90,y,160,44,label,i in (0,4),11)
        if i:
            g.line(90,y-63,90,y-22)
            g.text(106,y-42,['','支付成功','商家接单','配送送达','确认收货或自动完成'][i],anchor='start')
    g.box(312,200,148,64,'已取消|已付款则退款',True,11)
    g.line(170,30,348,30,348,168)
    g.text(254,15,'取消或超时')
    g.line(170,115,274,115,274,168)
    g.text(252,98,'接单前取消')
    yield g


def structure():
    g = Drawing('repo-structure',680,278)
    g.box(340,34,300,48,'eleme-platform-evolution',True)
    g.fan(340,58,82,106,132,340,548)
    for x,label in zip([132,340,548],['frontend|Vue 3','backend|Spring Boot 3','docs|报告与证据']):
        g.box(x,138,190,64,label)
    xs = [76,208,340,472,604]
    g.fan(340,170,188,206,*xs)
    for x,label in zip(xs,['wallet|资金','points|积分','loyalty|会员营销','monitoring|监控告警','evolution|运营配置']):
        g.box(x,238,124,64,label)
    yield g

    g = Drawing('architecture',680,470)
    for y,label in [(40,'Vue 3 页面|顾客、商家、骑手、管理员'),(134,'Controller|身份认证与请求校验'),(228,'应用服务|结算、钱包、积分、营销')]:
        g.box(340,y,258,64,label,True)
        if y>40:
            g.line(340,y-62,340,y-32)
    g.box(578,134,184,64,'监控模块|指标、告警与看板')
    g.line(469,134,486,134)
    g.fan(340,260,286,312,116,340,564)
    for x,label in zip([116,340,564],['领域对象|VirtualWallet / PointsRule','Repository / Mapper|读写账务与配置','Redis / RabbitMQ|查询缓存与异步通知']):
        g.box(x,344,220,64,label)
    g.line(340,376,340,398)
    g.box(340,430,264,64,'MySQL|账户、批次与事务发件箱',True)
    yield g

    g = Drawing('refactoring-before-after',396,356)
    g.box(198,42,300,68,'订单流程|校验当前订单状态')
    g.line(198,76,198,126)
    g.box(198,160,300,68,'结算门面|统一管理本地事务',True)
    g.fan(198,194,228,262,70,198,326)
    for x,label in zip([70,198,326],['钱包|资金与流水','积分|扣分与奖励','库存与券|核销或退回']):
        g.box(x,304,120,84,label)
    yield g

    g = Drawing('class-domain-overview',396,356)
    g.box(198,42,300,68,'OrderSettlementService|支付、取消、确认收货',True)
    g.fan(198,76,100,124,100,296)
    for x,label in [(100,'wallet|资金与债务'),(296,'points|批次与消费')]:
        g.box(x,157,176,66,label)
    g.box(100,310,176,72,'evolution|规则配置')
    g.box(296,310,176,72,'loyalty|会员与促销')
    g.line(100,190,100,274)
    g.line(248,190,248,222,152,222,152,274)
    g.text(208,244,'读取规则')
    g.line(296,190,296,274)
    g.text(340,234,'算奖励')
    yield g

    g = Drawing('refactoring-patterns',640,284)
    for i,label in enumerate(['结算门面|OrderSettlementService','接口适配|AssetServiceImpl','钱包领域对象|VirtualWallet','告警策略|AlertCondition / AlertChannel','事务发件箱|points_event 与幂等消费','旁路缓存|Cache-Aside 与版本失效']):
        g.box(162+316*(i%2),46+96*(i//2),298,72,label,i<2)
    g.line(162,82,162,106)
    yield g

    g = Drawing('deploy-topology',660,354)
    for x,label in [(104,'浏览器'),(330,'frontend|Vue 静态资源'),(556,'backend|业务 API 与监控')]:
        g.box(x,44,184,68,label,True)
    g.line(196,44,238,44)
    g.line(422,44,464,44)
    g.text(444,23,'HTTP')
    g.fan(556,78,118,158,84,248,412,576)
    for x,label in zip([84,248,412,576],['mysql|账户与事件','redis|积分缓存','rabbitmq|异步事件','mailpit|演示收件箱']):
        g.box(x,192,150,68,label)
    g.box(84,310,150,68,'migrate|增量迁移')
    g.line(84,276,84,226)
    g.text(152,251,'执行一次')
    yield g


def classes():
    g = Drawing('wallet-class',680,510)
    g.entity(340,8,322,'WalletController','+ me() / transactions()|+ recharge() / withdraw()')
    g.line(340,104,340,142)
    g.entity(340,142,322,'WalletService','+ payOrder()|+ completeOrder() / refundOrder()')
    g.fan(340,238,263,290,174,506)
    g.entity(174,290,316,'VirtualWallet','- balance / frozen / bonus|- debt / interest','+ recharge() / withdraw()|+ pay() / refund() / repay()')
    g.entity(506,290,316,'WalletRepository','+ lockPair() / save()|+ record() / findLocked()')
    g.entity(506,406,316,'WalletPolicy','rewardRate / withdrawalFeeRate|graceDays / dailyInterestRate')
    g.line(174,446,174,470,348,470,dash=True)
    yield g

    g = Drawing('points-class',680,380)
    g.entity(174,8,316,'PointsEventService','+ enqueue() / process()')
    g.entity(506,8,316,'PointsMallService','+ redeem()')
    g.entity(174,142,316,'PointsService','+ award() / consume()|+ refundOrder() / settleReward()')
    g.entity(506,142,316,'PointsMallRepository','+ takeStock() / redeem()')
    g.entity(506,276,316,'PointsRepository','+ batches() / allocations()|+ change() / log()')
    g.entity(174,276,316,'PointsRule','+ calculate()')
    g.line(174,80,174,142,dash=True)
    g.line(422,80,422,111,260,111,260,142,dash=True)
    g.line(506,80,506,142,dash=True)
    g.line(174,238,174,257,506,257,506,276,dash=True)
    g.line(80,80,80,101,7,101,7,312,16,312,dash=True)
    yield g

    g = Drawing('monitoring-class',660,344)
    g.entity(330,8,226,'MonitoringService','+ evaluate()|+ dashboard()')
    g.box(105,56,188,52,'阈值与冷却规则')
    g.line(217,56,199,56,dash=True)
    g.line(110,138,550,138,arrow=False,dash=True)
    g.line(330,104,330,138,arrow=False,dash=True)
    for x,title,rows in [(110,'ApiMetrics','+ record()|+ snapshots()'),(330,'AlertCondition','+ metric()|+ value(snapshot)'),(550,'AlertChannel','+ send(alert)')]:
        g.line(x,138,x,170,dash=True)
        g.entity(x,170,202,title,rows)
    g.box(550,316,202,42,'日志、站内信、邮件')
    g.line(550,295,550,253,dash=True,arrow=False)
    g.parts.append('<polygon points="542,255 558,255 550,242" fill="white" stroke="#505050"/>')
    yield g

    g = Drawing('er-schema',680,536)
    g.entity(340,8,216,'users','PK  id')
    g.line(292,80,292,104,188,104,188,132,arrow=False,dash=True)
    g.line(388,80,388,104,512,104,512,132,arrow=False)
    g.text(114,105,'USER 钱包')
    g.text(576,105,'积分账户')
    for x, data in [(188,[('virtual_wallet','PK  id|UK  owner_type, owner_id'),('wallet_transaction','PK  id / UK  business_key|from_wallet_id / to_wallet_id'),('wallet_loan','PK  id / UK  payment_key|wallet_id')]),
                    (512,[('points_account','PK  user_id'),('points_batch','PK  id|user_id / expires_at'),('points_allocation','user_id / reference_key|batch_id / amount')])]:
        for i,(title,fields) in enumerate(data):
            g.entity(x,132+150*i,300,title,fields)
    g.line(188,228,188,282,arrow=False)
    g.line(38,180,12,180,12,480,38,480,arrow=False)
    g.line(512,204,512,282,arrow=False)
    g.line(512,378,512,432,arrow=False)
    for x,y,s in [(252,255,'出账或入账'),(65,405,'借款'),(554,243,'批次'),(572,405,'消费分摊')]:
        g.text(x,y,s)
    yield g


def flows():
    for name, first, second, decision, left, right, end in [
        ('wallet-recharge-withdraw-activity','选择钱包操作','','操作类型','充值|达到门槛时增加奖励','提现|校验本金，计算手续费及奖励回收','保存钱包并记录流水'),
        ('points-fifo-activity','锁定账户，清理过期批次','按到期时间和编号逐批扣分|记录每个批次的扣分明细','取消时批次有效？','仍有效|按原有效期退回积分','已过期|过期部分不再退回',''),
        ('loyalty-promotion-activity','钱包购卡或续费，更新等级和有效期','读取有效会员权益','','月度抽奖|锁定档案并检查剩余次数','订单奖励|匹配时间、金额、等级和商品','计算奖励并写入积分批次')]:
        top = 64
        g = Drawing(name,660, (64 + (104 if second else 0) + (110 if decision else 0) + 134 + (106 if end else 0)))
        g.box(330,36,380,56,first,True)
        if second:
            g.line(330,top,330,top+36)
            g.box(330,top+70,380,68,second)
            top += 104
        if decision:
            g.line(330,top,330,top+30)
            g.decision(330,top+70,242,80,decision)
            for x,edge in [(168,209),(492,451)]:
                g.line(edge,top+70,x,top+70,x,top+154)
            top += 110
        else:
            g.fan(330,top,top+22,top+44,168,492)
        for x,label in [(168,left),(492,right)]:
            g.box(x,top+84,310,80,label,radius=10)
        if end:
            g.merge(168,492,top+124,top+150,top+176)
            g.box(330,top+204,380,56,end,True)
        yield g

    for name, start, check, yes, no, actions in [
        ('api-auth-security','请求携带令牌，进行 JWT 认证','角色有权限？','是','否',['校验资源归属','业务服务复核金额','拒绝并返回错误']),
        ('frontend-role-guards','进入目标路由','登录态与角色','角色符合','未登录',['显示授权页面','统一发送请求，由服务端再次鉴权','跳转到对应登录页']),
        ('monitoring-pipeline','请求过滤器记录方法、路径模板、状态和耗时','按完整秒统计 TPS、延迟和错误率','','',['判断阈值和冷却时间','通过日志、站内信或邮件告警','SimpleHttpServer|展示统计表和趋势图'])]:
        g = Drawing(name,660,350)
        g.box(330,36,446,56,start,True)
        g.line(330,64,330,92)
        if yes:
            g.decision(330,130,198,76,check)
            g.line(231,130,184,130,184,210)
            g.line(429,130,508,130,508,210)
            g.text(226,184,yes)
            g.text(548,184,no)
        else:
            g.box(330,122,446,60,check)
            g.fan(330,152,181,210,184,508)
        g.box(184,238,344,56,actions[0])
        g.box(508,238,262,56,actions[2])
        g.line(184,266,184,286)
        g.box(184,314,344,56,actions[1],True)
        yield g

    g = Drawing('redis-cache-aside',640,390)
    g.box(166,40,296,64,'查询积分快照',True)
    g.box(474,40,296,64,'账务或策略变更提交后|递增对应版本号')
    g.line(166,72,166,108)
    g.line(474,72,474,135,314,135,dash=True)
    g.text(395,116,'后续查询')
    g.box(166,135,296,54,'读取用户版本和策略版本')
    g.line(166,162,166,198)
    g.decision(166,236,202,76,'缓存命中？')
    g.line(166,274,166,316)
    g.text(190,294,'是')
    g.box(166,348,296,64,'返回缓存快照',True)
    g.line(267,236,360,236)
    g.text(311,213,'否')
    g.box(490,236,260,64,'查询数据库|清理过期批次并汇总')
    g.line(490,268,490,316)
    g.box(490,348,260,64,'版本未变时写入缓存|TTL 不超过最近到期时间',True)
    yield g

    g = Drawing('rabbitmq-outbox-topology',640,408)
    g.box(170,40,304,64,'points_event|PENDING / DONE / FAILED',True)
    g.box(470,150,264,64,'数据库轮询|失败重试与手动恢复')
    g.line(322,40,470,40,470,118)
    g.text(550,85,'消息不可用时')
    for i,(label,tag) in enumerate([('events 交换机|持久化','事件编号与发布确认'),('awards 队列|待消费事件编号','award'),('积分消费者|回查事件并幂等入账','投递')]):
        y = 150+110*i
        g.line(170,y-78,170,y-32)
        g.text(184,y-55,tag,anchor='start')
        g.box(170,y,264,64,label,i==2)
    g.box(470,260,220,64,'failed 队列|死信')
    g.line(302,260,360,260)
    g.text(470,210,'拒绝且不重入队')
    g.line(602,150,624,150,624,370,302,370,dash=True)
    g.text(468,349,'回退处理')
    yield g

    g = Drawing('test-summary',628,304)
    for i,label in enumerate(['领域规则测试|金额、有效期、完整秒','H2 集成与并发测试|回滚、幂等、库存和配额','原生服务测试|MySQL / Redis / RabbitMQ']):
        g.box(158,44+i*108,284,72,label,i==0)
        if i:
            g.line(158,i*108+8-36,158,i*108+8)
    g.box(470,44,284,72,'前端测试与构建|交互、权限和接口契约',True)
    g.box(470,260,284,72,'浏览器业务验收|核对页面操作和账本记录',True)
    g.line(470,80,470,224)
    g.line(300,260,328,260)
    yield g


def sequence(name, participants, messages):
    g = Drawing(name[5:], 756, 80+54*len(messages))
    for i, label in enumerate(participants):
        x = 96+188*i
        g.line(x,56,x,g.h-8,dash=True,arrow=False,color='#999999')
        g.box(x,32,170,48,label,True,0,19)
    for i,(src,dst,label,reply) in enumerate(messages):
        a,b,y = 96+188*src,96+188*dst,98+i*54
        if a == b:
            offset = -54 if src==3 else 54
            g.line(a,y,a+offset,y,a+offset,y+19,a,y+19)
            mid = a + (94 if offset>0 else -94)
        else:
            g.line(a,y,b,y,dash=reply)
            mid = (a+b)/2
        space = max(188,abs(a-b))-6
        g.rect(mid-space/2,y-29,space,26,WHITE,'none')
        g.text(mid,y-16,label,18,False,space)
    return g


def sequences():
    yield sequence('diag-wallet-sequence', ['订单结算', 'WalletService', '买家钱包', '商家钱包'], [
        (0, 1, 'payOrder()', False), (1, 1, '按编号锁定两个账户', False),
        (1, 2, 'pay(amount)', False), (1, 3, 'receiveFrozen(amount)', False),
        (1, 0, '保存双方与支付流水', True), (0, 1, 'completeOrder()', False),
        (1, 3, 'release(amount)', False), (1, 0, '标记 COMPLETED', True),
    ])
    yield sequence('diag-outbox-sequence', ['订单事务', '事件调度器', 'RabbitMQ', '积分消费者'], [
        (0, 0, '写订单与待处理事件', False), (1, 0, '轮询已提交事件', False),
        (0, 1, '待处理事件编号', True), (1, 2, '发布事件编号', False),
        (2, 1, '发布确认', True), (2, 3, '投递事件编号', False),
        (3, 0, '加锁回查事件与订单', False), (3, 3, '幂等计算并写积分', False),
        (3, 0, '同事务标记 DONE', False),
    ])
    yield sequence('diag-points-mall-sequence', ['顾客', '兑换服务', '商品仓储', '积分服务'], [
        (0, 1, 'redeem()', False), (1, 1, '检查幂等与地址归属', False),
        (1, 2, '锁商品并条件扣库存', False), (1, 3, '按临期顺序消费积分', False),
        (1, 2, '保存商品与地址快照', False), (1, 0, '提交并返回兑换记录', True),
    ])

def case_studies():
    # Two real cache failures, shown on their own units without a shared y axis.
    g = Drawing('cache-recovery', 664, 270)
    for x, label in [(108,'检查项'),(302,'原实现'),(448,'预期值'),(588,'修改后')]:
        g.text(x,28,label,18,True)
    for i,(label,unit,old,new) in enumerate([
        ('签到后首次查询','可用积分（分）','454','459'),
        ('抵扣比例变更','每元所需积分（分）','100','50')]):
        y=97+108*i
        g.line(10,y-46,654,y-46,arrow=False,color='#AAAAAA')
        g.text(108,y-12,label,18,True)
        g.text(108,y+14,unit,17)
        for x,value in [(302,old),(448,new),(588,new)]:
            g.rect(x-57,y-33,114,66,PALE if x==588 else WHITE,LINE,3)
            g.text(x,y,value,26,x==588)
        g.text(375,y,'≠',22)
        g.text(518,y,'=',22)
    yield g

    g = Drawing('allocation-refund',660,270)
    for x, label in [(112,'抵扣前'),(330,'本次使用 400 分'),(548,'短期批次到期后退款')]:
        g.text(x,24,label,18,True)
    for y,labels in [(78, ['明天到期|300 分','扣除 300 分|剩余 0 分','已过期|不退回']),
                     (172,['30 天后到期|500 分','扣除 100 分|剩余 400 分','仍有效|退回 100 分'])]:
        for x,s in zip([112,330,548],labels):
            g.box(x,y,184,72,s,key=x==548)
        for x in [204,422]:
            g.line(x,y,x+34,y)
    g.line(20,226,640,226,arrow=False,color='#aaaaaa')
    for x,label in [(112,'可用 800 分'),(330,'可用 400 分'),(548,'可用 500 分')]:
        g.text(x,248,label,19,True)
    yield g

    g = Drawing('monitoring-window',660,285)
    g.text(12,24,'每秒完成的请求数',18,True,anchor='start')
    g.rect(510,49,124,141,PALE,'none')
    g.line(22,190,634,190,arrow=False)
    for x,y in [(86,1),(207,2),(328,0),(449,0)]:
        if y:
            g.rect(x-30,190-y*58,60,y*58,'#505050','none')
        g.text(x,172-y*58,str(y),18,True)
    g.line(22,132,510,132,dash=True,arrow=False,color='#666666')
    g.text(414,115,'阈值 1',18)
    g.text(572,97,'当前秒',18,True)
    g.text(572,123,'未结束')
    for i,x in enumerate([86,207,328,449,572]):
        g.text(x,211,'第 '+str(i+1)+' 秒')
    g.text(86,255,'首次检查',17)
    g.text(391,255,'再次检查：上一秒为 0，间隔内峰值为 2',17,True)
    yield g

    g = Drawing('order-comparison',676,300)
    for x,label in [(230,'订单 1034 · 确认收货'),(518,'订单 1035 · 接单前取消')]:
        g.box(x,32,270,48,label,True)
    for y,label,left,right in [
        (97,'货款','54.59 元转为可用','16.86 元退回顾客'),
        (172,'抵扣','消费 1000 分','退还 300 分'),
        (247,'奖励','解冻 54 分','撤销 16 分')]:
        g.text(48,y,label,18,True)
        g.box(230,y,270,48,left)
        g.box(518,y,270,48,right)
    yield g


def main():
    SOURCES.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    drawings = [*requirements(), *structure(), *classes(), *flows(), *sequences(), *case_studies()]
    assert len(set(g.name for g in drawings)) == 33
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge' if Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe').exists() else None)
        page = browser.new_page(device_scale_factor=3)
        manifest = []
        for g in sorted(drawings, key=lambda g: g.name):
            manifest.append(g.export(page))
        browser.close()
    (ASSETS / 'diagram-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',encoding='utf8',newline='\n')


if __name__ == '__main__':
    main()
