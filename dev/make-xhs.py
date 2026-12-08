"""Build the Xiaohongshu (RED) image set for the Typora 2 theme.

    pwsh -File dev/export-demo.ps1 -Variants plain,dots,grid
    python dev/make-xhs.py
    python dev/make-xhs.py --only 3

Writes into dist/xhs/:

    01-cover.png … 09-install.png   1080×1440 at 2× — 2160×2880, the 3:4 RED wants
    caption.md                     title, body copy, hashtags
    _NN-*.html                     the pages the cards were photographed from
    _contact.png                   nine-up overview, for judging the set

Why the cards are rendered and not drawn
---------------------------------------
The theme is CSS, and the only honest picture of it is the theme itself. In
Typora 1 that meant linking `dist/primary.css`; here there is no such file to
link — Typora 2 *compiles* `theme.toml` into `--theme-*` / `--color-*` custom
properties and inlines the result into whatever it exports. So each card is
built from a page Typora itself exported:

* the two `<style>` blocks are lifted verbatim — the host's document sheet and
  the compiled theme, fonts and all;
* the snippets inside each window are sliced out of that page's `<main>` by
  element, not retyped, so a card cannot claim a style the theme does not have.

Re-running this after a theme change re-prints the cards from the new theme.

Two details make the theme render properly outside Typora
--------------------------------------------------------
* `html { font-size: … }` is the zoom. The theme is written in rem, so raising
  the root size scales measures, paddings and headings together — an honest
  enlargement rather than a `transform`. That is also why the cards stay sharp:
  nothing is ever rasterised and then scaled.
* `ty-document` is added to each window's `<main>`. theme.css scopes every one
  of its rules to `.ty-document`, and an exported page's `<main>` does not
  carry that class, so without it the theme's decoration is dead. This is the
  same correction dev/make-screenshots.py applies, for the same reason.

The dark half of a comparison card is the light sheet plus the dark palette
scoped to a class. That is exact rather than approximate: the two palettes
differ only in the custom properties they declare, and custom properties
inherit, so a subtree that re-declares them *is* the dark theme.
"""

from __future__ import annotations

import argparse
import html as html_mod
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = ROOT / "dist" / "xhs"

DEFAULT_EXPORT_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp" / "primary-v2-export"

CARD_W, CARD_H = 1080, 1440
SCALE = 2  # 2×: RED downsamples, and text stays crisp on a phone

CHROME_CANDIDATES = [
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
]

# What the pipeline depends on; a page missing any of these is not the demo
# document, and rendering it would quietly produce the wrong picture.
REQUIRED = (
    b'<main class="typora-export-content">',
    "Primary 主题移植演示".encode("utf-8"),
)

# The exported page scopes its two palettes to the OS colour scheme, not to the
# data-appearance attribute, so flipping the attribute changes the code-fence
# colours and nothing else. To pin a palette the wanted query is made
# unconditional and the other one unreachable.
LIGHT_QUERY = "@media (prefers-color-scheme: light)"
DARK_QUERY = "@media (prefers-color-scheme: dark)"

# The dark palette's selector, as the compiled sheet writes it. Re-pointing it
# at a class is what makes a two-up comparison possible on one page.
ROOT_SELECTOR = ':root:where([data-ty-theme="user.local/primary"])'


def log(msg: str) -> None:
    print(msg, flush=True)


def die(msg: str) -> None:
    print(f"FAIL {msg}", file=sys.stderr)
    sys.exit(1)


# ── the exported page, taken apart ──────────────────────────────────────────

class Export:
    """One exported page, split into the parts a card needs."""

    def __init__(self, path: Path) -> None:
        if not path.is_file():
            die(f"no exported page at {path} — run dev/export-demo.ps1 first")
        raw = path.read_bytes()
        for needle in REQUIRED:
            if needle not in raw:
                die(f"{path.name} is missing {needle!r} — this is not the demo document")
        self.text = raw.decode("utf-8")

        self.html_attrs = re.match(r"<!doctype html>\s*<html([^>]*)>", self.text, re.I).group(1)

        styles = [self.text[m.end():e] for m in re.finditer(r"<style>", self.text)
                  for e in [self.text.find("</style>", m.end())]]
        if len(styles) != 2:
            die(f"{path.name} has {len(styles)} <style> blocks, expected 2 "
                "(host sheet + compiled theme)")
        self.host_css, self.theme_css = styles

        i = self.text.find('<main class="typora-export-content">')
        j = self.text.find("</main>", i)
        if i < 0 or j < 0:
            die(f"{path.name} has no <main> to slice")
        self.main = self.text[i:j]

    def palette(self, appearance: str) -> str:
        """The compiled sheet with one palette pinned and the other unreachable."""
        css = self.theme_css
        if LIGHT_QUERY not in css or DARK_QUERY not in css:
            die("the compiled sheet has no light/dark media pair to switch on")
        if appearance == "dark":
            return css.replace(DARK_QUERY, "@media all").replace(LIGHT_QUERY, "@media not all")
        return css.replace(LIGHT_QUERY, "@media all").replace(DARK_QUERY, "@media not all")

    def dark_scoped(self) -> str:
        """The dark palette, unwrapped from its media query and pointed at `.dark`.

        Exact, not approximate: the block declares custom properties and nothing
        else, so a subtree that inherits them is the dark theme.
        """
        css = self.theme_css
        m = re.search(re.escape(DARK_QUERY) + r"\s*\{(.*?)\n\}\n", css, re.S)
        if not m:
            die("could not find the dark palette block to scope")
        inner = m.group(1)
        # The block opens with the theme's own :root selector; the chrome block
        # further down repeats it alongside .wb-* selectors. Only the first is
        # needed here, and only the first is safe to re-point at a class.
        if inner.count(ROOT_SELECTOR) < 1:
            die("the dark palette block does not start with the theme's :root selector")
        return inner.replace(ROOT_SELECTOR, ".dark", 1)


