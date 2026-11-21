from pathlib import Path


def build_chapters_1_3(ROOT: Path, DIAG: Path, SCRN: Path, source_method):
    blocks = []
    add = blocks.append

    def fig(path_obj, cap, w=5.8):
        assert path_obj.exists(), f"Missing figure: {path_obj}"
        add(("fig", path_obj, cap, w))

    def fig_pair(p1, c1, p2, c2):
        assert p1.exists() and p2.exists(), f"Missing figure pair: {p1}, {p2}"
        add(("fig_pair", p1, c1, p2, c2))

    def fig_trio(p1, c1, p2, c2, p3, c3):
        assert p1.exists() and p2.exists() and p3.exists()
        add(("fig_trio", p1, c1, p2, c2, p3, c3))

    # =========================================================================
    # 第一章 引言与需求分析
    # =========================================================================
    add(("h1", "第 1 章 引言与需求分析"))

    add(("h2", "1.1 项目背景与演进目标"))
    add(("p", "这学期的《软件工程中级实践》紧接着上一阶段的《软件工程综合实践》展开。上一门课结束时，我们小组搭起了“饿了吧 1.0”轻量外卖平台，把顾客浏览点餐、商家接单出餐、骑手抢单配送、管理员后台审核以及 AI 点餐助手这几条基础业务线跑通了。但回过头翻看当时的代码和数据库表，其实能明显感觉到它还停留在“主流程能演示”的课程原型阶段：订单支付只是改个状态位，平台内部根本没有自己的资金账本，充值返利、退款暂存、商家货款担保冻结、会员信用透支这些真实外卖平台离不开的资金流转全都没法做；积分也只是 `user_asset` 表里的一个孤零零的整数字段，既没有获取规则配置，也没有有效期和过期清理，更谈不上和优惠活动联动；至于线上接口跑得快不快、有没有突然报错飙升，除了出了问题去翻控制台日志之外没有任何监控手段。"))
    add(("p", "对照《26271-软件工程中级实践-任务书》的要求，这门课的核心训练点不再是从零画几个增删改查页面，而是在已有项目代码上做一次“带着历史包袱的架构演进”。我们需要在不破坏原有四端订餐、配送、评价主流程的前提下，完成四件彼此咬合的工作：第一，参照面向对象设计原则（SOLID、合成复用、最少知识原则）和《阿里巴巴 Java 开发手册》重构原有代码，把散落在业务脚本里的结算和权限逻辑收拢干净；第二，基于领域驱动设计（DDD）的充血模型实现一套支持充值返利、提现防套利、货款担保冻结以及 VIP 透支计息的虚拟钱包；第三，设计一套按批次管理有效期、遵循“最早到期优先（FIFO）”扣减规则、结合 Redis 缓存与 RabbitMQ 异步消息解耦的积分与会员营销系统；第四，参考《设计模式之美》中的监控框架思想，落地一套可扩展监控指标与告警通道的 API 运行监控模块，并通过内嵌的 `SimpleHttpServer` 在独立端口提供可视化监控面板。"))
    add(("p", "为了把这四块工作稳稳当当地塞进原有工程而不把旧功能改崩，我们在动手写业务表之前先统一了目录边界与分层约定：后端保持 Spring Boot 3 + Java 17 单体分层结构，在 `elm_bk` 根包下按业务域拆出 `wallet`、`points`、`loyalty`、`monitoring`、`evolution` 五个平级演进包；数据库不动老表的核心主键结构，全部通过 `007_platform_evolution.sql` 与 `008_optional_features.sql` 两个增量迁移脚本扩展出 19 张新表；前端继续沿用 Vue 3 单页应用，在保留原有页面体验的基础上补齐钱包、积分商城、会员抽奖、促销专区、运营配置中心以及独立监控页。改造后的仓库工程结构如图 1-1 所示。"))
    fig(DIAG / "ev-git-repo-structure.png", "图 1-1 演进后的仓库目录结构与前后端模块划分", 5.8)

    add(("h2", "1.2 小组成员与任务分工"))
    add(("p", "我们小组延续了《软件工程综合实践》第十组的四位成员。因为上学期大家就在同一个仓库里配合过，彼此熟悉前后端代码习惯，这次演进一开始就定下了“先锁表结构和接口契约，再分头写实现，最后交叉跑回归测试”的节奏。演进项目的完整代码与实验报告均托管在 GitHub 仓库 `https://github.com/Fwlyii/eleme-platform-evolution.git`（上游 1.0 基线仓库为 `https://github.com/Fwlyii/lightweight-takeout-platform.git`），小组成员账号及各自承担的核心工作见表 1-1。"))
    add(("compact_table",
         ["成员姓名", "学号", "GitHub 账号与仓库", "承担模块与具体工作内容"],
         [
             ["范文丽（组长）", "3024244438", "`Fwlyii`\n`https://github.com/Fwlyii/eleme-platform-evolution.git`", "负责整体演进方案协调、前端四端演进页面（钱包、积分、会员抽奖、运营配置台）开发、路由权限守卫清理、部署脚本与实验报告统稿"],
             ["李承文", "3024232129", "`apolloil`", "负责后端代码重构、`OrderSettlementService` 统一结算门面、虚拟钱包 DDD 充血模型 `VirtualWallet`、双钱包行锁防死锁及会员透支计息实现"],
             ["赵紫怡", "3024244137", "`iStarrySummer`", "负责 19 张增量数据库表结构与迁移脚本编写、积分批次 FIFO 扣减与原效期退款、积分商城兑换、组合促销规则及接口文档核对"],
             ["仲禹潼", "3024244140", "`Zhong Yutong`", "负责 Redis 版本化缓存、RabbitMQ + Outbox 异步事件投递、API 监控告警与 `SimpleHttpServer` 看板，以及前后端自动化测试与联调排查"],
         ],
         "表 1-1 小组成员、Git 仓库地址与分工明细"))
    add(("p", "实际协作过程中，几个模块在订单结算点上咬得很紧——比如一笔订单点下“确认支付”，既要核销红包、按整百步长扣积分抵扣，又要从买家钱包转账并冻结到商家钱包，还要往发件箱塞一条待解冻的消费积分事件。如果各写各的 Service 再往 `OrderServiceImpl` 里硬塞，很容易出现事务回滚漏半截或者参数名对不上的问题。所以我们前期花了两天时间先把核心账务术语口径（表 1-2）、`OrderSettlementService` 的三个入口签名、19 张新表的主外键以及前端 `requestKey` 幂等格式敲定下来，后面分头开发时返工少了很多。"))

    add(("compact_table",
         ["核心领域术语", "代码对应字段 / 实体", "业务含义与核算口径约定"],
         [
             ["可提现本金", "`balance - bonus`（`VirtualWallet`）", "账户可用总余额扣除未消费充值奖励金后的真实本金；只有这部分资金允许发起提现或用于归还透支欠款"],
             ["充值奖励金", "`virtual_wallet.bonus`", "单笔充值达标时平台按比例赠送的激励金额；点餐与购卡时优先消耗，提现时按本次提现占可提本金的比例同步回收"],
             ["担保冻结货款", "`virtual_wallet.frozen`", "顾客用钱包支付订单后暂存在商家账户下的在途餐费；不可提现，待确认收货后转入商家 `balance`，取消订单则原路退回"],
             ["透支本金与日息", "`debt` / `interest` / `wallet_loan`", "有效期内 VIP 会员余额不足时启用的信用借款；享默认 30 天免息期，超期后按 8 位小数中间精度逐日计息，还款遵循先息后本"],
             ["可用与冻结积分批次", "`points_batch` / `points_frozen_reward`", "每笔积分独立记录到期时间 `expires_at`；下单奖励积分在收货前暂存冻结表，收货后转入可用批次，取消则直接撤销"],
             ["批次消费溯源", "`points_allocation`", "记录单次消费从哪些 `batch_id` 各扣了多少分；订单取消退款时按原批次原到期日退回，已过有效期的批次自动作废不复活"],
             ["路由模板滑窗 TPS", "`ApiMetrics.Window`（60 个已完成秒）", "按 Spring MVC 匹配模板归并路径参数；瞬时 TPS 取上一完整自然秒请求量，均值与峰值基于最近 60 个已结束自然秒计算"],
         ],
         "表 1-2 平台演进核心账务与监控术语界定"))

    add(("h2", "1.3 演进业务需求分析"))
    add(("p", "按照任务书的说明，本报告只聚焦本学期演进新增与重构的四大核心模块，不再重复展开“饿了吧 1.0”原有的基础点餐、菜品管理与骑手配送需求。结合外卖平台的实际交易场景，我们将四项任务逐一拆解为明确的功能规则与异常边界约束。"))

    add(("h3", "1.3.1 代码重构与质量治理需求"))
    add(("p", "原有 1.0 代码在快速赶工期里留下了不少工程隐患：一是资产扣减与退回逻辑分散在 `OrderServiceImpl`、`DeliveryOrderServiceImpl` 和超时关单定时任务 `OrderTimeoutScheduler` 里，改一处漏一处；二是旧版 `AssetService` 把余额、积分和优惠券揉成一张宽表，所有判断都写成冗长的过程式 `if-else`；三是前端部分旧组件存在直接拼接 `userId` 调接口、拿魔法数字比对订单状态、甚至退出登录时误删本地主题偏好的问题。本次重构要求在不破坏存量自动化测试和老页面调用的前提下，按职责边界拆分领域包，引入适配器兼容旧版 `/api/assets/*` 契约，提取统一订单结算门面，并用自动化静态扫描脚本把清理掉的历史坏味道固化成提交准入红线。"))

    add(("h3", "1.3.2 虚拟钱包资金闭环需求"))
    add(("p", "虚拟钱包要把原本散在平台外部的模拟支付收拢成平台内部的资金闭环，涉及顾客（`USER`）、商家（`BUSINESS`）和平台（`PLATFORM`）三类账户主体，核心业务规则包括三个层面："))
    add(("p", "第一是**充值激励与提现防套利**。为了鼓励顾客往钱包里沉淀资金，当单笔充值达到设定门槛（默认满 1000 元）时，平台按比例（默认 10%）额外赠送奖励金。但有赠送就必须防“薅羊毛”——如果用户充 1000 元拿到 100 元奖励金后立刻把钱全提走，平台就会被空手套白狼。因此我们在需求上严格区分本金与奖励金：奖励金只能用于站内消费，不可直接提现；用户发起提现时，一方面从提现本金中按费率（默认 10%）扣除手续费，另一方面按“本次提现额 / 当前可提本金”的比例同步回收账户里尚未花掉的奖励金。后台管理员可以随时在线调整充值门槛、赠送比例和提现手续费率。"))
    add(("p", "第二是**双钱包原子支付与商家货款担保冻结**。顾客用钱包支付订单时，资金从顾客钱包转往对应商家钱包，整个扣款与入账过程必须在同一个数据库事务里同成同败，并采用任务书推荐的第一种流水方案——单条记录同时保存出账钱包 `from_wallet_id` 与入账钱包 `to_wallet_id`。考虑到外卖履约存在商家未接单取消或协商退款的情况，买家付出去的货款不能立刻变成商家的可提现余额，而要先记入商家钱包的冻结金额（`frozen`），流水状态标为 `FROZEN`；只有等顾客确认收货（或骑手送达满 24 小时系统自动完成）后，这笔钱才正式解冻转入商家可用余额；若订单在接单前取消，则从商家冻结款中扣回并原路退还买家。"))
    add(("p", "第三是**VIP 会员信用透支、免息期与逾期日息**。有效期内的高等级会员在钱包余额不够付餐费时，可以动用会员等级赋予的透支额度（白银 1000 元、黄金 5000 元、钻石 10000 元）先吃后还，并按单生成 `wallet_loan` 借款记录。透支自首笔欠款日起享有固定免息期（默认 30 天）；一旦超过免息期仍未还清，系统按日利率（默认万分之五 `0.0005`）对未还本金逐日累加利息。顾客主动还款时，必须使用非奖励金的真实余额，且遵循“先息后本”顺序核销；若使用透支支付的订单发生退款，退款优先冲抵该笔订单产生的未还本金，剩余部分再退回可用余额。"))

    add(("h3", "1.3.3 积分管理与会员忠诚度营销需求"))
    add(("p", "积分系统的目标是把原本静态的数字改造成有完整生命周期的营销账本。在**获取端**，系统需要支持订单消费、订单评价、每日签到、付费会员开通礼、月度转盘抽奖、年度生日礼包以及店铺点赞、收藏、透支按时还款等多元获分渠道，且后台能动态增删改查积分规则（配置每元折算积分、固定奖励分、最低实付门槛、有效天数、起止时间和优先级）。为了防止“下单刷分后再取消订单白拿积分”，订单实付奖励积分在支付成功时先进入冻结表 `points_frozen_reward`，待确认收货后才解冻入账，中途取消则直接撤销冻结记录。"))
    add(("p", "在**消费与过期端**，每一笔入账积分都带有独立到期时间 `expires_at`。顾客既可以在积分商城兑换实物商品（需校验实时库存并保存收货地址快照），也可以在订单结算页按整步长（默认 100 积分抵 1 元，单笔最高抵扣应付额的 20%，进入结算页默认勾选最大可用整百积分并支持手动切回 0 分纯现金）抵扣餐费。无论哪种消费方式，扣减时都必须严格优先消耗最先到期的积分批次（FIFO）；如果订单随后取消退款，系统需要顺着当初记录的批次分配明细把积分退回原批次并保留原到期日——倘若原批次在退款时已经过了有效期，这部分积分就自然作废，绝不能因为一次下单退款而变相延长有效期。同时，后台定时任务需要自动清理到期批次，并在积分临近过期前（默认提前 3 天）自动向顾客推送站内信提醒通知。"))
    add(("p", "在此基础上，我们还把积分体系与**四级付费会员及多条件组合促销**打通：不同会员等级享有差异化的消费积分倍率、透支额度与月度抽奖次数；管理员可以配置融合“有效时间窗 + 最低会员等级 + 订单实付区间 + 指定菜品集合”的组合促销活动（如“钻石会员满 200 元双倍积分”），并在顾客端首页横幅与活动专区实时展示可参与菜品。"))

    add(("h3", "1.3.4 接口 API 运行监控与告警需求"))
    add(("p", "针对前后端分离架构下的 `/api/*` 业务接口，系统需要无侵入地采集每个路由模板的请求量、响应耗时与 HTTP 错误状态，实时计算上一完整自然秒的瞬时 TPS、最近 60 秒窗口峰值 TPS、窗口平均 TPS、平均响应延迟与错误率。当某个接口（或通配符 `*` 全局规则）的指标超过管理员设定的阈值时，自动触发告警并受冷却时间约束避免重复轰炸。告警触发条件与通知发送方式必须面向接口解耦，默认提供日志告警、管理员站内信告警与 SMTP 邮件告警三种通道，为后续新增其他监控维度和推送渠道留好扩展口。此外，项目需内嵌一个独立的 `SimpleHttpServer`，在固定地址（默认 `http://127.0.0.1:8888/apistat`）直接输出带趋势柱状图和表格的可视化监控页。"))

    add(("h2", "1.4 角色用例与核心业务流转分析"))
    add(("p", "围绕上述需求，演进后的平台在顾客、商家、骑手和管理员四类角色之间形成了清晰的交互边界。全系统角色用例与虚拟钱包、积分营销、API 监控三个子系统的细分用例如图 1-2 至图 1-5 所示，四条最具代表性的核心用例规约汇总见表 1-3。"))
    fig(DIAG / "diag-usecase.png", "图 1-2 饿了吧平台演进四角色全系统用例图", 5.8)
    fig_trio(
        DIAG / "diag-wallet-usecase.png", "图 1-3 虚拟钱包子系统用例图",
        DIAG / "diag-points-usecase.png", "图 1-4 积分与会员营销子系统用例图",
        DIAG / "diag-monitoring-usecase.png", "图 1-5 API 监控告警子系统用例图",
    )

    add(("compact_table",
         ["用例名称（执行者）", "前置条件与触发入口", "主成功场景关键步骤", "异常与边界分支处理"],
         [
             ["钱包充值与提现（顾客 / 商家）", "已登录对应角色端；充值需开启课程演示开关并携带 `requestKey`", "1. 锁定钱包并结清截至当日的逾期利息；\n2. 充值达门槛按比例写入 `bonus`；提现按本金比例回收 `bonus` 并扣手续费；\n3. 落盘 `wallet_transaction` 并返回最新快照", "• 同一 `requestKey` 重复提交：金额一致幂等返回，不一致报 409；\n• 提现额超过 `balance - bonus`：拒绝并提示奖励金与冻结款不可提现"],
             ["订单混合支付与履约解冻（顾客 / 骑手）", "订单处于待支付状态；顾客选定优惠券、抵扣积分与钱包支付方式", "1. 核销优惠券并按 FIFO 扣减临期积分记录 `points_allocation`；\n2. 双钱包按 `id` 升序加锁，买家扣款（不足部分在有效会员额度内转 `debt`），商家记入 `frozen`；\n3. 同事务写 `points_event` 冻结奖励积分，确认收货后同步解冻货款与积分", "• 余额加剩余透支额度仍不足：整单事务回滚，已扣积分与优惠券原样恢复；\n• 接单前取消订单：解冻扣回商家 `frozen`、优先冲抵借款并退回未过期原批次积分"],
             ["积分商城兑换（顾客）", "已登录顾客端，账户可用积分充足且存在本人有效收货地址", "1. 校验 `(user_id, request_key)` 未兑换过且 `addressId` 归属本人；\n2. 条件更新扣减 `stock > 0` 商品库存；\n3. 调用 FIFO 扣分并固化商品名与收货地址快照", "• 高并发下最后一件商品库存归零：条件更新返回 0 行，立即抛异常回滚，不扣一分钱；\n• 传入他人或已删地址：拒绝兑换"],
             ["API 阈值告警与看板巡检（管理员 / 运维）", "后端服务运行中，`ApiMetricsFilter` 与 `SimpleHttpServer` 已挂载", "1. 过滤器按路由模板归并每次 `/api/*` 请求状态与耗时；\n2. 每秒评估 60 秒滑窗指标，超阈值且过冷却期后写告警队列并分发日志/站内信/邮件；\n3. 浏览器访问 `/apistat` 每秒刷新柱状趋势图", "• 未匹配路由请求：统一折入 `/api/UNMATCHED` 防内存膨胀；\n• 单个告警通道（如外部 SMTP）超时失败：捕获日志隔离，不阻塞其余通道与业务请求"],
         ],
         "表 1-3 四大核心演进业务用例规约与异常边界汇总"))

    add(("p", "在所有业务链路里，状态耦合最紧密的是“订单从下单支付到确认收货或中途取消”的完整生命周期。为了把优惠券核销、积分 FIFO 抵扣、买家钱包扣款（含会员透支）、商家货款冻结以及消费奖励积分异步发放串成一条不丢账的流水线，我们先画清了跨角色泳道活动图（图 1-6）和订单状态联动图（图 1-7）：只要订单还处在待接单或配送途中，商家的货款和买家的消费奖励积分就双双处于冻结态；一旦买家点击确认收货（或送达满 24 小时系统自动完成），两边同步解冻落袋；反过来如果在接单前取消订单，冻结货款、已抵扣的未过期积分、优惠券和菜品库存会在同一个事务里整齐回退。"))
    fig_pair(
        DIAG / "diag-order-activity.png", "图 1-6 订单混合支付、资金积分双冻结与收货/退款活动图",
        DIAG / "diag-order-state-machine.png", "图 1-7 订单生命周期状态机与钱包/积分联动关系",
    )

    # =========================================================================
    # 第二章 代码重构、设计原则与设计模式
    # =========================================================================
    add(("h1", "第 2 章 代码重构、设计原则与设计模式"))

    add(("h2", "2.1 原有代码痛点诊断与模块化重构"))
    add(("p", "正式写新功能之前，我们先把“饿了吧 1.0”的前后端代码通读了一遍，重点排查那些一旦叠加上虚拟钱包和积分批次就会出乱子的地方。梳理下来，原有工程最突出的质量隐患集中在五个维度（表 2-1）："))
    add(("compact_table",
         ["重构诊断维度", "饿了吧 1.0 基线代码存在的具体问题", "本次重构采取的治理手段", "重构后的可验证收益"],
         [
             ["领域职责内聚度", "`AssetServiceImpl` 与 `OrderServiceImpl` 堆砌过程式判断，`UserAsset` 仅为无行为贫血对象", "按域拆出 `wallet`、`points`、`loyalty`、`monitoring`、`evolution` 五个包；钱包核心账务规则内聚进充血模型 `VirtualWallet`", "资金不变量由 `VirtualWallet.verify()` 统一把关，纯内存单测毫秒级验证全部边界"],
             ["结算与回滚收口", "订单支付、顾客/商家取消、超时自动关单分散在多处各自改库存与资产", "提取唯一结算门面 `OrderSettlementService`，收敛 `settlePayment`、`cancelOrder`、`awardCompletionPoints` 三个方法", "四条订单流转路径共用同一套事务与回滚逻辑，彻底消除漏退券、漏退分隐患"],
             ["历史接口兼容性", "老版前端个人页与测试强依赖 `/api/assets/me`、`/recharge` 等旧契约", "保留 `AssetController` 与 `AssetServiceImpl` 作为防腐适配器，底层转调新 `WalletService` 与 `PointsService`", "新旧页面读到同一份实时余额与可用积分，存量回归测试零破坏通过"],
             ["前后端权限与魔法值", "部分旧页面直接传 `userId`、用裸数字比较订单状态、跨端失效误跳首页", "服务端统一从 `CurrentUserService` 取身份；前端收拢演进请求封装与 `meta.role` 路由守卫，固化 18 条静态检查", "杜绝水平越权传参与状态码硬编码回潮，`check-architecture.sh` 自动拦截违规写法"],
             ["后台调度环境隔离", "`@EnableScheduling` 直接写死在 `ElmBkApplication` 主类，测试关闭开关失效", "抽离带 `@ConditionalOnProperty` 的 `SchedulingConfig`，并在启动测试中断言调度器按开关启停", "轻量测试环境不再误拉起后台轮询线程刷数据库连接异常"],
         ],
         "表 2-1 基线代码坏味道诊断与模块化重构治理对照表"))

    add(("p", "通过这轮梳理，后端不再把演进代码往原有的 `controller/service/mapper` 大平层里硬塞，而是确立了“纵向按业务域分包、横向在包内清晰分层、订单交汇点走唯一门面”的结构（图 2-1、图 2-2）。新包与老包之间只通过 `OrderSettlementService`、`AssetServiceImpl` 以及评价/互动事件投递点做窄口衔接，读代码时一眼就能分清哪些是 1.0 基线、哪些是本学期新增的演进模块。"))
    fig_pair(
        DIAG / "diag-refactoring-before-after.png", "图 2-1 重构前后包结构与结算调用链对比",
        DIAG / "diag-class-domain-overview.png", "图 2-2 演进模块六大核心包组件依赖全景图",
    )

    add(("h2", "2.2 面向对象设计原则在项目中的落地"))
    add(("p", "任务书特别强调要把 SOLID 原则、合成复用原则与最少知识原则真正落到代码结构里。结合项目源码，我们在以下几个核心模块做了针对性取舍："))
    add(("p", "**单一职责原则（SRP）**最直观的体现是钱包与积分模块的内部拆分。在 `wallet` 包中，我们没有让一个类既算利息又拼 SQL，而是把纯资金状态与账务算式全部收进 `VirtualWallet` 领域对象，把跨账户加锁顺序、请求幂等判重与积分事件触发放在 `WalletService` 应用服务，把 `SELECT ... FOR UPDATE` 和流水落库放在 `WalletRepository`。同样地，积分模块也被拆成了负责核心批次账务的 `PointsService`、专门承接缓存读取的 `PointsQueryService`、负责商城库存与兑换的 `PointsMallService` 以及负责异步事件流转的 `PointsEventService`。每个类的改动原因变得非常单一——改计息公式只动 `VirtualWallet`，改缓存键策略只动 `PointsCache`。"))
    add(("p", "**开闭原则（OCP）**重点落在了 `monitoring` 监控告警模块上。任务书要求监控条件目前判断 TPS 超阈值，告警方式包含日志和邮件，但必须为将来增加更多监控条件和告警方式留出接口。为此我们定义了两个极简接口：`AlertCondition`（提供指标名 `metric()` 和从快照取值的方法 `value(Snapshot)`）和 `AlertChannel`（提供 `send(Alert)`）。`MonitoringService` 只注入 `List<AlertCondition>` 和 `List<AlertChannel>` 做循环匹配与分发。后来我们在 TPS 之外扩充 `ERROR_RATE`（错误率）和 `LATENCY_MS`（平均耗时）两个指标，以及在日志通道之外增加管理员站内信 `SiteAlertChannel` 和真实邮件 `EmailAlertChannel` 时，完全没有改动 `MonitoringService.evaluate()` 的核心评估循环，只需要往 Spring 容器里多注册几个 Bean 即可生效。"))
    add(("p", "**里氏替换原则（LSP）与接口隔离原则（ISP）**体现在多实现无缝替换与按端裁剪契约上。异步发分既可以走 `PointsMessageBridge` 投递 RabbitMQ，也可以在 Broker 未开启或断连时由 `PointsScheduler` 直接调同一个 `PointsEventService.process(id)`，两种消费路径遵守完全一致的幂等与状态机约定。在接口层，我们把顾客端 `/api/v1/wallet/*`、商家端 `/api/v1/wallet/business/{id}` 和管理端 `/api/v1/admin/evolution/*` 彻底分开，用小而专的 Java `record` 定义出入参，避免普通顾客接口意外暴露后台管理字段。"))
    add(("p", "**依赖倒置原则（DIP）与合成复用原则**帮我们解决了外部中间件强依赖的难题。在本地开发或轻量测试环境里，同学电脑上未必时刻开着 Redis 和 RabbitMQ。我们没有用类继承去派生“带缓存的积分服务”和“不带缓存的积分服务”，而是通过对象组合让 `PointsService` 持有 `PointsCache`，让 `PointsScheduler` 通过 `ObjectProvider<PointsMessageBridge>` 按需获取消息桥接器。当配置项关闭或中间件临时宕机时，组件内部自动退回 MySQL 直查与本地发件箱轮询，上层业务代码对此完全无感。"))
    add(("p", "**最少知识原则（迪米特法则，LoD）**最典型的落点就是 `OrderSettlementService`。重构后，无论是顾客支付、主动取消、骑手送达确认收货还是定时任务超时关单，外部调用方只需要调用 `OrderSettlementService` 暴露的三个高层方法，内部先锁哪张表、先核销券还是先扣积分、怎么写异步发件箱全部封装在门面内部。代码 2-1 给出了该门面的三个核心入口实现。"))
    add(("code",
         "OrderSettlementService.java — 统一收口订单支付、取消回滚与收货解冻的结算门面",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/service/OrderSettlementService.java", m)
                     for m in ["settlePayment", "cancelOrder", "awardCompletionPoints"])))

    add(("h2", "2.3 横向三层架构与 VO / Domain / Entity 对象边界"))
    add(("p", "任务书在第 3-(2) 节还专门讨论了横向代码分层（Controller、Service、Repository）以及各层数据对象（VO、BO/Domain、Entity）怎么处理代码重复与语义隔离的问题。在实际编码时，我们没有机械地给每一张简单配置表都复制三套一模一样的 getter/setter 类，而是结合各模块的真实业务复杂度做了务实的分层与对象边界设计："))
    add(("p", "在**虚拟钱包模块**中，数据库表 `virtual_wallet` 里存的是持久化字段（如 8 位小数精度的 `interest` 列），而前端页面除了看钱包自身字段外，还需要知道当前会员等级授予的 `creditLimit`（总透支额度）、实时算出的 `availableCredit`（剩余可借额度）以及当前生效的 `WalletPolicy`；同时对外展示的应付利息只能截取到 2 位小数“分”。因此我们在 Repository 层通过 `ResultSet` 映射构造出充血领域对象 `VirtualWallet`（承担任务书所说的充血 Domain 角色，内部保留 8 位精度 `accruedInterest()` 与 `getInterest()` 两位截断视图）；Service 层组装出不可变聚合记录 `WalletService.Snapshot(wallet, creditLimit, availableCredit, policy)`；Controller 层则用 `MoneyRequest(amount, requestKey)` 接收并校验前端请求，彻底隔开了前端入参、领域状态与底层表结构。"))
    add(("p", "在**积分、会员与监控模块**中，我们充分利用了 Java 17 的不可变 `record` 特性来消除样板代码重复：例如 `PointsPolicy`、`WalletPolicy`、`PointsRule`、`Promotion` 既是管理端配置的传输契约，本身也内聚了 `calculate(amount)`、`active(time)` 等纯函数业务校验逻辑，配合组合结构（如 `PointsService.Snapshot` 组合可用分、冻结分、临期分与批次明细列表）向上提供只读视图。这样既保住了 Controller、Service、Repository 三层隔离变化、易于单测的好处，又避免了满屏毫无技术含量的 `BeanUtils.copyProperties`。"))

    add(("h2", "2.4 核心设计模式的选型与工程权衡"))
    add(("p", "在理顺设计原则与分层边界的基础上，我们围绕具体痛点选用了六种设计模式（图 2-3、表 2-2）："))
    fig(DIAG / "diag-refactoring-patterns.png", "图 2-3 项目核心设计模式与对应代码落点", 5.8)

    add(("compact_table",
         ["设计模式", "项目落地位置", "解决的具体工程问题与实现效果"],
         [
             ["DDD 充血领域模型", "`VirtualWallet`、`PointsRule`、`Promotion`", "将余额、冻结款、奖励金、透支本息的状态修改与 `verify()` 不变量自检封装在同一对象内，杜绝 Service 层漏改字段导致账目不平"],
             ["门面模式（Facade）", "`OrderSettlementService`", "收敛支付、人工取消、超时关闭、确认收货四条路径的优惠券、积分、钱包、库存联动操作，消除多处重复回滚分支"],
             ["适配器模式（Adapter）", "`AssetController`、`AssetServiceImpl`", "保留 1.0 时代的 `/api/assets/me`、`/recharge` 接口签名，内部委托给新的 `WalletService` 与 `PointsService`，存量前端与老测试零修改过渡"],
             ["策略与注册表模式", "`AlertCondition`、`AlertChannel`、`MarketingService`", "消除监控指标判断与多渠道告警通知的硬编码分支；促销与获分规则按优先级排序匹配，支持运营后台热更新"],
             ["观察者/事务同步模式", "`PointsCache.afterCommit()`", "利用 Spring `TransactionSynchronizationManager` 在数据库事务真正提交后再递增 Redis 版本号，避免事务未提交或回滚期间产生脏缓存"],
             ["事务发件箱模式（Outbox）", "`points_event` + `PointsScheduler` + `PointsMessageBridge`", "将积分事件写入与订单主业务放在同一本地事务提交，解决“改库成功但发 MQ 失败”的双写不一致问题，并支持 30 秒断连熔断降级"],
         ],
         "表 2-2 核心设计模式应用对照表"))

    add(("p", "以 `AssetServiceImpl` 适配器为例：老版个人中心、结算试算以及存量认证测试都在调 `/api/assets/me` 读取 `AssetVO`。我们保留了原来的接口路径与返回字段名，但把内部原本直接查旧表字段的实现替换成实时聚合 `wallets.snapshot(\"USER\", userId).wallet().getBalance()` 和 `points.snapshot(userId).available()`；取消订单退资产时，`refundOrderAssets` 也统一转调 `wallets.refundOrder` 和 `points.refundOrder`。这样老代码和新模块共享唯一真实账本，彻底告别了双写不同步。"))

    add(("h2", "2.5 编码规范与架构防退化自动化检查"))
    add(("p", "参照《阿里巴巴 Java 开发手册》，我们在编码细节上严格执行了几条规范：所有金额字段与中间运算一律使用 `BigDecimal` 并显式指定舍入模式，严禁使用浮点数算钱；跨账户转账统一按钱包主键升序 `ORDER BY id FOR UPDATE` 加锁防死锁；写操作统一经由 `RequestKeys.require(key)` 校验 8 至 80 位幂等请求键。同时，针对测试审查中发现的后台调度器开关失效问题，我们将 `@EnableScheduling` 从主启动类抽离至带条件开关的 `SchedulingConfig`（代码 2-2），并配合 `scripts/check-architecture.sh`（18 项前端与接口边界检查）和 `scripts/check-repository.mjs`（图 2-4）在每次提交前做静态守卫。"))
    add(("code",
         "SchedulingConfig.java — 受配置开关控制的定时调度配置",
         Path(ROOT / "backend/src/main/java/elm_bk/config/SchedulingConfig.java").read_text(encoding="utf-8").strip()))
    fig(DIAG / "ev-arch-repo-check.png", "图 2-4 仓库规范检查与 18 条架构约束静态扫描输出", 5.6)

    # =========================================================================
    # 第三章 系统总体设计
    # =========================================================================
    add(("h1", "第 3 章 系统总体设计"))

    add(("h2", "3.1 平台总体四层架构设计"))
    add(("p", "演进后的系统整体采用清晰的前后端分离与四层技术架构，自上而下依次为展示交互层、接入与安全控制层、业务与领域服务层、数据存储与中间件层，总体架构如图 3-1 所示。"))
    fig(DIAG / "diag-architecture.png", "图 3-1 饿了吧平台演进总体四层技术架构图", 6.0)
    add(("p", "**展示交互层**包含两套前端入口：一套是基于 Vue 3 + Vue Router 4 构建的主业务单页应用（服务顾客、商家、骑手、管理员四类角色，容器化部署时由 Nginx 托管并通过 `/api/` 反向代理转发至后端），另一套是由后端 JVM 内嵌 `SimpleHttpServer` 在独立端口（默认 `8888`）直接输出的零依赖原生监控看板 `/apistat`。之所以把监控看板做成独立端口的轻量页面，是因为一旦主业务 Tomcat 线程池繁忙或前端静态服务异常，运维人员依然能直接访问 `http://127.0.0.1:8888/apistat` 查看实时接口吞吐和告警明细。"))
    add(("p", "**接入与安全控制层**由优先级靠前的 `ApiMetricsFilter`、Spring Security 过滤器链、JWT 令牌解析器以及方法级 `@PreAuthorize` 组成。请求进入服务端后，`ApiMetricsFilter` 先记录起始纳秒时间，待业务链路执行完毕再从 `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` 取出路由模板（例如把 `/api/v1/wallet/business/10` 归并为 `GET /api/v1/wallet/business/{businessId}`）写入内存滑动时间桶，既拿到了真实状态码与总耗时，又防止了路径参数导致监控键无限膨胀。"))
    add(("p", "**业务与领域服务层**在保留原有店铺、菜品、购物车、订单、骑手配送和 AI 助手服务的同时，通过 `OrderSettlementService` 与新增的 `wallet`、`points`、`loyalty`、`evolution`、`monitoring` 五大模块衔接。其中虚拟钱包核心规则内聚在充血领域模型 `VirtualWallet` 中，其余模块按标准 `Controller -> Service -> Repository` 横向分层。"))
    add(("p", "**数据存储与中间件层**以 MySQL 8.0 作为唯一权威持久化底座，承载原有业务表与本次新增的 19 张演进表；Redis 7.4 负责缓存高频读取的用户积分快照与抵扣比例策略；RabbitMQ 4.1 负责异步投递与消费积分奖励事件；SMTP 邮件服务（本地演示配套 Mailpit）则承接 API 超阈值邮件告警。"))

    add(("h2", "3.2 模块纵向切分与异步交互机制"))
    add(("p", "在设计积分与周边系统的职责边界时，我们逐一对比了任务书第 3-(2) 节给出的三种纵向模块划分方案：第一种方案是把积分赚取与消费规则全部上移到独立的营销系统中维护，积分系统退化成纯粹的加减分账本；第二种方案是把规则分散到订单、评价、签到等业务模块各自计算后再调积分接口加分；第三种方案则是把获分渠道规则、消费抵扣规则、批次管理与积分商城统一收拢到积分模块内部，订单等外部系统只负责通知“某笔业务事件已发生”。"))
    add(("p", "结合本项目的工程规模权衡下来：如果按第二种方案把规则散到 `OrderServiceImpl`、`ReviewServiceImpl`、`MerchantInteractionServiceImpl` 里，以后每改一次营销口径就得翻好几个老模块，完全违背开闭原则；如果按第一种方案把所有基础规则全抽去外部系统，每次结算抵扣又多出一层跨模块同步耦合。因此我们采用了任务书推荐的**第三种划分方案为主干、辅以 `loyalty` 扩展包协同**的设计：基础获分规则 `points_rule`、抵扣策略 `PointsPolicy`、可用批次 `points_batch`、冻结表 `points_frozen_reward` 与积分商城全部收拢在 `points` 模块内闭环自治；仅当结算 `ORDER` 消费奖励积分需要叠加付费会员等级倍率与限时组合促销倍增器时，由 `PointsEventService` 同步调用紧邻的 `MarketingService.orderPoints(...)` 完成倍率折算。"))
    add(("p", "在模块间交互方式上，主业务模块（订单支付、确认收货、发表评价、点赞收藏、透支还款）与积分发放之间统一采用**本地事务发件箱（DB Outbox）+ RabbitMQ 异步消息**解耦（整体时序见图 3-2，缓存与队列拓扑分别见图 3-3、图 3-4）。"))
    fig(DIAG / "diag-outbox-sequence.png", "图 3-2 事务发件箱 + RabbitMQ 异步发分与 Redis 缓存协同时序图", 6.0)
    fig_pair(
        DIAG / "diag-redis-cache-aside.png", "图 3-3 版本化 Redis Cache-Aside 读取与事务提交后失效流程",
        DIAG / "diag-rabbitmq-outbox-topology.png", "图 3-4 RabbitMQ 交换机/死信队列拓扑与 Outbox 降级回退机制",
    )
    add(("p", "之所以没有在订单事务里直接裸调 `rabbitTemplate.convertAndSend`，是为了防备“数据库提交了但网络抖动没发进 MQ”或者“MQ 发出去被瞬间消费时数据库事务还没提交完”这两种经典不一致情况。引入 `points_event` 发件箱表后，订单支付与插入 `PENDING` 事件属于同一个本地 MySQL 事务，天然同成同败；随后后台 `PointsScheduler` 捞取待发事件，开启 RabbitMQ 时通过 `PointsMessageBridge` 执行带 3 秒确认超时的持久化投递，并将事件下次扫描时间延后 30 秒防重；若 RabbitMQ 未启用或临时断连，桥接器开启 30 秒熔断冷却窗，直接回退由本地调度线程执行 `PointsEventService.process(id)`，兼顾了异步解耦与无中间件环境下的可运行性。"))

    add(("h2", "3.3 数据库增量演进与锁粒度设计"))
    add(("p", "为确保原有演示种子数据和存量数据平滑升级，数据库层严格通过增量迁移脚本演进：`007_platform_evolution.sql` 创建虚拟钱包、积分核心账务与全局策略共 11 张表；`008_optional_features.sql` 创建会员档案、透支借款单、冻结奖励积分、临期预警去重、月度抽奖与组合促销共 8 张表。19 张新增表的 E-R 关系如图 3-5 所示，各表主键约束与职责见表 3-1（完整 19 张表字段字典见附录 A）。"))
    fig(DIAG / "diag-er-schema.png", "图 3-5 平台演进新增 19 张数据表 E-R 关系图", 6.0)

    add(("compact_table",
         ["所属表域", "数据表名（迁移脚本）", "主键 / 关键唯一约束", "核心设计意图与账务职责"],
         [
             ["全局策略域", "`platform_policy` (007)", "PK(`policy_key`)", "以键值 JSON 统一持久化钱包、积分、会员、预警、监控规则与邮件配置"],
             ["虚拟钱包域", "`virtual_wallet` (007)", "PK(`id`), UK(`owner_type`,`owner_id`)", "聚合顾客/商家/平台账户的可用余额、冻结款、奖励金、透支本金与 8 位精度利息"],
             ["虚拟钱包域", "`wallet_transaction` (007)", "PK(`id`), UK(`business_key`)", "采用任务书方案一：单流水同时记录 `from_wallet_id` 与 `to_wallet_id` 及手续费/奖励金/借款"],
             ["虚拟钱包域", "`wallet_loan` (008)", "PK(`id`), UK(`payment_key`)", "按笔追踪会员透支借款的原始本金、剩余未还本金、起借日与免息截止日"],
             ["积分账务域", "`points_account` (007)", "PK(`user_id`)", "积分账户并发加锁锚点（`SELECT ... FOR UPDATE`），串行化同一用户的积分读写"],
             ["积分账务域", "`points_batch` (007)", "PK(`id`), IDX(`user_id`,`expires_at`)", "按批次记录原始积分、剩余可用积分与到期时间，支撑 FIFO 最早到期优先扣减"],
             ["积分账务域", "`points_frozen_reward` (008)", "PK(`id`), UK(`reference_key`)", "暂存已支付但未确认收货的订单奖励积分，收货后转入 `points_batch`，取消则撤销"],
             ["积分账务域", "`points_allocation` (007)", "PK(`id`), IDX(`user_id`,`reference_key`)", "精确记录一笔抵扣从哪些 `batch_id` 各扣了多少分，支撑取消订单时按原有效期回退"],
             ["积分账务域", "`points_operation` (007)", "PK(`id`), UK(`user_id`,`op_type`,`reference_key`)", "记录 EARN/SPEND/REFUND/EXPIRE/UNFREEZE/REVOKE 全生命周期审计流水与幂等凭证"],
             ["积分账务域", "`points_rule` (007)", "PK(`id`)", "维护 ORDER/REVIEW/ACTIVITY 渠道获分比例、固定分、最低金额、有效天数与优先级"],
             ["积分账务域", "`points_event` (007)", "PK(`id`), UK(`event_key`)", "本地事务发件箱表，记录异步积分事件状态（PENDING/DONE/FAILED）、重试次数与错误摘要"],
             ["积分商城域", "`points_product` / `points_redemption` (007)", "PK(`id`) / UK(`user_id`,`request_key`)", "管理积分商城可兑换商品库存，并在兑换订单中固化商品快照与收货地址文本快照"],
             ["会员营销域", "`loyalty_profile` / `membership_purchase` (008)", "PK(`user_id`) / PK(`user_id`,`request_key`)", "存储用户当前会员等级、绑定生日，以及钱包购卡/续费的幂等交易记录"],
             ["会员营销域", "`loyalty_reward_claim` / `points_expiry_notice` (008)", "联合主键防重", "分别保证会员升级礼/年度生日礼/行为奖励不重复发放，以及同一临期批次只发一次站内预警"],
             ["会员营销域", "`points_lottery_draw` / `points_promotion` (008)", "UK(`user_id`,`request_key`) / PK(`id`)", "记录会员月度转盘抽奖结果以卡住月度配额，并存储多条件组合积分促销活动配置"],
         ],
         "表 3-1 演进新增 19 张核心数据表结构与职责总览"))

    add(("p", "在建表与索引设计上，我们重点推敲了三处并发与对账细节（关键建表语句见代码 3-1）：第一，`wallet_transaction` 采用任务书推荐的单记录双钱包字段（`from_wallet_id` + `to_wallet_id`），搭配 `business_key` 唯一键。订单付款、收货解冻与取消退款都在同一条 `ORDER:{orderId}` 记录上核对与推进状态，查任意钱包的收支明细只需 `WHERE from_wallet_id=? OR to_wallet_id=? ORDER BY id DESC`。第二，为什么在 `points_batch` 之外还要单独建一张只有一列主键的 `points_account(user_id)`？因为如果一个新用户原本没有任何积分批次，两个并发请求同时进来按 `WHERE user_id=? FOR UPDATE` 锁 `points_batch`，InnoDB 在空结果集上会退化成间隙锁（Gap Lock），再同时 `INSERT` 新批次极易撞上死锁；有了 `points_account` 作为单行父级锁锚点，所有积分操作先锁住该用户的唯一账户行，后面的批次读写自然串行安全。第三，所有外部可重试写表（流水、兑换单、购卡单、抽奖单、发件箱）均在数据库层建立了唯一索引，即便高并发穿透了应用层检查，唯一约束也能兜住最后一道幂等底线。"))
    add(("code",
         "007_platform_evolution.sql — 虚拟钱包单流水双账户与积分批次/溯源核心建表 SQL（节选）",
         "\n".join(Path(ROOT / "backend/db/migrations/007_platform_evolution.sql").read_text(encoding="utf-8").splitlines()[5:66])))

    add(("h2", "3.4 后端 RESTful 接口契约与鉴权设计"))
    add(("p", "演进模块新增的后端接口按职责收敛在五个控制器共 47 个 Spring MVC 端点中，另加独立 `SimpleHttpServer` 提供的 2 个监控只读端点（分组概览见表 3-2，逐端点清单见附录 B）。所有接口返回统一的 `HttpResult<T>` 结构；当参数校验不合法时返回 HTTP `400`，未携带合法令牌返回 `401`，跨角色访问或商家尝试操作他人店铺钱包返回 `403`，余额不足、超抵扣上限或同一 `requestKey` 金额冲突等业务规则拦截统一由 `APIException` 映射为 `409 Conflict` 并附带中文说明。"))

    add(("compact_table",
         ["控制器类名", "基础路径前缀", "角色权限约束", "包含端点数与核心契约范围"],
         [
             ["`WalletController`", "`/api/v1/wallet`", "`USER` / `BUSINESS`（含店主归属核验）", "9 个：顾客钱包快照、流水、借款单、充值、提现、还款；商家店铺钱包快照、流水、提现"],
             ["`PointsController`", "`/api/v1/points`", "`USER`", "7 个：积分快照（含可用/冻结/临期批次）、分类筛选流水、启用规则、每日签到、商城商品、兑换提交与兑换记录"],
             ["`LoyaltyController`", "`/api/v1/loyalty`", "`USER`", "8 个：会员状态、钱包购卡/续费、首次生日绑定、年度生日领分、月度抽奖、中奖记录、进行中促销与关联菜品"],
             ["`EvolutionAdminController`", "`/api/v1/admin/evolution`", "`ADMIN`", "15 个：钱包与积分全局策略读写、获分规则 CRUD、商城商品 CRUD、Outbox 事件查看与手动重试、监控看板与规则保存"],
             ["`LoyaltyAdminController`", "`/api/v1/admin/evolution/optional`", "`ADMIN`", "8 个：四级会员权益与奖池配置、积分临期预警配置、SMTP 告警邮件策略配置、多条件组合促销活动 CRUD"],
             ["`SimpleHttpServer`", "`/apistat`（独立端口 `8888`）", "默认绑定 `127.0.0.1` 本机回环只读", "2 个：`GET /apistat` 返回可视化监控页面 HTML，`GET /apistat/data` 返回全路由滑窗指标与告警 JSON"],
         ],
         "表 3-2 演进模块控制器分组、权限边界与契约范围"))

    add(("p", "安全链路与在线接口文档实景如图 3-6 至图 3-10 所示：服务端一律通过 `CurrentUserService.requireUserId()` 从安全上下文解析当前用户 ID，绝不采信前端传入的用户标识；所有写接口强制校验 `[A-Za-z0-9_-]{8,80}` 格式的 `requestKey`，确保弱网环境下前端重发请求不会造成二次扣款或双倍发奖。"))
    fig(DIAG / "diag-api-auth-security.png", "图 3-6 JWT 无状态鉴权、角色隔离与商家实体归属校验流程", 5.8)
    fig_pair(
        SCRN / "ui-swagger-evolution.png", "图 3-7 Swagger UI 演进控制器分组总览",
        SCRN / "ui-swagger-wallet-detail.png", "图 3-8 虚拟钱包控制器接口契约详情",
    )
    fig_pair(
        SCRN / "ui-swagger-points-detail.png", "图 3-9 积分与商城控制器接口契约详情",
        SCRN / "ui-swagger-admin-detail.png", "图 3-10 运营管理后台控制器接口契约详情",
    )

    add(("h2", "3.5 前端四端交互与路由隔离设计"))
    add(("p", "前端在原有四端视图基础上，新增并改造了 8 个核心演进视图与组件（路由与职责见表 3-3）。其中 `/wallet` 视图通过路由查询参数区分顾客个人钱包与商家店铺钱包两种工作模式，共享同一套流水表格与提现预估组件；结算页 `Payment.vue` / `CheckoutPage.vue` 则与钱包快照、会员剩余透支额度及积分策略实时联动，自动按整百步长填入当前订单允许抵扣的最高积分。"))

    add(("compact_table",
         ["所属角色端", "路由路径与视图组件", "核心交互职责与状态保护机制"],
         [
             ["顾客端（`USER`）", "`/assets`（`Assets.vue`）\n`/wallet`（`Wallet.vue`）", "汇总展示钱包余额、可用积分、优惠券与会员到期日；支持模拟充值返利、提现手续费与回收奖励实时预估、透支借单筛选与还款"],
             ["顾客端（`USER`）", "`/points`（`Points.vue`）\n`/payment`（`Payment.vue`）", "展示可用/冻结/临期积分批次、按类型与渠道筛选流水、每日签到与积分商城选址兑换；订单结算默认最大整百积分抵扣并支持切纯现金"],
             ["顾客端（`USER`）", "`/membership`（`Membership.vue`）\n`/promotions`（`Promotions.vue`）", "四级会员在线购卡续费、月度转盘抽奖与中奖记录、个人生日绑定领分；首页促销横幅跳转活动专区直购指定商品"],
             ["商家端（`BUSINESS`）", "`/wallet?businessId=...`（`Wallet.vue`）", "由店铺详情页进入，区分展示待顾客确认收货的担保冻结货款与可提现营业余额，支持店主发起经营款提现"],
             ["管理端（`ADMIN`）", "`/admin/evolution`（`AdminEvolution.vue`）\n`/admin/loyalty`（`AdminLoyalty.vue`）", "双页多标签运营工作台：在线热更新钱包/积分策略、获分规则、商城库存、告警规则与邮件收件人、会员权益奖池、组合促销与失败事件重试"],
         ],
         "表 3-3 前端四端新增与重构演进视图路由对照表"))

    add(("p", "在会话与路由保护上（图 3-11、图 3-12），`frontend/src/router/authGuard.js` 严格按每个路由声明的 `meta.role` 校验本地会话角色：未登录或角色不符一律拦截重定向至对应端的登录视图，且退出登录时仅清理认证令牌而不破坏用户的深浅色主题偏好。"))
    fig_pair(
        DIAG / "diag-frontend-role-guards.png", "图 3-11 前端四端路由权限守卫与演进 API 封装结构",
        SCRN / "ui-login-page.png", "图 3-12 支持四角色身份选择与服务端权限核验的统一登录页",
    )

    return blocks
