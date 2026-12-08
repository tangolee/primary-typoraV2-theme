# Primary for Typora 2

**English** · [简体中文](README.zh-CN.md)

**The [Primary](https://github.com/primary-theme/obsidian) theme — Cecilia May's warm paper-and-terracotta Obsidian
theme — rebuilt in Typora 2's structured theme format: `theme.toml` for everything Typora can carry into exports,
`theme.css` for the decoration it cannot name.**

This repository is the Typora 2 port of [primary-typora-theme](https://github.com/tangolee/primary-typora-theme),
which did the same job for Typora 1's plain-CSS themes.

![Primary for Typora 2 — light mode](docs/screenshot-typora2-light.png)

![Primary for Typora 2 — dark mode](docs/screenshot-typora2-dark.png)

## Credits

This theme exists because of **[Primary](https://github.com/primary-theme/obsidian)**, the Obsidian theme by
**Cecilia May**. Every colour, the reading measure, the heading ramp, the callout palette, the pill tags and the
paper texture are hers; this repository only re-expresses them in Typora 2's theme format. Primary is GPL-3.0
upstream and this port keeps it.

The port this one grows out of — [primary-typora-theme](https://github.com/tangolee/primary-typora-theme) — did
the same job for Typora 1's plain-CSS themes.

---

## Why a separate theme folder instead of the old CSS

Typora 2 does not read Typora 1 theme files at all ("copying one into the Themes folder does nothing"). A Typora 2
theme is a folder with a `theme.toml`, and the format exists so Typora can *understand* the theme rather than only
paint with it: it reads heading sizes and margins to lay out long documents, and it turns `[vars]` and `[elements]`
into Word styles on export. So the port is not a translation of CSS rules — it is a re-expression of the design in
the format's own vocabulary, with the rest kept as decoration.

| What the design needs           | Where it lives now                            | Notes                                                    |
| ------------------------------- | --------------------------------------------- | -------------------------------------------------------- |
| Fonts, measure, colour ramps    | `[vars]`, `[vars.light]`, `[vars.dark]`       | `content-width` is 49rem: 54rem minus the 2.5rem padding |
| Heading sizes, margins, inks    | `[elements.headings]`, `[elements.h1]` … `h6` | 1.9em / 1.5em / 1.25em … at weight 650                   |
| Quote, code block, table, lists | `[elements.blockquote/code-block/table/list]` | quote = bar + soft fill, table = ruled grid with stripes |
| Bold, italic, links, tags       | `[elements.strong/link]` + `theme.css`        | `em` has no element key, so italic ink is in the CSS     |
| Window, sidebar, panels         | `[chrome.light]`, `[chrome.dark]`             | warm greys, no cards — the page is the interface         |
| Bundled fonts                   | `[[fonts]]`                                   | four families, no network fetch allowed in Typora 2      |
| Code colours                    | `[syntax]` + `syntax/primary-*.json`          | TextMate themes generated from Primary's own palette     |
| Callout cards, pill tags, kbd   | `theme.css`                                   | shapes and generated content the format has no key for   |
| Dotted / lined paper            | `[variants.paper]` + `theme.css`              | the thing Typora 1 needed six CSS files for              |

## Install

**The short path:** download [`primary-0.1.0.typora-theme`](https://github.com/tangolee/primary-typoraV2-theme/releases/latest)
from the releases page and open it — Typora asks before installing it into the Themes folder and then offers to apply
it. The zip is the whole `primary/` folder, fonts included.

**From a clone:**

```bash
git clone https://github.com/tangolee/primary-typoraV2-theme.git
# then copy (or symlink) the theme folder into Typora's Themes folder
```

1. **Settings ▸ View ▸ Open Folder** — this opens the Themes folder
   (`%USERPROFILE%\.config\Typora\Themes`, `~/.config/Typora/Themes`).
2. Copy the whole **`primary/`** folder into it, so you end up with `Themes/primary/theme.toml`.
3. **Settings ▸ View**: pick **Primary** as the **Light Theme** and, if you use dark mode, also as the **Dark Theme**.
   Primary is an `auto` theme — it carries a light and a dark palette — but Typora only applies a theme to the
   appearance it is selected for. Leaving *Dark Theme* at **Default** gives you Default in dark mode.

You can also zip the folder as `primary.typora-theme` and open it; Typora installs it and offers to apply it.
`primary/cover.webp` is the preview thumbnail (500 × 400).

## The paper texture

Primary's optional dotted or lined paper is a **variant**: Settings ▸ View shows a **Paper** option under the theme
with *Plain*, *Dots* and *Grid*. The choice only sets two custom variables (`paper-dots`, `paper-grid`) that
`theme.css` reads, so the plain theme is untouched.

If a build of Typora 2 does not list the option, the same texture is two lines in `user.css`
(`Themes/user.css`, applied on top of every theme):

```css
/* Dots */
.ty-document {
  background-image: radial-gradient(circle, color-mix(in srgb, var(--color-text) 15%, transparent) 1px, transparent 1px);
  background-size: 50px 50px;
}
```

For the grid, use `6%` instead of `15%` and two `linear-gradient(to left / to top, …)` layers. The two strengths are
measured, not guessed: a full grid puts far more ink on the page than a field of dots.

| Dots | Grid |
| ---- | ---- |
| ![Dotted paper](docs/screenshot-typora2-paper-dots.png) | ![Lined paper](docs/screenshot-typora2-paper-grid.png) |

## Callouts, tags, key caps

- **Native alerts** (`> [!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`) take their hues from
  `alert-note` … `alert-caution` in `[vars]`, tinted at Primary's 32.5 % and drawn as rounded cards by `theme.css`.
- **The full Obsidian set** works through a raw HTML block, exactly as in the Typora 1 version:

  ```html
  <div class="callout" data-callout="info" data-callout-title="自定义标题">
  Blue-green tinted, straight from Primary's own palette.
  </div>
  ```

- **Pill tags** hang off a reserved, inert anchor — Typora drops user `class`/`id` while rendering, so this is the
  only hook that survives in live preview:

  ```markdown
  [#primary-features](#tag)   default pill
  [#yellow-pill](#tag-1)      ochre
  [#red-pill](#tag-2)         terracotta
  [#blue-pill](#tag-3)        slate
  ```

![Callout cards and pill tags](docs/screenshot-typora2-light-text.png)

![The same section in dark mode](docs/screenshot-typora2-dark-text.png)

## Fonts

Four families ship with the theme as woff2, because Typora 2 themes may not load anything from the network:
**Inter** (Latin/Greek/Cyrillic), **HarmonyOS Sans SC** (CJK), **Maple Mono NF CN** (code, CJK on the same 1:2
monospace grid) and **Cascadia Code** (code fallback). See [FONTS.md](FONTS.md) for licences and provenance.
Settings ▸ View overrides the body and code fonts for every theme — leave them on *Auto (Follow Theme)* to see
Primary's own typography.

## Verification

- `primary/theme.toml` validates against Typora's published schema
  (<https://docs.typora.io/schema/theme-1.json>, copied into `dev/`): `python dev/validate-theme.py` also checks
  that every `css`, `[[fonts]]` and `[syntax]` path exists in the folder and that every `var(--theme-*)` the
  stylesheet reads is a variable the theme defines.
- The images in `docs/` are **rendered, not screenshotted**, from Typora 2.0.0 (build `2.0.0-beta4+3ea25aa3`) on
  Windows. `dev/export-demo.ps1` exports `docs/demo.md` through Typora's own headless exporter, so the page
  carries the *compiled* theme — every `--theme-*` / `--color-*` token Typora derived from `theme.toml`, plus the
  real DOM and its class names — and `dev/make-screenshots.py` renders that page with headless Chrome at 2x and
  crops it. A window capture cannot do this job: it takes whatever is in front of the window, the taskbar, and
  whatever scroll position the document happened to be left at.

  ```bash
  pwsh -File dev/export-demo.ps1 -Variants plain,dots,grid
  python dev/make-screenshots.py
  ```

  The renderer applies two corrections to the exported page. Both are things Typora's editor already does, and
  neither touches `primary/`:

  - **It adds `ty-document` to the exported `<main>`.** `theme.css` scopes every one of its rules to
    `.ty-document`, and the export's DOM does not carry that class — so in a plain HTML export **the theme's
    decoration is dead**: callout cards, pill tags, key caps and the paper texture all fall back to Typora's
    defaults. The exported page still carries every token, so this is a missing ancestor class, not a missing
    theme. Worth knowing if you export to HTML yourself.
  - **It hides `.md-html-block-inner`.** The editor's stylesheet has `.md-html-block-inner { display: none }`;
    the export ships no such rule, so every raw HTML block prints its escaped source underneath the rendered
    result.
- `dev/try-in-typora.ps1` installs the theme, launches Typora on `docs/demo.md`, captures the window and puts the
  machine back (it restores `settings.toml` and removes the folder). Its capture is for eyeballing only, and it
  says so in the file name when `PrintWindow` fails and it has to fall back to a screen copy.
- `dev/probe-theme.mjs` is a DevTools-protocol probe. It needs `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` to be
  honoured, which this build does not do — no port opens, by environment variable or by command-line argument —
  so the probe is kept for builds that do.

## Repository layout

```
primary/                 the theme folder — this is what you install
  theme.toml             metadata, [vars], [elements], [chrome], [[fonts]], [syntax], [variants]
  theme.css              callout cards, pill tags, key caps, TOC and footnote cards, paper texture
  syntax/primary-*.json  TextMate colour themes for code blocks (light, dark)
  fonts/                 the four bundled families
  cover.webp             preview thumbnail (500 × 400)
dev/                     validation, syntax-theme generation, the export and render scripts, the Typora try-out script
docs/                    demo document and the rendered images used above
```

## Licence

Primary is GPL-3.0 upstream and this port keeps it — see [LICENSE](LICENSE). The bundled fonts carry their own
terms; [FONTS.md](FONTS.md) lists them.