# ── slicing the demo document by element ────────────────────────────────────

def slice_element(html: str, start: int, tag: str) -> str:
    """From `start`, return through the matching close tag of `tag`.

    Depth counting, not a regex: these elements nest (`<ul>` inside `<ul>`), and
    a lazy `.*?</ul>` would stop at the first inner close and leave the card with
    half an element. Getting this wrong looks like a theme bug.
    """
    opens = re.compile(rf"<{tag}\b", re.I)
    closes = re.compile(rf"</{tag}\s*>", re.I)
    depth, i = 0, start
    while i < len(html):
        o, c = opens.search(html, i), closes.search(html, i)
        if c is None:
            raise ValueError(f"unclosed <{tag}> at {start}")
        if o is not None and o.start() < c.start():
            depth += 1
            i = o.end()
        else:
            depth -= 1
            i = c.end()
            if depth == 0:
                return html[start:i]
    raise ValueError(f"no closing </{tag}> for offset {start}")


# The five alerts' bodies are English boilerplate in the demo document, and a
# card for a Chinese audience should not show five lines of it. The title needs
# no work — the host sheet writes it from `data-text`, and the export keeps
# `aria-label`, which the theme's own fallback reads.
ALERT_BODY = {
    "note": "顺带提一句的信息，扫读的时候也不该漏掉。",
    "tip": "能让事情更顺手的建议 —— 薄荷绿的这一种。",
    "important": "必须知道的关键信息，少了这件事就做不成。",
    "warning": "要紧的提醒，建议现在就停下来看一眼。",
    "caution": "风险提示，动手之前先确认一遍。",
}


def demo_parts(main: str) -> dict:
    alerts = {}
    pos = 0
    while True:
        i = main.find('<div class="md-block md-alert', pos)
        if i < 0:
            break
        block = slice_element(main, i, "div")
        kind = re.search(r"md-alert-(\w+)", block).group(1)
        alerts.setdefault(kind, block)
        pos = i + len(block)

    # The body is the last <p> in the alert; the title is a <div> before it.
    for kind, text in ALERT_BODY.items():
        if kind not in alerts:
            die(f"the demo document has no [!{kind.upper()}] alert — demo.md changed")
        block = alerts[kind]
        i = block.rfind("<p")
        j = block.find("</p>", i)
        if i < 0 or j < 0:
            die(f"the {kind} alert has no body paragraph to rewrite")
        alerts[kind] = block[:i] + f'<p class="md-block md-p" dir="ltr">{text}</p>' + block[j + 4:]

    fences = {}
    pos = 0
    while True:
        i = main.find('<pre class="md-block md-fences', pos)
        if i < 0:
            break
        block = slice_element(main, i, "pre")
        lang = re.search(r"language-([\w-]+)", block)
        fences.setdefault(lang.group(1) if lang else "", block)
        pos = i + len(block)

    # Each lookup raises on a miss. `find` returning -1 used to be harmless
    # here, but it is not: `rfind("<p>", 0, -1)` then slices the *last*
    # paragraph in the document, so changed markup produced a card that had
    # quietly lost its tags rather than an error.
    def pill_row(needle: str) -> str:
        i = main.find(needle)
        if i < 0:
            die(f"the demo document has no {needle!r} — the tag markup changed, "
                "so demo_parts() needs updating")
        return slice_element(main, main.rfind("<p", 0, i), "p")

    tags = pill_row('href="#tag"') + "\n" + pill_row('href="#tag-1"')

    # The four raw-HTML callouts in the demo document are English too, and they
    # are the whole point of card 06 — so they are rebuilt here with Chinese
    # titles, keeping the class pair (`callout-info` + `data-callout="info"`)
    # that carries the colour through the export.
    callouts = [
        """<div class="callout callout-info" data-callout="info">
  <div class="callout-title">Info</div>
  <div class="callout-content"><p>蓝绿色调，直接来自 Primary 自己的配色。</p></div>
</div>""",
        """<div class="callout callout-question" data-callout="question">
  <div class="callout-title">Question · 标题可以自己写</div>
  <div class="callout-content"><p>Obsidian 里 <code>&gt; [!question]</code> 能做的事，这里都行。</p></div>
</div>""",
        """<div class="callout callout-danger" data-callout="danger">
  <div class="callout-title">Danger</div>
  <div class="callout-content"><p>红色和珊瑚色，留给不该做的事。</p></div>
</div>""",
        """<div class="callout callout-example" data-callout="example">
  <div class="callout-title">Example</div>
  <div class="callout-content"><p>灰粉色的示例块。</p></div>
</div>""",
    ]

    def block_with(needle: str, tag: str) -> str:
        i = main.find(needle)
        if i < 0:
            die(f"the demo document has no {needle!r}")
        start = main.rfind(f"<{tag}", 0, i)
        if start < 0:
            die(f"no opening <{tag}> before {needle!r}")
        return slice_element(main, start, tag)

    # The demo document's checklist, table, quote and bullets are written in
    # English, and a card for a Chinese audience should not show English
    # boilerplate where the point is the *style*. So the markup is rebuilt here
    # with the same class names rather than sliced — the class names are the
    # contract with the theme, and check_classes() holds them against the
    # compiled sheet.
    tasks = """<ul class="md-block md-list md-list-task md-list-tight" dir="ltr">
  <li class="md-block md-list-item md-task-list-item" dir="ltr"><input type="checkbox" class="md-task-list-control" checked="checked"><p class="md-block md-p" dir="ltr">配色照搬 Primary 原版</p></li>
  <li class="md-block md-list-item md-task-list-item" dir="ltr"><input type="checkbox" class="md-task-list-control" checked="checked"><p class="md-block md-p" dir="ltr">四款字体已经打包进主题</p></li>
  <li class="md-block md-list-item md-task-list-item" dir="ltr"><input type="checkbox" class="md-task-list-control"><p class="md-block md-p" dir="ltr">给深色模式再补一组截图</p></li>
</ul>"""

    table = """<div class="md-block md-table" dir="ltr"><div class="md-table-scroll"><table class="md-table-grid"><tbody>
    <tr><th>元素</th><th>浅色</th><th>深色</th><th>说明</th></tr>
    <tr><td><code class="md-code"><span class="md-code-content">加粗</span></code></td><td>陶土红</td><td>珊瑚红</td><td>重点</td></tr>
    <tr><td><code class="md-code"><span class="md-code-content">斜体</span></code></td><td>石板蓝</td><td>天蓝</td><td>旁注</td></tr>
    <tr><td><code class="md-code"><span class="md-code-content">链接</span></code></td><td>暖红</td><td>暖红</td><td>指向</td></tr>
    <tr><td><code class="md-code"><span class="md-code-content">高亮</span></code></td><td>三种底色</td><td>三种底色</td><td>荧光笔</td></tr>
  </tbody></table></div></div>"""

    quote = """<blockquote class="md-block md-blockquote" dir="ltr"><p class="md-block md-p" dir="ltr">引用块左边一条细线，底色比正文浅一档。</p></blockquote>"""

    bullets = """<ul class="md-block md-list md-list-ul md-list-tight" dir="ltr">
  <li class="md-block md-list-item" dir="ltr"><p class="md-block md-p" dir="ltr">第一层是陶土色</p>
    <ul class="md-block md-list md-list-ul md-list-tight" dir="ltr"><li class="md-block md-list-item" dir="ltr"><p class="md-block md-p" dir="ltr">第二层转砖红</p>
      <ul class="md-block md-list md-list-ul md-list-tight" dir="ltr"><li class="md-block md-list-item" dir="ltr"><p class="md-block md-p" dir="ltr">第三层转石板蓝</p></li></ul>
    </li></ul>
  </li>
  <li class="md-block md-list-item" dir="ltr"><p class="md-block md-p" dir="ltr">列表层级越深，颜色越冷</p></li>
</ul>"""

    return {
        "alerts": alerts,
        "fences": fences,
        "tags": tags,
        "callouts": callouts,
        "table": table,
        "tasks": tasks,
        "quote": quote,
        "bullets": bullets,
    }


