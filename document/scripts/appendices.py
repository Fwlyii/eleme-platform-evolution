import re
import xml.etree.ElementTree as ET
from pathlib import Path

from report_paths import ASSETS


JAVA_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*.*?\*/', re.S)


def mask_java(text):
    return JAVA_TOKEN.sub(lambda match: ''.join('\n' if char == '\n' else ' ' for char in match.group()), text)


def closing_index(text, start, left='{', right='}'):
    depth = 0
    for index in range(start, len(text)):
        if text[index] == left:
            depth += 1
        elif text[index] == right:
            depth -= 1
            if depth == 0:
                return index + 1
    raise ValueError(f'Unbalanced source delimiter at {start}')


TABLE_DESIGN = {
    'platform_policy': ('全局策略配置与发布边界', '以文本主键区分各个策略域，policy_value 保存对应 Java record 的 JSON 表达。策略不是新增一列就能上线的新业务功能，读取方必须通过 PolicyRepository.get 指定目标类型与默认值。管理员更新先完成参数校验，再覆盖整份配置，因此应保存变更前快照以支持人工回退；监控规则生效还需替换内存列表。初始化标记也在本表，不能把 evolution_initialized 当成普通可编辑钱包参数。'),
    'virtual_wallet': ('资金聚合根与账户身份', 'owner_type 与 owner_id 联合唯一，同一用户号与店铺号不会混成同一钱包。balance 包含 bonus，所以可提现本金必须以两者之差计算；frozen 独立于 balance，不应再次加入支付能力。读取个人快照也会计息并持久化，故此查询存在受控写入和行锁。interest 为八位小数，而多数金额为两位小数，这一精度差异必须保留到 JDBC 映射与导出中。'),
    'wallet_transaction': ('单流水双账户与幂等账证', '一条记录同时保存 from_wallet_id 与 to_wallet_id，符合任务书推荐的双钱包信息单记录方案。外部充值没有平台出账钱包，提现也没有内部入账钱包，因此两侧外键允许空值。business_key 与业务类型共同编码来源，发生超时重试时先锁钱包再查对应流水。订单支付状态从 FROZEN 变为 COMPLETED 或 REFUNDED，不能把状态更新算成第二笔支付。'),
    'points_account': ('积分账户锁与用户约束', '这张表只有 user_id 并不代表遗漏余额字段：可用余额来自批次 remaining 汇总，冻结积分来自冻结奖励表汇总，账户行承担用户存在性与串行化支点。批次汇总避免同时维护可用、总分、冻结三个冗余数字后发生漂移。旧 user_asset 中的积分首次访问时迁入批次，迁移步骤必须受同一用户锁保护，否则并发首次查询会重复导入。'),
    'points_batch': ('批次有效期与最早到期优先', 'original_points 记录原始发放量，remaining 表示当前可用量，expires_at 决定其是否参与抵扣。用户与过期时间的联合索引支撑最早到期排序，相同时间用 id 打破平局。reference_key 的唯一性给奖励发放增加数据库兜底。退款不能简单生成新的三十天批次，必须通过分配表找回原批次并检查其是否仍然有效。'),
    'points_operation': ('积分审计流水与来源查询', '积分操作用带符号的 points_delta 表达变化，但冻结奖励发放记录为 EARN，解冻使用 UNFREEZE 的零净变更，撤销则使用 REVOKE。因此审计总分不能只累加正向 EARN 再忽略冻结状态。联合唯一键保证同一用户同一类型同一 reference_key 只落一次，kind 与 source 分工不同，source 来源筛选还需结合关联批次和业务键。'),
    'points_allocation': ('抵扣来源追踪与原效期退款', '联合主键允许一次订单扣减多个批次，每条 amount 是来自该批次的消费份额。取消订单时用同一 reference_key 找到所有分配记录，将尚未过期批次的已扣份额恢复。分配记录是来源依据，不是第二份可用余额。外键只指向 batch_id，用户一致性仍由仓储查询条件保证，不能因为有外键就略去 user_id 业务校验约束。'),
    'points_rule': ('获分规则版本与匹配次序', 'source 指定订单、评价或签到等来源，points_per_yuan 与 fixed_points 分别承担浮动与固定发分。查询按优先级返回后，事件处理选取第一个满足启用、起止时间与最低金额的规则，不能理解成全部规则累加。规则时间按事件 createdAt 评估，发分有效期在执行时生成，因此延迟事件与实时事件的有效期语义需要在运营解释中区分。'),
    'points_event': ('本地事务发件箱与有限重试', 'PENDING 表示待处理，DONE 表示已处理，FAILED 表示达到失败上限。实际实现没有 RETRYING 状态：失败后在未满十次时仍保持 PENDING，把 next_attempt_at 推迟五秒；达到上限转 FAILED。成功发布 MQ 后推迟三十秒再允许数据库调度兜底。人工 retry 仅将 FAILED 重置为 PENDING，重复调用已完成事件不会再次发奖。'),
    'points_product': ('兑换商品与库存竞争', '库存扣减采用带 stock>0 与 enabled 条件的原子 SQL 更新，事务受影响行数为零则业务失败，不能在 Java 中先读库存再无条件减一。商品目录和兑换历史分开，历史保留 product_name 与 points_cost 快照。因此管理员改名或改价不会改变已兑换订单内容；下架只影响新兑换，不应从历史记录中直接抹除已生成的兑换凭证。'),
    'points_redemption': ('兑换幂等凭证与地址快照', 'user_id 与 request_key 联合唯一，不同用户可以使用相同请求键。商品和地址 ID 用于定位下单对象，而 product_name、points_cost、address_snapshot 是下单时的不可变事实。校验地址归属必须发生在当前用户上下文，不能信任前端传入地址而绕过拥有者检查。重试是否代表同一意图还要比较相关参数，审计应同时保留请求与返回凭证。'),
    'loyalty_profile': ('会员等级与生日档案', '该表保存会员等级与生日，会员截止时间还通过旧资产模型读取，不能臆造本表存在 expires_at 列。activeLevel 会考虑是否到期，到期后即使数据库仍保留高等级文本，实时权益也应按普通等级解释。生日字段为 DATE，不含时刻与时区。后台修改权益表只改变策略，不直接为所有用户重新购买会员。'),
    'loyalty_reward_claim': ('自然周期去重凭证', '用户、来源与 reference_key 构成联合主键。等级赠分按会员等级生成一次性凭证，生日奖励按年度生成凭证，所以续费同等级不会反复赠送开通分。此表只是防重记录，真正积分仍落入批次与操作表。凭证插入与发分必须同事务提交，否则可能出现已领取但没到账或重复到账。'),
    'membership_purchase': ('付费会员购买的幂等结果', '用户与 request_key 标识一次购买意图，记录请求等级、实付金额与购买后到期时间。相同请求键换等级被拒绝，避免客户端错误重用键却拿到另一次购买结果。购买扣款、平台收益、激活权益与赠分都在同一事务内；购买较低有效等级实际会被拒绝，系统不采用自动保留高级权益并允许低价续费的策略。'),
    'points_frozen_reward': ('已支付待收货积分隔离', '这里的 amount 是积分数量而非货币金额，expires_at 仍然参与积分失效。支付后事件尚未消费时，页面可能暂时未显示冻结奖；收货时若事件晚到，会再次检查订单状态并直接给可用积分，不能永久卡在冻结表。取消先撤销已有冻结分，晚到的取消订单事件也会检查 payment_status 防止补发。'),
    'points_expiry_notice': ('到期提醒去重与有界扫描', '联合主键记录每个用户每个批次已提醒一次。定时查询限制五百条并按过期时间排序，插入凭证成功才写通知。默认提前三天、每六十分钟扫描，正文模板支持 points 和 expiresAt 占位符。现实现只写 notification 的六号类型站内消息，没有积分到期 SMTP 邮件发送逻辑，不能把 API 告警邮件当作此模块已有能力。'),
    'wallet_loan': ('逐笔借款明细与钱包汇总', 'payment_key 关联触发透支的订单支付，principal 与 outstanding 分别表示原始和剩余本金。借款行记录利率与到期日快照；当前汇总计息仍由 VirtualWallet 依钱包策略和 debtSince 计算，不能宣称所有历史借款均按行级快照独立计息。status 由扣减借款逻辑更新，前端展示逾期状态还会对比当前日期和 due_date。'),
    'points_lottery_draw': ('自然月配额与中奖凭证', '月度抽奖次数按 user_id 与 month_key 统计，request_key 联合唯一用于重试返回原抽奖记录。行锁用户资产将并发配额判断与写记录串行化，随机源使用 SecureRandom。中奖可能是固定积分，也可能是“可用积分翻倍”，因此不能仅查看奖名推断固定 points 值，实际发放以 points_awarded 为准。'),
    'points_promotion': ('组合条件活动与优先级', '最低会员等级、金额上下限、起止时刻、food_ids 与 enabled 共同组成活动适用条件。多活动按 priority 倒序匹配第一个有效结果，倍率与基础规则及会员每元积分参数相乘，固定奖励随后相加。空 food_ids 表示全商品；非空列表采用订单任一菜品命中即可，并不是要求订单所有菜品都在活动集合内。'),
}


