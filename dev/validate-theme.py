"""Validate primary/theme.toml against Typora 2's published theme schema.

Run:
    python dev/validate-theme.py

Checks
  1. theme.toml parses as TOML.
  2. Every key matches https://docs.typora.io/schema/theme-1.json
     (a local copy is kept in dev/theme-1.schema.json).
  3. Every css / [[fonts]].src / [syntax] path exists inside the theme folder.
  4. theme.css exists, parses roughly (brace balance), and every
     var(--theme-<name>) it reads is a key the theme actually defines.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME_DIR = ROOT / "primary"
TOML_PATH = THEME_DIR / "theme.toml"
SCHEMA_PATH = Path(__file__).resolve().parent / "theme-1.schema.json"

errors: list[str] = []
notes: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def main() -> int:
    if not TOML_PATH.exists():
        fail(f"missing {TOML_PATH}")
        return report()

    raw = TOML_PATH.read_bytes()
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        fail(f"theme.toml is not valid TOML: {exc}")
        return report()
    notes.append(f"TOML parsed: {len(data)} top-level keys")

    # ── schema ──────────────────────────────────────────────────────────────
    try:
        import jsonschema
        from jsonschema import Draft202012Validator, FormatChecker

        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        found = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
        if found:
            for err in found:
                where = "/".join(str(p) for p in err.absolute_path) or "(root)"
                fail(f"schema: {where}: {err.message}")
        else:
            notes.append("schema: valid against schemas/theme-1.json")
    except ImportError:
        notes.append("schema: jsonschema not installed — skipped")
    except FileNotFoundError:
        fail(f"missing schema copy {SCHEMA_PATH}")

    # ── files referenced by the theme ───────────────────────────────────────
    def check_file(rel: str, what: str) -> None:
        target = THEME_DIR / rel
        if not target.is_file():
            fail(f"{what}: '{rel}' not found in the theme folder")
            return
        if target.stat().st_size == 0:
            fail(f"{what}: '{rel}' is empty")
        # theme CSS/JSON only: make sure text assets are readable as UTF-8
        if target.suffix in {".css", ".json", ".toml"}:
            try:
                target.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                fail(f"{what}: '{rel}' is not UTF-8: {exc}")

    if "css" in data:
        check_file(data["css"], "css")

    for i, font in enumerate(data.get("fonts", []), start=1):
        src = font.get("src", "")
        for rel in [src] if isinstance(src, str) else src:
            if not rel:
                fail(f"fonts[{i}]: no src")
                continue
            check_file(rel, f"fonts[{i}] ({font.get('family')})")
            if not rel.startswith("fonts/"):
                fail(f"fonts[{i}]: '{rel}' should live in fonts/")

    syntax = data.get("syntax")
    if isinstance(syntax, dict):
        for appearance, rel in syntax.items():
            check_file(rel, f"syntax.{appearance}")

    # ── theme.css ───────────────────────────────────────────────────────────
    css_rel = data.get("css")
    if css_rel:
        css_path = THEME_DIR / css_rel
        if css_path.is_file():
            css = css_path.read_text(encoding="utf-8")
            stripped = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
            if stripped.count("{") != stripped.count("}"):
                fail(
                    "theme.css: unbalanced braces "
                    f"({stripped.count('{')} open vs {stripped.count('}')} close)"
                )
            else:
                notes.append(f"theme.css: braces balanced, {len(css)} bytes")
            if re.search(r"@import\b", stripped):
                fail("theme.css: @import is dropped by Typora 2")
            for url in re.findall(r"url\(\s*['\"]?([^'\")]+)", stripped):
                if url.startswith(("http:", "https:", "//")):
                    fail(f"theme.css: remote url() {url} is dropped by Typora 2")
            if re.search(r"(^|\})\s*@media\s+print", stripped):
                notes.append("theme.css: has an @media print block (export only)")

            defined = collect_vars(data)
            used = set(re.findall(r"var\(\s*--theme-([a-z0-9-]+)", stripped))
            missing = sorted(v for v in used if v not in defined)
            if missing:
                fail("theme.css: reads undefined --theme-* variables: " + ", ".join(missing))
            else:
                notes.append(f"theme.css: {len(used)} --theme-* references, all defined")

            # cross-check: the ordinary Typora tokens this sheet borrows
            for token in re.findall(r"var\(\s*--(?!theme-)([a-z0-9-]+)", stripped):
                notes.append(f"theme.css: relies on Typora token --{token}")

    return report()


def collect_vars(data: dict) -> set[str]:
    """Every variable name the theme defines, in [vars], [vars.light|dark] and
    under variants.*.choices.*.vars(.light|.dark)."""
    names: set[str] = set()

    def absorb(table: object) -> None:
        if not isinstance(table, dict):
            return
        for key, value in table.items():
            if key in {"light", "dark"} and isinstance(value, dict):
                absorb(value)
            else:
                names.add(key)

    absorb(data.get("vars", {}))
    for variant in data.get("variants", {}).values():
        for choice in variant.get("choices", {}).values():
            absorb(choice.get("vars", {}))
    return names


def report() -> int:
    for note in notes:
        print(f"  ok   {note}")
    for err in errors:
        print(f"  FAIL {err}")
    print(f"\n{'FAILED' if errors else 'PASSED'}: {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
