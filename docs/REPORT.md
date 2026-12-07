# 实验报告与生成说明

报告沿用天津大学课程实践 LaTeX 模板，提供 [PDF 阅读稿](软件工程中级实践-饿了吧平台演进实验报告.pdf)、[Word 可编辑稿](软件工程中级实践-饿了吧平台演进实验报告.docx) 与 [LaTeX 源码](source/tjumain.tex)。本轮修订日期为 **2026 年 12 月 7 日**，业务代码基线为 `cd9fbe9`。任务书逐项判断、代码质量问题与证据边界见 [代码审查记录](CODE_REVIEW.md)。

本轮 PDF 共 **79 页**：封面与目录 2 页、七章正文 50 页、A–G 附录 27 页；共 70 张去重图像，包含 33 张本轮本机真实环境截图、11 张独立 H2 浏览器截图与 28 张黑白结构图。28 张结构图已统一重绘为黑白矢量图，统计与排版检查结果见 [verification.json](report-assets/verification.json)。

## 内容与排版

正文共七章：引言与需求分析、代码组织与重构实践、总体设计、详细实现、测试、部署、实践体会。叙述采用“我们”的学生实践视角，围绕设计、实现与验证展开。正文保留成员分工和本轮测试两张小表；查阅型长表按用途归入附录。封面不设题目行，成员表只列学号和姓名，修订日期为 2026 年 12 月 7 日。

| 附录 | 内容 |
| --- | --- |
| A | 19 张增量表的字段、类型、约束与语义 |
| B | 47 个演进 MVC 接口及 2 个独立监控端点 |
| C | 缓存键、队列、策略、环境变量和服务入口 |
| D | 术语、用例、资金积分算例、原则与会员参数 |
| E | 需求与关键测试方法对应、执行边界 |
| F | 短源码契约、校验工具及完整源码入口 |
| G | 任务书、往年报告、源码与运行证据来源 |

目录仅保留七章和 A–G 附录。正文使用单图、并排双图、局部放大与图文并排，重点段落以 `\paragraph` 组织，适量加粗业务不变量。图表无需紧贴引用文字，由 LaTeX 浮动体安排位置。排版检查覆盖正文连续三页无图表、两三字孤行、低于 40% 的纵向内容占位、空白页与越界文本。

这些检查按生成的 PDF 进行，不能等同于不同 Word 软件中的分页效果；Word 保留原生标题样式和一级目录域，打开时可更新目录。

## 本轮验证与图片来源

- 后端总计 398 项：394 通过、4 跳过，失败和错误均为 0。跳过的是需显式启用的真实中间件测试。
- 前端 243 项、部署脚本 3 项全部通过，18 项架构约束及仓库检查通过；生产构建成功，仍有包体积提示。
- 默认套件之外，本机用 Docker Compose 启动七项服务（MySQL 8.0.40、Redis 7.4、RabbitMQ 4.1、Mailpit、迁移、后端、前端），在专用测试库与虚拟主机上执行原生套件 79 项全部通过，其中 `NativeInfrastructureJourneyTest` 4 项实际运行、0 跳过、0 失败。
- 新增 33 张本机真实环境截图，覆盖充值提现、两种结算状态、同订单冻结与解冻、接单前取消退款、积分商城、会员购卡抽奖与生日去重、监控告警三通道与权限边界；全部为浏览器原生或元素截图，逐张确认无指针叠层。
- 新增 11 张当前代码的 H2 浏览器截图，保留用于运营配置页与对照；两类截图分别记录在 local-capture.json 与 live-capture.json，不互相替代。
- 局部图仅从原始截图裁切并重新记录源哈希；测试结果图是实际日志摘要的排版图，明确标识为执行记录，不能称为终端原始截图。
- 真实中间件故障演练只停止本环境容器：Redis 停机期间读写回退数据库，恢复后存在不超过 30 秒的旧缓存窗口；RabbitMQ 停机期间事件由数据库轮询完成且奖励只落账一次。消费者暂停时的持久消息跨重启投递未构造，保留为未验证。
- 首次启动时 migrate 曾因 MySQL 初始化未完成而退出 1，重试退出 0；迁移客户端缺少字符集参数导致中文二次编码，已在 Compose 中补上 `--default-character-set=utf8mb4` 并还原受影响数据，两次退出码均写入报告。

图像查看采用小批量缩略图，PDF 分页也按批次抽查，避免一次加载大量原图。

## 本机补测与 DeepSeek 交接

[本机补测清单与 DeepSeek 提示词](LOCAL_VALIDATION_PROMPT.md) 中的四项原生测试、完整部署、同订单资金积分链、故障恢复与邮件取证已在本机执行，图片、内容源、PDF 与 Word 均由同一内容源更新；脱敏执行记录保存在 `evidence/local/`，原生 JUnit 保存在 `evidence/native-junit/`。

截图使用浏览器原生或元素截图，移出鼠标、关闭控制工具的指针叠层、隐藏插入光标；按每次 2–4 张检查后记录来源、哈希与无指针结果。新图使用 `ui-local-*` 命名，H2 原图的来源记录仍然保留。

## 黑白图表与可编辑来源

钱包、积分、监控、部署和消息流等 28 张结构图统一使用黑白线条、白底与中文字体。Graphviz `.dot` 和时序图 `.svg` 源码存于 [diagram-sources](report-assets/diagram-sources)，输出 SVG、矢量 PDF 和高分辨率 PNG。PDF 优先嵌入矢量图，Word 使用 PNG；`diagram-manifest.json` 保存尺寸、字体与哈希。图字过小的组合会自动改为独立图。

