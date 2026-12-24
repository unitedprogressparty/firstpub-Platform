#!/usr/bin/env python3
"""Wire spread_* YAML frontmatter into all 208 Foreign Policy By Country 4 pages
from assets/highres/foreign-policy-countries/selections.json without altering any
page body, charts, or banners.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SELECTIONS_PATH = ROOT / "assets" / "highres" / "foreign-policy-countries" / "selections.json"

SPREAD_KEYS = (
    "hide_table_of_contents",
    "spread_image",
    "spread_alt",
    "spread_kicker",
    "spread_caption",
    "spread_credit",
    "spread_license",
    "spread_source_url",
)


def yq(val: str) -> str:
    """Safely double-quote a YAML scalar value."""
    s = str(val).replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return f'"{s}"'


def main() -> None:
    selections = json.loads(SELECTIONS_PATH.read_text(encoding="utf-8"))
    updated = 0
    for item in selections:
        md_path = DOCS / item["doc_rel"]
        raw = md_path.read_text(encoding="utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        m = re.match(r"^---\r?\n(.*?)\r?\n---(.*)$", raw, flags=re.S)
        if not m:
            raise ValueError(f"Missing frontmatter: {item['doc_rel']}")
        fm_text = m.group(1)
        rest = m.group(2)

        # Strip any prior spread_* / hide_table_of_contents lines cleanly
        kept = []
        for line in fm_text.splitlines():
            key = line.split(":", 1)[0].strip()
            if key in SPREAD_KEYS:
                continue
            kept.append(line)

        kept.extend([
            "hide_table_of_contents: true",
            f"spread_image: {yq('/img/foreign-policy-countries/' + item['slug'] + '.jpg')}",
            f"spread_alt: {yq(item['alt'])}",
            f"spread_kicker: {yq(item['kicker'])}",
            f"spread_caption: {yq(item['caption'])}",
            f"spread_credit: {yq(item['artist'])}",
            f"spread_license: {yq(item['license'])}",
            f"spread_source_url: {yq(item['source_url'])}",
        ])

        new_raw = f"---{nl}{nl.join(kept)}{nl}---{rest}"
        if new_raw != raw:
            md_path.write_text(new_raw, encoding="utf-8")
            updated += 1

    print(f"Wired {len(selections)} Foreign Policy By Country 4 pages (updated {updated}).")


if __name__ == "__main__":
    main()