# ── card chrome ─────────────────────────────────────────────────────────────

PAGE = """<!DOCTYPE html>
<html{attrs}><head><meta charset="utf-8">
<style>{host_css}</style>
<style>{theme_css}</style>
<style>
  html {{ font-size: {base}px; }}

  /* Everything in the chrome is px on purpose: `html` is the zoom, and rem here
     would make the card furniture grow along with the theme. */
  body {{
    margin: 0; width: {w}px; height: {h}px; overflow: hidden;
    background: #EFE7DD;
    font-family: "Inter", "HarmonyOS Sans SC", -apple-system, sans-serif;
    font-size: 16px; font-weight: 450;
    color: hsl(31, 45%, 24%);
    -webkit-font-smoothing: antialiased;
  }}
  .card {{
    width: {w}px; height: {h}px; padding: 62px 64px 54px;
    box-sizing: border-box; display: flex; flex-direction: column;
  }}
  .kicker {{
    font-size: 16px; letter-spacing: .2em; text-transform: uppercase;
    font-weight: 600; color: hsl(31, 23%, 50%);
  }}
  .head {{
    font-size: {head}px; line-height: 1.22; font-weight: 700; letter-spacing: -.012em;
    color: hsl(33, 54%, 17%); margin: 16px 0 0;
  }}
  .head em {{ font-style: normal; color: hsl(4, 56%, 48%); }}
  .sub {{
    font-size: 24px; line-height: 1.62; color: hsl(35, 28%, 40%);
    margin: 16px 0 0; max-width: 880px;
  }}
  .stage {{ flex: 1; display: flex; flex-direction: column; justify-content: center;
            gap: {gap}px; min-height: 0; }}
  .row {{ display: flex; gap: {gap}px; }}
  .row > * {{ min-width: 0; }}

  /* Windows grow to fill the stage, so a card never has a hole in the middle.
     Whatever runs past the bottom is clipped by .win's own overflow — which is
     what a real window shorter than its document does. */
  .stage > .win,
  .stage > .row,
  .stage > .panels,
  .stage > .frames {{ flex: 1; min-height: 0; }}
  .col {{ flex: 1; display: flex; flex-direction: column; min-width: 0; }}
  .col > .win {{ flex: 1; min-height: 0; }}
  .col > .cap {{ flex: none; }}

  /* The window. The exported page's own `.typora-export-content` sets a width
     from --ty-content-width and centres itself; inside a card the column fills
     the window instead, which is what a Typora window narrower than the measure
     does. */
  .win {{
    border-radius: 16px; overflow: hidden; position: relative;
    background: var(--color-bg);
    box-shadow: 0 14px 34px rgba(72, 48, 30, .18), 0 2px 5px rgba(72, 48, 30, .10);
    border: 1px solid rgba(60, 42, 28, .10);
  }}
  .win > main {{
    width: 100%; max-width: none; margin: 0; padding: {pad};
    background-color: var(--color-bg);
  }}
  .cap {{
    font-size: 19px; color: hsl(31, 23%, 50%); margin: 10px 2px 0;
    font-weight: 500; letter-spacing: .02em;
  }}
  .cap b {{ color: hsl(33, 54%, 17%); font-weight: 650; }}
  .foot {{
    font-family: "Maple Mono NF CN", ui-monospace, monospace;
    font-size: 19px; color: hsl(31, 23%, 50%); letter-spacing: .01em;
    border-top: 1px solid rgba(60, 42, 28, .14); padding-top: 20px;
  }}
  .foot b {{ color: hsl(4, 56%, 48%); font-weight: 500; }}

  {css}
</style></head>
<body><div class="card">
{body}
</div></body></html>
"""


