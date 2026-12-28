# 第十组 · 饿了么平台演进实验报告

[**阅读最终版 PDF（122 页）**](软件工程中级实践-饿了么平台演进实验报告.pdf) · [XeLaTeX 源码](source/tjumain.tex) · [截图与图版](ui-design/README.md#按报告图号重新截图)

最终版以 12 月 26 日提交的 PDF 和对应源码为准，包含七章正文、附录 A 至 J 和更新后的 26 幅界面图版。[Word 早期稿](软件工程中级实践-饿了吧平台演进实验报告.docx)保留了 12 月 13 日的内容和原文件名，适合查阅早期设计。两版的章节、插图和页码有差异。

## 编译与查阅

在仓库根目录执行 `make -C document/source pdf`，或在 `document/source/` 下用 XeLaTeX 连续编译三次 `tjumain.tex`。Make 命令会覆盖本地的同名 PDF。详见[编译说明](source/README.md)。[早期生成记录](REPORT.md)中的 Python 脚本用于旧稿，运行前请另存副本。

报告中的路径沿用撰写时的目录结构。查阅源码时可按下表定位。

| 报告中的路径 | 当前入口 |
| --- | --- |
| `backend/`、`frontend/` | [演进版后端](../now/backend/) · [演进版前端](../now/frontend/) |
| `docs/DEPLOYMENT.md`、`docs/DEVELOPMENT.md` | [部署](../now/docs/DEPLOYMENT.md) · [开发](../now/docs/DEVELOPMENT.md) |
| `docs/source/`、`docs/report-assets/` | [排版源码](source/) · [图版与测试记录](report-assets/) |
| `scripts/report/` | [报告脚本](scripts/) |

查看[版本对照](版本对照.md)、[演进前的代码](../past/)、[演进后的代码](../now/)和[原项目来源](../now/docs/UPSTREAM.md)。原 [CI 配置](ci/README.md)已存档。