API_NOTES = {
    'me': '用户身份取自 CurrentUserService，不接受客户端指定 userId。钱包快照读取会结算截至当日利息并保存；积分快照读取则会清理失效批次，缓存命中时跳过回源。验收时除了比较页面余额，还应区分响应中的政策与账户状态，不能将无借款示例当成已经验证逾期利息。',
    'transactions': 'limit 默认三十条且服务层钳制在一至一百。流水按内部 ID 倒序读取，单条中包含双钱包方向、主金额、手续费、奖励与透支来源。充值和提现可能存在空的一侧钱包，这表示外部模拟渠道而非丢失字段；付款 FROZEN 后续变为完成状态，不重复计作两笔支出。',
    'loans': '返回当前顾客钱包的逐笔借款记录。principal 与 outstanding 需要同时展示，借款归还后保留历史。前端逾期筛选以 dueDate 与当前日期推导，不能只看数据库 status 文本。若历史账户从未透支，空数组是正常业务状态，报告不得以空列表截图证明透支还款全程已经执行。',
    'recharge': '请求体必须给出 amount 和业务请求键。amount 要正数、两位分精度且不超领域限制；演示开关关闭时明确拒绝模拟充值。相同键同金额重试返回当前快照，相同键换金额被拒绝。返利按门槛和比例计算后记录 bonus，系统不连接外部银行，界面“模拟充值”应保持这一业务边界。',
    'withdraw': '提现只作用于非奖励可用本金，冻结资金不加入提现能力。到账额等于请求额减手续费，奖励回收另外从钱包余额和 bonus 同时减少。对账时应把主本金支出与奖励回收分别核算，避免只看到账金额判断余额变化。请求键按用户、操作类型和角色分区，同一操作超时需沿用原键。',
    'repay': '先锁用户资产，再按钱包修改流程行锁和查询历史幂等记录。资金仅可来自 balance-bonus；还款额不能超过待还本金与对外结算利息之和。先息后本会让借款 outstanding 的减少小于本次还款总额。成功后投递 REPAY 行为积分事件，积分入账可能稍晚于钱包响应。',
    'business': '路径 businessId 并不构成授权，控制器通过 BusinessMapper 查询店铺并检查其 userId 等于当前登录用户。BUSINESS 权限只证明身份类别，店铺所有权还必须独立验证。返回的是店铺资产，不应把用户钱包 ID 直接当成店铺 ID 使用。',
    'businessHistory': '沿用店铺归属检查并返回最近五十条流水。订单取消会同时更新付款记录状态并产生退款记录，历史列表可能出现同一订单的付款与退款两条事实。审阅时结合 orderId 和 businessKey 归组，而不是用相同 amount 判断重复入账。',
    'businessWithdraw': '请求体复用 MoneyRequest，但钱包拥有者改为 BUSINESS 和路径店铺号。冻结货款不可直接提现。商家订单完结后 balance 增加，才能通过此端点提取；应先通过订单确认收货验证解冻，再核对手续费，不能绕过业务流程直接修改 frozen。',
    'history': 'kind 与 source 可缺省或为空串，limit 默认三十并限制最高一百。积分流水 kind 实际使用 SPEND 表示消费，UNFREEZE 表示解冻，REVOKE 表示撤销；请求 DEDUCT 并不能得到同义自动转换。来源筛选与展示标签应尊重服务端真实枚举。',
    'rules': '用户端仅过滤 enabled 为真，不保证返回项在当前时刻已经开始或尚未结束；真正发奖时 PointsEventService 还按事件发生时间与最低金额筛选。后台版本则返回全部配置供维护。前端展示“规则列表”与“本事件命中的规则”是两个不同语义。',
    'checkIn': '服务端以 CHECKIN:用户号:自然日 生成事件键，不要求客户端自造签到键。事务中入队后返回成功表示签到意图已接收，不代表积分已同步写入批次。重复点击同一自然日由事件唯一键防重。日期依赖应用运行时区，跨午夜验收须记录服务器时区。',
    'products': '顾客版只读已启用商品，后台版包含下架商品。返回实时 stock 不等于为用户预占库存，提交兑换仍需重新原子校验。管理员编辑 pointsCost 后已完成兑换不会变价，因为凭证保存了成本和商品名称快照。',
    'redeem': 'productId 与 addressId 必须为正数，请求键在服务层校验格式。兑换对当前用户资产、商品库存、可用积分、地址归属进行同事务校验。失败任何一步都应回滚之前已做的库存或积分修改。相同键重试读原兑换记录，前端在无明确结果时不应立即生成新键。',
    'redemptions': '查询当前顾客历史兑换记录，重点返回下单瞬间商品、积分价和收货地址快照。即使用户后来编辑或删除原地址，历史凭证仍可解释当时的配送目的地。该查询不是物流管理接口，也没有在当前系统中提供发货承运商状态。',
    'membership': '结果包含 level、tier、expiresAt、birthday、remainingDraws、policy。tier 内保存当前每元积分、额度、价格与行为奖励。level 会根据会员是否到期实时降为 NORMAL，因此持久档案中较高等级不必然代表当前可用权益。',
    'purchase': '必须给出有效 MembershipLevel 与非空请求键。相同键更换等级被拒绝，当前有效高级会员购买低等级也被拒绝。购买价格转入平台钱包后激活三十天会员，未到期续费以原到期日累加；开通奖励同等级终身一次，通过数据库去重凭证严格保障。',
    'birthday': '日期由 @PastOrPresent 拒绝未来生日，服务还限制最早不得超过一百二十年前，已设置生日不可更换。保存后会调用 claimBirthday；若恰好是生日当天且年度未领取便同时发奖，否则只保存档案。生日证据应记录年度去重键与批次到账，而不只展示日期输入框。',
    'birthdayReward': '在生日当天与年度凭证条件满足时才可领奖，普通等级也有默认生日积分配置；不能概括成仅会员生日月份任意一天可领。去重凭证与发分处于同一事务，重复请求不应增加余额。该接口没有人工指定赠分数量的请求参数。',
    'draw': '客户端只传请求键，不传奖品、概率或剩余次数。锁用户资产后先查旧记录，再查当月剩余次数，最后按该等级奖池采样。中奖积分和抽奖记录同事务提交；“谢谢参与”也应占用次数并保留记录，否则月度额度会被绕过。',
    'records': '返回当前用户过往抽奖记录，monthKey 用于自然月归属，不等于单次会员购买周期。等级字段是抽奖时快照，之后升级不改变旧记录。用于复核配额时应按用户和月份计数，并与策略 monthlyDraws 对照。',
    'promotions': '顾客端返回当前时间有效且启用的活动，列表不等于当前用户对每项活动均已满足等级与金额门槛。管理员端返回完整活动配置。实际订单获分阶段会重新检查会员、金额与菜品命中条件，前端宣传展示不能替代服务端校验。',
    'foods': '先 requireActive 校验活动有效性，再解析菜品集合。不接受客户端上传替代 foodIds，防止从已结束或任意活动中取自定义权益。立即购买仍进入原订单定价与库存校验，活动接口不会直接产生免校验的已支付订单。',
    'policies': '一次读取钱包和积分两种基础策略，响应记录 Policies 只有 wallet 与 points 两个根字段。会员、预警、邮件设置通过 optional/settings 查询。配置页应在完整加载后再编辑保存，避免未加载时用空默认值覆盖线上策略。',
    'walletPolicy': '字段范围来自 WalletPolicy 的 Bean Validation：充值门槛最高一百万元、返利比例不超过一、提现费率不超过二分之一、免息期最多三百六十五天。保存整份 JSON 不会回溯改写既有流水。计息当前按读取到的钱包策略执行，历史利率快照的独立逐笔计息属于后续设计。',
    'pointsPolicy': '真实模型只有 pointsPerYuan 和 maxDiscountRate 两个字段，不存在独立 minimumOrderAmount 或 step 配置。兑换比例同时决定订单允许的整步长，管理员修改后递增全局缓存版本，使用户下一次读取不再命中旧比例。',
    'addRule': '参数体为 PointsRule；在 Bean Validation 数值范围外还检查结束时间必须晚于开始时间。新增使用仓储 saveRule(null,rule)，请求中 id 不应由客户端决定实际主键。优先级、有效期与固定积分可以分别设置，事件消费最终只采用首条匹配规则。',
    'editRule': '路径 id 确定要更新的规则，请求体继续执行全部字段校验与起止时间校验。修改规则不等于重算已完成事件：DONE 不会自动恢复 PENDING。若要解释规则变更对历史订单的影响，应将事件创建时刻与处理时刻分开记录。',
    'deleteRule': '仅管理员可删除指定规则。删除后新的待处理事件若找不到匹配规则，仍按处理逻辑结束，不会虚构默认赠分。生产变更宜先停用观察再删除，并保留配置快照，以便解释为什么某类事件没有奖励。',
    'addProduct': '商品写接口接收 Product record，库存和积分价约束由该模型定义。新增只是建立兑换目录，不能直接给用户发放实物凭证。上架后需要顾客调用兑换接口才能扣库存和积分。',
    'editProduct': '更新指定商品名称、积分成本、库存和上下架状态。后台调库存不能改写 points_redemption 历史成本；测试应同时核对新兑换使用新价格与旧兑换保持快照。管理员修改期间的并发兑换仍依赖数据库事务与条件库存更新。',
    'deleteProduct': '删除或下架行为以 PointsMallRepository.delete 实现为准，管理操作影响后续可兑换目录。报告不把此接口解释为撤销已完成兑换。已消耗积分与历史地址凭证应通过原兑换记录追踪。',
    'events': '仅返回最近一百条事件状态摘要，包括 id、eventKey、status、attempts、lastError。该响应没有包含任意堆栈全文或全部业务参数。用于处理积压应关注 PENDING 的 next_attempt_at 查询条件以及 FAILED 是否已达到十次重试上限。',
    'retry': '只重置 FAILED 事件，清空错误与 attempts 并将下一次时间设为当前时间；PENDING 或 DONE 的同路径请求不会重新发分。操作前应先修复实际业务原因，避免把错误事件反复归零掩盖问题。',
    'monitoring': '返回 Dashboard 中 time、endpoints、alerts、rules。tps 是上一完整秒的请求数，averageTps 是六十秒平均，两者不应混用。历史告警最多保留两百条且在应用内存中，服务重启后不保证该列表保留。',
    'monitorRules': '规则数量上限一百，metric 必须对应已注册 AlertCondition；错误率阈值不超过一，同一路径与指标组合不能重复。配置先持久化再替换内存列表并清空冷却记录，保存后新阈值可立即参与下一轮评估。',
    'settings': '一次读取 LoyaltyPolicy、ExpiryWarningPolicy 与 EmailAlertPolicy。邮件策略属于 API 告警，不是积分到期邮件。界面把这些设置放在同一个运营台不表示实现自动共享通知通道，调用方必须按照各端点实际含义保存。',
    'loyalty': '策略要求恰好四个等级并验证等级不可重复，每个可抽奖等级的奖池概率总和须为一万。修改权益只影响后续状态查询和规则计算，不会自动补发过去没有获得的等级奖励。保持价格、积分参数和月次数之间的业务一致性需要管理员在配置保存前人工复核。',
    'warning': '真实预警模型为 enabled、daysAhead、intervalMinutes、template。扫描只写站内通知六号类型，模板替换 points 和 expiresAt。保存本策略不会直接立即扫描所有用户，也不接受 SMTP 配置字段。',
    'email': '保存邮件告警策略中的 enabled、from 与 recipients 配置字段。应用启动环境 API_ALERT_EMAIL_ENABLED 仍是上层总开关，两层开关都满足才发送 API 邮件。配置收件人不等于本次报告制作期间已授权向外部地址实际发送邮件。',
    'add': '新增组合促销需验证最大金额不小于最低金额、结束时刻晚于开始时刻、指定菜品不重复。minimumLevel 是枚举，foodIds 是列表。空列表允许全场适用，保存后首页可见仍取决于 enabled 和活动时间窗。',
    'edit': '路径 id 定位要替换的促销定义，请求体接受完整 Promotion 模型。修改优先级可能改变同一订单命中的首条活动。已经入账的奖励批次与抽奖结果不会因促销编辑而重新计算。',
    'delete': '管理员删除指定促销后，顾客活动列表和后续订单匹配不再采用该定义。已入账积分保持原账务事实。运营删除前应记录活动名称、时间与条件，便于核对历史奖励来源。',
}


