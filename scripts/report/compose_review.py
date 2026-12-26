"""Place unmodified Chromium captures into report panels and generate the review booklet."""
import argparse
import hashlib
import json
import os
import shutil
import re
import struct
import subprocess
from zipfile import ZipFile
from datetime import datetime, timedelta
from pathlib import Path

import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'
PLATES = ASSETS / 'plates'
BASELINE = '71eef2f7b55ccac564f7eeaee76752f414a708de'
# Figure ID, previous report plate, display title, review note.
FIGURES = [
    ('1-8', 'screen-00', '独立监控看板', '总览保留累计口径，近一分钟的柱状图与接口表分开阅读。'),
    ('1-12', 'group-01-02', '商家钱包 · 确认收货', '按原订单金额在 H2 复演结算，比较 54.59 元在可用余额与冻结货款之间的变化。'),
    ('3-7', 'ledger-detail', '按类型查看提现流水', '筛选提现后只保留一行，分别核对手续费和奖励回收。完整流水见图 5-12。'),
    ('4-3', 'screen-03', '提现费用试算', '顾客实际收到的金额和钱包合计扣减分列展示，两个金额都能按明细复算。'),
    ('4-5', 'screen-04', '商家冻结货款', '余额与冻结款并列，商家能同时查看可提现金额和仍需等待顾客确认的货款。'),
    ('4-7', 'screen-05', '透支借款记录', '把状态筛选移到标题旁，增加逾期日利率，保留订单、余额和免息截止日。'),
    ('4-10', 'screen-06', '积分账户构成', '总积分单列，深浅两段分别表示可用与冻结积分。表格列出冻结来源与期限。'),
    ('4-11', 'screen-07', '积分批次与到期时间', '账户合计与各批次余额同时可见，积分和到期时间分列对齐。'),
    ('4-13', 'group-08-09', '积分商城 · 兑换前后', '两张商品卡按同一比例并排，库存和积分成本保留在同一位置。'),
    ('4-15', 'group-10-11', '白银会员升级黄金会员', '会员等级用蓝色深浅区分，固定日期、抽奖次数和积分倍率的位置。'),
    ('4-17', 'screen-12', '临期积分提醒配置', '开关移至标题旁，提前天数和检查间隔并排，模板独占一行。'),
    ('4-18', 'screen-13', '会员抽奖结果', '实际抽奖结果与剩余次数放在奖池上方。两次抽奖相互独立。'),
    ('4-20', 'screen-14', '生日绑定与领取', '已绑定状态与领取入口分开，隐藏无法再次提交的保存按钮。'),
    ('4-23', 'screen-15', '积分事件队列', '中文状态与原始状态码并列，按事件编号对照处理结果，空值用横线表示。'),
    ('4-26', 'screen-16', '独立看板 · 接口超限', '重测同一接口的两次告警，按采样时间、接口、指标和阈值排列。'),
    ('4-27', 'screen-17', '钱包规则配置', '充值和提现规则与透支计息分组，比例字段同时显示对应百分数。'),
    ('5-1', 'group-18-19', '结算页 · 使用积分与不使用积分', '同一订单的抵扣数量、抵扣金额与实际应付一起显示，比较 24 元和 30 元两份报价。'),
    ('5-3', 'screen-22', '取消订单后的积分明细', '交易说明与时间分列，按正负号和字重核对相邻的两笔 600 分变动。'),
    ('5-6', 'group-24-25', '同一告警的两条通知', '新版站内信与本机 Mailpit 收到的测试邮件按同一事件配对。'),
    ('5-9', 'screen-26', '零余额账户充值', '确认前即可核对充值本金、奖励金额和预计入账总额。'),
    ('5-10', 'screen-27', '小额试提被拒绝', '仅将校验失败标为警示色，保留原因、重新试算入口和不可提交状态。'),
    ('5-11', 'screen-28', '提现前的试算', '400 元申请对应 360 元到账和 440 元扣减，两个 40 元的去向分别列出。'),
    ('5-12', 'screen-29', '提现后的完整流水', '完整展示充值和提现两条记录，核对失败试算没有产生扣款。'),
    ('5-13', 'group-30-31', '兑换前后的积分批次', '总额与来源同时可见，区分已用尽的评价批次和剩余 80 分的订单批次。'),
    ('5-14', 'group-32-33', '末件库存与兑换状态', '库存归零后，按钮同时改变文字和可用状态。'),
    ('5-15', 'screen-34', '提现试算 · 窗口错误率', '只筛选提现试算接口，保留累计计数和 60 秒统计，直接核对三次请求的错误率。'),
]
PAIRS = {
    '1-12': ('确认收货前', '确认收货后'),
    '4-13': ('兑换前', '兑换后'),
    '4-15': ('升级前', '升级后'),
    '5-1': ('抵扣 600 分', '不使用积分'),
    '5-6': ('管理员站内信', 'Mailpit 测试邮件'),
    '5-13': ('兑换前', '兑换后'),
    '5-14': ('兑换前', '兑换后'),
}

