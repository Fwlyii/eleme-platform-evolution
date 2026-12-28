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
  .box-red { fill: #fef2f2; stroke: #dc2626; stroke-width: 1.6; rx: 8; }
  .hdr { font-size: 13.5px; font-weight: 700; fill: #0c4a6e; }
  .hdr-w { font-size: 13.5px; font-weight: 700; fill: #ffffff; }
  .txt { font-size: 11.8px; fill: #254154; }
  .muted { font-size: 11px; fill: #5c7588; }
  .code { font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 11px; fill: #0f4c6e; }
  .arrow { stroke: #1e6b8a; stroke-width: 1.7; fill: none; }
  .arrow-dash { stroke: #4b6b82; stroke-width: 1.5; stroke-dasharray: 5,4; fill: none; }
  .arrow-warn { stroke: #c2410c; stroke-width: 1.6; stroke-dasharray: 4,3; fill: none; }
  .term {
    background: #0f172a;
    color: #e2e8f0;
    border-radius: 10px;
    padding: 16px 18px;
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    line-height: 1.52;
    white-space: pre-wrap;
    word-break: break-all;
    border: 1px solid #334155;
  }
  .ok { color: #4ade80; font-weight: 700; }
  .hl { color: #38bdf8; font-weight: 700; }
  .warn { color: #fbbf24; font-weight: 700; }
  .mail-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    overflow: hidden;
  }
  .mail-hdr {
    background: #eef6fb;
    padding: 12px 16px;
    border-bottom: 1px solid #cbd5e1;
    font-size: 12.5px;
    line-height: 1.65;
  }
  .mail-body {
    padding: 16px;
    font-size: 13px;
    line-height: 1.7;
    color: #1e293b;
  }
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
  </defs>
`;

const actor = (x, y, label) => `
  <g transform="translate(${x},${y})">
    <circle cx="24" cy="14" r="11" fill="#eef7fb" stroke="#0d5c82" stroke-width="1.8"/>
    <line x1="24" y1="25" x2="24" y2="52" stroke="#0d5c82" stroke-width="1.8"/>
    <line x1="6" y1="35" x2="42" y2="35" stroke="#0d5c82" stroke-width="1.8"/>
    <line x1="24" y1="52" x2="9" y2="72" stroke="#0d5c82" stroke-width="1.8"/>
    <line x1="24" y1="52" x2="39" y2="72" stroke="#0d5c82" stroke-width="1.8"/>
    <text x="24" y="90" text-anchor="middle" class="hdr">${label}</text>
  </g>
`;

const uc = (cx, cy, rx, ry, txt, cls = 'fill="#ffffff" stroke="#0e7490" stroke-width="1.5"') => `
  <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" ${cls}/>
  <text x="${cx}" y="${cy + 4}" text-anchor="middle" class="txt">${txt}</text>
`;

const diagrams = [
  // 1. Wallet Usecase
  {
    name: 'diag-wallet-usecase.png',
    title: '虚拟钱包子系统 UML 用例图',
    subtitle: '围绕顾客、商家、管理员与计息规则四类参与者构建充值返利、提现回收、冻结解冻与透支还款闭环',
    svg: `<svg viewBox="0 0 1060 440">${defs}
      <rect x="200" y="18" width="660" height="404" rx="14" fill="#f8fcff" stroke="#7cb8d6" stroke-width="1.6"/>
      <text x="530" y="42" text-anchor="middle" class="hdr">&lt;&lt;Subsystem&gt;&gt; Virtual Wallet 虚拟钱包边界</text>
      ${actor(52, 76, '顾客 (USER)')}
      ${actor(52, 265, '商家 (BUSINESS)')}
      ${actor(956, 76, '管理员 (ADMIN)')}
      ${actor(956, 265, '订单结算门面')}

      ${uc(370, 92, 118, 22, '模拟充值与阶梯返利')}
      ${uc(370, 148, 118, 22, '提现扣费与奖励回收')}
      ${uc(370, 204, 118, 22, '余额/透支与流水查询')}
      ${uc(370, 260, 118, 22, '会员透支还款 (先息后本)')}
      ${uc(670, 112, 128, 22, '配置充值门槛/返利/费率')}
      ${uc(670, 174, 128, 22, '配置免息期与逾期日利率')}
      ${uc(670, 248, 128, 22, '订单双钱包原子支付冻结')}
      ${uc(670, 308, 128, 22, '确认收货释放商家冻款')}
      ${uc(670, 368, 128, 22, '取消订单退回本金/借款/奖励')}
      ${uc(370, 342, 118, 22, '店铺可提现余额/冻款查询')}
      ${uc(370, 394, 118, 22, '商家经营款提现')}

      <path d="M 102 115 L 252 92" class="arrow"/>
      <path d="M 102 120 L 252 148" class="arrow"/>
      <path d="M 102 125 L 252 204" class="arrow"/>
      <path d="M 102 132 L 252 260" class="arrow"/>
      <path d="M 102 315 L 252 342" class="arrow"/>
      <path d="M 102 325 L 252 394" class="arrow"/>
      <path d="M 950 112 L 798 112" class="arrow"/>
      <path d="M 950 124 L 798 174" class="arrow"/>
      <path d="M 950 300 L 798 248" class="arrow"/>
      <path d="M 950 308 L 798 308" class="arrow"/>
      <path d="M 950 318 L 798 368" class="arrow"/>
    </svg>`
  },

  // 2. Points & Loyalty Usecase
  {
    name: 'diag-points-usecase.png',
    title: '积分管理与忠诚度营销子系统 UML 用例图',
    subtitle: '积分赚取、批次 FIFO 抵扣、商城实物兑换与白银/黄金/钻石会员权益、月度抽奖及促销活动建模',
    svg: `<svg viewBox="0 0 1060 460">${defs}
      <rect x="195" y="16" width="670" height="428" rx="14" fill="#f8fcff" stroke="#7cb8d6" stroke-width="1.6"/>
      <text x="530" y="40" text-anchor="middle" class="hdr">&lt;&lt;Subsystem&gt;&gt; Points &amp; Loyalty 积分与会员营销边界</text>
      ${actor(48, 86, '顾客 (USER)')}
      ${actor(48, 286, '定时任务 / MQ')}
      ${actor(958, 175, '管理员 (ADMIN)')}

      ${uc(365, 84, 126, 21, '每日签到与查看积分批次')}
      ${uc(365, 136, 126, 21, '订单/评价异步赚取积分')}
      ${uc(365, 188, 126, 21, '结算 FIFO 抵扣与整百裁剪')}
      ${uc(365, 240, 126, 21, '积分商城兑换与地址校验')}
      ${uc(365, 292, 126, 21, '会员购买续费/生日奖励')}
      ${uc(365, 344, 126, 21, '月度概率抽奖与促销浏览')}
      ${uc(365, 398, 126, 21, '过期批次清理与预警提醒')}

      ${uc(685, 92, 134, 21, '维护积分全局抵扣与上限')}
      ${uc(685, 146, 134, 21, '积分规则 CRUD 与优先级配置')}
      ${uc(685, 200, 134, 21, '积分商城商品与库存管理')}
      ${uc(685, 254, 134, 21, 'Outbox 失败事件观测与重试')}
      ${uc(685, 308, 134, 21, '会员四级权益与抽奖奖池配置')}
      ${uc(685, 362, 134, 21, '多条件组合促销与预警配置')}

      <path d="M 98 122 L 239 84" class="arrow"/>
      <path d="M 98 126 L 239 136" class="arrow"/>
      <path d="M 98 130 L 239 188" class="arrow"/>
      <path d="M 98 135 L 239 240" class="arrow"/>
      <path d="M 98 140 L 239 292" class="arrow"/>
      <path d="M 98 145 L 239 344" class="arrow"/>
      <path d="M 98 320 L 239 136" class="arrow-dash"/>
      <path d="M 98 335 L 239 398" class="arrow-dash"/>
      <path d="M 952 210 L 819 92" class="arrow"/>
      <path d="M 952 214 L 819 146" class="arrow"/>
      <path d="M 952 218 L 819 200" class="arrow"/>
      <path d="M 952 222 L 819 254" class="arrow"/>
      <path d="M 952 226 L 819 308" class="arrow"/>
      <path d="M 952 230 L 819 362" class="arrow"/>
    </svg>`
  },

  // 3. Monitoring Usecase
  {
    name: 'diag-monitoring-usecase.png',
    title: 'API 运行监控告警与运维配置子系统 UML 用例图',
    subtitle: '无侵入采集全量 /api/ 请求，按 60 秒窗口聚合 TPS、延迟与错误率并向独立端口及多告警通道输出',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="200" y="18" width="660" height="324" rx="14" fill="#f8fcff" stroke="#7cb8d6" stroke-width="1.6"/>
      <text x="530" y="42" text-anchor="middle" class="hdr">&lt;&lt;Subsystem&gt;&gt; API Monitoring &amp; Alerting 监控告警边界</text>
      ${actor(52, 82, '四端客户端请求')}
      ${actor(52, 232, '运维管理员')}
      ${actor(956, 152, '告警接收通道')}

      ${uc(370, 96, 125, 22, 'Filter 自动采集延迟与状态码')}
      ${uc(370, 158, 125, 22, '按路由模板聚合 60s 指标')}
      ${uc(370, 224, 125, 22, '访问管理台实时监控面板')}
      ${uc(370, 286, 125, 22, '访问 127.0.0.1:8888/apistat')}

      ${uc(690, 96, 125, 22, '动态配置阈值与冷却时间')}
      ${uc(690, 158, 125, 22, '配置 SMTP 邮件与收件人')}
      ${uc(690, 224, 125, 22, '推送站内告警消息 (type=7)')}
      ${uc(690, 286, 125, 22, '发送告警邮件与输出日志')}

      <path d="M 102 120 L 245 96" class="arrow"/>
      <path d="M 370 118 L 370 136" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 102 268 L 245 224" class="arrow"/>
      <path d="M 102 276 L 245 286" class="arrow"/>
      <path d="M 102 260 L 565 96" class="arrow"/>
      <path d="M 102 264 L 565 158" class="arrow"/>
      <path d="M 815 224 L 950 185" class="arrow"/>
      <path d="M 815 286 L 950 198" class="arrow"/>
    </svg>`
  },

  // 4. Refactoring Before/After
  {
    name: 'diag-refactoring-before-after.png',
    title: '演进重构前后依赖结构与分层解耦对比图',
    subtitle: '将原胖服务 OrderServiceImpl 与前端散落接口拆分为清晰领域子包、唯一结算门面与契约化前端服务',
    svg: `<svg viewBox="0 0 1060 440">${defs}
      <!-- Left: Before -->
      <rect x="20" y="16" width="465" height="406" class="box-red"/>
      <text x="252" y="42" text-anchor="middle" class="hdr" fill="#991b1b">重构前（饿了么 1.0 基线痛点）</text>

      <rect x="44" y="64" width="417" height="84" class="box"/>
      <text x="60" y="88" class="hdr">前端散落直连与角色混杂</text>
      <text x="60" y="109" class="txt">• 多页面直接拼接 axios 路径或硬编码测试 userId</text>
      <text x="60" y="129" class="txt">• 订单魔法状态码散落组件，失败时回退伪造本地模拟数据</text>

      <rect x="44" y="168" width="417" height="126" class="box"/>
      <text x="60" y="192" class="hdr">后端胖服务 OrderServiceImpl（强耦合多职责）</text>
      <text x="60" y="214" class="txt">• 同时承担下单计算、优惠券核销、简化积分扣减与余额修改</text>
      <text x="60" y="234" class="txt">• 取消/超时任务各自维护一套退款代码，极易出现状态漂移</text>
      <text x="60" y="254" class="txt">• 贫血实体仅存 getter/setter，业务不变量缺乏领域内聚校验</text>
      <text x="60" y="274" class="txt">• 缺少跨模块行锁序约定，双钱包互转存在死锁风险</text>

      <rect x="44" y="314" width="417" height="88" class="box"/>
      <text x="60" y="338" class="hdr">可观测性与扩展性缺口</text>
      <text x="60" y="359" class="txt">• 同步直写阻塞主链路，缺乏 Outbox 重试与 Redis 降级策略</text>
      <text x="60" y="379" class="txt">• 无统一 API 监控指标窗口、无告警冷却与独立看板</text>

      <!-- Middle Arrow -->
      <path d="M 492 220 L 548 220" class="arrow" stroke-width="3" marker-end="url(#arr)"/>
      <text x="520" y="206" text-anchor="middle" class="hdr">演进重构</text>

      <!-- Right: After -->
      <rect x="556" y="16" width="484" height="406" class="box-green"/>
      <text x="798" y="42" text-anchor="middle" class="hdr" fill="#166534">重构后（高内聚模块化与防腐门面）</text>

      <rect x="578" y="64" width="440" height="84" class="box"/>
      <text x="594" y="88" class="hdr">前端契约化服务 + 路由角色守卫 + 18 条架构检查</text>
      <text x="594" y="109" class="txt">• src/api/evolution.js 统一聚合钱包/积分/会员/运维接口</text>
      <text x="594" y="129" class="txt">• meta.role 守卫隔离四端路由，check-architecture.sh 自动防退化</text>

      <rect x="578" y="168" width="440" height="126" class="box"/>
      <text x="594" y="192" class="hdr">唯一结算门面 OrderSettlementService + 纵向业务包</text>
      <text x="594" y="214" class="txt">• 订单/超时/配送统一委托 settlePayment / cancelOrder / award</text>
      <text x="594" y="234" class="txt">• wallet(DDD充血) / points(批次账务) / loyalty / monitoring 隔离</text>
      <text x="594" y="254" class="txt">• AssetService 保留旧接口适配，避免破坏既有端到端测试</text>
      <text x="594" y="274" class="txt">• 严格锁序（先 user_asset 后 lockPair(minId,maxId)）规避相反锁序</text>

      <rect x="578" y="314" width="440" height="88" class="box"/>
      <text x="594" y="338" class="hdr">中间件高可用 + SPI 可扩展监控</text>
      <text x="594" y="359" class="txt">• DB Outbox + RabbitMQ + Redis Cache-Aside，异常自动回退 MySQL</text>
      <text x="594" y="379" class="txt">• AlertCondition / AlertChannel 接口解耦，独立 SimpleHttpServer</text>
    </svg>`
  },

  // 5. Wallet Recharge & Withdraw Activity
  {
    name: 'diag-wallet-recharge-withdraw-activity.png',
    title: '虚拟钱包充值返利与提现奖励按比例回收 UML 活动图',
    subtitle: '严格区分可提现本金 (balance - bonus) 与不可提现奖励金，确保“先充再提”无法套取返利羊毛',
    svg: `<svg viewBox="0 0 1060 460">${defs}
      <!-- Left Swimlane: Recharge -->
      <rect x="20" y="16" width="490" height="424" class="box-soft"/>
      <text x="265" y="42" text-anchor="middle" class="hdr">流程 A：模拟充值与阶梯返利 (VirtualWallet.recharge)</text>
      <circle cx="265" cy="70" r="9" fill="#0d5c82"/>
      <rect x="135" y="96" width="260" height="36" class="box"/>
      <text x="265" y="118" text-anchor="middle" class="txt">按 requestKey 校验幂等 &amp; 行锁钱包</text>
      <rect x="135" y="152" width="260" height="36" class="box"/>
      <text x="265" y="174" text-anchor="middle" class="txt">先调用 accrueInterest 结算历史逾期利息</text>
      <polygon points="265,206 395,234 265,262 135,234" fill="#fff8eb" stroke="#d97706" stroke-width="1.6"/>
      <text x="265" y="238" text-anchor="middle" class="txt">amount &gt;= rechargeThreshold ?</text>
      <rect x="44" y="286" width="190" height="44" class="box-green"/>
      <text x="139" y="306" text-anchor="middle" class="txt">reward = amount * rate</text>
      <text x="139" y="322" text-anchor="middle" class="muted">(向下取整 2 位小数)</text>
      <rect x="296" y="286" width="190" height="44" class="box"/>
      <text x="391" y="312" text-anchor="middle" class="txt">reward = 0.00</text>
      <rect x="105" y="356" width="320" height="42" class="box"/>
      <text x="265" y="375" text-anchor="middle" class="txt">balance += amount + reward；bonus += reward</text>
      <text x="265" y="391" text-anchor="middle" class="muted">verify() 不变量校验并写入 RECHARGE 流水</text>
      <circle cx="265" cy="422" r="9" fill="#ffffff" stroke="#0d5c82" stroke-width="2"/><circle cx="265" cy="422" r="5" fill="#0d5c82"/>

      <path d="M 265 79 L 265 96" class="arrow" marker-end="url(#arr)"/>
      <path d="M 265 132 L 265 152" class="arrow" marker-end="url(#arr)"/>
      <path d="M 265 188 L 265 206" class="arrow" marker-end="url(#arr)"/>
      <path d="M 195 248 L 139 286" class="arrow" marker-end="url(#arr)"/>
      <text x="148" y="264" class="muted">是</text>
      <path d="M 335 248 L 391 286" class="arrow" marker-end="url(#arr)"/>
      <text x="374" y="264" class="muted">否</text>
      <path d="M 139 330 L 200 356" class="arrow" marker-end="url(#arr)"/>
      <path d="M 391 330 L 330 356" class="arrow" marker-end="url(#arr)"/>
      <path d="M 265 398 L 265 413" class="arrow" marker-end="url(#arr)"/>

      <!-- Right Swimlane: Withdraw -->
      <rect x="530" y="16" width="510" height="424" class="box-amber"/>
      <text x="785" y="42" text-anchor="middle" class="hdr" fill="#9a3412">流程 B：提现手续费与奖励按比例回收 (VirtualWallet.withdraw)</text>
      <circle cx="785" cy="70" r="9" fill="#d97706"/>
      <rect x="645" y="96" width="280" height="36" class="box"/>
      <text x="785" y="118" text-anchor="middle" class="txt">计算可提现本金 principal = balance - bonus</text>
      <polygon points="785,152 915,180 785,208 655,180" fill="#fef2f2" stroke="#dc2626" stroke-width="1.6"/>
      <text x="785" y="184" text-anchor="middle" class="txt">amount &gt; principal ?</text>
      <rect x="928" y="160" width="96" height="40" class="box-red"/>
      <text x="976" y="184" text-anchor="middle" class="txt">抛异常拒绝</text>
      <rect x="562" y="232" width="446" height="58" class="box"/>
      <text x="785" y="253" text-anchor="middle" class="txt">reclaimed = min(bonus, ceil(bonus * amount / principal))</text>
      <text x="785" y="274" text-anchor="middle" class="txt">fee = min(amount, ceil(amount * withdrawalFeeRate))</text>
      <rect x="595" y="314" width="380" height="42" class="box"/>
      <text x="785" y="333" text-anchor="middle" class="txt">balance -= (amount + reclaimed)；bonus -= reclaimed</text>
      <text x="785" y="349" text-anchor="middle" class="muted">实际到账 payout = amount - fee；记录 WITHDRAW 流水</text>
      <rect x="665" y="376" width="240" height="30" class="box-green"/>
      <text x="785" y="395" text-anchor="middle" class="txt">verify() 保证 balance &gt;= bonus &gt;= 0</text>
      <circle cx="785" cy="424" r="9" fill="#ffffff" stroke="#d97706" stroke-width="2"/><circle cx="785" cy="424" r="5" fill="#d97706"/>

      <path d="M 785 79 L 785 96" class="arrow" marker-end="url(#arr)"/>
      <path d="M 785 132 L 785 152" class="arrow" marker-end="url(#arr)"/>
      <path d="M 915 180 L 928 180" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="921" y="172" class="muted">是</text>
      <path d="M 785 208 L 785 232" class="arrow" marker-end="url(#arr)"/>
      <text x="795" y="223" class="muted">否</text>
      <path d="M 785 290 L 785 314" class="arrow" marker-end="url(#arr)"/>
      <path d="M 785 356 L 785 376" class="arrow" marker-end="url(#arr)"/>
      <path d="M 785 406 L 785 415" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 6. Wallet Overdraft State Machine
  {
    name: 'diag-wallet-overdraft-state.png',
    title: '会员透支借款状态机与 8 位小数计息/还款流转图',
    subtitle: '仅有效会员可用额度透支；采用 30 天免息期、8 位小数中间精度计息，还款严格“先还利息、再还本金”且不可用奖励金抵扣',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="24" y="42" width="210" height="92" class="box-soft"/>
      <text x="129" y="68" text-anchor="middle" class="hdr">状态 1：无欠款 (debt = 0)</text>
      <text x="129" y="90" text-anchor="middle" class="txt">debtSince = null</text>
      <text x="129" y="110" text-anchor="middle" class="txt">interestDate = null</text>

      <rect x="330" y="42" width="250" height="92" class="box-green"/>
      <text x="455" y="68" text-anchor="middle" class="hdr">状态 2：免息期内 (PENDING)</text>
      <text x="455" y="90" text-anchor="middle" class="txt">today &lt;= debtSince + graceDays</text>
      <text x="455" y="110" text-anchor="middle" class="txt">新增借款写入 wallet_loan 记录</text>

      <rect x="690" y="42" width="340" height="92" class="box-amber"/>
      <text x="860" y="68" text-anchor="middle" class="hdr">状态 3：逾期计息 (OVERDUE)</text>
      <text x="860" y="90" text-anchor="middle" class="txt">days = max(0, today - max(due, interestDate))</text>
      <text x="860" y="110" text-anchor="middle" class="txt">interest += debt * dailyRate * days (8位小数)</text>

      <rect x="315" y="216" width="430" height="114" class="box"/>
      <text x="530" y="242" text-anchor="middle" class="hdr">还款结算：VirtualWallet.repay(amount)</text>
      <text x="530" y="264" text-anchor="middle" class="txt">1. 校验 amount &lt;= balance - bonus（奖励余额不得用于还款）</text>
      <text x="530" y="284" text-anchor="middle" class="txt">2. 现结利息 dueInt = interest.setScale(2, HALF_UP)，优先冲抵利息</text>
      <text x="530" y="304" text-anchor="middle" class="txt">3. 剩余金额冲减 debt 并按 id 顺序核销 wallet_loan (PENDING → REPAID)</text>
      <text x="530" y="322" text-anchor="middle" class="muted">4. 入队 REPAY 积分奖励事件；若 debt == 0 且 interest == 0 则重置债务日期</text>

      <path d="M 234 88 L 330 88" class="arrow" marker-end="url(#arr)"/>
      <text x="282" y="78" text-anchor="middle" class="muted">pay 触发透支</text>
      <path d="M 580 88 L 690 88" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="635" y="78" text-anchor="middle" class="muted">超过 30 天</text>
      <path d="M 455 134 L 455 216" class="arrow" marker-end="url(#arr)"/>
      <path d="M 860 134 L 860 272 L 745 272" class="arrow" marker-end="url(#arr)"/>
      <path d="M 315 272 L 129 272 L 129 134" class="arrow" marker-end="url(#arr)"/>
      <text x="215" y="262" text-anchor="middle" class="muted">全额还清本息</text>
    </svg>`
  },

  // 7. Wallet Order Sequence
  {
    name: 'diag-wallet-sequence.png',
    title: '订单双钱包原子支付、商家冻结与收货解冻/取消退款时序图',
    subtitle: '以 OrderSettlementService 为唯一入口，按 lockPair(min(id), max(id)) 固定锁序通过固定顺序规避相反加锁',
    svg: `<svg viewBox="0 0 1060 440">${defs}
      ${['OrderSettlementService', 'WalletService', 'WalletRepository (MySQL)', '买家 / 商家 VirtualWallet'].map((t, i) => {
        const x = 40 + i * 260;
        return `<rect x="${x}" y="16" width="210" height="36" class="box-dark"/><text x="${x+105}" y="39" text-anchor="middle" class="hdr-w">${t}</text>
                <line x1="${x+105}" y1="52" x2="${x+105}" y2="424" stroke="#94a3b8" stroke-dasharray="4,4"/>`;
      }).join('')}

      <path d="M 145 84 L 405 84" class="arrow" marker-end="url(#arr)"/>
      <text x="275" y="76" text-anchor="middle" class="txt">1. payOrder(buyerId, bizId, orderId, payable)</text>
      <path d="M 405 114 L 665 114" class="arrow" marker-end="url(#arr)"/>
      <text x="535" y="106" text-anchor="middle" class="txt">2. lockPair(min(buyer,seller), max(buyer,seller))</text>
      <path d="M 405 148 L 925 148" class="arrow" marker-end="url(#arr)"/>
      <text x="665" y="140" text-anchor="middle" class="txt">3. buyer.pay(...) &amp; seller.receiveFrozen(amount)</text>
      <path d="M 405 182 L 665 182" class="arrow" marker-end="url(#arr)"/>
      <text x="535" y="174" text-anchor="middle" class="txt">4. 写 wallet_transaction (status=FROZEN) &amp; loan</text>

      <rect x="30" y="206" width="1000" height="24" rx="4" fill="#eefaf3" stroke="#15803d"/>
      <text x="530" y="222" text-anchor="middle" class="hdr" fill="#166534">分支 A：顾客确认收货 → 商家冻款解冻为可提现余额</text>
      <path d="M 145 256 L 405 256" class="arrow" marker-end="url(#arr)"/>
      <text x="275" y="248" text-anchor="middle" class="txt">5a. completeOrder(orderId)</text>
      <path d="M 405 286 L 665 286" class="arrow" marker-end="url(#arr)"/>
      <text x="535" y="278" text-anchor="middle" class="txt">6a. lock(seller) 后二次重读 ORDER:orderId 状态=FROZEN</text>
      <path d="M 405 316 L 925 316" class="arrow" marker-end="url(#arr)"/>
      <text x="665" y="308" text-anchor="middle" class="txt">7a. seller.release(amount) &amp; mark COMPLETED</text>

      <rect x="30" y="336" width="1000" height="24" rx="4" fill="#fff8eb" stroke="#d97706"/>
      <text x="530" y="352" text-anchor="middle" class="hdr" fill="#9a3412">分支 B：已支付订单取消 → 按原支付组成精准回退</text>
      <path d="M 145 384 L 405 384" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="275" y="376" text-anchor="middle" class="txt">5b. refundOrder(userId, orderId)</text>
      <path d="M 405 412 L 925 412" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="665" y="404" text-anchor="middle" class="txt">6b. seller.removeFrozen &amp; buyer.refund(先冲借款,再返余额和bonus)</text>
    </svg>`
  },

  // 8. Points FIFO & Refund Activity
  {
    name: 'diag-points-fifo-activity.png',
    title: '积分批次 FIFO 临近过期优先抵扣与退款回滚 UML 活动图',
    subtitle: '严格按 expires_at ASC, id ASC 顺序扣减批次，通过 points_allocation 记录每次抵扣明细以支持原有效期精准退回',
    svg: `<svg viewBox="0 0 1060 420">${defs}
      <rect x="20" y="16" width="500" height="388" class="box-soft"/>
      <text x="270" y="42" text-anchor="middle" class="hdr">下单抵扣：PointsService.useForOrder</text>
      <rect x="60" y="64" width="420" height="38" class="box"/>
      <text x="270" y="87" text-anchor="middle" class="txt">读取有效策略：pointsPerYuan / maxDiscountRate</text>
      <rect x="60" y="120" width="420" height="48" class="box"/>
      <text x="270" y="140" text-anchor="middle" class="txt">校验抵扣比例的整数倍与订单最大抵扣占比</text>
      <text x="270" y="158" text-anchor="middle" class="muted">usable = (points / step) * step（不得超过订单上限与可用总分）</text>
      <rect x="60" y="188" width="420" height="44" class="box"/>
      <text x="270" y="207" text-anchor="middle" class="txt">锁定有效批次：expires_at &gt; now AND remaining &gt; 0</text>
      <text x="270" y="223" text-anchor="middle" class="muted">ORDER BY expires_at ASC, id ASC（临近过期优先）</text>
      <rect x="60" y="252" width="420" height="52" class="box-green"/>
      <text x="270" y="273" text-anchor="middle" class="txt">循环扣减各批次 remaining，写入 points_allocation</text>
      <text x="270" y="292" text-anchor="middle" class="muted">(user_id, reference_key='ORDER_SPEND:'+orderId, batch_id, amount)</text>
      <rect x="60" y="324" width="420" height="44" class="box"/>
      <text x="270" y="344" text-anchor="middle" class="txt">写入 points_operation (SPEND) 并注册事务提交后缓存失效</text>
      <text x="270" y="360" text-anchor="middle" class="muted">同时通过 Outbox 写入冻结奖励待收货解冻</text>

      <path d="M 270 102 L 270 120" class="arrow" marker-end="url(#arr)"/>
      <path d="M 270 168 L 270 188" class="arrow" marker-end="url(#arr)"/>
      <path d="M 270 232 L 270 252" class="arrow" marker-end="url(#arr)"/>
      <path d="M 270 304 L 270 324" class="arrow" marker-end="url(#arr)"/>

      <rect x="540" y="16" width="500" height="388" class="box-amber"/>
      <text x="790" y="42" text-anchor="middle" class="hdr" fill="#9a3412">取消退款：PointsService.refundOrder</text>
      <rect x="580" y="64" width="420" height="44" class="box"/>
      <text x="790" y="83" text-anchor="middle" class="txt">撤销未解冻消费奖励：settleReward(userId, orderId, false)</text>
      <text x="790" y="99" text-anchor="middle" class="muted">删除 points_frozen_reward 并写 REVOKE 流水</text>
      <rect x="580" y="130" width="420" height="42" class="box"/>
      <text x="790" y="155" text-anchor="middle" class="txt">查询 points_allocation 还原原扣减批次清单</text>
      <polygon points="790,192 940,222 790,252 640,222" fill="#ffffff" stroke="#d97706" stroke-width="1.6"/>
      <text x="790" y="226" text-anchor="middle" class="txt">原批次 expires_at &gt; now ?</text>
      <rect x="562" y="276" width="214" height="48" class="box-green"/>
      <text x="669" y="297" text-anchor="middle" class="txt">未过期：退回原批次</text>
      <text x="669" y="314" text-anchor="middle" class="muted">原有效期不变（防刷延寿）</text>
      <rect x="804" y="276" width="214" height="48" class="box-red"/>
      <text x="911" y="297" text-anchor="middle" class="txt">已过有效期：不重新复活</text>
      <text x="911" y="314" text-anchor="middle" class="muted">写入 REFUND（过期不恢复） 审计说明</text>
      <rect x="580" y="346" width="420" height="38" class="box"/>
      <text x="790" y="369" text-anchor="middle" class="txt">写入 points_operation (REFUND) 并失效 Redis 积分缓存</text>

      <path d="M 790 108 L 790 130" class="arrow" marker-end="url(#arr)"/>
      <path d="M 790 172 L 790 192" class="arrow" marker-end="url(#arr)"/>
      <path d="M 716 237 L 669 276" class="arrow" marker-end="url(#arr)"/>
      <text x="676" y="255" class="muted">是</text>
      <path d="M 864 237 L 911 276" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <text x="902" y="255" class="muted">否</text>
      <path d="M 669 324 L 730 346" class="arrow" marker-end="url(#arr)"/>
      <path d="M 911 324 L 850 346" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 9. Points Expiry & Warning Activity
  {
    name: 'diag-points-expiry-activity.png',
    title: '积分定时过期清理与临近到期站内信预警活动图',
    subtitle: '定时扫描已过期批次清零落账，同时按预警窗口结合 points_expiry_notice 去重发送站内信（当前未实现预警邮件）',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="20" y="20" width="490" height="320" class="box-soft"/>
      <text x="265" y="46" text-anchor="middle" class="hdr">任务 A：PointsScheduler 定时过期清理</text>
      <rect x="65" y="72" width="400" height="40" class="box"/>
      <text x="265" y="96" text-anchor="middle" class="txt">定时扫描 points_batch WHERE expires_at &lt;= now AND remaining &gt; 0</text>
      <rect x="65" y="134" width="400" height="44" class="box"/>
      <text x="265" y="153" text-anchor="middle" class="txt">按用户锁定账户，置 batch.remaining = 0</text>
      <text x="265" y="170" text-anchor="middle" class="muted">幂等写入 points_operation (EXPIRE, 'EXPIRE:'+batchId)</text>
      <rect x="65" y="200" width="400" height="44" class="box-green"/>
      <text x="265" y="220" text-anchor="middle" class="txt">触发 TransactionSynchronization 事务提交后</text>
      <text x="265" y="236" text-anchor="middle" class="muted">清除用户 Redis 积分账户快照缓存</text>
      <rect x="65" y="266" width="400" height="44" class="box"/>
      <text x="265" y="292" text-anchor="middle" class="txt">同步推动 PENDING 积分事件补偿入账</text>
      <path d="M 265 112 L 265 134" class="arrow" marker-end="url(#arr)"/>
      <path d="M 265 178 L 265 200" class="arrow" marker-end="url(#arr)"/>
      <path d="M 265 244 L 265 266" class="arrow" marker-end="url(#arr)"/>

      <rect x="540" y="20" width="500" height="320" class="box-purple"/>
      <text x="790" y="46" text-anchor="middle" class="hdr" fill="#5b21b6">任务 B：LoyaltyNotificationService 临近到期预警</text>
      <rect x="580" y="72" width="420" height="42" class="box"/>
      <text x="790" y="91" text-anchor="middle" class="txt">读取 ExpiryWarningPolicy (enabled / daysAhead / template)</text>
      <text x="790" y="107" text-anchor="middle" class="muted">检索 now &lt; expires_at &lt;= now + daysAhead 的未清零批次</text>
      <rect x="580" y="136" width="420" height="44" class="box"/>
      <text x="790" y="155" text-anchor="middle" class="txt">INSERT IGNORE INTO points_expiry_notice(user_id, batch_id)</text>
      <text x="790" y="171" text-anchor="middle" class="muted">数据库联合主键确保同一批次仅提醒一次，不重复骚扰</text>
      <rect x="580" y="202" width="420" height="44" class="box-amber"/>
      <text x="790" y="221" text-anchor="middle" class="txt">插入用户站内通知 (notifications 表，前端红点实时可见)</text>
      <text x="790" y="237" text-anchor="middle" class="muted">当前仅实现站内提醒；SMTP 属于独立 API 告警通道</text>
      <rect x="580" y="268" width="420" height="42" class="box"/>
      <text x="790" y="293" text-anchor="middle" class="txt">管理员可在 /admin/loyalty 随时调整提前天数与通道开关</text>
      <path d="M 790 114 L 790 136" class="arrow" marker-end="url(#arr)"/>
      <path d="M 790 180 L 790 202" class="arrow" marker-end="url(#arr)"/>
      <path d="M 790 246 L 790 268" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 10. Loyalty & Promotion Activity
  {
    name: 'diag-loyalty-promotion-activity.png',
    title: '付费会员升级续费、月度抽奖防超发与组合促销匹配活动图',
    subtitle: '以数据库行锁与唯一业务键保障会员等级一次性奖励不重发、月度抽奖不超配额、促销按优先级择优叠加',
    svg: `<svg viewBox="0 0 1060 400">${defs}
      <rect x="20" y="20" width="320" height="360" class="box-soft"/>
      <text x="180" y="46" text-anchor="middle" class="hdr">1. 会员开通与续费</text>
      <rect x="40" y="68" width="280" height="44" class="box"/>
      <text x="180" y="88" text-anchor="middle" class="txt">锁顾客资产与钱包；查 membership_purchase</text>
      <text x="180" y="104" text-anchor="middle" class="muted">同 requestKey 幂等返回</text>
      <rect x="40" y="132" width="280" height="52" class="box"/>
      <text x="180" y="153" text-anchor="middle" class="txt">向 PLATFORM 钱包转入购买费用</text>
      <text x="180" y="171" text-anchor="middle" class="muted">拒绝降级购买；未到期则在原有效期上累加</text>
      <rect x="40" y="204" width="280" height="52" class="box-green"/>
      <text x="180" y="224" text-anchor="middle" class="txt">loyalty_reward_claim 去重发放等级赠分</text>
      <text x="180" y="242" text-anchor="middle" class="muted">SILVER=100 / GOLD=200 / DIAMOND=300（终身一次）</text>
      <rect x="40" y="276" width="280" height="44" class="box"/>
      <text x="180" y="302" text-anchor="middle" class="txt">续费保留透支资格与更高积分倍率</text>
      <path d="M 180 112 L 180 132" class="arrow" marker-end="url(#arr)"/>
      <path d="M 180 184 L 180 204" class="arrow" marker-end="url(#arr)"/>
      <path d="M 180 256 L 180 276" class="arrow" marker-end="url(#arr)"/>

      <rect x="370" y="20" width="320" height="360" class="box-amber"/>
      <text x="530" y="46" text-anchor="middle" class="hdr" fill="#9a3412">2. 月度概率抽奖 (并发防超发)</text>
      <rect x="390" y="68" width="280" height="44" class="box"/>
      <text x="530" y="88" text-anchor="middle" class="txt">锁定 user_asset 行串行化并发抽奖请求</text>
      <text x="530" y="104" text-anchor="middle" class="muted">按 (user_id, request_key) 唯一键幂等检查</text>
      <rect x="390" y="132" width="280" height="52" class="box"/>
      <text x="530" y="153" text-anchor="middle" class="txt">按当月 month_key 统计已抽次数</text>
      <text x="530" y="171" text-anchor="middle" class="muted">校验是否超出该会员等级月度上限</text>
      <rect x="390" y="204" width="280" height="52" class="box-green"/>
      <text x="530" y="224" text-anchor="middle" class="txt">按万分比概率池抽取奖品</text>
      <text x="530" y="242" text-anchor="middle" class="muted">写入 points_lottery_draw 并直接入账积分批次</text>
      <rect x="390" y="276" width="280" height="44" class="box"/>
      <text x="530" y="302" text-anchor="middle" class="txt">事务提交后自动失效 Redis 积分缓存</text>
      <path d="M 530 112 L 530 132" class="arrow" marker-end="url(#arr)"/>
      <path d="M 530 184 L 530 204" class="arrow" marker-end="url(#arr)"/>
      <path d="M 530 256 L 530 276" class="arrow" marker-end="url(#arr)"/>

      <rect x="720" y="20" width="320" height="360" class="box-purple"/>
      <text x="880" y="46" text-anchor="middle" class="hdr" fill="#5b21b6">3. 多条件组合促销匹配</text>
      <rect x="740" y="68" width="280" height="48" class="box"/>
      <text x="880" y="88" text-anchor="middle" class="txt">过滤 enabled=true 且在起止时间窗内的活动</text>
      <text x="880" y="104" text-anchor="middle" class="muted">按 priority DESC, id ASC 排序</text>
      <rect x="740" y="136" width="280" height="56" class="box"/>
      <text x="880" y="156" text-anchor="middle" class="txt">匹配会员等级 &gt;= minimum_level</text>
      <text x="880" y="174" text-anchor="middle" class="txt">且实付金额 ∈ [minAmount, maxAmount]</text>
      <rect x="740" y="212" width="280" height="48" class="box"/>
      <text x="880" y="232" text-anchor="middle" class="txt">校验订单菜品是否命中 food_ids 白名单</text>
      <text x="880" y="248" text-anchor="middle" class="muted">food_ids 为空列表 [] 时表示全场适用</text>
      <rect x="740" y="280" width="280" height="52" class="box-green"/>
      <text x="880" y="301" text-anchor="middle" class="txt">命中最高优先级促销 multiplier</text>
      <text x="880" y="319" text-anchor="middle" class="muted">与会员积分倍率共同作用于订单基础分</text>
      <path d="M 880 116 L 880 136" class="arrow" marker-end="url(#arr)"/>
      <path d="M 880 192 L 880 212" class="arrow" marker-end="url(#arr)"/>
      <path d="M 880 260 L 880 280" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 11. Redis Cache-Aside
  {
    name: 'diag-redis-cache-aside.png',
    title: 'Redis Cache-Aside 事务后失效与版本化容错降级流程图',
    subtitle: '以事务提交后回调与递增版本号避免脏回填，Redis 异常时静默降级直查 MySQL 确保核心交易零阻塞',
    svg: `<svg viewBox="0 0 1060 350">${defs}
      <rect x="20" y="20" width="490" height="310" class="box-soft"/>
      <text x="265" y="46" text-anchor="middle" class="hdr">读路径：PointsQueryService + PointsCache</text>
      <rect x="52" y="70" width="180" height="44" class="box"/>
      <text x="142" y="96" text-anchor="middle" class="txt">1. 请求 GET /points/me</text>
      <rect x="275" y="70" width="205" height="44" class="box-green"/>
      <text x="377" y="90" text-anchor="middle" class="txt">2. 读 Redis (points:account:uid:version)</text>
      <text x="377" y="106" text-anchor="middle" class="muted">命中则直接返回 Snapshot</text>
      <rect x="52" y="148" width="205" height="54" class="box-amber"/>
      <text x="154" y="170" text-anchor="middle" class="txt">3. 未命中或 Redis 异常</text>
      <text x="154" y="188" text-anchor="middle" class="muted">捕获异常并记录计数，回源 MySQL</text>
      <rect x="290" y="148" width="190" height="54" class="box"/>
      <text x="385" y="170" text-anchor="middle" class="txt">4. 读取前先取版本号 v0</text>
      <text x="385" y="188" text-anchor="middle" class="muted">查库完毕仅在 v == v0 时回填</text>
      <rect x="52" y="232" width="428" height="66" class="box"/>
      <text x="266" y="255" text-anchor="middle" class="hdr">防脏写关键机制（Cache-Aside 竞态防护）</text>
      <text x="266" y="276" text-anchor="middle" class="txt">若查询期间另一写事务提交并 INCR 版本号，则放弃回填旧快照，防止旧数据覆盖缓存</text>
      <path d="M 232 92 L 275 92" class="arrow" marker-end="url(#arr)"/>
      <path d="M 377 114 L 154 148" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 257 175 L 290 175" class="arrow" marker-end="url(#arr)"/>
      <path d="M 385 202 L 385 232" class="arrow" marker-end="url(#arr)"/>

      <rect x="540" y="20" width="500" height="310" class="box-green"/>
      <text x="790" y="46" text-anchor="middle" class="hdr" fill="#166534">写路径：事务提交后失效 (TransactionSynchronization)</text>
      <rect x="575" y="72" width="430" height="48" class="box"/>
      <text x="790" y="93" text-anchor="middle" class="txt">1. 业务方法在 @Transactional 内修改 points_batch / policy</text>
      <text x="790" y="110" text-anchor="middle" class="muted">调用 evictUser(uid) / evictPolicy() 时仅先注册提交后回调</text>
      <rect x="575" y="144" width="430" height="52" class="box"/>
      <text x="790" y="165" text-anchor="middle" class="txt">2. 若事务回滚：回调不执行，缓存保持与数据库一致</text>
      <text x="790" y="183" text-anchor="middle" class="muted">若事务提交成功：触发 afterCommit()</text>
      <rect x="575" y="220" width="430" height="78" class="box-soft"/>
      <text x="790" y="243" text-anchor="middle" class="hdr">3. afterCommit 执行原子清理</text>
      <text x="790" y="264" text-anchor="middle" class="txt">INCR points:version:uid；使用版本化新键</text>
      <text x="790" y="284" text-anchor="middle" class="muted">Redis 不可达时捕获异常，依赖 TTL 与下次恢复自动重建</text>
      <path d="M 790 120 L 790 144" class="arrow" marker-end="url(#arr)"/>
      <path d="M 790 196 L 790 220" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 12. RabbitMQ + Outbox Topology
  {
    name: 'diag-rabbitmq-outbox-topology.png',
    title: 'RabbitMQ 持久化队列/死信拓扑与 DB Outbox 幂等防重放图',
    subtitle: '以本地事务表为最终真相源，RabbitMQ 作为高吞吐异步加速通道，熔断降级与消息重放通过数据库幂等防止重复入账',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="24" y="70" width="210" height="106" class="box-dark"/>
      <text x="129" y="96" text-anchor="middle" class="hdr-w">业务本地事务</text>
      <text x="129" y="118" text-anchor="middle" font-size="11.5" fill="#e0f2fe">下单 / 评价 / 签到 / 还款</text>
      <text x="129" y="138" text-anchor="middle" font-size="11.5" fill="#e0f2fe">同事务 INSERT points_event</text>
      <text x="129" y="158" text-anchor="middle" font-size="11" fill="#bae6fd">status = PENDING</text>

      <rect x="285" y="34" width="240" height="90" class="box-green"/>
      <text x="405" y="58" text-anchor="middle" class="hdr">RabbitMQ 持久化交换机</text>
      <text x="405" y="80" text-anchor="middle" class="code">eleme.points.events (Direct)</text>
      <text x="405" y="100" text-anchor="middle" class="muted">Publisher Confirms 等待确认</text>

      <rect x="285" y="160" width="240" height="90" class="box-amber"/>
      <text x="405" y="184" text-anchor="middle" class="hdr" fill="#9a3412">30s 熔断 + Outbox 兜底轮询</text>
      <text x="405" y="206" text-anchor="middle" class="txt">Broker 宕机/超时触发熔断</text>
      <text x="405" y="226" text-anchor="middle" class="muted">PointsScheduler 扫描 PENDING 补偿</text>

      <rect x="575" y="34" width="210" height="90" class="box-soft"/>
      <text x="680" y="58" text-anchor="middle" class="hdr">持久化主队列</text>
      <text x="680" y="80" text-anchor="middle" class="code">eleme.points.awards</text>
      <text x="680" y="100" text-anchor="middle" class="muted">durable=true, 死信绑定 DLX</text>

      <rect x="575" y="160" width="210" height="90" class="box-red"/>
      <text x="680" y="184" text-anchor="middle" class="hdr" fill="#991b1b">死信交换机与死信队列</text>
      <text x="680" y="206" text-anchor="middle" class="code">eleme.points.failed</text>
      <text x="680" y="226" text-anchor="middle" class="muted">人工审计与 /admin/events 重试</text>

      <rect x="835" y="70" width="205" height="140" class="box"/>
      <text x="937" y="96" text-anchor="middle" class="hdr">幂等消费与发奖</text>
      <text x="937" y="118" text-anchor="middle" class="txt">1. FOR UPDATE 锁 event 行</text>
      <text x="937" y="138" text-anchor="middle" class="txt">2. 若已 DONE 直接跳过</text>
      <text x="937" y="158" text-anchor="middle" class="txt">3. 复核订单未取消/未退</text>
      <text x="937" y="178" text-anchor="middle" class="txt">4. 入账或写冻结奖励</text>
      <text x="937" y="198" text-anchor="middle" class="muted">5. 标记 status = DONE</text>

      <rect x="24" y="276" width="1016" height="62" class="box"/>
      <text x="532" y="300" text-anchor="middle" class="hdr">事务提交后投递与防重复关键保证</text>
      <text x="532" y="322" text-anchor="middle" class="txt">• 事件仅在本地 DB 事务提交成功后投递 MQ，避免“消息先到而订单未落库”；• 重启 Broker 后持久化消息不丢失，重放同一 event_key 被唯一约束拦截</text>

      <path d="M 234 100 L 285 78" class="arrow" marker-end="url(#arr)"/>
      <path d="M 234 148 L 285 196" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 525 78 L 575 78" class="arrow" marker-end="url(#arr)"/>
      <path d="M 680 124 L 680 160" class="arrow-warn" marker-end="url(#arr-warn)"/>
      <path d="M 785 78 L 835 110" class="arrow" marker-end="url(#arr)"/>
      <path d="M 525 204 L 835 162" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 13. Monitoring Class Diagram
  {
    name: 'diag-monitoring-class.png',
    title: 'API 运行监控与可扩展告警模块 (elm_bk.monitoring) 核心类图',
    subtitle: '以策略接口 AlertCondition 与通道接口 AlertChannel 实现对新指标、新通知方式及独立端口的开闭原则扩展',
    svg: `<svg viewBox="0 0 1060 410">${defs}
      <rect x="24" y="24" width="230" height="122" class="box-soft"/>
      <text x="139" y="48" text-anchor="middle" class="hdr">ApiMetricsFilter</text>
      <text x="139" y="66" text-anchor="middle" class="muted">OncePerRequestFilter</text>
      <text x="40" y="92" class="txt">- metrics: ApiMetrics</text>
      <text x="40" y="112" class="txt">+ doFilterInternal()</text>
      <text x="40" y="130" class="muted">提取 BEST_MATCHING_PATTERN</text>

      <rect x="290" y="24" width="250" height="150" class="box"/>
      <text x="415" y="48" text-anchor="middle" class="hdr">ApiMetrics</text>
      <text x="306" y="74" class="txt">- windows: ConcurrentHashMap</text>
      <text x="306" y="94" class="txt">- NavigableMap (60s)</text>
      <text x="306" y="116" class="txt">+ record(endpoint, status, ms)</text>
      <text x="306" y="136" class="txt">+ snapshots(): List&lt;Snapshot&gt;</text>
      <text x="306" y="156" class="muted">输出 TPS / AvgLatency / ErrorRate</text>

      <rect x="580" y="24" width="230" height="150" class="box-dark"/>
      <text x="695" y="48" text-anchor="middle" class="hdr-w">MonitoringService</text>
      <text x="596" y="74" font-size="11.5" fill="#e0f2fe">- rules: volatile List&lt;Rule&gt;</text>
      <text x="596" y="94" font-size="11.5" fill="#e0f2fe">- lastSent: ConcurrentHashMap</text>
      <text x="596" y="114" font-size="11.5" fill="#e0f2fe">+ evaluate() // 每轮延迟 1s 评估</text>
      <text x="596" y="134" font-size="11.5" fill="#e0f2fe">+ configure(rules) // 持久化</text>
      <text x="596" y="154" font-size="11.5" fill="#bae6fd">+ dashboard(): Dashboard</text>

      <rect x="840" y="24" width="196" height="150" class="box-amber"/>
      <text x="938" y="48" text-anchor="middle" class="hdr" fill="#9a3412">SimpleHttpServer</text>
      <text x="854" y="74" class="txt">- host: 127.0.0.1</text>
      <text x="854" y="94" class="txt">- port: 8888</text>
      <text x="854" y="114" class="txt">+ GET /apistat (HTML)</text>
      <text x="854" y="134" class="txt">+ GET /apistat/data</text>
      <text x="854" y="154" class="muted">守护线程隔离运行</text>

      <rect x="60" y="220" width="380" height="158" class="box-green"/>
      <text x="250" y="246" text-anchor="middle" class="hdr">&lt;&lt;interface&gt;&gt; AlertCondition</text>
      <text x="80" y="270" class="code">+ String metric();</text>
      <text x="80" y="290" class="code">+ double value(ApiMetrics.Snapshot snapshot);</text>
      <text x="80" y="318" class="txt">内置实现（Spring Bean 自动注入）：</text>
      <text x="80" y="338" class="txt">• TPS（默认规则阈值 100 req/s）  • LATENCY_MS（可配置）</text>
      <text x="80" y="358" class="txt">• ERROR_RATE（可配置）   → 新增条件只需实现接口</text>

      <rect x="490" y="220" width="546" height="158" class="box-purple"/>
      <text x="763" y="246" text-anchor="middle" class="hdr" fill="#5b21b6">&lt;&lt;interface&gt;&gt; AlertChannel</text>
      <text x="510" y="270" class="code">+ void send(MonitoringService.Alert alert);</text>
      <text x="510" y="298" class="txt">内置实现（单通道异常隔离，互不阻断）：</text>
      <text x="510" y="318" class="txt">• 日志通道 Bean：输出 SLF4J WARN 告警日志</text>
      <text x="510" y="338" class="txt">• SiteAlertChannel：向所有 ADMIN 账号写入 type=7 站内通知</text>
      <text x="510" y="358" class="txt">• EmailAlertChannel：按 EmailAlertPolicy 通过 JavaMailSender 发送 SMTP 邮件</text>

      <path d="M 254 88 L 290 88" class="arrow" marker-end="url(#arr)"/>
      <path d="M 540 88 L 580 88" class="arrow" marker-end="url(#arr)"/>
      <path d="M 840 88 L 810 88" class="arrow" marker-end="url(#arr)"/>
      <path d="M 620 174 L 330 220" class="arrow-dash" marker-end="url(#arr-dash)"/>
      <path d="M 730 174 L 760 220" class="arrow-dash" marker-end="url(#arr-dash)"/>
    </svg>`
  },

  // 14. Frontend Role Guards & Architecture
  {
    name: 'diag-frontend-role-guards.png',
    title: 'Vue 3 四端路由守卫、懒加载分包与契约化 API 协同架构图',
    subtitle: '以 meta.role 拦截跨端访问，首页外全量路由懒加载，18 条架构防退化规则约束生产代码质量',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="24" y="24" width="210" height="310" class="box-dark"/>
      <text x="129" y="54" text-anchor="middle" class="hdr-w">Vue Router 4 守卫</text>
      <text x="129" y="84" text-anchor="middle" font-size="11.5" fill="#e0f2fe">读取 localStorage:</text>
      <text x="129" y="106" text-anchor="middle" font-size="11" fill="#bae6fd">token / authRole</text>
      <text x="129" y="138" text-anchor="middle" font-size="11.5" fill="#e0f2fe">1. 校验 meta.public</text>
      <text x="129" y="162" text-anchor="middle" font-size="11.5" fill="#e0f2fe">2. 校验 meta.role</text>
      <text x="129" y="186" text-anchor="middle" font-size="11.5" fill="#e0f2fe">3. allowApplicant 隔离</text>
      <text x="129" y="218" text-anchor="middle" font-size="11" fill="#fde68a">越权自动重定向回</text>
      <text x="129" y="238" text-anchor="middle" font-size="11" fill="#fde68a">各自门户首页或登录页</text>
      <text x="129" y="280" text-anchor="middle" font-size="11" fill="#bae6fd">主题皮肤：light/warm/mint</text>
      <text x="129" y="302" text-anchor="middle" font-size="11" fill="#bae6fd">CSS 变量统一治理</text>

      <rect x="275" y="24" width="245" height="310" class="box-soft"/>
      <text x="397" y="52" text-anchor="middle" class="hdr">顾客端 (role='user')</text>
      <text x="295" y="80" class="txt">• /index（促销横幅 + 商家列表）</text>
      <text x="295" y="102" class="txt">• /businessInfo &amp; /cart &amp; /payment</text>
      <text x="295" y="124" class="txt">• /assets（统一资产聚合入口）</text>
      <text x="295" y="146" class="txt">• /wallet（充值/提现/透支/还款）</text>
      <text x="295" y="168" class="txt">• /points（批次/签到/商城兑换）</text>
      <text x="295" y="190" class="txt">• /membership（等级/生日/抽奖）</text>
      <text x="295" y="212" class="txt">• /promotions（活动与商品直购）</text>
      <text x="295" y="234" class="txt">• /orderList / /listDetail / /ai-chat</text>
      <text x="295" y="274" class="muted">API 服务：src/api/evolution.js</text>
      <text x="295" y="294" class="muted">工具层：src/utils/requestKey.js</text>

      <rect x="550" y="24" width="235" height="310" class="box-green"/>
      <text x="667" y="52" text-anchor="middle" class="hdr" fill="#166534">商家 &amp; 骑手端</text>
      <text x="570" y="84" class="hdr">商家 (role='merchant')</text>
      <text x="570" y="108" class="txt">• /merchant/business</text>
      <text x="570" y="130" class="txt">• /merchant/orders（接单出餐）</text>
      <text x="570" y="152" class="txt">• /merchant/wallet（冻款与提现）</text>
      <text x="570" y="174" class="txt">• /merchant/reviews / apply</text>
      <text x="570" y="214" class="hdr">骑手 (role='rider')</text>
      <text x="570" y="238" class="txt">• /rider/dashboard（抢单/配送）</text>
      <text x="570" y="260" class="txt">• /rider/apply（资质申请）</text>
      <text x="570" y="296" class="muted">严格禁止跨端切换按钮与误跳</text>

      <rect x="815" y="24" width="225" height="310" class="box-amber"/>
      <text x="927" y="52" text-anchor="middle" class="hdr" fill="#9a3412">管理端 (role='admin')</text>
      <text x="835" y="84" class="txt">• /admin/home（总览）</text>
      <text x="835" y="106" class="txt">• /admin/user / business / shop</text>
      <text x="835" y="128" class="txt">• /admin/riders（骑手审核）</text>
      <text x="835" y="152" class="txt">• /admin/evolution（核心规则）</text>
      <text x="850" y="172" class="muted">- 钱包策略 / 积分商城 / Outbox</text>
      <text x="850" y="192" class="muted">- 实时监控规则与面板</text>
      <text x="835" y="218" class="txt">• /admin/loyalty（扩展配置）</text>
      <text x="850" y="238" class="muted">- 会员权益 / 万分比奖池</text>
      <text x="850" y="258" class="muted">- 组合促销 / 预警与邮件</text>
      <text x="835" y="294" class="muted">失败时不伪造本地成功状态</text>

      <path d="M 234 150 L 275 150" class="arrow" marker-end="url(#arr)"/>
      <path d="M 520 150 L 550 150" class="arrow" marker-end="url(#arr)"/>
      <path d="M 785 150 L 815 150" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  },

  // 15. Deployment Topology
  {
    name: 'diag-deploy-topology.png',
    title: 'Docker Compose 七容器编排与宿主机原生等价联调部署拓扑图',
    subtitle: '以 docker-compose.demo.yml 为生产级演示拓扑，所有内部端口均绑定回环，migrate 容器先行完成迁移再拉起业务',
    svg: `<svg viewBox="0 0 1060 360">${defs}
      <rect x="24" y="24" width="190" height="310" class="box-soft"/>
      <text x="119" y="52" text-anchor="middle" class="hdr">宿主机回环入口</text>
      <rect x="40" y="76" width="158" height="48" class="box"/>
      <text x="119" y="97" text-anchor="middle" class="txt">前端浏览器</text>
      <text x="119" y="114" text-anchor="middle" class="code">127.0.0.1:18081</text>
      <rect x="40" y="142" width="158" height="48" class="box"/>
      <text x="119" y="163" text-anchor="middle" class="txt">独立监控面板</text>
      <text x="119" y="180" text-anchor="middle" class="code">127.0.0.1:8888</text>
      <rect x="40" y="208" width="158" height="48" class="box"/>
      <text x="119" y="229" text-anchor="middle" class="txt">Mailpit 收件箱</text>
      <text x="119" y="246" text-anchor="middle" class="code">127.0.0.1:18025</text>
      <rect x="40" y="274" width="158" height="46" class="box"/>
      <text x="119" y="294" text-anchor="middle" class="txt">RabbitMQ 控制台</text>
      <text x="119" y="311" text-anchor="middle" class="code">127.0.0.1:15672</text>

      <rect x="255" y="24" width="245" height="310" class="box"/>
      <text x="377" y="52" text-anchor="middle" class="hdr">Web 与应用服务层</text>
      <rect x="275" y="76" width="205" height="72" class="box-green"/>
      <text x="377" y="98" text-anchor="middle" class="hdr">frontend (Nginx)</text>
      <text x="377" y="118" text-anchor="middle" class="txt">托管 Vue 3 静态产物</text>
      <text x="377" y="136" text-anchor="middle" class="muted">反代 /api 与 /ws 至后端</text>
      <rect x="275" y="172" width="205" height="146" class="box-dark"/>
      <text x="377" y="198" text-anchor="middle" class="hdr-w">backend (Spring Boot 3)</text>
      <text x="377" y="220" text-anchor="middle" font-size="11.5" fill="#e0f2fe">业务端口 8080 (映射 18080)</text>
      <text x="377" y="240" text-anchor="middle" font-size="11.5" fill="#e0f2fe">内嵌 SimpleHttpServer 8888</text>
      <text x="377" y="260" text-anchor="middle" font-size="11" fill="#bae6fd">依赖 migrate 完成 + 健康探针</text>
      <text x="377" y="280" text-anchor="middle" font-size="11" fill="#bae6fd">启动校验 JWT_SECRET 强随机值</text>
      <text x="377" y="300" text-anchor="middle" font-size="11" fill="#fde68a">原生联调对应 28080/28081/28888</text>

      <rect x="540" y="24" width="500" height="310" class="box-amber"/>
      <text x="790" y="52" text-anchor="middle" class="hdr" fill="#9a3412">基础设施与一次性迁移容器层</text>
      <rect x="562" y="76" width="215" height="104" class="box"/>
      <text x="669" y="100" text-anchor="middle" class="hdr">migrate (一次性初始化)</text>
      <text x="669" y="122" text-anchor="middle" class="txt">导入基础 schema + 演示种子</text>
      <text x="669" y="142" text-anchor="middle" class="txt">执行 003 / 005 / 007 / 008 迁移</text>
      <text x="669" y="162" text-anchor="middle" class="muted">完成后退出，backend 才启动</text>

      <rect x="802" y="76" width="215" height="104" class="box"/>
      <text x="909" y="100" text-anchor="middle" class="hdr">mysql (MySQL 8.0)</text>
      <text x="909" y="122" text-anchor="middle" class="txt">InnoDB 事务与行级锁真相源</text>
      <text x="909" y="142" text-anchor="middle" class="txt">当前无独立 MySQL 数据卷配置</text>
      <text x="909" y="162" text-anchor="middle" class="muted">原生联调端口：23306</text>

      <rect x="562" y="206" width="144" height="108" class="box"/>
      <text x="634" y="232" text-anchor="middle" class="hdr">redis</text>
      <text x="634" y="254" text-anchor="middle" class="txt">Cache-Aside</text>
      <text x="634" y="274" text-anchor="middle" class="txt">版本键与账户缓存</text>
      <text x="634" y="294" text-anchor="middle" class="muted">原生：26379</text>

      <rect x="720" y="206" width="144" height="108" class="box"/>
      <text x="792" y="232" text-anchor="middle" class="hdr">rabbitmq</text>
      <text x="792" y="254" text-anchor="middle" class="txt">持久化积分队列</text>
      <text x="792" y="274" text-anchor="middle" class="txt">DLX 死信交换机</text>
      <text x="792" y="294" text-anchor="middle" class="muted">原生：25679</text>

      <rect x="878" y="206" width="140" height="108" class="box"/>
      <text x="948" y="232" text-anchor="middle" class="hdr">mailpit</text>
      <text x="948" y="254" text-anchor="middle" class="txt">SMTP 演示邮箱</text>
      <text x="948" y="274" text-anchor="middle" class="txt">接收 API 告警与</text>
      <text x="948" y="294" text-anchor="middle" class="muted">API 阈值告警邮件</text>

      <path d="M 198 100 L 275 108" class="arrow" marker-end="url(#arr)"/>
      <path d="M 198 166 L 275 234" class="arrow" marker-end="url(#arr)"/>
      <path d="M 377 148 L 377 172" class="arrow" marker-end="url(#arr)"/>
      <path d="M 777 128 L 802 128" class="arrow" marker-end="url(#arr)"/>
      <path d="M 480 226 L 802 146" class="arrow" marker-end="url(#arr)"/>
      <path d="M 480 250 L 562 250" class="arrow" marker-end="url(#arr)"/>
      <path d="M 480 270 L 720 270" class="arrow" marker-end="url(#arr)"/>
      <path d="M 480 290 L 878 290" class="arrow" marker-end="url(#arr)"/>
    </svg>`
  }
];


(async () => {
  const browser = await chromium.launch({ executablePath: process.env.REPORT_CHROME || '/opt/google/chrome/chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1120, height: 800 }, deviceScaleFactor: 2 });
    for (const diagram of diagrams) {
      await page.setContent(`<html><meta charset="utf-8"><style>${baseCss}</style><body><div class="card"><div class="title">${diagram.title}</div><div class="subtitle">${diagram.subtitle}</div>${diagram.svg}</div></body></html>`);
      await page.locator('.card').screenshot({path:path.join(outDir,diagram.name)});
    }
  } finally {await browser.close();}
})();