def schema_dict_appendix(tables):
    blocks = [
        ('h1', '附录 A 数据库增量演进表结构完整字段字典（19 张表）'),
        ('p', '本附录完整收录平台演进阶段新增的全部 19 张数据表结构，涵盖 `007_platform_evolution.sql`（11 张必做核心表）与 `008_optional_features.sql`（8 张忠诚度与扩展特征表）。为避免正文章节被大量查阅型字段表挤占版面，第 3.3 节聚焦于四大域的建模思想与 E-R 协同关系，逐表字段类型、非空约束、默认值及业务语义均整理于此以供开发核对与评审查阅。'),
    ]
    overview_rows = []
    for mig_tag, tname, cols, constraints in tables:
        pk_or_uk = [c for c in constraints if any(k in c.upper() for k in ('PRIMARY', 'UNIQUE'))]
        if not pk_or_uk:
            pk_or_uk = [f'{c[0]} ({c[4]})' for c in cols if c[4] in ('PK', 'UNIQUE')]
        overview_rows.append([mig_tag, tname, str(len(cols)), '；'.join(pk_or_uk[:2]) if pk_or_uk else 'id (PK)'])

    blocks.append(('h2', 'A.1 新增 19 张核心数据表结构总览'))
    blocks.append(('table', ['所属迁移脚本', '数据表名', '字段数', '核心主键 / 唯一约束'], overview_rows))
    blocks.append(('p', '以下按迁移脚本与业务域顺序逐表列出全部 19 张新增表的字段定义及索引约束：'))

    for idx, (mig_tag, tname, cols, constraints) in enumerate(tables, 1):
        blocks.append(('h3', f'A.{idx} 表 `{tname}`（来自 {mig_tag}）'))
        rows = [[c[0], c[1], c[2], c[3], c[4], c[5]] for c in cols]
        blocks.append(('table', ['字段名', '数据类型', '非空约束', '默认值 / 自增', '键标识', '业务语义说明'], rows))
        if constraints:
            blocks.append(('p', f'索引与外键约束：{"；".join(constraints)}。'))
    return blocks


