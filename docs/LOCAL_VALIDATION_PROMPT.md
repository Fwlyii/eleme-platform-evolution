# 本机补测清单与 DeepSeek 执行提示词

这份文件可直接交给能够操作本机终端、浏览器或桌面的 DeepSeek。当前日期为 2026-12-07；实际执行时以本机当天日期为准，并分别记录测试日期与截图日期。

**执行状态更新（2026-12-07）：** 本文保留首次交接计划。提交 `86cc74f` 已归档原生四项、79 项真实服务回归和 33 张本机原图；当前仍待补查的项目及引用范围见 [本机证据复核](report-assets/evidence/local/REVIEW.md) 与报告附录 E。下方“服务器仍待本机补充”描述的是交接时的状态。

## 服务器已完成与仍待本机补充的内容

服务器已完成默认后端回归（394 通过、4 跳过）、前端 243 项测试、3 项部署脚本测试、18 项架构检查和生产构建，也已经拍摄 11 张当前代码的 **H2 内存库演示**截图。服务器并非完全不能控制浏览器；缺少的是可用的原生中间件与完整部署环境。Docker socket 无访问权限，因此不能把现有 H2 图或历史实录算作当前真实环境验收。

| 编号 | 待补测试或截图 | 当前证据缺口 |
| --- | --- | --- |
| N1 | RabbitMQ 发布确认、消费与重复投递幂等 | `confirmedRabbitPublicationIsConsumedAndDuplicateDeliveryCannotAwardTwice` 本轮跳过 |
| N2 | 非法消息进入真实死信队列 | `malformedMessageIsRoutedToRealDeadLetterQueue` 本轮跳过 |
| N3 | 消费失败回滚、修复后重试 | `failedConsumerTransactionRollsBackAndCanBeRetriedAfterRepair` 本轮跳过 |
| N4 | 真实 Redis 写后失效、策略版本与 TTL | `realRedisCacheInvalidatesAfterPointWritesAndPolicyChanges` 本轮跳过 |
| D1 | 完整 Compose 首次启动、迁移与服务健康 | 本轮未启动完整 MySQL / Redis / RabbitMQ / Mailpit 环境 |
| B1 | MySQL 上充值返利、提现预估与交易流水 | 仅有历史图或 H2 演示，缺当前真实业务链截图 |
| B2 | 积分与钱包混合支付、纯现金选择的区别 | 原稿两张结算图相同，已移除，需要真实可见的不同状态 |
| B3 | 顾客支付→商家冻结→履约收货→解冻 | 缺同一订单关联的四端页面与 MySQL 账本证据 |
| B4 | 接单前取消→退款→恢复有效积分→撤销奖励 | 缺本轮真实 MySQL 业务链与重试后不重复记账证据 |
| B5 | 商城兑换、地址快照、库存与积分变化 | H2 图已完成；需在本机完整环境补充真实操作结果 |
| B6 | 会员购卡、抽奖、生日与临期提醒 | H2 展示已完成；需补当前操作反馈和真实配置页面 |
| F1 | Redis 停止与恢复的数据库回退 | 仅有历史故障记录；默认模拟测试不能代替真实停启 |
| F2 | RabbitMQ 停止、恢复与事件最终完成 | 仅有历史记录；持久化重启场景需另行核实 |
| M1 | TPS 触发、冷却与三个通知通道 | 本轮没有重新发送邮件；需监控图、站内信、Mailpit 邮件和日志相互对应 |
| A1 | 按同一订单和用户核对资金、积分与事件 | 缺本轮真实 MySQL 审计；历史账本不能当作新结果 |

N1–N4 是已有自动化测试，必须使用专用测试资源。B、F、M、A 是当前完整环境的联调与验收取证，不得把界面存在当作测试通过。现有仓库结构和精确配置见 `docs/DEPLOYMENT.md`、`docs/DEVELOPMENT.md`。

---

## 以下内容作为给本机 DeepSeek 的完整提示词

