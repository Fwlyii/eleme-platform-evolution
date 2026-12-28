# 原项目来源

- 来源：<https://github.com/Fwlyii/lightweight-takeout-platform.git>
- 导入版本：`6ddb21994aabad4578b3d2afe3c7ce1cf735e590`
- 导入日期：2026-11-16。
- 整理前的演进版为 [`3ed580f`](https://github.com/Fwlyii/eleme-platform-evolution/commit/3ed580ff6c85e928dfe8995b16f9472288e45a44)。两版的对应关系见[版本对照](../../document/版本对照.md)。

原 `elm_bk/` 调整为 `backend/`，原 `elmclient/` 调整为 `frontend/`，同步修改Compose、部署脚本和文档路径。保留Java包名 `elm_bk`，保持MyBatis映射和原配置兼容。

继承四端完整源码、测试、数据库结构与演示数据、可选AI接口、地图和部署工具。上一课程的实验报告、LaTeX和答辩材料不作为本次工程内容导入。

本次演进围绕虚拟钱包、积分管理、多级会员、概率抽奖、会员行为和生日奖励、组合促销、订单奖励冻结、到期预警、Redis缓存、RabbitMQ消息、借款记录及邮件告警展开，保留现有单体架构，以数据库作为资金、积分和事件的最终依据，中间件故障时可回退运行。