def schema_appendix(root, tables):
    blocks = [
        ('h1', '附录 B 数据一致性、索引与仓储 SQL 审查'),
        ('p', '字段字典描述存储形式，本附录进一步说明各表为何拆分、业务键如何防重、哪些约束由数据库执行、哪些约束必须在服务层完成。逐表解释只使用当前 SQL 和仓储访问路径，避免把计划中的能力写成已经实现。'),
    ]
    for order, (_, name, fields, constraints) in enumerate(tables, 1):
        title, explanation = TABLE_DESIGN[name]
        blocks.extend([('h2', f'B.{order} {name}：{title}'), ('p', explanation)])
        patterns = []
        for directory in ['wallet/repository', 'points/repository', 'loyalty/repository', 'evolution']:
            for file in (root / 'backend/src/main/java/elm_bk' / directory).glob('*.java'):
                for line in file.read_text().splitlines():
                    if name in line and any(token in line for token in ['SELECT ', 'INSERT ', 'UPDATE ', 'DELETE ']):
                        sql_line = line.strip()
                        if len(sql_line) > 125:
                            sql_line = sql_line[:122] + '...'
                        patterns.append([str(file.relative_to(root)), sql_line])
        blocks.append(('table', ['仓储源文件', '与该表有关的 SQL / 调用语句（选择不同访问类型）'], patterns[:3]))
    return blocks


def api_appendix(root):
    blocks = [
        ('h1', '附录 C 后端演进 RESTful API 总览与逐端点契约（47 个端点）'),
        ('p', '本附录分为两部分：首先分控制器汇总核心演进端点与兼容/监控入口的功能速查表（原正文接口清单已统一迁移至此以保持正文叙事连贯）；随后逐个列出五个演进控制器暴露的 47 个真实端点，给出实际方法签名、参数注解、访问权限与调用边界。代码均从当前仓库读取，控制器只负责接入，金额与幂等限制还需结合服务层和领域模型。'),
        ('h2', 'C.0 分控制器接口功能速查总览'),
        ('table',
         ['接口名称', 'HTTP 方法与路径', '权限要求', '核心输入与业务校验说明'],
         [
             ['查询个人钱包快照', 'GET /api/v1/wallet/me', 'USER', 'JWT 解析 currentUserId；计息并持久化，返回余额/冻款/奖励/透支/8位利息与额度'],
             ['查询个人交易流水', 'GET /api/v1/wallet/transactions', 'USER', 'Query: limit (默认 30，钳制 1~100)；按 id 倒序返回双钱包流向、手续费与透支额'],
             ['查询个人透支借款', 'GET /api/v1/wallet/loans', 'USER', '返回名下 wallet_loan 借款明细（原借款额、未还本金、借款日、免息截止日、状态）'],
             ['模拟充值并获返利', 'POST /api/v1/wallet/recharge', 'USER', 'Body: { amount > 0, requestKey }；演示模式开放；幂等返利写入 bonus'],
             ['顾客账户余额提现', 'POST /api/v1/wallet/withdraw', 'USER', 'Body: { amount > 0, requestKey }；校验 <= balance-bonus，按比例回收奖励并扣费'],
             ['会员透支本息还款', 'POST /api/v1/wallet/repay', 'USER', 'Body: { amount > 0, requestKey }；仅可用本金可还，先息后本核销，异步触发 REPAY 积分'],
             ['查询商家店铺钱包', 'GET /api/v1/wallet/business/{businessId}', 'BUSINESS', '校验 currentUserId == business.userId 后返回店铺余额与待收货冻结货款'],
             ['查询商家钱包流水', 'GET /api/v1/wallet/business/{businessId}/transactions', 'BUSINESS', '校验归属后返回最近 50 条订单冻结、收货解冻、退款与商家提现流水'],
             ['商家经营款提现', 'POST /api/v1/wallet/business/{businessId}/withdraw', 'BUSINESS', '校验店铺归属与可提现余额（冻结货款不可提现），扣手续费提现'],
             ['查询积分账户快照', 'GET /api/v1/points/me', 'USER', '优先命中 Redis Cache-Aside；返回 available/expiringSoon/frozen/total 与批次列表'],
             ['查询积分变更流水', 'GET /api/v1/points/transactions', 'USER', 'Query: kind (EARN/SPEND/REFUND/EXPIRE/UNFREEZE/REVOKE), source, limit'],
             ['查询生效积分规则', 'GET /api/v1/points/rules', 'USER', '仅返回 enabled=true 的活跃赚分规则列表'],
             ['每日签到异步领分', 'POST /api/v1/points/check-in', 'USER', '后端生成 CHECKIN:uid:date 幂等键，经 Outbox + RabbitMQ 异步入账'],
             ['浏览积分商城商品', 'GET /api/v1/points/products', 'USER', '返回所有已上架（enabled=true）的可兑换商品、实时库存与所需分值'],
             ['积分兑换实物礼品', 'POST /api/v1/points/redemptions', 'USER', 'Body: { productId, addressId, requestKey }；校验地址归属、FIFO 扣分、原子减库存'],
             ['查询历史兑换记录', 'GET /api/v1/points/redemptions', 'USER', '返回历史兑换礼品名称、消耗分值与下单瞬间不可变收货地址快照'],
             ['查询会员与权益状态', 'GET /api/v1/loyalty/membership', 'USER', '返回有效等级、到期时间、透支额度、积分倍率、生日及本月剩余抽奖次数'],
             ['付费开通 / 续费会员', 'POST /api/v1/loyalty/membership', 'USER', 'Body: { level, requestKey }；转入 PLATFORM 钱包；拒绝降级购买，首次达级发赠分'],
             ['绑定个人生日', 'PUT /api/v1/loyalty/birthday', 'USER', 'Body: { birthday }；个人生日首次绑定（设定后不可更改）'],
             ['领取年度生日奖励', 'POST /api/v1/loyalty/birthday-reward', 'USER', '校验会员有效且当前为生日当天，按当前有效等级每年仅发一次'],
             ['参与月度概率抽奖', 'POST /api/v1/loyalty/lottery/draw', 'USER', 'Body: { requestKey }；行锁串行校验月度配额与幂等键，按万分比奖池发分'],
             ['查询个人抽奖记录', 'GET /api/v1/loyalty/lottery/records', 'USER', '按时间倒序返回抽中奖品名称、实际入账 pointsAwarded 与月度归属'],
             ['查询有效促销活动', 'GET /api/v1/loyalty/promotions', 'USER', '过滤 enabled=true 且在起止窗内的多条件组合促销，按 priority 排序'],
             ['查询促销关联商品', 'GET /api/v1/loyalty/promotions/{id}/foods', 'USER', '返回指定组合促销关联的商家菜品列表，供“立即购买”下单联动'],
             ['运营策略与规则治理', 'GET/PUT /api/v1/admin/evolution/*', 'ADMIN', '管理钱包/积分策略、积分规则 CRUD、商城商品 CRUD、Outbox 重试与监控规则'],
             ['忠诚度与促销管理', 'GET/PUT/POST/DELETE /api/v1/admin/loyalty/*', 'ADMIN', '管理三级会员权益/奖池、到期站内信预警、API 邮件开关与组合促销 CRUD'],
             ['兼容旧资产与结算联动', '/api/v1/assets/* & /api/orders/* & /api/reviews', 'USER/系统', '保留旧资产聚合兼容，统一下单结算委托 OrderSettlementService，评价入队发奖'],
             ['独立监控只读端口', 'GET http://127.0.0.1:8888/apistat & /apistat/data', '回环隔离', 'JDK SimpleHttpServer 仅接受 GET，返回实时 JSON 快照与纯静态可视化看板'],
         ]),
    ]
    paths = [
        'wallet/controller/WalletController.java',
        'points/controller/PointsController.java',
        'loyalty/controller/LoyaltyController.java',
        'evolution/EvolutionAdminController.java',
        'loyalty/controller/LoyaltyAdminController.java',
    ]
    inventory = []
    for group, relative in enumerate(paths, 1):
        file = root / 'backend/src/main/java/elm_bk' / relative
        source = file.read_text(); masked = mask_java(source)
        prefix = re.search(r'@RequestMapping\("([^"]+)"\)', source).group(1)
        blocks.append(('h2', f'C.{group} {file.stem}'))
        inherited = 'ADMIN' if 'Admin' in file.stem else 'USER'
        for order, match in enumerate(re.finditer(r'@(Get|Post|Put|Delete)Mapping\("([^"]*)"\)', source), 1):
            begin = masked.index('{', match.end()); end = closing_index(masked, begin)
            snippet = source[match.start():end]
            method_name = re.search(r'public\s+.+?\s+(\w+)\s*\(', snippet).group(1)
            verb = match.group(1).upper(); route = prefix + match.group(2)
            role = 'BUSINESS' if '/business/' in route else inherited
            heading = f'C.{group}.{order} {verb} {route}'
            blocks.extend([
                ('h3', heading),
                ('table', ['契约维度', '源码确定的内容'], [
                    ['方法与权限', f'{file.stem}.{method_name}；{role}'],
                    ['源文件', str(file.relative_to(root))],
                    ['参数来源', 'PathVariable / RequestParam / RequestBody 的名称、默认值和校验见下方原始签名。当前顾客由 JWT 确定。'],
                    ['持久化与返回', 'HttpResult.success 包裹方法返回的数据；没有 data 的成功响应使用 success()。异步事件接收成功不等于立即发奖。'],
                ]),
                ('p', API_NOTES.get(method_name, '端点以实际控制器定义为准。')),
                ('code', f'{file.name} 接口定义摘录（当前实现）', snippet),
            ])
            inventory.append({'method': verb, 'path': route, 'source': str(file.relative_to(root)), 'handler': method_name})
    return blocks, inventory


