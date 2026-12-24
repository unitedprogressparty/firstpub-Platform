#!/usr/bin/env python3
"""Deterministically wire UPP editorial <UppChart id="..." /> embeds and explicit
MDX imports into core policy pages across Domestic Agenda, Federal Budget,
Foreign Policy, and Oligarchy.

Idempotent: safe to re-run; never duplicates imports or chart tags.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHARTS = ROOT / "static" / "data" / "charts"
IMPORT_LINE = "import UppChart from '@site/src/components/Charts/UppChart';"

W = "4. Women\u2019s Rights"

MAPPING: List[Tuple[str, List[str]]] = [
    ("Federal budget.md", ["federal-outlays-breakdown", "national-debt-gdp", "military-spending-global"]),
    ("4. Domestic Agenda/1. Economic/index.md", ["family-essentials-inflation"]),
    ("4. Domestic Agenda/1. Economic/1. Income Inequality/index.md", ["wealth-share-top-vs-bottom", "inequality-gini-peers"]),
    ("4. Domestic Agenda/1. Economic/1. Income Inequality/1. Progressive Tax Code.md", ["federal-revenue-sources"]),
    ("4. Domestic Agenda/1. Economic/1. Income Inequality/2. Establish Ubi.md", ["relative-poverty-peers"]),
    ("4. Domestic Agenda/1. Economic/1. Income Inequality/3. Surplus extraction (corporate).md", ["productivity-vs-pay"]),
    ("4. Domestic Agenda/1. Economic/2. Employment/1. Jobs Programs.md", ["manufacturing-employment"]),
    ("4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/1. Unions.md", ["private-union-decline"]),
    ("4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/4. PTO, Safety.md", ["working-hours-peers"]),
    ("4. Domestic Agenda/1. Economic/2. Employment/5. Care Economy and Paid Family Leave.md", ["working-hours-peers"]),
    ("4. Domestic Agenda/1. Economic/3. Housing Affordability/index.md", ["housing-vs-wages"]),
    ("4. Domestic Agenda/1. Economic/3. Housing Affordability/6. Expand Public Housing.md", ["housing-vs-wages"]),
    ("4. Domestic Agenda/1. Economic/4. Food Insecurity/index.md", ["food-prices-vs-cpi"]),
    ("4. Domestic Agenda/1. Economic/6. Financial/1. National Debt.md", ["national-debt-gdp"]),
    ("4. Domestic Agenda/1. Economic/6. Financial/4. Inflation.md", ["family-essentials-inflation"]),
    ("4. Domestic Agenda/1. Economic/6. Financial/7. Home and Auto Insurance Crisis.md", ["auto-insurance-surge"]),
    ("4. Domestic Agenda/1. Economic/6. Financial/10. Closing Corporate and Billionaire Tax Loopholes.md", ["federal-revenue-sources"]),
    ("4. Domestic Agenda/1. Economic/7. Infrastructure/3. Broadband and Net Neutrality.md", ["broadband-penetration-peers"]),
    ("4. Domestic Agenda/1. Economic/7. Infrastructure/supergrid.md", ["us-electricity-mix"]),
    ("4. Domestic Agenda/1. Economic/9. Domestic Manufacturing and Small Business.md", ["manufacturing-employment"]),
    ("4. Domestic Agenda/2. Social/1. Rights/2. Voting rights.md", ["voter-turnout-peers"]),
    (f"4. Domestic Agenda/2. Social/1. Rights/{W}/1. Body autonomy abortion.md", ["maternal-mortality-peers"]),
    (f"4. Domestic Agenda/2. Social/1. Rights/{W}/4. Pay inequality.md", ["gender-pay-gap-trend"]),
    ("4. Domestic Agenda/2. Social/4. End Homelessness/index.md", ["relative-poverty-peers"]),
    ("4. Domestic Agenda/2. Social/5. Criminal Justice Reform/index.md", ["incarceration-rate-peers"]),
    ("4. Domestic Agenda/2. Social/5. Criminal Justice Reform/2. End Mass Incarceration.md", ["incarceration-rate-peers"]),
    ("4. Domestic Agenda/2. Social/6. Improve Education/index.md", ["college-tuition-vs-cpi"]),
    ("4. Domestic Agenda/2. Social/6. Improve Education/1. Tuition Free College.md", ["college-tuition-vs-cpi"]),
    ("4. Domestic Agenda/2. Social/6. Improve Education/6. Student Debt Cancellation.md", ["college-tuition-vs-cpi"]),
    ("4. Domestic Agenda/3. Environmental/index.md", ["global-temperature-anomaly", "clean-energy-cost-drop"]),
    ("4. Domestic Agenda/3. Environmental/1. Mitigate Impacts.md", ["global-temperature-anomaly"]),
    ("4. Domestic Agenda/3. Environmental/2. Carbon Tax.md", ["co2-per-capita-peers"]),
    ("4. Domestic Agenda/3. Environmental/3. Nuclear Energy.md", ["us-electricity-mix"]),
    ("4. Domestic Agenda/3. Environmental/5. Biodiversity.md", ["biodiversity-living-planet"]),
    ("4. Domestic Agenda/3. Environmental/6. Natural Disasters.md", ["global-temperature-anomaly"]),
    ("4. Domestic Agenda/3. Environmental/7. Research.md", ["clean-energy-cost-drop"]),
    ("4. Domestic Agenda/4. Political Reform/index.md", ["voter-turnout-peers"]),
    ("4. Domestic Agenda/4. Political Reform/6. Electoral Systems and Ballot Access.md", ["voter-turnout-peers"]),
    ("4. Domestic Agenda/5. Technology/index.md", ["rd-spending-peers"]),
    ("4. Domestic Agenda/5. Technology/1. Encourage Innovation.md", ["rd-spending-peers"]),
    ("4. Domestic Agenda/6. Healthcare/index.md", ["healthcare-spend-vs-life"]),
    ("4. Domestic Agenda/6. Healthcare/1. Universal Access/1. Public Option.md", ["maternal-mortality-peers"]),
    ("4. Domestic Agenda/6. Healthcare/1. Universal Access/2. Free National Healthcare.md", ["healthcare-spend-vs-life"]),
    ("4. Domestic Agenda/6. Healthcare/1. Universal Access/4. Prescription Drug Pricing and Public Pharma.md", ["drug-medical-inflation"]),
    ("4. Domestic Agenda/6. Healthcare/4. Mental Health/index.md", ["us-overdose-crisis"]),
    ("4. Domestic Agenda/6. Healthcare/4. Mental Health/5. Addiction Treatment.md", ["us-overdose-crisis"]),
    ("5. Foreign Policy/index.md", ["military-spending-global"]),
    ("5. Foreign Policy/3. Military/index.md", ["military-spending-global"]),
    ("5. Foreign Policy/3. Military/2. Nuclear Proliferation.md", ["nuclear-warheads-history"]),
    ("1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/7. Biggest Corporate Tax Dodgers and Subsidy Queens.md", ["federal-revenue-sources"]),
    ("1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/index.md", ["incarceration-rate-peers"]),
]


def split_frontmatter(text: str) -> Tuple[str, str, str]:
    m = re.match(r"^(---\r?\n.*?\r?\n---)(\r?\n?)(.*)$", text, flags=re.S)
    if not m:
        raise ValueError("Missing YAML frontmatter")
    return m.group(1), m.group(2), m.group(3)


def make_chart_block(chart_ids: List[str], heading: str | None = None) -> str:
    lines: List[str] = []
    if heading:
        lines.append(heading)
        lines.append("")
    for i, cid in enumerate(chart_ids):
        lines.append(f'<UppChart id="{cid}" />')
        if i < len(chart_ids) - 1:
            lines.append("")
    return "\n".join(lines)


def insert_charts_into_body(rel: str, body: str, chart_ids: List[str]) -> Tuple[str, str]:
    # Detect newline style
    nl = "\r\n" if "\r\n" in body else "\n"

    # Ensure import line right at start of body (after frontmatter) with a blank line after it
    has_import = IMPORT_LINE in body

    # Filter out chart_ids already embedded
    missing_ids = [cid for cid in chart_ids if f'<UppChart id="{cid}"' not in body]
    if not missing_ids and has_import:
        return body, "unchanged"

    # Strip existing import temporarily if we need to keep placement clean
    body_work = body
    if not has_import:
        body_work = f"{IMPORT_LINE}{nl}{nl}" + body_work.lstrip("\r\n")

    if not missing_ids:
        return body_work, "import-only"

    # Special case: Federal budget.md starts with a numbered list after the implementation banner
    if rel == "Federal budget.md":
        block = make_chart_block(missing_ids, heading="## The Federal Budget in Data").replace("\n", nl)
        marker = "1. Total Federal Spending"
        idx = body_work.find(marker)
        if idx == -1:
            raise ValueError(f"Could not find '{marker}' in {rel}")
        body_work = body_work[:idx] + block + nl + nl + body_work[idx:]
        return body_work, "before-total-spending"

    # Hub index pages: insert right before "## Section Contents" or "## Contents"
    is_index = Path(rel).name == "index.md"
    if is_index:
        m = re.search(r"^(## (?:Section )?Contents\b)", body_work, flags=re.M)
        if m:
            block = make_chart_block(missing_ids).replace("\n", nl)
            idx = m.start()
            body_work = body_work[:idx].rstrip() + nl + nl + block + nl + nl + body_work[idx:]
            return body_work, "before-contents"

    # Regular policy page: place after IMPLEMENTATION_BANNER (if present), after H1 and first intro paragraph
    start_pos = 0
    bm = re.search(r"<!-- IMPLEMENTATION_BANNER_END -->", body_work)
    if bm:
        start_pos = bm.end()
    else:
        im = re.search(r"^import UppChart.*$", body_work, flags=re.M)
        if im:
            start_pos = im.end()

    tail = body_work[start_pos:]
    block = make_chart_block(missing_ids).replace("\n", nl)

    # Check if there is an H1 heading near the top of tail
    hm = re.search(r"^[ \t]*# [^\r\n]+(?:\r?\n)+", tail, flags=re.M)
    if hm and hm.start() < 220:
        after_h1 = hm.end()
        rest = tail[after_h1:]
        # If first paragraph after H1 is plain prose (not heading, not list, not table, not comment, not code fence, not blockquote)
        pm = re.match(r"([^\r\n#>\-*|`!\d<][^\r\n]*(?:\r?\n[^\r\n#>\-*|`!\d<][^\r\n]*)*)(\r?\n){2,}", rest)
        if pm:
            ins = start_pos + after_h1 + pm.end()
            body_work = body_work[:ins].rstrip() + nl + nl + block + nl + nl + body_work[ins:].lstrip("\r\n")
            return body_work, "after-h1-intro"
        # Else right after H1
        ins = start_pos + after_h1
        body_work = body_work[:ins].rstrip() + nl + nl + block + nl + nl + body_work[ins:].lstrip("\r\n")
        return body_work, "after-h1"

    # Fallback: insert right after start_pos (after banner/import)
    ins = start_pos
    body_work = body_work[:ins].rstrip() + nl + nl + block + nl + nl + body_work[ins:].lstrip("\r\n")
    return body_work, "after-banner"


def main() -> None:
    dry = "--dry-run" in sys.argv
    errors: List[str] = []
    updated = 0
    for rel, chart_ids in MAPPING:
        p = DOCS / rel
        if not p.exists():
            errors.append(f"MISSING DOC: {rel}")
            continue
        for cid in chart_ids:
            if not (CHARTS / f"{cid}.json").exists():
                errors.append(f"MISSING CHART JSON: {cid}.json (for {rel})")

    if errors:
        for e in errors:
            print(e)
        sys.exit(1)

    for rel, chart_ids in MAPPING:
        p = DOCS / rel
        raw = p.read_text(encoding="utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        fm, sep, body = split_frontmatter(raw)
        new_body, how = insert_charts_into_body(rel, body, chart_ids)
        if new_body != body:
            updated += 1
            if not dry:
                p.write_text(f"{fm}{nl}{nl}{new_body.lstrip()}", encoding="utf-8")
        print(f"{how:22s} | {len(chart_ids)} chart(s) | {rel}")

    print(f"\nTotal docs mapped: {len(MAPPING)} | {'Would update' if dry else 'Updated'}: {updated}")


if __name__ == "__main__":
    main()
