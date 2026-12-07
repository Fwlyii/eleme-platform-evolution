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

`scripts/report/capture_ui.py --capture-profile redesign` 启动隔离的 H2 预览后端与当前生产构建。合成账号通过真实认证和业务接口完成操作，Playwright 从实际 DOM 节点或视口截图，关闭动画并移开悬停位置，不写入浏览器数据来伪造结果。

- 图片位于 `docs/report-assets/screens/ui-refresh-*.png`。
- 哈希、环境、视口与无指针的取图方式记录在 `docs/report-assets/redesign-capture.json`。
- 操作与响应式断言记录在 `docs/report-assets/evidence/ui-redesign-checks.json`。
- 本轮前端测试和构建日志另存 `docs/report-assets/evidence/ui-redesign/`，不覆盖此前的原生服务测试记录。

报告中标注“改版 H2 演示”的画面说明当前界面和对应的真实演示操作。MySQL、Redis、RabbitMQ、Mailpit 的本机取证原图和日志保留原文件，不将两类账号的金额、积分或订单编号混用。

## 重现

先安装前端依赖、构建生产包，并以 Java 17 编译后端测试资源与导出 classpath。再执行：

```bash
python3 scripts/report/capture_ui.py \
  --capture-profile redesign \
  --classpath-file /tmp/eleme-ui-redesign/classpath.txt \
  --java-home /path/to/jdk-17 \
  --frontend-log /tmp/eleme-ui-redesign/frontend-test.log \
  --build-log /tmp/eleme-ui-redesign/build.log
python3 scripts/report/prepare_visuals.py
python3 scripts/report/finalize_report.py
python3 scripts/report/verify_report.py
```

`--java-home` 与 classpath 文件按本机环境设置。前端测试和构建日志必须来自当前代码的成功执行，截图完成后自动归档日志、源码哈希和验证摘要。截图从新建的隔离内存库生成，不连接已有业务数据库。
