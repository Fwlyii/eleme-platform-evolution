# 饿了吧 · 平台演进实践

基于上一课程的 [轻量外卖平台](https://github.com/Fwlyii/lightweight-takeout-platform) 继续开发，完成 `guide/26271-软件工程中级实践-任务书.pdf` 要求的代码重构、虚拟钱包、积分管理和API监控告警，保留顾客、商家、骑手、管理员四端的原有功能。

技术栈：Vue 3、Java 17、Spring Boot 3、MyBatis / Spring JDBC、MySQL 8、Redis、RabbitMQ、SMTP。新增代码位于当前仓库 `main` 分支，`guide/` 保留原始任务书与参考材料，实验报告已生成于 [实验报告 (DOCX)](docs/软件工程中级实践-饿了吧平台演进实验报告.docx) 与 [实验报告 (PDF)](docs/软件工程中级实践-饿了吧平台演进实验报告.pdf)。

实验报告已于 2026 年 12 月 7 日修订，包含七章正文与 A–G 分类附录，采用单页一级目录、并排图与局部放大。报告区分本机真实环境验证、独立 H2 浏览器截图和历史中间件证据；任务书对照及分层、计息、告警等质量改进项见 [代码审查记录](docs/CODE_REVIEW.md)，生成与排版核验说明见 [实验报告说明](docs/REPORT.md)。

本轮已在本机 Docker Compose 完整环境（MySQL、Redis、RabbitMQ、Mailpit）完成真实中间件回归与四端取证：`NativeInfrastructureJourneyTest` 4 项全部通过，另新增 33 张无指针叠层的真实页面截图，并完成 Redis/RabbitMQ 故障演练与同一订单的 MySQL 账本核对。复现步骤与证据索引见 [本机补测清单](docs/LOCAL_VALIDATION_PROMPT.md) 与 `docs/report-assets/evidence/local/`。

28 张 UML 与结构图已统一为黑白矢量图，保留可编辑来源；封面只列成员学号和姓名。真实中间件与四端联调的 [本机补测清单](docs/LOCAL_VALIDATION_PROMPT.md) 已执行完毕，文档保留为复现步骤；后续复测仍应按文档更新图片、报告内容与 PDF / Word。

## 运行

安装 Docker 和 Docker Compose，在仓库根目录执行：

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

- **虚拟钱包**：DDD充血模型、可配置充值奖励、提现手续费和奖励回收、双钱包流水、订单原子转账、商家货款冻结和收货解冻、取消退款、会员透支、免息期、逾期日息、还款。
- **积分管理**：支付奖励冻结、收货解冻、取消撤销；评价、签到、生日和会员行为奖励；临近过期优先抵扣，退款保留有效期，定时过期与到期提醒；积分商城、库存和地址校验；可用、冻结、总积分及流水查询；结算默认使用积分并支持纯现金。
- **会员与营销扩展**：白银/黄金/钻石收费开通及续费、分级透支额度和积分比例、一次性等级奖励、月度概率抽奖和记录；时间、金额区间、会员等级、指定商品组合促销及优先级；首页活动展示和商品购买入口；运营端可配置权益、奖池及通知。
- **缓存与异步消息**：Redis Cache-Aside缓存积分账户和抵扣比例，事务提交后失效；RabbitMQ持久化队列、发布确认、死信队列；数据库Outbox保证重试和幂等，Redis或RabbitMQ故障时自动回退数据库处理。
- **监控告警**：按路由模板采集TPS、延迟和HTTP错误率，可配置阈值、冷却时间，支持日志、管理员站内消息和SMTP邮件，独立 `SimpleHttpServer` 输出表格和趋势图，提供条件和通知通道扩展接口。
- **重构**：拆分资产聚合、钱包领域行为、积分批次、规则和事件处理的职责，统一订单支付、退款和收货的资产结算入口，保留原接口兼容适配。

## 目录

```text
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
frontend/                    Vue页面、接口封装、前端测试
docs/                        部署、开发与原有地图说明
guide/                       任务书与参考报告原件
scripts/                     配置、部署和仓库检查工具
docker-compose.demo.yml      完整本地演示环境
```

## 验证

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
