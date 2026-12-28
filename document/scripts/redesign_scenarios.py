import json
import re
import hashlib
import shutil
import subprocess
from datetime import date

from playwright.sync_api import Page, expect
from report_paths import ASSETS, REPOSITORY, SCRIPTS


def capture_redesign(page, frontend_base, role, capture, assets):
    checks = []
    page.on('pageerror', lambda error: checks.append({'page_error': str(error)}))

    def section(title):
        return page.locator('section').filter(has=page.get_by_role('heading', name=title, exact=True))

    def save(name, locator, description):
        expect(locator.locator('body') if isinstance(locator, Page) else locator).to_be_visible()
        capture('ui-refresh-' + name + '.png', locator, description)

    def responsive(path):
        page.goto(frontend_base + path)
        page.get_by_role('heading', name='资金总览', exact=True).wait_for()
        page.locator('.wallet-balance').wait_for()
        for width in [1280, 390, 360]:
            page.set_viewport_size({'width': width, 'height': 900 if width > 760 else 844})
            bounds = page.evaluate('({width:innerWidth,content:document.documentElement.scrollWidth})')
            assert bounds['content'] <= bounds['width'] + 1, bounds
            expect(page.get_by_role('button', name='返回', exact=True)).to_have_count(1)
            checks.append({'route': path, 'width': width, 'horizontal_overflow': False})
            if width == 1280:
                save('wallet-desktop', page, '1280×900 桌面视口，真实钱包界面与四列资产明细')
            if width == 390:
                save('wallet-mobile', page, '390×844 手机视口，真实钱包界面，原生浏览器截图')
        page.set_viewport_size({'width': 680, 'height': 960})
        page.evaluate('document.documentElement.dataset.theme="dark"')
        colors = page.locator('.evolution-page').evaluate('(node) => ({background:getComputedStyle(node).backgroundColor,foreground:getComputedStyle(node).color})')
        luminance = []
        for value in colors.values():
            channels = [int(channel) / 255 for channel in re.findall(r'\d+', value)[:3]]
            linear = [channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4 for channel in channels]
            luminance.append(sum(weight * channel for weight, channel in zip([.2126, .7152, .0722], linear)))
        contrast = (max(luminance) + .05) / (min(luminance) + .05)
        assert contrast >= 4.5, colors
        checks.append({'theme': 'dark', 'page_text_contrast': round(contrast, 2), 'passed': True})
        save('wallet-dark', page.locator('.wallet-balance'), '深色主题真实钱包概览')
        page.evaluate('document.documentElement.dataset.theme="light"')

    if role == 'user':
        page.goto(frontend_base + '/wallet')
        operation = section('资金操作')
        expect(operation).to_be_visible()
        loans = section('透支借款记录')
        expect(loans.get_by_role('row').filter(has_text='ORDER:100')).to_be_visible()
        save('wallet-loans', loans, 'H2 服务层支付产生的透支借款记录')
        operation.get_by_label('金额（元）').fill('1000')
        operation.get_by_role('button', name='确认', exact=True).click()
        expect(page.locator('.wallet-page .evolution-message')).to_contain_text('操作成功')
        expect(page.locator('.wallet-balance')).to_contain_text('1100.00')
        save('wallet-recharge', page.locator('.wallet-balance'), 'H2：真实充值 1000 元后余额 1100 元，包含 100 元奖励')
        save('wallet-metrics', page.locator('.wallet-metrics'), 'H2：奖励金、冻结款、可用额度与待还本金分别呈现')
        operation.get_by_label('操作', exact=True).select_option('withdraw')
        expect(operation.locator('.quote-total').filter(has_text='预计到账').locator('strong')).to_have_text('¥900.00')
        save('wallet-withdraw', operation, 'H2：提现 1000 元的手续费、奖励回收与预计到账预估')
        operation.get_by_role('button', name='确认', exact=True).click()
        expect(page.locator('.wallet-balance').get_by_role('heading')).to_have_text('¥0.00')
        save('wallet-withdraw-result', page.locator('.wallet-balance'), 'H2：真实提现后的余额；与本机原生账户分开记录')
        operation.get_by_label('操作', exact=True).select_option('recharge')
        operation.get_by_role('button', name='确认', exact=True).click()
        expect(page.locator('.wallet-balance')).to_contain_text('1100.00')
        checks.append({'scenario': 'wallet-recharge-withdraw', 'passed': True})
        responsive('/wallet')

        page.goto(frontend_base + '/points')
        save('points-account', section('积分账户'), 'H2：可用积分与冻结积分的实际账户快照')
        save('points-batches', page.locator('section.points-batches'), 'H2：临期优先的实际积分批次与到期时间')
        mall = section('积分商城')
        mall.get_by_label('配送地址').select_option('20')
        page.set_viewport_size({'width': 390, 'height': 844})
        product = mall.get_by_role('article').filter(has_text='环保餐具套装').first
        stock = product.locator('.stock-count b')
        expect(stock).to_be_visible()
        before = int(stock.inner_text())
        save('mall-before', product, 'H2：兑换前商品所需积分与库存；手机商品卡片')
        product.get_by_role('button', name='确认兑换', exact=True).click()
        expect(page.locator('.points-page .evolution-message')).to_contain_text('兑换成功')
        expect(stock).to_have_text(str(before - 1))
        save('mall-after', product, 'H2：真实兑换后库存减一；手机商品卡片')
        page.set_viewport_size({'width': 680, 'height': 960})
        save('redemption', section('兑换记录'), 'H2：真实业务兑换记录，包含地址快照')
        checks.append({'scenario': 'points-redemption', 'passed': True})

        page.goto(frontend_base + '/membership')
        expect(section('选择会员')).to_be_visible()
        save('membership-before', page.locator('.membership-pass'), 'H2：白银会员等级及实际剩余抽奖额度')
        save('membership-tiers', section('选择会员'), 'H2：分组展示各等级价格、积分与透支权益')
        page.get_by_role('button', name='开通黄金会员', exact=True).click()
        expect(page.locator('.membership-pass')).to_contain_text('黄金')
        save('membership-after', page.locator('.membership-pass'), 'H2：真实购卡后的黄金会员与抽奖额度')
        lottery = section('月度会员抽奖')
        lottery.get_by_role('button', name='抽一次', exact=True).click()
        expect(lottery.get_by_role('status')).to_contain_text('积分')
        expect(lottery.get_by_role('button', name='抽一次', exact=True)).to_be_enabled()
        save('membership-lottery', lottery, 'H2：实际抽奖结果、剩余次数与奖池规则')
        birthday = section('生日礼遇')
        birthday.get_by_label('出生日期').fill(date.today().isoformat())
        birthday.get_by_role('button', name='保存生日', exact=True).click()
        expect(birthday.locator('.birthday-state')).to_contain_text('已绑定')
        expect(birthday.get_by_label('出生日期')).to_be_disabled()
        birthday.get_by_role('button', name='领取今日生日奖励', exact=True).click()
        expect(birthday.get_by_role('button', name='领取今日生日奖励', exact=True)).to_be_enabled()
        save('membership-birthday', birthday, 'H2：生日绑定与年度奖励操作界面')
        checks.append({'scenario': 'membership-purchase-lottery-birthday', 'passed': True})

        page.goto(frontend_base + '/payment?orderId=101')
        methods = page.locator('section').filter(has=page.get_by_role('heading', name='选择支付方式', exact=True))
        expect(methods).to_be_visible()
        expect(page.get_by_role('button', name='确认支付', exact=True)).to_be_enabled()
        page.get_by_role('button', name='纯现金支付', exact=True).click()
        expect(page.get_by_role('button', name='确认支付', exact=True)).to_be_enabled()
        expect(methods.get_by_role('spinbutton', name='抵扣积分')).to_have_value('0')
        save('payment-cash', methods, 'H2：实际待支付订单选择零积分，服务端报价后截图')
        page.get_by_role('button', name='使用最多积分', exact=True).click()
        expect(page.get_by_role('button', name='确认支付', exact=True)).to_be_enabled()
        expect(methods.get_by_role('spinbutton', name='抵扣积分')).not_to_have_value('0')
        save('payment-points', methods, 'H2：同一实际待支付订单选择积分抵扣，服务端报价后截图')
        checks.append({'scenario': 'payment-points-selection', 'passed': True})

    elif role == 'admin':
        page.goto(frontend_base + '/admin/evolution')
        expect(section('钱包规则')).to_be_visible()
        save('admin-wallet', section('钱包规则'), 'H2：实际运营端钱包策略表单')
        page.get_by_role('button', name='积分营销', exact=True).click()
        save('admin-points', section('积分抵扣规则'), 'H2：实际运营端积分抵扣比例与上限设置')
        page.get_by_role('button', name='事件队列', exact=True).click()
        outbox = section('积分事件队列')
        expect(outbox.get_by_role('row').filter(has_text='REPORT_PENDING_EVENT')).to_contain_text('PENDING')
        expect(outbox.get_by_role('row').filter(has_text='ORDER_REWARD:100')).to_contain_text('DONE')
        save('outbox', outbox, 'H2：实际 DONE 与 PENDING 事件，状态样式清晰区分')
        page.get_by_role('button', name='监控告警', exact=True).click()
        save('admin-monitor', section('接口监控'), 'H2：真实 HTTP 请求形成的监控指标')
        save('admin-alert-rules', section('告警规则'), 'H2：按字段分组的告警规则编辑界面')
        page.goto(frontend_base + '/admin/loyalty')
        page.get_by_role('button', name='促销活动', exact=True).click()
        save('admin-promotion', page.locator('section').filter(has=page.get_by_role('button', name='保存活动', exact=True)), 'H2：实际组合促销编辑表单')
        page.get_by_role('button', name='提醒与邮件', exact=True).click()
        save('expiry-warning', section('积分到期站内提醒'), 'H2：积分到期通知的实际策略设置')
    else:
        page.goto(frontend_base + '/merchant/wallet?businessId=10')
        expect(page.locator('.wallet-metrics')).to_contain_text('1200.00')
        save('merchant-frozen', page.locator('.wallet-metrics'), 'H2：实际支付产生的商家冻结货款 1200 元')

    assert not any('page_error' in item for item in checks), checks
    path = assets / 'evidence' / 'ui-redesign-checks.json'
    previous = json.loads(path.read_text()) if role != 'user' and path.exists() else []
    path.write_text(json.dumps(previous + checks, ensure_ascii=False, indent=2) + '\n')


