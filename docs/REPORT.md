# 实验报告说明与编译指引

本目录存放《软件工程中级实践》第十组平台演进实验报告的定稿产物与生成源码：

- [实验报告 PDF 定稿](软件工程中级实践-饿了吧平台演进实验报告.pdf)（天津大学课程实验报告 LaTeX 模板编译，共 96 页）
- [实验报告 Word 可编辑稿](软件工程中级实践-饿了吧平台演进实验报告.docx)（含原生标题样式与一级大纲目录域）

## 报告结构与篇幅分布

报告紧扣《26271-软件工程中级实践-任务书》的四项演进要求展开，目录仅保留章与附录一级标题（单页目录），重点充实正文设计与实现剖析，精简备查附录：

- **封面与目录（2 页）**：标明课程名称、第十组成员学号姓名与 GitHub 账号，单页呈现七章正文与四个附录的大纲导航。
- **正文部分（第 1–7 章，共 72 页，占比约 77%）**
  - **第 1 章 引言与需求分析**：项目演进背景、小组成员与仓库分工（`https://github.com/Fwlyii/eleme-platform-evolution.git`）、核心账务与监控术语界定、四大演进模块需求分析及角色用例规约。
  - **第 2 章 代码重构、设计原则与设计模式**：1.0 基线代码痛点诊断、纵向分包与唯一结算门面重构、SOLID / 合成复用 / 最少知识原则落地、横向三层与 `VO / Domain / Entity` 边界设计、六种核心设计模式取舍与静态架构检查。
  - **第 3 章 系统总体设计**：四层技术架构、积分模块纵向切分选型与 Outbox + RabbitMQ 异步交互机制、19 张增量表结构与行锁防死锁设计、RESTful 接口鉴权与前端四端路由隔离。
  - **第 4 章 核心模块详细实现**：虚拟钱包 DDD 充血模型与六步资金对账推演、积分批次 FIFO 扣减与原效期退款推演、积分商城并发防超卖与地址快照、四级会员抽奖与多条件组合促销、版本化 Redis 缓存与 RabbitMQ 断连熔断、API 60 秒已完成自然秒滑窗监控与独立 `SimpleHttpServer`（`/apistat`）看板、四端协同与后台运营配置中心。
  - **第 5 章 系统测试与验证**：后端 398 项单元与多线程并发集成测试、前端 243 项单元测试与构建验证、工程与云部署脚本测试、真实中间件降级容错与 MySQL 底层核账。
  - **第 6 章 系统部署与运行说明**：Docker Compose 七容器编排与 `migrate` 增量迁移依赖链、核心环境变量与降级策略、存量数据库平滑升级命令及四端验收走查路径。
  - **第 7 章 问题排查、实践反思与总结**：开发联调与测试审查中定位修复的 6 个典型工程问题（含高返利提现防套利、支付积分冻结防刷、事务后缓存失效、监控滑窗边界、`SchedulingConfig` 调度开关隔离与 `bash` 跨平台部署脚本修复）、充血模型工程体会、总结展望与致谢。
- **附录部分（附录 A–D，共 22 页，占比约 23%）**
  - **附录 A 增量数据库表结构字典**：`007` 与 `008` 迁移新增 19 张数据表字段定义汇总。
  - **附录 B 核心接口明细**：47 个 Spring MVC 演进接口与 2 个 `/apistat` 监控端点清单。
  - **附录 C 中间件命名与策略配置约定**：Redis 缓存键、RabbitMQ 队列拓扑与 `platform_policy` 策略键说明。
  - **附录 D 关键源码补录**：`VirtualWallet`、`RequestKeys`、`AlertCondition` / `AlertChannel` 与 `MonitoringConfiguration` 完整源码参考。

## 核验与重新生成

相关图表资源与自动化核验清单保存在 `docs/report-assets/` 下（含 [verification.json](report-assets/verification.json)、[inventory.json](report-assets/inventory.json)、[toc-pages.json](report-assets/toc-pages.json) 与 [layout-contact-sheet.jpg](report-assets/layout-contact-sheet.jpg)）。

如需从源码重新生成 Word 与 LaTeX PDF 报告并执行排版与源码一致性核验，可在仓库根目录运行：

```bash
python3 scripts/report/finalize_report.py
python3 scripts/report/verify_report.py
```
