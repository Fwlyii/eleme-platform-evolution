import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.REPORT_PLAYWRIGHT || 'playwright');

const outDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../report-assets/diagrams');
fs.mkdirSync(outDir, { recursive: true });

const baseCss = `
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "WenQuanYi Micro Hei", sans-serif;
    background: #ffffff;
    color: #162c3d;
    padding: 20px;
    width: 1120px;
  }
  .card {
    border: 1.5px solid #cbdbe6;
    border-radius: 14px;
    background: #fbfdff;
    padding: 22px 24px 20px;
  }
  .title {
    font-size: 20px;
    font-weight: 700;
    color: #0b4f75;
    margin-bottom: 4px;
    letter-spacing: 0.3px;
  }
  .subtitle {
    font-size: 13px;
    color: #557084;
    margin-bottom: 16px;
  }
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
`;

const defs = `
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1e6b8a"/>
    </marker>
    <marker id="arr-dash" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#4b6b82"/>
    </marker>
    <marker id="arr-warn" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#c2410c"/>
    </marker>
    <marker id="tri" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
      <path d="M 1 1 L 11 6 L 1 11 z" fill="#ffffff" stroke="#1e6b8a" stroke-width="1.5"/>
    </marker>
  </defs>
`;

const diagrams = [
  {
    name: 'diag-architecture.png',
    title: '饿了么平台演进总体系统架构图',
    subtitle: 'Vue 3 四端交互 + Spring Boot 3 DDD 分层核心 + MySQL/Redis/RabbitMQ 高可用基础设施 + 独立 SimpleHttpServer 监控',
    svg: `<svg viewBox="0 0 1060 560">${defs}
      <!-- Client Layer -->
      <rect x="16" y="12" width="1028" height="82" class="box-soft"/>
      <text x="32" y="34" class="hdr">客户端接入层（Vue 3.2 + Vue Router + Axios + WebSocket，Nginx 同源代理）</text>
      <rect x="34" y="44" width="225" height="38" class="box"/><text x="146" y="68" text-anchor="middle" class="txt">顾客端（钱包/积分/会员抽奖/促销/结算）</text>
      <rect x="278" y="44" width="225" height="38" class="box"/><text x="390" y="68" text-anchor="middle" class="txt">商家端（店铺钱包/冻结货款/订单履约）</text>
      <rect x="522" y="44" width="225" height="38" class="box"/><text x="634" y="68" text-anchor="middle" class="txt">骑手端（配送调度/状态流转）</text>
      <rect x="766" y="44" width="260" height="38" class="box"/><text x="896" y="68" text-anchor="middle" class="txt">运营管理端（策略配置/奖池促销/监控告警）</text>

      <!-- Filter & Monitoring -->
      <rect x="16" y="114" width="760" height="62" class="box"/>
      <text x="32" y="137" class="hdr">API 网关与安全过滤层（Spring Security JWT + RequestIdentityBoundary + ApiMetricsFilter）</text>
      <text x="32" y="158" class="txt">路由模板归一化 · 角色权限校验(USER/MERCHANT/RIDER/ADMIN) · 无匹配路由归入 /api/UNMATCHED · TPS/延迟/错误率采样</text>

      <rect x="796" y="114" width="248" height="162" class="box-amber"/>
      <text x="920" y="139" text-anchor="middle" class="hdr">独立 API 监控服务</text>
      <text x="920" y="160" text-anchor="middle" class="code">SimpleHttpServer (:8888)</text>
      <rect x="814" y="172" width="212" height="32" class="box"/><text x="920" y="193" text-anchor="middle" class="txt">GET /apistat（HTML可视化）</text>
      <rect x="814" y="212" width="212" height="32" class="box"/><text x="920" y="233" text-anchor="middle" class="txt">GET /apistat/data（JSON快照）</text>
      <text x="920" y="264" text-anchor="middle" class="muted">AlertCondition &amp; AlertChannel SPI</text>

      <!-- Service & Domain Layer -->
      <rect x="16" y="196" width="760" height="156" class="box-soft"/>
      <text x="32" y="219" class="hdr">业务编排与领域服务层（Spring Boot 3 / Java 17）</text>
      <rect x="32" y="232" width="174" height="106" class="box"/>
      <text x="119" y="254" text-anchor="middle" class="hdr">订单与结算重构域</text>
      <text x="42" y="274" class="code">OrderSubmissionService</text>
      <text x="42" y="291" class="code">OrderPricingService</text>
      <text x="42" y="308" class="code">OrderSettlementService</text>
      <text x="42" y="325" class="code">OrderStateTransition</text>

      <rect x="218" y="232" width="174" height="106" class="box-dark"/>
      <text x="305" y="254" text-anchor="middle" class="hdr-w">虚拟钱包 DDD 域</text>
      <text x="228" y="274" font-family="monospace" font-size="11" fill="#e0f2fe">VirtualWallet (充血模型)</text>
      <text x="228" y="291" font-family="monospace" font-size="11" fill="#e0f2fe">WalletService (ID顺序锁)</text>
      <text x="228" y="308" font-family="monospace" font-size="11" fill="#e0f2fe">充值返利/提现回收/冻结</text>
      <text x="228" y="325" font-family="monospace" font-size="11" fill="#e0f2fe">VIP透支/免息/8位计息</text>

      <rect x="404" y="232" width="174" height="106" class="box"/>
      <text x="491" y="254" text-anchor="middle" class="hdr">积分与商城域</text>
      <text x="414" y="274" class="code">PointsService (批次FIFO)</text>
      <text x="414" y="291" class="code">PointsEventService</text>
      <text x="414" y="308" class="code">PointsMallService</text>
      <text x="414" y="325" class="code">PointsScheduler</text>

      <rect x="590" y="232" width="172" height="106" class="box"/>
      <text x="676" y="254" text-anchor="middle" class="hdr">会员与营销扩展域</text>
      <text x="600" y="274" class="code">MembershipService</text>
      <text x="600" y="291" class="code">MembershipPurchase</text>
      <text x="600" y="308" class="code">MarketingService</text>
      <text x="600" y="325" class="code">LoyaltyScheduler</text>

      <!-- Monitoring Service box on right middle -->
      <rect x="796" y="292" width="248" height="60" class="box"/>
      <text x="920" y="315" text-anchor="middle" class="hdr">告警评估引擎 MonitoringService</text>
      <text x="920" y="336" text-anchor="middle" class="txt">日志 / 站内信(type=7) / SMTP邮件</text>

      <!-- Data & Infra Layer -->
      <rect x="16" y="374" width="1028" height="170" class="box-green"/>
      <text x="32" y="397" class="hdr">数据持久化与高可用基础设施层</text>
      <rect x="34" y="410" width="320" height="118" class="box"/>
      <text x="194" y="432" text-anchor="middle" class="hdr">MySQL 8.0（Spring JDBC + MyBatis）</text>
      <text x="46" y="452" class="txt">• 原有表 + 007/008 迁移新增 19 张演进表</text>
      <text x="46" y="470" class="txt">• virtual_wallet / wallet_transaction / wallet_loan</text>
      <text x="46" y="488" class="txt">• points_batch / points_allocation / points_event</text>
      <text x="46" y="506" class="txt">• loyalty_profile / points_lottery_draw / promotion</text>

      <rect x="372" y="410" width="215" height="118" class="box"/>
      <text x="479" y="432" text-anchor="middle" class="hdr">Redis Cache-Aside</text>
      <text x="384" y="454" class="txt">• 积分账户余额与规则缓存</text>
      <text x="384" y="473" class="txt">• 版本号递增 + 提交后失效</text>
      <text x="384" y="492" class="txt">• 有界 TTL + 宕机自动回退DB</text>
      <text x="384" y="511" class="muted">PointsCache (可选开关)</text>

      <rect x="605" y="410" width="225" height="118" class="box"/>
      <text x="717" y="432" text-anchor="middle" class="hdr">RabbitMQ + DB Outbox</text>
      <text x="617" y="454" class="txt">• Durable Exchange &amp; Queue</text>
      <text x="617" y="473" class="txt">• Publisher Confirms + DLQ</text>
      <text x="617" y="492" class="txt">• 30s 断路降级数据库轮询</text>
      <text x="617" y="511" class="muted">PointsMessageBridge</text>

      <rect x="848" y="410" width="180" height="118" class="box"/>
      <text x="938" y="432" text-anchor="middle" class="hdr">外部集成与通知</text>
      <text x="860" y="454" class="txt">• SMTP 告警投递通道</text>
      <text x="860" y="473" class="txt">• WebSocket 实时推送</text>
      <text x="860" y="492" class="txt">• Amap / DashScope 适配器</text>
      <text x="860" y="511" class="muted">NotificationDispatcher</text>

      <!-- Connectors -->
      <path d="M 390 94 L 390 114" class="arrow" marker-end="url(#arr)"/>
      <path d="M 390 176 L 390 196" class="arrow" marker-end="url(#arr)"/>
      <path d="M 776 145 L 796 145" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 920 276 L 920 292" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 190 352 L 190 410" class="arrow" marker-end="url(#arr)"/>
      <path d="M 480 352 L 480 410" class="arrow" marker-end="url(#arr)"/>
      <path d="M 676 352 L 676 410" class="arrow" marker-end="url(#arr)"/>
      <path d="M 938 352 L 938 410" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },
  {
    name: 'diag-wallet-class.png',
    title: '虚拟钱包 DDD 充血模型核心类图',
    subtitle: 'VirtualWallet 封装充值返利、提现回收、冻结解冻、退款与 8 位小数中间精度计息不变量，Service 仅负责事务锁序与持久化',
    svg: `<svg viewBox="0 0 1060 520">${defs}
      <!-- VirtualWallet Domain -->
      <rect x="330" y="18" width="400" height="312" class="box-dark"/>
      <rect x="330" y="64" width="400" height="128" fill="#ffffff" stroke="#08415c" stroke-width="1.5"/>
      <rect x="330" y="192" width="400" height="138" fill="#f8fcff" stroke="#08415c" stroke-width="1.5"/>
      <text x="530" y="40" text-anchor="middle" class="hdr-w">&lt;&lt;DDD Domain&gt;&gt; VirtualWallet</text>
      <text x="530" y="56" text-anchor="middle" font-size="11" fill="#bae6fd">elm_bk.wallet.domain.VirtualWallet</text>
      <text x="344" y="84" class="code">- id: long</text>
      <text x="344" y="102" class="code">- balance: BigDecimal (含bonus)</text>
      <text x="344" y="120" class="code">- frozen: BigDecimal (待结算货款)</text>
      <text x="344" y="138" class="code">- bonus: BigDecimal (不可提现奖励)</text>
      <text x="344" y="156" class="code">- debt: BigDecimal / interest: BigDecimal(8)</text>
      <text x="344" y="174" class="code">- debtSince: LocalDate / interestDate: LocalDate</text>
      <text x="344" y="212" class="code">+ recharge(amount, policy): BigDecimal</text>
      <text x="344" y="230" class="code">+ withdraw(amount, policy): Withdrawal</text>
      <text x="344" y="248" class="code">+ pay(amount, creditLimit, today): Debit</text>
      <text x="344" y="266" class="code">+ receiveFrozen(amount) / release(amount)</text>
      <text x="344" y="284" class="code">+ refund(amount, borrowed, returnedBonus)</text>
      <text x="344" y="302" class="code">+ accrueInterest(policy, today) / repay(amount)</text>
      <text x="344" y="320" class="code">- verify()  // 非负与 bonus&lt;=balance 不变量校验</text>

      <!-- WalletPolicy -->
      <rect x="24" y="24" width="250" height="148" class="box-soft"/>
      <text x="149" y="46" text-anchor="middle" class="hdr">&lt;&lt;Value Object&gt;&gt; WalletPolicy</text>
      <line x1="24" y1="56" x2="274" y2="56" stroke="#0e7490"/>
      <text x="36" y="76" class="code">rechargeThreshold: BigDecimal</text>
      <text x="36" y="94" class="code">rewardRate: BigDecimal</text>
      <text x="36" y="112" class="code">withdrawalFeeRate: BigDecimal</text>
      <text x="36" y="130" class="code">graceDays: int (默认30)</text>
      <text x="36" y="148" class="code">dailyInterestRate: BigDecimal</text>
      <text x="36" y="164" class="code">memberCreditLimit: BigDecimal</text>

      <!-- Nested records -->
      <rect x="24" y="204" width="250" height="122" class="box"/>
      <text x="149" y="226" text-anchor="middle" class="hdr">&lt;&lt;Domain Records&gt;&gt;</text>
      <line x1="24" y1="236" x2="274" y2="236" stroke="#0e7490"/>
      <text x="36" y="258" class="code">Withdrawal(payout, fee, reclaimed)</text>
      <text x="36" y="280" class="code">Debit(borrowed, usedBonus)</text>
      <text x="36" y="302" class="code">WalletSnapshot(wallet, policy,</text>
      <text x="36" y="318" class="code">  creditLimit, dueDate, loans)</text>

      <!-- WalletService -->
      <rect x="780" y="24" width="256" height="200" class="box"/>
      <text x="908" y="46" text-anchor="middle" class="hdr">&lt;&lt;Service&gt;&gt; WalletService</text>
      <line x1="780" y1="56" x2="1036" y2="56" stroke="#0e7490"/>
      <text x="792" y="78" class="code">+ recharge(userId, amt, key)</text>
      <text x="792" y="96" class="code">+ withdraw(ownerType, id, amt, key)</text>
      <text x="792" y="114" class="code">+ payOrder(buyerId, bizId, orderId)</text>
      <text x="792" y="132" class="code">+ completeOrder(orderId)</text>
      <text x="792" y="150" class="code">+ refundOrder(orderId)</text>
      <text x="792" y="168" class="code">+ repay(userId, amt, key)</text>
      <text x="792" y="188" class="muted">• 按 min(id), max(id) 顺序加行锁</text>
      <text x="792" y="206" class="muted">• businessKey 幂等去重</text>

      <!-- Repository & Settlement -->
      <rect x="330" y="370" width="320" height="124" class="box"/>
      <text x="490" y="392" text-anchor="middle" class="hdr">&lt;&lt;Repository&gt;&gt; WalletRepository</text>
      <line x1="330" y1="402" x2="650" y2="402" stroke="#0e7490"/>
      <text x="344" y="422" class="code">+ ensureWallet / lock(id) / lockPair(a,b)</text>
      <text x="344" y="440" class="code">+ saveWallet(VirtualWallet)</text>
      <text x="344" y="458" class="code">+ recordTransaction(businessKey, ...)</text>
      <text x="344" y="476" class="code">+ insertLoan / repayLoans / refundLoan</text>

      <rect x="690" y="370" width="346" height="124" class="box-amber"/>
      <text x="863" y="392" text-anchor="middle" class="hdr">OrderSettlementService &amp; LoyaltyPolicy</text>
      <line x1="690" y1="402" x2="1036" y2="402" stroke="#d97706"/>
      <text x="702" y="422" class="code">+ payOrder / cancelOrder / awardCompletion</text>
      <text x="702" y="440" class="txt">• 先锁顾客 user_asset，再结算积分与钱包</text>
      <text x="702" y="458" class="txt">• 查询 LoyaltyPolicy 获取会员实时透支额度</text>
      <text x="702" y="476" class="txt">• 还款后入队 REPAY 行为积分事件</text>

      <path d="M 274 98 L 330 98" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 274 264 L 330 264" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 780 124 L 730 124" class="arrow" marker-end="url(#arr)"/>
      <path d="M 880 224 L 880 370" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 780 180 L 755 180 L 755 348 L 580 348 L 580 370" class="arrow" marker-end="url(#arr)"/>
      <path d="M 520 330 L 520 370" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-points-class.png',
    title: '积分管理与会员营销核心类图',
    subtitle: 'PointsService 批次FIFO管理、PointsEventService 异步发件箱、PointsCache Redis 缓存与 MarketingService 会员促销协同',
    svg: `<svg viewBox="0 0 1060 510">${defs}
      <rect x="24" y="20" width="310" height="196" class="box"/>
      <text x="179" y="42" text-anchor="middle" class="hdr">PointsService（批次与过期核心）</text>
      <line x1="24" y1="52" x2="334" y2="52" stroke="#0e7490"/>
      <text x="36" y="72" class="code">+ award / awardFrozen(...)</text>
      <text x="36" y="90" class="code">+ settleReward(userId, orderId, release)</text>
      <text x="36" y="108" class="code">+ consume(userId, pts, key, desc)</text>
      <text x="36" y="126" class="code">+ refundOrderPoints(userId, orderId)</text>
      <text x="36" y="144" class="code">+ expireDue(userId)</text>
      <text x="36" y="164" class="muted">• 锁账户后按 (expires_at, id) 扣减</text>
      <text x="36" y="182" class="muted">• 保存 points_allocation 支持原效期退还</text>
      <text x="36" y="200" class="muted">• 冻结期奖励随 expires_at 同步过期</text>

      <rect x="372" y="20" width="320" height="196" class="box-soft"/>
      <text x="532" y="42" text-anchor="middle" class="hdr">PointsEventService &amp; MessageBridge</text>
      <line x1="372" y1="52" x2="692" y2="52" stroke="#0e7490"/>
      <text x="384" y="72" class="code">+ enqueue(userId, source, key, amount)</text>
      <text x="384" y="90" class="code">+ process(eventId) // 锁行防重入</text>
      <text x="384" y="108" class="code">+ publish(eventId) // Publisher Confirm</text>
      <text x="384" y="126" class="code">+ consume(payload) // @RabbitListener</text>
      <text x="384" y="148" class="muted">• 事务提交后投递 RabbitMQ</text>
      <text x="384" y="166" class="muted">• 断连 30s 熔断自动降级数据库轮询</text>
      <text x="384" y="184" class="muted">• 消费前查锁订单状态，防退款后发奖</text>
      <text x="384" y="202" class="muted">• 10次失败入死信队列 / 运营端可重试</text>

      <rect x="726" y="20" width="310" height="196" class="box-amber"/>
      <text x="881" y="42" text-anchor="middle" class="hdr">Membership &amp; MarketingService</text>
      <line x1="726" y1="52" x2="1036" y2="52" stroke="#d97706"/>
      <text x="738" y="72" class="code">+ purchase(userId, level, reqKey)</text>
      <text x="738" y="90" class="code">+ draw(userId, reqKey) // 万分比抽奖</text>
      <text x="738" y="108" class="code">+ birthday(userId, date) / claimBirthday</text>
      <text x="738" y="126" class="code">+ behavior(userId, LIKE|COLLECT|REPAY)</text>
      <text x="738" y="144" class="code">+ orderPoints(...) // 等级倍率×促销倍率</text>
      <text x="738" y="166" class="muted">• NORMAL/SILVER/GOLD/DIAMOND</text>
      <text x="738" y="184" class="muted">• 2月29日平年按2月28日计发</text>
      <text x="738" y="202" class="muted">• 多场活动按 priority 择优命中</text>

      <rect x="24" y="264" width="240" height="114" class="box"/>
      <text x="144" y="286" text-anchor="middle" class="hdr">PointsQueryService</text>
      <line x1="24" y1="296" x2="264" y2="296" stroke="#0e7490"/>
      <text x="36" y="316" class="code">+ snapshot(userId)</text>
      <text x="36" y="334" class="code">+ policy() / transactions()</text>
      <text x="36" y="354" class="muted">先查 Redis 版本化缓存</text>
      <text x="36" y="370" class="muted">未命中或异常回源 MySQL</text>

      <rect x="292" y="264" width="240" height="114" class="box-green"/>
      <text x="412" y="286" text-anchor="middle" class="hdr">PointsCache (Redis)</text>
      <line x1="292" y1="296" x2="532" y2="296" stroke="#15803d"/>
      <text x="304" y="316" class="code">+ getAccount / putAccount</text>
      <text x="304" y="334" class="code">+ invalidateAfterCommit</text>
      <text x="304" y="354" class="muted">版本号Key + 随机有界TTL</text>
      <text x="304" y="370" class="muted">隔离读写与脏写回填</text>

      <rect x="560" y="264" width="230" height="114" class="box"/>
      <text x="675" y="286" text-anchor="middle" class="hdr">PointsMallService</text>
      <line x1="560" y1="296" x2="790" y2="296" stroke="#0e7490"/>
      <text x="572" y="316" class="code">+ redeem(userId, productId,</text>
      <text x="572" y="334" class="code">    addressId, requestKey)</text>
      <text x="572" y="354" class="muted">本人地址校验 + 原子扣库存</text>
      <text x="572" y="370" class="muted">地址与商品快照 + 请求幂等</text>

      <rect x="816" y="264" width="220" height="114" class="box-purple"/>
      <text x="926" y="286" text-anchor="middle" class="hdr">Schedulers 定时任务</text>
      <line x1="816" y1="296" x2="1036" y2="296" stroke="#6d28d9"/>
      <text x="828" y="316" class="code">PointsScheduler (每分钟)</text>
      <text x="828" y="334" class="code">LoyaltyScheduler (预警/生日)</text>
      <text x="828" y="354" class="muted">batch_id 去重站内消息提醒</text>
      <text x="828" y="370" class="muted">每轮最多扫100账号防抖</text>

      <rect x="24" y="410" width="1012" height="76" class="box-soft"/>
      <text x="40" y="434" class="hdr">领域值对象与规则模型：PointsRule（按来源/时段/最低金额/优先级计算） · PointsPolicy（抵扣率与上限） · Promotion（等级/金额/指定商品） · LoyaltyPolicy</text>
      <text x="40" y="458" class="txt">统一控制器边界：PointsController (/api/v1/points/**) · LoyaltyController (/api/v1/loyalty/**) · EvolutionAdminController / LoyaltyAdminController (/api/v1/admin/evolution/**)</text>

      <path d="M 372 118 L 334 118" class="arrow" marker-end="url(#arr)"/>
      <path d="M 692 118 L 726 118" class="arrow" marker-end="url(#arr)"/>
      <path d="M 144 264 L 144 216" class="arrow" marker-end="url(#arr)"/>
      <path d="M 264 320 L 292 320" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 675 264 L 300 216" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 926 264 L 926 216" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-order-activity.png',
    title: '订单支付、冻结、确认收货与取消退款 UML 活动图',
    subtitle: '以顾客资产锁前置防死锁，双钱包 ID 升序锁保证原子转账，积分奖励先冻结后随订单状态解冻或撤销',
    svg: `<svg viewBox="0 0 1060 540">${defs}
      <!-- Swimlanes -->
      <rect x="16" y="16" width="220" height="506" class="box-soft"/>
      <rect x="236" y="16" width="280" height="506" class="box"/>
      <rect x="516" y="16" width="280" height="506" class="box-soft"/>
      <rect x="796" y="16" width="248" height="506" class="box"/>
      <text x="126" y="40" text-anchor="middle" class="hdr">顾客 / 商家端</text>
      <text x="376" y="40" text-anchor="middle" class="hdr">OrderSettlementService</text>
      <text x="656" y="40" text-anchor="middle" class="hdr">VirtualWallet &amp; 锁控制</text>
      <text x="920" y="40" text-anchor="middle" class="hdr">PointsService &amp; Outbox</text>

      <!-- Step 1: Pay -->
      <circle cx="126" cy="72" r="9" fill="#0d5c82"/>
      <rect x="34" y="94" width="184" height="44" class="box"/><text x="126" y="120" text-anchor="middle" class="txt">选择积分抵扣并确认支付</text>
      <rect x="256" y="94" width="240" height="44" class="box-amber"/><text x="376" y="114" text-anchor="middle" class="txt">lockAssets(userId)</text><text x="376" y="130" text-anchor="middle" class="muted">先锁 user_asset 防并发死锁</text>
      <rect x="816" y="94" width="208" height="44" class="box"/><text x="920" y="114" text-anchor="middle" class="txt">FIFO 扣减可用积分批次</text><text x="920" y="130" text-anchor="middle" class="muted">写 points_allocation</text>

      <!-- Step 2: Atomic Transfer -->
      <rect x="536" y="164" width="240" height="56" class="box-dark"/>
      <text x="656" y="186" text-anchor="middle" class="hdr-w">按 min/max(id) 升序锁双钱包</text>
      <text x="656" y="206" text-anchor="middle" font-size="11.5" fill="#e0f2fe">VirtualWallet.pay() + receiveFrozen()</text>
      <rect x="256" y="164" width="240" height="56" class="box"/><text x="376" y="186" text-anchor="middle" class="txt">写入单条双钱包交易流水</text><text x="376" y="204" text-anchor="middle" class="muted">FROZEN + 记录 wallet_loan(如透支)</text>
      <rect x="816" y="164" width="208" height="56" class="box-green"/><text x="920" y="186" text-anchor="middle" class="txt">入队 points_event (ORDER)</text><text x="920" y="204" text-anchor="middle" class="muted">提交后投递MQ→冻结奖励</text>

      <!-- Decision diamond -->
      <polygon points="376,246 456,282 376,318 296,282" fill="#fff8eb" stroke="#d97706" stroke-width="1.8"/>
      <text x="376" y="286" text-anchor="middle" class="hdr">履约结果?</text>

      <!-- Branch A: Confirm Receipt -->
      <rect x="34" y="348" width="184" height="48" class="box-green"/><text x="126" y="370" text-anchor="middle" class="txt">商家备餐/骑手送达</text><text x="126" y="386" text-anchor="middle" class="muted">顾客确认收货</text>
      <rect x="256" y="348" width="240" height="48" class="box"/><text x="376" y="370" text-anchor="middle" class="txt">awardCompletionPoints()</text><text x="376" y="386" text-anchor="middle" class="muted">先锁顾客资产→解冻积分→解冻货款</text>
      <rect x="816" y="348" width="208" height="48" class="box-green"/><text x="920" y="370" text-anchor="middle" class="txt">settleReward(..., true)</text><text x="920" y="386" text-anchor="middle" class="muted">冻结奖转入可用批次</text>
      <rect x="536" y="348" width="240" height="48" class="box"/><text x="656" y="370" text-anchor="middle" class="txt">商家 VirtualWallet.release()</text><text x="656" y="386" text-anchor="middle" class="muted">冻结转可用余额，流水 COMPLETED</text>

      <!-- Branch B: Cancel / Refund -->
      <rect x="34" y="424" width="184" height="48" class="box-amber"/><text x="126" y="446" text-anchor="middle" class="txt">取消 / 退款订单</text><text x="126" y="462" text-anchor="middle" class="muted">（已支付）</text>
      <rect x="256" y="424" width="240" height="48" class="box"/><text x="376" y="446" text-anchor="middle" class="txt">cancelOrder(order, true)</text><text x="376" y="462" text-anchor="middle" class="muted">先锁顾客资产→撤积分→退钱</text>
      <rect x="816" y="424" width="208" height="48" class="box-amber"/><text x="920" y="446" text-anchor="middle" class="txt">撤销冻结奖 + 原效期退积分</text><text x="920" y="462" text-anchor="middle" class="muted">已过期的抵扣积分不恢复</text>
      <rect x="536" y="424" width="240" height="48" class="box"/><text x="656" y="446" text-anchor="middle" class="txt">扣商家冻结 + 买家 refund()</text><text x="656" y="462" text-anchor="middle" class="muted">优先冲减对应透支本金与奖励</text>

      <circle cx="126" cy="498" r="9" fill="#ffffff" stroke="#0d5c82" stroke-width="3"/><circle cx="126" cy="498" r="5" fill="#0d5c82"/>

      <path d="M 126 81 L 126 94" class="arrow" marker-end="url(#arr)"/>
      <path d="M 218 116 L 256 116" class="arrow" marker-end="url(#arr)"/>
      <path d="M 496 116 L 816 116" class="arrow" marker-end="url(#arr)"/>
      <path d="M 920 138 L 920 152 L 656 152 L 656 164" class="arrow" marker-end="url(#arr)"/>
      <path d="M 536 192 L 496 192" class="arrow" marker-end="url(#arr)"/>
      <path d="M 376 220 L 376 232 L 920 232 L 920 220" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 376 220 L 376 246" class="arrow" marker-end="url(#arr)"/>
      <path d="M 296 282 L 126 282 L 126 348" class="arrow" marker-end="url(#arr)"/>
      <text x="195" y="275" class="muted">确认收货</text>
      <path d="M 456 282 L 494 282 L 494 334 L 228 334 L 228 424 L 180 424" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="502" y="308" class="muted">取消退款</text>
      <path d="M 218 372 L 256 372" class="arrow" marker-end="url(#arr)"/>
      <path d="M 496 372 L 526 372 L 526 340 L 920 340 L 920 348" class="arrow" marker-end="url(#arr)"/>
      <path d="M 816 376 L 776 376" class="arrow" marker-end="url(#arr)"/>
      <path d="M 218 448 L 256 448" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 496 448 L 526 448 L 526 414 L 920 414 L 920 424" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 816 452 L 776 452" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 656 396 L 656 408 L 236 408 L 236 498 L 136 498" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 656 472 L 656 498 L 136 498" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-usecase.png',
    title: '平台演进新增与扩展功能系统用例图',
    subtitle: '涵盖顾客、商家、运营管理员及后台定时/监控四大参与者与 24 项核心及选做用例',
    svg: `<svg viewBox="0 0 1060 520">${defs}
      <rect x="190" y="16" width="680" height="488" rx="14" fill="#f9fcfe" stroke="#0e7490" stroke-width="1.8"/>
      <text x="530" y="42" text-anchor="middle" class="hdr">饿了么平台演进子系统边界（Wallet · Points · Loyalty · Monitoring）</text>

      <!-- Left Actor: Customer -->
      <circle cx="78" cy="140" r="18" fill="#e0f2fe" stroke="#0c4a6e" stroke-width="2"/>
      <line x1="78" y1="158" x2="78" y2="210" stroke="#0c4a6e" stroke-width="2"/>
      <line x1="50" y1="176" x2="106" y2="176" stroke="#0c4a6e" stroke-width="2"/>
      <line x1="78" y1="210" x2="54" y2="246" stroke="#0c4a6e" stroke-width="2"/>
      <line x1="78" y1="210" x2="102" y2="246" stroke="#0c4a6e" stroke-width="2"/>
      <text x="78" y="270" text-anchor="middle" class="hdr">顾客 (USER)</text>

      <!-- Left Bottom Actor: Merchant -->
      <circle cx="78" cy="360" r="18" fill="#eefaf3" stroke="#15803d" stroke-width="2"/>
      <line x1="78" y1="378" x2="78" y2="430" stroke="#15803d" stroke-width="2"/>
      <line x1="50" y1="396" x2="106" y2="396" stroke="#15803d" stroke-width="2"/>
      <line x1="78" y1="430" x2="54" y2="466" stroke="#15803d" stroke-width="2"/>
      <line x1="78" y1="430" x2="102" y2="466" stroke="#15803d" stroke-width="2"/>
      <text x="78" y="490" text-anchor="middle" class="hdr">商家 (MERCHANT)</text>

      <!-- Right Top Actor: Admin -->
      <circle cx="982" cy="140" r="18" fill="#fff8eb" stroke="#b45309" stroke-width="2"/>
      <line x1="982" y1="158" x2="982" y2="210" stroke="#b45309" stroke-width="2"/>
      <line x1="954" y1="176" x2="1010" y2="176" stroke="#b45309" stroke-width="2"/>
      <line x1="982" y1="210" x2="958" y2="246" stroke="#b45309" stroke-width="2"/>
      <line x1="982" y1="210" x2="1006" y2="246" stroke="#b45309" stroke-width="2"/>
      <text x="982" y="270" text-anchor="middle" class="hdr">管理员 (ADMIN)</text>

      <!-- Right Bottom Actor: Scheduler/Monitor -->
      <circle cx="982" cy="360" r="18" fill="#f5f3ff" stroke="#6d28d9" stroke-width="2"/>
      <line x1="982" y1="378" x2="982" y2="430" stroke="#6d28d9" stroke-width="2"/>
      <line x1="954" y1="396" x2="1010" y2="396" stroke="#6d28d9" stroke-width="2"/>
      <line x1="982" y1="430" x2="958" y2="466" stroke="#6d28d9" stroke-width="2"/>
      <line x1="982" y1="430" x2="1006" y2="466" stroke="#6d28d9" stroke-width="2"/>
      <text x="982" y="490" text-anchor="middle" class="hdr">调度与监控引擎</text>

      <!-- Use case ovals -->
      <g>
        <ellipse cx="305" cy="90" rx="92" ry="22" class="box"/><text x="305" y="95" text-anchor="middle" class="txt">钱包充值(含返利)与提现</text>
        <ellipse cx="305" cy="144" rx="92" ry="22" class="box"/><text x="305" y="149" text-anchor="middle" class="txt">订单钱包支付与透支借款</text>
        <ellipse cx="305" cy="198" rx="92" ry="22" class="box"/><text x="305" y="203" text-anchor="middle" class="txt">查询流水、借款与还款</text>
        <ellipse cx="305" cy="252" rx="92" ry="22" class="box"/><text x="305" y="257" text-anchor="middle" class="txt">积分抵扣下单与每日签到</text>
        <ellipse cx="305" cy="306" rx="92" ry="22" class="box"/><text x="305" y="311" text-anchor="middle" class="txt">积分商城商品兑换(幂等)</text>
        <ellipse cx="305" cy="360" rx="92" ry="22" class="box-soft"/><text x="305" y="365" text-anchor="middle" class="txt">会员购买续费/月度抽奖</text>
        <ellipse cx="305" cy="414" rx="92" ry="22" class="box-soft"/><text x="305" y="419" text-anchor="middle" class="txt">生日设定与促销活动直购</text>
        <ellipse cx="305" cy="468" rx="92" ry="22" class="box-green"/><text x="305" y="473" text-anchor="middle" class="txt">商家冻结收款与余额提现</text>

        <ellipse cx="735" cy="90" rx="108" ry="22" class="box-amber"/><text x="735" y="95" text-anchor="middle" class="txt">配置钱包返利/手续费/息率</text>
        <ellipse cx="735" cy="144" rx="108" ry="22" class="box-amber"/><text x="735" y="149" text-anchor="middle" class="txt">积分规则与商城商品 CRUD</text>
        <ellipse cx="735" cy="198" rx="108" ry="22" class="box-amber"/><text x="735" y="203" text-anchor="middle" class="txt">会员权益/万分比奖池/促销配置</text>
        <ellipse cx="735" cy="252" rx="108" ry="22" class="box-amber"/><text x="735" y="257" text-anchor="middle" class="txt">到期预警模板与邮件策略配置</text>
        <ellipse cx="735" cy="306" rx="108" ry="22" class="box-amber"/><text x="735" y="311" text-anchor="middle" class="txt">查看API监控与人工重试失败事件</text>
        <ellipse cx="735" cy="360" rx="108" ry="22" class="box-purple"/><text x="735" y="365" text-anchor="middle" class="txt">过期积分清理与去重到期提醒</text>
        <ellipse cx="735" cy="414" rx="108" ry="22" class="box-purple"/><text x="735" y="419" text-anchor="middle" class="txt">Outbox/MQ异步积分消费与降级</text>
        <ellipse cx="735" cy="468" rx="108" ry="22" class="box-purple"/><text x="735" y="473" text-anchor="middle" class="txt">API TPS/错误率/延迟告警与/apistat</text>
      </g>

      <!-- Associations -->
      <line x1="108" y1="175" x2="213" y2="90" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="180" x2="213" y2="144" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="185" x2="213" y2="198" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="190" x2="213" y2="252" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="195" x2="213" y2="306" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="200" x2="213" y2="360" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="205" x2="213" y2="414" stroke="#3b6e8c" stroke-width="1.3"/>
      <line x1="108" y1="405" x2="213" y2="468" stroke="#15803d" stroke-width="1.4"/>

      <line x1="950" y1="175" x2="843" y2="90" stroke="#b45309" stroke-width="1.3"/>
      <line x1="950" y1="180" x2="843" y2="144" stroke="#b45309" stroke-width="1.3"/>
      <line x1="950" y1="185" x2="843" y2="198" stroke="#b45309" stroke-width="1.3"/>
      <line x1="950" y1="190" x2="843" y2="252" stroke="#b45309" stroke-width="1.3"/>
      <line x1="950" y1="195" x2="843" y2="306" stroke="#b45309" stroke-width="1.3"/>
      <line x1="950" y1="395" x2="843" y2="360" stroke="#6d28d9" stroke-width="1.3"/>
      <line x1="950" y1="405" x2="843" y2="414" stroke="#6d28d9" stroke-width="1.3"/>
      <line x1="950" y1="415" x2="843" y2="468" stroke="#6d28d9" stroke-width="1.3"/>

      <!-- Middle include relationships -->
      <rect x="444" y="136" width="142" height="58" class="box"/>
      <text x="515" y="160" text-anchor="middle" class="hdr">关键横向联动</text>
      <text x="515" y="180" text-anchor="middle" class="muted">幂等 requestKey 校验</text>
      <rect x="444" y="252" width="142" height="58" class="box"/>
      <text x="515" y="276" text-anchor="middle" class="hdr">并发隔离机制</text>
      <text x="515" y="296" text-anchor="middle" class="muted">资产锁前置 + 升序行锁</text>
      <path d="M 397 144 L 444 160" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 397 306 L 444 282" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 627 144 L 586 160" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 627 306 L 586 282" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-refactoring-patterns.png',
    title: '代码重构、面向对象设计原则与设计模式演进图',
    subtitle: '以单一职责、开闭原则、依赖倒置、合成复用与迪米特法则指导旧模块拆解与新架构落地',
    svg: `<svg viewBox="0 0 1060 470">${defs}
      <!-- Top row: Legacy vs Refactored -->
      <rect x="20" y="18" width="320" height="190" class="box-amber"/>
      <text x="180" y="42" text-anchor="middle" class="hdr">重构前痛点（饿了么 1.0 基线）</text>
      <text x="36" y="70" class="txt">• OrderServiceImpl 职责过载：下单、计价、</text>
      <text x="48" y="88" class="txt">状态流转、资金结算耦合于单一类</text>
      <text x="36" y="114" class="txt">• 贫血模型：余额/积分仅存 user_asset 字段，</text>
      <text x="48" y="132" class="txt">无冻结、流水原子性与防羊毛不变量</text>
      <text x="36" y="158" class="txt">• 跨端信任边界缺失：部分旧接口可直传</text>
      <text x="48" y="176" class="txt">userId 或越级修改订单状态码</text>
      <text x="36" y="196" class="txt">• 事务与 WebSocket 推送耦合，未提交即广播</text>

      <rect x="380" y="18" width="660" height="190" class="box-soft"/>
      <text x="710" y="42" text-anchor="middle" class="hdr">重构后高内聚结构（SOLID &amp; 设计模式重构）</text>
      <rect x="398" y="58" width="196" height="62" class="box"/><text x="496" y="80" text-anchor="middle" class="hdr">订单子域正交拆分 (SRP)</text><text x="496" y="102" text-anchor="middle" class="muted">Submission/Pricing/Settlement/State</text>
      <rect x="612" y="58" width="196" height="62" class="box"/><text x="710" y="80" text-anchor="middle" class="hdr">兼容适配封装 (Adapter)</text><text x="710" y="102" text-anchor="middle" class="muted">AssetServiceImpl 适配旧 /assets 接口</text>
      <rect x="826" y="58" width="196" height="62" class="box"/><text x="924" y="80" text-anchor="middle" class="hdr">可信边界收口 (LSP/LoD)</text><text x="924" y="102" text-anchor="middle" class="muted">CurrentUserService + AccountWriteLock</text>
      <rect x="398" y="134" width="302" height="60" class="box-green"/><text x="549" y="158" text-anchor="middle" class="hdr">事务同步投递 (NotificationDispatcher)</text><text x="549" y="178" text-anchor="middle" class="muted">afterCommit 触发 NotificationTransport</text>
      <rect x="720" y="134" width="302" height="60" class="box-dark"/><text x="871" y="158" text-anchor="middle" class="hdr-w">DDD 充血领域模型 (VirtualWallet)</text><text x="871" y="178" text-anchor="middle" font-size="11.5" fill="#e0f2fe">业务规则与 verify() 不变量内聚领域对象</text>

      <path d="M 340 112 L 380 112" class="arrow" marker-end="url(#arr)"/>

      <!-- Bottom row: 6 Design Patterns Matrix -->
      <rect x="20" y="232" width="1020" height="222" class="box"/>
      <text x="36" y="256" class="hdr">六大核心设计模式与面向对象原则落地矩阵</text>

      <rect x="36" y="272" width="318" height="76" class="box-soft"/>
      <text x="50" y="294" class="hdr">1. 适配器模式 (Adapter)</text>
      <text x="50" y="314" class="txt">MapAdapter / SpeechAdapter / ImageAdapter</text>
      <text x="50" y="332" class="muted">屏蔽高德/DashScope/Mock实现差异 (DIP)</text>

      <rect x="371" y="272" width="318" height="76" class="box-soft"/>
      <text x="385" y="294" class="hdr">2. 策略模式 + SPI (Strategy/OCP)</text>
      <text x="385" y="314" class="txt">AlertCondition &amp; AlertChannel 自动装配</text>
      <text x="385" y="332" class="muted">新增指标/邮件/Webhook通道零改动调度器</text>

      <rect x="706" y="272" width="318" height="76" class="box-soft"/>
      <text x="720" y="294" class="hdr">3. 充血模型 + 值对象 (DDD)</text>
      <text x="720" y="314" class="txt">VirtualWallet + WalletPolicy / PointsRule</text>
      <text x="720" y="332" class="muted">资金计算与状态校验脱离贫血 Service</text>

      <rect x="36" y="362" width="318" height="76" class="box-soft"/>
      <text x="50" y="384" class="hdr">4. 发件箱 + 断路器 (Outbox/Circuit)</text>
      <text x="50" y="404" class="txt">points_event + PointsMessageBridge</text>
      <text x="50" y="422" class="muted">MQ断连30s熔断降级DB，AiCircuitBreaker同源</text>

      <rect x="371" y="362" width="318" height="76" class="box-soft"/>
      <text x="385" y="384" class="hdr">5. 门面/组合模式 (Facade/Composite)</text>
      <text x="385" y="404" class="txt">OrderSettlementService &amp; BusinessPresentation</text>
      <text x="385" y="422" class="muted">聚合锁序、积分、钱包、事件与定价策略</text>

      <rect x="706" y="362" width="318" height="76" class="box-soft"/>
      <text x="720" y="384" class="hdr">6. 状态与模板校验 (State/Policy)</text>
      <text x="720" y="404" class="txt">OrderStateTransitionService &amp; LoginRolePolicy</text>
      <text x="720" y="422" class="muted">禁止跨状态跃迁与跨端登录越权</text>
    </svg>`
  },
  {
    name: 'diag-er-schema.png',
    title: '平台演进新增数据库 19 张核心表 E-R 关系图',
    subtitle: '由 007_platform_evolution.sql（11表）与 008_optional_features.sql（8表）增量创建，保留原业务表零破坏兼容',
    svg: `<svg viewBox="0 0 1060 568">${defs}
      <!-- Anchor users & orders -->
      <rect x="370" y="14" width="320" height="58" class="box-dark"/>
      <text x="530" y="38" text-anchor="middle" class="hdr-w">users / business / orders（既有核心表）</text>
      <text x="530" y="58" text-anchor="middle" font-size="11" fill="#bae6fd">user_id / business_id / order_id 外键锚点</text>

      <!-- Group 1: Wallet Domain -->
      <rect x="16" y="102" width="326" height="252" class="box-soft"/>
      <text x="30" y="124" class="hdr">虚拟钱包与信贷子域（3表）</text>
      <rect x="28" y="136" width="302" height="62" class="box"/>
      <text x="40" y="156" class="hdr">virtual_wallet</text>
      <text x="40" y="174" font-family="monospace" font-size="10" fill="#0f4c6e">PK id | UK(owner_type, owner_id)</text>
      <text x="40" y="190" class="muted">balance, frozen, bonus, debt, interest(8), debt_since</text>

      <rect x="28" y="208" width="302" height="62" class="box"/>
      <text x="40" y="228" class="hdr">wallet_transaction</text>
      <text x="40" y="246" font-family="monospace" font-size="10" fill="#0f4c6e">PK id | UK business_key | FK from/to_wallet_id</text>
      <text x="40" y="262" class="muted">type, amount, fee, bonus, borrowed, order_id, status</text>

      <rect x="28" y="280" width="302" height="60" class="box"/>
      <text x="40" y="300" class="hdr">wallet_loan（008）</text>
      <text x="40" y="318" font-family="monospace" font-size="10" fill="#0f4c6e">PK id | UK payment_key | FK wallet_id</text>
      <text x="40" y="334" class="muted">principal, outstanding, borrowed_on, due_date, status</text>

      <!-- Group 2: Points Domain -->
      <rect x="356" y="102" width="348" height="448" class="box-green"/>
      <text x="370" y="124" class="hdr">积分账务、批次、商城与异步事件域（8表）</text>
      <rect x="368" y="136" width="324" height="48" class="box"/>
      <text x="380" y="156" class="hdr">points_account</text><text x="380" y="174" font-family="monospace" font-size="10" fill="#0f4c6e">PK/FK user_id -&gt; users(id)</text>

      <rect x="368" y="192" width="324" height="54" class="box"/>
      <text x="380" y="212" class="hdr">points_batch（效期批次）</text>
      <text x="380" y="230" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK id | UK reference_key | IDX(uid,expires,id)</text>

      <rect x="368" y="254" width="324" height="50" class="box"/>
      <text x="380" y="274" class="hdr">points_allocation（消费批次分配）</text>
      <text x="380" y="292" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK(user_id, reference_key, batch_id) | FK batch_id</text>

      <rect x="368" y="312" width="324" height="50" class="box"/>
      <text x="380" y="332" class="hdr">points_operation（积分账本流水）</text>
      <text x="380" y="350" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK id | UK(uid,kind,ref_key) | points_delta</text>

      <rect x="368" y="370" width="324" height="50" class="box"/>
      <text x="380" y="390" class="hdr">points_event（事务发件箱 Outbox）</text>
      <text x="380" y="408" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK id | UK event_key | status, attempts, next_at</text>

      <rect x="368" y="428" width="156" height="50" class="box"/>
      <text x="378" y="448" class="hdr">points_rule</text>
      <text x="378" y="466" font-family="monospace" font-size="9.8" fill="#0f4c6e">source, priority, days</text>

      <rect x="536" y="428" width="156" height="50" class="box"/>
      <text x="546" y="448" class="hdr">points_product</text>
      <text x="546" y="466" font-family="monospace" font-size="9.8" fill="#0f4c6e">points_cost, stock</text>

      <rect x="368" y="486" width="324" height="50" class="box"/>
      <text x="380" y="505" class="hdr">points_redemption</text>
      <text x="380" y="523" font-family="monospace" font-size="9.8" fill="#0f4c6e">UK(user_id,request_key) | product_name, address</text>

      <!-- Group 3: Loyalty & Policy Domain -->
      <rect x="718" y="102" width="326" height="448" class="box-amber"/>
      <text x="732" y="124" class="hdr">会员、抽奖、促销与平台策略域（8表）</text>
      <rect x="730" y="136" width="302" height="50" class="box"/>
      <text x="742" y="156" class="hdr">loyalty_profile（008）</text>
      <text x="742" y="174" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK/FK user_id | membership_level, birthday</text>

      <rect x="730" y="194" width="302" height="48" class="box"/>
      <text x="742" y="214" class="hdr">membership_purchase（008）</text>
      <text x="742" y="232" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK(user_id,request_key) | level, amount, expires</text>

      <rect x="730" y="250" width="302" height="48" class="box"/>
      <text x="742" y="270" class="hdr">loyalty_reward_claim（008）</text>
      <text x="742" y="288" font-family="monospace" font-size="9.5" fill="#0f4c6e">PK(user_id,source,reference_key) // 首赞/生日防重</text>

      <rect x="730" y="306" width="302" height="48" class="box"/>
      <text x="742" y="326" class="hdr">points_frozen_reward（008）</text>
      <text x="742" y="344" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK id | UK reference_key | expires_at</text>

      <rect x="730" y="362" width="302" height="46" class="box"/>
      <text x="742" y="382" class="hdr">points_expiry_notice（008）</text>
      <text x="742" y="398" font-family="monospace" font-size="9.8" fill="#0f4c6e">PK(user_id,batch_id) // 每批次仅提醒一次</text>

      <rect x="730" y="416" width="302" height="50" class="box"/>
      <text x="742" y="436" class="hdr">points_lottery_draw（008）</text>
      <text x="742" y="454" font-family="monospace" font-size="9.5" fill="#0f4c6e">UK(user_id,request_key) | IDX(user_id,month)</text>

      <rect x="730" y="474" width="302" height="62" class="box"/>
      <text x="742" y="494" class="hdr">points_promotion（008）</text>
      <text x="742" y="512" font-family="monospace" font-size="9.5" fill="#0f4c6e">min_level, min/max_amount, food_ids, multiplier</text>
      <text x="742" y="528" class="muted">priority, starts_at, ends_at, enabled</text>

      <rect x="16" y="376" width="326" height="174" class="box"/>
      <text x="30" y="400" class="hdr">platform_policy（全局可配置策略中心）</text>
      <line x1="16" y1="410" x2="342" y2="410" stroke="#0e7490"/>
      <text x="30" y="430" font-family="monospace" font-size="10" fill="#0f4c6e">PK policy_key | policy_value (JSON)</text>
      <text x="30" y="452" class="txt">• wallet: 充值门槛/返利/手续费/免息/日息</text>
      <text x="30" y="472" class="txt">• points: 抵扣汇率/每单比例上限</text>
      <text x="30" y="492" class="txt">• loyalty: 四级会员权益与万分比奖池</text>
      <text x="30" y="512" class="txt">• expiry_warning / monitoring / alert_email</text>
      <text x="30" y="534" class="muted">含 evolution_initialized / optional_initialized</text>

      <!-- Connections from users -->
      <path d="M 370 43 L 179 43 L 179 136" class="arrow" marker-end="url(#arr)"/>
      <path d="M 530 72 L 530 136" class="arrow" marker-end="url(#arr)"/>
      <path d="M 690 43 L 881 43 L 881 136" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },
  {
    name: 'diag-outbox-sequence.png',
    title: 'DB Outbox + RabbitMQ 异步积分与 Redis Cache-Aside 容错时序图',
    subtitle: '保障“业务提交必不丢事件、MQ宕机自动降级数据库轮询、Redis宕机自动回源并自愈、恢复后严格幂等不重复发奖”',
    svg: `<svg viewBox="0 0 1060 540">${defs}
      <!-- Lifelines -->
      <rect x="24" y="18" width="144" height="38" class="box-dark"/><text x="96" y="42" text-anchor="middle" class="hdr-w">业务事务服务</text>
      <rect x="204" y="18" width="150" height="38" class="box"/><text x="279" y="42" text-anchor="middle" class="hdr">MySQL (Outbox)</text>
      <rect x="390" y="18" width="160" height="38" class="box-amber"/><text x="470" y="42" text-anchor="middle" class="hdr">PointsMessageBridge</text>
      <rect x="586" y="18" width="144" height="38" class="box-green"/><text x="658" y="42" text-anchor="middle" class="hdr">RabbitMQ Broker</text>
      <rect x="766" y="18" width="130" height="38" class="box"/><text x="831" y="42" text-anchor="middle" class="hdr">PointsService</text>
      <rect x="920" y="18" width="116" height="38" class="box-purple"/><text x="978" y="42" text-anchor="middle" class="hdr">Redis Cache</text>

      <line x1="96" y1="56" x2="96" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>
      <line x1="279" y1="56" x2="279" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>
      <line x1="470" y1="56" x2="470" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>
      <line x1="658" y1="56" x2="658" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>
      <line x1="831" y1="56" x2="831" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>
      <line x1="978" y1="56" x2="978" y2="516" stroke="#94a3b8" stroke-dasharray="4,4"/>

      <!-- Phase 1: Normal flow -->
      <rect x="14" y="70" width="1028" height="226" fill="none" stroke="#0e7490" stroke-width="1.3" rx="8"/>
      <rect x="14" y="70" width="210" height="22" fill="#0e7490" rx="4"/><text x="24" y="85" font-size="11.5" font-weight="700" fill="#fff">正常链路：异步解耦 + 提交后失效</text>

      <path d="M 96 112 L 279 112" class="arrow" marker-end="url(#arr)"/><text x="187" y="106" text-anchor="middle" class="txt">1. 业务写 + enqueue(PENDING)</text>
      <path d="M 96 144 L 470 144" class="arrow" marker-end="url(#arr)"/><text x="283" y="138" text-anchor="middle" class="txt">2. afterCommit 触发 publish(eventId)</text>
      <path d="M 470 174 L 658 174" class="arrow" marker-end="url(#arr)"/><text x="564" y="168" text-anchor="middle" class="txt">3. 持久化发送 + waitForConfirms</text>
      <path d="M 658 204 L 470 204" class="arrow-dash" marker-end="url(#arr-dash)"/><text x="564" y="198" text-anchor="middle" class="txt">4. @RabbitListener 消费推送</text>
      <path d="M 470 232 L 831 232" class="arrow" marker-end="url(#arr)"/><text x="650" y="226" text-anchor="middle" class="txt">5. 锁 event &amp; 核验订单非CANCELLED → 发放积分</text>
      <path d="M 831 262 L 978 262" class="arrow" marker-end="url(#arr)"/><text x="904" y="256" text-anchor="middle" class="txt">6. 提交后版本号失效缓存</text>
      <path d="M 831 284 L 279 284" class="arrow-dash" marker-end="url(#arr-dash)"/><text x="555" y="278" text-anchor="middle" class="muted">7. events.done(id) 标记完成</text>

      <!-- Phase 2: Fault fallback -->
      <rect x="14" y="310" width="1028" height="196" fill="#fffaf4" stroke="#c2410c" stroke-width="1.3" rx="8"/>
      <rect x="14" y="310" width="256" height="22" fill="#c2410c" rx="4"/><text x="24" y="325" font-size="11.5" font-weight="700" fill="#fff">容错链路：MQ / Redis 故障自动降级与幂等</text>

      <path d="M 470 356 L 658 356" class="arrow-warn" marker-end="url(#arr-warn)"/><text x="564" y="350" text-anchor="middle" class="txt">A1. Broker异常 → retryAfter = +30s 熔断</text>
      <path d="M 470 390 L 279 390" class="arrow-warn" marker-end="url(#arr-warn)"/><text x="374" y="384" text-anchor="middle" class="txt">A2. PointsScheduler 兜底扫描 PENDING 事件直接处理</text>
      <path d="M 658 424 L 831 424" class="arrow" marker-end="url(#arr)"/><text x="744" y="418" text-anchor="middle" class="txt">A3. MQ恢复重连/重放消息 → 查状态非PENDING或UK拦截防重</text>
      <path d="M 831 460 L 978 460" class="arrow-warn" marker-end="url(#arr-warn)"/><text x="904" y="454" text-anchor="middle" class="txt">B1. Redis宕机捕获异常 → 回源DB</text>
      <path d="M 978 492 L 279 492" class="arrow-dash" marker-end="url(#arr-dash)"/><text x="628" y="486" text-anchor="middle" class="muted">B2. Redis恢复后首次查询按当前DB余额重建版本化缓存</text>
    </svg>`
  },
  {
    name: 'diag-monitoring-pipeline.png',
    title: 'API 监控采样、可扩展告警与独立 SimpleHttpServer 架构图',
    subtitle: '以 60 秒完整秒滑动窗口采样，通过 AlertCondition 与 AlertChannel SPI 支持规则与通知方式零修改扩展',
    svg: `<svg viewBox="0 0 1060 440">${defs}
      <rect x="20" y="32" width="160" height="90" class="box"/>
      <text x="100" y="64" text-anchor="middle" class="hdr">HTTP 请求流量</text>
      <text x="100" y="88" text-anchor="middle" class="txt">/api/** 业务调用</text>
      <text x="100" y="106" text-anchor="middle" class="muted">含未匹配路由探测</text>

      <rect x="216" y="20" width="214" height="114" class="box-soft"/>
      <text x="323" y="44" text-anchor="middle" class="hdr">ApiMetricsFilter</text>
      <text x="230" y="66" class="txt">• 提取 HandlerMapping 路由模板</text>
      <text x="230" y="85" class="txt">• 未知路径聚合为 /api/UNMATCHED</text>
      <text x="230" y="104" class="txt">• 记录耗时(ns)与 HTTP 状态≥400</text>
      <text x="230" y="123" class="muted">不记录 Query/Body/Token</text>

      <rect x="466" y="20" width="254" height="114" class="box-dark"/>
      <text x="593" y="44" text-anchor="middle" class="hdr-w">ApiMetrics（滑动窗口引擎）</text>
      <text x="480" y="68" font-size="11.5" fill="#e0f2fe">• ConcurrentSkipListMap&lt;Long, Bucket&gt;</text>
      <text x="480" y="88" font-size="11.5" fill="#e0f2fe">• 严格保留完整60个历史秒 (second-60)</text>
      <text x="480" y="108" font-size="11.5" fill="#e0f2fe">• 计算上一完整秒 TPS / 峰值 / 平均延迟</text>
      <text x="480" y="126" font-size="11.5" fill="#bae6fd">• 60点趋势序列用于实时可视化</text>

      <rect x="756" y="20" width="284" height="114" class="box-amber"/>
      <text x="898" y="44" text-anchor="middle" class="hdr">SimpleHttpServer (:8888)</text>
      <text x="770" y="66" class="code">GET /apistat → apistat.html</text>
      <text x="770" y="86" class="code">GET /apistat/data → JSON</text>
      <text x="770" y="106" class="txt">• 内嵌 JDK HttpServer + 2线程守护池</text>
      <text x="770" y="124" class="muted">零侵入主业务线程池，实时秒级轮询</text>

      <!-- MonitoringService -->
      <rect x="216" y="176" width="824" height="244" class="box"/>
      <text x="236" y="202" class="hdr">MonitoringService（@Scheduled 每秒评估 + 规则持久化 + 冷却防抖）</text>
      <text x="236" y="224" class="txt">从 platform_policy("monitoring") 加载规则（默认 * · TPS &gt; 100 · cooldown 60s），并发 CAS 更新 lastSent，进程内存保留最近 200 条告警</text>

      <!-- Conditions SPI -->
      <rect x="236" y="244" width="376" height="156" class="box-soft"/>
      <text x="424" y="268" text-anchor="middle" class="hdr">&lt;&lt;interface&gt;&gt; AlertCondition（条件扩展口）</text>
      <rect x="254" y="282" width="164" height="44" class="box"/><text x="336" y="309" text-anchor="middle" class="code">TPS (上秒吞吐)</text>
      <rect x="430" y="282" width="164" height="44" class="box"/><text x="512" y="309" text-anchor="middle" class="code">ERROR_RATE (错误率)</text>
      <rect x="254" y="338" width="164" height="44" class="box"/><text x="336" y="365" text-anchor="middle" class="code">LATENCY_MS (延迟)</text>
      <rect x="430" y="338" width="164" height="44" class="box-green"/><text x="512" y="365" text-anchor="middle" class="txt">+ 注册 Bean 即可扩展</text>

      <!-- Channels SPI -->
      <rect x="640" y="244" width="380" height="156" class="box-amber"/>
      <text x="830" y="268" text-anchor="middle" class="hdr">&lt;&lt;interface&gt;&gt; AlertChannel（通道扩展口）</text>
      <rect x="658" y="282" width="166" height="44" class="box"/><text x="741" y="309" text-anchor="middle" class="txt">SLF4J 警告日志通道</text>
      <rect x="836" y="282" width="166" height="44" class="box"/><text x="919" y="309" text-anchor="middle" class="txt">SiteAlertChannel(站内信)</text>
      <rect x="658" y="338" width="166" height="44" class="box"/><text x="741" y="365" text-anchor="middle" class="txt">EmailAlertChannel(SMTP)</text>
      <rect x="836" y="338" width="166" height="44" class="box-green"/><text x="919" y="365" text-anchor="middle" class="txt">+ 异常隔离，互不阻断</text>

      <path d="M 180 77 L 216 77" class="arrow" marker-end="url(#arr)"/>
      <path d="M 430 77 L 466 77" class="arrow" marker-end="url(#arr)"/>
      <path d="M 720 77 L 756 77" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 593 134 L 593 176" class="arrow" marker-end="url(#arr)"/>
      <path d="M 898 176 L 898 134" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },
  {
    name: 'diag-test-summary.png',
    title: '全层次自动化测试、真实中间件联调与容错验收总览',
    subtitle: '基于真实代码与原生 MySQL 8.0.46 / Redis 6.0.16 / RabbitMQ 4.1.8 / Chrome Playwright / SMTP 实测数据',
    svg: `<svg viewBox="0 0 1060 440">${defs}
      <!-- Top KPI tiles -->
      <rect x="20" y="18" width="240" height="92" class="box-dark"/>
      <text x="40" y="46" font-size="13" fill="#bae6fd">后端常规回归测试</text>
      <text x="40" y="84" font-size="30" font-weight="700" fill="#ffffff">394 / 394</text>
      <text x="186" y="84" font-size="11.5" fill="#e0f2fe">通过(0失败)</text>

      <rect x="280" y="18" width="240" height="92" class="box-soft"/>
      <text x="300" y="46" class="hdr">真实中间件联调回归</text>
      <text x="300" y="84" font-size="30" font-weight="700" fill="#0b4f75">79 / 79</text>
      <text x="408" y="84" font-size="10.5" fill="#5c7588">MySQL/Redis/MQ</text>

      <rect x="540" y="18" width="240" height="92" class="box-green"/>
      <text x="560" y="46" class="hdr">前端单元测试与构建</text>
      <text x="560" y="84" font-size="30" font-weight="700" fill="#15803d">243 / 243</text>
      <text x="698" y="84" font-size="10.5" fill="#5c7588">Node test全绿</text>

      <rect x="800" y="18" width="240" height="92" class="box-amber"/>
      <text x="820" y="46" class="hdr">架构·端到端·容错验收</text>
      <text x="820" y="84" font-size="30" font-weight="700" fill="#b45309">18+11+7</text>
      <text x="960" y="84" font-size="11" fill="#5c7588">全部通过</text>

      <!-- Horizontal Bar Chart -->
      <rect x="20" y="132" width="1020" height="288" class="box"/>
      <text x="40" y="160" class="hdr">各测试层级用例数量与通过率对比（均为 100% 通过）</text>

      <!-- Row 1 -->
      <text x="40" y="198" class="txt">后端默认回归（JUnit 5 + H2 + MockMvc，含演进/监控/钱包/安全）</text>
      <rect x="460" y="182" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="182" width="500" height="22" rx="4" fill="#0d6efd"/>
      <text x="970" y="198" class="hdr">394 项</text>

      <!-- Row 2 -->
      <text x="40" y="238" class="txt">前端单元测试（Node test：接口契约/认证/积分抵扣/支付/忠诚度视图）</text>
      <rect x="460" y="222" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="222" width="308" height="22" rx="4" fill="#087e9b"/>
      <text x="780" y="238" class="hdr">243 项</text>

      <!-- Row 3 -->
      <text x="40" y="278" class="txt">真实服务全链路（MySQL 8.0.46 + Redis 6.0.16 + RabbitMQ 4.1.8）</text>
      <rect x="460" y="262" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="262" width="110" height="22" rx="4" fill="#15803d"/>
      <text x="582" y="278" class="hdr">79 项</text>

      <!-- Row 4 -->
      <text x="40" y="318" class="txt">架构安全边界自动化检查（check-architecture.sh 18条规则）</text>
      <rect x="460" y="302" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="302" width="42" height="22" rx="4" fill="#0f766e"/>
      <text x="514" y="318" class="hdr">18 项</text>

      <!-- Row 5 -->
      <text x="40" y="358" class="txt">Playwright 真实浏览器端到端验收（四角色/支付/履约/取消/邮件/监控）</text>
      <rect x="460" y="342" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="342" width="28" height="22" rx="4" fill="#d97706"/>
      <text x="500" y="358" class="hdr">11 项</text>

      <!-- Row 6 -->
      <text x="40" y="398" class="txt">中间件故障注入与恢复（Redis/RabbitMQ停机重启 + 应用重启防重放）</text>
      <rect x="460" y="382" width="500" height="22" rx="4" fill="#e6f1f7"/>
      <rect x="460" y="382" width="20" height="22" rx="4" fill="#6d28d9"/>
      <text x="492" y="398" class="hdr">7 项</text>
    </svg>`
  }
];

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1120, height: 800 }, deviceScaleFactor: 2 });
    for (const d of diagrams) {
      const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${baseCss}</style></head><body><div class="card"><div class="title">${d.title}</div><div class="subtitle">${d.subtitle}</div>${d.svg}</div></body></html>`;
      await page.setContent(html, { waitUntil: 'load' });
      const box = await page.locator('.card').boundingBox();
      await page.locator('.card').screenshot({ path: path.join(outDir, d.name) });
      console.log('Rendered', d.name, Math.round(box.width) + 'x' + Math.round(box.height));
    }
  } finally {
    await browser.close();
  }
})();
