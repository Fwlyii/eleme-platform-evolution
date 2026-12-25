# 饿了么 · 平台演进实践

基于 [轻量外卖平台](https://github.com/Fwlyii/lightweight-takeout-platform) 演进开发，围绕**代码重构、虚拟钱包、积分管理、会员营销、缓存与异步消息、API 监控告警**六大主题扩展系统能力，并完整保留顾客、商家、骑手、管理员四端原有功能。

- **技术栈**：Vue 3、Java 17、Spring Boot 3、MyBatis / Spring JDBC、MySQL 8、Redis、RabbitMQ、SMTP
- **实验报告**：[DOCX 版](docs/软件工程中级实践-饿了吧平台演进实验报告.docx) ｜ [PDF 版](docs/软件工程中级实践-饿了么平台演进实验报告.pdf)
- **相关文档**：[开发说明](docs/DEVELOPMENT.md) ｜ [部署说明](docs/DEPLOYMENT.md) ｜ [重构记录](docs/COURSE_REFACTOR.md) ｜ [代码审查](docs/CODE_REVIEW.md) ｜ [报告说明](docs/REPORT.md) ｜ [基线来源](docs/UPSTREAM.md)

升级时请同步部署前后端。充值、提现、积分兑换、会员购买和商品编辑增加了确认字段，详见[开发说明](docs/DEVELOPMENT.md)。

## 快速启动

安装 Docker 和 Docker Compose 后，在仓库根目录执行：

```bash
bash scripts/ensure-demo-env.sh
docker compose -f docker-compose.demo.yml up -d --build
```

| 入口 | 地址 / 位置 |
| --- | --- |
| 前端 | http://localhost:18081/index |
| 后端 | http://localhost:18080 |
| 独立API监控页 | http://127.0.0.1:8888/apistat |
| 钱包和积分 | 顾客登录 → 我的 → 钱包与优惠 → 钱包管理 / 积分中心 |
| 商家收款 | 商家登录 → 店铺详情 → 店铺钱包 |
| 运营配置 | 管理员登录 → 底部“运营中心” |
| 会员、抽奖与生日奖励 | 顾客登录 → 钱包与优惠 → 开通与续费 |
| 积分促销 | 首页活动卡片 → 活动商品 → 立即购买 |
| 邮件演示收件箱 | http://localhost:18025 |
| RabbitMQ管理台 | http://localhost:15672；用户名 `eleme`，密码由 `RABBITMQ_PASSWORD` 配置 |

演示账号和本地开发方式见 [部署说明](docs/DEPLOYMENT.md)。充值、提现、第三方支付均为课程模拟交易。启动时自动执行新增数据库迁移，已有数据库的升级方式见 [开发说明](docs/DEVELOPMENT.md)。

## 本次开发内容

- **虚拟钱包**：DDD充血模型、可配置充值奖励、提现试算与手续费/奖励回收、双钱包游标分页流水与资金汇总、订单原子转账、商家货款冻结和收货解冻、取消退款、会员透支、免息期、逾期日息、还款。
- **积分管理**：支付奖励冻结、收货解冻、取消撤销；评价、签到、生日和会员行为奖励；临近过期优先抵扣，退款保留有效期，定时过期与到期提醒；积分商城、库存和地址校验；可用、冻结、总积分及游标分页明细查询；结算默认使用积分并支持纯现金。
- **会员与营销扩展**：白银/黄金/钻石收费开通及续费、分级透支额度和积分比例、一次性等级奖励、月度概率抽奖和记录；时间、金额区间、会员等级、指定商品组合促销及优先级；首页活动展示和商品购买入口；运营端可配置权益、奖池及通知。
- **缓存与异步消息**：Redis Cache-Aside缓存积分账户和抵扣比例，事务提交后失效；RabbitMQ持久化队列、发布确认、死信队列；数据库Outbox保证重试和幂等，Redis或RabbitMQ故障时自动回退数据库处理。
- **监控告警**：按路由模板采集TPS、平均/峰值延迟和HTTP错误率，可配置阈值与冷却时间；告警通知经独立有界异步线程池分发，支持日志、管理员站内消息、SMTP邮件及Webhook通道；独立 `SimpleHttpServer` 输出支持筛选与排序的监控看板。
- **重构与工程质量**：钱包、积分和会员模块按 Controller、Service、Repository 分层。接口使用强类型响应，订单和钱包状态由枚举表示。

## 目录

```text
.github/workflows/ci.yml     GitHub Actions 持续集成与质量检查
backend/                     后端源码、测试、Maven Wrapper
  src/main/java/elm_bk/
    wallet/                  controller / service / domain / repository
    points/                  controller / service / domain / repository
    loyalty/                 会员、抽奖、促销、生日与到期提醒
    monitoring/              指标、告警策略、独立HTTP服务
    evolution/               运营配置与公共请求校验
  db/schema/                 原有数据库结构
  db/seeds/                  原有演示数据
  db/migrations/007_*.sql     核心模块增量迁移
  db/migrations/008_*.sql     扩展功能增量迁移
  db/migrations/009_*.sql     积分奖励快照和流水来源升级
frontend/                    Vue页面、接口封装、前端测试
docs/                        部署、开发与原有地图说明
scripts/                     配置、部署和仓库检查工具
docker-compose.demo.yml      完整本地演示环境
```

## 验证

面向 `main` 的拉取请求和推送到 `main` 的提交都会触发 [GitHub Actions](.github/workflows/ci.yml)。流水线分别运行仓库与架构检查、Java 17 后端测试、Node.js 22 前端测试与生产构建。

钱包与积分接口的分页参数、提现试算示例和告警通道配置见[开发说明](docs/DEVELOPMENT.md)。本地可从项目根目录执行以下命令。

```bash
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
cd backend
./mvnw test
cd ..
node scripts/check-repository.mjs
bash scripts/check-architecture.sh
```

真实MySQL、Redis和RabbitMQ联调可执行 `bash scripts/test-native-services.sh`，专用测试库及环境变量配置见 [部署说明](docs/DEPLOYMENT.md#11-无docker的真实服务回归)。

新增测试覆盖冻结结算、奖励回收、借款计息、透支退款、会员购买续费、抽奖并发限额、生日和行为奖励去重、积分过期与预警、组合活动优先级、缓存故障和失效、消息确认与降级、邮件配置、事务回滚、权限、监控窗口和独立HTTP端口。开发机需要Java 17和Node.js 20或以上。

基线版本与继承范围见 [UPSTREAM.md](docs/UPSTREAM.md)。
