import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.REPORT_PLAYWRIGHT || 'playwright');

const outDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../report-assets/diagrams');
const baseCss = `
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: "Noto Sans CJK SC", "Microsoft YaHei", sans-serif; background: #ffffff; color: #162c3d; padding: 20px; width: 1120px; }
  .card { border: 1.5px solid #cbdbe6; border-radius: 14px; background: #fbfdff; padding: 22px 24px 20px; }
  .title { font-size: 20px; font-weight: 700; color: #0b4f75; margin-bottom: 4px; }
  .subtitle { font-size: 13px; color: #557084; margin-bottom: 16px; }
  svg { width: 100%; height: auto; display: block; }
  .box { fill: #ffffff; stroke: #0e7490; stroke-width: 1.8; rx: 8; }
  .box-soft { fill: #eef7fb; stroke: #0e7490; stroke-width: 1.5; rx: 8; }
  .box-dark { fill: #0d5c82; stroke: #08415c; stroke-width: 1.8; rx: 8; }
  .box-amber { fill: #fff8eb; stroke: #d97706; stroke-width: 1.6; rx: 8; }
  .box-green { fill: #eefaf3; stroke: #15803d; stroke-width: 1.6; rx: 8; }
  .box-purple { fill: #f5f3ff; stroke: #6d28d9; stroke-width: 1.6; rx: 8; }
  .hdr { font-size: 13.5px; font-weight: 700; fill: #0c4a6e; }
  .hdr-w { font-size: 13.5px; font-weight: 700; fill: #ffffff; }
  .txt { font-size: 11.8px; fill: #254154; }
  .muted { font-size: 11px; fill: #5c7588; }
  .code { font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 11px; fill: #0f4c6e; }
  .arrow { stroke: #1e6b8a; stroke-width: 1.7; fill: none; }
  .arrow-dash { stroke: #4b6b82; stroke-width: 1.5; stroke-dasharray: 5,4; fill: none; }
  .arrow-warn { stroke: #c2410c; stroke-width: 1.6; stroke-dasharray: 4,3; fill: none; }
  .term {
    background: #0f172a; color: #e2e8f0; border-radius: 10px; padding: 16px 18px;
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 11.8px;
    line-height: 1.5; white-space: pre-wrap; border: 1px solid #334155;
  }
  .hl { color: #38bdf8; font-weight: 700; }
  .ok { color: #4ade80; font-weight: 700; }
`;
const defs = `<defs>
  <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#1e6b8a"/></marker>
  <marker id="arr-dash" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#4b6b82"/></marker>
  <marker id="arr-warn" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#c2410c"/></marker>
</defs>`;