def dto_appendix(root):
    blocks = [
        ('h1', '附录 D 请求模型、返回模型与配置校验全集'),
        ('p', '本附录补充接口表中的数据对象定义，列出项目自有 Java record 的实际字段、类型与注解。@Valid 负责对象级联校验，RequestKeys.require 和领域方法另有业务校验，因此没有字段注解不等于无约束。record 数据载体不应与钱包充血领域聚合混为一谈。'),
    ]
    directories = ['wallet', 'points', 'loyalty', 'monitoring', 'evolution']
    counter = 0
    for directory in directories:
        for file in sorted((root / 'backend/src/main/java/elm_bk' / directory).rglob('*.java')):
            source = file.read_text(); masked = mask_java(source)
            records = list(re.finditer(r'\brecord\s+(\w+)\s*\(', masked))
            if not records:
                continue
            counter += 1
            blocks.append(('h2', f'D.{counter} {file.stem} 中的数据契约'))
            blocks.append(('p', f'来源文件：`{file.relative_to(root)}`。以下字段按 Java 声明顺序列出，接口 JSON 键与 record 分量严格对应并保留真实字段类型。'))
            for record in records:
                start = masked.index('(', record.start()); end = closing_index(masked, start, '(', ')')
                declaration = source[record.start():end]
                blocks.append(('code', f'{file.stem}.{record.group(1)} 的完整字段与校验注解', declaration))
    return blocks


TEST_THEMES = {
    'VirtualWalletTest': '纯领域算术验证：覆盖充值返利回收、冻款隔离、免息边界、八位小数计息与不足额度拒绝。',
    'EvolutionJourneyTest': '全链路业务集成：覆盖钱包结算、积分批次、会员抽奖、活动规则、过期提醒与数据库迁移。',
    'OptionalInfrastructureTest': '使用受控替身验证 Redis 版本缓存、事务提交回调、消息发布确认、熔断和邮件开关。',
    'MonitoringTest': '监控采集与时间窗口、严格阈值边界、告警冷却和独立 HTTP 端点。',
    'NativeInfrastructureJourneyTest': '需显式开启原生测试开关：真实 Broker 收发与死信、事务修复重试和真实 Redis。',
}


