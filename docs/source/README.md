# 软件工程中级实践实验报告（第十组）

[阅读 PDF](../软件工程中级实践-饿了吧平台演进实验报告.pdf) · [主文件](tjumain.tex) · [插图](../report-assets/plates/) · [可编辑图源](../report-assets/diagram-sources/current/)

## 本地编译

1. 下载整个仓库，或同时下载 `docs/source` 和 `docs/report-assets/plates`，保持原目录结构
2. 安装完整版 TeX Live 或 MacTeX，使用 XeLaTeX 编译
3. 在编辑器中打开 `docs/source/tjumain.tex`，以该文件所在目录为工作目录，连续编译三次，生成 `tjumain.pdf`

安装了 Make 的同学也可以在仓库根目录执行

```sh
make -C docs/source pdf
```

此命令还会把编译结果复制到 `docs/软件工程中级实践-饿了吧平台演进实验报告.pdf`，覆盖本地同名文件

## 字体与插图

- 排版优先使用宋体、黑体、Times New Roman 和 Consolas。缺少这些字体时使用 TeX Live 提供的 Fandol、TeX Gyre 或 Latin Modern，换行和页码可能变化，讨论页码时以仓库中的 PDF 为准
- 七章正文和附录 A 至 J 在 `body`，封面信息和排版设置在 `setup`
- 编译直接读取 `../report-assets/plates` 的 80 张 PNG，以及 `figures` 中的校徽和 [Java 图标](https://github.com/devicons/devicon/blob/v2.16.0/icons/java/java-original.svg)
- 调整插图时，可编辑 `../report-assets/diagram-sources/current` 中的同名 SVG，再导出 PNG 替换对应图片
