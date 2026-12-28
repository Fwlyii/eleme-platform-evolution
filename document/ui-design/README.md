# 资产与运营页面改版

本轮覆盖钱包、积分、会员、结算、运营策略和营销设置。业务金额、积分、库存与权限继续由现有接口提供，页面改版集中在信息层次、响应式布局、颜色和可访问性。

## 设计与实现

设计提示词见 [钱包场景](wallet-brief.md) 与 [积分和运营场景](operations-brief.md)，写明了桌面、手机尺寸、配色、已有功能和不得添加的内容。指定网关的模型清单可以读取，但 `gemini-3.1-flash-image` 实际返回账号模型不可用；图像生成接口的 `gemini-4-neon` 返回 `drew nothing`。本轮没有取得生成图，没有将设计图冒充浏览器截图；实际页面根据上述设计约束以 Vue、CSS 和现有图标实现。

| 范围 | 本轮实现 |
| --- | --- |
| 钱包 | 余额主卡、四类资产明细、资金操作与费用预估、交易状态标签 |
| 积分 | 可用与冻结分层、使用规则说明、突出积分成本的商品卡片、批次与兑换记录 |
| 会员 | 权益卡、等级方案、月度抽奖、生日绑定与奖励 |
| 运营 | 分组表单、统一字段高度、事件状态标签、监控与告警规则 |
| 结算 | 收敛桌面字号与卡片密度，保留真实报价、积分与现金选择 |
| 响应式 | 修正这些页面的桌面内容宽度限制；手机纵向排布，表格局部滚动；沿用现有主题变量 |

## 页面验证与截图

`document/scripts/capture_ui.py --capture-profile redesign` 启动隔离的 H2 预览后端与当前生产构建。合成账号通过真实认证和业务接口完成操作，Playwright 从实际 DOM 节点或视口截图，关闭动画并移开悬停位置，不写入浏览器数据来伪造结果。

- 图片位于 `document/report-assets/screens/ui-refresh-*.png`。
- 哈希、环境、视口与无指针的取图方式记录在 `document/report-assets/redesign-capture.json`。
- 操作与响应式断言记录在 `document/report-assets/evidence/ui-redesign-checks.json`。
- 本轮前端测试和构建日志另存 `document/report-assets/evidence/ui-redesign/`，不覆盖此前的原生服务测试记录。

报告中标注“改版 H2 演示”的画面说明当前界面和对应的真实演示操作。MySQL、Redis、RabbitMQ、Mailpit 的本机取证原图和日志保留原文件，不将两类账号的金额、积分或订单编号混用。

## 早期改版记录

以下流程对应 12 月上旬的历史素材。生成最新图版请直接参阅[按报告图号重新截图](#按报告图号重新截图)，避免旧脚本覆盖当前文稿。

先安装前端依赖、构建生产包，并以 Java 17 编译后端测试资源与导出 classpath。再执行：

```bash
python3 document/scripts/capture_ui.py \
  --capture-profile redesign \
  --classpath-file /tmp/eleme-ui-redesign/classpath.txt \
  --java-home /path/to/jdk-17 \
  --frontend-log /tmp/eleme-ui-redesign/frontend-test.log \
  --build-log /tmp/eleme-ui-redesign/build.log
python3 document/scripts/prepare_visuals.py
python3 document/scripts/finalize_report.py
python3 document/scripts/verify_report.py
```

`--java-home` 与 classpath 文件按本机环境设置。前端测试和构建日志必须来自当前代码的成功执行，截图完成后自动归档日志、源码哈希和验证摘要。截图从新建的隔离内存库生成，不连接已有业务数据库。

## 按报告图号重新截图

12 月 26 日的[界面图版](../report-assets/plates/ui-20261226/)按报告图号命名。[采集记录](../report-assets/screens/ui-20261226/capture.json)保存每张图的界面文本、视口、像素尺寸和 SHA-256。图 4-26 与图 5-6 取自同一次独立告警复测，其余图来自连续业务流程。

在仓库根目录用 Bash 运行以下命令。下例使用 Linux 和 macOS 的 classpath 分隔符。需提供 JDK 17 或更高版本、Node.js 20 或更新版本、Mailpit、可供 Node 加载的 Playwright 及其 Chromium、Python 3 和 PyMuPDF。截图环境还需要安装中文字体。程序会启动隔离的 H2 数据库，并在本机使用 18091、18891、18092 和 11026 端口。测试邮件由 Mailpit 收取。

```sh
mkdir -p document/build/report-classes
npm --prefix now/frontend ci
npm --prefix now/frontend run build
./now/backend/mvnw -f now/backend/pom.xml test-compile dependency:build-classpath \
    -Dmdep.outputFile="$PWD/document/build/report-classpath.txt"
CP="now/backend/target/classes:now/backend/target/test-classes:$(cat document/build/report-classpath.txt)"
javac -proc:none -encoding UTF-8 -cp "$CP" -d document/build/report-classes document/scripts/PreviewApplication.java
REVIEW_CLASSPATH="document/build/report-classes:$CP" MAILPIT="$(command -v mailpit)" \
    node document/scripts/capture_review.cjs document/build/report-ui
```

[采集脚本](../scripts/capture_review.cjs)通过真实接口完成充值、试算、提现、结算、取消订单、兑换与告警。图 1-12 按原订单金额在 H2 复演商家结算。图 4-18 使用当次随机抽奖结果。等待第二次告警至少需要一分钟。

将环境变量 `REPORT_CJK_FONT` 和 `REPORT_CJK_BOLD` 分别设为常规和粗体中文字体的文件路径。红笔批注与第一章黑白图共用常规楷体和墨色 `#CB2624`。默认从常规字体所在目录读取 `simkai.ttf`，也可用 `REPORT_CJK_PEN` 指定楷体文件。以下命令生成报告所用的图版。用新日期保留以前的图版，确认结果后再同步更新 LaTeX 中的目录、采集时间、金额及抽奖结果。

```sh
python3 document/scripts/compose_review.py document/build/report-ui --label "ui-$(date +%Y%m%d)"
```

### 调整报告中的红框和短注

[标注文件](../scripts/ui-20261226-notes.json)按图号记录红框和短注。[排版脚本](../scripts/compose_review.py)将它们绘制在 PDF 图版上，保留浏览器原图和图版尺寸。以图版左上角为原点，将整幅图宽度等比换算为 900 个单位。

- `boxes` 依次记录左、上、右、下四条边的位置。
- `notes` 依次记录文字中心的横坐标、纵坐标、字号与短注内容。`lines` 记录引线从起点到终点的坐标对。
- `headers` 存放左右对照图的两段短注，直接排入原来的标题栏。

如只需调整标注，设置好上述字体变量后，在仓库根目录运行下列命令。若使用新日期拍摄，按新图的数据和位置另存同名的 `ui-YYYYMMDD-notes.json`。没有对应标注文件的图版保留原始界面。

```sh
python3 document/scripts/compose_review.py document/report-assets/screens/ui-20261226 --label ui-20261226
make -C document/source pdf
```

### 按需生成新旧对照

在含有提交 `71eef2f` 的本地 Git 仓库中，以下命令从该提交读取旧图，将新旧图版按图号并排。对照册和单张对照图仅写入本机的 `document/build/` 目录。仅编译报告或调整批注时无需读取旧版。

```sh
python3 document/scripts/compose_review.py document/report-assets/screens/ui-20261226 \
    --comparison document/build/界面截图逐图对照.pdf --png-zip document/build/界面截图逐图对照-PNG.zip
```
