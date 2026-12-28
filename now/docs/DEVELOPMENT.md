# 开发说明

下文的相对路径和命令均以 `now/` 为起点。实验报告见[报告目录](../../document/README.md)。

## 数据库升级

Compose启动时，`migrate` 服务在原有迁移后依次执行 `backend/db/migrations/007_platform_evolution.sql`、`008_optional_features.sql` 和 `009_points_snapshot.sql`，成功后才启动后端。迁移只新增表、字段和初始配置，不删除原有数据。初始化标记保证重复执行不重新添加已被管理员删除的默认规则。

已有原课程数据库先备份，再执行：

```bash
mysql -h 127.0.0.1 -u YOUR_USER -p elm_v2 < backend/db/migrations/007_platform_evolution.sql
mysql -h 127.0.0.1 -u YOUR_USER -p elm_v2 < backend/db/migrations/008_optional_features.sql
mysql -h 127.0.0.1 -u YOUR_USER -p elm_v2 < backend/db/migrations/009_points_snapshot.sql
```

已经执行过 007 和 008 的 MySQL 库只需补跑 009。它为 `points_event` 增加奖励数量、有效天数和说明，为 `points_operation` 增加来源。脚本可重复执行。

原 `user_asset` 的余额和积分在各账户首次访问时迁入新模块，已有账户不会再次导入。优惠券和会员数据继续使用原表。

## 钱包约定

保存钱包规则时必须明确传入整数 `graceDays`，范围为 0 至 365。0 表示无免息期。缺失、空值或小数会返回 HTTP 400 并保留原设置。

默认充值满1000元赠10%，提现手续费10%，免息30天，逾期日利率0.0005。透支额度按会员等级设置，钱包策略旧字段 `memberCreditLimit` 仅保留接口兼容。均可在运营中心相应页面调整。

`balance` 包含未消费的 `bonus` 奖励；`frozen` 单独保存未结算货款；`debt` 保存贷款本金。可提现本金为 `balance - bonus`。消费先使用奖励，余额不足时使用会员可用额度。首次透支时记录免息截止日和日利率。本金结清前追加透支沿用本周期条款，结清后新借款按当时的策略执行。会员失效后不能新增借款，原欠款仍可偿还。

提现输入为申请扣除的本金。充值1000元后余额1100、奖励100，提现1000时额外回收奖励100，手续费从本金内扣100，模拟到账900，余额归零。部分提现按剩余本金比例回收未用奖励。冻结资金与贷款额度不能直接提现。

顾客和商家的提现手续费按分向上取整。扣除手续费后到账金额必须大于 0 元，否则试算和正式提现均返回 HTTP 400（`PARAM_VERIFIED_FAILED`），余额、奖励金和流水保持不变。默认费率下，提现 0.01 元会被拒绝，提现 0.02 元到账 0.01 元。费率为零时允许提现 0.01 元。

利息按未还本金和经过的自然日计算，不复利。内部保留8位小数，实际应还利息保留到分，避免频繁查询抹去小额累计利息。还款先还利息，再按借款顺序归还本金。结清本金时不足一分的利息尾差免除。每次变更本金前先结息，按各笔未还借款保存的 `due_date` 和 `daily_rate` 计算。只有迁移前缺少借款明细的存量本金按账户起息日和当前策略计息。

`VirtualWallet` 内聚充值、扣款、提现、冻结、解冻、退款、借款计息和还款行为及资金不变量，Service负责事务和流程，Repository负责SQL。订单支付在同一事务内扣买家、增商家冻结款并写一条双钱包流水。收货解冻，取消时退回商家冻结款。支付、取消和收货结算先锁顾客资产，再处理积分和钱包，避免并行订单反向争抢锁；双钱包按ID顺序加锁，幂等检查使用当前加锁读取。

## 积分约定