def color(value):
    return tuple(bytes.fromhex(value)[i] / 255 for i in range(3))

def text(page, x, y, content, size=14, tone='102743', bold=False):
    family = 'Title' if bold else 'Body'
    if FONTS[bold].text_length(content, fontsize=size) + x > page.rect.width - 5:
        raise ValueError(content)
    page.insert_text((x, y), content, fontsize=size, fontname=family,
                     fontfile=FONT_FILES[bold], color=color(tone))

def finish(doc, filename):
    doc.subset_fonts()
    doc.save(filename, garbage=4, deflate=True)
    doc.close()

RED = 'D52236'
INK = 'CB2624'  # Chapter 1, c1-01-v2.svg through c1-monitor-v2.svg.


def pen_note(page, cx, cy, content, size, angle):
    """Match the regular KaiTi notes in Chapter 1, rotating about the line centre."""
    width = FONTS['pen'].text_length(content, fontsize=size)
    centre = pdf.Point(cx, cy)
    if cx - width / 2 < 0 or cx + width / 2 > page.rect.width:
        raise ValueError(f'Handwritten note outside the figure: {content}')
    page.insert_text(
        (cx - width / 2, cy + size * 0.35), content,
        fontname='Pen', fontfile=FONT_FILES['pen'], fontsize=size, color=color(INK),
        morph=(centre, pdf.Matrix(angle)),
    )


def annotate(page, number, marks):
    """Typeset PDF callouts on a 900-unit grid without touching the source PNGs."""
    scale = page.rect.width / 900
    # These four figures share the line with a LaTeX caption and print at 2/3 width.
    stroke = 4.1 if number in ('5-9', '5-10', '5-11', '5-12') else 3.0
    for bounds in marks['boxes']:
        box = pdf.Rect(bounds) * pdf.Matrix(scale, scale)
        if not page.rect.contains(box + (-2*scale, -2*scale, 2*scale, 2*scale)):
            raise ValueError(f'Figure {number} would clip a frame at {bounds}')
        radius = min(0.15, 4 * scale / min(box.width, box.height))
        if number == '1-12':  # Maintain contrast on the dark blue balance card.
            page.draw_rect(box, color=(1, 1, 1), width=5.2*scale, radius=radius)
        page.draw_rect(box, color=color(RED), width=stroke*scale, radius=radius)
    for coords in marks.get('lines', []):
        points = [(x * scale, y * scale) for x, y in zip(coords[::2], coords[1::2])]
        page.draw_polyline(points, color=color(RED), width=1.6 * scale)
    for cx, cy, size, content in marks.get('notes', []):
        # Regular KaiTi occupies less of its em square than the bold UI face.
        angle = 0.7 if len(content) >= 13 else 1.2
        pen_note(page, cx * scale, cy * scale, content, 1.1 * size * scale, angle)