def test_appendix(root):
    blocks = [
        ('h1', '附录 E 全层次测试矩阵与自动化用例逐例索引（58 个 @Test 方法）'),
        ('p', '本附录集中收纳全层次测试与验收的明细查阅矩阵（包含后端典型场景、前端契约测试、历史浏览器 E2E 与历史故障注入明细），并给出仓库全部 58 个真实 @Test 方法的源码名称、夹具前提、关键调用与原始断言。当前默认 Maven 结果来自本次生成前复测；原生 4 项测试在默认运行中跳过，真实服务与浏览器/故障注入结果另以保存的历史日志说明。'),
        ('h2', 'E.1 分层次代表性测试与历史验收场景明细矩阵'),
        ('h3', 'E.1.1 后端核心业务、并发与事务回滚代表场景'),
        ('table',
         ['场景编号', '对应真实测试类 / 领域', '前置条件与输入步骤', '预期结果与断言焦点'],
         [
             ['BE-WL-01', 'VirtualWalletTest / 充值返利', '构造默认策略（满1000赠10%），先后充值 500.00 与 1000.00', '500元不返利(bonus=0)；1000元返利100.00，余额1600.00且verify()通过'],
             ['BE-WL-02', 'VirtualWalletTest / 提现防薅', '钱包余额1100.00（含100.00奖励金），先请求提现1050.00再请求提现500.00', '提现1050抛“可提现本金不足”；提现500按比例回收50.00奖励金并扣50.00手续费'],
             ['BE-WL-03', 'VirtualWalletTest / 订单支付', '会员可用额度1000，余额30.00（含10.00奖励金），支付订单金额100.00', '优先扣光30.00余额（含10.00 bonus），透支借款70.00，记录debtSince=today'],
             ['BE-WL-04', 'VirtualWalletTest / 逾期计息', '存在1000.00欠款，分别在第30天（免息边界）与第35天调用accrueInterest', '第30天interest=0.00000000；第35天精准按5天*0.0005累加2.50000000（8位精度）'],
             ['BE-WL-05', 'VirtualWalletTest / 还款先息后本', '待还本金100.00、利息2.50、奖励金20.00，本金150.00；尝试用奖励金还款并部分还50.00', '先全额结清2.50利息，剩余47.50冲减本金至52.50；超本金还款被拦截'],
             ['BE-WL-06', 'EvolutionJourneyTest / 并发防死锁', '两个钱包互相并发转账支付与退款，并同时触发同一订单completeOrder与cancelOrder', 'lockPair(minId,maxId)无死锁；拿到锁后二次findLocked()确保状态只流转一次'],
             ['BE-WL-07', 'EvolutionJourneyTest / 幂等键保护', '同一requestKey先提交充值100，随后用同key提交充值200', '首次成功入账；同金额重放幂等返回当前快照；不同金额同key抛出冲突异常'],
             ['BE-PT-01', 'EvolutionJourneyTest / FIFO批次扣减', '先后写入3天过期(100分)与30天过期(200分)两批积分，下单抵扣150分', '先扣光3天过期批次100分，再从30天批次扣50分，points_allocation记录两条明细'],
             ['BE-PT-02', 'EvolutionJourneyTest / 退款防延寿', '承接上例，分别模拟3天批次过期前取消订单与过期后取消订单', '未过期时原批次恢复100分；已过期后3天批次不复活，仅恢复有效批次50分'],
             ['BE-PT-03', 'EvolutionJourneyTest / 整步长与上限', '订单实付100元（上限20%=2000分），请求抵扣150分或3000分', '150分非100整数倍被拒；3000分超20%上限被拒；2000分成功抵扣20.00元'],
             ['BE-PT-04', 'EvolutionJourneyTest / 防超卖与地址', '库存为1时2线程并发兑换；并用他人的addressId提交兑换请求', '仅1个线程stock>=1更新成功；传入他人addressId立即被拒绝，地址快照准确保存'],
             ['BE-PT-05', 'EvolutionJourneyTest / 定时过期清理', '插入过期时间戳为1小时前的批次与冻结奖励，触发expire(userId)', '自动扣减为0并记录EXPIRE流水，同时事务提交后清除Redis缓存'],
             ['BE-LY-01', 'EvolutionJourneyTest / 会员续费等级', '用户已为DIAMOND剩10天，购买SILVER 30天', '拒绝降级购买；同级或升级续费在原剩余时间上正确累加'],
             ['BE-LY-02', 'EvolutionJourneyTest / 一次性与生日奖', '重复购买同等级会员并同年两次调用birthdayReward', 'loyalty_reward_claim唯一键拦截，等级赠分(100/200/300)与年度生日礼均只发一次'],
             ['BE-LY-03', 'EvolutionJourneyTest / 月度抽奖并发', '月度限额2次，6个并发线程使用不同requestKey同时抽奖', '锁user_asset行串行校验当月已抽次数，最终精确成功2次、拒绝4次'],
             ['BE-LY-04', 'EvolutionJourneyTest / 组合促销', '配置两个时间重叠但优先级不同的满额促销与指定菜品促销', '按priority DESC查询后选择首条匹配会员等级、实付区间与foodIds的促销倍率'],
             ['BE-MN-01', 'MonitoringTest / 冷却与扩展', '模拟TPS超阈值触发告警，随后冷却期内再次评估并注入故障通道', '冷却期内仅触发1次告警不刷屏；一个AlertChannel抛异常不影响其余通道发送'],
             ['BE-TX-01', 'EvolutionJourneyTest / 原子回滚', '在settlePayment事务末尾模拟数据库异常中断', '订单、商家冻款、买家余额、借款、积分批次与Outbox事件全量回滚零残留'],
         ]),
        ('h3', 'E.1.2 前端单元测试与契约安全代表套件'),
        ('table',
         ['用例编号', '前端测试套件', '验证内容与输入场景', '预期结果与实测状态'],
         [
             ['FE-01', 'accountApi / authContract', '验证账号查询与登录请求携带所选登录端role并交给后端校验', '无条件放行漏洞已清除，登录契约严格匹配（PASS）'],
             ['FE-02', 'apiContractCleanup', '扫描全部生产源码是否仍调用已废弃的GET写接口或伪造取消接口', '零违规调用，全部通过统一API契约转发（PASS）'],
             ['FE-03', 'orderStatusAndAssets', '检查订单页不再直接比较魔法数字状态码，使用统一状态映射', '语义清晰且多状态显示与操作按钮映射准确（PASS）'],
             ['FE-04', 'pointsDeductionCalc', '给定不同订单金额、可用积分、pointsPerYuan与maxDiscountRate', '自动按step向下取整计算合法最大抵扣分值，不超过可用上限（PASS）'],
             ['FE-05', 'walletPreviewMath', '在前端充值/提现面板模拟不同本金与bonus组合计算预估回收', '与后端VirtualWallet.withdraw向上取整回收逻辑保持一致（PASS）'],
             ['FE-06', 'merchantIsolation', '检查商家页面及导航栏不存在跨端切换按钮，失效时不误跳用户端', '严格跳回商家登录上下文（PASS）'],
             ['FE-07', 'userIdZeroTrust', '扫描普通用户页面与通知/收藏/地址请求是否客户端伪传userId', '全部改为由JWT登录态在服务端推导currentUserId（PASS）'],
             ['FE-08', 'adminErrorBoundary', '模拟管理端接口返回500或业务失败时的前端UI状态处理', '保留错误提示，绝不伪造本地成功数据翻转状态（PASS）'],
             ['FE-09', 'themeCssVariables', '扫描全量Vue组件样式是否硬编码平台蓝而非使用主题CSS变量', 'light / warm / mint 三套皮肤切换一致性校验通过（PASS）'],
             ['FE-10', 'loyaltyViewLogic', '校验会员权益展示、抽奖配额禁用态与促销商品跳转参数传递', '状态计算准确、无配额时禁用重复提交（PASS）'],
             ['FE-11', 'routeRoleGuard', '验证Router守卫对meta.role（user/merchant/rider/admin）的拦截逻辑', '跨端路由被精准拦截并重定向至对应门户（PASS）'],
             ['FE-12', 'productionBuildCheck', '执行npm run build全量编译打包并检查chunk与资源完整性', '存在体积与依赖提示，未出现编译错误，完整产出dist（PASS）'],
         ]),
        ('h3', 'E.1.3 历史浏览器 11 项端到端验收明细（2026-11-16）'),
        ('table',
         ['编号', '端到端验收场景', '浏览器操作与 API/DB 核验步骤', '历史验收记录'],
         [
             ['E2E-01', '四端角色登录与路由边界', '分别以 demo_user、demo_merchant、demo_rider、demo_admin 登录并尝试访问跨端路由', '四端各自顺利登录进入对应门户；顾客尝试打开 /admin/evolution 被守卫重定向拦截'],
             ['E2E-02', '充值返利与提现回收前端联动', '在 /wallet 充值 1000 元确认后切换至提现输入 200 元', '余额实时增至 1100 元（含 100 bonus），提现预览精准展示手续费与按比例回收奖励金额'],
             ['E2E-03', '付费会员续费与一次性赠分', '在 /membership 连续点击开通并同 requestKey 重放请求', '拒绝降级购买，续费有效期成功累加，仅首次达级发放对应等级奖励分，重放不重复发奖'],
             ['E2E-04', '月度概率抽奖与实时记录', '在 /membership 点击抽奖按钮并查询抽奖历史与积分余额', '剩余抽奖次数实时减 1，中奖记录立即刷新且积分余额同步增加'],
             ['E2E-05', '促销选购 + 积分抵扣 + 透支支付', '从首页促销横幅进入 /promotions 点击立即购买，勾选积分抵扣并使用钱包支付', '订单提交成功，买家钱包扣款（含可用额度借款），商家 /merchant/wallet 显示待收货冻结货款'],
             ['E2E-06', '商家出餐 + 骑手送达 + 顾客收货', '商家端接单出餐、骑手端接单送达、顾客点击确认收货', '确认收货瞬间商家冻结货款转入可提现余额，顾客冻结消费积分转入可用批次'],
             ['E2E-07', '订单评价奖励经 RabbitMQ 异步入账', '顾客提交已完成订单评价后刷新积分中心', '评价写入 Outbox 经真实 RabbitMQ 队列消费入账 +10 分且状态变为 DONE'],
             ['E2E-08', '已支付订单取消全量回滚', '新建订单钱包支付后立即取消订单，核查钱包、借款单、积分与冻款', '商家冻款清零，买家先冲抵借款后退回余额，抵扣积分按原有效期退回，冻结奖励撤销'],
             ['E2E-09', '积分商城幂等兑换与地址校验', '在 /points 选择环保餐具套装提交兑换并核对历史快照', '商品库存减 1，扣减 200 分，兑换记录准确保存收货人/手机/详细地址快照'],
             ['E2E-10', '后台规则配置实时生效校验', '管理员在 /admin/evolution 与 /admin/loyalty 修改阈值/促销/奖池并保存刷新', 'MySQL platform_policy 与策略表持久化更新，再次打开页面与顾客端规则即时同步'],
             ['E2E-11', '低阈值压测触发多通道真实告警', '调低 TPS/ERROR_RATE 阈值并并发压测 4 秒，同步检查 /apistat、管理站内信与 SMTP 邮箱', '/apistat 渲染峰值图表与告警记录，管理员站内信收到 type=7 通知，mailbox.jsonl 捕获真实 UTF-8 邮件'],
         ]),
        ('h3', 'E.1.4 历史中间件故障注入与灾备恢复明细（7 项）'),
        ('table',
         ['故障场景编号', '故障注入操作与验证步骤', '观测到的系统容错与恢复行为'],
         [
             ['FI-01 Redis 宕机降级', '运行态强行停止 redis-server 进程，随后立即访问 /api/v1/points/me 并领取生日奖励', 'PointsCache 捕获 RedisConnectionFailureException 并回源 MySQL，前端查询与奖励入账零报错'],
             ['FI-02 Redis 重启自愈', '重新拉起 redis-server 并先在数据库产生一笔积分变动，再发起查询请求', '首次查询自动回源并依据最新版本号向 Redis 重建最新快照，无旧值污染'],
             ['FI-03 RabbitMQ 宕机降级', '停止 RabbitMQ Broker 后触发每日签到 /api/v1/points/check-in', '投递异常触发 30 秒投递熔断窗口，Outbox 事件安全落库 PENDING，PointsScheduler 定时轮询保底完成发奖'],
             ['FI-04 RabbitMQ 恢复重连', '重新启动 RabbitMQ Broker 后观察应用日志与后续签到事件', 'Spring AMQP 监听容器在重连退避窗口后自动恢复连接并恢复毫秒级异步消费'],
             ['FI-05 持久化消息抗重启', '停止消费者时向持久化队列投递 NATIVE_DURABLE 消息，随后重启 RabbitMQ 进程', '持久化交换机与队列完整保留磁盘消息，重启后队列深度未归零'],
             ['FI-06 应用重启精确一次消费', '重新启动后端应用进程并检查历史会员状态与积压持久化消息消费情况', '应用重启后直接从 MySQL 恢复会员状态，积压 AMQP 消息被顺利消费且仅入账一次'],
             ['FI-07 重放消息防重复入账', '人工向队列重复投递已标记为 DONE 的同一 event_key 消息', '消费者锁定 points_event 行检测到 status == DONE，直接幂等确认跳过，积分零重复发放'],
         ]),
    ]

    reports = {}
    report_directory = ASSETS / 'evidence/junit'
    for file in report_directory.glob('TEST-*.xml'):
        for case in ET.parse(file).getroot().findall('testcase'):
            status = '按条件跳过' if case.find('skipped') is not None else ('失败' if case.find('failure') is not None or case.find('error') is not None else '本次通过')
            reports[(case.get('classname'), case.get('name'))] = status
    inventory = []
    for group, (class_name, theme) in enumerate(TEST_THEMES.items(), 2):
        file = root / 'backend/src/test/java/elm_bk/evolution' / f'{class_name}.java'
        source = file.read_text(); masked = mask_java(source)
        blocks.extend([
            ('h2', f'E.{group} {class_name}'),
            ('p', theme),
            ('p', f'测试用例位于 `{file.relative_to(root)}`，初始夹具状态由类内 @BeforeEach、@ActiveProfiles 或辅助方法独立构建，不依赖固定外部数据。'),
        ])
        for order, match in enumerate(re.finditer(r'@Test\b', masked), 1):
            signature = re.search(r'void\s+(\w+)\s*\(', masked[match.end():]); assert signature
            function_start = match.end() + signature.start(); opening = masked.index('{', function_start); end = closing_index(masked, opening)
            name = signature.group(1); status = reports.get((f'elm_bk.evolution.{class_name}', name), '未在本次 XML 中找到，不声明已通过')
            snippet = source[function_start:end]
            body = source[opening + 1:end - 1]
            calls = list(dict.fromkeys(re.findall(r'\b(wallets|points|memberships|marketing|mall|events|cache|bridge|service|monitoring|metrics)\.([A-Za-z]\w*)\(', body)))
            assertions = list(dict.fromkeys(re.findall(r'\b(assert\w+|verify|await|when|doThrow)\(', body)))
            label = '、'.join(f'{owner}.{method}' for owner, method in calls) or '由用例局部对象、模拟时钟或 HTTP 客户端执行动作'
            blocks.extend([
                ('h3', f'E.{group}.{order} {name}'),
                ('table', ['检查维度', '实际源码与本次运行记录'], [
                    ['执行结果', status],
                    ['重点调用', label],
                    ['断言手段', '、'.join(assertion[:-1] for assertion in assertions) or '断言位于辅助方法或链式 HTTP 断言中，详见摘录'],
                    ['复现方式', f'./mvnw -Dtest={class_name}#{name} test；原生类另需 ELEME_NATIVE_TESTS=true 与隔离数据库配置。'],
                ]),
                ('code', f'{class_name}.{name} 原始测试方法', snippet),
            ])
            inventory.append({'class': class_name, 'name': name, 'status': status})
    return blocks, inventory