新增和修改规则都要传入固定积分 `fixedPoints`、有效天数 `validityDays`、优先级 `priority` 和启用状态 `enabled`，前三项使用整数。订单规则的每元积分 `pointsPerYuan` 最多四位小数，最低实付 `minimumAmount` 最多两位小数。多余的末尾零不影响保存。超出精度的值在写库前返回 HTTP 400。签到和评价没有支付金额，必须将最低实付设为 0，通过 `fixedPoints` 设置固定奖励。运营中心会提示历史配置中存在正数门槛的签到或评价规则，管理员核对后重新保存即可。

积分抵扣规则中的 `pointsPerYuan` 表示抵扣 1 元需要多少积分，必须为 1 至 100000 的整数。兑换商品的库存、兑换所需积分、编辑前快照中的这两个值和顾客确认的 `expectedPointsCost` 都必须为整数。提交小数会返回 HTTP 400，原配置、库存和积分保持不变。

默认订单基础规则每元倍率1，再乘会员每元积分比例：普通0.1、白银0.5、黄金1、钻石1.5。评价10积分、签到5积分；订单和评价有效期30天，签到15天。默认100积分抵1元、每单最多抵20%，只允许整数元抵扣，比例可改成10积分抵1元等配置。支付页默认使用最多可抵积分，可切换纯现金或输入更少积分。

每个事件只使用优先级最高的一条有效基础规则，同优先级按ID从小到大。订单数量为“实付金额 × 基础规则比例 × 会员比例 × 促销倍率 + 固定积分”向下取整，单事件最多1000万积分。促销的日期、最低等级、金额区间及指定商品条件同时满足才生效，指定商品列表命中任意一件即可；多场促销择优先级最高的一场。禁用或删除所有对应来源基础规则后，该来源不再奖励。订单奖励基于扣除优惠和积分后的实付金额。时间按后端本地时区，Compose使用亚洲上海时区。

异步奖励在首次入队时确定积分数、有效天数和说明。规则变更、会员升级或延迟重试都不会改变这笔奖励。没有匹配规则时也会记录零分。发放时仍会核对退款和收货状态，有效期从实际发放时起算。升级前没有快照的待处理事件沿用原有计算流程。

积分按 `expires_at,id` 排序消费，并保存每次使用的批次分配。退款回到原批次，保留原有效期，过期的已用积分不恢复。旧订单无分配记录时建立30天有效期兼容退款批次。过期任务每分钟扫描，每轮最多100个账号；读写操作也在账号锁内先处理过期，后台延迟不会使超期积分仍可使用。

商城兑换在一个事务内校验本人地址、扣减库存和积分，保存商品、积分价格、地址快照，不提供取消和退款入口。所有新增资金和兑换写接口携带8至80位请求编号，同编号重试只生效一次。

订单支付、评价、签到、点赞、收藏和还款在业务事务中写入 `points_event`。支付奖励先记入冻结批次，收货同步解冻，取消同步撤销；消费者读取并锁定订单状态，晚到消息不会给已退款订单发奖，已完成订单直接获得可用积分。冻结积分也有有效期。后台每秒最多处理50条；失败至少间隔5秒重试，10次后标记FAILED，可在运营中心手动重试。发放批次、写流水和事件完成在同一事务中提交，唯一事件编号防止重复奖励。

启用RabbitMQ时，Outbox编号发往持久化直连交换器 `eleme.points.events` / 队列 `eleme.points.awards`，等待发布确认。确认后延迟30秒再次检查仍未完成的事件；重复投递由数据库幂等处理。消费异常记录重试并拒绝消息至死信队列 `eleme.points.failed`。连接或确认失败时打开30秒重连间隔，当前事件回退本地数据库消费者。数据库事件是最终重试依据。

Redis账户缓存最长30秒，且不超过最近批次到期时间；比例策略缓存5分钟。事务提交后更新用户/策略版本，查询写回前校验版本，避免并发旧读重新填入当前缓存。缓存失效异常时保留短TTL兜底，余额在短暂故障恢复窗口可能延迟刷新；扣款和兑换始终读取并锁定数据库，不使用缓存判断是否有足够积分。