def pair(n, raw, output, marks):
    # Equal widths keep identical elements aligned. No changes are made to screenshot pixels.
    doc = pdf.open()
    w, gap = 428, 20
    shots = [raw / (n + s + '.png') for s in 'ab']
    dimensions = [struct.unpack_from('>II', p.read_bytes(), 16) for p in shots]
    heights = [w * height / width for width, height in dimensions]
    page = doc.new_page(width=2*w+gap, height=41+max(heights))
    for i, (label, file, h) in enumerate(zip(PAIRS[n], shots, heights)):
        x = i * (w + gap)
        accent = color(['184B90','4788D2'][i])
        page.draw_rect((x, 6, x+5, 26), color=None, fill=accent)
        text(page, x+14, 23, label, 18, bold=True)
        x0 = x + 26 + FONTS[True].text_length(label,fontsize=18)
        end = x + w
        if marks:
            note = marks['headers'][i]
            size = 19
            note_width = FONTS['pen'].text_length(note, fontsize=size)
            pos = end - 6 - note_width
            if pos < x0 + 30:
                raise ValueError(f'Figure {n} has insufficient room for {note}')
            pen_note(page, pos + note_width / 2, 17, note, size, (1.2, 0.7)[i])
            end = pos - 12
        page.draw_line((x0,17),(end,17),color=color('BDD2EB'),width=1)
        page.insert_image((x,40,x+w,40+h),filename=file)
    if n == '5-6':
        # The message contains a UTC timestamp. Keep its conversion outside the screenshots.
        records = json.loads((raw/'capture.json').read_text())
        stamp = re.search(r'时间：(\S+)',records['5-6b']['text'])[1]
        utc = datetime.fromisoformat(stamp.replace('Z','+00:00'))
        beijing = utc + timedelta(hours=8)
        assert beijing.strftime('%H:%M:%S') in records['4-26']['text']
        line = 40 + heights[0] + 21
        page.draw_rect((0,line,w,page.rect.height-2),color=None,fill=color('F0F6FF'))
        text(page,18,line+33,'邮件时间 · UTC',17,'405D81')
        text(page,242,line+33,'北京时间',17,'405D81')
        text(page,18,line+74,utc.strftime('%H:%M:%S'),26,'102743',True)
        text(page,242,line+74,beijing.strftime('%H:%M:%S'),26,'102743',True)
        text(page,148,line+71,'+ 8 小时',16,'1857A6')
    if marks:
        annotate(page, n, marks)
    finish(doc, output)

def review(source, label):
    manifest = json.loads((source/'capture.json').read_text())
    notes = Path(__file__).with_name(label + '-notes.json')
    annotations = json.loads(notes.read_text(encoding='utf-8')) if notes.exists() else {}
    if annotations and set(annotations) != {n for n, *_ in FIGURES}:
        raise ValueError('Annotations must match the figure list')
    if annotations:
        default_pen = Path(FONT_FILES[False]).with_name('simkai.ttf')
        pen = Path(os.environ.get('REPORT_CJK_PEN', default_pen))
        if not pen.is_file():
            raise FileNotFoundError('Set REPORT_CJK_PEN to the KaiTi font file (simkai.ttf)')
        FONT_FILES['pen'] = str(pen)
        FONTS['pen'] = pdf.Font(fontfile=str(pen))
    raw = ASSETS/'screens'/label
    plates = PLATES / label
    for folder in [raw, plates]:
        folder.mkdir(exist_ok=True,parents=True)
    expected = {n+s for n,*_ in FIGURES for s in ('ab' if n in PAIRS else [''])}
    assert expected==manifest.keys(), (expected-manifest.keys(),manifest.keys()-expected)
    for key,item in manifest.items():
        fn=key+'.png'
        assert hashlib.sha256((source/fn).read_bytes()).hexdigest()==item['sha256']
        if source.resolve()!=raw.resolve():
            shutil.copyfile(source/fn,raw/fn)
    if source.resolve()!=raw.resolve():
        shutil.copyfile(source/'capture.json',raw/'capture.json')
    for n, *_ in FIGURES:
        marks = annotations.get(n)
        output = plates / (n + '.pdf')
        if n in PAIRS:
            pair(n, raw, output, marks)
        else:
            with pdf.open(raw/(n+'.png')) as capture:
                data = capture.convert_to_pdf()
            if marks:
                panel = pdf.open('pdf', data)
                annotate(panel[0], n, marks)
                finish(panel, output)
            else:
                output.write_bytes(data)
    return plates