你现在是本项目的本机测试与报告协作者。请实际操作当前仓库、本机终端与浏览器，完成真实中间件验证、业务联调截图，并把结果直接更新到仓库和实验报告。不要只给操作建议，不要把任务停在“可以继续”或让用户自行复制图片的阶段。保持已有业务代码和未提交改动；只修复与本次验证直接相关的问题，不提交 Git、不推送远端。

### 1. 先阅读和核实环境

1. 定位 `eleme-platform-evolution` 仓库，查看 `git status`。先阅读 `docs/REPORT.md`、`docs/DEPLOYMENT.md`、`docs/DEVELOPMENT.md`、本文件前半部分、`scripts/test-native-services.sh`、`NativeInfrastructureJourneyTest.java`、报告内容源和 `verify_report.py`。
2. 核实 Java 17、Node、Docker Desktop / Docker 服务、Compose、浏览器以及报告编译工具是否可用。Windows 可使用 WSL2 执行 Bash 与 Maven；路径按本机实际位置处理，不要照搬服务器绝对路径。
3. 明确区分演示业务库和测试库。`scripts/test-native-services.sh` 会清理 `eleme_evolution_test`、`order_snapshot_test`、`eleme_infrastructure_test`，Redis 默认数据库 14，RabbitMQ 默认虚拟主机 `eleme-native-test`；这些必须是为本次测试准备的专用资源。不要把脚本连接到已有业务库或用户工作中的其他服务。
4. 使用仓库示例配置建立新的本地课程演示环境，密码和 JWT 只在本地环境变量 / 未跟踪 `.env` 中保存。不要把口令、令牌或用户提供的其他 API 密钥写入报告、截图、命令日志或提交文件。邮件只投递到本地 Mailpit。
5. 创建 `docs/report-assets/evidence/local/` 保存脱敏执行记录，并在每项记录中写日期、系统与时区、代码提交、服务版本、命令、退出码、测试输入和实际观察。遇到确实无法执行的项目如实标记未完成，不能伪造 PASS、图片或数量。

### 2. 建立完整环境并执行自动化测试

1. 在可用的本地隔离环境执行 `bash scripts/ensure-demo-env.sh` 和 `docker compose -f docker-compose.demo.yml up -d --build`。记录 `docker compose ... ps -a`、migrate 的退出码及后端启动情况。共有七项服务，一次性 migrate 正常退出后不是七个容器都持续运行；成功标准是 migrate 为 0，其他服务就绪。
2. 完整执行默认后端、前端、生产构建与工程检查，并分别保存日志。**先立即归档默认套件的 Surefire XML 和摘要，再运行真实服务套件。** 默认测试和原生测试属于两次运行，不能互相覆盖或将同名实例简单累加成新的“总通过数”。
3. 按 `docs/DEPLOYMENT.md` 的专用数据库要求导入结构和必要迁移，不导入演示种子。配置 `NATIVE_DB_PASSWORD`、`NATIVE_RABBIT_PASSWORD` 及对应主机、端口和专用虚拟主机，执行 `bash scripts/test-native-services.sh`，保存完整输出、退出码和当次 XML 到 `evidence/native-junit/`。
4. 单独确认 N1–N4 所在的 `NativeInfrastructureJourneyTest`：必须实际运行 4 项、0 跳过、0 失败、0 错误。若出现 skipped 或前置连接失败，继续修复环境或保留失败原因，不得把它改写为通过。脚本还会执行其他 MySQL 回归类，另行记录其实际数量。
5. 使用 `capture_validation.py` 更新结果。其 `--junit-dir` 可指定先前归档的默认套件，`--native-junit-dir` 与 `--native-log` 可导入本次原生套件，避免依赖最后一次 Maven 留在 target 中的文件。日志含敏感信息时先脱敏，再保存到仓库。

建议记录方式（根据系统调整，不把占位密码当真值）：