## 会员与通知

| 等级 | 30天价格 | 每元积分 | 透支额度 | 首次等级奖励 | 每月抽奖 | 行为奖励 | 生日奖励 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 普通 | 0 | 0.1 | 0 | 0 | 0 | 0 | 20 |
| 白银 | 9.90 | 0.5 | 1000 | 100 | 1 | 5 | 50 |
| 黄金 | 29.90 | 1 | 5000 | 200 | 2 | 10 | 100 |
| 钻石 | 59.90 | 1.5 | 10000 | 300 | 3 | 15 | 200 |

价格、权益和奖池在会员营销设置页调整。购买从钱包扣费，不能透支购买会员；续费延长30天，升级保留剩余天数并收所选等级费用，不支持有效期内降级。每用户每等级只奖励一次。原课程演示免费体验会员接口仍仅在演示模式开放，已有有效会员兼容为白银；新页面统一走收费会员入口。

每月抽奖按用户行锁串行验证次数，按奖池万分比加权随机，单等级概率和必须为10000；请求编号重试不占次数。翻倍仅计算可用积分，单次最多100万奖励。等级/行为/生日积分默认30天，抽奖15天。点赞和收藏按用户、店铺、行为终身一次，还款按真实还款流水一次。生日设置后不可变，每年一次；2月29日生日在平年按2月28日发放。

到期提醒默认提前3天、60分钟检查，模板支持 `{points}` / `{expiresAt}`，每批次只发一条站内消息。生日按小时检查，到期积分每分钟清理。`POINTS_WORKER_ENABLED=false` 同时关闭这些后台任务。

借款记录从 008 迁移后开始，展示关联支付、本金、剩余本金、免息截止日、日利率和还款状态。退款仅按原支付单号冲减该笔未还本金，已偿还部分退回余额。比如订单 A 透支 100 元，已还 40 元，订单 B 另欠 60 元。取消 A 时冲减 A 的 60 元并退回余额 40 元，B 的欠款保持 60 元。退款流水的 `borrowed` 记录本次实际冲减的本金。

对于 008 之前有支付流水但没有借款明细的订单，先从钱包未还本金中减去全部有明细的未还本金。旧借款先借先还，因此按支付流水从新到旧分配剩余历史欠款。退款最多冲减原订单仍未偿还的本金，已退款的支付和已有借款明细的支付不参与分配。如果连支付流水也缺失，无法可靠判断原透支额，沿用旧订单余额退款逻辑。

## 接口入口

沿用JWT及 `{success,code,data,message}` 返回体。调用方身份由服务端认证上下文确定，无法传入任意用户ID。