const diagrams = [
  {
    name: 'diag-class-domain-overview.png',
    title: '平台演进后端六大业务包与核心组件依赖全景图',
    subtitle: '严格遵守包边界与依赖倒置，OrderSettlementService 向下协调各领域包，evolution 与 monitoring 提供横切治理',
    svg: `<svg viewBox="0 0 1060 390">${defs}
      <rect x="330" y="18" width="400" height="72" class="box-dark"/>
      <text x="530" y="46" text-anchor="middle" class="hdr-w">elm_bk.service.OrderSettlementService</text>
      <text x="530" y="68" text-anchor="middle" font-size="11.5" fill="#e0f2fe">唯一资产结算门面 (settlePayment / cancelOrder / awardCompletion)</text>

      <rect x="24" y="132" width="240" height="132" class="box-soft"/>
      <text x="144" y="156" text-anchor="middle" class="hdr">elm_bk.wallet</text>
      <text x="40" y="180" class="txt">• WalletController (9 端点)</text>
      <text x="40" y="200" class="txt">• WalletService (锁序防死锁)</text>
      <text x="40" y="220" class="txt">• VirtualWallet (DDD 充血模型)</text>
      <text x="40" y="240" class="txt">• WalletRepository (JDBC/FOR UPDATE)</text>

      <rect x="284" y="132" width="240" height="132" class="box-green"/>
      <text x="404" y="156" text-anchor="middle" class="hdr">elm_bk.points</text>
      <text x="300" y="180" class="txt">• PointsController (7 端点)</text>
      <text x="300" y="200" class="txt">• PointsService (FIFO 批次)</text>
      <text x="300" y="220" class="txt">• PointsMallService / PointsCache</text>
      <text x="300" y="240" class="txt">• PointsEventService (Outbox/MQ)</text>

      <rect x="544" y="132" width="240" height="132" class="box-purple"/>
      <text x="664" y="156" text-anchor="middle" class="hdr" fill="#5b21b6">elm_bk.loyalty</text>
      <text x="560" y="180" class="txt">• Loyalty &amp; LoyaltyAdminController</text>
      <text x="560" y="200" class="txt">• Membership &amp; PurchaseService</text>
      <text x="560" y="220" class="txt">• MarketingService (组合促销)</text>
      <text x="560" y="240" class="txt">• LoyaltyNotificationService</text>

      <rect x="804" y="132" width="232" height="132" class="box-amber"/>
      <text x="920" y="156" text-anchor="middle" class="hdr" fill="#9a3412">elm_bk.monitoring</text>
      <text x="820" y="180" class="txt">• ApiMetricsFilter (全局采点)</text>
      <text x="820" y="200" class="txt">• ApiMetrics (60s 滑动桶)</text>
      <text x="820" y="220" class="txt">• MonitoringService (CAS 冷却)</text>
      <text x="820" y="240" class="txt">• SimpleHttpServer (8888 端口)</text>

      <rect x="110" y="298" width="400" height="72" class="box"/>
      <text x="310" y="324" text-anchor="middle" class="hdr">elm_bk.evolution（全局策略与幂等工具）</text>
      <text x="310" y="346" text-anchor="middle" class="txt">EvolutionAdminController / PolicyRepository / RequestKeys</text>

      <rect x="550" y="298" width="400" height="72" class="box"/>
      <text x="750" y="324" text-anchor="middle" class="hdr">elm_bk.service.AssetService（防腐兼容适配器）</text>
      <text x="750" y="346" text-anchor="middle" class="txt">为 1.0 资产旧契约接口提供无损转发至 Wallet &amp; Points</text>

      <path d="M 430 90 L 144 132" class="arrow" marker-end="url(#arr)"/>
      <path d="M 500 90 L 404 132" class="arrow" marker-end="url(#arr)"/>
      <path d="M 560 90 L 664 132" class="arrow" marker-end="url(#arr)"/>
      <path d="M 144 264 L 250 298" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 404 264 L 350 298" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 664 264 L 720 298" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 920 264 L 460 298" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-api-auth-security.png',
    title: 'JWT 无状态鉴权、方法级权限隔离与实体归属校验时序图',
    subtitle: '杜绝客户端伪造 userId 或跨角色越权访问店铺钱包、管理后台与他人收货地址',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      ${['四端请求客户端', 'JWTFilter + SecurityChain', '@PreAuthorize 控制器', 'CurrentUserService & 校验'].map((t, i) => {
        const x = 40 + i * 260;
        return `<rect x="${x}" y="18" width="215" height="36" class="box-dark"/><text x="${x+107}" y="41" text-anchor="middle" class="hdr-w">${t}</text>
                <line x1="${x+107}" y1="54" x2="${x+107}" y2="342" stroke="#94a3b8" stroke-dasharray="4,4"/>`;
      }).join('')}
      <path d="M 147 84 L 407 84" class="arrow" marker-end="url(#arr)"/>
      <text x="277" y="76" text-anchor="middle" class="txt">1. 携带 Bearer JWT + 请求体 (不含 userId)</text>
      <path d="M 407 118 L 667 118" class="arrow" marker-end="url(#arr)"/>
      <text x="537" y="110" text-anchor="middle" class="txt">2. 验证签名与有效角色 (USER/BUSINESS/ADMIN)</text>
      <path d="M 667 154 L 407 154" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="537" y="146" text-anchor="middle" class="txt">3. 角色不匹配 (如顾客访问 /admin/**) → 403 Forbidden</text>
      <path d="M 667 194 L 927 194" class="arrow" marker-end="url(#arr)"/>
      <text x="797" y="186" text-anchor="middle" class="txt">4. 从 SecurityContext 提取真实 userId</text>
      <path d="M 927 236 L 667 236" class="arrow" marker-end="url(#arr)"/>
      <text x="797" y="228" text-anchor="middle" class="txt">5. 校验 business.userId / address.userId 归属</text>
      <path d="M 667 278 L 147 278" class="arrow" marker-end="url(#arr)"/>
      <text x="407" y="270" text-anchor="middle" class="txt">6. 归属通过返回 200 HttpResult；越权抛 AccessDeniedException</text>
      <rect x="60" y="300" width="940" height="36" class="box-green"/>
      <text x="530" y="323" text-anchor="middle" class="txt">安全收益：登录强制校对所选端权限；ApiMetricsFilter 同步采集 401/403 异常率并参与监控告警</text>
    </svg>`
  },
  {
    name: 'diag-points-mall-sequence.png',
    title: '积分商城原子兑换（防超卖 + 地址归属校验 + FIFO 扣分）时序图',
    subtitle: '以同一本地事务串行执行幂等判重、地址归属核验、条件更新减库存与 FIFO 批次消费',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      ${['顾客前端 / PointsController', 'PointsMallService', 'PointsService (FIFO)', 'MySQL + PointsCache'].map((t, i) => {
        const x = 40 + i * 260;
        return `<rect x="${x}" y="18" width="215" height="36" class="box-dark"/><text x="${x+107}" y="41" text-anchor="middle" class="hdr-w">${t}</text>
                <line x1="${x+107}" y1="54" x2="${x+107}" y2="342" stroke="#94a3b8" stroke-dasharray="4,4"/>`;
      }).join('')}
      <path d="M 147 84 L 407 84" class="arrow" marker-end="url(#arr)"/>
      <text x="277" y="76" text-anchor="middle" class="txt">1. POST /redemptions { productId, addressId, requestKey }</text>
      <path d="M 407 118 L 927 118" class="arrow" marker-end="url(#arr)"/>
      <text x="667" y="110" text-anchor="middle" class="txt">2. 锁用户资产并查 uk_redemption_request 幂等返回</text>
      <path d="M 407 154 L 927 154" class="arrow" marker-end="url(#arr)"/>
      <text x="667" y="146" text-anchor="middle" class="txt">3. 校验 deliveryaddress.user_id == uid 且未删除，生成快照</text>
      <path d="M 407 190 L 927 190" class="arrow" marker-end="url(#arr)"/>
      <text x="667" y="182" text-anchor="middle" class="txt">4. UPDATE points_product SET stock=stock-1 WHERE stock&gt;=1</text>
      <path d="M 407 228 L 667 228" class="arrow" marker-end="url(#arr)"/>
      <text x="537" y="220" text-anchor="middle" class="txt">5. FIFO 扣减可用积分批次并写 SPEND 流水</text>
      <path d="M 667 264 L 927 264" class="arrow" marker-end="url(#arr)"/>
      <text x="797" y="256" text-anchor="middle" class="txt">6. 事务提交后 afterCommit 递增 Redis 版本号并删缓存</text>
      <path d="M 407 302 L 147 302" class="arrow" marker-end="url(#arr)"/>
      <text x="277" y="294" text-anchor="middle" class="txt">7. 返回兑换凭证（含商品名、积分价与不可变地址快照）</text>
    </svg>`
  },
  {
    name: 'diag-order-state-machine.png',
    title: '订单生命周期状态机与双钱包/积分批次资产联动流转图',
    subtitle: '以数据库订单状态为主干，确保资金冻结、积分冻结、收货解冻与取消全量回滚严格同步',
    svg: `<svg viewBox="0 0 1060 330">${defs}
      <rect x="24" y="56" width="180" height="78" class="box-soft"/>
      <text x="114" y="84" text-anchor="middle" class="hdr">0. 待支付 (UNPAID)</text>
      <text x="114" y="106" text-anchor="middle" class="txt">已锁库存与下单快照</text>

      <rect x="276" y="56" width="220" height="78" class="box-amber"/>
      <text x="386" y="84" text-anchor="middle" class="hdr" fill="#9a3412">1. 待接单/配送 (PAID)</text>
      <text x="386" y="104" text-anchor="middle" class="txt">商家 wallet.frozen += payable</text>
      <text x="386" y="122" text-anchor="middle" class="muted">写 points_frozen_reward</text>

      <rect x="572" y="56" width="220" height="78" class="box"/>
      <text x="682" y="84" text-anchor="middle" class="hdr">2. 制作与骑手配送中</text>
      <text x="682" y="104" text-anchor="middle" class="txt">商家接单 → 骑手抢单/送达</text>
      <text x="682" y="122" text-anchor="middle" class="muted">货款与奖励仍保持冻结</text>

      <rect x="858" y="56" width="182" height="78" class="box-green"/>
      <text x="949" y="84" text-anchor="middle" class="hdr" fill="#166534">3. 已完成 (COMPLETED)</text>
      <text x="949" y="104" text-anchor="middle" class="txt">商家 frozen → balance</text>
      <text x="949" y="122" text-anchor="middle" class="muted">积分解冻转入可用批次</text>

      <rect x="276" y="214" width="516" height="84" class="box-soft"/>
      <text x="534" y="242" text-anchor="middle" class="hdr">已取消 / 已退款 (CANCELLED / REFUNDED)</text>
      <text x="534" y="264" text-anchor="middle" class="txt">• 未支付取消：恢复菜品库存 + 释放优惠券</text>
      <text x="534" y="284" text-anchor="middle" class="txt">• 已支付取消：扣减商家 frozen + 买家先还借款再退余额/奖励 + 未过期积分退回原批 + 撤销冻结奖励</text>

      <path d="M 204 95 L 276 95" class="arrow" marker-end="url(#arr)"/>
      <text x="240" y="84" text-anchor="middle" class="muted">settlePayment</text>
      <path d="M 496 95 L 572 95" class="arrow" marker-end="url(#arr)"/>
      <text x="534" y="84" text-anchor="middle" class="muted">接单配送</text>
      <path d="M 792 95 L 858 95" class="arrow" marker-end="url(#arr)"/>
      <text x="825" y="84" text-anchor="middle" class="muted">确认收货</text>
      <path d="M 114 134 L 114 256 L 276 256" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 386 134 L 386 214" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 682 134 L 682 214" class="arrow-warn" marker-end="url(#arr-warn)"/>
    </svg>`
  },
  {
    name: 'ev-compose-yaml-overview.png',
    title: 'docker-compose.demo.yml 七容器启动依赖与健康探测链路图',
    subtitle: '严格按照 service_healthy 与 service_completed_successfully 顺序拉起服务，消除启动竞态报错',
    svg: `<svg viewBox="0 0 1060 320">${defs}
      <rect x="28" y="34" width="210" height="72" class="box"/>
      <text x="133" y="62" text-anchor="middle" class="hdr">mysql (健康检查就绪)</text>
      <text x="133" y="84" text-anchor="middle" class="muted">mysqladmin ping 探测</text>
      <rect x="28" y="130" width="210" height="68" class="box"/>
      <text x="133" y="158" text-anchor="middle" class="hdr">redis (健康检查就绪)</text>
      <text x="133" y="178" text-anchor="middle" class="muted">redis-cli ping 探测</text>
      <rect x="28" y="220" width="210" height="74" class="box"/>
      <text x="133" y="248" text-anchor="middle" class="hdr">rabbitmq &amp; mailpit</text>
      <text x="133" y="268" text-anchor="middle" class="muted">diagnostics ping &amp; SMTP 1025</text>

      <rect x="300" y="34" width="230" height="106" class="box-amber"/>
      <text x="415" y="64" text-anchor="middle" class="hdr" fill="#9a3412">migrate（一次性迁移器）</text>
      <text x="415" y="88" text-anchor="middle" class="txt">导入 schema + 演示种子</text>
      <text x="415" y="108" text-anchor="middle" class="txt">执行 003/005/007/008 SQL</text>
      <text x="415" y="126" text-anchor="middle" class="muted">exit 0 后触发下游</text>

      <rect x="595" y="84" width="215" height="136" class="box-dark"/>
      <text x="702" y="114" text-anchor="middle" class="hdr-w">backend (Spring Boot)</text>
      <text x="702" y="138" text-anchor="middle" font-size="11.5" fill="#e0f2fe">端口 18080 + 8888</text>
      <text x="702" y="160" text-anchor="middle" font-size="11" fill="#bae6fd">依赖基础设施就绪</text>
      <text x="702" y="182" text-anchor="middle" font-size="11" fill="#bae6fd">前端 depends_on 仅保证启动次序</text>

      <rect x="860" y="84" width="175" height="136" class="box-green"/>
      <text x="947" y="114" text-anchor="middle" class="hdr" fill="#166534">frontend (Nginx)</text>
      <text x="947" y="138" text-anchor="middle" class="txt">127.0.0.1:18081</text>
      <text x="947" y="160" text-anchor="middle" class="txt">静态资源 + 反代</text>
      <text x="947" y="182" text-anchor="middle" class="muted">/api &amp; /ws 同源转发</text>

      <path d="M 238 70 L 300 70" class="arrow" marker-end="url(#arr)"/>
      <path d="M 530 88 L 595 126" class="arrow" marker-end="url(#arr)"/>
      <path d="M 238 164 L 595 154" class="arrow" marker-end="url(#arr)"/>
      <path d="M 238 256 L 595 184" class="arrow" marker-end="url(#arr)"/>
      <path d="M 810 152 L 860 152" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },
  {
    name: 'ev-git-repo-structure.png',
    title: '规范化工程仓库目录结构与前后端模块职责对照卡片',
    subtitle: '将基线零散路径统一整合至 backend / frontend / docs / scripts 标准工程树',
    svg: `<foreignObject x="0" y="0" width="1060" height="310"></foreignObject>`,
    htmlBody: `<div class="term"><span class="hl">eleme-platform-evolution/ (main 分支主工作区)</span>
├── <span class="ok">backend/</span>                    <span class="hl"># Java 17 + Spring Boot 3.4.6 后端工程与 Maven Wrapper</span>
│   ├── src/main/java/elm_bk/
│   │   ├── <span class="ok">wallet/</span>             # 虚拟钱包 (controller / service / domain.VirtualWallet / repository)
│   │   ├── <span class="ok">points/</span>             # 积分体系 (controller / service / domain / repository / cache / messaging)
│   │   ├── <span class="ok">loyalty/</span>            # 扩展营销 (会员等级 / 生日 / 月度抽奖 / 组合促销 / 到期预警)
│   │   ├── <span class="ok">monitoring/</span>         # API 监控 (ApiMetricsFilter / 时间桶 / AlertCondition &amp; Channel / SimpleHttpServer)
│   │   ├── <span class="ok">evolution/</span>          # 运营后台配置与公共策略/幂等键工具
│   │   └── service/OrderSettlementService.java  # 订单支付/退款/收货唯一资产结算门面
│   ├── db/migrations/          # 001~006 历史修复 + 007_platform_evolution.sql(11表) + 008_optional_features.sql(8表)
│   └── src/test/java/elm_bk/   # 58 个测试类 (394 默认单测 + 4 原生基础设施 + 并发/事务回滚专项)
├── <span class="ok">frontend/</span>                   <span class="hl"># Vue 3.2 + Vue Router 4 四端前端工程 + 243 项单元测试</span>
│   └── src/ (api/evolution.js, router/index.js 角色守卫, views/Wallet|Points|Membership|Promotions|Admin*)
├── <span class="ok">docs/</span>                       # DEPLOYMENT.md, DEVELOPMENT.md, UPSTREAM.md, 本实验报告 (.docx &amp; .pdf)
├── <span class="ok">scripts/</span>                    # ensure-demo-env.sh, check-architecture.sh, check-repository.mjs, test-native-services.sh
└── docker-compose.demo.yml     # 7 容器演示编排配置 (绑定 127.0.0.1 回环地址)</div>`
  }
];

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1120, height: 800 }, deviceScaleFactor: 2 });
    for (const d of diagrams) {
      const inner = d.htmlBody || d.svg;
      const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${baseCss}</style></head><body><div class="card"><div class="title">${d.title}</div><div class="subtitle">${d.subtitle}</div>${inner}</div></body></html>`;
      await page.setContent(html, { waitUntil: 'load' });
      await page.locator('.card').screenshot({ path: path.join(outDir, d.name) });
      console.log('Rendered batch3:', d.name);
    }
  } finally {
    await browser.close();
  }
})();