def card(name: str, body: str, *, base: int = 26, head: int = 54, gap: int = 20,
         css: str = "", pad: str = "34px 38px 30px") -> dict:
    return {"name": name, "body": body, "base": base, "head": head,
            "gap": gap, "css": css, "pad": pad}


# ── extra chrome for individual cards ───────────────────────────────────────

CSS_FONTS = """
.spec { flex: 1; display: flex; flex-direction: column; justify-content: center;
        background: hsl(35,36%,96%); border: 1px solid rgba(60,42,28,.10);
        border-radius: 12px; padding: 16px 24px 18px; }
.spec .fname { font-size: 20px; font-weight: 650; color: hsl(33,54%,17%); }
.spec .frole { font-size: 16px; color: hsl(31,23%,50%); margin-top: 2px; }
.spec .fsample { font-size: 31px; margin-top: 10px; color: hsl(31,45%,24%); line-height: 1.3; }
"""

CSS_PANELS = """
.panels { display: flex; gap: 20px; }
.panel { flex: 1; border-radius: 16px; overflow: hidden; position: relative;
         display: flex; border: 1px solid rgba(60,42,28,.12);
         box-shadow: 0 12px 28px rgba(72,48,30,.14); }
.panel > main { flex: 1; width: 100%; max-width: none; margin: 0; padding: 30px 32px; }

/* The texture is one pixel every fifty — at 1:1 it is invisible on a phone, so
   the dot of the card is this loupe. It is a true magnification rather than a
   lookalike: the theme draws `radial-gradient(circle, ink 1px, transparent 1px)`
   on a 50 px tile, and doubling every number in that definition is the same
   vector shape twice the size. Nothing is resampled, so the dots stay crisp. */
.loupe { position: absolute; right: 16px; bottom: 16px; width: 300px; height: 200px;
         border-radius: 11px; overflow: hidden; border: 2px solid rgba(60,42,28,.22);
         background-color: var(--color-bg);
         box-shadow: 0 6px 18px rgba(72,48,30,.18); }
.loupe i { position: absolute; left: 0; bottom: 0; font-style: normal; font-size: 15px;
           background: rgba(60,42,28,.62); color: #F6F1EA; padding: 4px 9px;
           border-top-right-radius: 8px; letter-spacing: .04em; }
.loupe.dots { background-image: radial-gradient(circle, var(--theme-paper-dots) 2px, transparent 2px);
              background-size: 100px 100px; }
.loupe.grid { background-image: linear-gradient(to left, var(--theme-paper-grid) 2px, transparent 2px),
                                 linear-gradient(to top,  var(--theme-paper-grid) 2px, transparent 2px);
              background-size: 100px 100px; }
"""

# Shared card furniture. `.facts` is a row of small figures; `.strip` is the
# "how to write it" panel that goes under a window and shows the markdown
# behind what the window renders. Both live outside the document, because they
# are annotation rather than part of the document being shown.
CSS_FACTS = """
.facts { flex: none; display: flex; gap: 14px; }
.fact { flex: 1; background: rgba(60,42,28,.055); border-radius: 12px; padding: 16px 22px; }
.fact b { display: block; font-family: "Maple Mono NF CN", monospace; font-size: 27px;
          color: hsl(4,56%,48%); font-weight: 600; }
.fact span { display: block; font-size: 18px; color: hsl(35,28%,40%); margin-top: 4px;
             line-height: 1.45; }
"""

CSS_STRIP = """
.strip { flex: none; background: hsl(35,36%,96%); border: 1px solid rgba(60,42,28,.10);
         border-radius: 12px; padding: 15px 24px 17px; }
.strip .lb { font-size: 15px; letter-spacing: .18em; text-transform: uppercase;
             font-weight: 600; color: hsl(31,23%,50%); }
.strip pre { margin: 7px 0 0; font-family: "Maple Mono NF CN", ui-monospace, monospace;
             font-size: 20px; line-height: 1.6; color: hsl(31,45%,24%);
             white-space: pre-wrap; }
.strip pre b { color: hsl(4,56%,48%); font-weight: 500; }
"""

CSS_STEPS = """
.steps { display: flex; flex-direction: column; gap: 15px; }
.step { display: flex; gap: 20px; align-items: flex-start;
        background: hsl(35,36%,96%); border: 1px solid rgba(60,42,28,.10);
        border-radius: 14px; padding: 20px 26px; }
.step .n { font-family: "Maple Mono NF CN", monospace; font-size: 26px;
           font-weight: 600; color: hsl(4,56%,48%); line-height: 1.25; min-width: 32px; }
.step .t { font-size: 23px; font-weight: 650; color: hsl(33,54%,17%); }
.step .d { font-size: 19px; color: hsl(35,28%,40%); margin-top: 6px; line-height: 1.55; }
.step code { font-family: "Maple Mono NF CN", ui-monospace, monospace; font-size: .88em;
             background: rgba(60,42,28,.07); padding: 2px 7px; border-radius: 5px; }
.themes { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 12px; }
.themes span { font-size: 18px; padding: 7px 14px; border-radius: 999px;
               background: rgba(60,42,28,.07); color: hsl(33,54%,17%); font-weight: 550; }
.themes span.on { background: hsl(4,56%,48%); color: #FBF8F5; }
"""

