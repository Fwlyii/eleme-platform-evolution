import json
from pathlib import Path
from content import ReportContent


def build_chapters_5_7(ROOT: Path, DIAG: Path, SCRN: Path, source_method):
    validation = json.loads((ROOT / 'docs/report-assets/evidence/validation-summary.json').read_text())
    native = validation.get('native_infrastructure', {})
    report = ReportContent(ROOT, DIAG, SCRN, 5)
    add = report.add
    add('h1', '第 5 章 系统测试与验证')
    add('h2', '5.1 测试安排与运行环境')
    add('p', '我们把测试分为领域规则、数据库事务、接口权限、前端交互和真实中间件五类。金额与完整秒边界用单元测试，支付回滚、库存竞争和抽奖配额用 H2 集成与多线程测试，再通过单独启用的测试类检查 MySQL、Redis 和 RabbitMQ。这样可以先定位规则问题，再观察真实服务中的交互。')
    report.figure('diag-test-summary.png', '领域、集成、前端与真实基础设施验证层次')
    add('p', f"我们在 {validation['date']} 完成表 5-1 中的默认环境验证，后端使用 Java 17，前端使用 Node 22。运行时分别保存测试摘要、JUnit XML 和构建日志，便于将结果对应到具体用例。对于尚未具备原生服务条件的项目，我们单独记录待测范围，不把 H2 的结果替代真实中间件验证。")
    add('compact_table', ['验证范围', '执行命令', '本次结果'], [
        ['后端默认套件', '`./mvnw test`', f"{validation['backend']['tests']} 项：{validation['backend']['passed']} 通过，{validation['backend']['skipped']} 跳过，0 失败 / 错误"],
        ['前端与构建', '`npm --prefix frontend test`\n`npm --prefix frontend run build`', f"{validation['frontend']['passed']} 项通过；生产构建成功"],
        ['工程检查', '仓库检查、架构检查、部署脚本测试', '检查通过；18 项架构约束、3 项脚本测试通过'],
        ['真实中间件', '`NativeInfrastructureJourneyTest`', f"本机补测 {native.get('passed', 0)} 项通过，{native.get('skipped', 0)} 跳过" if native.get('executed') else '尚待本机补测；默认运行中 4 项跳过'],
    ], '表 5-1 本次执行结果与未执行范围')
    add('h2', '5.2 钱包与积分的关键验证')
    add('h4', '资金约束与幂等')
    add('p', 'VirtualWalletTest 验证充值后提现本金会回收对应奖励、冻结资金不可支付或提现、超额透支在状态修改前被拒绝，以及免息期结束后只累计新增天数的利息。EvolutionJourneyTest 进一步验证充值重复请求不重复记账、订单货款先冻结后仅结算一次、退款冲回买卖双方金额和透支本金。')
    report.figure('ev-test-backend-mvn.png', '本轮 Maven 结果摘要（排版自真实日志，含跳过数）')
    add('h4', '批次有效期与事务回滚')
    add('p', '积分测试构造不同到期日批次，检查消费先扣临期批次，并核对退款时仅恢复仍有效的原批次。支付失败用例在扣分后制造钱包余额不足，断言积分、优惠券及订单记录回滚。另覆盖冻结奖励的收货解冻、取消撤销、晚到事件和冻结期间过期，检查异步先后顺序不会使已退款订单再次获分。')
    report.pair('diag-points-expiry-activity.png', '有效期与冻结奖励测试关注的状态边界', 'ui-live-points-account.png', '本轮 H2 演示：可用与冻结积分账面结果')
    add('h4', '并发竞争')
    add('p', '商城并发用例让多个请求竞争最后一件商品，断言仅一次成功且库存不为负；抽奖并发用例让多个线程竞争月度配额，检查成功次数和实际发分数量。还有确认收货与另一笔支付共享积分账户的并发场景，验证关键路径锁顺序。上述结果只支持这些构造条件下的正确性，不是完整的数据库死锁证明或性能压测。')
    report.method('backend/src/test/java/elm_bk/evolution/EvolutionJourneyTest.java', 'concurrentLotteryCannotExceedMonthlyQuota')
    add('p', f"我们把代表性用例按触发条件、预期不变量和测试方法整理在附录 E。默认套件共 {validation['backend']['tests']} 个实例，其中 {validation['backend']['passed']} 通过、{validation['backend']['skipped']} 跳过。测试方法索引和实际执行数分别从源码与 Surefire XML 提取，避免把方法数量直接当作运行数量。")
    add('h2', '5.3 监控、权限与前端回归')
    add('p', 'MonitoringTest 使用可控 Clock 验证上一完整秒 TPS、60 秒边界与累计值保留；验证不同资源编号合并到路由模板，未知路径和未知方法归并。告警相关测试检查阈值严格比较、冷却、新通道注册与独立服务器端点。使用可控时间能够避免依赖真实等待而使边界测试不稳定；慢通道时延和通道抛错的专项回归仍可补充。')
    report.pair('ui-live-apistat.png', '本轮 H2 演示：独立看板真实请求统计', 'ui-live-admin-monitor.png', '本轮 H2 演示：监控配置与边界')
    add('p', '前端 Node 测试覆盖权限守卫、结算积分、登录角色、钱包与会员页面、接口契约及回归约束。本轮 243 项全部通过。部分测试基于源码约束和纯逻辑，不能全部视为浏览器端到端用例；生产构建另行验证模块、资源与打包链路，结果成功。构建仍有体积提示，属于优化事项。')
    report.figure('ev-test-frontend-node.png', '前端测试与生产构建的本次执行摘要')
    add('h2', '5.4 中间件验证与本机补测')
    add('p', 'OptionalInfrastructureTest 使用模拟对象验证事务提交前不失效缓存、提交后递增版本，以及 RabbitMQ 发布异常后熔断并回退数据库处理。该类在本轮默认套件中执行。NativeInfrastructureJourneyTest 则需要专用 MySQL、Redis 和 RabbitMQ 环境，验证真实确认、死信、消费回滚及缓存失效。')
    native_caption = f"真实基础设施补测摘要（{native.get('date', validation['date'])}）" if native.get('executed') else '真实基础设施的历史运行记录（本轮未重跑）'
    report.pair('ev-test-native-infra.png', native_caption, 'ev-mysql-ledger-audit.png', '历史 MySQL 账本查询记录')
    if native.get('executed'):
        add('p', f"我们在本机专用环境补充执行真实中间件测试，NativeInfrastructureJourneyTest 共 {native.get('tests', 0)} 项、{native.get('passed', 0)} 通过，结果保存于 native-junit。默认套件与本机补测属于不同运行，我们分别记录，避免重复累加。同订单的浏览器截图与账本核对另按验收场景归档。")
    else:
        add('p', '本轮服务器缺少可用的 Docker 环境，4 项原生测试按条件跳过。我们已将发布确认、死信、失败恢复、缓存失效和四端联调整理为本机补测清单，完成后更新截图与结果。上图保留已有运行记录。')

    report.chapter = 6
    report.figure_number = 0
    add('h1', '第 6 章 部署与运行说明')
    add('h2', '6.1 演示环境与启动顺序')
    add('p', '仓库提供 Docker Compose 演示编排，包括 MySQL、Redis、RabbitMQ、Mailpit、一次性迁移、后端和前端共七项服务。运行时持续驻留六项服务，migrate 完成后退出。数据库健康检查通过后执行迁移，后端再等待数据库、迁移任务及中间件就绪，降低启动先后造成的失败。')
    report.pair('diag-deploy-topology.png', '演示服务、依赖关系与端口映射', 'ev-compose-yaml-overview.png', 'Compose 健康检查与一次性迁移配置')
    add('code', '仓库根目录启动与观察演示环境', '\n'.join([
        'bash scripts/ensure-demo-env.sh',
        'docker compose -f docker-compose.demo.yml up -d --build',
        'docker compose -f docker-compose.demo.yml ps',
        'docker compose -f docker-compose.demo.yml logs backend',
    ]))
    add('p', 'ensure-demo-env.sh 生成本地随机 JWT_SECRET 并限制配置文件权限。默认前端入口为 localhost:18081，业务 API 为 localhost:18080，监控页为 127.0.0.1:8888/apistat，演示邮件箱为 localhost:18025。具体端口、环境变量和队列命名整理于附录 C，避免把查阅表占据部署正文。')
    add('h2', '6.2 分离开发与已有数据库升级')
    add('p', '分离开发时，我们先配置 Java 17、Node、MySQL 和环境变量，再启动前后端。数据源、JWT_SECRET 和 APP_DEMO_ENABLED 按 backend/.env.example 设置；前端根据锁文件安装依赖。Redis 或 RabbitMQ 未启用时，查询和事件处理可以回退数据库，完整联调则需要同时启用对应服务。')
    add('code', '分离启动命令（在相应目录执行）', 'cd backend\n./mvnw spring-boot:run\n\ncd ../frontend\nnpm ci\nnpm run serve')
    add('p', '已有数据库先备份并核对当前结构。007 与 008 在本次演进中新增账务、积分与营销表，较早版本还可能缺少订单名称快照、购物车备注等迁移。详细升级命令以 docs/DEPLOYMENT.md 和 docs/DEVELOPMENT.md 为准；不能对已有库重新导入演示种子来替代迁移。')
    report.figure('diag-order-state-machine.png', '升级后走查使用的订单状态与资产触发关系')
    add('h2', '6.3 四端验收与故障观察')
    add('h4', '顾客与商家协同')
    add('p', '顾客充值后观察奖励金，使用积分和钱包支付一笔订单；商家查看冻结货款。按原流程接单、配送并确认收货，再核对商家可用余额与顾客可用奖励积分。另建一笔允许取消的订单，检查退款流水、冻结款撤销和原批次积分恢复。全部数字应使用同一订单编号关联核对。')
    report.pair('ui-wallet-merchant.png', '商家钱包的验收观察入口', 'ui-order-detail-customer.png', '顾客订单详情与履约状态')
    add('h4', '运营与异常恢复')
    add('p', '管理员调整获分比例或告警阈值，再执行新业务观察生效情况；查看 Outbox 失败状态，排除原因后重试。监控验收同时查看 /apistat 表格、趋势和站内通知，启用 SMTP 时检查 Mailpit。容器停止使用 compose down 保留数据卷；再次验收应说明是否复用历史数据，避免把旧告警误认为新结果。')
    report.pair('ui-live-outbox.png', '本轮 H2 演示：管理员事件检查入口', 'ui-apistat-alerts.png', '历史截图：监控告警观察入口')

    report.chapter = 7
    report.figure_number = 0
    add('h1', '第 7 章 问题分析与实践反思')
    add('h2', '7.1 关键问题与处理依据')
    add('h4', '奖励、退款与异步时序')
    add('p', '充值奖励与本金混为一谈，会使提现规则无法清楚表达；订单支付后立即开放奖励积分，则会增加未履约获利空间。当前模型分别记录奖励金和冻结积分，退款又保留原积分有效期。相应测试以资金与批次不变量检查效果，比只观察页面显示更能发现账务问题。')
    report.pair('diag-wallet-recharge-withdraw-activity.png', '奖励回收依赖本金与奖励分账', 'diag-outbox-sequence.png', '订单状态回查应对异步先后差异')
    add('h4', '调度开关与可执行部署')
    add('p', '配置测试环境时，我们将 EnableScheduling 独立到带条件属性的 SchedulingConfig，让测试可以关闭后台任务，避免轮询干扰断言。部署脚本则统一通过 Bash 调用，减少执行方式不同带来的问题。完成这些配置后，我们把启动与关闭步骤也纳入回归检查。')
    add('h4', '窗口口径与告警解释')
    add('p', '监控若把正在进行中的半秒当作完整秒，会导致瞬时流量读数抖动；当前实现固定读取上一完整自然秒，并以可控 Clock 测试窗口边界。错误率只覆盖 HTTP 状态，邮件通道仅异常隔离、尚未异步隔离耗时。这些边界应写进报告，避免把图表存在误解为监控体系已经完备。')
    add('h2', '7.2 当前限制与改进优先级')
    add('h4', '账务模型的一致口径')
    add('p', '我们目前实现账户级计息，同时保存借款单以追踪本金。继续完善时，需要先统一账户周期与逐笔记录的含义；如果改为借款时锁定利率和免息期，就要进一步设计逐单计息、还款分配及退款冲回。我们计划用多笔不同日期借款和策略变更场景检查这一扩展。')
    add('h4', '接口与规范治理')
    add('p', '通过本次开发，我们体会到“能完成业务”与“容易继续修改”需要同时关注。下一步会整理响应 DTO、状态枚举和历史列表分页，并统一较紧凑的方法格式。现有回归检查为这些整理提供了基础，我们还需要补充覆盖率和静态分析，进一步检查未被当前用例触及的分支。')
    report.figure('ev-arch-repo-check.png', '现有静态检查的范围与本次结果')
    add('h4', '配置版本与运行可靠性')
    add('p', '异步处理使订单不必等待奖励计算，但也提醒我们明确配置生效的时间。当前事件保存业务时间，消费时读取配置；后续可保存规则版本和计算快照，让延迟事件仍有稳定依据。缓存失效、慢通知与事件积压则需要更多运行指标，帮助我们在故障恢复后核对结果。')
    add('h2', '7.3 实践体会与后续工作')
    add('p', '本次实践中，我们把需求落实为可以检查的金额、状态和时间边界。充血模型让资金约束有明确归属，结算门面组织跨模块操作，批次与分摊支持积分追溯，Outbox 使失败可重试，监控接口为后续扩展保留入口。对我们而言，设计图、代码和测试能够相互解释，比单独完成某一页面更有价值。')
    add('p', '课程任务的四项核心能力已在完整项目中实现，本轮自动化测试与构建结果支持当前默认环境下的功能正确性。真实中间件复测、逐笔债务口径统一、接口对象治理与运行指标完善仍需继续推进。后续验收应沿同一订单串联页面、API、事件与账本，形成可重复观察的证据链。')
    report.figure('diag-test-summary.png', '从业务规则到分层验证的持续改进路径')
    add('p', '我们也认识到，最终交付需要把开发与验证过程整理得清楚：说明规则，给出实现位置，再用操作结果或测试断言核对。接下来的本机补测将继续沿同一订单关联页面、事件与账本，逐项补齐真实环境中的观察记录。')
    return report.blocks