def comparison(plates, destination):
    """Read old PNGs from Git only when an optional comparison is requested."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    book = pdf.open()
    outline = []
    for index, (n, old, title, note) in enumerate(FIGURES, 1):
        oldfile = (PLATES / (old + '.png')).relative_to(ROOT).as_posix()
        data = subprocess.check_output(['git', 'show', f'{BASELINE}:{oldfile}'], cwd=ROOT)
        with pdf.open('png', data) as oldimg:
            before=pdf.open('pdf',oldimg.convert_to_pdf())
        after=pdf.open(plates/(n+'.pdf'))
        w=538
        heights=[w * d[0].rect.height / d[0].rect.width for d in (before,after)]
        h=max(260,*heights)
        pg=book.new_page(width=1160,height=h+185)
        pg.draw_rect((0,0,1160,5),color=None,fill=color('164D92'))
        text(pg,32,47,'图 '+n+'    '+title,23,bold=True)
        text(pg,1015,46,'界面复核    %02d / 26'%index,14,'526A86')
        for i,(doc,header) in enumerate([(before,'原报告'),(after,'新版实测')]):
            x=32+i*(w+20)
            pg.draw_rect((x,68,x+w,102),color=None,fill=color('EDF2F7' if not i else 'DBEBFF'))
            text(pg,x+12,91,header,15,'3B516A' if not i else '114D96',True)
            y=116+(h-heights[i])/2
            pg.show_pdf_page(pdf.Rect(x,y,x+w,y+heights[i]),doc,0)
            doc.close()
        pg.draw_line((32,131+h),(1128,131+h),color=color('CDDDEF'),width=1)
        text(pg,33,161+h,note,15)
        outline.append([1,'图 '+n+'  '+title,index])
    book.set_toc(outline)
    book.set_metadata({'title':'饿了么平台演进 · 界面截图逐图对照'})
    finish(book, destination)

def export_pairs(booklet, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with pdf.open(booklet) as book, ZipFile(destination, 'w') as archive:
        if len(book) != len(FIGURES):
            raise ValueError('Unexpected number of review pages')
        for page, (number, *_) in zip(book, FIGURES):
            png = page.get_pixmap(matrix=pdf.Matrix(2, 2)).tobytes('png')
            archive.writestr(f'图{number}-对照.png', png)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('--label',default='ui-20261226')
    parser.add_argument('--comparison', type=Path, help='Write a before/after PDF using the previous Git revision')
    parser.add_argument('--png-zip', type=Path, help='Export one PNG per comparison page')
    args=parser.parse_args()
    FONT_FILES={}
    FONTS={}
    for bold, variable in [(False,'REPORT_CJK_FONT'),(True,'REPORT_CJK_BOLD')]:
        fontfile=os.environ[variable]
        FONTS[bold]=pdf.Font(fontfile=fontfile)
        FONT_FILES[bold]=fontfile
    if not re.fullmatch(r'ui-[0-9]{8}',args.label):
        parser.error('Use ui-YYYYMMDD for the output directory')
    plates = review(args.source, args.label)
    if args.comparison or args.png_zip:
        booklet = args.comparison or ROOT / 'build' / '界面截图逐图对照.pdf'
        comparison(plates, booklet)
    if args.png_zip:
        export_pairs(booklet, args.png_zip)