def config_appendix():
    return [
        ('h1', '附录 F 需求追踪矩阵、前端路由权限与运维配置字典'),
        ('p', '本附录集中归档需求追踪对照表、前端四端路由权限守卫矩阵与部署运维环境变量字典。第 1 章、第 3 章与第 6 章正文保留体系设计决策与故障处置分析，具体核对条目可在此快速检索。'),
        ('h2', 'F.1 演进需求追踪矩阵（15 项核心与扩展需求）'),
        ('table',
         ['模块域', '需求编号与名称', '核心业务规则与异常边界约束', '参与角色'],
         [
             ['代码重构', 'RF-01 唯一订单结算门面', '下单支付、超时取消、人工取消、确认收货全部收敛至 OrderSettlementService；禁止其它 Service 直接改写钱包余额与积分批次', '系统内部'],
             ['代码重构', 'RF-02 前端服务契约化与守卫', '抽离前端统一演进 API 封装与 requestKey 工具；router meta.role 阻断跨端跳转；18 条架构防退化脚本拦截违规回归', '全四端'],
             ['虚拟钱包', 'WL-01 充值与可配置阶梯返利', '充值金额 >= rechargeThreshold 时按 rewardRate 向下取整赠送不可提现奖励金 bonus，存入可用 balance；同 requestKey 幂等', '顾客/管理员'],
             ['虚拟钱包', 'WL-02 提现手续费与奖励回收', '校验提现额 <= principal (balance - bonus)；按 withdrawalFeeRate 向上取整收手续费，并按 bonus*amount/principal 向上取整回收', '顾客/商家'],
             ['虚拟钱包', 'WL-03 双钱包原子支付与冻结', '支付按 lockPair(minId,maxId) 锁定买卖双方钱包；买家扣款(优先扣奖励与余额，不足走透支)，卖家增加 frozen 冻款，写 FROZEN 流水', '顾客/商家'],
             ['虚拟钱包', 'WL-04 确认收货解冻与取消退款', '收货时释放商家冻款至 balance；取消已支付订单先扣减商家 frozen，再按原构成先冲抵对应借款再退余额与奖励', '顾客/商家'],
             ['虚拟钱包', 'WL-05 会员透支、免息计息与还款', '有效白银/黄金/钻石会员享有分级透支额度；超 30 天免息期按 8 位小数日利率计息；还款先息后本且禁止使用奖励金', '顾客/管理员'],
             ['积分系统', 'PT-01 冻结奖励与异步事件', '支付订单通过 Outbox 写入 points_frozen_reward；收货转入可用批次，取消则撤销；评价/签到/还款通过 Outbox 异步发分', '顾客/MQ'],
             ['积分系统', 'PT-02 规则优先级与策略配置', '支持 ORDER/REVIEW/ACTIVITY/REPAY 多来源规则，按 priority DESC 查询后选取首条满足启用、起止窗与最低门槛的规则；全局配置兑换比例与抵扣上限', '管理员'],
             ['积分系统', 'PT-03 FIFO 批次抵扣与退款回滚', '结算默认勾选积分抵扣且支持纯现金；整步长校验且不超过 maxDiscountRate；退款退回未过期原批次，已过期批次不复活', '顾客'],
             ['积分系统', 'PT-04 积分商城与地址校验', '商品上架/库存维护；兑换校验地址归属当前用户与库存 >=1 原子扣减，记录 request_key 幂等与收货地址快照', '顾客/管理员'],
             ['积分系统', 'PT-05 定时过期与到期预警', '定时任务清理到期批次清零落账；临近过期按配置提前天数发送去重站内信通知', '系统/顾客'],
             ['忠诚度营销', 'LY-01 付费会员与一次性赠分', '白银/黄金/钻石付费开通与续费；拒绝降级购买，续费累加有效期；一次性发放等级奖励（100/200/300 分）与年度生日当天奖励', '顾客/管理员'],
             ['忠诚度营销', 'LY-02 月度抽奖与组合促销', '按等级授予每月抽奖次数上限，万分比奖池并发锁库防超发；支持时段/金额/等级/指定菜品多条件促销及首页展示', '顾客/管理员'],
             ['API 监控', 'MN-01 全接口采集与独立看板', 'Filter 拦截 /api/** 采集 60s 有序时间桶 TPS/延迟/错误率；支持阈值+冷却+日志/站内信/邮件告警及 127.0.0.1:8888/apistat 独立展示', '系统/运维'],
         ]),
        ('h2', 'F.2 前端四端角色路由与页面组件映射矩阵'),
        ('table',
         ['所属角色端', '核心新增 / 重构路由路径', '对应视图组件', '核心交互功能与状态协同'],
         [
             ['顾客端 (USER)', '/assets', 'Assets.vue', '个人资产聚合枢纽：展示钱包余额、可用积分、会员等级、优惠券并快速路由各子中心'],
             ['顾客端 (USER)', '/wallet', 'Wallet.vue', '余额/冻款/奖励/透支概览、充值返利、提现实时预估手续费与奖励回收、透支借款表与还款'],
             ['顾客端 (USER)', '/points', 'Points.vue', '总分/冻结分/可用分、批次有效期展示、每日签到、流水筛选、商城商品兑换与历史快照'],
             ['顾客端 (USER)', '/membership', 'Membership.vue', '白银/黄金/钻石开通续费、生日首次绑定与年度当天领分、月度概率抽奖面板与中奖明细'],
             ['顾客端 (USER)', '/promotions', 'Promotions.vue', '实时在架组合积分促销列表、点击展开限定活动商品并一键“立即购买”进入确认下单'],
             ['顾客端 (USER)', '/payment', 'Payment.vue', '默认自动勾选并计算积分整步长最大抵扣（支持取消改为纯现金/钱包支付）、钱包/模拟支付切换'],
             ['商家端 (BUSINESS)', '/merchant/wallet', 'Wallet.vue (复用)', '商家专属资金视图：只读待收货冻结货款、可提现经营款提现、全量订单入账/解冻/退款共享流水'],
             ['管理端 (ADMIN)', '/admin/evolution', 'AdminEvolution.vue', '三标签运营台：钱包参数治理、积分规则/商品配置、API 监控阈值与告警面板'],
             ['管理端 (ADMIN)', '/admin/loyalty', 'AdminLoyalty.vue', '三标签扩展台：会员权益编辑、万分比抽奖奖池配置、组合促销管理及预警通知设置'],
         ]),
        ('h2', 'F.3 关键部署环境变量与安全边界字典'),
        ('table',
         ['环境变量', '默认值 / 建议值', '工程作用与生效模块'],
         [
             ['JWT_SECRET', '由 ensure-demo-env.sh 生成 64 位随机串', 'JWT 签名密钥；未设置或过短时应用拒绝启动以保障安全'],
             ['APP_DEMO_ENABLED', '演示环境 true / 生产 false', '控制是否开放 /wallet/recharge 模拟充值与宽松支付兜底'],
             ['POINTS_REDIS_ENABLED / REDIS_HOST / REDIS_PORT', 'true / redis / 6379', '控制积分账户与策略 Redis Cache-Aside 开关；关闭或故障自动回源 MySQL'],
             ['POINTS_RABBITMQ_ENABLED / RABBITMQ_*', 'true / rabbitmq / 5672', '控制 Outbox 事件是否通过 RabbitMQ 异步投递，关闭时走数据库轮询补偿'],
             ['API_MONITOR_ENABLED / HOST / PORT', 'true / 127.0.0.1 / 8888', '控制独立 SimpleHttpServer 监控端口启停与回环绑定地址'],
             ['API_ALERT_EMAIL_ENABLED / SMTP_*', 'true / mailpit / 1025', '控制告警邮件通道（同时受管理员后台 EmailAlertPolicy 运行时总开关约束）'],
         ]),
    ]


