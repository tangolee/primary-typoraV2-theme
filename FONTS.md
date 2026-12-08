# Fonts — what the theme uses and how it stays portable

The theme uses **four families**, and all four ship inside `primary/fonts/` as
`woff2`, declared to Typora 2 through `[[fonts]]` in `primary/theme.toml`.
Typora 2 does not load fonts from the network, so bundling is the only way a
document can look the same on a machine that has none of them installed.

| Role | Family | Files | Faces | Size | Licence |
| --- | --- | --- | --- | --- | --- |
| Latin body & UI | **Inter** (variable) | `InterVar.woff2`, `InterVar-Italic.woff2` | roman + italic, 100–900 | 0.69 MiB | SIL OFL 1.1 |
| Chinese (CJK) | **HarmonyOS Sans SC** | `HarmonyOS-Sans-SC-Regular.woff2`, `-Bold.woff2` | 400 + 700 | 8.28 MiB | Huawei font terms — see §5 |
| Code | **Maple Mono NF CN** | `MapleMono-NF-CN-{Regular,Bold,Italic}.woff2` | 400 + 700 + italic | 18.47 MiB | SIL OFL 1.1 |
| Code fallback | Cascadia Code (variable) | `CascadiaCode.woff2` | 200–700 | 0.19 MiB | SIL OFL 1.1 |

Total: **27.6 MiB**, in eight files, inside the theme folder.

---

## 1. How a face gets chosen

Each face is one `[[fonts]]` entry, and the entry carries the weight and style it
answers to:

```toml
[[fonts]]
family = "HarmonyOS Sans SC"
src = "fonts/HarmonyOS-Sans-SC-Regular.woff2"
weight = 400
style = "normal"
```

The body weight this theme asks for is **450** (Primary's "medium-light" body),
so Inter is declared three times against the same variable file — 400, 450 and
700 — because a `[[fonts]]` entry takes a single weight number, not a range. With
the variable file in place the browser resolves each of them from the weight axis
instead of synthesising.

`unicode-range` is not used: the Latin face and the CJK face each cover what the
other cannot, and the ordinary font stack
(`"Inter", "HarmonyOS Sans SC", …`) is what does the splitting.

### What is still system-dependent

* **Italic Chinese** has no design in HarmonyOS Sans SC; the browser synthesises
  an oblique. This is upstream Primary's behaviour too.
* **Glyphs none of the four families carry** (emoji, rare scripts) fall through
  to the system stack at the end of `body-font` / `mono-font`.
* **Anything the user sets in Settings ▸ View.** Typora 2 lets the reader pick a
  body font, a code font, a size, a line height, a content width and a paragraph
  spacing for *every* theme; those win over `[vars]`. Leave them on
  *Auto (Follow Theme)* to see Primary's own typography.

### Family structure, as the OS reports it

Worth knowing before you edit a stack:

* **`HarmonyOS Sans SC`** — Regular and Bold are linked into this one family, so
  `font-weight: 400` / `700` resolve against it. `Light`, `Medium`, `Thin` and
  `Black` are registered as **separate families** (`HarmonyOS Sans SC Light`, …),
  so asking for `font-weight: 300` does *not* reach Light — it synthesises or
  falls back. There is no italic design at all.
* **`Maple Mono NF CN`** — Regular, Bold and Italic are linked into this family.
  `Thin` … `ExtraBold` are separate families.

---

## 2. Why these two CJK families

`HarmonyOS Sans SC` was chosen because Primary's own palette is a warm, low
contrast paper: a CJK face with a high stroke-contrast (Song/Ming) reads as a
different document next to Inter at weight 450, while HarmonyOS Sans SC's
geometric grotesque keeps the same grey. `Maple Mono NF CN` keeps Chinese inside
the same 1:2 monospace grid as the Latin, so a Chinese comment inside a code
fence still lines up column for column. The Typora 1 build shipped the same pair.

---

## 3. How the files were produced

The CJK and code files are re-containerised from the installed TTFs into
`woff2` — a **pure re-containerisation: no table is added, removed or modified.**
That is deliberate: stripping "web-useless" tables is the obvious optimisation,
but `gasp` is not one of them — it tells the rasteriser which ppem sizes get
grid-fitting and which anti-aliasing to use. Measured, with everything else
identical:

| Maple Mono NF CN Regular | vs the installed font |
| --- | --- |
| `gasp` dropped | ~0.2 % of ink coverage differs |
| `gasp` kept | 0.000 % — pixel-identical |

`DSIG` is the one table that does disappear, and the WOFF spec requires it: it is
a signature over the original sfnt bytes, meaningless once the container changes.
The Inter and Cascadia files were extracted verbatim from the original Primary
theme repository, where they are embedded as base64 `data:` URIs.

---

## 4. How the packaging is verified

`python dev/validate-theme.py` checks every `[[fonts]]` `src` path exists inside
the theme folder and is non-empty, and that each family named there is the family
the `body-font` / `mono-font` stacks ask for. The Typora 1 build additionally ran
a canvas-measurement probe that loaded the theme's own stack and a
`url()`-only reference face and compared ink coverage
(`theme=… ref=… PASS`), which is the direct proof that the bundled file — not an
installed copy — is what renders. That probe needs `local()`-first `@font-face`
rules, which Typora 2 does not expose, so it stays with the 1.x repository.

---

## 5. Licences

Two different situations, and only one of them is the OFL.

| Font | Licence | Bundled here |
| --- | --- | --- |
| **Inter** — Rasmus Andersson | SIL OFL 1.1 | yes, unmodified |
| **Cascadia Code** — Microsoft | SIL OFL 1.1 | yes, unmodified |
| **Maple Mono NF CN** — subframe7536 | SIL OFL 1.1 | yes, unmodified |
| **HarmonyOS Sans SC** — Huawei | Huawei's own font terms | yes, unmodified |

Under the OFL, all three of the first group may be redistributed unmodified
alongside this theme. The terms that apply:

* Redistribution **unmodified** is permitted, bundled with a larger work.
* The fonts may **not be sold on their own**.
* Any **modified** version must itself be released under the OFL and must not
  use the reserved font names. This port does not modify them.
* The licence notice must travel with the fonts — so keep `FONTS.md` together
  with the theme folder when you redistribute it.

**HarmonyOS Sans SC is the exception.** It is free to download and use, including
commercially, under Huawei's own font terms — but those terms are *not* the OFL
and they are not reproduced here. Before redistributing this theme publicly,
read Huawei's terms for the font on their developer site and satisfy yourself
that bundling the file is permitted. If you would rather not take that on, drop
the two files — see below. The theme degrades cleanly: Chinese then comes from
whichever CJK font the machine already has.

---

## 6. Changing, dropping or adding fonts

### Dropping a bundled font

Delete the two `[[fonts]]` entries and the files they name. The stack in
`body-font` / `mono-font` then falls through to the next family, which is what
the rest of each stack is for. To keep the look but lose the weight, the CJK pair
is the one worth cutting; Chinese then falls back to `Microsoft YaHei` /
`PingFang SC` and the code face's CJK drops out of the 2 : 1 grid.

### Using different fonts

`body-font`, `heading-font` and `mono-font` are three keys in `[vars]` at the top
of `primary/theme.toml`. Edit them there; Typora reloads the theme when you
switch back to the app.

### Adding another bundled family

1. Drop the `woff2` into `primary/fonts/`.
2. Add a `[[fonts]]` entry for each face (family, src, weight, style).
3. Put the family name into `body-font` / `heading-font` / `mono-font`.
4. Run `python dev/validate-theme.py` — it fails if an entry points at a file
   that is not in the folder.