文字与布局在 `scripts/report/render_monochrome.py` 维护，`diagram-sources/` 为导出的可编辑中间源；整体重绘时先修改生成器，再运行 `python3 scripts/report/render_monochrome.py`，避免覆盖仅在中间源中作出的修改。不要用早期彩色图脚本覆盖这批结构图，也无需调用生图服务制作含有精确文字和箭头的 UML。

## 统一内容模型与生成

内容在 `scripts/report/chapters_1_3.py`、`chapters_4.py`、`chapters_5_7.py` 和 `compact_appendices.py` 维护；`content.py` 负责图号与素材检查。统一块模型同时生成 Word 和 `docs/source/body/*.tex`，PDF 再由现有天津大学模板编译。**修改章节内容应编辑 Python 内容源，直接修改生成的 body 文件会在下次生成时被覆盖。**

基础依赖见 `scripts/report/requirements.txt`，PDF 需要 Tectonic 或 XeLaTeX。安装 Tectonic 时也可用 `REPORT_TECTONIC` 指定可执行路径；默认使用已有缓存，首次缺少资源时可设置 `REPORT_TECTONIC_OFFLINE=0`。本轮模板使用已安装的 Fandol 中文字体。

在仓库根目录重新生成：

```bash
python3 scripts/report/render_monochrome.py
python3 scripts/report/prepare_visuals.py
python3 scripts/report/finalize_report.py
python3 scripts/report/verify_report.py
```

这些命令重用已保存的证据，不会自动重跑业务测试、访问数据库或发送邮件。结构图需要 Graphviz、`rsvg-convert` 和 `Noto Sans CJK SC`；`prepare_visuals.py` 可通过 `REPORT_CJK_FONT` 指定中文字体文件。

## 更新执行证据

先使用 Java 17 与可用的 Node 环境执行并保存日志：

```bash
mkdir -p /tmp/eleme-report-validation
./backend/mvnw -f backend/pom.xml test > /tmp/eleme-report-validation/backend.log 2>&1
npm --prefix frontend test > /tmp/eleme-report-validation/frontend.log 2>&1
npm --prefix frontend run build > /tmp/eleme-report-validation/build.log 2>&1
node scripts/check-repository.mjs > /tmp/eleme-report-validation/checks.log 2>&1
bash scripts/check-architecture.sh >> /tmp/eleme-report-validation/checks.log 2>&1
node --test scripts/tests/*.test.mjs >> /tmp/eleme-report-validation/checks.log 2>&1
python3 scripts/report/capture_validation.py \
  --backend-log /tmp/eleme-report-validation/backend.log \
  --frontend-log /tmp/eleme-report-validation/frontend.log \
  --build-log /tmp/eleme-report-validation/build.log \
  --checks-log /tmp/eleme-report-validation/checks.log
```

确认各命令成功后再归档。脚本从 JUnit XML 统计后端实例，从日志提取前端和脚本结果，检查成功标记并保存摘要及输入哈希。本轮截图和正文使用明确修订日期；下一次实际复测后应同步修改相关日期描述，不能只更新 JSON。

默认套件 XML 归档在 `evidence/junit/`。运行原生套件前应把默认 XML 另存，导入时用 `--junit-dir` 指定该目录，再用 `--native-junit-dir` 与 `--native-log` 导入真实中间件结果。原生四项必须全部执行成功才能标为完成，并单独保存到 `evidence/native-junit/`，不与默认运行的数量相加。后续报告构建读取已归档结果，不用最后一次 Maven 的 target 结果覆盖它。完整命令见本机提示词。

## 重新拍摄独立演示页面

截图工具需要 Python Playwright、Chromium、Java 17，以及已编译的后端测试依赖与前端 `dist`。默认浏览器为本机 Chrome，可用 `REPORT_CHROME` 指定；Java 未配置时可传 `--java-home`。

```bash
./backend/mvnw -f backend/pom.xml dependency:build-classpath \
  -Dmdep.outputFile=/tmp/eleme-report-classpath.txt
python3 scripts/report/capture_ui.py \
  --classpath-file /tmp/eleme-report-classpath.txt
```

工具使用独立回环端口 18090 和 18889，可通过参数修改；启动临时 H2 实例，生成随机会话密钥和口令，在浏览器中读取真实页面。它不连接原有业务库，完成后停止自建服务并销毁内存数据。截图清单记录为 [live-capture.json](report-assets/live-capture.json)。这仍然是 H2 功能演示，不能代替原生基础设施测试。

## 核验产物

最终统计以 [verification.json](report-assets/verification.json) 为准；[inventory.json](report-assets/inventory.json) 保存接口、测试方法与全部图像落点，[figure-provenance.json](report-assets/figure-provenance.json) 保存裁切坐标及源文件哈希，[validation-summary.json](report-assets/evidence/validation-summary.json) 保存本次执行结果，[layout-contact-sheet.jpg](report-assets/layout-contact-sheet.jpg) 提供小批量分页预览。

核验检查图片是否实际嵌入 Word、图片哈希是否匹配、接口是否完整、JUnit 结果是否与摘要相符、一级目录是否只有一页，以及 PDF 的孤行、占位和图表间隔。它不以“必须比两份参考报告加起来更长”或固定图片数量评价写作质量。