```bash
mkdir -p /tmp/eleme-local-validation/default-junit
./backend/mvnw -f backend/pom.xml test > /tmp/eleme-local-validation/backend.log 2>&1
cp backend/target/surefire-reports/TEST-*.xml /tmp/eleme-local-validation/default-junit/
npm --prefix frontend test > /tmp/eleme-local-validation/frontend.log 2>&1
npm --prefix frontend run build > /tmp/eleme-local-validation/build.log 2>&1
node scripts/check-repository.mjs > /tmp/eleme-local-validation/checks.log 2>&1
bash scripts/check-architecture.sh >> /tmp/eleme-local-validation/checks.log 2>&1
node --test scripts/tests/*.test.mjs >> /tmp/eleme-local-validation/checks.log 2>&1

# 确认专用数据库和中间件已准备，口令由环境变量提供后执行
bash scripts/test-native-services.sh > /tmp/eleme-local-validation/native.log 2>&1

python3 scripts/report/capture_validation.py \
  --junit-dir /tmp/eleme-local-validation/default-junit \
  --backend-log /tmp/eleme-local-validation/backend.log \
  --frontend-log /tmp/eleme-local-validation/frontend.log \
  --build-log /tmp/eleme-local-validation/build.log \
  --checks-log /tmp/eleme-local-validation/checks.log \
  --native-junit-dir backend/target/surefire-reports \
  --native-log /tmp/eleme-local-validation/native.log
```

不要仅因为某条 shell 命令的输出文件存在，就认为命令成功。检查每项退出码、日志总结与 XML；失败后不要沿用旧的 target 结果冒充新运行。

### 3. 在浏览器实际走通业务并取证

使用新建本地演示数据和不同浏览器上下文分别登录顾客、商家、骑手、管理员。账号以部署文档为准；测试身份与数据在清单中说明。截图必须是当前页面，不得用图像生成、文字覆盖或改金额来制作结果。

1. **充值与提现 B1**：读取策略和操作前余额；模拟充值达到门槛，核对奖励金与流水；输入提现金额，展示手续费、回收奖励、实际到账，再提交并核对结果。保存能够读清数值的局部图。
2. **支付 B2**：使用确有可用积分的顾客创建待支付订单，分别截图默认积分抵扣 / 钱包支付和切换纯现金后的可见状态。两图必须实际有区别，能看到选项、抵扣值与应付值。仅截图相同订单摘要不算完成。实际付款时避免对同一订单付两次。
3. **履约 B3**：记录一笔订单 ID，依次取得支付后商家冻结款、商家接单、骑手配送、顾客确认收货、商家解冻与顾客奖励积分转可用的证据。金额与业务键必须对应同一订单。
4. **取消 B4**：另建可取消订单，支付后在接单前取消；核对退款流水、商家冻结减少、未过期抵扣积分恢复与奖励撤销。重复请求后账本只出现一次有效变更。按真实允许的状态操作，不通过更改页面显示假装退款。
5. **商城 B5**：选本人地址兑换，截图兑换结果、剩余库存、积分流水和保存的地址快照；核对不足积分、无库存或他人地址被拒绝的结果。原生回归已覆盖并发的场景可引用对应 XML，不把普通单次点击写作并发测试。
6. **会员 B6**：展示购卡或续费结果、抽奖配额与一次真实抽奖记录；在专用演示用户上设置实际当日生日再验证年度领取去重。不要改操作系统时钟，不要改普通用户资料。无法取得所需日期条件时保留为未完成，用已执行单测说明边界。
7. **监控 M1**：记录原监控策略后临时调低本地阈值，向一个实际接口发送可控请求，等待上一完整自然秒统计和评估。截图 /apistat 的模板路由、TPS、趋势、告警，再截图管理员站内消息和 Mailpit 实际收到的同一告警邮件。邮件内容、时间、接口与日志要能对应；结束后恢复策略，不向外部邮箱发送邮件。
8. **权限**：检查顾客不能进入管理员 / 商家受限接口，商家不能读取别人的店铺钱包，未登录不能操作资产。区分浏览器跳转与后端 401/403，截图和日志不暴露 Authorization。

### 4. 真实故障与账本核对

