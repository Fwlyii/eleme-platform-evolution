# 积分查询恢复测试

2026 年 12 月 13 日，本机 Windows 环境，JDK 24，后端按 Java 17 编译。下列文件摘自 Maven 输出，保留用例、断言、执行统计及结束时间。Redis 接口由 Mockito 模拟，不需要连接真实数据库或缓存。

| 记录 | 执行内容 |
| --- | --- |
| red.txt | 在 4d25196 版本的业务实现上加入两项测试，观察到旧余额和旧比例。 |
| green.txt | 记录更新失败，在读取前补增共享版本。同样两项测试通过。 |
| refactor.txt | 将恢复逻辑合入 policyVersion 方法，增加恢复期间再次更新失败的用例，同原有八项基础设施测试一起运行。 |
| default.txt | 运行后端默认测试。四项外部服务用例按条件跳过。 |

在 backend 下运行 `./mvnw -Dtest=PointsCacheRecoveryTest,OptionalInfrastructureTest test` 可复查当前实现。要对照初次失败结果，可在独立的 4d25196 副本中仅加入本次的 PointsCacheRecoveryTest.java，选择前两项方法运行。

失败标记仅由当前进程持有。补增共享版本会使其他账户的旧快照也不再命中。12 月 12 日的 XML 和本机服务日志保留原始测试环境记录，未用模拟结果替换。
