# 实验报告 LaTeX 源码（天津大学课程实践模板）

本目录沿用 `lightweight-takeout-platform` 的天津大学 LaTeX 模板配置（`tjumain.tex`、`setup/`、`figures/Tjulogo.png`），正文由 `scripts/report/render_latex.py` 从统一报告内容模型生成到 `body/`，编译输出 `../软件工程中级实践-饿了吧平台演进实验报告.pdf`。

## 编译方式

在 `docs/source/` 目录执行：

```bash
tectonic -C tjumain.tex
```

或使用 XeLaTeX：

```bash
xelatex tjumain.tex
xelatex tjumain.tex
```