| 角色 | 方法与路径 | 用途 |
| --- | --- | --- |
| 顾客 | `GET /api/v1/wallet/me` | 余额、奖励、冻结、本息、额度、规则 |
| 顾客 | `GET /api/v1/wallet/summary` | 账户资金对账汇总（可提现本金、待还本息、可用额度） |
| 顾客 | `GET /api/v1/wallet/transactions?limit=30` | 双钱包流水列表（兼容数组返回） |
| 顾客 | `GET /api/v1/wallet/transactions/page?limit=20` | 游标分页交易流水（含 `hasMore` 与 `nextBeforeId`） |
| 顾客 | `GET /api/v1/wallet/withdraw/preview?amount=400.00` | 提现试算（手续费、奖励回收、预计到账，不改动余额） |
| 顾客 | `GET /api/v1/wallet/loans?status=OVERDUE&limit=20` | 先按当日状态筛选，再分页。下一页传上一页末条借款的 ID 作为 `beforeId` |
| 顾客 | `GET /api/v1/wallet/recharge/preview?amount=1000` | 试算充值奖励，返回 `reward`、`rechargeThreshold` 和 `rewardRate` |
| 顾客 | `POST /api/v1/wallet/recharge` | JSON `{amount,requestKey,expectedBonus}`，`expectedBonus` 取试算返回的 `reward` |
| 顾客 | `POST /api/v1/wallet/withdraw` | JSON `{amount,requestKey,expectedNetReceived,expectedReclaimedBonus}` |
| 顾客 | `POST /api/v1/wallet/repay` | JSON `{amount,requestKey}`，用非奖励余额还款 |
| 商家 | `GET /api/v1/wallet/business/{businessId}` | 本人店铺余额与冻结款 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/summary` | 本人店铺资金对账汇总 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/transactions` | 本人店铺流水数组，默认返回最近 50 条 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/transactions/page` | 本人店铺游标分页流水 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/withdraw/preview?amount=400.00` | 本人店铺提现试算 |
| 商家 | `POST /api/v1/wallet/business/{businessId}/withdraw` | 本人店铺提现，确认字段与顾客提现相同 |
| 顾客 | `GET /api/v1/points/me` | 可用积分、3天内到期积分、批次与抵扣规则 |
| 顾客 | `GET /api/v1/points/transactions` | `kind`、`source`、`beforeId`、`limit`筛选明细 |
| 顾客 | `GET /api/v1/points/transactions/page` | 积分明细游标分页（含 `hasMore` 与 `nextBeforeId`） |
| 顾客 | `GET /api/v1/points/rules` | 查看已启用的积分规则 |
| 顾客 | `POST /api/v1/points/check-in` | 每日签到，同日只奖励一次 |
| 顾客 | `GET /api/v1/points/products` | 可兑换商品 |
| 顾客 | `POST /api/v1/points/redemptions` | JSON `{productId,addressId,requestKey,expectedProductName,expectedPointsCost}`，提交页面展示的名称和所需积分 |
| 顾客 | `GET /api/v1/points/redemptions` | 本人兑换记录 |
| 顾客 | `GET /api/v1/wallet/loans` | 借款历史，支持 `status`、`beforeId` 和 `limit`，默认 100 条 |
| 顾客 | `GET/POST /api/v1/loyalty/membership` | 权益查询 / JSON `{level,requestKey,expectedPrice}` 购买或续费，提交页面展示的价格 |
| 顾客 | `PUT /api/v1/loyalty/birthday` | JSON `{birthday}`首次设置生日 |
| 顾客 | `POST /api/v1/loyalty/birthday-reward` | 当天生日奖励幂等领取 |
| 顾客 | `POST /api/v1/loyalty/lottery/draw` | JSON `{requestKey}`抽奖 |
| 顾客 | `GET /api/v1/loyalty/lottery/records` | 本人最近100条抽奖记录 |
| 顾客 | `GET /api/v1/loyalty/promotions` | 进行中的促销 |
| 顾客 | `GET /api/v1/loyalty/promotions/{id}/foods` | 指定活动商品与购买入口 |
| 管理员 | `/api/v1/admin/evolution/optional/**` | 会员、奖池、促销CRUD、预警和邮件策略 |
| 管理员 | `GET /api/v1/admin/evolution/events/page` | 按状态筛选积分事件，支持向前翻页 |
| 管理员 | `POST /api/v1/admin/evolution/events/{id}/retry` | 仅将失败事件重新入队 |
| 管理员 | `PUT /api/v1/admin/evolution/products/{id}` | 修改兑换商品，附带编辑前的 `original` 快照 |
| 管理员 | `/api/v1/admin/evolution/**` | 钱包规则、积分规则CRUD、商品管理、事件重试、监控 |

旧版 `POST /api/v1/assets/membership` 仅在演示环境开放，免费开通 30 天白银会员。重复操作不会延长有效期、降低已有等级或发放付费开通奖励。旧账户只有有效到期日、没有付费等级时按白银会员计算权益，到期后恢复普通用户。

订单支付 `PUT /api/orders/status` 传入用户确认的实付金额 `expectedPayable`，使用积分抵扣时必填。服务端按订单、红包和积分规则计算最终价格。金额不符、积分不符合兑换比例或超过抵扣上限时，返回 HTTP 409 和 `QUOTE_CHANGED`，回滚订单状态和积分变动。支付页刷新价格后需要用户再次确认。未能加载积分规则时显示重试入口。钱包余额和可用透支分别换算为整数分后再求和。