CSS_TOML = """
.toml { flex: 1; display: flex; flex-direction: column; justify-content: center;
        background: hsl(35,36%,96%); border: 1px solid rgba(60,42,28,.10);
        border-radius: 14px; padding: 22px 28px; min-height: 0; }
.toml pre { margin: 0; font-family: "Maple Mono NF CN", ui-monospace, monospace;
            font-size: 20px; line-height: 1.72; color: hsl(31,45%,24%);
            white-space: pre; overflow: hidden; }
.toml .k { color: hsl(4,56%,48%); font-weight: 500; }
.toml .c { color: hsl(31,23%,50%); }
.toml .v { color: hsl(200,64%,37%); }
"""

# The two paper textures, scoped to a class. The variant only sets two custom
# properties, so re-declaring them on a subtree is exactly the variant — the
# same mechanism the dark palette uses above.
PAPER_DOTS = """
.pat-dots { --theme-paper-dots: color-mix(in srgb, var(--color-text) 15%, transparent); }
"""
PAPER_GRID = """
.pat-grid { --theme-paper-grid: color-mix(in srgb, var(--color-text) 6%, transparent); }
"""

# Every hook the cards lean on *that the theme itself draws*. A renamed class
# would not error — it would just render as bare markup and look like a theme
# that forgot how to draw a table. So the sheet is asked directly instead of
# trusting the cards to look right.
#
# Deliberately absent: `md-hl` (the host's code-fence spans; the host sheet
# colours them from --shiki-*) and `md-table-grid` (a class the exporter puts
# on the <table>; the host styles it through `table`). Both exist in a card
# because the host sheet is inlined too, so checking them against the *theme*
# would be asking the wrong file.
CARD_CLASSES = [
    "md-alert", "md-alert-title", "md-alert-text-container",
    "md-fences", "md-task-list-item", "md-task-list-control",
    "callout", "callout-title", "callout-content", "callout-info",
]


