# 开发说明

本文件说明代码约定和运行方法，不是实验报告。

## 数据库升级

Compose启动时，`migrate` 服务在原有迁移后依次执行 `backend/db/migrations/007_platform_evolution.sql` 和 `008_optional_features.sql`，成功后才启动后端。迁移只新增表和初始配置，不删除原有数据，初始化标记保证重复执行不重新添加已被管理员删除的默认规则。

已有原课程数据库先备份，再执行：

```bash
mysql -h 127.0.0.1 -u YOUR_USER -p elm_v2 < backend/db/migrations/007_platform_evolution.sql
mysql -h 127.0.0.1 -u YOUR_USER -p elm_v2 < backend/db/migrations/008_optional_features.sql
```

原 `user_asset` 的余额和积分在各账户首次访问时迁入新模块，已有账户不会再次导入。优惠券和会员数据继续使用原表。

## 钱包约定

默认充值满1000元赠10%，提现手续费10%，免息30天，逾期日利率0.0005。透支额度按会员等级设置，钱包策略旧字段 `memberCreditLimit` 仅保留接口兼容。均可在运营中心相应页面调整。

`balance` 包含未消费的 `bonus` 奖励；`frozen` 单独保存未结算货款；`debt` 保存贷款本金。可提现本金为 `balance - bonus`。消费先使用奖励，余额不足时使用会员可用额度。透支采用循环账户，免息期从最早未清本金日期开始，后续借款沿用该到期日。会员失效后不能新增借款，原欠款仍可偿还。

提现输入为申请扣除的本金。充值1000元后余额1100、奖励100，提现1000时额外回收奖励100，手续费从本金内扣100，模拟到账900，余额归零。部分提现按剩余本金比例回收未用奖励。冻结资金与贷款额度不能直接提现。

利息按未还本金和经过的自然日计算，不复利。内部保留8位小数，实际应还利息保留到分，避免频繁查询抹去小额累计利息。还款先还利息，再还本金；结清本金时不足一分的利息尾差免除。当前不保存历史利率版本，修改配置影响之后的计息操作，演示时应避免回溯调整未结清借款规则。

`VirtualWallet` 内聚充值、扣款、提现、冻结、解冻、退款、借款计息和还款行为及资金不变量，Service负责事务和流程，Repository负责SQL。订单支付在同一事务内扣买家、增商家冻结款并写一条双钱包流水；收货解冻；取消回退冻结款及借款本金。支付、取消和收货结算先锁顾客资产，再处理积分和钱包，避免并行订单反向争抢锁；双钱包按ID顺序加锁，幂等检查使用当前加锁读取。

## 积分约定

默认订单基础规则每元倍率1，再乘会员每元积分比例：普通0.1、白银0.5、黄金1、钻石1.5。评价10积分、签到5积分；订单和评价有效期30天，签到15天。默认100积分抵1元、每单最多抵20%，只允许整数元抵扣，比例可改成10积分抵1元等配置。支付页默认使用最多可抵积分，可切换纯现金或输入更少积分。

每个事件只使用优先级最高的一条有效基础规则，同优先级按ID从小到大。订单数量为“实付金额 × 基础规则比例 × 会员比例 × 促销倍率 + 固定积分”向下取整，单事件最多1000万积分。促销的日期、最低等级、金额区间及指定商品条件同时满足才生效，指定商品列表命中任意一件即可；多场促销择优先级最高的一场。禁用或删除所有对应来源基础规则后，该来源不再奖励。订单奖励基于扣除优惠和积分后的实付金额。时间按后端本地时区，Compose使用亚洲上海时区。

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

借款记录展示支付关联、本金、剩余本金、免息截止及待还/逾期/已还清状态；还款先付利息，再按借款顺序减本金；退款优先冲减对应借款。循环账户沿用最早未结本金的免息截止日，账户本息为最终账务值，记录功能从008迁移后新增借款开始。