def archive_validation(root, manifest, frontend_log, build_log):
    test_text = frontend_log.read_text()
    tests = {key: int(re.search(r'^# ' + key + r' (\d+)', test_text, re.M).group(1))
             for key in ['tests', 'pass', 'fail']}
    assert tests['tests'] == tests['pass'] and tests['fail'] == 0
    assert 'DONE  Build complete.' in build_log.read_text()
    destination = ASSETS / 'evidence/ui-redesign'
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy2(frontend_log, destination / 'frontend.log')
    shutil.copy2(build_log, destination / 'build.log')
    sources = [path for path in (root / 'frontend/src').rglob('*')
               if path.suffix in ('.vue', '.css', '.js')]
    sources += [root / 'frontend/package.json', root / 'frontend/package-lock.json']
    sources += [SCRIPTS / name for name in
                ['capture_ui.py', 'redesign_scenarios.py', 'PreviewApplication.java']]
    summary = {
        'date': '2026-12-07',
        'environment': 'Linux, Java 17, isolated H2, production Vue build, headless Chromium',
        'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        'working_tree_changes_included': True,
        'frontend_tests': tests,
        'production_build_passed': True,
        'captures': len(manifest),
        'browser_checks': json.loads((ASSETS / 'evidence/ui-redesign-checks.json').read_text()),
        'source_sha256': {path.relative_to(REPOSITORY).as_posix(): hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                          for path in sorted(sources)},
    }
    (destination / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