请同步更新前后端。充值、积分兑换和购买或续费会员时，服务端会重新计算奖励或核对商品和价格。若与页面提交的确认值不一致，返回 HTTP 409 和 `QUOTE_CHANGED`，本次不入账、不扣款、不扣积分。页面刷新数据后需用户再次确认。使用原请求编号重试已完成的同一笔交易时，服务端先处理幂等校验，避免重复记账。

编辑兑换商品时，`original` 包含打开表单时的 `name`、`pointsCost`、`stock` 和 `enabled`。服务端锁定商品后核对这些值。若缺少快照或期间库存及其他字段有变动，返回 HTTP 409 和 `PRODUCT_CHANGED`。此时应加载最新商品再编辑。新增商品不需要快照。新增和编辑都必须明确提交库存和上架状态，漏传时返回 HTTP 400。兑换时若商品已售罄或下架，返回 HTTP 409 和 `PRODUCT_UNAVAILABLE`，页面刷新商品列表，本次不扣积分。

旧版 `POST /api/v1/assets/recharge` 需传入 `amount` 和 `requestKey`，并建议同时传入试算所得的 `expectedBonus`。省略该参数时按奖励为 0 校验，有奖励的充值会被拒绝。编号由 8 至 80 位字母、数字、下划线或短横线组成。新旧充值入口共用同一套幂等校验。同一用户重试同一笔充值应复用原编号，换金额复用编号会被拒绝。再次主动充值请使用新编号。

`GET /api/v1/assets/ledger` 按时间合并原资产、钱包和积分流水。列表项以 `source` 和 `id` 的组合作为唯一标识，来源分别为 `ASSET`、`WALLET`、`POINTS`。钱包金额为可用余额的实际变动，含充值赠送和提现回收的奖励。透支支付与退款冲减的本金在备注中单列。

### 查找和重试积分事件

在运营中心打开“事件队列”，点击“失败”，再点“加载更早的事件”可查看较早的失败记录。重试成功后事件转为待处理，失败计数清零，积分到账以实际处理结果为准。对已不处于失败状态的事件再次发起重试会返回 HTTP 409。

管理端使用 `GET /api/v1/admin/evolution/events/page?status=FAILED&limit=20`。状态可取 `PENDING`、`FAILED`、`DONE`，省略时查全部。服务端先筛选状态，再按编号降序返回 `items`，默认每页 20 条，最多 100 条。若 `hasMore` 为真，将 `nextBeforeId` 作为下一页的 `beforeId`，切换状态时清空游标。旧接口 `GET /api/v1/admin/evolution/events` 仍返回最近 100 条记录的数组。

### 流水翻页

钱包流水可以按 `type` 筛选，积分明细可以组合 `kind` 和 `source`。过期流水保留原积分来源，积分商城扣分可用 `source=MALL` 查询。两类接口的 `/transactions/page` 默认每页 20 条，服务端将 `limit` 限定在 1 到 100 之间。原有的 `/transactions` 仍返回数组。

以查询订单奖励为例，以下请求均使用顾客登录凭证。

1. 首次请求 `GET /api/v1/points/transactions/page?kind=EARN&source=ORDER&limit=20`，从响应的 `data.items` 读取明细。
2. 如果 `data.hasMore` 为真，且 `data.nextBeforeId` 为 85，在原请求后追加 `&beforeId=85`。下一页只取编号小于 85 的明细。
3. 当 `hasMore` 为假时停止翻页。切换类型、来源或店铺时，清空原列表与游标，重新请求第一页。

### 提现试算与对账

顾客用 `GET /api/v1/wallet/summary` 查看可提现本金、待还本息和可用额度。商家查询汇总、流水和提现试算时都要传本人店铺的 `businessId`。

