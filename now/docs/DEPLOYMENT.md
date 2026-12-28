# 部署文档

本文介绍完整系统的本地部署步骤，需求和业务流程见 [任务要求与功能说明](DEVELOPMENT.md)。

## 本地部署

### 1. 环境准备

推荐使用 Docker Compose，一次启动前端、后端和 MySQL，无需在宿主机单独安装 Node.js、Java 或 MySQL。

需要：

- Git。
- Docker Desktop（macOS / Windows）或 Docker Engine + Compose v2（Linux）；启动前确认 Docker 服务正在运行。
- macOS / Linux 终端，或 Windows 的 Git Bash / WSL；自动生成配置需要 Bash 和 OpenSSL。
- 能访问 GitHub、Docker 镜像仓库、npm 和 Maven 依赖仓库的网络。首次构建需要下载依赖。
- 本机端口 `18081`、`18080`、`13306`、`8888`、`15672`、`18025` 未被其他服务占用。

先检查：

```bash
git --version
docker --version
docker compose version
```

### 2. 获取完整代码

```bash
git clone --branch main https://github.com/Fwlyii/eleme-platform-evolution.git
cd eleme-platform-evolution/now
```

后续命令均从当前版本目录执行，另有说明的除外。两个版本共用宿主机端口，切换前在原版本目录运行 `docker compose -f docker-compose.demo.yml stop`。

### 3. 生成本地配置

在已安装 Bash 和 OpenSSL 的终端执行：

```bash
bash scripts/ensure-demo-env.sh
```

脚本会在本地 `.env` 中生成随机 `JWT_SECRET`，不会提交到 Git。已有有效密钥不会被覆盖。

也可复制当前版本目录下的 `.env.example` 为 `.env`，运行 `openssl rand -hex 64`，把输出粘贴到 `.env` 的 `JWT_SECRET=` 后面，替换示例值。

基础浏览、下单等流程无需外部 AI 密钥。可选配置按需要填入 `.env`：

| 配置 | 用途 |
| --- | --- |
| `DEEPSEEK_API_KEY` | 外部文字模型 |
| `DASHSCOPE_API_KEY`、`DASHSCOPE_BASE_URL` | 图片、语音识别服务 |
| `DASHSCOPE_VISION_MODEL`、`DASHSCOPE_SPEECH_MODEL` | 对应模型名称 |
| `VUE_APP_AMAP_KEY` | 前端地图选址；修改后需要重新构建前端 |

未配置外部能力时，相关 AI 或地图功能可能不可用，不影响验证普通点餐流程。不要填写他人的密钥。

### 4. 构建并启动

```bash
docker compose -f docker-compose.demo.yml up -d --build
docker compose -f docker-compose.demo.yml ps -a
```

首次启动过程：

1. MySQL 创建 `elm_v2` 数据库并导入表结构、演示数据。
2. `migrate` 执行订单名称快照、购物车备注、钱包、积分、会员与奖励快照迁移。成功后显示 `Exited (0)`，这是正常结果。
3. 后端使用 JDK 17 启动；前端由 Node.js 20 构建后通过 Nginx 提供服务。

查看启动日志：

```bash
docker compose -f docker-compose.demo.yml logs --tail=100 mysql migrate backend frontend
```

### 5. 访问地址

