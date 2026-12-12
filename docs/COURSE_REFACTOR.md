# 课程重构与回归记录 · 2026-12-12

本轮基线为 5ab6b9a，原项目导入版本为 6ddb219。保留前端、原 API 路径和数据库结构。原实验报告与 docs/report-assets 为 12 月 7 日历史材料。

|任务书|本次代码变化|验证入口|
|---|---|---|
|第 1、4 页，职责分离|PointsController 和 EvolutionAdminController 经服务层访问存储。BusinessWalletAccess 集中校验商家归属。钱包账户、借款、流水、积分账户、明细和兑换记录使用明确的响应对象。规则和策略仍复用不可变记录。|EvolutionJourneyTest，含权限与接口用例|
|第 1–2 页，钱包充血模型|VirtualWallet 保护计息日期，历史日期重放不回退计息进度。支付时复用同一策略和日期，保持双钱包锁、冻结和流水的事务边界。|VirtualWalletTest，含第 32、31、32 天的乱序结息|
|第 2–4 页，积分|单次过期扫描共用一个时间点并合并缓存失效。商城查询经应用服务。运营重试只有 FAILED 能转回 PENDING，错误编号及重复操作返回业务错误。|EvolutionJourneyTest，含重试状态与订单 504 的 80/40 分摊明细|
|第 4 页，监控|TPS 策略补查两次评估间的完整秒，最多 60 秒，取最高值，严格大于阈值才告警。看板 TPS 仍为上一完整秒。通知在规则锁外执行，单通道异常不阻断后续发送。|MonitoringTest，含可控时钟、阈值、冷却、通道失败和独立 HTTP 服务|

## 运行结果

Windows，JDK 24，Maven 3.9.12，Java 编译目标 17。以下命令在仓库根目录执行，依赖已缓存时可离线运行。

~~~sh
mvn -B -f backend/pom.xml test
node scripts/check-repository.mjs
bash scripts/check-architecture.sh
~~~

|范围|执行数|通过|失败及错误|跳过|
|---|---:|---:|---:|---:|
|后端默认套件（修改前）|398|394|0|4|
|后端默认套件（修改后）|401|397|0|4|
|其中 EvolutionJourneyTest|37|37|0|0|
|其中 MonitoringTest|6|6|0|0|
|其中 VirtualWalletTest|6|6|0|0|
|其中 OptionalInfrastructureTest|8|8|0|0|
|其中 NativeInfrastructureJourneyTest|4|0|0|4|

仓库检查及 18 项架构约束通过。监控测试会主动抛出模拟通道异常，以断言后续通道仍能收到一次告警。首次沙箱内复跑在 Mockito 附加阶段停滞，最终结果来自单独完成的完整运行。

本轮未改前端，未重跑前端套件、生产构建和浏览器流程。Docker 引擎不可用，未运行 scripts/test-native-services.sh。原生测试需专用环境和 ELEME_NATIVE_TESTS=true。未对演示库中的 1034 执行补查。监控发送仍为同步，超过一分钟的停顿可能丢失更早的秒级数据。计息仍采用账户级循环授信，未改为逐笔独立计息。