def evidence_appendix(asset_root):
    blocks = [
        ('h1', '附录 G 运行证据、历史验收记录与复现边界'),
        ('p', '本附录保留本次复测与历史原生验收的不同来源。日志摘要是对既有日志文件的节选，不是终端截图，也不是本次再次故障注入的证明。真实运行界面图片与设计示意图在图题中分别标明，证据图片只渲染已经保存的原始文本。'),
        ('p', '封面与第 1.1 节所列天津大学软件学院 2024 级软件工程专业第十组成员姓名、学号与 Git 标识引自上游基线仓库 docs/final.pdf 与 Git 提交记录。报告内容含课程模拟资金，尚未连接真实银行、微信支付或支付宝异步验签回调；不存在把演示充值记录当作银行资金结算证据的含义。'),
    ]
    for title, filename in [
        ('本次后端回归摘要', 'backend-summary.txt'),
        ('本次前端测试摘要', 'frontend-summary.txt'),
        ('历史原生套件日志摘要', 'native-summary.txt'),
        ('历史浏览器十一项验收日志', 'browser-historical.log'),
        ('历史七项故障注入日志', 'faults-historical.log'),
    ]:
        file = asset_root / 'evidence' / filename
        blocks.extend([('h2', title), ('code', f'证据文件：document/report-assets/evidence/{filename}', file.read_text())])
    return blocks
