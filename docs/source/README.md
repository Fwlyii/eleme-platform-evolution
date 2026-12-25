# 软件工程中级实践实验报告（第十组）

[阅读 PDF](../软件工程中级实践-饿了么平台演进实验报告.pdf) · [主文件](tjumain.tex) · [插图](../report-assets/plates/) · [可编辑图源](../report-assets/diagram-sources/current/)

## 本地编译

1. 下载整个仓库，或同时下载 `docs/source` 和 `docs/report-assets/plates`，保持原目录结构
2. 安装完整版 TeX Live 或 MacTeX，使用 XeLaTeX 编译
3. 在编辑器中打开 `docs/source/tjumain.tex`，以该文件所在目录为工作目录，连续编译三次，生成 `tjumain.pdf`

安装了 Make 的同学也可以在仓库根目录执行

```sh
make -C docs/source pdf
```

此命令还会把编译结果复制到 `docs/软件工程中级实践-饿了么平台演进实验报告.pdf`，覆盖本地同名文件

## 字体与插图

- 排版优先使用宋体、黑体、Times New Roman 和 Consolas。缺少这些字体时使用 TeX Live 提供的 Fandol、TeX Gyre 或 Latin Modern，换行和页码可能变化，讨论页码时以仓库中的 PDF 为准
- 七章正文和附录 A 至 J 在 `body`，封面信息和排版设置在 `setup`
- 封面和目录改编自 [dataAnalysis-vision 的课程报告模板](https://github.com/Fwlyii/dataAnalysis-vision/tree/ef8df553a6bea9682a6652893b5deeae0d53995d/report/src_tex)。书法校名在 `figures/template/wordmark.pdf`，蓝色校徽在 `figures/Tjulogo.png`，成员与日期在 `setup/info.tex`，封面和目录使用 TeX Live 自带的 Fandol 宋体
- 编译直接读取 `../report-assets/plates` 中的 66 张 PNG 和 15 张 PDF，以及 `figures` 中的 [Java 图标](https://github.com/devicons/devicon/blob/v2.16.0/icons/java/java-original.svg)
- [第一章开篇](../report-assets/previews/第一章开篇预览.pdf)的[项目总览](../report-assets/plates/project-overview.pdf)参考了 [dataAnalysis-vision 的总览图](https://github.com/Fwlyii/dataAnalysis-vision/blob/main/report/src_tex/figures/charts/teaser.pdf)的三栏布局，展示本项目的订单流程、联调数据和系统界面。[可编辑 SVG](../report-assets/diagram-sources/current/project-overview.svg) 已内嵌截图，修改后导出同名 PDF 至 `plates` 即可
- 图 1-1、1-2、1-3、1-5、1-7 和 1-10 使用[黑白批注版](../report-assets/previews/黑白插图逐图对照.pdf)，图 1-4 和 1-6 使用[蓝色插图第二版](../report-assets/previews/blue-v2/插图第二版对照与正文样稿.pdf)
- 图 2-1、2-3、2-4、2-5、5-8 和 6-2 的[逐图对照稿](../report-assets/previews/蓝色插图逐图对照.pdf)按图号排列，每页左侧为原图，右侧为报告采用的蓝色矢量图
- 编辑 `../report-assets/diagram-sources/current` 中对应的 `-v2.svg` 后，导出同名矢量 PDF 到 `plates` 目录即可。原图保留在该目录