def build_cards(ex: Export, parts: dict) -> list[dict]:
    a, f = parts["alerts"], parts["fences"]

    # The demo's own pills are English placeholders; the href suffix carries the
    # tint and the label is free, so swap in labels a Chinese note-taker would
    # use. One pass with a counter: a loop of count=1 subs re-matches the pill it
    # has just written, so the first pill would collect every label in turn and
    # the rest would stay English.
    #
    # The href suffix is what picks the tint — the theme styles
    # `a[href="#tag"]` through `a[href="#tag-3"]`. Card 06 also prints this
    # syntax, so both come from the one table below rather than being typed
    # twice.
    tag_rows = (
        (("读书笔记", "tag"), ("周报", "tag"), ("灵感", "tag")),
        (("灵光一闪", "tag-1"), ("待办", "tag-2"), ("参考资料", "tag-3")),
    )
    tag_src = "\n".join("   ".join(f"[<b>#{t}</b>](#{h})" for t, h in row)
                        for row in tag_rows)
    labels = iter(t for row in tag_rows for t, _ in row)
    tags = re.sub(
        r'(<a class="md-link" href="#tag[^"]*"><span class="md-plain">)#[^<]*(</span></a>)',
        lambda m: (f"{m.group(1)}#{nxt}{m.group(2)}" if (nxt := next(labels, None))
                   else m.group(0)),
        parts["tags"])
    if "#读书笔记" not in tags:
        die("the pill relabel did not apply — the anchor markup changed, so the "
            "substitution in build_cards() needs updating")

    snippet = f"""<h3 class="md-block md-heading md-h3" dir="ltr">本周笔记</h3>
<p class="md-block md-p" dir="ltr">底色是一张暖纸，正文近黑褐，<strong class="md-strong">加粗是砖红</strong>，<em class="md-em">斜体是靛蓝</em>。</p>
{a['note']}"""

    # Card 02 shows the same document twice, so it gets a fuller one — two
    # windows two-thirds empty read as a rendering fault rather than as a page.
    snippet_long = f"""<h3 class="md-block md-heading md-h3" dir="ltr">本周笔记</h3>
<p class="md-block md-p" dir="ltr">底色是一张暖纸，正文近黑褐，<strong class="md-strong">加粗是砖红</strong>，<em class="md-em">斜体是靛蓝</em>。</p>
<p class="md-block md-p" dir="ltr">深色版不是把浅色反过来：底色换成暖褐，强调色换成更亮的珊瑚红，对比度重新算过。</p>
{a['note']}
{parts['tasks']}"""

    callout_src = "\n".join(
        f'&lt;<b>div</b> class="callout <b>callout-{k}</b>"&gt;'
        for k in ("info", "question", "danger", "example"))

    return [
        card("01-cover", f"""
<div class="kicker">Typora 2 主题 · 免费开源</div>
<h1 class="head">把 Obsidian 的<br><em>Primary</em> 搬进了 Typora 2</h1>
<p class="sub">暖纸底色 · 赤陶强调色 · 四款字体全部自带。<br>换一台没装这些字体的电脑打开，排版也不变。</p>
<div class="stage"><div class="win"><main class="typora-export-content ty-document">
  <h3 class="md-block md-heading md-h3" dir="ltr">本周笔记</h3>
  <p class="md-block md-p" dir="ltr">底色是一张暖纸，正文近黑褐，<strong class="md-strong">加粗是砖红</strong>，<em class="md-em">斜体是靛蓝</em>，配色全部照搬 Primary 原版。</p>
  {a['note']}
  {f['javascript']}
  {tags}
  {parts['tasks']}
</main></div></div>
<div class="foot">主题文件夹 <b>primary/</b> · 一个 theme.toml 加一份 CSS</div>
""", base=26, head=58),

        card("02-light-dark", f"""
<div class="kicker">浅色 / 深色</div>
<h1 class="head">两套配色，不是把浅色反过来</h1>
<p class="sub">深色版的底色、正文和强调色都单独配过：暖褐底配珊瑚红，看久了眼睛不累。</p>
<div class="stage"><div class="row">
  <div class="col">
    <div class="win"><main class="typora-export-content ty-document">{snippet_long}</main></div>
    <div class="cap"><b>Primary</b> 浅色</div>
  </div>
  <div class="col">
    <div class="win"><main class="typora-export-content ty-document dark">{snippet_long}</main></div>
    <div class="cap"><b>Primary</b> 深色</div>
  </div>
</div></div>
""", base=23, head=46, css=ex.dark_scoped()),

        card("03-toml", """
<div class="kicker">主题格式</div>
<h1 class="head">颜色和字号写在配置里，不在 CSS 里</h1>
<p class="sub">Typora 2 读得懂 theme.toml：它拿这些数去排长文档，导出 Word 和 PDF 时也用同一套。</p>
<div class="stage">
  <div class="toml"><pre><span class="c"># 字体、行宽、整套色阶</span>
<span class="k">[vars]</span>
<span class="k">content-width</span> = <span class="v">"49rem"</span>
<span class="k">font-weight</span>   = <span class="v">450</span>
<span class="k">line-height</span>   = <span class="v">1.6</span>

<span class="c"># 标题字号阶梯、引用、代码块、表格</span>
<span class="k">[elements.h1]</span>
<span class="k">size</span> = <span class="v">"1.9em"</span>
<span class="k">[elements.strong]</span>
<span class="k">color</span> = <span class="v">"$accent"</span>

<span class="c"># 四款字体，随主题打包，不联网</span>
<span class="k">[[fonts]]</span>
<span class="k">family</span> = <span class="v">"Inter"</span>
<span class="k">src</span>    = <span class="v">"fonts/InterVar.woff2"</span></pre></div>
  <div class="facts">
    <div class="fact"><b>1 个</b><span>主题文件夹，装进去就能用</span></div>
    <div class="fact"><b>0 行</b><span>CSS 里没有字号和色值</span></div>
  </div>
</div>
""", head=46, css=CSS_TOML + CSS_FACTS),

        card("04-fonts", """
<div class="kicker">字体</div>
<h1 class="head">四款字体都打包在主题里</h1>
<p class="sub">主题自带 woff2 字体文件，你电脑里没装，打开也是这个效果 —— 不用再折腾字体。</p>
<div class="stage">
  <div class="spec">
    <div class="fname">Inter</div>
    <div class="frole">拉丁字母、数字与标点</div>
    <div class="fsample" style="font-family:Inter">Primary Theme · 2026 · v2.0.0</div>
  </div>
  <div class="spec">
    <div class="fname">HarmonyOS Sans SC</div>
    <div class="frole">中文正文</div>
    <div class="fsample">中文由它渲染，笔画干净，长文读着不累</div>
  </div>
  <div class="spec">
    <div class="fname">Maple Mono NF CN</div>
    <div class="frole">等宽 —— 代码块里的中文也占两格，中英混排不跳列</div>
    <div class="fsample" style="font-family:'Maple Mono NF CN'">theme.name  主题名称</div>
  </div>
  <div class="spec">
    <div class="fname">Cascadia Code</div>
    <div class="frole">等宽回退</div>
    <div class="fsample" style="font-family:'Cascadia Code'">const theme = "primary";</div>
  </div>
</div>
""", head=48, css=CSS_FONTS),

        card("05-callouts", f"""
<div class="kicker">提示框 Callout</div>
<h1 class="head">五种提示框，各有各的颜色</h1>
<p class="sub">Typora 原生的五种告示块，配色换成了 Primary 的：注意 / 提示 / 重要 / 警告 / 小心。</p>
<div class="stage">
  <div class="win"><main class="typora-export-content ty-document">
    {a['note']}{a['tip']}{a['important']}{a['warning']}{a['caution']}
  </main></div>
  <div class="strip">
    <div class="lb">写法</div>
    <pre>&gt; <b>[!NOTE]</b>
&gt; {ALERT_BODY['note']}</pre>
  </div>
</div>
""", base=22, head=48, css=CSS_STRIP),

        card("06-obsidian-callouts", f"""
<div class="kicker">Obsidian 全套</div>
<h1 class="head">十三种 callout 也能用</h1>
<p class="sub">Typora 只认五种，其余的用裸 HTML 块写。类型同时写成 class 和 data-callout，颜色就能一直带到导出。</p>
<div class="stage">
  <div class="win"><main class="typora-export-content ty-document">
    {''.join(parts['callouts'][:4])}
  </main></div>
  <div class="strip">
    <div class="lb">写法 · 类型写两遍</div>
    <pre>{callout_src}</pre>
  </div>
  <div class="facts">
    <div class="fact"><b>13 色</b><span>Primary 自己的 callout 色板</span></div>
    <div class="fact"><b>class</b><span>导出时 data-* 会被清掉，class 不会</span></div>
  </div>
</div>
""", base=22, head=46,
             # The window here is shorter than the card, so it is sized to its
             # document instead of stretching — a short window with margin under
             # it reads as a page; a tall one with a hole reads as a bug.
             css=CSS_STRIP + CSS_FACTS + ".stage > .win { flex: none; }\n"),

        card("07-code", f"""
<div class="kicker">代码与表格</div>
<h1 class="head">代码块里的中文也对齐</h1>
<p class="sub">等宽字体里的中文占两格，中英文混排时纵向严格对齐，注释也不会歪。</p>
<div class="stage"><div class="win"><main class="typora-export-content ty-document">
  {f['text']}
  {f['javascript']}
  {parts['table']}
</main></div></div>
""", base=25, head=48),

        card("08-tags", f"""
<div class="kicker">标签 / 清单 / 引用</div>
<h1 class="head">标签是彩色小胶囊</h1>
<p class="sub">用 Markdown 的链接语法就能写出来，颜色有四种，随便挑。</p>
<div class="stage">
  <div class="win"><main class="typora-export-content ty-document">
    {tags}
    {parts['bullets']}
    {parts['tasks']}
    {parts['quote']}
  </main></div>
  <div class="strip">
    <div class="lb">写法 · 后缀决定颜色</div>
    <pre>{tag_src}</pre>
  </div>
  <div class="facts">
    <div class="fact"><b>4 色</b><span>默认一种，加 -1 / -2 / -3 再换三种</span></div>
    <div class="fact"><b>3 层</b><span>列表层级越深，颜色越冷</span></div>
  </div>
</div>
""", base=23, head=48,
             css=CSS_STRIP + CSS_FACTS + ".stage > .win { flex: none; }\n"),

        card("09-paper", """
<div class="kicker">纸张纹理</div>
<h1 class="head">还能换成点阵纸或格线纸</h1>
<p class="sub">纹理做成了主题里的一个选项：设置 → 视图 → Paper。选一下就换，不用改文件。</p>
<div class="stage"><div class="panels">
  <div class="panel pat-dots"><main class="typora-export-content ty-document">
    <h4 class="md-block md-heading md-h4" dir="ltr">点阵纸</h4>
    <p class="md-block md-p" dir="ltr">每 50 像素一个点，墨色很浅，</p><p class="md-block md-p" dir="ltr">只是让空白不那么空。</p>
  </main>
    <div class="loupe dots"><i>放大 2 倍 · 墨色 15%</i></div>
  </div>
  <div class="panel pat-grid"><main class="typora-export-content ty-document">
    <h4 class="md-block md-heading md-h4" dir="ltr">格线纸</h4>
    <p class="md-block md-p" dir="ltr">每 50 像素一条细线，</p><p class="md-block md-p" dir="ltr">两个方向都有，像方格本。</p>
  </main>
    <div class="loupe grid"><i>放大 2 倍 · 墨色 6%</i></div>
  </div>
</div></div>
<div class="foot">设置 → 视图 → <b>Paper</b>：Plain / Dots / Grid</div>
""", base=22, head=48, css=CSS_PANELS + PAPER_DOTS + PAPER_GRID),

        card("10-install", """
<div class="kicker">怎么装</div>
<h1 class="head">三步装上，两分钟</h1>
<div class="stage"><div class="steps">
  <div class="step"><div class="n">1</div><div>
    <div class="t">打开主题文件夹</div>
    <div class="d">设置 → 视图 → 打开文件夹，Typora 会打开它的 Themes 目录。</div>
  </div></div>
  <div class="step"><div class="n">2</div><div>
    <div class="t">把 primary 文件夹拷进去</div>
    <div class="d">整个文件夹一起放进去，得到 <code>Themes/primary/theme.toml</code>。
      字体、配色、语法高亮都在里面，不用另外装。</div>
  </div></div>
  <div class="step"><div class="n">3</div><div>
    <div class="t">选主题</div>
    <div class="d">回到设置 → 视图，浅色主题和深色主题都选 Primary —— 它自带两套配色。</div>
    <div class="themes">
      <span class="on">Primary</span><span>Paper · Plain</span><span>Paper · Dots</span><span>Paper · Grid</span>
    </div>
  </div></div>
</div></div>
<div class="foot">需要 <b>Typora 2</b>；Typora 1 用的是另一套纯 CSS 主题</div>
""", head=54, css=CSS_STEPS),
    ]


