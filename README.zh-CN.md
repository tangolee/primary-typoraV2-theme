# Primary for Typora 2 · 中文说明

**[Primary](https://github.com/primary-theme/obsidian)（Cecilia May 的 Obsidian 暖纸 + 陶土色主题）的 Typora 2 移植版。**
按 Typora 2 的结构化主题格式重写：Typora 能带进导出（Word、HTML、PDF）的东西写进 `theme.toml`，
格式表达不了的装饰写进 `theme.css`。

仓库是 [primary-typora-theme](https://github.com/tangolee/primary-typora-theme)（Typora 1 版）的 V2 版本，
**只在本地做版本管理，没有建远程仓库、也没有发布**。

![Primary for Typora 2 · 浅色](docs/screenshot-typora2-light.png)

---

## 为什么不是把旧 CSS 改一改

Typora 2 完全不读 Typora 1 的 `.css` 主题（官方说法：拷进 Themes 文件夹也不会有任何效果）。V2 的主题是一个带
`theme.toml` 的文件夹，格式存在的意义是让 Typora「读懂」主题而不是只会照着刷颜色：它会读标题尺寸和间距来排长文档，
把 `[vars]`、`[elements]` 翻译成 Word 样式。所以这次不是 CSS 搬家，而是用格式自己的词汇把设计重述一遍，
剩下的才留作装饰。

| 设计元素                     | 现在放哪                                        | 说明                                                    |
| ---------------------------- | ----------------------------------------------- | ------------------------------------------------------- |
| 字体、行宽、整套色阶         | `[vars]`、`[vars.light]`、`[vars.dark]`         | `content-width` 取 49rem：54rem 减去 2.5rem 的页面内边距 |
| 标题字号、间距、墨色         | `[elements.headings]`、`[elements.h1]`…`h6`     | 1.9em / 1.5em / 1.25em…，字重 650                       |
| 引用、代码块、表格、列表     | `[elements.blockquote/code-block/table/list]`   | 引用＝竖线＋淡底；表格＝带栏线的网格＋隔行底色           |
| 粗体、斜体、链接、标签       | `[elements.strong/link]` + `theme.css`          | 格式里 `em` 没有对应键，斜体的蓝墨放在 CSS              |
| 窗口、侧栏、面板             | `[chrome.light]`、`[chrome.dark]`               | 暖灰、不做卡片，整页就是界面                            |
| 随主题打包的字体             | `[[fonts]]`                                     | 四个字族，V2 不允许主题联网取字体                        |
| 代码高亮                     | `[syntax]` + `syntax/primary-*.json`            | 用 Primary 自己的调色板生成的 TextMate 主题             |
| Callout 卡片、胶囊标签、键帽 | `theme.css`                                     | 格式没有键名的形状与生成内容                            |
| 点阵／格线纸                 | `[variants.paper]` + `theme.css`                | Typora 1 时代需要六个 CSS 文件才做到的事                 |

## 安装

1. **设置 ▸ 视图 ▸ 打开文件夹**，打开 Themes 目录（`%USERPROFILE%\.config\Typora\Themes`、`~/.config/Typora/Themes`）。
2. 把整个 **`primary/`** 文件夹拷进去，得到 `Themes/primary/theme.toml`。
3. **设置 ▸ 视图**：把 **浅色主题** 选成 **Primary**；用深色的话，**深色主题** 也选 **Primary**。
   Primary 是 `auto` 主题（自带浅色与深色两套配色），但 Typora 只在你选中的那个外观里应用它——
   深色主题留在「默认」，深色模式就还是默认主题。

也可以把文件夹压成 `primary.typora-theme` 打开，Typora 会安装并询问是否启用；`primary/cover.webp` 是 500×400 的预览图。

## 纸张纹理

Primary 的可选点阵／格线纸做成了一个 **变体**：设置 ▸ 视图里主题下方的 **Paper**（Plain / Dots / Grid）。
选择只改变两个自定义变量（`paper-dots`、`paper-grid`），由 `theme.css` 读取，所以纯色主题完全不受影响。

如果某个 Typora 2 构建没有列出这个选项，同样的纹理在 `user.css`（`Themes/user.css`，叠加在所有主题之上）里两行就够：

```css
/* 点阵 */
.ty-document {
  background-image: radial-gradient(circle, color-mix(in srgb, var(--color-text) 15%, transparent) 1px, transparent 1px);
  background-size: 50px 50px;
}
```

格线把 `15%` 换成 `6%`，并换成两条 `linear-gradient(to left / to top, …)`。这两个浓度是量出来的：满页格线的着墨量比点阵重得多。

## Callout、标签、键帽

- **原生 alert**（`> [!NOTE]`、`[!TIP]`、`[!IMPORTANT]`、`[!WARNING]`、`[!CAUTION]`）取 `[vars]` 里
  `alert-note`…`alert-caution` 的色相，按 Primary 的 32.5% 混进页面底色，卡片圆角由 `theme.css` 画。
- **完整的 Obsidian callout 集合**继续用裸 HTML 块，写法和 Typora 1 版一致：

  ```html
  <div class="callout" data-callout="info" data-callout-title="自定义标题">
  蓝绿色调，直接来自 Primary 自己的配色。
  </div>
  ```

- **胶囊标签**挂在保留的空锚点上——Typora 渲染时会丢掉用户写的 `class`/`id`，只有链接的 `href` 能活到实时预览：

  ```markdown
  [#primary-features](#tag)   默认胶囊
  [#yellow-pill](#tag-1)      赭黄
  [#red-pill](#tag-2)         陶土红
  [#blue-pill](#tag-3)        石板蓝
  ```

## 字体

随主题打包四个字族的 woff2（V2 主题不允许联网加载字体）：**Inter**（拉丁／希腊／西里尔）、**HarmonyOS Sans SC**（中日韩）、
**Maple Mono NF CN**（代码，中文与拉丁共用 1:2 等宽网格）、**Cascadia Code**（代码回退）。授权与来源见 [FONTS.md](FONTS.md)。
设置 ▸ 视图里的正文字体／代码字体会覆盖所有主题；想看到 Primary 自己的排版，把它们留在「自动（跟随主题）」。

## 验证情况

- `primary/theme.toml` 通过 Typora 官方 schema 校验（<https://docs.typora.io/schema/theme-1.json>，副本在 `dev/`）；
  `python dev/validate-theme.py` 还会检查 `css`、`[[fonts]]`、`[syntax]` 引用的文件是否都在主题文件夹里，
  以及 `theme.css` 读取的每个 `var(--theme-*)` 是否都有对应变量。
- `docs/` 下的截图取自 **Typora 2.0.0-beta4**（Windows，装了本主题）：浅色与深色两套配色、属性卡、目录卡、标题、
  行内代码、引用、callout 卡片都是 Typora 实际渲染的结果，不是浏览器里仿出来的。
- `dev/try-in-typora.ps1` 会安装主题、用 Typora 打开 `docs/demo.md`、截取窗口，然后把机器恢复原状
  （还原 `settings.toml`、删掉装进去的文件夹）。

## 目录结构

```
primary/                 主题文件夹 —— 装的就是它
  theme.toml             元数据、[vars]、[elements]、[chrome]、[[fonts]]、[syntax]、[variants]
  theme.css              callout 卡片、胶囊标签、键帽、目录与脚注卡片、纸张纹理
  syntax/primary-*.json  代码块用的 TextMate 配色（浅色、深色）
  fonts/                 四个字族
  cover.webp             预览图（500 × 400）
dev/                     校验、语法主题生成、Typora 试装脚本
docs/                    演示文档与截图
```

## 授权

上游 Primary 是 GPL-3.0，本移植沿用——见 [LICENSE](LICENSE)。打包字体各有自己的条款，见 [FONTS.md](FONTS.md)。
