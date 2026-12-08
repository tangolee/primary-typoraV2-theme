"""Render the README images for the Typora 2 theme.

The images are *rendered*, never screenshotted from a window: a window capture
picks up whatever is in front of it, the taskbar, and whatever scroll position
the document happened to be left at. Instead this script

  1. takes a page exported by Typora's own headless exporter (see
     dev/export-demo.ps1), so it carries the *compiled* theme — every
     --theme-* / --color-* token Typora derived from theme.toml, plus the real
     DOM and its class names;
  2. makes two corrections to that page (see PATCHES below);
  3. renders it with headless Chrome at 2x and crops the regions we want.

PATCHES, and why they are legitimate
------------------------------------
`ty-document`  theme.css scopes every one of its rules to `.ty-document`, and
               the exported page's <main> does not carry that class — so the
               theme's decoration is dead in a plain export. Adding the class
               to the ancestor is exactly what the editor does.

`raw source`   Typora's editor stylesheet hides the source of a raw HTML block
               (`.md-html-block-inner { display: none }`); the exported page
               ships no such rule, so each raw block prints its escaped source
               underneath the rendered result. The images apply the editor's
               own rule.

Both are applied to the exported page only. Nothing in primary/ changes.

Usage
-----
    pwsh -File dev/export-demo.ps1 -Variants plain,dots,grid
    python dev/make-screenshots.py --exported "$env:LOCALAPPDATA\\Temp\\primary-v2-export"

The export is a separate step on purpose: launched as a child of this process,
Typora 2 inherits its restricted token, and the file it writes comes back with
an ACL that grants the current user nothing — it cannot be read back, not even
to read its own security descriptor.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DEFAULT_EXPORT_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp" / "primary-v2-export"

# Rendered at 2x so the text stays crisp in the README at any zoom.
VIEW_W = 1400
SCALE = 2

# The measurement pass reports these anchors; the crops are derived from them,
# so editing the demo document moves the crops instead of silently cutting text.
MEASURE_JS = """
window.addEventListener('load', function () {
  function rect(el) {
    var r = el.getBoundingClientRect();
    return { top: Math.round(r.top + window.scrollY), bottom: Math.round(r.bottom + window.scrollY) };
  }
  function byText(text) {
    var sel = 'h1,h2,h3,h4,h5,h6,.md-h1,.md-h2,.md-h3,.md-h4,.md-h5,.md-h6';
    var all = Array.prototype.slice.call(document.querySelectorAll(sel));
    for (var i = 0; i < all.length; i++) {
      if (all[i].textContent.trim() === text) return all[i];
    }
    return null;
  }
  var out = { doc: { h: document.documentElement.scrollHeight, w: document.documentElement.scrollWidth } };
  var want = {
    meta: document.querySelector('.md-meta-block'),
    toc: document.querySelector('.md-toc'),
    welcome: byText('Welcome to Primary'),
    inline: byText('Inline elements'),
    headings: byText('Headings'),
    h6: byText('Heading 6'),
    lists: byText('Lists'),
    callouts: byText('Callouts'),
    tags: byText('Tags'),
    cjk: byText('中文排版'),
    code: byText('Code')
  };
  Object.keys(want).forEach(function (k) { if (want[k]) out[k] = rect(want[k]); });
  document.documentElement.setAttribute('data-anchors', JSON.stringify(out));
});
"""

HIDE_RAW_SOURCE = ".md-html-block-inner{display:none}"

# The exported page scopes its two palettes to the OS colour scheme, not to the
# data-appearance attribute:
#
#     @media (prefers-color-scheme: light) { :root:where([data-ty-theme=…]) { --theme-bg: … } }
#     @media (prefers-color-scheme: dark)  { :root:where([data-ty-theme=…]) { --theme-bg: … } }
#
# So flipping the attribute changes the code-fence colours and nothing else.
# To render a palette on demand, the wanted query is made unconditional and the
# other one is made unreachable.
LIGHT_QUERY = "@media (prefers-color-scheme: light)"
DARK_QUERY = "@media (prefers-color-scheme: dark)"

# What the pipeline depends on; a page missing any of these is not the demo
# document, and rendering it would quietly produce the wrong picture.
REQUIRED = (
    b'<main class="typora-export-content">',
    "Primary 主题移植演示".encode("utf-8"),
)


def log(msg: str) -> None:
    print(msg, flush=True)


def die(msg: str) -> None:
    print(f"FAIL {msg}", file=sys.stderr)
    sys.exit(1)


def make_work_dir(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit)
        path.mkdir(parents=True, exist_ok=True)
        return path
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp"
    if not base.is_dir():
        base = Path(tempfile.gettempdir())
    return Path(tempfile.mkdtemp(prefix="primary-v2-shots-", dir=base))


def check_export(path: Path) -> None:
    if not path.is_file():
        die(f"no exported page at {path} — run dev/export-demo.ps1 first")
    head = path.read_bytes()
    for needle in REQUIRED:
        if needle not in head:
            die(f"{path.name} is missing {needle!r} — this is not the demo document")


def patch_export(src: Path, dst: Path, appearance: str) -> None:
    """Apply the two corrections described in the module docstring, and pin the
    palette to the requested appearance."""
    html = src.read_text(encoding="utf-8")

    before = html
    html = html.replace(
        '<main class="typora-export-content">',
        '<main class="typora-export-content ty-document">',
        1,
    )
    if html == before:
        die('export has no <main class="typora-export-content"> to patch')

    # The attribute still matters: the code-fence colours key off it.
    html = html.replace('data-appearance="light"', f'data-appearance="{appearance}"', 1)

    wanted, unwanted = (DARK_QUERY, LIGHT_QUERY) if appearance == "dark" else (LIGHT_QUERY, DARK_QUERY)
    if wanted not in html or unwanted not in html:
        die(f"export has no {wanted!r} / {unwanted!r} pair to switch on")
    html = html.replace(wanted, "@media all").replace(unwanted, "@media not all")

    html = html.replace("</head>", f"<style>{HIDE_RAW_SOURCE}</style></head>", 1)

    dst.write_text(html, encoding="utf-8")


def chrome(chrome_exe: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [chrome_exe, "--headless=new", "--disable-gpu", "--no-sandbox", *args],
        capture_output=True,
        text=True,
    )


def measure(chrome_exe: str, page: Path) -> dict:
    probe = page.with_name(page.stem + "-measure.html")
    probe.write_text(
        page.read_text(encoding="utf-8").replace("</body>", f"<script>{MEASURE_JS}</script></body>", 1),
        encoding="utf-8",
    )
    proc = chrome(chrome_exe, [
        "--hide-scrollbars",
        f"--window-size={VIEW_W},1200",
        "--virtual-time-budget=8000",
        "--dump-dom",
        probe.as_uri(),
    ])
    m = re.search(r'data-anchors="([^"]*)"', proc.stdout)
    if not m:
        die(f"could not measure {page.name}: {proc.stderr.strip()[:400]}")
    return json.loads(html_mod.unescape(m.group(1)))


def render_full(chrome_exe: str, page: Path, png: Path, height: int) -> None:
    proc = chrome(chrome_exe, [
        "--hide-scrollbars",
        f"--force-device-scale-factor={SCALE}",
        f"--window-size={VIEW_W},{height}",
        "--virtual-time-budget=10000",
        f"--screenshot={png}",
        page.as_uri(),
    ])
    if not png.is_file():
        die(f"render failed for {page.name}: {proc.stderr.strip()[:400]}")


def crop(src: Path, dst: Path, top: int, bottom: int) -> tuple[int, int]:
    from PIL import Image

    im = Image.open(src)
    if im.size[0] != VIEW_W * SCALE:
        die(f"{src.name} is {im.size[0]}px wide, expected {VIEW_W * SCALE}")
    bottom = min(bottom, im.size[1] // SCALE)
    out = im.crop((0, top * SCALE, im.size[0], bottom * SCALE))
    out.save(dst)
    return out.size


def assert_appearance(png: Path, appearance: str) -> None:
    """Guard against a render that silently came out in the wrong palette.

    Both palettes live in the same page, so a page that failed to switch still
    produces a perfectly good image — just the wrong one. Sample the page
    background in a corner and check which side of the ramp it landed on.
    """
    from PIL import Image

    r, g, b = Image.open(png).convert("RGB").getpixel((8, 8))
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if appearance == "dark" and luma > 90:
        die(f"{png.name} came out light (bg {r},{g},{b}) — the dark palette did not apply")
    if appearance == "light" and luma < 160:
        die(f"{png.name} came out dark (bg {r},{g},{b}) — the light palette did not apply")


def shoot(chrome_exe: str, exported: Path, work: Path, name: str, appearance: str) -> tuple[dict, Path]:
    page = work / f"{name}.html"
    patch_export(exported, page, appearance)
    anchors = measure(chrome_exe, page)
    full = work / f"{name}.png"
    render_full(chrome_exe, page, full, anchors["doc"]["h"] + 40)
    assert_appearance(full, appearance)
    return anchors, full


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--exported", default=str(DEFAULT_EXPORT_DIR),
                    help="directory written by dev/export-demo.ps1")
    ap.add_argument("--chrome", default=os.environ.get("CHROME", DEFAULT_CHROME))
    ap.add_argument("--work", help="staging directory (default: a fresh one under %LOCALAPPDATA%\\Temp)")
    args = ap.parse_args()

    if not Path(args.chrome).is_file():
        die(f"Chrome not found at {args.chrome}")

    exported_dir = Path(args.exported)
    plain = exported_dir / "export.html"
    check_export(plain)

    work = make_work_dir(args.work)
    log(f"work dir  {work}")

    try:
        for appearance in ("light", "dark"):
            a, full = shoot(args.chrome, plain, work, appearance, appearance)
            log(f"measured  {appearance}: {a['doc']['h']}px tall")

            # Hero: front matter, table of contents, the intro, the inline
            # element set and all six heading levels.
            size = crop(full, DOCS / f"screenshot-typora2-{appearance}.png",
                        0, a["h6"]["bottom"] + 28)
            log(f"wrote     screenshot-typora2-{appearance}.png  {size[0]}x{size[1]}")

            # Body: the five native alerts, the Obsidian callout cards and the
            # pill tags — the part the theme's own CSS draws.
            size = crop(full, DOCS / f"screenshot-typora2-{appearance}-text.png",
                        a["callouts"]["top"] - 18, a["cjk"]["top"] - 18)
            log(f"wrote     screenshot-typora2-{appearance}-text.png  {size[0]}x{size[1]}")

        for variant in ("dots", "grid"):
            variant_export = exported_dir / f"export-{variant}.html"
            if not variant_export.is_file():
                continue
            check_export(variant_export)
            a, full = shoot(args.chrome, variant_export, work, f"paper-{variant}", "light")
            # Stop just above the next heading so the inline-element paragraph
            # is whole — the texture is easiest to judge over running text.
            size = crop(full, DOCS / f"screenshot-typora2-paper-{variant}.png",
                        0, a["headings"]["top"] - 18)
            log(f"wrote     screenshot-typora2-paper-{variant}.png  {size[0]}x{size[1]}")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