1. **Redis F1**：仅停止本次隔离演示的 Redis，在停机前、停机中、恢复后查询积分，并做一笔有明确业务键的积分变更。观察数据库回退和恢复后缓存重新形成，保存日志、版本键与结果。不停止本机其他项目的 Redis，不用截图中的“服务已停止”代替账务核对。
2. **RabbitMQ F2**：仅停止本次环境的 RabbitMQ，产生可追踪积分事件，检查数据库轮询使其最终 DONE 且只发一次积分；恢复后检查监听恢复和队列拓扑。另测持久消息随 broker 重启保留时，应在消费者停止或暂停的专用测试条件下先确认消息为持久化且已发布确认，再重启、恢复消费并核对唯一落账。不能把普通重连误写为“消息跨重启持久化已验证”。不能实现该条件时明确保留该子项待测。
3. **MySQL A1**：通过 CLI、数据库客户端或只读查询，核对所记录订单的 `virtual_wallet`、`wallet_transaction`、`points_batch`、`points_operation`、`points_allocation`、`points_event`。保留实际输入输出，解释余额、奖励金、冻结款、债务与积分的差值，不对整个带初始数据的库武断宣称“所有余额合计为零”。
4. 每次故障演示后恢复服务和临时策略，确认前后端仍可用。对预期失败的操作记录“被正确拒绝”，不要把 HTTP 200 的业务失败计成 HTTP 错误率。

### 5. 截图时严格去除自动控制鼠标与覆盖层

**所有交付截图都不能出现 AI 自动控制电脑的鼠标、彩色指针、点击圆圈、光标轨迹、定位十字、自动化工具状态条或遮住内容的悬浮提示。** 不要只隐藏系统鼠标却留下工具绘制的指针覆盖层。

- 优先使用浏览器原生页面截图、元素截图或 CDP `Page.captureScreenshot`。这类截图通常不包含系统鼠标；仍须检查页面内的自动化覆盖层。
- 操作完成后把物理鼠标移出被截图的浏览器窗口或目标区域，停止指针移动，等待悬浮提示与点击动画消失，再截图。自动化框架中可将页面鼠标移到视口外，例如 Playwright `page.mouse.move(-50, -50)`。
- 关闭电脑控制工具自身的“显示指针 / 点击可视化 / 轨迹”等功能；若覆盖层属于浏览器注入内容，仅关闭已确认属于控制工具的层，不隐藏业务按钮、提示、订单状态或失败信息。
- 使用 `animations='disabled'`、`caret='hide'`，等页面字体与目标数据加载完成；不要截加载骨架、遮罩、菜单尚未展开或错误标签页。输入框中的文本插入光标也应隐藏。
- 如果只能截桌面，先隐藏工具控制栏并移动鼠标到截图之外；若仍无法排除覆盖层，改用浏览器原生截图。不得后期涂抹业务数据或用生成模型“修复”截图。
- 每拍 2–4 张，先用缩略图检查，再放大核对字、金额、订单 ID 和无指针。出现指针、内容截断、标签页不符、数值不清楚或重复画面，立即重拍。不要一次把几十张大图同时送入模型。

示例（按你的工具调整，不限定必须使用 Playwright）：

```python
await page.locator('目标区域').wait_for(state='visible')
await page.evaluate('document.fonts.ready')
await page.mouse.move(-50, -50)
await page.wait_for_timeout(800)
await page.locator('目标区域').screenshot(
    path='docs/report-assets/screens/ui-local-实际场景.png',
    animations='disabled', caret='hide'
)
```

使用 PNG 和足够的浏览器原生分辨率。手机界面可用 430–600 CSS 像素宽、2 倍像素比，后台与表格按实际内容选用更宽视口。长页优先拍完整目标区域，避免把顶部导航拍得很大而关键表格落在画面外。浏览器原生裁切可以使用；注明裁切来源，不能改变内容。

### 6. 直接更新仓库中的证据、图片和报告

