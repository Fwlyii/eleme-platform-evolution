# 本机补测执行记录

本目录保存 2026-12-07 在 Windows 本机完成 `docs/LOCAL_VALIDATION_PROMPT.md` 清单时的脱敏记录。所有命令均在仓库根目录执行，口令只通过环境变量或未跟踪的 `.env` 传入，未写入本目录。

## 环境

| 项目 | 值 |
| --- | --- |
| 日期与时区 | 2026-12-07，Asia/Shanghai（UTC+8） |
| 操作系统 | Windows，Docker Desktop 29.3.1（Linux 容器） |
| 代码版本 | `3e2374b089f8c311c937790aa19f7d64a48cd4d8`（`git rev-parse HEAD`） |
| JDK | Eclipse Temurin 17.0.21.1（`C:\tools\jdk-17.0.21.1+2`） |
| Node / npm | Node 25.2.1 / npm 11.6.2（前端构建镜像为 Node 20） |
| 中间件 | MySQL 8.0.40、Redis 7.4-alpine、RabbitMQ 4.1-management-alpine、Mailpit v1.24 |
| 演示入口 | 前端 <http://127.0.0.1:18081>，后端 <http://127.0.0.1:18080>，监控 <http://127.0.0.1:8888/apistat>，邮件 <http://127.0.0.1:18025> |

## 命令与退出码

| 步骤 | 命令 | 退出码 / 结果 |
| --- | --- | --- |
| 生成配置 | `bash scripts/ensure-demo-env.sh` | 0，生成未跟踪 `.env` |
| 启动编排（首次） | `docker compose -f docker-compose.demo.yml up -d --build` | migrate 退出 1（MySQL 初始化竞态） |
| 启动编排（重试） | `docker compose -f docker-compose.demo.yml up -d` | 0，migrate `Exited (0)`，六项服务运行 |
| 默认后端套件 | `./backend/mvnw.cmd -f backend/pom.xml test` | 0，398 项：394 通过、4 跳过 |
| 前端测试 | `node --test --test-reporter=tap tests/*.test.mjs` | 0，243 项通过 |
| 生产构建 | `node node_modules/@vue/cli-service/bin/vue-cli-service.js build` | 0，`DONE Build complete.` |
| 仓库 / 架构 / 脚本 | `check-repository.mjs`、`check-architecture.sh`、`node --test` | 0；18 项架构约束、3 项脚本测试 |
| 原生中间件套件 | `bash scripts/test-native-services.sh` | 0，79 项通过；`NativeInfrastructureJourneyTest` 4 项、0 跳过 |
| 结果归档 | `python scripts/report/capture_validation.py ...` | 0，写入 `evidence/validation-summary.json` |
| 报告生成 | `python scripts/report/finalize_report.py` | 0，PDF 78 页、DOCX 同步生成 |
| 报告核验 | `python scripts/report/verify_report.py` | 0，零空白页、零孤行、零低填充页 |

原生套件使用专用测试库 `eleme_evolution_test`、`order_snapshot_test`、`eleme_infrastructure_test`，Redis 第 14 号库，RabbitMQ 虚拟主机 `eleme-native-test`；三个测试库只导入结构与 003/005/007/008 迁移，不导入演示种子。

## 记录文件

| 文件 | 内容 |
| --- | --- |
| `permissions.txt` | 顾客、商家、管理员与未登录身份对钱包和运营接口的实际 HTTP 状态 |
| `faults-redis.log` | 停用本环境 Redis 前后积分读取、签到写入、缓存键与恢复窗口 |
| `faults-rabbitmq.log` | 停用本环境 RabbitMQ 期间的事件状态、落账次数、队列拓扑与重连 |
| `mysql-audit.txt` | 订单 1034 的订单行、双钱包、资金流水、积分事件、操作与批次查询 |
| `../../local-capture.json` | 33 张本机截图的路径、SHA-256、日期、环境、场景与无指针确认 |
| `../native-junit/` | 本次原生套件的 Surefire XML（Evolution、订单快照、原生基础设施） |
| `../native-summary.txt` | 原生套件日志摘要 |

## 未完成项

本目录原始记录的复核范围、截图对应关系与补查说明见 [REVIEW.md](REVIEW.md)。报告当前统计以重新生成后的 `verification.json` 为准；上面的生成页数为当时执行记录。

- RabbitMQ 消费者暂停状态下，持久消息跨 broker 重启后仍只投递一次的专项场景未构造，保留为未验证。
- 顾客端页面只在待付款状态显示取消按钮；已支付未接单订单的取消按页面相同的 `PUT /api/orders/status` 接口执行，接口返回后页面显示结果，未改动业务代码。
- 首次启动的 migrate 竞态与迁移客户端字符集问题已记录；Compose 已补 `--default-character-set=utf8mb4`，已写入的三张表按原始字节还原。
