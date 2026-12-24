"""Idempotently wire <UppMap id="..." /> into all 208 By Country 4/ markdown docs."""

from __future__ import annotations

import pathlib
import re

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
MAPS_DIR = REPO_ROOT / "static" / "maps" / "countries"

IMPORT_CHART = "import UppChart from '@site/src/components/Charts/UppChart';"
IMPORT_MAP = "import UppMap from '@site/src/components/Maps/UppMap';"


def slug_for_file(path: pathlib.Path, body: str) -> str:
    rel = path.relative_to(DOCS_DIR).as_posix()
    if rel == "index.md":
        return "world-overview"
    m = re.search(r'<UppChart\s+id="([^"]+)"', body)
    if m:
        cid = m.group(1)
        return cid.split("/", 1)[1] if "/" in cid else cid
    raise ValueError(f"Could not determine map slug for {rel}")


def main() -> int:
    files = sorted(DOCS_DIR.rglob("*.md"))
    updated = 0
    already = 0
    missing_svg: list[str] = []

    for f in files:
        raw = f.read_text(encoding="utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        m_fm = re.match(r"^---\r?\n[\s\S]*?\r?\n---\r?\n", raw)
        fm = m_fm.group(0) if m_fm else ""
        body = raw[len(fm):] if m_fm else raw

        slug = slug_for_file(f, body)
        svg_path = MAPS_DIR / f"{slug}.svg"
        if not svg_path.exists():
            missing_svg.append(f"{f.relative_to(DOCS_DIR).as_posix()} -> {slug}.svg")
            continue

        new_body = body
        has_import = IMPORT_MAP in new_body
        has_tag = f'<UppMap id="{slug}" />' in new_body

        if has_import and has_tag:
            already += 1
            continue

        if not has_import:
            if IMPORT_CHART not in new_body:
                raise ValueError(f"Missing import UppChart in {f}")
            new_body = new_body.replace(
                IMPORT_CHART,
                f"{IMPORT_CHART}{eol}{IMPORT_MAP}",
                1,
            )

        if not has_tag:
            chart_pat = re.compile(r'(<UppChart\s+id="[^"]+"\s*/>)')
            if not chart_pat.search(new_body):
                raise ValueError(f"Missing <UppChart /> tag in {f}")
            new_body = chart_pat.sub(
                f'<UppMap id="{slug}" />{eol}{eol}\\1',
                new_body,
                count=1,
            )

        f.write_text(fm + new_body, encoding="utf-8")
        updated += 1

    print(f"Total docs: {len(files)} | Updated: {updated} | Already wired: {already} | Missing SVG: {len(missing_svg)}")
    for item in missing_svg:
        print("  MISSING:", item)
    return 1 if missing_svg else 0


if __name__ == "__main__":
    raise SystemExit(main())
