# 饿了吧 1.0 · 实践前对照版

本版以[上游 6ddb219](https://github.com/Fwlyii/lightweight-takeout-platform/commit/6ddb21994aabad4578b3d2afe3c7ce1cf735e590)为基础，已同步后续对公共页面、订单和部署工具的改进。原版已有模拟充值、余额支付、优惠券、固定比例积分和体验会员。

[版本对照](../document/版本对照.md) · [演进版](../now/README.md) · [部署与演示账号](docs/DEPLOYMENT.md) · [基础功能](docs/DEVELOPMENT.md)

## 运行

从仓库根目录进入 `past/`，使用 Bash 和 Docker Compose 执行以下命令。若已运行新版，先在 `now/` 执行 `docker compose -f docker-compose.demo.yml stop`，释放共用端口。

```bash
bash scripts/ensure-demo-env.sh
docker compose -f docker-compose.demo.yml up -d --build
```

访问 [前端首页](http://localhost:18081/index)。后端监听本机端口 `18080`，MySQL 使用 `13306`。在不同浏览器会话中分别登录顾客、商家和骑手，即可按下单、支付、接单、配送、确认收货的顺序验证。也可在商家接单前取消一笔已支付的订单，核对库存、余额和积分。

## 手动检查

使用 JDK 17、Node.js 22 和 Git，在 `past/` 下执行。Windows 用户可用 Git Bash，或在 PowerShell 中使用 `mvnw.cmd` 运行 Maven。

```bash
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
cd backend
./mvnw test
cd ..
node scripts/check-repository.mjs
bash scripts/check-architecture.sh
node --test scripts/tests/*.test.mjs
```