按默认策略，钱包余额 1100 元，其中奖励金 100 元。请求 `GET /api/v1/wallet/withdraw/preview?amount=400.00` 后，手续费 `fee` 为 40 元，回收奖励 `reclaimedBonus` 为 40 元，预计到账 `netReceived` 为 360 元，预计余额 `remainingBalance` 为 660 元。试算不会扣款或新增流水。顾客和商家正式提现均需提交试算时的预计到账金额和回收奖励。上述试算对应的请求体为

```json
{
  "amount": 400.00,
  "requestKey": "withdraw_demo_001",
  "expectedNetReceived": 360.00,
  "expectedReclaimedBonus": 40.00
}
```

服务端在钱包锁内重新计算到账金额及回收奖励。任一金额变化时，返回 HTTP 409 和 `QUOTE_CHANGED`，不扣款。页面重新试算后由用户再次确认。已成功的同一请求重试仍只生效一次。

## 监控与扩展

独立JDK `HttpServer` 默认监听 `127.0.0.1:8888`，`/apistat` 输出HTML，`/apistat/data` 输出JSON。Compose内部绑定所有网卡，宿主机仅映射本机。只读监控端口无JWT，保持本机或受控内网访问，远程查看使用已认证的管理端。

主应用过滤器统计 `/api/` 请求，按方法和路由模板聚合；未匹配路由统一归入 `/api/UNMATCHED`，不记录查询参数、请求体或令牌。TPS为上一完整秒完成的请求数，趋势、峰值、平均延迟和错误率覆盖最近60个完整秒。HTTP错误指状态码≥400，原接口业务失败但HTTP200不算HTTP错误。

保存告警规则时，每一项都要提供接口 `endpoint`、指标 `metric`、阈值 `threshold`、冷却秒数 `cooldownSeconds` 和开关 `enabled`。阈值可以为 0，开关可以为 `false`，冷却秒数为 1 至 86400 的整数。任一项漏填或传入空值时返回 HTTP 400，整组规则保持原样。

告警接口填写 `*` 或请求方法和路由模板，例如 `GET /api/orders/detail`。系统统一请求方法大小写并清理多余空白，保留路径大小写。保存规则时拒绝查询参数、片段标识和重复的接口与指标组合。

默认规则在 TPS 严格超过 100 时告警，冷却时间为 60 秒。还可以按错误率（`ERROR_RATE`）、平均延迟（`LATENCY_MS`）和窗口最大延迟（`MAX_LATENCY_MS`）设置阈值。同一接口、同一指标优先使用已启用的指定接口规则，无论规则排列顺序如何。即使未超过指定阈值，也不再套用 `*` 阈值。禁用指定规则后恢复通配规则。规则保存在数据库中。指标和最近 200 条告警保存在进程内存中，重启后清空。

告警支持日志、管理员站内消息、SMTP 邮件和 Webhook。各通道共用有界线程池 `alertDispatchExecutor`，核心线程数为 2，最大线程数为 4，队列容量为 256。评估任务提交通知后继续执行。单次发送抛出异常时记录失败，线程池饱和时被拒绝的通知会被丢弃。可通过 `MonitoringService.deliveryStats()` 查看通道调用完成、失败和丢弃次数。

`WebhookAlertChannel` 优先读取数据库中的 `monitoring-webhook` 策略。没有该策略时，使用 `app.monitoring.webhook.enabled` 和 `app.monitoring.webhook.url`，默认关闭。启用并配置接收地址后，通道通过 HTTP POST 发送 JSON，包含 `time`、`endpoint`、`metric`、`actual` 与 `threshold`。新增监控条件可实现 `AlertCondition`，新增通知通道可实现 `AlertChannel`，并注册为 Spring Bean。

环境变量：`API_MONITOR_ENABLED`、`API_MONITOR_HOST`、`API_MONITOR_PORT`、`POINTS_WORKER_ENABLED`。集成测试关闭定时消费者和固定端口，独立服务器测试使用系统分配端口。
