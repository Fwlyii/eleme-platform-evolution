# 12 月 13 日报告生成记录

> 这里保留早期 Word 稿的制作过程和测试数据。最新 PDF 已改用[独立的 XeLaTeX 源码](source/README.md)，界面图版采用[12 月 26 日的截图流程](ui-design/README.md#按报告图号重新截图)。下文的旧版生成和核验脚本对应当时的代码及素材，重新生成会覆盖文件。复现旧稿请在提交 `7c21d7d` 的独立副本中运行当时的命令。

报告沿用天津大学课程实践 LaTeX 模板，当前可查阅 [最新版 PDF](软件工程中级实践-饿了么平台演进实验报告.pdf)、[Word 可编辑稿](软件工程中级实践-饿了吧平台演进实验报告.docx) 与 [LaTeX 源码](source/tjumain.tex)。本轮修订于 2026 年 12 月 13 日。表 1-1 的 GitHub 账号来自旧仓库 [PR 18](https://github.com/Fwlyii/lightweight-takeout-platform/pull/18)、[PR 17](https://github.com/Fwlyii/lightweight-takeout-platform/pull/17)、[PR 21](https://github.com/Fwlyii/lightweight-takeout-platform/pull/21)、[PR 20](https://github.com/Fwlyii/lightweight-takeout-platform/pull/20) 的作者。

12 月 13 日修复积分缓存失效失败后重新读取旧值的问题，测试记录见 [缓存恢复测试](report-assets/evidence/cache-recovery/)。本次默认后端测试 405 项，401 通过、4 跳过。表 5-1 与旧版环境日志保留 12 月 12 日的运行记录。

报告含七章正文及 A–G 附录。12 月 12 日新增顾客端取消前后与积分明细三幅截图，见 [refund-capture.json](report-assets/refund-capture.json)。33 张结构图沿用黑白矢量图，页数与版面检查结果见 [verification.json](report-assets/verification.json)。

## 内容与排版

正文共七章：引言与需求分析、代码组织与重构实践、总体设计、详细实现、测试、部署、实践体会。叙述采用“我们”的学生实践视角，围绕设计、实现与验证展开。正文保留成员协作、设计边界及验证结果等短表；查阅型长表按用途归入附录。封面不设题目行，只列学号和姓名；正文说明主要工作分工，在表 1-1 中列出每人的 GitHub 账号。

| 附录 | 内容 |
| --- | --- |
| A | 19 张增量表的字段、类型、约束与语义 |
| B | 47 个演进 MVC 接口及 2 个独立监控端点 |
| C | 缓存键、队列、策略、环境变量和服务入口 |
| D | 术语、用例、资金积分算例、原则与会员参数 |
| E | 关键测试方法、本机业务场景、故障与权限结果、待补 SQL |
| F | 短源码契约、校验工具及完整源码入口 |
| G | 任务书、往年报告、源码与运行证据来源 |

目录列出章与下一级节标题：章标题加粗，节标题缩进、字号略小且不加粗，页码和引导点使用常规字重，整体为黑色。附录入口留出小段间距，章条目预留后续内容空间，避免标题单独留在页末。正文标题、表头、图表编号和页眉恢复黑白，提示框与代码框用浅灰底和细灰边。蓝色只用于空心小三角等局部点缀，换行后与条目正文对齐。第 7 章末保留“致谢”，以“我们”的视角感谢李罡老师。

正文使用单图、并排双图、局部放大与图文并排，重点段落以 `\paragraph` 组织，适量加粗业务不变量。定稿前我们逐图去重，同一张流程图、状态图或检查记录只保留一次，重复处改为“见第 X 章图 X-X”的交叉引用；各图的标题和来源见素材清单。窄长的积分流程图重新排成更紧凑的纵向结构，避免了整页只剩一张瘦高图的情况。图表无需紧贴引用文字，由 LaTeX 浮动体安排位置；排版检查覆盖正文连续三页无图表、两三字孤行、低于 40% 的纵向内容占位、空白页与越界文本。此次版式对照的具体观察与取舍见 [版式参考记录](source/LAYOUT_NOTES.md)。

这些检查按生成的 PDF 进行，不能等同于不同 Word 软件中的分页效果；Word 保留原生标题样式和两级目录域，打开时可更新目录，TOC 1 加粗、TOC 2 不加粗。

## 本轮验证与图片来源

- 后端总计 402 项：398 通过、4 跳过，失败和错误均为 0。跳过的是需显式启用的真实中间件测试。
- 前端 243 项、部署脚本 3 项全部通过，18 项架构约束及仓库检查通过；生产构建成功，仍有包体积提示。
- 真实服务套件 81 项全部通过，包括 38 项演进业务、39 项订单名称快照及 4 项原生基础设施测试。
- 归档 33 张本机真实环境原图，正文选择其中与结论相关的画面，覆盖充值提现、结算选择、冻结解冻、退款、商城、会员与告警。截图哈希全部核对，按每批不超过 4 张查看，未见控制鼠标或工具叠层。身份权限另外通过实际 HTTP 请求记录核对。
- 早前的 11 张 H2 演示图继续保存在 live-capture.json 中供版本对照。本轮前端改版另归档 28 张新图，记录在 redesign-capture.json；它们使用独立内存库与合成账号，通过实际接口执行操作。截图不互相覆盖，也不替代 local-capture.json 中的真实中间件证据。
- 前端改版后重跑 243 项测试全部通过，生产构建成功；浏览器验证充值、提现、库存兑换、购卡、抽奖、生日操作与结算选择，并检查 1280、390、360 像素视口的溢出和返回按钮数量。日志与源码哈希位于 evidence/ui-redesign/，不与此前的原生服务测试混计。
- 局部图仅从原始截图裁切并重新记录源哈希；测试结果图是实际日志摘要的排版图，明确标识为执行记录，不能称为终端原始截图。
- Redis 停机签到后积分由 454 变为 459，恢复后曾返回旧值 454，后续记录为 459。代码 TTL 最长 30 秒，日志未连续采样，报告不将它写成实测恢复上界。RabbitMQ 停机时订单 1036 经数据库轮询完成，记录一条 EARN 和一条 16 分冻结奖励；持久消息跨重启未验证。
- 告警图按两次事件分别描述：看板为 14:03:29 的 TPS 8，Mailpit 打开 14:06:09 的 TPS 2，站内信保存两条。两次告警的独立日志原文仍待补充；不将不同时间的图片拼成同一条记录。
- [原演示库分摊查询](report-assets/evidence/local/order-allocation-1212.txt)显示订单 1034 使用 700、200、100 分，订单 1035 使用 100、200 分并退回 300 分。
- 首次启动时 migrate 曾因 MySQL 初始化未完成而退出 1，重试退出 0；迁移客户端缺少字符集参数导致中文二次编码，已在 Compose 中补上 `--default-character-set=utf8mb4` 并还原受影响数据，两次退出码均写入报告。

图像查看采用小批量缩略图，PDF 分页也按批次抽查，避免一次加载大量原图。

## 本机补测与 DeepSeek 交接

四项原生测试及主要业务联调已完成，当前剩余项目以 [复核说明](report-assets/evidence/local/REVIEW.md) 和附录 E 为准。脱敏执行记录保存在 `evidence/local/`，原生 JUnit 保存在 `evidence/native-junit/`；不要把有截图等同于完整验收。

截图使用浏览器原生或元素截图，移出鼠标、关闭控制工具的指针叠层、隐藏插入光标；按每次 2–4 张检查后记录来源、哈希与无指针结果。新图使用 `ui-local-*` 命名，H2 原图的来源记录仍然保留。

## 黑白图表与可编辑来源

钱包、积分、监控、部署和消息流等 33 张结构图统一使用黑白线条、白底与中文字体。可编辑的 `.svg` 源码存于 [diagram-sources](report-assets/diagram-sources)，输出 SVG、矢量 PDF 和高分辨率 PNG。PDF 优先嵌入矢量图，Word 使用 PNG；`diagram-manifest.json` 保存尺寸、字体与哈希。图字过小的组合会自动改为独立图。

文字与布局在 `document/scripts/render_monochrome.py` 维护，`diagram-sources/` 为导出的可编辑中间源；整体重绘时先修改生成器，再运行 `python3 document/scripts/render_monochrome.py`，避免覆盖仅在中间源中作出的修改。不要用早期彩色图脚本覆盖这批结构图，也无需调用生图服务制作含有精确文字和箭头的 UML。

## 统一内容模型与生成

内容在 `document/scripts/chapters_1_3.py`、`chapters_4.py`、`chapters_5_7.py` 和 `compact_appendices.py` 维护；`content.py` 负责图号与素材检查。统一块模型同时生成 Word 和 `document/source/body/*.tex`，PDF 再由现有天津大学模板编译。此流程仅适用于旧稿，运行时会覆盖 `body` 目录中的正文。

基础依赖见 `document/scripts/requirements.txt`，PDF 需要 Tectonic 或 XeLaTeX。安装 Tectonic 时也可用 `REPORT_TECTONIC` 指定可执行路径；默认使用已有缓存，首次缺少资源时可设置 `REPORT_TECTONIC_OFFLINE=0`。本轮模板使用已安装的 Fandol 中文字体。

以下列出迁移后旧稿脚本的位置，仅用于查对历史流程。

```bash
python3 document/scripts/render_monochrome.py
python3 document/scripts/prepare_visuals.py
python3 document/scripts/finalize_report.py
python3 document/scripts/verify_report.py
```

这些命令重用已保存的证据，不会自动重跑业务测试、访问数据库或发送邮件。重绘结构图需要 Python Playwright 和本机 Edge（其他环境运行 `python -m playwright install chromium`），中文字体使用微软雅黑或 Noto Sans CJK SC。旧版 DOT 只保留作历史参考；`prepare_visuals.py` 可通过 `REPORT_CJK_FONT` 指定中文字体文件。

## 更新执行证据

先使用 Java 17 与可用的 Node 环境执行并保存日志：

```bash
mkdir -p /tmp/eleme-report-validation
./now/backend/mvnw -f now/backend/pom.xml test > /tmp/eleme-report-validation/backend.log 2>&1
npm --prefix now/frontend test > /tmp/eleme-report-validation/frontend.log 2>&1
npm --prefix now/frontend run build > /tmp/eleme-report-validation/build.log 2>&1
node now/scripts/check-repository.mjs > /tmp/eleme-report-validation/checks.log 2>&1
bash now/scripts/check-architecture.sh >> /tmp/eleme-report-validation/checks.log 2>&1
node --test now/scripts/tests/*.test.mjs >> /tmp/eleme-report-validation/checks.log 2>&1
python3 document/scripts/capture_validation.py \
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
./now/backend/mvnw -f now/backend/pom.xml dependency:build-classpath \
  -Dmdep.outputFile=/tmp/eleme-report-classpath.txt
python3 document/scripts/capture_ui.py \
  --classpath-file /tmp/eleme-report-classpath.txt
```

工具使用独立回环端口 18090 和 18889，可通过参数修改；启动临时 H2 实例，生成随机会话密钥和口令，在浏览器中读取真实页面。它不连接原有业务库，完成后停止自建服务并销毁内存数据。截图清单记录为 [live-capture.json](report-assets/live-capture.json)。这仍然是 H2 功能演示，不能代替原生基础设施测试。

## 核验产物

最终统计以 [verification.json](report-assets/verification.json) 为准；[inventory.json](report-assets/inventory.json) 保存接口、测试方法与全部图像落点，[figure-provenance.json](report-assets/figure-provenance.json) 保存裁切坐标及源文件哈希，[validation-summary.json](report-assets/evidence/validation-summary.json) 保存本次执行结果，[layout-contact-sheet.jpg](report-assets/layout-contact-sheet.jpg) 提供小批量分页预览。

核验检查图片是否实际嵌入 Word、图片哈希是否匹配、接口是否完整、JUnit 结果是否与摘要相符、两级目录的黑白颜色与字重层次，以及 PDF 的孤行、占位和图表间隔。它不以“必须比两份参考报告加起来更长”或固定图片数量评价写作质量。

## 前端改版与重新取图

原有界面设计见 [页面改版记录](ui-design/README.md)。本轮图片均来自浏览器实际操作。

通过 `capture_ui.py --capture-profile redesign` 重新生成改版 H2 截图。报告用图按组件内容取景，商品卡片采用手机宽度，较密的借款、积分批次和运营表格改为整宽展示，避免在图文并排时缩得过小。截图由浏览器原生获取，不包含鼠标、控制工具或模型生成的业务数字。

## 12 月 12 日复现说明

完成前端构建与后端测试编译后，使用上文 classpath 文件，运行 `python -X utf8 document/scripts/capture_ui.py --capture-profile refund --classpath-file <文件>`。程序在独立 H2 实例中登录测试顾客，支付订单 101 再取消，并检查积分明细。

Windows 下将 REPORT_ENGINE 设为 xelatex、REPORT_LATEX_BUILD 设为可写的绝对路径，用 `python -X utf8 document/scripts/finalize_report.py` 生成报告，再运行 `python -X utf8 document/scripts/verify_report.py`。历史截图的源码核验需保留基线提交 5ab6b9a。
