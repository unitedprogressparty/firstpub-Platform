#!/usr/bin/env python3
"""Idempotently wire spread photos, baked SVG locator maps, and state-specific
multi-chart suites into all 57 pages under docs/6. Endorsements/State By State/.

Preserves every page's existing prose, headings, tables, and links byte-for-byte.
"""

from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs" / "6. Endorsements" / "State By State"
MAPS_DIR = ROOT / "static" / "maps" / "states"
CHARTS_DIR = ROOT / "static" / "data" / "charts" / "states"
IMG_MANIFEST_PATH = ROOT / "assets" / "highres" / "states" / "manifest.json"
CHART_MANIFEST_PATH = ROOT / "scripts" / "state_charts_manifest.json"

IMPORT_BLOCK = (
    "import UppChart from '@site/src/components/Charts/UppChart';\n"
    "import UppMap from '@site/src/components/Maps/UppMap';"
)


def yaml_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def slug_for_file(f: pathlib.Path) -> str:
    if f.name == "index.md":
        return "usa-overview"
    stem = re.sub(r"^\d+\.\s*", "", f.stem).strip()
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")


def build_frontmatter(existing_fm: str, slug: str, img: dict) -> str:
    # Keep title, sidebar_label, sidebar_position verbatim and drop any prior spread_*/hide_toc keys
    lines = []
    for ln in existing_fm.splitlines():
        if re.match(r"^(hide_table_of_contents|spread_[a-z_]+):", ln):
            continue
        lines.append(ln)
    name = img.get("name", slug)
    kicker = "U.S. States & Territories" if slug == "usa-overview" else name
    caption = (
        "All 50 states, D.C., and five U.S. territories—policy leverage, federal accountability, and local blueprints."
        if slug == "usa-overview"
        else f"Strategic policy, accountability, and local economic priorities for {name}."
    )
    alt = img.get("commons_title", "").replace("File:", "").rsplit(".", 1)[0].replace("_", " ").strip()
    if not alt:
        alt = f"Scenic photograph of {name}"

    lines.extend([
        "hide_table_of_contents: true",
        f'spread_image: "{img["display_path"]}"',
        f'spread_alt: "{yaml_escape(alt)}"',
        f'spread_kicker: "{yaml_escape(kicker)}"',
        f'spread_caption: "{yaml_escape(caption)}"',
        f'spread_credit: "{yaml_escape(img.get("credit", "Wikimedia Commons"))}"',
        f'spread_license: "{yaml_escape(img.get("license", "CC"))}"',
        f'spread_source_url: "{img["source_url"]}"',
    ])
    return "---\n" + "\n".join(lines) + "\n---\n"


def insert_after_heading(body: str, heading_prefix: str, snippet: str, eol: str) -> str:
    pat = re.compile(rf"(^{re.escape(heading_prefix)}[^\r\n]*\r?\n)", re.M)
    m = pat.search(body)
    if not m:
        return body
    return body[:m.end()] + f"{eol}{snippet}{eol}" + body[m.end():]


def main() -> int:
    img_manifest = json.loads(IMG_MANIFEST_PATH.read_text(encoding="utf-8"))
    chart_manifest = json.loads(CHART_MANIFEST_PATH.read_text(encoding="utf-8"))

    files = sorted(DOCS_DIR.glob("*.md"))
    updated = 0
    errors = []

    for f in files:
        slug = slug_for_file(f)
        if slug not in img_manifest:
            errors.append(f"Missing image manifest entry for {f.name} ({slug})")
            continue
        if not (MAPS_DIR / f"{slug}.svg").exists():
            errors.append(f"Missing map SVG for {f.name} ({slug}.svg)")
            continue
        if slug not in chart_manifest:
            errors.append(f"Missing chart manifest entry for {f.name} ({slug})")
            continue

        raw = f.read_text(encoding="utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        m_fm = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", raw)
        if not m_fm:
            errors.append(f"Missing YAML frontmatter in {f.name}")
            continue

        new_fm = build_frontmatter(m_fm.group(1), slug, img_manifest[slug]).replace("\n", eol)
        body = raw[m_fm.end():]

        # Strip any prior injected imports/tags so script is 100% idempotent
        body = re.sub(r"\r?\n*import UppChart from '@site/src/components/Charts/UppChart';\r?\n?", "", body)
        body = re.sub(r"\r?\n*import UppMap from '@site/src/components/Maps/UppMap';\r?\n?", "", body)
        body = re.sub(r"\r?\n*<UppMap id=\"states/[^\"]+\" />\r?\n?", "", body)
        body = re.sub(r"\r?\n*<UppChart id=\"states/[^\"]+\" />\r?\n?", "", body)
        body = body.lstrip("\r\n")

        imp_block = IMPORT_BLOCK.replace("\n", eol)
        body = f"{eol}{imp_block}{eol}{eol}{body}"

        picks = chart_manifest[slug]
        if slug == "usa-overview":
            nav_pat = re.compile(r"(^> \*\*Cross-Site Navigation:\*\*[^\r\n]*\r?\n)", re.M)
            block = f'<UppMap id="states/usa-overview" />{eol}'
            for k in ("sec_intro_1", "sec_intro_2"):
                if k in picks:
                    block += f'{eol}<UppChart id="{picks[k]}" />{eol}'
            if nav_pat.search(body):
                body = nav_pat.sub(lambda m: m.group(1) + eol + block, body, count=1)
            else:
                body = insert_after_heading(body, "# ", block, eol)
        else:
            nav_pat = re.compile(r"(^> \*\*Navigation:\*\*[^\r\n]*\r?\n)", re.M)
            map_tag = f'<UppMap id="states/{slug}" />'
            if nav_pat.search(body):
                body = nav_pat.sub(lambda m: m.group(1) + eol + map_tag + eol, body, count=1)
            else:
                body = insert_after_heading(body, "# ", map_tag, eol)

            if "sec3" in picks:
                body = insert_after_heading(body, "## 3.", f'<UppChart id="{picks["sec3"]}" />', eol)
            if "sec4" in picks:
                body = insert_after_heading(body, "## 4.", f'<UppChart id="{picks["sec4"]}" />', eol)
            if "sec5" in picks:
                body = insert_after_heading(body, "## 5.", f'<UppChart id="{picks["sec5"]}" />', eol)

        # Clean up any accidental triple blank lines
        body = re.sub(r"(?:\r?\n){3,}", eol + eol, body)
        f.write_text(new_fm + body, encoding="utf-8")
        updated += 1

    print(f"Wired: {updated} / {len(files)} pages | Errors: {len(errors)}")
    for e in errors:
        print("  ERR:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