CAPTION = """# 小红书素材 · Primary for Typora 2

十张图放 `dist/xhs/`，按 `01-cover.png` → `10-install.png` 的顺序发。下面是配文。

## 发布顺序

| 图 | 讲什么 |
| --- | --- |
| 01-cover.png | 封面：把 Obsidian 的 Primary 搬进 Typora 2 |
| 02-light-dark.png | 浅色 / 深色两套配色 |
| 03-toml.png | 颜色和字号写在 theme.toml 里 |
| 04-fonts.png | 四款自带字体 |
| 05-callouts.png | 五种原生提示框 |
| 06-obsidian-callouts.png | Obsidian 全套十三色 |
| 07-code.png | 代码块与表格 |
| 08-tags.png | 标签、清单、引用 |
| 09-paper.png | 点阵纸 / 格线纸 |
| 10-install.png | 三步安装 |

## 标题（挑一条，都在 20 字以内）

1. 暖纸感 Typora 2 主题，字体全自带
2. Typora 2 也能用上 Primary
3. 把 Primary 搬进 Typora 2

## 正文

一直很喜欢 Obsidian 里的 Primary 主题：暖纸底色、赤陶色强调，写技术笔记特别顺眼。
可惜它只有 Obsidian 版，切回 Typora 就没了。所以我把它整套移植过来了。

Typora 2 换了主题格式，不是把旧的 CSS 改一改就行，所以这次是按新格式重写了一遍：

1. 配色 —— 照搬 Primary 原版，浅色深色各一套。深色不是把浅色反过来，是单独配的。
2. 字体 —— 四款全部打包进主题：Inter 管英文，HarmonyOS Sans SC 管中文，
   Maple Mono NF CN 管等宽，Cascadia Code 做回退。
   换一台没装这些字体的电脑打开，排版也完全一样。
3. 提示框 —— Typora 原生的五种 callout 都套上了 Primary 的配色，写一行就变色。
4. Obsidian 全套 —— 剩下八种用裸 HTML 块写，十三色都在，标题也能自己定。
5. 标签 —— 用 Markdown 的链接语法就能写出彩色小胶囊，后缀决定颜色，一共四种。
6. 纸张纹理 —— 点阵纸和格线纸做成了主题里的一个选项，设置里选一下就行，不用改文件。

安装就三步：

一、设置 → 视图 → 打开文件夹，Typora 会打开它的 Themes 目录
二、把整个 primary 文件夹拷进去，得到 Themes/primary/theme.toml
　　字体、配色、语法高亮都在里面，不用另外装
三、回到设置 → 视图，浅色主题和深色主题都选 Primary

开源免费，GPL-3.0 许可。下载地址我放在评论区置顶。

## 话题标签

#Typora #Obsidian #Markdown #笔记软件 #编辑器 #主题分享 #字体分享
#效率工具 #写作 #程序员 #开源软件 #桌面美化

## 几点提醒

- 文案里一个 emoji 都没放，是刻意留白的。要加的话，标题末尾和六个特性行首各放一个就够。
- 小红书正文里的井号会被识别成话题，所以正文里不要出现井号，已经避开了。
- 外链不能点，下载地址放第一条评论并置顶。
- 图是按 1080×1440（3:4）出的，直接上传就是竖版满屏，不用再裁。
- `_contact.png` 是十张图的缩略总览，给自己看的，不用发。
"""


