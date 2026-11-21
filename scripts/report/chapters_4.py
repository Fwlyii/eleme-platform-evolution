from pathlib import Path


def build_chapter_4(ROOT: Path, DIAG: Path, SCRN: Path, source_method):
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

    add(("h1", "第 4 章 核心模块详细实现"))

    # =========================================================================
    # 4.1 虚拟钱包模块
    # =========================================================================
    add(("h2", "4.1 虚拟钱包模块：DDD 充血模型与并发账务实现"))

    add(("h3", "4.1.1 充血领域模型 VirtualWallet 的封装"))
    add(("p", "按照任务书的设计要求，虚拟钱包在 Service 层采用基于 DDD 的充血模型开发：`WalletController` 继续负责暴露 REST 接口与角色归属校验，`WalletRepository` 负责带悲观锁的 SQL 读写与流水持久化，而原本在传统贫血开发模式里散落在 Service 层的充值返利、提现回收、消费透支、冻款解冻、逾期计息和先息后本还款逻辑，全部内聚到领域类 `VirtualWallet` 内部（核心类结构见图 4-1）。"))
    fig(DIAG / "diag-wallet-class.png", "图 4-1 虚拟钱包模块 DDD 充血模型类结构图", 5.8)

    add(("p", "`VirtualWallet` 内部维护了八个核心状态字段：钱包主键 `id`、可用总余额 `balance`（含尚未消费的奖励金）、商家待结算冻结货款 `frozen`、充值获赠的不可提现奖励金 `bonus`、当前未还透支本金 `debt`、按 8 位小数精度累积的逾期利息 `interest`，以及首次欠款日 `debtSince` 和最近计息日 `interestDate`。每次调用领域方法改变金额后，末尾都会强制调用私有的 `verify()` 自检方法，校验所有金额非负且恒满足 `bonus <= balance`。一旦哪一步算式写漏了导致奖励金大于总余额或者扣成了负数，领域对象当场就会抛出 `IllegalStateException` 触发事务回滚，从领域层内部锁死了坏账落库的可能。"))

    add(("h3", "4.1.2 充值返利与提现按比例回收防套利算式"))
    add(("p", "在推敲充值与提现规则时，我们一开始试过最简单的写法：充满 1000 元送 100 元，提现统一扣 10% 手续费。但拿纸笔推演了一组数字就发现了漏洞——假如管理员在节假日把充值赠送调成 20%（充 1000 送 200，账面 1200），而提现手续费只有 5%，那用户充进来立刻全额提走就能净赚 140 元。为了从机制上堵死“即充即提”的套利空间，我们在 `VirtualWallet` 里把规则拆成了两条硬约束（活动流程与透支状态机见图 4-2、图 4-3）："))
    fig_pair(
        DIAG / "diag-wallet-recharge-withdraw-activity.png", "图 4-2 充值返利与提现按本金比例回收奖励活动图",
        DIAG / "diag-wallet-overdraft-state.png", "图 4-3 会员透支免息期、8 位精度计息与先息后本状态流转",
    )

    add(("p", "第一，账户的可提现本金严格定义为 `principal = balance - bonus`，冻结货款 `frozen` 和奖励金 `bonus` 一律不允许直接提现或拿来还债。第二，当用户从可提现本金里提走 `amount` 元时，除了按费率向上取整扣除手续费 `fee = ceil(amount * withdrawalFeeRate)`（实际到账 `received = amount - fee`）之外，系统还会按本次提现占可提本金的比例，把还没花掉的奖励金同步收回：`reclaimed = min(bonus, ceil(bonus * amount / principal))`；而在点餐消费 `pay` 时，则优先消耗 `bonus`（`usedBonus = min(amount, bonus)`），引导用户把奖励金真正花在平台订单上。表 4-1 用一组连续六步的真实账务演练（默认参数：满 `1000` 赠 `10%`、提现费率 `10%`、白银会员额度 `1000` 元、免息期 `30` 天、逾期日利率 `0.0005`）完整展示了各字段的联动变化。"))

    add(("compact_table",
         ["步骤与业务动作", "买家 `balance` / `bonus`", "可提本金 `principal`", "买家 `debt` / `interest`", "商家 `frozen` / `balance` 与说明"],
         [
             ["1. 初始充值 `1000.00` 元", "`1100.00` / `100.00`", "`1000.00`", "`0.00` / `0`", "达门槛获赠 `100.00` 元奖励金，可提本金仍为 `1000.00` 元"],
             ["2. 下单消费 `60.00` 元并收货", "`1040.00` / `40.00`", "`1000.00`", "`0.00` / `0`", "优先消耗 `60.00` 元 `bonus`；支付时入商家 `frozen`，收货后转商家 `balance`"],
             ["3. 申请提现 `500.00` 元", "`520.00` / `20.00`", "`500.00`", "`0.00` / `0`", "提走一半本金，按 `50%` 比例回收 `20.00` 元 `bonus`；扣手续费 `50.00`，实到 `450.00`"],
             ["4. 白银会员下单 `720.00` 元", "`0.00` / `0.00`", "`0.00`", "`200.00` / `0`", "先扣完剩余 `520.00`（含 `20.00` 奖励金），不足 `200.00` 启用会员透支并记借单，商家 `frozen +720.00`"],
             ["5. 满 30 天免息期后逾期 10 天", "`0.00` / `0.00`", "`0.00`", "`200.00` / `1.00000000`", "第 31~40 天按 `200 * 0.0005 * 10 = 1.00` 元累加逾期利息，`interestDate` 推进至当日"],
             ["6. 充值 `300.00` 后还款 `201.00`", "`99.00` / `0.00`", "`99.00`", "`0.00` / `0`", "未满 1000 无赠金；先核销 `1.00` 利息再清偿 `200.00` 本金，清空 `debtSince` 重置免息周期"],
         ],
         "表 4-1 虚拟钱包充值返利、按比例回收、担保冻结与透支计息六步对账演练"))

    add(("code",
         "VirtualWallet.java — 充值返利、提现回收、透支支付与逾期计息核心领域方法",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/wallet/domain/VirtualWallet.java", m)
                     for m in ["recharge", "withdraw", "pay", "accrueInterest", "repay"])))

    add(("h3", "4.1.3 双钱包固定锁序转账、货款冻结与透支计息"))
    add(("p", "订单支付需要把资金从顾客钱包转入商家钱包，这里最容易踩的并发坑是**死锁**与**重复扣款**。如果在高并发下两个请求以相反顺序去锁两个钱包行，MySQL InnoDB 就会报死锁回滚。为此，`WalletRepository.lockPair(first, second)` 专门使用了一条带主键排序的悲观锁查询：`SELECT * FROM virtual_wallet WHERE id IN (?,?) ORDER BY id FOR UPDATE`。不管谁是付款方、谁是收款方，数据库永远先锁 `id` 小的那一行、再锁 `id` 大的那一行，从底层数据库加锁次序上把并发互转的环形等待彻底消除。"))
    add(("p", "拿到双账户行锁之后，`WalletService.payOrder` 先按 `business_key = \"ORDER:\" + orderId` 锁查交易流水表：如果已经存在金额和收付方一致的流水，说明是前端网络重试，直接幂等返回；否则先触发买家钱包 `accrueInterest` 结清截至当日的应付利息，再调用 `buyer.pay(amount, creditLimit, today)` 扣款（余额不足的部分在有效会员额度内自动转为透支本金 `borrowed`，并在 `wallet_loan` 表登记一笔带免息截止日的借款单），同时调用 `seller.receiveFrozen(amount)` 把餐费记入商家钱包的 `frozen` 字段，最后插入一条状态为 `FROZEN` 的单行双账户流水（完整时序见图 4-4，服务编排源码见代码 4-2）。"))
    fig(DIAG / "diag-wallet-sequence.png", "图 4-4 订单双钱包原子支付、商家货款冻结、收货解冻与取消退款时序图", 6.0)
    add(("code",
         "WalletService.java — 双账户有序加锁支付、收货解冻与取消退款实现",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/wallet/service/WalletService.java", m)
                     for m in ["payOrder", "completeOrder", "refundOrder"])))

    add(("p", "在透支计息细节上，我们特意把 `virtual_wallet.interest` 字段定为 `DECIMAL(18,8)`（8 位小数中间精度）。原因很实际：假如用户透支 `15.00` 元，逾期日利率 `0.0005`，每天产生的利息是 `0.0075` 元；要是每次查询快照做日结时都直接四舍五入到分，要么多收用户的钱，要么不到一分钱被抹零（我们在 `VirtualWalletTest.frequentQueriesDoNotEraseFractionalAccruedInterest` 中专门写了单测防这个坑）。现在内部用 8 位小数逐日精确累加，对外展示和 `repay` 还款时通过 `getInterest()` 按 `RoundingMode.DOWN` 截取到分；当订单发生取消退款时，`buyer.refund` 也会优先冲减该笔订单借出的未还本金 `borrowed`，并同步核减 `wallet_loan.outstanding`，不会让用户“退了订单却还背着透支债”。"))
    add(("p", "顾客端与商家端钱包的真实运行效果如图 4-5 至图 4-10 所示：顾客可以从“钱包与优惠”总入口进入钱包主页，查看实时余额、奖励金占比、会员可用透支额度及逾期利息，在线完成满额返利充值、带手续费与奖励回收实时预估的提现、以及透支借款单筛选与还款；商家登录店铺后台则能清晰区分“可提现营业余额”与“待顾客收货解冻货款”，并在订单完成后发起经营款提现。"))
    fig_trio(
        SCRN / "ui-assets-hub.png", "图 4-5 顾客端“钱包与优惠”聚合入口",
        SCRN / "ui-wallet-customer.png", "图 4-6 顾客端钱包首页余额与透支额度面板",
        SCRN / "ui-wallet-recharge-done.png", "图 4-7 充值满 1000 元自动获赠 100 元奖励金",
    )
    fig_trio(
        SCRN / "ui-wallet-withdraw-preview.png", "图 4-8 提现页面实时提示手续费与回收奖励金",
        SCRN / "ui-wallet-overdraft-repay.png", "图 4-9 会员透支借款明细与先息后本还款交互",
        SCRN / "ui-wallet-merchant.png", "图 4-10 商家端店铺钱包冻结货款与可提余额页",
    )

    # =========================================================================
    # 4.2 积分账务与积分商城
    # =========================================================================
    add(("h2", "4.2 积分账务与积分商城：FIFO 批次有效期管理"))

    add(("h3", "4.2.1 账户行锁、存量迁入与双重过期清理"))
    add(("p", "积分模块比普通余额难写的地方在于“同一用户的积分是由很多笔不同时间到期的批次拼起来的”。如果只维护一个总分，根本算不清哪几分该在今天半夜作废。为此我们在 `points` 模块里建立了以 `points_account` 为锁锚点、`points_batch` 为可用批次、`points_frozen_reward` 为待收货冻结批次、`points_allocation` 为消费溯源明细的四表账务结构（核心类图见图 4-11）。"))
    fig(DIAG / "diag-points-class.png", "图 4-11 积分账务、积分商城与会员营销协同类图", 5.8)

    add(("p", "`PointsService` 里所有读写积分的入口第一行都会先调 `lockAndExpire(userId)`。这个方法一口气干了三件事：第一，通过 `INSERT ... ON DUPLICATE KEY UPDATE` 确保 `points_account` 行存在并执行 `SELECT ... FOR UPDATE` 拿到该用户的排他锁，顺手把 1.0 老表 `user_asset.points` 里残留的历史积分一次性迁入为有效期 30 天的 `LEGACY` 批次（同时用条件更新把旧字段清零，高并发下也绝不会重复迁入）；第二，扫描该用户所有 `remaining > 0` 的批次，凡是 `expires_at <= now` 的当场扣减清零并记一条 `EXPIRE` 流水；第三，同样检查 `points_frozen_reward` 里超期的冻结批次并予以作废。除了读写时懒清理之外，后台 `PointsScheduler.expire()` 还会每 60 秒主动扫描一次存在到期批次的用户做兜底清理（图 4-13），确保哪怕用户长期不打开积分页，过期积分也能准时出账。"))

    add(("h3", "4.2.2 订单奖励冻结、FIFO 临期优先抵扣与退款不延寿"))
    add(("p", "针对任务书特别强调的“优先选择临近过期的积分使用”，我们在 `PointsRepository.batches(userId)` 查询中固定按 `WHERE user_id=? AND remaining>0 ORDER BY expires_at, id FOR UPDATE` 排序返回批次列表。当顾客在结算页选择使用积分抵扣餐费时（活动流程见图 4-12），`PointsService.useForOrder` 先校验积分数量是否为兑换比例 `pointsPerYuan`（默认 100）的整数倍，且折算金额不超过实付额的 `maxDiscountRate`（默认 20%）；通过后进入 `consume` 循环，从到期时间最早的批次开始逐批扣减 `remaining`，每扣一批就往 `points_allocation` 写一条 `(user_id, reference_key, batch_id, points)` 溯源记录。"))
    fig_pair(
        DIAG / "diag-points-fifo-activity.png", "图 4-12 积分批次 FIFO 临近过期优先扣减与原效期回退活动图",
        DIAG / "diag-points-expiry-activity.png", "图 4-13 积分懒过期清理、定时扫描与临期预警活动图",
    )

    add(("p", "这套 `points_allocation` 溯源表在订单取消退款时发挥了关键作用。如果退款时偷懒直接给用户新发一批 30 天有效期的积分，用户只要在积分快过期的最后一天随便下一单再秒退，就能把快作废的积分白白续命 30 天。而在我们的 `refundOrder` 实现里（代码 4-3），系统顺着 `ORDER:{orderId}` 查出当初扣减过的每一个 `batch_id` 及其原 `expires_at`：只有当 `batch.expiresAt().isAfter(LocalDateTime.now())` 时才把分数加回原批次，原到期日一秒不变；如果退款那一刻原批次已经过了有效期，这部分积分就不再恢复，同时在 `REFUND` 审计流水里如实记录实际退回分值。表 4-2 演示了跨两个不同到期日批次扣减并在其中一个批次过期后发生退款的精确账务过程。"))

    add(("compact_table",
         ["时序阶段", "批次 B1（明日到期）", "批次 B2（30 天后到期）", "冻结表 `points_frozen_reward`", "操作溯源与账面可用总分"],
         [
             ["1. 初始入账（签到 + 历史）", "`remaining = 40`", "`remaining = 160`", "`0`", "两笔可用批次共 `200` 分，B1 临近过期排在最前"],
             ["2. 下单支付抵扣 `100` 分（实付 `35` 元）", "`remaining = 0`（扣 40）", "`remaining = 100`（扣 60）", "新增 `ORDER_REWARD:9`（`35` 分）", "`points_allocation` 记 `(B1,40)` 与 `(B2,60)`；可用 `100` 分、冻结 `35` 分"],
             ["3. 分支 A：次日 B1 未过期时取消订单", "`remaining = 40`（原效期恢复）", "`remaining = 160`（原效期恢复）", "`ORDER_REWARD:9` 被 `REVOKE` 删除", "两批次均未超期，完整退回 `100` 分且原 `expires_at` 不变；可用回到 `200` 分"],
             ["4. 分支 B：次日 B1 已过期后取消订单", "`remaining = 0`（已过效期不复活）", "`remaining = 160`（恢复 60 分）", "`ORDER_REWARD:9` 被 `REVOKE` 删除", "B1 的 `40` 分因超期自然作废，仅退回 B2 的 `60` 分；可用变为 `160` 分"],
             ["5. 分支 C：正常配送并确认收货", "`remaining = 0`", "`remaining = 100`", "解冻转入新批次 B3（`+35` 分）", "`UNFREEZE` 将冻结奖励正式迁入 `points_batch`；可用变为 `135` 分"],
         ],
         "表 4-2 多批次积分 FIFO 临期优先抵扣、支付奖励冻结与退款不延寿账务推演"))

    add(("code",
         "PointsService.java — 订单积分整步长抵扣、FIFO 批次扣减与原效期退款实现",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/points/service/PointsService.java", m)
                     for m in ["useForOrder", "consume", "refundOrder", "settleReward"])))

    add(("h3", "4.2.3 积分商城防超卖兑换与收货地址快照"))
    add(("p", "除订单抵扣外，顾客还可以在积分商城消耗积分兑换实物礼品。为了防止热门商品在最后一件库存时被并发请求超卖，`PointsMallService.redeem`（时序见图 4-14，源码见代码 4-4）把幂等检查、地址归属核验、条件扣库存与 FIFO 扣积分放进了同一个本地事务：先校验 `(user_id, request_key)` 是否已兑换过；再核对所选 `addressId` 确实属于当前登录顾客且未被软删除；随后执行条件更新 `UPDATE points_product SET stock = stock - 1 WHERE id = ? AND enabled = TRUE AND stock > 0`——利用 MySQL 行级写锁保证库存归零时更新行数为 `0` 并立即抛异常回滚；扣减库存成功后调用 `points.consume` 扣除对应积分，并将商品名称与“姓名 + 电话 + 详细地址”拼接成不可变文本快照写入 `points_redemption`，避免日后用户修改或删除地址簿导致历史兑换记录失真。"))
    fig(DIAG / "diag-points-mall-sequence.png", "图 4-14 积分商城并发防超卖扣库存与地址快照兑换时序图", 5.8)
    add(("code",
         "PointsMallService.java — 积分商城原子扣库存、地址归属校验与快照兑换",
         source_method("backend/src/main/java/elm_bk/points/service/PointsMallService.java", "redeem")))

    add(("p", "顾客端积分中心、每日签到批次列表、积分商城兑换以及订单结算页默认最大可用积分抵扣与切换纯现金支付的对比运行界面如图 4-15 至图 4-19 所示。"))
    fig_trio(
        SCRN / "ui-points-center.png", "图 4-15 顾客端积分中心（可用/冻结/临期概览）",
        SCRN / "ui-points-checkin-batches.png", "图 4-16 每日签到入账与各批次到期时间明细",
        SCRN / "ui-points-redeem-done.png", "图 4-17 积分商城礼品列表与收货地址选择界面",
    )
    fig_pair(
        SCRN / "ui-checkout-points-wallet.png", "图 4-18 结算页默认按整步长启用最高可用积分抵扣",
        SCRN / "ui-checkout-cash-only.png", "图 4-19 结算页手动关闭积分抵扣切换纯钱包/现金支付",
    )

    # =========================================================================
    # 4.3 会员权益与组合营销模块
    # =========================================================================
    add(("h2", "4.3 会员权益、月度抽奖与多条件组合促销实现"))
    add(("p", "为了让虚拟钱包透支额度和积分获取规则形成有机联动，我们在 `loyalty` 包里实现了四级会员体系（`NORMAL`、`SILVER`、`GOLD`、`DIAMOND`）、月度概率转盘抽奖、多条件组合积分促销以及生日与临期提醒功能（核心流程见图 4-20，默认四级会员参数对比见表 4-3）。"))
    fig(DIAG / "diag-loyalty-promotion-activity.png", "图 4-20 付费会员购卡续费、月度配额抽奖与组合促销匹配活动图", 5.8)

    add(("compact_table",
         ["会员等级", "购卡价格（30 天）", "钱包可透支额度", "消费积分倍率", "开通礼 / 月度抽奖 / 互动与生日积分"],
         [
             ["普通用户（`NORMAL`）", "免费默认等级", "`0.00` 元", "`0.1` 倍", "开通礼 `0` 分 / 月度抽奖 `0` 次 / 互动 `0` 分 / 生日 `20` 分"],
             ["白银会员（`SILVER`）", "`9.90` 元", "`1000.00` 元", "`0.5` 倍", "首次升级 `100` 分 / 每月 `1` 次抽奖 / 互动 `5` 分 / 生日 `50` 分"],
             ["黄金会员（`GOLD`）", "`29.90` 元", "`5000.00` 元", "`1.0` 倍", "首次升级 `200` 分 / 每月 `2` 次抽奖 / 互动 `10` 分 / 生日 `100` 分"],
             ["钻石会员（`DIAMOND`）", "`59.90` 元", "`10000.00` 元", "`1.5` 倍", "首次升级 `300` 分 / 每月 `3` 次抽奖 / 互动 `15` 分 / 生日 `200` 分"],
         ],
         "表 4-3 四级会员默认价格、透支额度、消费积分倍率与专属权益参数表（支持后台在线调整）"))

    add(("p", "在会员购买与升级逻辑中（`MembershipPurchaseService.purchase`），顾客通过钱包余额向平台账户 `PLATFORM` 支付对应档位费用（禁止向低等级降购，且购卡不允许动用透支额度，避免“空手借钱买会员再套更大透支额”）。如果用户当前会员尚未到期，续费或升级会在原截止时间基础上顺延 30 天，同步刷新 `user_asset.membership_expire` 与 `loyalty_profile.membership_level`；每个高等级首次激活时，通过 `loyalty_reward_claim` 唯一主键防重发放一次性升级积分礼。"))
    add(("p", "月度会员抽奖（`MembershipService.draw`）重点防的是并发连点超抽。抽奖开始时先按 `user_id` 悲观锁住 `loyalty_profile` 行，再统计当前自然月 `yyyy-MM` 在 `points_lottery_draw` 表里的已抽次数是否达到当前等级的月度上限。奖池概率采用万分比整数（`probabilityBps` 总和 `10000`）配置，既支持固定积分奖，也支持“当前可用积分翻倍”（仅对当前未冻结的可用积分翻倍，单次封顶 `1,000,000` 分）。"))
    add(("p", "在异步事件消费端，`PointsEventService.process`（代码 4-5）与 `MarketingService.orderPoints` 共同完成了全渠道积分结算：当事件类型为 `LIKE`、`COLLECT`、`REPAY` 时，转交会员服务按店铺/还款单去重发放会员行为积分；当事件为订单奖励 `ORDER_REWARD:{orderId}` 时，先加锁回查 `orders` 当前状态——若订单已取消或已退款则直接结案不发分，若正常有效则匹配最高优先级的 `PointsRule` 并结合 `MarketingService.orderPoints` 叠加上会员等级倍率与多条件组合促销 `multiplier` 倍率，最后根据订单是否已确认收货（`order_state == 7`）决定直接发入可用批次还是先存入 `points_frozen_reward` 冻结表。"))
    add(("code",
         "PointsEventService.java & MarketingService.java — 异步积分事件状态甄别与组合促销倍率计算",
         "\n\n".join([
             source_method("backend/src/main/java/elm_bk/points/service/PointsEventService.java", "process"),
             source_method("backend/src/main/java/elm_bk/loyalty/service/MarketingService.java", "orderPoints"),
         ])))

    add(("p", "此外，顾客可以在会员中心首次绑定个人生日（绑定后锁定不可随意修改刷分），生日当天可手动领取或由 `LoyaltyScheduler.birthdays()` 自动发放年度生日积分；而 `LoyaltyNotificationService.warnExpiring()` 则按后台设定的提前天数扫描临近过期批次，通过 `points_expiry_notice(user_id, batch_id)` 联合主键去重，给顾客推送一次性 `type = 6` 站内提醒消息。相关前端运行实景见图 4-21 至图 4-25。"))
    fig_trio(
        SCRN / "ui-membership-lottery.png", "图 4-21 会员中心等级权益续费与月度转盘抽奖",
        SCRN / "ui-membership-birthday.png", "图 4-22 个人生日首次绑定与年度生日积分领取",
        SCRN / "ui-customer-notifications.png", "图 4-23 顾客消息中心收到的积分临近过期站内信",
    )
    fig_pair(
        SCRN / "ui-home-promotions.png", "图 4-24 首页顶部实时展示进行中的积分促销横幅",
        SCRN / "ui-promotions-catalog.png", "图 4-25 促销活动专区规则说明与指定菜品直购入口",
    )

    # =========================================================================
    # 4.4 缓存与异步消息模块
    # =========================================================================
    add(("h2", "4.4 版本化 Redis 缓存与 RabbitMQ 事务发件箱实现"))
    add(("p", "顾客每打开一次个人中心、积分页或结算页，前端都会高频请求 `/api/v1/points/me` 查询积分余额与抵扣规则。为了减轻 MySQL 行锁与聚合查询压力，同时绝不让缓存返回“已经过期或刚刚花掉的假积分”，我们在 `PointsCache` 与 `PointsQueryService` 中实现了一套**双版本号键 + 事务提交后递增 + 最早到期短 TTL 封顶**的 Cache-Aside 机制（代码 4-6）。"))
    add(("code",
         "PointsCache.java — 基于事务提交后回调与最短批次寿命封顶的版本化缓存",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/points/cache/PointsCache.java", m)
                     for m in ["put", "evict", "evictPolicy", "afterCommit"])))

    add(("p", "这套缓存有三个非常关键的一致性细节：第一，缓存 Key 不是写死的 `points:account:{userId}`，而是拼上了用户账务版本号与全局策略版本号：`points:account:{userId}:{userVer}:{policyVer}`。当管理员在后台修改积分抵扣比例时，只需调 `evictPolicy()` 把 `points:policy:version` 自增 1，全站所有用户的旧缓存键立刻集体失效，连全库 `SCAN` 删 Key 都省了。第二，所有写积分操作调用 `cache.evict(userId)` 时，并不在未提交的事务中途去改 Redis，而是通过 `TransactionSynchronizationManager.registerSynchronization` 把 `INCR` 动作挂到 `afterCommit()` 阶段执行；并且读请求 `put` 回填缓存前还会复核一遍当前版本号未发生变化，彻底挡住了“旧读晚于新写提交回填脏数据”的并发竞态。第三，写入缓存时的 TTL 取 `30 秒` 与“名下所有未过期批次距离 `expiresAt` 剩余秒数最小值”中的较小者——哪怕某个批次只剩 4 秒就要过期，缓存也最多存活 4 秒就会自然消失，绝不会替临期积分多续一秒钟命。"))
    add(("p", "在异步消息投递侧，`PointsMessageBridge`（代码 4-7）将本地事务发件箱 `points_event` 与 RabbitMQ 持久化直连交换机 `eleme.points.events`（路由键 `award` -> 主队列 `eleme.points.awards`，异常拒绝自动转死信队列 `eleme.points.failed`）衔接起来。发送端在 `rabbit.invoke` 内开启 `waitForConfirmsOrDie(3000)` 同步等待 Broker 确认落盘，确认成功后才调 `events.published(id)` 将数据库扫描时间推后 30 秒；一旦 Broker 不可达或确认超时，立即设置 `retryAfter = now + 30000` 打开 30 秒轻量熔断窗，期间 `PointsScheduler` 不再阻塞等待超时连接，直接走本地事务调 `processor.process(id)` 把积分算完入账。"))
    add(("code",
         "PointsMessageBridge.java — 带发布确认、30 秒断连熔断与死信拒绝的消息桥接器",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/points/messaging/PointsMessageBridge.java", m)
                     for m in ["publish", "consume"])))

    # =========================================================================
    # 4.5 API 监控告警与独立 SimpleHttpServer
    # =========================================================================
    add(("h2", "4.5 可扩展 API 监控告警与独立 SimpleHttpServer 实现"))
    add(("p", "第四项任务参照《设计模式之美》为前后端 `/api/*` 接口构建监控告警体系，并内嵌独立的 `SimpleHttpServer`（默认 `http://127.0.0.1:8888/apistat`）。我们将整条监控链路切分为“路由归一化采集 — 60 秒已完成自然秒滑窗聚合 — 开闭原则规则评估与多通道分发 — 独立双守护线程 HTTP 看板”四个层次（类结构与流水线见图 4-26、图 4-27，各指标与组件边界见表 4-4）。"))
    fig_pair(
        DIAG / "diag-monitoring-class.png", "图 4-26 API 监控指标、评估条件、通知通道与 HTTP 服务类图",
        DIAG / "diag-monitoring-pipeline.png", "图 4-27 请求采集、60 秒时间桶聚合、多通道告警与独立看板架构",
    )

    add(("compact_table",
         ["监控环节 / 指标", "代码实现结构与计算口径", "工程防护与扩展性设计"],
         [
             ["路由模板归一化采集", "`ApiMetricsFilter` 读取 `BEST_MATCHING_PATTERN_ATTRIBUTE`，拼合 HTTP 方法与路由模板", "将 `/business/10`、`/11` 合并统计；未匹配 404 路径统一折入 `/api/UNMATCHED`，防止随机路径打爆内存"],
             ["瞬时 / 峰值 / 平均 TPS", "`NavigableMap<Long, Bucket>` 保留 `[now-60, now)` 共 60 个已完成自然秒；瞬时取 `now-1` 桶", "剔除正在进行中的半秒钟，避免每秒初数字归零抖动；过期桶自动清理但保留全局累计总请求与总错误数"],
             ["错误率与平均延迟", "错误率 = 窗口内 `status >= 400` 次数 / 窗口总次数；延迟 = 窗口总纳秒 / `1e6` / 窗口总次数", "无流量时安全归零防除零 `NaN`；耗时采用单调时钟 `System.nanoTime()` 不受系统墙上时钟回拨干扰"],
             ["阈值评估与冷却防风暴", "`MonitoringService.evaluate()` 每秒扫描 `List<AlertCondition>`，严格大于阈值触发", "支持单接口精确规则与 `*` 全局规则；用 `ConcurrentHashMap` CAS 控制 `cooldownSeconds` 冷却期，各 `AlertChannel` 异常独立捕获"],
             ["独立 `SimpleHttpServer`", "JDK `HttpServer` 绑定 `127.0.0.1:8888`，2 个守护线程暴露 `/apistat` 与 `/apistat/data`", "与 Spring MVC / Tomcat 业务线程池隔离；仅放行 `GET` 请求并附带 `Cache-Control: no-store` 与 `nosniff` 响应头"],
         ],
         "表 4-4 API 监控采集、60 秒滑窗统计口径、告警防风暴与独立 HTTP 服务设计汇总"))

    api_lines = Path(ROOT / "backend/src/main/java/elm_bk/monitoring/ApiMetrics.java").read_text(encoding="utf-8").splitlines()
    add(("code",
         "ApiMetrics.java & MonitoringService.java — 60 秒已完成自然秒滑窗聚合与可扩展告警评估",
         "\n".join(api_lines[20:77]) + "\n\n" +
         source_method("backend/src/main/java/elm_bk/monitoring/MonitoringService.java", "evaluate")))

    add(("p", "展示端 `SimpleHttpServer`（代码 4-9）在 `@PostConstruct` 启动时一次性将类路径下的 `monitoring/apistat.html` 读入字节数组缓存，注册 `/apistat` 上下文并交由 2 个守护线程（`apistat-http`）处理，在 `@PreDestroy` 容器关闭时平滑停机释放端口。浏览器打开 `http://127.0.0.1:8888/apistat` 即可每秒拉取 `/apistat/data` 实时渲染顶部累计请求/瞬时 TPS/累计错误三张卡片、各路由 60 秒柱状趋势条以及最新 200 条告警历史（运行实景与 Mailpit 捕获的真实 SMTP 告警邮件见图 4-28 至图 4-31）。"))
    add(("code",
         "SimpleHttpServer.java — 内嵌独立端口监控 HTTP 服务生命周期实现",
         "\n\n".join(source_method("backend/src/main/java/elm_bk/monitoring/SimpleHttpServer.java", m)
                     for m in ["start", "stop"])))

    fig_pair(
        SCRN / "ui-apistat-overview.png", "图 4-28 独立监控页 /apistat 顶部汇总卡片与接口流量表",
        SCRN / "ui-apistat-chart.png", "图 4-29 /apistat 按路由模板聚合的最近 60 秒 TPS 柱状趋势与延迟",
    )
    fig_pair(
        SCRN / "ui-apistat-alerts.png", "图 4-30 /apistat 底部告警触发记录与阈值对比面板",
        DIAG / "ev-smtp-alert-mail.png", "图 4-31 压测触发阈值后 Mailpit 捕获的真实 SMTP 告警邮件",
    )

    # =========================================================================
    # 4.6 四端业务协同与运营配置中心
    # =========================================================================
    add(("h2", "4.6 四端业务协同与后台运营配置中心实现"))
    add(("p", "为了让新增的钱包、积分、会员与监控模块自然融入原有外卖业务，我们对顾客端、商家端、骑手端和管理员端做了完整的入口串联。前端所有演进接口请求统一经由 `frontend/src/services/evolutionService.js`（代码 4-10）：`apiData` 统一拆封 `HttpResult` 并在业务失败时抛出清晰提示，`requestKey()` 则利用 Web Crypto API 生成 16 字节（32 位十六进制）高强度随机串作为每次写操作的幂等请求键。"))
    add(("code",
         "frontend/src/services/evolutionService.js — 前端统一响应拆封与随机幂等键生成",
         Path(ROOT / "frontend/src/services/evolutionService.js").read_text(encoding="utf-8").strip()))

    add(("p", "在**顾客端、商家端与骑手端**主履约链路上（图 4-32 至图 4-43），顾客在店铺点餐加购、核对订单详情并用“积分抵扣 + 钱包/透支”完成付款后，商家在经营中心接单出餐，骑手在配送工作台抢单、取餐并送达，最后顾客确认收货并发表评价，整条链路把原有履约模块与新演进账本严丝合缝地扣在了一起；顾客端的店铺收藏（按登录态绑定）、个人中心、多套主题皮肤与 AI 智能点餐助手也全部保持顺畅可用。"))
    fig_trio(
        SCRN / "ui-business-detail-cart.png", "图 4-32 顾客端店铺菜单浏览与加购",
        SCRN / "ui-customer-cart.png", "图 4-33 顾客端多店铺独立购物车结算",
        SCRN / "ui-order-detail-customer.png", "图 4-34 顾客端待支付订单详情与配送地址信息",
    )
    fig_trio(
        SCRN / "ui-order-list-customer.png", "图 4-35 顾客端历史订单列表与多状态流转标签",
        SCRN / "ui-merchant-business.png", "图 4-36 商家端店铺经营中心与店铺钱包入口",
        SCRN / "ui-merchant-orders.png", "图 4-37 商家端接单制作与出餐管理",
    )
    fig_trio(
        SCRN / "ui-rider-dashboard.png", "图 4-38 骑手端待抢单与配送任务实时工作台",
        SCRN / "ui-merchant-reviews.png", "图 4-39 商家端顾客订单评价查看与互动",
        SCRN / "ui-customer-favorites.png", "图 4-40 顾客端收藏店铺列表（服务端登录态鉴权）",
    )
    fig_trio(
        SCRN / "ui-customer-profile.png", "图 4-41 顾客端个人中心与钱包优惠/主题入口",
        SCRN / "ui-customer-preferences.png", "图 4-42 顾客端主题皮肤切换与饮食偏好设置",
        SCRN / "ui-customer-aichat.png", "图 4-43 顾客端 AI 智能点餐推荐对话页",
    )

    add(("p", "在**管理员端**，除原有的用户账号启停、入驻商家管理、骑手资质审核与站内告警中心外，新增的“平台运营中心（`AdminEvolution.vue`）”与“会员与营销扩展台（`AdminLoyalty.vue`）”覆盖了全部策略热更新入口（图 4-44 至图 4-55）：管理员可以在网页上实时调整钱包返利门槛与逾期日息、修改积分抵扣比例、增删获分规则与积分商城商品、查看 Outbox 异步事件列表并一键重试失败事件、在线配置 API 告警阈值与邮件策略、以及调整四级会员权益、万分比抽奖奖池、临期预警天数与多条件组合促销活动。"))
    fig_trio(
        SCRN / "ui-admin-home.png", "图 4-44 管理员后台总览与运营中心导航",
        SCRN / "ui-admin-evolution-wallet.png", "图 4-45 运营中心：钱包返利、手续费与透支参数配置",
        SCRN / "ui-admin-evolution-points.png", "图 4-46 运营中心：积分抵扣比例、获分规则与商城管理",
    )
    fig_trio(
        SCRN / "ui-admin-evolution-events.png", "图 4-47 运营中心：积分规则与兑换商品列表管理运行页",
        SCRN / "ui-admin-evolution-monitor.png", "图 4-48 运营中心：API 告警规则在线配置与监控快照",
        SCRN / "ui-admin-notifications.png", "图 4-49 管理员通知中心接收到的 API 超阈值站内信告警",
    )
    fig_trio(
        SCRN / "ui-admin-loyalty-membership.png", "图 4-50 营销后台：四级会员价格、透支额度与积分倍率",
        SCRN / "ui-admin-loyalty-lottery.png", "图 4-51 营销后台：会员月度抽奖万分比奖池配置",
        SCRN / "ui-admin-loyalty-promo.png", "图 4-52 营销后台：多条件组合积分促销活动管理",
    )
    fig_trio(
        SCRN / "ui-admin-loyalty-warnings.png", "图 4-53 营销后台：会员与通知策略配置面板",
        SCRN / "ui-admin-users.png", "图 4-54 管理员端：全站用户账号与权限治理页",
        SCRN / "ui-admin-businesses.png", "图 4-55 管理员端：入驻商家审核与经营状态管理页",
    )
    fig(SCRN / "ui-admin-riders.png", "图 4-56 管理员端：骑手实名资质审核与配送运力管理页", 4.8)

    return blocks