## 接口入口

沿用JWT及 `{success,code,data,message}` 返回体。调用方身份由服务端认证上下文确定，无法传入任意用户ID。

| 角色 | 方法与路径 | 用途 |
| --- | --- | --- |
| 顾客 | `GET /api/v1/wallet/me` | 余额、奖励、冻结、本息、额度、规则 |
| 顾客 | `GET /api/v1/wallet/summary` | 账户资金对账汇总（可提现本金、待还本息、可用额度） |
| 顾客 | `GET /api/v1/wallet/transactions?limit=30` | 双钱包流水列表（兼容数组返回） |
| 顾客 | `GET /api/v1/wallet/transactions/page?limit=20` | 游标分页交易流水（含 `hasMore` 与 `nextBeforeId`） |
| 顾客 | `GET /api/v1/wallet/withdraw/preview?amount=400.00` | 提现试算（手续费、奖励回收、预计到账，不改动余额） |
| 顾客 | `POST /api/v1/wallet/recharge` | JSON `{amount,requestKey}`充值 |
| 顾客 | `POST /api/v1/wallet/withdraw` | 同上，提现 |
| 顾客 | `POST /api/v1/wallet/repay` | 同上，用非奖励余额还款 |
| 商家 | `GET /api/v1/wallet/business/{businessId}` | 本人店铺余额与冻结款 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/summary` | 本人店铺资金对账汇总 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/transactions` | 本人店铺流水数组，默认返回最近 50 条 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/transactions/page` | 本人店铺游标分页流水 |
| 商家 | `GET /api/v1/wallet/business/{businessId}/withdraw/preview?amount=400.00` | 本人店铺提现试算 |
| 商家 | `POST /api/v1/wallet/business/{businessId}/withdraw` | 本人店铺提现 |
| 顾客 | `GET /api/v1/points/me` | 可用积分、3天内到期积分、批次与抵扣规则 |
| 顾客 | `GET /api/v1/points/transactions` | `kind`、`source`、`beforeId`、`limit`筛选明细 |
| 顾客 | `GET /api/v1/points/transactions/page` | 积分明细游标分页（含 `hasMore` 与 `nextBeforeId`） |
| 顾客 | `GET /api/v1/points/rules` | 查看已启用的积分规则 |
| 顾客 | `POST /api/v1/points/check-in` | 每日签到，同日只奖励一次 |
| 顾客 | `GET /api/v1/points/products` | 可兑换商品 |
| 顾客 | `POST /api/v1/points/redemptions` | JSON `{productId,addressId,requestKey}` |
| 顾客 | `GET /api/v1/points/redemptions` | 本人兑换记录 |
| 顾客 | `GET /api/v1/wallet/loans` | 借款历史，支持 `status`、`beforeId` 和 `limit`，默认 100 条 |
| 顾客 | `GET/POST /api/v1/loyalty/membership` | 权益查询 / JSON `{level,requestKey}`购买续费 |
| 顾客 | `PUT /api/v1/loyalty/birthday` | JSON `{birthday}`首次设置生日 |
| 顾客 | `POST /api/v1/loyalty/birthday-reward` | 当天生日奖励幂等领取 |
| 顾客 | `POST /api/v1/loyalty/lottery/draw` | JSON `{requestKey}`抽奖 |
| 顾客 | `GET /api/v1/loyalty/lottery/records` | 本人最近100条抽奖记录 |
| 顾客 | `GET /api/v1/loyalty/promotions` | 进行中的促销 |
| 顾客 | `GET /api/v1/loyalty/promotions/{id}/foods` | 指定活动商品与购买入口 |
| 管理员 | `/api/v1/admin/evolution/optional/**` | 会员、奖池、促销CRUD、预警和邮件策略 |
| 管理员 | `/api/v1/admin/evolution/**` | 钱包规则、积分规则CRUD、商品管理、事件重试、监控 |

原资产概览、优惠券、会员接口保持兼容。新增页面使用带请求编号的钱包接口。订单支付、取消、收货和评价保持原HTTP入口，内部调用新模块。

### 流水翻页

钱包流水可以按 `type` 筛选，积分明细可以组合 `kind` 和 `source`。两类接口的 `/transactions/page` 默认每页 20 条，服务端将 `limit` 限定在 1 到 100 之间。原有的 `/transactions` 仍返回数组。

以查询订单奖励为例，以下请求均使用顾客登录凭证。

1. 首次请求 `GET /api/v1/points/transactions/page?kind=EARN&source=ORDER&limit=20`，从响应的 `data.items` 读取明细。
2. 如果 `data.hasMore` 为真，且 `data.nextBeforeId` 为 85，在原请求后追加 `&beforeId=85`。下一页只取编号小于 85 的明细。
3. 当 `hasMore` 为假时停止翻页。切换类型、来源或店铺时，清空原列表与游标，重新请求第一页。

### 提现试算与对账

顾客用 `GET /api/v1/wallet/summary` 查看可提现本金、待还本息和可用额度。商家查询汇总、流水和提现试算时都要传本人店铺的 `businessId`。

按默认策略，钱包余额 1100 元，其中奖励金 100 元。请求 `GET /api/v1/wallet/withdraw/preview?amount=400.00` 后，手续费 `fee` 为 40 元，回收奖励 `reclaimedBonus` 为 40 元，预计到账 `netReceived` 为 360 元，预计余额 `remainingBalance` 为 660 元。试算不会扣款或新增流水。正式提现仍需提交金额和请求编号，按提交时的余额及策略重新计算。

## 监控与扩展

独立JDK `HttpServer` 默认监听 `127.0.0.1:8888`，`/apistat` 输出HTML，`/apistat/data` 输出JSON。Compose内部绑定所有网卡，宿主机仅映射本机。只读监控端口无JWT，保持本机或受控内网访问，远程查看使用已认证的管理端。

主应用过滤器统计 `/api/` 请求，按方法和路由模板聚合；未匹配路由统一归入 `/api/UNMATCHED`，不记录查询参数、请求体或令牌。TPS为上一完整秒完成的请求数，趋势、峰值、平均延迟和错误率覆盖最近60个完整秒。HTTP错误指状态码≥400，原接口业务失败但HTTP200不算HTTP错误。

默认规则在 TPS 严格超过 100 时告警，冷却时间为 60 秒。还可以按错误率（`ERROR_RATE`）、平均延迟（`LATENCY_MS`）和窗口最大延迟（`MAX_LATENCY_MS`）设置阈值。规则保存在数据库中。指标和最近 200 条告警保存在进程内存中，重启后清空。

告警支持日志、管理员站内消息、SMTP 邮件和 Webhook。各通道共用有界线程池 `alertDispatchExecutor`，核心线程数为 2，最大线程数为 4，队列容量为 256。评估任务提交通知后继续执行。单次发送抛出异常时记录失败，线程池饱和时被拒绝的通知会被丢弃。可通过 `MonitoringService.deliveryStats()` 查看通道调用完成、失败和丢弃次数。

`WebhookAlertChannel` 优先读取数据库中的 `monitoring-webhook` 策略。没有该策略时，使用 `app.monitoring.webhook.enabled` 和 `app.monitoring.webhook.url`，默认关闭。启用并配置接收地址后，通道通过 HTTP POST 发送 JSON，包含 `time`、`endpoint`、`metric`、`actual` 与 `threshold`。新增监控条件可实现 `AlertCondition`，新增通知通道可实现 `AlertChannel`，并注册为 Spring Bean。

环境变量：`API_MONITOR_ENABLED`、`API_MONITOR_HOST`、`API_MONITOR_PORT`、`POINTS_WORKER_ENABLED`。集成测试关闭定时消费者和固定端口，独立服务器测试使用系统分配端口。