# ── rendering ──────────────────────────────────────────────────────────────

def find_chrome() -> str:
    for path in CHROME_CANDIDATES:
        if Path(path).is_file():
            return path
    found = shutil.which("chrome") or shutil.which("msedge")
    if found:
        return found
    sys.exit("error: no Chrome or Edge found; edit CHROME_CANDIDATES")


def shoot(chrome: str, page: Path, out: Path) -> None:
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--force-device-scale-factor={SCALE}",
            "--virtual-time-budget=9000",  # the woff2 files have to land first
            f"--window-size={CARD_W},{CARD_H}",
            f"--screenshot={out.resolve()}",
            page.resolve().as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def check_classes(ex: Export) -> int:
    """Ask the compiled sheet whether it still styles every hook the cards use."""
    css = ex.theme_css
    missing = [c for c in CARD_CLASSES if f".{c}" not in css]
    for c in missing:
        print(f"  ! .{c} is not in the compiled theme — a card would render it bare")
    if missing:
        return 1
    print(f"ok   all {len(CARD_CLASSES)} classes the cards use are styled by the theme")
    return 0


def contact_sheet() -> int:
    """The cards on one page — for judging the set as a whole, not for posting."""
    from PIL import Image

    cards = sorted(p for p in OUT.glob("*.png") if p.name[0].isdigit())
    if not cards:
        sys.exit("error: no cards yet — run without --contact first")
    cw, ch, gap, pad, cols = 700, 933, 14, 14, 5
    rows = (len(cards) + cols - 1) // cols
    sheet = Image.new("RGB", (pad * 2 + cols * cw + (cols - 1) * gap,
                              pad * 2 + rows * ch + (rows - 1) * gap), (235, 232, 228))
    for i, p in enumerate(cards):
        sheet.paste(Image.open(p).convert("RGB").resize((cw, ch), Image.LANCZOS),
                    (pad + (i % cols) * (cw + gap), pad + (i // cols) * (ch + gap)))
    out = OUT / "_contact.png"
    sheet.save(out, optimize=True)
    print(f"wrote {out.relative_to(ROOT)}  {sheet.size[0]}×{sheet.size[1]}  "
          f"({len(cards)} cards)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--exported", default=str(DEFAULT_EXPORT_DIR),
                    help="directory written by dev/export-demo.ps1")
    ap.add_argument("--chrome", help="path to chrome.exe / msedge.exe")
    ap.add_argument("--only", help="render one card, e.g. --only 3")
    ap.add_argument("--contact", action="store_true",
                    help="rebuild the overview from the cards already rendered")
    args = ap.parse_args()

    if args.contact:
        return contact_sheet()

    ex = Export(Path(args.exported) / "export.html")
    if check_classes(ex):
        return 1

    chrome = args.chrome or find_chrome()
    OUT.mkdir(parents=True, exist_ok=True)

    parts = demo_parts(ex.main)
    cards = build_cards(ex, parts)
    if args.only:
        want = args.only.zfill(2)
        cards = [c for c in cards if c["name"].startswith(want)]
        if not cards:
            sys.exit(f"error: no card named {want}-…")

    want_size = (CARD_W * SCALE, CARD_H * SCALE)
    print(f"{len(cards)} card(s) at {CARD_W}×{CARD_H} ×{SCALE} → "
          f"{want_size[0]}×{want_size[1]}")

    from PIL import Image

    bad = 0
    for c in cards:
        page = OUT / f"_{c['name']}.html"
        page.write_text(
            PAGE.format(
                attrs=ex.html_attrs, host_css=ex.host_css,
                theme_css=ex.palette("light"),
                base=c["base"], w=CARD_W, h=CARD_H, head=c["head"],
                gap=c["gap"], css=c["css"], body=c["body"], pad=c["pad"],
            ),
            encoding="utf-8", newline="\n",
        )
        png = OUT / f"{c['name']}.png"
        shoot(chrome, page, png)
        im = Image.open(png)
        ok = im.size == want_size
        bad += not ok
        print(f"  {png.name:26} {im.size[0]}×{im.size[1]}  "
              f"{png.stat().st_size/1024:.0f} KiB{'   <-- WRONG SIZE' if not ok else ''}")

    if bad:
        return 1

    if not args.only:
        (OUT / "caption.md").write_text(CAPTION, encoding="utf-8", newline="\n")
        print(f"\nwrote {OUT.relative_to(ROOT)}/caption.md")
    print(f"wrote {len(cards)} card(s) into {OUT.relative_to(ROOT)}/")
    if not args.only:
        contact_sheet()
    return 0


if __name__ == "__main__":
    sys.exit(main())
