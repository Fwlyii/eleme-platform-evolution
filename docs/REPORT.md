# 总报告与核验记录

本次交付是一份《软件工程中级实践》平台演进总报告，提供两种文件格式：

- [Word 可编辑稿](软件工程中级实践-饿了吧平台演进实验报告.docx)
- [PDF 固定排版稿](软件工程中级实践-饿了吧平台演进实验报告.pdf)

两种格式采用同一内容模型生成，排版和页数可以不同，不代表两份专题报告。

2026 年 11 月 17 日最终核验的同口径对比如下：

| 指标 | 两份参考合计 | 当前总报告 |
| --- | ---: | ---: |
| DOCX 段落与表格字符（含英文、数字、代码） | 87,763 | 201,735 |
| XML 文本中的纯汉字 | 39,763 | 40,278 |
| 插图出现次数 | 80 | 86 |
| 不同嵌入图片（当前按 SHA256 去重） | 80 | 84 |

PDF 已切换为复用上游 `lightweight-takeout-platform` 仓库中的天津大学实验报告 LaTeX 模板（源码位于 `docs/source/`），由 Tectonic / XeLaTeX 编译生成。篇幅超过参考指字符与中文说明量均达标，不要求页数相同；版心、字号和图表排列会影响页数。

## 内容和证据

总报告包含八章正文与五个附录，覆盖任务需求、重构与设计原则、十九张新增表的完整字段字典、钱包与积分及会员营销实现、独立 API 监控、部署、业务算例和一致性边界。

附录逐项整理 47 个真实演进端点、请求与响应 record 定义、十九张表的索引及仓储访问、58 个实际测试方法和原始断言。正文、接口说明与附录各有用途；代码摘录用于追溯实现，不代替运行结果。

2026 年 11 月 17 日本次复测：后端 398 项中 394 项通过、4 项原生基础设施测试按条件跳过，零失败、零错误；前端 243 项通过。历史浏览器十一项验收与七项故障注入来自 2026 年 11 月 16 日保存的 PASS 日志，本次没有重新启停中间件。历史会话记载的 79 项原生服务规模单独注明，静默服务日志未保留完整 Surefire 汇总，不把它写成本次重新执行的结果。

图片包括运行界面截图、架构/UML 设计示意和既有日志的排版图。图题区分三者，日志排版图不冒充终端截图；未展示兑换成功凭证或预警参数的图片也不作为这些动作成功的证明。当前积分到期提醒仅实现站内信，SMTP 邮件属于 API 告警通道。

## 可复核数据

- [完整核验 JSON](report-assets/verification.json)：字符数、纯汉字数、图片去重数、PDF 逐页审查和检查项。
- [端点、测试、图片索引](report-assets/inventory.json)：图片种类、图题、源文件和 SHA256。
- [源码 SHA256](report-assets/source-sha256.json)：数据库迁移与演进模块源码版本指纹。
- [后端实际测试摘要](report-assets/evidence/backend-summary.txt)、[前端实际测试摘要](report-assets/evidence/frontend-summary.txt)、[去除环境属性的 JUnit XML](report-assets/evidence/junit)。
- [历史浏览器记录](report-assets/evidence/browser-historical.log)、[历史故障记录](report-assets/evidence/faults-historical.log)。
- [PDF 目录页码](report-assets/toc-pages.json)、[分页抽检缩略图](report-assets/layout-contact-sheet.jpg)。

比较口径保持一致：总字符数为 DOCX 正文段落加表格单元格字符，包含中文、英文、数字和代码，不能称为同等数量的汉字。另给出 XML 去重文本字符与纯汉字数，避免表格布局或源代码长度掩盖中文说明篇幅。图片同时统计插入次数与嵌入图像 SHA256 去重数。表格总数含代码框及双图排版表，不单独把该数字作为内容质量结论。

Word 使用原生 Heading 1/2/3 与 TOC 目录域。首次打开、改正文或改封面后，在 Word 中更新全部域或右击目录更新，以计算 Word 自身的页码。PDF 版的封面、罗马数字目录与章节交叉引用由 LaTeX（`docs/source/tjumain.tex`）在多轮编译中自动排版生成。

## 再生成

图片、内容、LaTeX 模板（`docs/source/`）、图表渲染器和经过整理的运行证据均已保存到仓库，不依赖临时聊天中的图片数据。请先准备 Python 3.10 或以上以及 Tectonic（或 XeLaTeX）。示例 Python 依赖安装到临时目录，避免混入项目依赖：

```bash
python3 -m venv /tmp/eleme-report-venv
/tmp/eleme-report-venv/bin/pip install -r scripts/report/requirements.txt
export REPORT_TECTONIC=/home/wenli/.local/share/course-report-tools/tectonic/tectonic
/tmp/eleme-report-venv/bin/python scripts/report/finalize_report.py
/tmp/eleme-report-venv/bin/python scripts/report/verify_report.py
```

也可在 `docs/source/` 目录直接运行 `tectonic -C tjumain.tex` 或 `xelatex tjumain.tex` 编译 PDF。现有图片无需重新渲染；修改图文后，可分别运行 `scripts/report/render_diagrams.mjs`、`render_extra_diagrams.mjs`、`render_batch3.mjs` 和 `render_evidence.mjs`（需 Node.js 与 Playwright/Chrome），再生成文档。所有这些命令只生成本地报告，不调用业务写接口或发送邮件。

`finalize_report.py` 优先保留当前证据目录；在本次原始临时日志仍存在时，会读取该批日志更新摘要。本次日期与记录明确固定为 2026 年 11 月 17 日；未来重新验收时应采集新的日志并更新日期，不把旧记录冒充新验证。

## 成员信息与提交说明

封面与第 1.1 节的学校、学院、专业、年级、组别、成员姓名、学号及 Git 标识已依据上游仓库 `https://github.com/Fwlyii/lightweight-takeout-platform.git`（`docs/final.pdf` 与 Git 提交记录）补全；当前演进仓库历史仅含基线导入提交 `f00f7e7`，若后续各成员分别推送演进代码，可再补充对应提交哈希。在 Word 中编辑正文或封面后请右击目录更新全部域。此次未提交、推送代码或公开发布任何服务。