| 服务 | 地址 |
| --- | --- |
| 前端首页 | [http://localhost:18081/index](http://localhost:18081/index) |
| 后端接口根地址 | `http://localhost:18080`（不是独立网页首页） |
| Swagger 接口文档 | [http://localhost:18080/swagger-ui/index.html](http://localhost:18080/swagger-ui/index.html) |
| MySQL 调试连接 | `127.0.0.1:13306`，数据库 `elm_v2` |

前端通过 Nginx 同源代理访问后端，无需手工修改 API 地址。以上端口默认仅绑定本机。

### 6. 本地演示账号与验收

以下账号只适用于新建的本地演示数据库，初始密码均为 `Demo1234!`。在登录页选择对应角色。

| 角色 | 用户名 |
| --- | --- |
| 顾客 | `demo_user` |
| 商家 | `demo_merchant` |
| 骑手 | `demo_rider` |
| 待审核骑手 | `demo_rider_candidate` |
| 管理员 | `demo_admin` |

建议使用不同浏览器或独立浏览器会话登录不同角色，避免一个会话切换账号影响另一角色操作。

建议验收顺序：浏览商家 → 加入购物车 → 选择外送地址或自取 → 提交订单 → 模拟支付 → 商家接单与备餐 → 骑手配送（外送） → 顾客确认收货。再检查取消订单、库存不足等异常场景。跨商家商品需要分别结算。

演示支付不会向真实支付宝或微信扣款，不要进行真实转账。不得将共享演示管理员账号用于正式生产环境。

### 7. 暂停、恢复和数据注意事项

临时停止和恢复时使用：

```bash
docker compose -f docker-compose.demo.yml stop
docker compose -f docker-compose.demo.yml start
```

当前 MySQL 配置没有声明固定名称的数据卷。不要把删除容器、`down -v` 或重建数据库作为日常更新步骤；重新创建容器可能无法自动接回原有匿名数据卷。保留数据的环境应先备份数据库，再规划持久化数据卷和迁移。

初始化 SQL 仅在 MySQL 数据目录首次创建时运行。已有数据库不能靠重新启动来重复导入演示数据，也不要盲目执行 `backend/db/migrations/legacy/` 中的全部脚本。上传文件保存在当前版本目录的 `runtime-uploads/`，备份时一并保留。

### 8. 常见问题

| 现象 | 检查方式 |
| --- | --- |
| 提示缺少 `JWT_SECRET` | 确认根目录 `.env` 已生成且已替换示例密钥 |
| 无法连接 Docker | 打开 Docker Desktop，或启动 Docker 服务 |
| 端口占用 | 检查是否已经启动另一套项目，先停止冲突服务 |
| 镜像、npm、Maven 下载失败 | 检查网络及 Docker 代理配置，修复后重新构建 |
| 前端能打开但接口失败 | 查看 `backend`、`mysql`、`migrate` 日志，确认数据库就绪、迁移成功 |
| `migrate` 显示退出 | `Exited (0)` 表示成功；非零退出码才需要排查日志 |
| 登录失败 | 选择正确角色；确认数据库确实导入了演示种子，旧库密码可能不同 |
| 模拟充值返回 HTTP 409，提示仅在课程演示环境开放 | 手动启动时按第 9 节为后端设置 `APP_DEMO_ENABLED=true` 并重启。演示版 Compose 已设置该变量 |
| 语音、图片或地图不可用 | 检查可选配置、浏览器权限与服务额度 |

### 9. 不使用 Docker 的开发方式

单独启动前后端时，需要先准备 MySQL 8、Node.js 20 和 JDK 17。

在新的本地数据库中，依次导入 `backend/db/schema/elm_v2.sql`、`backend/db/seeds/demo-seed.sql`、`rider-demo-seed.sql` 和 `demo-showcase-seed.sql`，再执行 `backend/db/migrations/003_order_name_snapshot.sql`、`005_cart_order_remarks.sql`、`007_platform_evolution.sql`、`008_optional_features.sql`、`009_points_snapshot.sql`。这些步骤用于新的本地环境，已有数据库先备份，按需执行增量迁移。

根据 `backend/.env.example` 设置 `DB_URL`、`DB_USERNAME`、`DB_PASSWORD` 和随机生成的 `JWT_SECRET`。Maven 不会自动读取 `.env`，请在启动后端的终端或 IDE 运行配置中设置环境变量。

仅在本地课程演示时启用 `APP_DEMO_ENABLED=true`，以便测试模拟充值和模拟支付。该开关默认关闭，正式环境保持关闭。在 `backend` 目录用 Bash 或 Zsh 启动演示：

```bash
SERVER_PORT=18080 APP_DEMO_ENABLED=true ./mvnw spring-boot:run
```

Windows PowerShell 可在 `backend` 目录执行以下命令：

```powershell
$env:SERVER_PORT = '18080'
$env:APP_DEMO_ENABLED = 'true'
.\mvnw.cmd spring-boot:run
```

另开一个终端，在 `frontend` 目录执行：

```bash
npm ci
npm run serve
```

前端开发地址以终端输出为准，默认端口为 `8080`；默认连接本机 `18080` 的后端。如果修改后端地址，可通过 `VUE_APP_API_BASE_URL` 配置前端连接。

Java与MySQL会话应使用一致的业务时区；例如同时使用UTC，或将Java的 `TZ` 和MySQL的 `default_time_zone` 同时设为亚洲上海时区。JDBC的 `serverTimezone` 表示连接使用的时区，不会自动修改MySQL服务器时区。

### 10. 缓存、消息和邮件扩展

完整Compose已包含Redis 7.4、RabbitMQ 4.1和本地Mailpit收件箱，并为后端启用缓存、消息和告警邮件。Redis与AMQP端口只在容器网络开放；RabbitMQ管理页映射本机15672端口，Mailpit网页映射本机18025端口。Redis和RabbitMQ各有命名数据卷，邮件仅用于本地演示，不向外部邮箱投递。

本机独立启动后端时，默认不启用缓存、RabbitMQ和邮件，业务仍可用。需要接入时配置 `.env.example` 对应环境变量：`POINTS_REDIS_ENABLED`、`REDIS_HOST/PORT`；`POINTS_RABBITMQ_ENABLED`、`RABBITMQ_HOST/PORT/USERNAME/PASSWORD`；`API_ALERT_EMAIL_ENABLED`、`SMTP_HOST/PORT/USERNAME/PASSWORD/AUTH/STARTTLS`。RabbitMQ使用非默认虚拟主机时设置 `SPRING_RABBITMQ_VIRTUAL_HOST`，Redis使用独立数据库时设置 `SPRING_DATA_REDIS_DATABASE`。`.env` 由Compose读取；直接使用Maven运行时需由终端或IDE注入环境变量。

启用RabbitMQ后先检查管理页是否有 `eleme.points.awards` 与 `eleme.points.failed` 队列。故障时后端回退数据库事件消费，恢复后自动重连。运营中心“事件队列”查看最终状态及重试；“会员、抽奖、促销与通知设置”修改奖池和收件人。测试告警可临时降低TPS阈值并访问业务接口，在监控页、管理员消息及本地邮件收件箱分别查看，验收后恢复阈值。

### 11. 无Docker的真实服务回归

`scripts/test-native-services.sh` 使用真实MySQL、Redis和RabbitMQ运行订单、钱包、会员、积分与基础设施测试。它清理三个专用测试库中的测试数据，测试库名固定为 `eleme_evolution_test`、`order_snapshot_test` 和 `eleme_infrastructure_test`；不会连接演示库。先为这三个空库导入基础结构以及003、005、007、008、009迁移，不导入演示种子。

默认服务为本机MySQL端口23306、Redis端口26379/数据库14、RabbitMQ端口25679/虚拟主机 `eleme-native-test`，账号默认为 `eleme_native`。账号需具有对应测试库及虚拟主机的权限；Redis数据库14和该虚拟主机应专用于测试。

```bash
export NATIVE_DB_PASSWORD='专用MySQL测试账号密码'
export NATIVE_RABBIT_PASSWORD='专用RabbitMQ测试账号密码'
bash scripts/test-native-services.sh
```

可通过 `NATIVE_MYSQL_HOST/PORT`、`NATIVE_DB_USER`、`NATIVE_REDIS_HOST/PORT/DATABASE`、`NATIVE_RABBIT_HOST/PORT/USER/VHOST` 调整连接。密码仅通过环境变量传递。默认的普通 `mvnw test` 仍使用H2，不连接这些服务；真实基础设施测试仅在 `ELEME_NATIVE_TESTS=true` 时执行。
