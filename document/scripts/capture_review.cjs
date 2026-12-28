// Run against a new in-memory database only. Build Vue and compile PreviewApplication first.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');

const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, '../..');
const dist = path.join(root, 'now/frontend/dist');
const out = path.resolve(process.argv[2] || 'document/build/report-ui');
const host = 'http://127.0.0.1';
const backend = host + ':18091',
  monitor = host + ':18891',
  mail = host + ':18092';
const password = crypto.randomBytes(22).toString('hex');
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const hash = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const results = {};
const errors = [];
let browser, java, smtp, page;
const ready = async (p, text) => {
  let response = '';
  for (let i = 0; i < 200; i++) {
    if (p.exitCode !== null) throw new Error('Preview service exited early ' + response.slice(-1600));
    response += p.stdout.read()?.toString() || '';
    if (response.includes(text)) return;
    await wait(250);
  }
  throw new Error('Timeout waiting for ' + text + ' ' + response.slice(-600));
};
async function prepare() {
  fs.mkdirSync(out, { recursive: true });
  if (process.env.ALERTS_ONLY && fs.existsSync(path.join(out, 'capture.json'))) {
    throw new Error('Use a separate empty output folder for an alerts-only run');
  }
  assert(fs.existsSync(path.join(dist, 'index.html')));
  assert(process.env.REVIEW_CLASSPATH && process.env.MAILPIT);
  smtp = spawn(
    process.env.MAILPIT,
    ['--smtp', '127.0.0.1:11026', '--listen', '127.0.0.1:18092', '--disable-version-check'],
    { stdio: 'inherit' }
  );
  java = spawn(
    'java',
    [
      '-Duser.timezone=Asia/Shanghai',
      '-cp',
      process.env.REVIEW_CLASSPATH,
      'PreviewApplication',
      '--spring.profiles.active=auth-test',
      '--server.address=127.0.0.1',
      '--server.port=18091',
      '--app.demo.enabled=true',
      '--app.integrations.redis.enabled=false',
      '--app.integrations.rabbitmq.enabled=false',
      '--app.scheduling.enabled=false',
      '--app.monitoring.server.enabled=true',
      '--app.monitoring.server.port=18891',
      '--app.monitoring.server.host=127.0.0.1',
      '--app.monitoring.email.enabled=true',
      '--spring.mail.host=127.0.0.1',
      '--spring.mail.port=11026',
      '--spring.mail.username=',
      '--spring.mail.password=',
      '--spring.datasource.url=jdbc:h2:mem:report_review;MODE=MySQL;DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000',
      '--spring.datasource.driver-class-name=org.h2.Driver',
      '--spring.datasource.username=sa',
      '--spring.datasource.password=',
      '--spring.sql.init.mode=always',
      '--spring.sql.init.schema-locations=classpath:auth-schema.sql,classpath:order-snapshot-schema.sql,classpath:db/migrations/007_platform_evolution.sql,classpath:db/migrations/008_optional_features.sql',
    ],
    {
      cwd: root,
      stdio: ['pipe', 'pipe', 'inherit'],
      env: {
        ...process.env,
        JWT_SECRET: crypto.randomBytes(64).toString('hex'),
        REPORT_PREVIEW_PASSWORD: password,
        REPORT_PREVIEW_REDESIGN: 'true',
        REPORT_PREVIEW_REVIEW: 'true',
      },
    }
  );
  java.stdout.on('readable', () => {});
  await ready(java, 'REPORT_PREVIEW_READY');
  assert(smtp.exitCode === null);
  console.log('Ready');
  browser = await chromium.launch({ headless: true, args: ['--font-render-hinting=none'] });
}
async function command(name) {
  java.stdin.write(name + '\n');
  await ready(java, 'REPORT_DONE ' + name);
}
async function openPage(width) {
  page = await browser.newPage({
    viewport: { width, height: 1100 },
    deviceScaleFactor: 2.5,
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
  });
  page.setDefaultTimeout(8500);
  page.on('pageerror', (e) => errors.push(e.message));
  return page;
}
async function login(username, role = 'user', width = 880) {
  const p = await openPage(width);
  const request = p.context().request;
  const { id_token } = await (
    await request.post(backend + '/api/auth', { data: { username, password, role } })
  ).json();
  assert(id_token, 'Login failed ' + role);
  const headers = { Authorization: 'Bearer ' + id_token };
  const user = await (await request.get(backend + '/api/user', { headers })).json();
  await p.addInitScript(
    ({ id_token, role, user }) => {
      sessionStorage.setItem('token', id_token);
      sessionStorage.setItem('userInfo', JSON.stringify(user));
      sessionStorage.setItem('authRole', role);
    },
    { id_token, role, user }
  );
  await p.route('**/*', async (r) => {
    const u = new URL(r.request().url());
    if (u.pathname.startsWith('/api/'))
      return r.fulfill({ response: await r.fetch({ url: backend + u.pathname + u.search }) });
    if (u.origin !== backend) return r.abort();
    const local = path.resolve(dist, '.' + decodeURIComponent(u.pathname));
    if (!local.startsWith(dist + path.sep) && local !== dist) return r.abort();
    return r.fulfill({
      path: fs.existsSync(local) && fs.statSync(local).isFile() ? local : path.join(dist, 'index.html'),
    });
  });
  return { p, headers };
}
const width = (w) => page.setViewportSize({ width: w, height: 1100 });
const goto = (route) => page.goto(backend + route);
const button = (name, loc = page) => loc.getByRole('button', { name, exact: true });
const find = (s) => page.locator(s);
const check = async (s, t) => {
  await find(s).filter({ hasText: t }).first().waitFor();
};
async function shot(id, selector, description) {
  const el = typeof selector === 'string' ? find(selector) : selector;
  await el.waitFor();
  await el.evaluate((e) => e.scrollIntoView({ block: 'center', behavior: 'instant' }));
  await page.mouse.move(0, 0);
  await page.evaluate(async () => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    await document.fonts.ready;
  });
  await wait(280);
  const wide = await el.evaluate((e) =>
    Array.from(e.querySelectorAll('.evolution-scroll,.scroll')).some((x) => x.scrollWidth > x.clientWidth + 2)
  );
  if (wide) console.warn('Check table width', id);
  const data = await el.screenshot({ animations: 'disabled', path: path.join(out, id + '.png') });
  const text = (await el.innerText()).replace(/\s+/g, ' ').trim();
  console.log('Captured', id, description);
  results[id] = {
    description,
    viewport: page.viewportSize(),
    width: data.readUInt32BE(16),
    height: data.readUInt32BE(20),
    sha256: hash(data),
    text,
    run: ['4-26', '5-6a', '5-6b'].includes(id) ? 'alert' : 'journey',
  };
  fs.writeFileSync(path.join(out, 'capture.json'), JSON.stringify(results, null, 2) + '\n');
}
async function scenarios() {
  const buyer = await login('report_user');
  const seller = await login('report_seller', 'merchant', 590);
  const admin = await login('report_admin', 'admin', 912);
  const cash = await login('report_case_4', 'user', 840);
  const monitorPage = await openPage(1140);
  await page.goto(monitor + '/apistat');
  await command('arm');
  const pulse = async (n) => {
    await wait(1100 - (Date.now() % 1000));
    const r = await Promise.all(
      Array.from({ length: n }, () => buyer.p.request.get(backend + '/api/user', { headers: buyer.headers }))
    );
    assert(r.every((resp) => resp.ok()));
    await wait(1250);
    await command('evaluate');
  };
  await pulse(8);
  const first = Date.now();
  await check('#alert-log', '/api/user');
  if (!process.env.ALERTS_ONLY) {
    page = cash.p;
    await width(760);
    await goto('/wallet');
    const operation = () => find('.wallet-calculator');
    async function recharge() {
      await operation().locator('input').fill('1000');
      await check('.wallet-quote', '1100.00');
      await shot('5-9', operation(), '充值 1000 元，试算奖励 100 元');
      await button('确认', operation()).click();
      await check('.wallet-balance', '1100.00');
    }
    await recharge();
    // Take three quotes with no other withdrawals in the same sampling window.
    const sample = [];
    for (const amount of ['0.01', '100', '200']) {
      const res = await cash.p.request.get(backend + '/api/v1/wallet/withdraw/preview?amount=' + amount, {
        headers: cash.headers,
      });
      sample.push(res.status());
    }
    assert.deepEqual(sample, [400, 200, 200]);
    await wait(1700);
    page = monitorPage;
    await find('#filter').fill('withdraw/preview');
    await check('#rows', '33.3%');
    await shot('5-15', '#overview', '提现试算接口，三次请求返回 400、200、200');
    await find('#filter').fill('');
    page = cash.p;
    await operation().locator('input').fill('0.01');
    await operation().locator('select').selectOption('withdraw');
    await find('.wallet-notice.is-error').waitFor();
    assert(await button('确认', operation()).isDisabled());
    await shot('5-10', operation(), '试提 0.01 元，扣费后到账为零');
    await operation().locator('input').fill('1000');
    await check('.wallet-quote', '900.00');
    await shot('4-3', operation(), '试提 1000 元，预计到账 900 元');
    await operation().locator('input').fill('400');
    await check('.wallet-quote', '360.00');
    await shot('5-11', operation(), '申请 400 元，预计扣除 440 元');
    await button('确认', operation()).click();
    await check('.wallet-balance', '660.00');
    await width(860);
    await check('.wallet-history', '回收');
    await shot('5-12', '.wallet-history', '提现后仅有充值和提现两笔记录');
    await find('.wallet-history .wallet-filter select').selectOption('WITHDRAW');
    await find('.wallet-history tbody tr').nth(1).waitFor({ state: 'detached' });
    await shot('3-7', '.wallet-history', '筛选提现，分别核对手续费与奖励回收');
    page = seller.p;
    await goto('/merchant/wallet?businessId=11');
    await check('.wallet-metrics', '54.59');
    await shot('1-12a', '.wallet-overview', '以订单 1034 同额复演，冻结货款');
    await command('settle');
    await page.reload();
    await check('.wallet-balance', '54.59');
    await shot('1-12b', '.wallet-overview', '商家钱包完成结算');
    await width(930);
    await goto('/merchant/wallet?businessId=10');
    await check('.wallet-metrics', '1200.00');
    await shot('4-5', '.wallet-overview', '订单 100 的商家冻结货款');
    page = admin.p;
    await goto('/admin/evolution');
    await check('.wallet-policy', '保存钱包规则');
    await shot('4-27', '.wallet-policy', '管理员钱包规则');
    await button('事件队列').click();
    await check('.event-queue tbody', 'ORDER_REWARD:100');
    await shot('4-23', '.event-queue', '积分事件已完成与待处理');
    await goto('/admin/loyalty');
    await button('提醒与邮件').click();
    await shot('4-17', '.warning-policy', '临期提醒设置');
    page = buyer.p;
    await goto('/wallet');
    await check('.wallet-loans', 'ORDER:100');
    await shot('4-7', '.wallet-loans', '订单 100 借款条款');
    await goto('/points');
    await check('.points-overview', '600');
    await width(775);
    await shot('4-10', '.points-overview', '冻结与可用积分');
    await shot('4-11', '.points-batches', '积分先到期先使用');
    page = buyer.p;
    await page.setViewportSize({ width: 630, height: 1580 });
    await goto('/payment?orderId=101');
    await find('.payment-option').filter({ hasText: '钱包余额' }).click();
    await button('纯现金支付').click();
    await check('.payment-quote', '30.00');
    await shot('5-1b', '.payment-methods', '订单 101 不使用积分');
    await button('使用最多积分').click();
    await check('.payment-quote', '24.00');
    await shot('5-1a', '.payment-methods', '订单 101 抵扣 600 分');
    await button('确认支付').click();
    await page.waitForURL('**/successfulPayment?orderId=101');
    await goto('/orderList');
    await page.getByRole('searchbox').fill('101');
    await button('取消订单').click();
    await button('确认').click();
    await check('article.order-card', '已取消');
    await width(820);
    await goto('/points');
    await check('.points-history', '订单退款');
    await check('.points-overview', '600');
    await shot('5-3', '.points-history table', '订单 101 取消后抵扣积分退回');
    for (const [owner, name, address, mallId] of [
      [buyer, '环保餐具套装', '20', '4-13'],
      [cash, '餐具', '21', '5-14'],
    ]) {
      page = owner.p;
      await goto('/points');
      await width(740);
      const card = find('.points-mall article')
        .filter({ has: page.getByRole('heading', { name, exact: true }) })
        .first();
      await card.waitFor();
      await find('.points-mall select').selectOption(address);
      if (owner === cash) await shot('5-13a', '.points-batches', '兑换前两批共 180 分');
      await width(395);
      await shot(mallId + 'a', card, '兑换前商品与库存');
      await button('确认兑换', card).click();
      await page.getByText('兑换成功，可在兑换记录中查看。', { exact: true }).waitFor();
      await shot(mallId + 'b', card, '兑换后库存减少一件');
      if (owner === cash) {
        assert(await button('已售罄', card).isDisabled());
        await width(740);
        await shot('5-13b', '.points-batches', '兑换后仅剩订单积分 80 分');
      }
    }
    page = monitorPage;
    await find('#filter').fill('/api/v1/points');
    await shot('1-8', '#overview', '独立看板中的积分接口访问情况');
    page = buyer.p;
    await goto('/wallet');
    await operation().locator('input').fill('100');
    await check('.wallet-quote', '100.00');
    await button('确认', operation()).click();
    await check('.wallet-balance', '100.00');
    await width(635);
    await goto('/membership');
    await check('.membership-pass', '白银');
    await shot('4-15a', '.membership-pass', '升级前白银会员');
    await button('开通黄金会员').click();
    await check('.membership-pass', '黄金');
    await shot('4-15b', '.membership-pass', '升级后黄金会员');
    await width(810);
    await button('抽一次').click();
    await check('.draw-feedback', '获得');
    await shot('4-18', '.membership-lottery', '黄金会员当月首次抽奖');
    const birthday = find('.membership-birthday');
    const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date());
    await birthday.locator('input').fill(today);
    await button('保存生日').click();
    await birthday.locator('input:disabled').waitFor();
    await shot('4-20', birthday, '生日已绑定，年度领取入口');
  }
  await wait(Math.max(0, 62000 - (Date.now() - first)));
  await pulse(2);
  page = monitorPage;
  await find('#alerts li').nth(1).waitFor();
  await shot('4-26', '#alert-log', '两次越过阈值的实际告警');
  page = admin.p;
  await width(460);
  await goto('/notifications?role=admin');
  await find('.api-alert').nth(1).waitFor();
  await shot('5-6a', find('.api-alert').first(), '管理员站内通知');
  page = await openPage(508);
  const mailbox = await (await page.request.get(mail + '/api/v1/messages')).json();
  const alert = mailbox.messages.find((m) => m.Subject.includes('GET /api/user'));
  assert(alert);
  await page.goto(mail + '/view/' + alert.ID);
  await check('#message-view', 'GET /api/user');
  await check('#message-view', '阈值');
  await shot('5-6b', '#message-view', 'Mailpit 测试收件箱中的同一条告警');
}
async function run() {
  try {
    await prepare();
    await scenarios();
    assert.deepEqual(errors, []);
    assert.equal(Object.keys(results).length, process.env.ALERTS_ONLY ? 3 : 33);
    console.log('Completed', Object.keys(results).length);
  } finally {
    await browser?.close();
    java?.kill();
    smtp?.kill();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
