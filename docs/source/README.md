# 实验报告 LaTeX 源码（天津大学课程实践模板）

本目录沿用 `lightweight-takeout-platform` 的天津大学 LaTeX 模板配置（`tjumain.tex`、`setup/`、`figures/Tjulogo.png`），正文由 `scripts/report/render_latex.py` 从统一报告内容模型生成到 `body/`，编译输出 `../软件工程中级实践-饿了吧平台演进实验报告.pdf`。

## 编译方式

正文内容应在 `scripts/report/chapters_*.py` 与 `compact_appendices.py` 修改，由统一模型同步生成 Word 和本目录的 `body/*.tex`。完整流程及图片来源说明见 `docs/REPORT.md`；直接修改 `body` 下文件会在重新生成时被覆盖。

在 `docs/source/` 目录执行：

```bash
tectonic -C tjumain.tex
```

或使用 XeLaTeX：

```bash
xelatex tjumain.tex
xelatex tjumain.tex
```

模板目录保留章与下一级节标题，正文与 A–G 附录合用连续页码。章标题加粗，节标题缩进且不加粗；Word 使用 TOC 1 / TOC 2 样式和两级目录域。最终排版审计针对 PDF，Word 版在不同软件中的分页可能不同。

报告采用黑白正文、黑色目录和标题，提示框使用浅灰底与细灰边，蓝色仅用于空心小三角等小面积点缀。黑白 UML 保持原有线条与字体。第 7 章末含致谢，感谢李罡老师。参考报告的源码观察、成稿核对和取舍见 [版式参考记录](LAYOUT_NOTES.md)。

封面成员表仅含学号与姓名，不展示题目行、个人 Git 账号或组内职务。33 张结构图由 `scripts/report/render_monochrome.py` 生成，源文件保存在 `docs/report-assets/diagram-sources/`；PDF 优先嵌入矢量 PDF，Word 使用高分辨率 PNG。本机补测、无鼠标截图与报告更新的完整交接提示词见 `docs/LOCAL_VALIDATION_PROMPT.md`。
