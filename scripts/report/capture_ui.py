import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'docs/report-assets'


class FrontendHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / 'frontend/dist'), **kwargs)

    def do_GET(self):
        if not (ROOT / 'frontend/dist' / self.path.lstrip('/').split('?')[0]).is_file():
            self.path = '/index.html'
        super().do_GET()

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--classpath-file', type=Path, required=True)
    parser.add_argument('--java-home', type=Path)
    parser.add_argument('--port', type=int, default=18090)
    parser.add_argument('--monitor-port', type=int, default=18889)
    parser.add_argument('--capture-profile', choices=['standard', 'redesign', 'refund'], default='standard')
    parser.add_argument('--frontend-log', type=Path)
    parser.add_argument('--build-log', type=Path)
    args = parser.parse_args()
    if args.capture_profile == 'redesign' and not (args.frontend_log and args.build_log):
        parser.error('redesign captures require --frontend-log and --build-log from the current frontend build')
    java = str(args.java_home / 'bin/java') if args.java_home else shutil.which('java')
    javac = str(args.java_home / 'bin/javac') if args.java_home else shutil.which('javac')
    classpath = os.pathsep.join([str(ROOT / 'backend/target/classes'),
                               str(ROOT / 'backend/target/test-classes'), args.classpath_file.read_text().strip()])
    password = secrets.token_hex(20)
    backend_base = f'http://127.0.0.1:{args.port}'
    manifest = []
    with tempfile.TemporaryDirectory(prefix='eleme-ui-capture-') as temporary:
        subprocess.run([javac, '-encoding', 'UTF-8', '-cp', classpath, '-d', temporary,
                        str(ROOT / 'scripts/report/PreviewApplication.java')], check=True)
        environment = dict(os.environ, REPORT_PREVIEW_PASSWORD=password,
                           REPORT_PREVIEW_REDESIGN=str(args.capture_profile in ('redesign', 'refund')).lower())
        command = [java, '-cp', temporary + os.pathsep + classpath, 'PreviewApplication',
                   '--spring.profiles.active=auth-test', f'--server.port={args.port}',
                   '--server.address=127.0.0.1', '--app.demo.enabled=true',
                   '--app.integrations.redis.enabled=false', '--app.integrations.rabbitmq.enabled=false',
                   '--app.scheduling.enabled=false', '--app.monitoring.server.enabled=true',
                   f'--app.monitoring.server.port={args.monitor_port}',
                   '--spring.datasource.url=jdbc:h2:mem:report_preview;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000',
                   '--spring.datasource.driver-class-name=org.h2.Driver',
                   '--spring.datasource.username=sa', '--spring.datasource.password=',
                   '--spring.sql.init.mode=always',
                   '--spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql',
                   '--jwt.secret=' + secrets.token_hex(64)]
        with open(Path(temporary) / 'backend.log', 'w+', encoding='utf-8', errors='replace') as log:
            process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT)
            server = None
            try:
                for attempt in range(180):
                    log.seek(0)
                    if 'REPORT_PREVIEW_READY' in log.read():
                        break
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(log.read()[-8000:])
                    time.sleep(0.25)
                else:
                    raise TimeoutError('Preview startup timed out')
                server = ThreadingHTTPServer(('127.0.0.1', 0), FrontendHandler)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                frontend_base = f'http://127.0.0.1:{server.server_port}'
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=os.environ.get('REPORT_CHROME', '/opt/google/chrome/chrome'), headless=True)
                    try:
                        roles = [('user', 'report_user'), ('admin', 'report_admin')]
                        if args.capture_profile == 'redesign':
                            roles.append(('merchant', 'report_seller'))
                        for role, username in roles:
                            context = browser.new_context(viewport={'width': 520 if args.capture_profile == 'refund' else 680 if args.capture_profile == 'redesign' else 1280, 'height': 960}, device_scale_factor=1.5, locale='zh-CN', timezone_id='UTC')
                            def proxy_api(route):
                                parsed = urlsplit(route.request.url)
                                destination = backend_base + parsed.path + ('?' + parsed.query if parsed.query else '')
                                route.fulfill(response=route.fetch(url=destination))

                            context.route('**/api/**', proxy_api)
                            auth = context.request.post(backend_base + '/api/auth', data={'username': username, 'password': password, 'role': role}).json()
                            user = context.request.get(backend_base + '/api/user', headers={'Authorization': 'Bearer ' + auth['id_token']}).json()
                            context.add_init_script('sessionStorage.setItem("token",' + json.dumps(auth['id_token']) + ');sessionStorage.setItem("userInfo",' + json.dumps(json.dumps(user)) + ');sessionStorage.setItem("authRole",' + json.dumps(role) + ');')
                            page = context.new_page()

                            def capture(filename, locator, description):
                                path = ASSETS / 'screens' / filename
                                page.mouse.move(0, 0)
                                page.evaluate('document.fonts.ready')
                                locator.screenshot(path=str(path), animations='disabled')
                                manifest.append({'path': path.relative_to(ROOT).as_posix(), 'date': time.strftime('%Y-%m-%d'),
                                                 'environment': 'isolated H2 with synthetic fixtures; current compiled source',
                                                 'timezone': 'UTC', 'cursor_free': True,
                                                 'viewport_css': page.viewport_size,
                                                 'capture_method': 'headless Chromium native element or viewport screenshot; animations disabled',
                                                 'description': description, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
                                print('Captured', filename)

                            if args.capture_profile == 'refund':
                                from refund_scenario import capture_refund
                                capture_refund(page, frontend_base, capture, ASSETS)
                                break
                            if args.capture_profile == 'redesign':
                                from redesign_scenarios import capture_redesign
                                capture_redesign(page, frontend_base, role, capture, ASSETS)
                                context.close()
                                continue

                            if role == 'user':
                                page.goto(frontend_base + '/points')
                                page.get_by_role('heading', name='积分账户', exact=True).wait_for()
                                capture('ui-live-points-account.png', page.locator('section').filter(has=page.get_by_role('heading', name='积分账户', exact=True)), '实际冻结与可用积分')
                                capture('ui-live-points-batches.png', page.locator('section.points-batches'), '完整批次表与到期时间')
                                capture('ui-live-redemption.png', page.locator('section').filter(has=page.get_by_role('heading', name='兑换记录', exact=True)), '服务层实际兑换后形成的记录')
                                page.goto(frontend_base + '/wallet')
                                page.get_by_role('heading', name='资金操作', exact=True).wait_for()
                                page.locator('.wallet-loans').get_by_role('row').filter(has_text='ORDER:100').wait_for()
                                page.locator('.wallet-quote.recharge').wait_for()
                                capture('ui-live-wallet.png', page.locator('main.evolution-content'), '实际充值、透支支付及借款记录')
                                page.goto(frontend_base + '/membership')
                                page.get_by_role('heading', name='月度会员抽奖', exact=True).wait_for()
                                capture('ui-live-membership-lottery.png', page.locator('section').filter(has=page.get_by_role('heading', name='月度会员抽奖', exact=True)), '当前可用月度抽奖额度与操作入口')
                                capture('ui-live-membership-birthday.png', page.locator('section').filter(has=page.get_by_role('heading', name='生日礼遇', exact=True)), '生日首次绑定及年度奖励入口')
                            else:
                                page.goto(frontend_base + '/admin/evolution')
                                page.get_by_role('heading', name='钱包规则', exact=True).wait_for()
                                capture('ui-live-admin-wallet.png', page.locator('main.evolution-content'), '钱包策略完整配置')
                                page.get_by_role('button', name='事件队列', exact=True).click()
                                panel = page.locator('section').filter(has=page.get_by_role('heading', name='积分事件队列', exact=True))
                                expect(panel.get_by_role('row').filter(has_text='REPORT_PENDING_EVENT')).to_contain_text('PENDING')
                                expect(panel.get_by_role('row').filter(has_text='ORDER_REWARD:100')).to_contain_text('DONE')
                                capture('ui-live-outbox.png', panel, '实际 DONE 与 PENDING 事件状态')
                                page.get_by_role('button', name='监控告警', exact=True).click()
                                page.get_by_role('heading', name='接口监控', exact=True).wait_for()
                                capture('ui-live-admin-monitor.png', page.locator('main.evolution-content'), '实际规则配置与请求统计')
                                page.goto(frontend_base + '/admin/loyalty')
                                page.get_by_role('button', name='提醒与邮件', exact=True).click()
                                panel = page.locator('section').filter(has=page.get_by_role('heading', name='积分到期站内提醒', exact=True))
                                panel.wait_for()
                                capture('ui-live-expiry-warning.png', panel, '临期提醒参数与消息模板实际配置')
                            context.close()
                        if args.capture_profile == 'standard':
                            page = browser.new_page(viewport={'width': 1400, 'height': 1000}, device_scale_factor=1.5)
                            page.goto(f'http://127.0.0.1:{args.monitor_port}/apistat')
                            expect(page.locator('#status')).to_contain_text('连接正常')
                            page.locator('#rows tr').first.wait_for()
                            capture('ui-live-apistat.png', page.locator('body'), '独立 SimpleHttpServer 展示本轮真实 HTTP 请求')
                    finally:
                        browser.close()
            finally:
                if server:
                    server.shutdown()
                    server.server_close()
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    filename = 'redesign-capture.json' if args.capture_profile == 'redesign' else 'live-capture.json'
    if args.capture_profile == 'refund':
        filename = 'refund-capture.json'
    (ASSETS / filename).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    if args.capture_profile == 'redesign':
        from redesign_scenarios import archive_validation
        archive_validation(ROOT, manifest, args.frontend_log, args.build_log)


if __name__ == '__main__':
    main()