1. 新截图存入 `docs/report-assets/screens/ui-local-*.png`，不要覆盖原 H2 的 `ui-live-*.png` 或历史图片而抹去来源。创建 `docs/report-assets/local-capture.json`，逐张记录 `path`、`sha256`、真实日期、时区、环境（真实 MySQL / Redis / RabbitMQ 或具体降级状态）、场景编号、订单 / 事件关联、`cursor_free: true` 和截图方式。最后一项必须经视觉确认，不能未经查看批量填 true。
2. 按内容更新 `scripts/report/chapters_1_3.py`、`chapters_4.py`、`chapters_5_7.py`、`compact_appendices.py` 中对应图片引用与图题。例如用本地钱包图替换正文引用的 `ui-live-wallet.png`，用本地批次、兑换和事件图替换对应 H2 图；图题改为实际环境，不能换图后还写 H2。没有等价新图的保留原图并注明时间，不凑数。
3. 必须补入本次 **两种结算状态、同订单冻结与解冻、取消退款、真实中间件结果、Mailpit 告警** 等原先缺少的证据。必要时增加小节或并排图，正文只保留关键结果，完整场景表与命令日志放附录。
4. 更新 `prepare_visuals.py` 的局部图源和裁切坐标；如果当前场景不需要放大，不必生成重复裁切。重新生成 `figure-provenance.json`，保留源图哈希，不使用旧坐标机械裁切新图。
5. 更新 `evidence/validation-summary.json`、原生 XML / 日志摘要和各场景结果。只有实际执行通过后，才把“尚未复测 / 历史证据”改为本次结果。默认套件和本机真实服务套件分开汇报；失败与跳过如实保留。
6. 正文继续用“我们”的学生实践视角，写清做了什么、观察到什么、如何核对，不再添加大段对旧仓库问题或 Git 历史的审计。封面不加题目行、Git 账号或组长称谓，只保留成员学号姓名，日期更新为实际修订当天；成员工作内容可以在正文保留以符合任务书。
7. 保留黑白规整的 UML 风格。结构图的文字与布局在 `render_monochrome.py` 维护，导出的可编辑中间源在 `diagram-sources/`。确有实现变化时先修改生成器，再重绘 SVG / 矢量 PDF / PNG，避免仅修改中间源后又被覆盖；不要重新用生成式图片制作含文字的 UML。
   钱包、积分、会员、结算和运营页面已经改版。新的 H2 界面图位于 `ui-refresh-*.png`，来源见 `redesign-capture.json`；可用 `capture_ui.py --capture-profile redesign` 复现。若在本机重新进行原生环境取证，应从当前前端实际操作和截图，更新独立清单与图题，不用 H2 数字覆盖历史本机账务结果。
8. 编辑 **Python 报告内容源**，不要只改 `docs/source/body/*.tex`，后者会被覆盖。必要时同步修订 `docs/source/setup/info.tex` 的日期和 Word 封面日期。
9. 运行 `prepare_visuals.py`、`finalize_report.py`、`verify_report.py`。用本地实际工具位置设置 `REPORT_TECTONIC` / `REPORT_CHROME` 等。修复由新增内容造成的短孤行、低于 40% 占位页、过小图字、空白页与越界；保留黑白两级目录和 A–G 分类附录。目录章标题加粗，下一级节标题缩进且不加粗；蓝色只用于小三角等局部点缀，不给目录、章节标题、表头或图号统一染色。
10. 更新 `docs/REPORT.md`、`README.md` 中页数、图数和结果统计，以及相关 SHA-256。确保 PDF 与 DOCX 都是同一内容源的新版本。`verify_report.py` 成功后再交付。

### 7. 完成时给出的结果

列出实际运行的测试与通过 / 失败 / 跳过数；列出新图片、已替换正文图、测试日期和环境；明确还有哪些项目未完成及原因；给出更新后的 PDF、DOCX 与证据索引路径。说明服务和临时策略是否已恢复。不要声称未做的测试通过，不要要求用户再手工粘贴你已经能够直接更新的报告内容。
