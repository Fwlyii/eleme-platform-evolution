from pathlib import Path


def build_chapters_5_7(ROOT: Path, DIAG: Path, SCRN: Path, source_method):
    blocks = []
    add = blocks.append

    def fig(path_obj, cap, w=5.8):
        assert path_obj.exists(), f"Missing figure: {path_obj}"
        add(("fig", path_obj, cap, w))

    def fig_pair(p1, c1, p2, c2):
        assert p1.exists() and p2.exists(), f"Missing figure pair: {p1}, {p2}"
        add(("fig_pair", p1, c1, p2, c2))

    # =========================================================================
    # 第五章 系统测试与验证
    # =========================================================================
    add(("h1", "第 5 章 系统测试与验证"))

    add(("h2", "5.1 分层测试思路与整体验证概览"))
    add(("p", "因为这次演进动到了钱（钱包余额、冻结货款、透支本息）和分（多批次积分扣减、原效期退回、商城库存），单靠启动页面手工点几下很难测出并发抢购、重复点击或者跨秒滑窗的边界问题。因此我们在写业务代码的同时，把验证拆成了由近及远的四层：最里层是不启动 Spring 容器的领域模型纯单元测试，几毫秒就能把金额舍入、免息期边界和监控时间桶跑一遍；第二层是基于 Spring Boot Test + H2（开启 `MODE=MySQL`）的全链路与多线程并发集成测试，重点验证事务回滚、行锁防超卖和接口权限；第三层是前端与工程脚本的 Node.js 自动化测试；最外层则是连上真实 MySQL 8.0、Redis 7.4、RabbitMQ 4.1 与 Mailpit 的端到端联调和中间件断连容错验证。整体测试分层如图 5-1 所示，各层执行规模与结果汇总见表 5-1。"))
    fig(DIAG / "diag-test-summary.png", "图 5-1 前后端分层自动化测试与真实中间件容错验证体系", 5.8)

    add(("compact_table",
         ["测试层次", "测试工具与运行命令", "覆盖核心模块与关键场景", "执行规模与结果"],
         [
             ["后端单元与集成测试", "JUnit 5 + Spring Boot Test + H2\n`cd backend && ./mvnw test`", "钱包充血模型算式、双账户有序锁、积分 FIFO 扣减与退款、会员抽奖并发限额、监控 60 秒滑窗、旧接口兼容与权限隔离", "共 398 项（默认执行 394 项全部通过，4 项外部原生服务测试按条件跳过，0 失败 0 错误）"],
             ["前端单元与组件测试", "Node.js Test Runner (`node:test`)\n`npm --prefix frontend test`", "结算页默认最大积分试算与纯现金切换、支付单飞锁、角色登录透传与路由守卫、个人中心与骑手状态流转、主题样式约束", "共 243 项全部通过（0 失败），`npm run build` 正常产出生产包"],
             ["工程与部署脚本检查", "Bash + Node.js\n`check-architecture.sh` / `check-repository.mjs` / `cloud-deployment.test.mjs`", "18 条前端与契约防回退扫描、Markdown 相对链接与挂载路径核验、云端发布脚本 HTTPS 校验与失败阻断测试", "18 项架构规则通过、仓库检查通过、部署脚本 3 项单测全部通过"],
             ["真实中间件与容错联调", "MySQL 8.0 + Redis 7.4 + RabbitMQ 4.1 + Mailpit\n`scripts/test-native-services.sh`", "RabbitMQ 发布确认与重复投递幂等、Redis 事务后版本递增与停机回退、SMTP 告警邮件投递、四端完整交易落库核账", "原生中间件联调与 7 类故障降级恢复验证通过，数据库账本对账一致"],
         ],
         "表 5-1 系统各层次自动化测试与联调验证结果汇总"))

    add(("h2", "5.2 后端领域单测与多线程并发集成测试"))
    add(("p", "在后端 398 个测试用例里，针对本学期演进模块新编写的核心测试集中在 `VirtualWalletTest`、`MonitoringTest`、`OptionalInfrastructureTest`、`NativeInfrastructureJourneyTest` 和 `EvolutionJourneyTest` 五个测试类中。"))
    add(("p", "`VirtualWalletTest` 直接针对 `VirtualWallet` 充血对象做纯内存测试，不挂任何外部 Mock：包括未达门槛充值 0 奖励、满 1000 元充值赠送 100 元后再部分消费并提现时的按比例奖励回收、冻结资金不可消费不可提现、免息期第 30 天不计息而第 31 天起按 8 位小数累加日息、高频查询快照不抹零分以下累积利息（`frequentQueriesDoNotEraseFractionalAccruedInterest`）以及先息后本分次还款等。把算式关在充血对象里之后，整套测试不到 0.1 秒就能跑完，改一行公式马上就能验证对错。"))
    add(("p", "`EvolutionJourneyTest` 则拉起完整的 Spring MVC、事务管理器与演进迁移表（`007` + `008`），专门拿真实事务和多线程线程池去撞各种临界条件。表 5-2 梳理了其中最具代表性的 10 组核心业务与并发边界用例及其验证结果，代码 5-1 节选了双钱包并发支付防超支与会员月度抽奖并发限额的真实测试源码。"))

    add(("compact_table",
         ["测试场景与对应方法", "输入与并发构造条件", "预期账务 / 安全不变量", "实测结果"],
         [
             ["充值提现防套利与幂等\n`rechargeAndWithdrawalAreIdempotent...`", "充 1000 赠 100 后重放同 `requestKey`；再用同键改金额 999；随后全额提现本金", "同键同额幂等只入账一次，改额抛 409；提现 1000 同步回收全部 100 奖励金并扣手续费", "通过"],
             ["担保冻结、收货解冻与取消退回\n`paymentTransfersToFrozenMerchantFunds...`", "买家付单后核查商家钱包；分别验证确认收货及取消订单两条分支", "收货前资金锁在商家 `frozen`，收货后转入 `balance` 且仅解冻一次；已结算订单禁重退", "通过"],
             ["透支退款优先冲销本金\n`refundReversesBothFrozenPayment...`", "白银会员余额不足借透支款下单，随后在未接单前取消订单", "商家 `frozen` 扣回，退款优先冲抵 `debt` 及对应 `wallet_loan.outstanding`，余款回 `balance`", "通过"],
             ["双钱包高并发支付防超支\n`concurrentPaymentsNeverOverdraw...`", "多线程并发对同一顾客钱包向商家发起多笔订单支付", "按钱包 `id` 升序加锁无死锁；成功笔数严格受余额+额度约束，买卖双方账面总和守恒", "通过"],
             ["FIFO 扣减与退款不延寿\n`pointsUseEarliestExpiryAndRefund...`", "构造近效期与远效期两批积分，抵扣下单后使近效期批次过期再取消订单", "抵扣优先扣近效期批次；退款仅恢复未过期的远效期批次原到期日，已过期批次不复活", "通过"],
             ["支付失败回滚已扣积分\n`failedCashPaymentRollsBack...`", "订单同时勾选积分抵扣与钱包支付，但故意构造钱包余额与额度不足", "`OrderSettlementService` 整单事务原子回滚，先前扣掉的积分批次与优惠券全部无损恢复", "通过"],
             ["积分商城防超卖与越权地址拦截\n`mallRedemptionIsAtomic...` / `foreignAddress...`", "仅剩 1 件库存时并发抢兑；尝试传入其他用户的 `addressId` 发起兑换", "仅 1 个请求扣减库存并生成地址快照，其余抛库存不足且不扣积分；他人地址被直接拒绝", "通过"],
             ["支付奖励冻结与乱序收货兼容\n`paymentRewardIsFrozen...` / `receiptBeforeWorker...`", "分别测试“先异步发分冻结再收货解冻”与“先快速确认收货再异步消费事件”", "两种先后顺序最终都恰好入账一份可用积分，中途取消则 `REVOKE` 撤销且迟到消息不再补发", "通过"],
             ["会员月度抽奖并发配额锁\n`concurrentLotteryCannotExceed...`", "白银会员（月限 1 次）使用多线程不同 `requestKey` 同时点击抽奖接口", "`loyalty_profile` 行锁串行化校验，全月仅成功抽出 1 次，其余线程均报配额已用完", "通过"],
             ["监控滑窗边界与独立端口隔离\n`currentTrafficDoesNotRemove...` / `standaloneServer...`", "推进虚拟时钟跨越 60 秒边界并插入当前秒流量；请求独立端口 `/apistat`", "当前未结束秒不挤占前 60 个已完成秒；独立端口正常返回 HTML/JSON 且非 GET 返回 405", "通过"],
         ],
         "表 5-2 后端核心账务、并发竞争与监控边界测试用例核对表"))

    add(("code",
         "EvolutionJourneyTest.java — 双钱包并发防超支与会员月度抽奖并发限额测试（节选）",
         "\n\n".join([
             source_method("backend/src/test/java/elm_bk/evolution/EvolutionJourneyTest.java", "concurrentPaymentsNeverOverdrawOrInventMerchantCredit"),
             source_method("backend/src/test/java/elm_bk/evolution/EvolutionJourneyTest.java", "concurrentLotteryCannotExceedMonthlyQuota"),
         ])))

    fig(DIAG / "ev-test-backend-mvn.png", "图 5-2 后端 Maven 测试套件执行记录（398 项运行，0 失败 0 错误）", 5.6)

    add(("h2", "5.3 前端自动化测试与生产构建验证"))
    add(("p", "前端测试没有依赖脆弱的浏览器坐标点击脚本，而是把复杂状态与边界计算抽成独立纯函数与服务模块，基于 Node.js 原生 `node:test` 编写了 243 个快速单元测试（位于 `frontend/tests/*.test.mjs`）。其中与本次演进直接相关的重点用例包括："))
    add(("p", "一是**结算页积分与透支试算测试**（`checkout.test.mjs`、`pointsCheckout.test.mjs`）：验证进入支付页时默认自动填入当前订单可抵扣的最大整百积分，同时支持顾客改成 `0` 分切换纯钱包/现金支付；验证负数、小数、非数字或超出 20% 抵扣上限的非法输入会被当场拦截；验证会员剩余可用透支额度会计入钱包可付能力判断，且在资产或优惠券试算接口尚未返回前锁住提交按钮。"))
    add(("p", "二是**防连点单飞锁与迟到响应丢弃测试**：验证用户在弱网下连续点击支付、接单或账号启停按钮，只会发出唯一一次写请求；若用户已切走页面，旧页面的晚到响应不会强行篡改当前路由或状态。"))
    add(("p", "三是**权限隔离与跨端防串跳测试**（`authentication.test.mjs`、`profile-api.test.mjs`）：验证登录请求显式携带所选角色端、商家会话失效不会误跳顾客端、地址与收藏接口不再上传客户端伪造的 `userId`。此外，部署脚本测试 `scripts/tests/cloud-deployment.test.mjs` 的 3 项安全校验与前端 243 项单元测试全部零失败通过（图 5-3），`npm --prefix frontend run build` 顺利产出 `frontend/dist` 生产静态资源。"))
    fig(DIAG / "ev-test-frontend-node.png", "图 5-3 前端 243 项 Node 单元测试通过记录", 5.6)

    add(("h2", "5.4 真实中间件容错测试与数据库落盘核账"))
    add(("p", "针对 Redis 缓存和 RabbitMQ 消息队列的事务时机与故障回退，我们一方面在 `OptionalInfrastructureTest`（代码 5-2）中精确验证了“事务未提交前不提前失效缓存、提交后才递增版本”以及“RabbitMQ 投递抛异常时立即开启 30 秒熔断并由本地调度器接管发分”；另一方面配套编写了 `NativeInfrastructureJourneyTest` 与 `scripts/test-native-services.sh`，在真实 MySQL 8.0、Redis 7.4、RabbitMQ 4.1 与 Mailpit 环境下完成全链路及故障恢复验证（图 5-4）。"))
    add(("code",
         "OptionalInfrastructureTest.java — 事务提交后才失效缓存与 RabbitMQ 故障自动回退本地消费测试",
         "\n\n".join([
             source_method("backend/src/test/java/elm_bk/evolution/OptionalInfrastructureTest.java", "cacheHitAvoidsDatabaseAndWritesInvalidateOnlyAfterCommit"),
             source_method("backend/src/test/java/elm_bk/evolution/OptionalInfrastructureTest.java", "brokerFailureOpensCircuitAndSchedulerProcessesDatabaseEvent"),
         ])))

    add(("p", "在完成四端全流程联调（顾客充值获赠 -> 购卡升级 -> 下单混合支付 -> 骑手送达与确认收货 -> 评价异步获分 -> 提现与还款）后，我们还直接连进 MySQL 8.0 数据库核对了 `virtual_wallet`、`wallet_transaction`、`points_batch` 与 `points_operation` 四张底层账本表（图 5-5）：每一笔余额变动、冻结转解冻、奖励金按比例回收和积分批次扣减都能在表里找到一一对应的审计凭证，没有任何悬空冻结款或账实不符记录。"))
    fig_pair(
        DIAG / "ev-test-native-infra.png", "图 5-4 真实中间件连接异常降级与恢复验证日志记录",
        DIAG / "ev-mysql-ledger-audit.png", "图 5-5 全链路交易完成后直查 MySQL 账务表的落库核账结果",
    )

    # =========================================================================
    # 第六章 系统部署与运行说明
    # =========================================================================
    add(("h1", "第 6 章 系统部署与运行说明"))

    add(("h2", "6.1 Docker Compose 一键演示环境部署"))
    add(("p", "为了让老师和交叉评审的同学拿到仓库后不用在本地逐个安装配置 MySQL、Redis、RabbitMQ 和邮件服务就能一键跑起整套系统，我们在仓库根目录提供了完整的 `docker-compose.demo.yml` 编排文件。整套七容器拓扑与启动依赖顺序如图 6-1、图 6-2 所示。"))
    fig_pair(
        DIAG / "diag-deploy-topology.png", "图 6-1 Docker Compose 七容器编排与端口映射拓扑图",
        DIAG / "ev-compose-yaml-overview.png", "图 6-2 容器健康检查与 migrate 增量迁移依赖链",
    )

    add(("p", "编排里最关键的一环是数据库初始化与增量迁移的衔接：`mysql` 容器首次启动时会挂载 `backend/db/schema/elm_v2.sql` 及三份演示种子数据建立 1.0 基线库；紧接着专门设置了一个一次性的 `migrate` 容器，等 `mysql` 通过 `mysqladmin ping` 健康检查后，按顺序导入 `003_order_name_snapshot.sql`、`005_cart_order_remarks.sql`、`007_platform_evolution.sql` 与 `008_optional_features.sql` 四个增量脚本；而 `backend` 容器同时配置了 `mysql: service_healthy`、`migrate: service_completed_successfully`、`redis: service_healthy` 与 `rabbitmq: service_healthy` 四个前置条件，确保 Spring Boot 启动加载监控规则和积分任务时，19 张新表和中间件都已经准备就绪。"))
    add(("p", "在装有 Docker 的机器上，只需在仓库根目录执行以下命令即可拉起完整演示环境（首次执行 `ensure-demo-env.sh` 会在本地 `.env` 自动生成 64 字节随机 `JWT_SECRET` 并设为 `600` 权限）："))
    add(("code",
         "一键拉起完整 Docker Compose 演示环境与停止清理命令",
         "# 生成本地随机 JWT 签名密钥并后台构建启动全部容器\n"
         "bash scripts/ensure-demo-env.sh\n"
         "docker compose -f docker-compose.demo.yml up -d --build\n"
         "docker compose -f docker-compose.demo.yml ps\n\n"
         "# 查看后端日志或停止环境（保留数据卷）\n"
         "docker compose -f docker-compose.demo.yml logs -f backend\n"
         "docker compose -f docker-compose.demo.yml down"))

    add(("p", "容器全部变为 `healthy` 后，可通过表 6-1 所列的本机入口分别访问前端四端页面、后端接口文档、独立 API 监控看板以及邮件与消息队列管理台。"))
    add(("compact_table",
         ["服务入口", "默认访问地址", "用途与四端功能验收路径"],
         [
             ["前端主应用（四端统一入口）", "`http://localhost:18081/index`", "顾客端：我的 -> 钱包与优惠 -> 钱包管理 / 积分中心 / 开通与续费；首页横幅 -> 促销专区"],
             ["商家端与管理员端入口", "`http://localhost:18081/login`", "商家登录 -> 店铺详情 -> 店铺钱包；管理员登录 -> 底部“运营中心”与“会员营销设置”"],
             ["后端 API 与在线文档", "`http://localhost:18080/swagger-ui`", "Spring Boot 3 主服务 RESTful 接口与 OpenAPI 3 在线调试面板"],
             ["独立 API 运行监控看板", "`http://127.0.0.1:8888/apistat`", "内嵌 `SimpleHttpServer` 输出的各路由实时 TPS、峰值、延迟、错误率与告警历史"],
             ["Mailpit 演示邮件收件箱", "`http://localhost:18025`", "在线查看 API 超阈值触发后由 `EmailAlertChannel` 发出的真实 SMTP 告警邮件"],
             ["RabbitMQ 管理控制台", "`http://127.0.0.1:15672`", "用户名 `eleme`，查看 `eleme.points.events` 交换机、`eleme.points.awards` 与死信队列"],
         ],
         "表 6-1 Docker Compose 演示环境各服务端口与四端验收路径"))

    add(("h2", "6.2 本地分离开发、环境变量与存量库升级"))
    add(("p", "日常开发改代码时若在宿主机直接启动前后端（要求 **JDK 17+**、**Node.js 20+** 与 **MySQL 8.0**），后端通过环境变量控制各可选能力与中间件开关，无需改动 `application.yml` 源码。主要环境变量及其缺省回退行为见表 6-2（完整配置清单见附录 C）。"))

    add(("compact_table",
         ["环境变量名称", "默认值 / 示例", "作用与缺省降级行为说明"],
         [
             ["`SPRING_DATASOURCE_URL`", "`jdbc:mysql://localhost:3306/elm_v2`", "主业务与演进 19 张表所在的 MySQL 8.0 连接串"],
             ["`JWT_SECRET`", "必填（不少于 64 位十六进制）", "JWT 令牌签名密钥，可由 `scripts/ensure-demo-env.sh` 自动生成"],
             ["`APP_DEMO_ENABLED`", "`false`（演示编排设为 `true`）", "课程模拟充值、模拟支付开关；关闭时禁止无真实回调的模拟入账"],
             ["`POINTS_REDIS_ENABLED`", "`false`（演示编排设为 `true`）", "积分快照与策略 Redis 缓存开关；关闭或连接失败时自动直查 MySQL"],
             ["`POINTS_RABBITMQ_ENABLED`", "`false`（演示编排设为 `true`）", "积分事件 RabbitMQ 投递开关；关闭或断连时由本地 `PointsScheduler` 轮询发件箱兜底"],
             ["`API_MONITOR_ENABLED` / `PORT`", "`true` / `8888`（绑定 `127.0.0.1`）", "内嵌 `SimpleHttpServer` 开关与监听端口，默认仅对本机回环开放保证安全"],
             ["`API_ALERT_EMAIL_ENABLED`", "`false`（演示编排连 Mailpit `1025`）", "API 告警真实 SMTP 邮件通道默认开关，亦可在运营后台热更新收件人与启停状态"],
         ],
         "表 6-2 后端核心运行环境变量与可选中间件降级策略"))

    add(("p", "如果手头已有上一阶段跑起来的 `elm_v2` 存量数据库，不需要删库重建，只需按顺序导入 `007` 与 `008` 两个幂等增量迁移脚本即可完成平滑升级："))
    add(("code",
         "存量 MySQL 数据库增量升级与前后端本地启动命令",
         "# 1. 对已有 elm_v2 数据库执行演进增量迁移（幂等可重复执行）\n"
         "mysql -h 127.0.0.1 -u root -p elm_v2 < backend/db/migrations/007_platform_evolution.sql\n"
         "mysql -h 127.0.0.1 -u root -p elm_v2 < backend/db/migrations/008_optional_features.sql\n\n"
         "# 2. 启动后端（开启课程模拟充值开关，默认监听 8080 与监控端口 8888）\n"
         "cd backend\n"
         "export JWT_SECRET=$(openssl rand -hex 64) APP_DEMO_ENABLED=true\n"
         "export SPRING_DATASOURCE_URL='jdbc:mysql://127.0.0.1:3306/elm_v2?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai'\n"
         "export SPRING_DATASOURCE_USERNAME=root SPRING_DATASOURCE_PASSWORD=你的密码\n"
         "./mvnw spring-boot:run\n\n"
         "# 3. 另开终端安装依赖并启动前端热重载开发服务\n"
         "cd frontend && npm ci && npm run serve"))

    add(("p", "环境启动就绪后，推荐按以下顺序在浏览器中快速走查四端核心演进能力：第一步，使用演示顾客账号登录 `http://localhost:18081/login`，进入“我的 -> 钱包与优惠 -> 钱包管理”体验满 1000 元获赠 100 元奖励金充值与提现比例回收预估，随后在“开通与续费”中升级白银或黄金会员并参与一次月度转盘抽奖；第二步，返回首页点击顶部促销横幅选购活动菜品，在结算页核对默认勾选的整百积分抵扣后使用钱包（或会员透支额度）完成付款，此时切换商家账号进入“店铺详情 -> 店铺钱包”即可看到该笔餐费处于担保冻结状态；第三步，切回骑手端接单送达并在顾客端点击“确认收货”，再次查看商家钱包与顾客积分中心，验证货款已解冻转入可提现余额、消费奖励积分已同步解冻入账；第四步，打开 `http://127.0.0.1:8888/apistat` 观察刚才整串操作产生的路由 TPS 柱状图，并在管理员端“运营中心”将某接口 TPS 阈值临时调低至 `1` 刷新几次页面，即可在 `/apistat` 告警栏、管理员站内信与 `http://localhost:18025` Mailpit 收件箱中同时看到实时告警记录。"))
    add(("p", "此外，仓库还提供了跨平台兼容的 `scripts/deploy-cloudflare-pages.sh`，用于把前端静态包与反向代理 `_worker.js` 发布到 Cloudflare Pages 进行远程演示分享。脚本在构建前强制核验 `BACKEND_ORIGIN` 必须为合法 HTTPS 源站且探测接口正常响应，一旦远端不可达便立即终止发布流程，绝不会静默回退连接开发机本地容器。"))

    # =========================================================================
    # 第七章 问题排查、实践反思与总结
    # =========================================================================
    add(("h1", "第 7 章 问题排查、实践反思与总结"))

    add(("h2", "7.1 开发与联调中定位解决的典型问题"))
    add(("p", "从最初对着任务书拆表结构，到中期四端接口联调，再到提交前逐行复查测试日志，中间踩过不少光看理论书根本意识不到的细节坑。这里把六个最有代表性的真实问题和排查修复过程记录下来："))
    add(("p", "**1. 提现规则只扣手续费挡不住高返利套利的问题**。第一版写钱包提现时，我们只简单算了 `fee = amount * withdrawalFeeRate`，连 `bonus` 字段都没单独拆出来。组里交叉看代码时算了一笔账：要是后台配了“满 500 送 100（20% 返利）”，而提现手续费设成 5%，用户充 500 账面变 600，转头全提走扣 30 元手续费还能净赚 70 元。后来我们推翻了单余额字段方案，在 `virtual_wallet` 表里单独拆出 `bonus`，规定奖励金只能站内消费、不可提现，并且在提现本金时按 `amount / (balance - bonus)` 的比例同步收回未消费的奖励金，这才把返利激励和防薅羊毛同时算平。"))
    add(("p", "**2. 订单支付立发积分导致“秒退刷分”与并发乱序到达的问题**。最开始订单一付完钱，异步事件消费就直接把奖励积分塞进了可用表 `points_batch`。结果联调测试时一试：付完款拿到积分，马上去积分商城把礼品兑掉，再回来把刚付的订单取消退款，等于一分钱没花白拿了商品！发现这个漏洞后，我们在 `008` 迁移里补上了 `points_frozen_reward` 冻结表：支付时如果订单还没收货完成（`order_state != 7`），积分只能进冻结表；等确认收货再解冻转入可用批次，中途取消直接 `REVOKE` 删掉冻结行。同时在 `PointsEventService.process` 里对 `orders` 行加 `FOR UPDATE` 读取最新状态，兼容了“异步消息延迟到达时订单其实已经收货或已经退款”的乱序情况。"))
    add(("p", "**3. 事务内过早删除 Redis 缓存引发脏读回填的问题**。刚接上 Redis 时，我们在 `PointsService.award` 和 `consume` 改完数据库后直接删缓存键。但在写并发测试 `OptionalInfrastructureTest` 时发现：写事务还没真正 `COMMIT` 之前，另一个读线程进来发现缓存没了，去库里读到的还是未提交前的老积分并重新写回缓存，等写事务提交后缓存反而一直留着脏数据。后来改用 `TransactionSynchronizationManager` 把缓存失效推迟到 `afterCommit()` 阶段，并把“删固定 Key”升级成“自增用户版本号与策略版本号 + 按最近到期批次剩余秒数封顶 TTL”，再也没出现过账面和缓存对不上的情况。"))
    add(("p", "**4. API 监控滑窗被“当前未走完的一秒”带偏与未知路由撑内存的问题**。写 `ApiMetrics` 时，第一版直接把 `Instant.now().getEpochSecond()` 当前秒的数据当成瞬时 TPS 返回，结果打开 `/apistat` 页面一看，每秒刚开头那几十毫秒数字总是掉到 0 或 1，柱状图跳得厉害；而且拿随机 404 路径压测时，Map 里的 Key 越积越多。改成只统计 `[now - 60, now)` 共 60 个**已完整结束**的自然秒、瞬时 TPS 取 `now - 1` 桶，并在过滤器里通过 `BEST_MATCHING_PATTERN_ATTRIBUTE` 归并路径参数、把未匹配路径统一折入 `/api/UNMATCHED` 之后，曲线和内存占用一下子稳住了。"))
    add(("p", "**5. `@EnableScheduling` 写死在主启动类导致测试后台乱刷连接报错的问题**。在做全量 `./mvnw test` 日志复查时，我们发现控制台虽然最后显示 `BUILD SUCCESS`，中间却冒出了后台线程 `scheduling-1` 抛出的 `CannotGetJdbcConnectionException`。顺着堆栈定位发现，`ElmBkApplicationTests` 虽然写了 `app.scheduling.enabled=false`，但 `@EnableScheduling` 被直接挂在了 `ElmBkApplication` 主类上根本不受该属性控制，导致缓存的测试上下文在后台每秒唤醒 `PointsScheduler.consume()` 去连本地未启动的 3306 端口。我们将 `@EnableScheduling` 抽到带 `@ConditionalOnProperty` 的 `SchedulingConfig` 配置类，并在 `ElmBkApplicationTests` 里同时关闭独立监控端口、加上容器内不注册调度后置处理器的断言，整套测试日志彻底干净了。"))
    add(("p", "**6. 部署脚本依赖 `zsh` 专有语法导致 Linux 下单测报错与假阳性的问题**。在 Ubuntu 环境下执行 `node --test scripts/tests/cloud-deployment.test.mjs` 时，第一条正向用例报 `null !== 0` 失败，而后两条异常阻断用例居然“通过”了。排查发现 `deploy-cloudflare-pages.sh` 使用了 `#!/bin/zsh`、`${0:A:h}` 和 `print -u2` 等 zsh 专有语法，在没装 `zsh` 的 Linux 机器上 `spawnSync` 直接返回 `status: null`，而反向用例只写了 `assert.notEqual(result.status, 0)`，让 `null !== 0` 混过了检查！我们把脚本改写成了跨平台通用的 `#!/usr/bin/env bash`（同时把 bash `[[ =~ ]]` 的正则赋给变量避免引号字面量陷阱），并在测试里补齐 `result.error === undefined` 与 `result.status !== null` 断言，从根源上消除了跨操作系统执行脚本的兼容性隐患。"))

    add(("h2", "7.2 架构演进与设计模式的工程体会"))
    add(("p", "做完这次“饿了吧”平台演进，我们组对课堂上讲的面向对象设计原则和领域建模有了比背概念深刻得多的体会。"))
    add(("p", "最深的感触是**充血模型与贫血模型要看业务复杂度按需选用，不能一刀切**。刚开始看任务书要求虚拟钱包用 DDD 充血模型，组里一度讨论要不要把积分商城、会员配置甚至监控规则全都包成重型充血聚合根。真正写完 `VirtualWallet` 之后才想明白：钱包之所以特别适合充血模型，是因为同一个账户里的 `balance`、`bonus`、`frozen`、`debt`、`interest` 五个数字彼此死死咬合——提现要看 `balance - bonus`，扣款要先花 `bonus` 不够再借 `debt`，还款要先销 `interest` 再减 `debt`。把这些规矩全部关进 `VirtualWallet` 内部并在每次变更末尾调 `verify()` 自检，外部任何 Service 都无法绕过业务规则把账改坏。反观运营后台拉取事件列表、查询兑换记录这类偏数据展示的接口，用简洁的 Service + Repository + 不可变 `record` 反而最直观好维护，没必要为了凑形式多套两层转换。"))
    add(("p", "另一个切身体会是**在老系统上做演进，防腐边界和自动化测试就是底气来源**。在几百个原有接口和组件上嫁接新账本，最怕“按下葫芦浮起瓢”。这次通过 `AssetServiceImpl` 保住旧接口契约、用 `OrderSettlementService` 把四处分散的结算出口收成唯一门面，再加上每次提交前跑一遍 398 个后端测试、243 个前端测试和 18 条静态架构检查脚本，让我们在重构老代码时心里特别有底。"))
    add(("p", "在**四人并行开发与交叉代码走查**方面，我们也摸索出了一套比上学期顺手得多的配合习惯。以前各写各的分支，快到截止日往一起合代码时经常因为字段名差一个字母或者接口包装层多套了一层 `data` 折腾半宿。这次我们规定每动一张表就同步写进编号迁移脚本，每加一组接口先定好 Java `record` 入参与 `HttpResult` 返回体，再配一条 `EvolutionJourneyTest` 或前端单测锁住契约；合入主干前互相看一眼对方的锁顺序和异常提示语。像前面提到的提现高返利套利漏洞和调度器测试开关失效，都是在组内交叉走查时提前揪出来的，省掉了后面大量的联调返工时间。"))

    add(("h2", "7.3 实践总结与未来展望"))
    add(("p", "回顾整个实践过程，我们在完整保留“饿了吧 1.0”顾客、商家、骑手、管理员四端点餐配送主流程的基础上，全面完成了任务书要求的四项演进任务：重构清理了原有工程的耦合坏味道并建立起静态架构守卫；基于 DDD 充血模型落地了支持充值返利、按比例回收防套利、货款担保冻结与会员透支计息的虚拟钱包；构建了支持多渠道获分、支付冻结、FIFO 临期优先抵扣、退款不延寿、商城防超卖兑换以及会员抽奖与组合促销的积分体系；引入了事务后递增版本的 Redis 缓存与事务发件箱 + RabbitMQ 异步解耦机制；并实现了监控条件与告警通道可插拔扩展的 API 监控模块及独立端口 `/apistat` 可视化看板。"))
    add(("p", "当然，对标真实大型电商外卖平台，当前系统还有不少可以继续打磨演进的空间：一是钱包充值与提现目前属于课程模拟账务，后续可接入微信支付或支付宝沙箱异步回调验签、日终渠道对账单核销与大额提现风控审核；二是 `ApiMetrics` 的 60 秒滑动时间桶目前驻留在单实例 JVM 内存中，若后端水平扩展为多副本集群，可将窗口指标汇总至 Redis 或接入 Micrometer + Prometheus 做多实例聚合告警；三是针对长期增长的 `wallet_transaction`、`points_operation` 与 `points_allocation` 账务流水表，后续可引入按月归档与历史冷数据分表策略，进一步保障高并发大表查询性能。"))

    add(("h2", "7.4 致谢"))
    add(("p", "从最开始围着任务书一页页圈重点、在白板上推算提现奖励金回收比例，到联调时盯着 MySQL 里的冻结流水和小数点后第 8 位逾期利息逐笔核账，再到最后把测试日志里一闪而过的调度连接异常和跨平台脚本问题彻底修干净，这门课让我们四个人真刀真枪地走完了一遍软件系统演进的完整闭环。看着七个容器全部亮起 `healthy`，顾客下单抵扣积分、骑手送达确认、商家冻款解冻入账、`/apistat` 上的柱状趋势条随着每一次请求平稳跳动，那种亲手把复杂账本理得清清楚楚的踏实感让人印象深刻。"))
    add(("p", "感谢任课老师在课堂上对重构原则、DDD 充血模型以及监控告警框架的细致剖析，任务书里关于模块纵向切分和单流水双钱包的提示帮我们在起步阶段少走了很多弯路，也让我们养成了“先定边界和不变量、再动手写实现”的习惯。"))
    add(("p", "也要感谢小组里的每一位队友。从上一门《软件工程综合实践》搭起“饿了吧 1.0”的架子，到这学期把钱包、积分、缓存队列和监控看板一块块接进来，无论是默默啃下 19 张增量表约束与迁移兼容，还是熬夜造并发用例抓死锁、打磨四端页面细节与核对报告图表，四个人一直互相托底、没有一个人掉链子。把最后一组测试日志和数据库流水核对无误，才觉得这学期的演进实践真正画上了一个踏实的句号。"))

    return blocks
