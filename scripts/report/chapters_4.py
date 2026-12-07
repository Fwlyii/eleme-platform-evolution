from pathlib import Path
from content import ReportContent


def build_chapter_4(ROOT: Path, DIAG: Path, SCRN: Path, source_method):
    report = ReportContent(ROOT, DIAG, SCRN, 4)
    add = report.add
    add('h1', '第 4 章 核心模块详细实现')
    add('h2', '4.1 虚拟钱包领域模型与资金结算')
    add('h3', '4.1.1 领域状态与不变量')
    add('p', '我们先把钱包中的几类金额分开表达：balance 为可用余额，bonus 为其中的奖励金，frozen 为尚未解冻的商家货款，debt 和 interest 分别记录透支本金与利息。VirtualWallet 同时保存这些状态与相关日期。金额使用 BigDecimal，业务输入最多两位小数，利息内部以八位小数累计，展示时再保留两位。')
    report.figure('diag-wallet-class.png', '钱包领域对象、应用服务与持久化协作')
    add('p', '实现充血模型时，我们让充值、提现、支付、解冻、退款和还款都通过领域方法修改状态，并在 verify 中检查金额非负、奖励金不超过余额。我们没有提供任意修改金额的公开 setter。领域检查与应用事务、账务流水共同保护状态，后续测试也围绕这些约束设计断言。')
    add('h3', '4.1.2 充值返利与提现回收')
    add('h4', '规则与计算')
    add('p', '充值金额达到策略门槛后，奖励金额按比例计算并向下保留分位，同时加入 balance 和 bonus。提现只允许使用本金，手续费按比例向上保留分位；剩余奖励按本次提现占本金的比例回收，并从余额中同步扣除。奖励金在订单消费中优先使用，使充值激励与真实消费关联。')
    report.pair('diag-wallet-recharge-withdraw-activity.png', '充值、提现与奖励回收处理流程', 'ui-detail-wallet-recharge.png', '本机真实环境：充值 1000 元后余额与奖励流水')
    report.detail('ui-detail-wallet-withdraw.png', '提现预估区域的局部放大（源自历史运行截图，金额字段已由本轮流水核对）', [
        '**操作前可见规则。** 页面同时展示输入金额、手续费、回收奖励和预计到账，方便用户理解余额减少与实际到账的区别。',
        '**服务端重新计算。** 前端预估仅供确认；提交后仍由领域模型根据锁定的钱包状态计算，防止并发变化或客户端篡改影响账务。',
    ])
    add('p', '以满 1000 元奖励 10%、提现手续费 10% 为例：充值后余额为 1100 元、奖励金为 100 元；消费 60 元后奖励金剩 40 元、本金仍为 1000 元。随后提现本金 500 元，回收奖励 20 元、手续费 50 元，实际到账 450 元，余额剩 520 元。该推演区分了本金、奖励回收与外部到账，完整六步账目列于附录 D。')
    report.method('backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java', 'withdraw')
    add('h3', '4.1.3 双钱包原子支付与履约解冻')
    add('p', 'WalletService.payOrder 在事务内取得买卖双方钱包，按编号排序加锁，复查 ORDER 业务键后调用 buyer.pay 和 seller.receiveFrozen，保存双方状态并记录一条同时包含 from_wallet_id 与 to_wallet_id 的流水。结算异常向外传播，由订单外层事务回滚已执行的积分与优惠券操作。')
    report.figure('diag-wallet-sequence.png', '钱包支付、货款冻结与确认收货时序')
    add('p', '确认收货时，仅将 FROZEN 支付变为 COMPLETED，并把商家 frozen 转入 balance。取消时，仅允许撤销仍冻结的支付：扣回商家冻结款，买家退款优先冲抵相应透支，再恢复其余余额及原支付使用的奖励金。业务键与支付状态共同限制重复结算，已完成的货款不会被普通取消流程再次退回。')
    report.pair('ui-detail-merchant-frozen.png', '本机真实环境：支付后商家冻结货款 54.59 元', 'ui-detail-merchant-unfrozen.png', '本机真实环境：确认收货后冻结解除、余额入账')
    add('h3', '4.1.4 会员透支、计息与还款')
    add('p', '当余额不足时，领域方法计算所需借款，仅在当前债务加新借款不超过有效会员额度时允许支付。会员到期后禁止新增透支，已有债务仍保留。免息期从当前账户债务周期首次发生日计算，超过免息期才累计日息；还款必须使用非奖励余额，优先扣息，再减少本金。')
    report.detail('ui-detail-wallet-loan.png', '钱包透支与还款区域局部放大', [
        '**账户级计息。** 当前实现依据账户首次欠款日和当前钱包策略累计利息。',
        '**借款单用于追踪。** wallet_loan 保存各笔本金、到期日和日利率，但计息方法没有逐单读取这些快照。多笔不同日期借款与策略变更需要按第 7 章所述边界解释。',
    ], side='right')
    add('p', '借款单支持还款及指定订单退款的本金追踪。当前方案满足课程要求的额度、免息与超期利息功能，但不能描述为“逐笔锁定利率计息”。管理端修改免息期或利率可能影响已有债务后续计算，这是现有实现的限制，也是后续账务模型细化的优先事项。')
    add('h2', '4.2 积分批次、冻结奖励与商城兑换')
    add('h3', '4.2.1 获取规则与冻结奖励')
    add('p', '我们将积分规则组织为来源、每元比例、固定积分、金额门槛、有效期、优先级和生效时段。支付时先写奖励事件，再由消费者回查订单状态，决定生成冻结奖励还是可用批次。签到和评价沿同一入口匹配规则，使我们可以集中检查不同渠道的获分方式。')
    report.figure('diag-points-class.png', '积分规则、批次、审计与商城的协作关系')
    add('p', '支付奖励先存入 points_frozen_reward。确认收货时，尚未过期的奖励转入可用批次；取消时撤销冻结奖励。若收货早于事件消费，消费者可以直接产生可用积分。两种时序均需保证同一订单只奖励一次，避免异步延迟改变最终账务结果。')
    report.pair('ui-local-points-unfrozen.png', '本机真实环境：确认收货后订单奖励由冻结转为可用', 'ui-local-birthday-dedup.png', '本机真实环境：会员、抽奖、生日与订单四类批次')
    add('h3', '4.2.2 临期优先抵扣与原有效期退款')
    add('p', '扣分时，我们先锁定账户并清理过期批次，再按 expires_at、id 升序读取积分。每消费一个批次，就将批次编号和数量写入 points_allocation，便于退款沿原记录恢复。余额不足时整个事务回滚。这一流程采用最早到期优先，既方便用户消耗临期积分，也便于我们逐批核对结果。')
    report.pair('diag-points-fifo-activity.png', '临期优先扣分与原批次退款', 'diag-points-expiry-activity.png', '主动清理、定时过期与冻结奖励到期')
    report.method('backend/src/main/java/elm_bk/points/service/PointsService.java', 'refundOrder')
    add('p', '例如两个批次分别剩余 300 分与 500 分，前者明日到期、后者 30 天后到期。消费 400 分时扣前者 300 分、后者 100 分；若次日到期后退款，只恢复后者 100 分，账户可用总分为 500 分。原批次有效期不延长，避免通过反复下单退款延续临期积分。')
    report.detail('ui-detail-points-batches.png', '积分批次列表局部放大', [
        '**余额具有来源。** 页面按批次显示剩余分值与有效期，用户可以理解即将过期的积分。',
        '**冻结与可用分开。** 消费计算只使用可用批次，订单奖励尚未履约时不进入抵扣上限。',
    ])
    add('h3', '4.2.3 订单抵扣与积分商城')
    add('p', '结算页根据 pointsPerYuan 与 maxDiscountRate 计算允许抵扣的整数倍积分，默认选择可用上限，并允许切换纯现金。服务器重新核对积分步长、实付金额和抵扣比例；余额不足等后续失败会回滚扣分。默认策略为 100 分抵 1 元、最高抵扣 20%，具体数值可由运营配置修改。')
    report.figure('diag-order-activity.png', '结算中积分抵扣与钱包扣款的服务端协作')
    report.figure('diag-points-mall-sequence.png', '积分商城库存、扣分与地址快照事务')
    add('p', '商城兑换先检查请求幂等与地址归属，再以 enabled 且 stock 大于零的条件更新扣减库存，随后消费积分并保存兑换记录。商品名称与收货信息保存为快照，避免后续地址修改影响历史记录。积分不足、商品下架或地址不属于当前用户时应整体失败，不能留下仅扣库存或仅扣积分的中间状态。')
    report.figure('ui-local-mall-redemption.png', '本机真实环境：兑换记录含商品、扣除积分与地址快照')
    add('h2', '4.3 会员、生日奖励与组合促销')
    add('p', '为了把钱包额度与积分规则连起来，我们实现了普通、白银、黄金和钻石四个等级，并提供购卡、抽奖、生日奖励和组合促销入口。管理员可以调整价格、额度、倍率和次数。我们把默认参数集中列在附录 D，正文结合操作流程说明权益何时生效。')
    report.figure('diag-loyalty-promotion-activity.png', '购卡续费、抽奖与组合促销流程')
    add('h4', '购卡与续费')
    add('p', '购卡由钱包向平台账户付款，不能透支。成功后更新等级与到期时间，续费从有效截止时间顺延；等级礼通过领取记录去重。余额不足则付款、会员状态和奖励同时回滚，防止未付款提前取得信用权益。')
    report.pair('ui-detail-membership-purchase.png', '本机真实环境：升级黄金会员后的等级与到期时间', 'ui-local-membership-lottery.png', '本机真实环境：第二次抽奖命中 100 积分')
    add('h4', '抽奖与活动匹配')
    add('p', '抽奖先锁定用户会员档案，按自然月统计已抽次数，再依据万分比奖池选取结果。重复请求不应消耗第二次机会。组合促销同时匹配时间、金额区间、会员等级与指定商品；多个活动命中时使用最高优先级规则。积分事件保存发生时刻，但规则和会员配置在消费时读取，尚未为营销配置建立完整历史版本。')
    report.pair('ui-home-promotions.png', '首页展示本次新增促销入口', 'ui-promotions-catalog.png', '活动规则与可购买商品展示')
    add('p', '生日首次绑定后限制随意修改，年度奖励通过唯一领取记录去重；临期积分提醒按用户与批次去重，发送站内通知。此类扩展体现可配置规则的复用，同时引入日期边界，测试需覆盖会员到期、跨月配额和临期提醒重复扫描。')
    add('h2', '4.4 版本化缓存与可靠异步处理')
    add('h3', '4.4.1 积分缓存与事务时机')
    add('p', '我们通过 PointsQueryService 实现 Cache-Aside 查询，并在缓存键中同时加入用户版本与策略版本。积分变更注册 afterCommit 回调，数据库提交成功后才递增版本；写缓存前再核对版本。联调时，我们重点检查提交前、提交后和 Redis 不可用三种情况，避免把缓存命中率当作一致性结论。')
    report.figure('diag-redis-cache-aside.png', '缓存命中、数据库回退与事务后版本失效')
    add('p', '积分快照 TTL 最长 30 秒，且不晚于最近批次到期时刻；策略缓存最长 5 分钟。Redis 不可用时直接查询数据库，写后失效失败时等待 TTL 刷新。因此缓存展示存在有限陈旧窗口，尤其在中间件故障或日期切换时更应以服务器结算为准，不能宣称缓存与数据库始终严格同步。')
    add('h3', '4.4.2 Outbox、消息确认与数据库回退')
    add('p', '订单事务中写入 points_event，调度器取出到期事件，通过持久化交换机和队列发送编号，并等待发布确认。消费者加锁回查事件；成功时在同一事务中落分并标为 DONE。消费异常记录错误与重试次数，达到限制后进入 FAILED，管理员可以人工重试。非法消息或拒绝重入的消费消息送入死信队列。')
    report.figure('diag-rabbitmq-outbox-topology.png', '发布确认、死信与数据库重试协作')
    add('p', '发布异常后 30 秒内停止反复连接 RabbitMQ，并由数据库消费者处理待办事件。发布成功而进程在更新状态前退出，仍可能造成重复投递，因此最终防重位于数据库事件状态及积分业务键。该方案采用至少一次处理配合幂等记账，目标是故障后可追踪、可重试，而非依赖消息队列保证唯一投递。')
    report.detail('ui-detail-outbox.png', '运营端积分事件状态局部放大', [
        '**状态可观察。** 管理员能查看业务键、状态、尝试次数与错误摘要。',
        '**重试有边界。** 手动重试针对 FAILED 事件，修复原因后再恢复处理；已完成事件不应重新发放奖励。',
    ], side='right', ratio=0.56)
    add('h2', '4.5 API 监控统计与告警扩展')
    add('h3', '4.5.1 请求采集与完整秒窗口')
    add('p', '我们在 ApiMetricsFilter 中记录请求结束时的 HTTP 方法、路由模板、响应状态和耗时。不同资源编号归并到同一模板，未匹配路径归入 UNMATCHED，未知方法归为 OTHER。耗时使用 System.nanoTime 计算，使时间差不依赖系统墙上时钟的调整。')
    report.figure('diag-monitoring-pipeline.png', '请求采集、窗口统计、告警与看板流水线')
    add('p', '每个路由使用时间桶保存请求数、错误数和耗时。假设当前秒编号为 t，TPS 取 t−1，趋势依次读取 t−60 至 t−1；平均延迟为窗口总耗时除请求数，错误率为窗口 HTTP 错误数除请求数。累计请求和累计错误另行保存，不随窗口过期清零。无请求时各窗口均值返回零。')
    report.method('backend/src/main/java/elm_bk/monitoring/ApiMetrics.java', 'snapshots')
    add('h3', '4.5.2 阈值、冷却与通知通道')
    add('p', 'MonitoringService 定期将指标快照交给各 AlertCondition，实际值严格大于阈值时才触发。规则可以精确匹配接口或使用全局通配符，同一接口与指标在冷却期内不重复告警。默认条件包括 TPS、HTTP 错误率和平均延迟；默认通道包括日志、管理员站内信与 SMTP 邮件。')
    report.pair('diag-monitoring-class.png', '告警条件与通知通道扩展接口', 'ev-smtp-alert-mail.png', '历史 SMTP 告警证据排版图')
    add('p', '通道异常分别捕获，能够避免一个通道抛错直接跳过其余通道，但发送仍在评估调用内顺序执行。慢 SMTP 会延迟后续通知与下一轮评估，因此这里属于异常隔离，不能表述为所有通道均具备独立异步线程。告警记录最近保留 200 条，指标和历史在进程重启后清空。')
    add('h3', '4.5.3 独立 SimpleHttpServer 与可视化')
    add('p', 'SimpleHttpServer 使用 JDK HttpServer，默认绑定回环地址的 8888 端口，由两个守护线程提供 /apistat HTML 与 /apistat/data JSON。页面定时拉取快照，展示累计值、接口表、60 秒趋势和告警历史。配置变更经带管理员权限的业务接口执行，独立页面承担只读展示。')
    report.figure('ui-local-apistat-alert.png', '本机真实环境：/apistat 告警记录')
    report.figure('ui-local-monitor-alerts.png', '本机真实环境：运营中心告警规则与最近告警')
    report.detail('ui-detail-monitor-alert.png', '告警记录局部放大', [
        '**读数需结合时间。** 瞬时 TPS 是上一完整秒完成量，静默后归零，而累计请求保留。',
        '**图表不是容量结论。** 此处截图用于说明监控展示与阈值触发，不能据其推导系统吞吐上限或并发承载能力。',
    ], ratio=0.58)
    add('h2', '4.6 运营配置与四端验收入口')
    add('p', '运营中心分组维护钱包策略、积分规则、商城商品、异步事件和监控规则，会员运营页维护权益、奖池、促销与通知设置。把策略集中到可配置入口后，教师验收可通过修改门槛、积分比例或告警阈值观察后续请求效果，避免仅查看静态页面。')
    report.pair('ui-live-admin-wallet.png', '本轮 H2 演示：钱包策略完整配置', 'ui-admin-evolution-points.png', '历史截图：积分抵扣与获分规则配置')
    report.pair('ui-live-outbox.png', '本轮 H2 演示：DONE 与 PENDING 事件', 'ui-live-admin-monitor.png', '本轮 H2 演示：监控统计与规则配置')
    report.pair('ui-admin-loyalty-promo.png', '历史截图：组合促销维护页面', 'ui-live-expiry-warning.png', '本轮 H2 演示：临期积分提醒配置')
    add('p', '本轮正文优先使用本机真实环境的 33 张浏览器截图，覆盖充值返利与提现回收、两种结算状态、同订单冻结与解冻、取消退款、积分商城兑换、会员购卡抽奖与生日去重、监控告警三通道；这些截图来自 Docker Compose 中的 MySQL、Redis、RabbitMQ 与 Mailpit。运营配置页仍保留 H2 演示图，并在图题中注明环境；两类图分别记录在 local-capture.json、live-capture.json 与 figure-provenance.json，不能用其中一类替代另一类结论。')
    return report.blocks
