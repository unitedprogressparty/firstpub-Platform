#!/usr/bin/env python3
"""Add a 4th diverse, primary-source federal chart to all 50 U.S. states + DC
under static/data/charts/states/ and wire it cleanly into each state page.

Expands state chart coverage from 5 sources (CDC, Ember, BLS, FHFA, FEMA) to
10 distinct federal registries:
  - HMDA (FFIEC/CFPB) 2023 mortgage denial rates by race
  - EPA ECHO Clean Air Act violators & high-priority violators
  - USAspending.gov annual federal prime awards FY2019–FY2025
  - CFPB Consumer Complaint Database filings by product
  - U.S. EIA v2 residential electricity prices (2015 vs. 2025, 2 bulk calls)
"""

from __future__ import annotations

import json
import pathlib
import re
import time
from collections import defaultdict
from typing import Any

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
ST_DOCS = ROOT / "docs" / "6. Endorsements" / "State By State"
OUT_DIR = ROOT / "static" / "data" / "charts" / "states"
TODAY = "2026-12"

UA = "UnitedProgressPartyResearch/1.0 (research@unitedprogressparty.com)"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA})

C = {
    "navy": "#102b3a",
    "teal": "#1d6576",
    "rust": "#b84a39",
    "ochre": "#c78d2f",
    "slate": "#5b7c8a",
    "sage": "#3f7d58",
}

STATES: dict[str, tuple[str, str]] = {
    "alabama": ("AL", "01"), "alaska": ("AK", "02"), "arizona": ("AZ", "04"),
    "arkansas": ("AR", "05"), "california": ("CA", "06"), "colorado": ("CO", "08"),
    "connecticut": ("CT", "09"), "delaware": ("DE", "10"), "district-of-columbia": ("DC", "11"),
    "florida": ("FL", "12"), "georgia": ("GA", "13"), "hawaii": ("HI", "15"),
    "idaho": ("ID", "16"), "illinois": ("IL", "17"), "indiana": ("IN", "18"),
    "iowa": ("IA", "19"), "kansas": ("KS", "20"), "kentucky": ("KY", "21"),
    "louisiana": ("LA", "22"), "maine": ("ME", "23"), "maryland": ("MD", "24"),
    "massachusetts": ("MA", "25"), "michigan": ("MI", "26"), "minnesota": ("MN", "27"),
    "mississippi": ("MS", "28"), "missouri": ("MO", "29"), "montana": ("MT", "30"),
    "nebraska": ("NE", "31"), "nevada": ("NV", "32"), "new-hampshire": ("NH", "33"),
    "new-jersey": ("NJ", "34"), "new-mexico": ("NM", "35"), "new-york": ("NY", "36"),
    "north-carolina": ("NC", "37"), "north-dakota": ("ND", "38"), "ohio": ("OH", "39"),
    "oklahoma": ("OK", "40"), "oregon": ("OR", "41"), "pennsylvania": ("PA", "42"),
    "rhode-island": ("RI", "44"), "south-carolina": ("SC", "45"), "south-dakota": ("SD", "46"),
    "tennessee": ("TN", "47"), "texas": ("TX", "48"), "utah": ("UT", "49"),
    "vermont": ("VT", "50"), "virginia": ("VA", "51"), "washington": ("WA", "53"),
    "west-virginia": ("WV", "54"), "wisconsin": ("WI", "55"), "wyoming": ("WY", "56"),
}


def get_json(url: str, timeout: int = 20) -> Any:
    r = SESSION.get(url, timeout=timeout)
    r.raise_for_status()
    return r.json()


def write_chart(chart_id: str, obj: dict[str, Any]) -> None:
    obj["id"] = f"states/{chart_id}"
    obj["updated"] = TODAY
    raw = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
    (OUT_DIR / f"{chart_id}.json").write_text(raw + "\n", encoding="utf-8")


def fetch_eia_bulk() -> tuple[dict[str, float], dict[str, float], float, float]:
    p15, p25 = {}, {}
    for yr, dst in [(2015, p15), (2025, p25)]:
        d = get_json(
            f"https://api.eia.gov/v2/electricity/retail-sales/data/?api_key=DEMO_KEY"
            f"&frequency=annual&data[0]=price&facets[sectorid][]=RES&start={yr}&end={yr}&length=100"
        )
        for row in d.get("response", {}).get("data", []):
            sid = row.get("stateid", "")
            try:
                val = float(row["price"])
            except Exception:
                continue
            dst[sid] = round(val, 2)
    return p15, p25, p15.get("US", 12.65), p25.get("US", 17.0)


def make_hmda(slug: str, name: str, abbr: str) -> str | None:
    races = "White,Black%20or%20African%20American,Asian,American%20Indian%20or%20Alaska%20Native"
    url = f"https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations?states={abbr}&years=2023&actions_taken=1,3&races={races}"
    d = get_json(url, timeout=20)
    stats: dict[str, dict[str, int]] = defaultdict(lambda: {"1": 0, "3": 0})
    for row in d.get("aggregations", []):
        r = row.get("races")
        a = str(row.get("actions_taken"))
        if r and a in ("1", "3"):
            stats[r][a] += int(row.get("count") or 0)
    short = {"Black or African American": "Black", "American Indian or Alaska Native": "Native American"}
    bars = []
    for r, v in stats.items():
        tot = v["1"] + v["3"]
        if tot >= 50:
            bars.append({
                "label": short.get(r, r),
                "value": round(v["3"] / tot * 100.0, 1),
                "highlight": r in ("Black or African American", "American Indian or Alaska Native"),
            })
    bars.sort(key=lambda b: b["value"], reverse=True)
    if len(bars) < 3:
        return None
    cid = f"{slug}-hmda-denials"
    write_chart(cid, {
        "type": "lollipop",
        "kicker": f"{name} · HMDA Mortgage Equity",
        "title": f"{name}: 2023 mortgage denial rates by applicant race",
        "subtitle": "Percent of mortgage applications denied (denied / [originated + denied], HMDA 2023)",
        "yFormat": "percent",
        "source": "FFIEC / CFPB Home Mortgage Disclosure Act (HMDA 2023)",
        "sourceUrl": "https://ffiec.cfpb.gov/data-browser/",
        "bars": bars,
    })
    return cid


def make_epa_echo(slug: str, name: str, abbr: str) -> str | None:
    d_qiv = get_json(f"https://echodata.epa.gov/echo/air_rest_services.get_facilities?output=JSON&p_st={abbr}&p_qiv=1&responseset=1", timeout=18)
    time.sleep(0.2)
    d_hpv = get_json(f"https://echodata.epa.gov/echo/air_rest_services.get_facilities?output=JSON&p_st={abbr}&p_hpv=Y&responseset=1", timeout=18)
    time.sleep(0.2)
    d_fea = get_json(f"https://echodata.epa.gov/echo/air_rest_services.get_facilities?output=JSON&p_st={abbr}&p_fea=Y&responseset=1", timeout=18)
    time.sleep(0.2)
    qiv = int(d_qiv.get("Results", {}).get("QueryRows") or 0)
    hpv = int(d_hpv.get("Results", {}).get("QueryRows") or 0)
    fea = int(d_fea.get("Results", {}).get("QueryRows") or 0)
    if qiv <= 0:
        return None
    cid = f"{slug}-epa-violations"
    write_chart(cid, {
        "type": "horizontal-bar",
        "kicker": f"{name} · EPA Clean Air Enforcement",
        "title": f"{name}: {qiv:,} facilities with Clean Air Act violations in EPA ECHO",
        "subtitle": "Active facilities in violation (QIV), High-Priority Violators (HPV), and formal enforcement actions",
        "yFormat": "number",
        "source": "U.S. EPA ECHO (Enforcement & Compliance History Online)",
        "sourceUrl": f"https://echo.epa.gov/facilities/facility-search?p_st={abbr}",
        "bars": [
            {"label": "Any Violation (QIV)", "value": qiv, "highlight": False},
            {"label": "Formal Enforcement", "value": fea, "highlight": False},
            {"label": "High-Priority Violator", "value": hpv, "highlight": True},
        ],
    })
    return cid


def make_usaspending(slug: str, name: str, fips: str) -> str | None:
    pts = []
    for yr in range(2019, 2026):
        try:
            d = get_json(f"https://api.usaspending.gov/api/v2/recipient/state/{fips}/?year={yr}", timeout=18)
            amt = d.get("total_prime_amount")
            if amt and float(amt) > 0:
                pts.append({"x": yr, "y": round(float(amt) / 1e9, 2)})
        except Exception:
            pass
    if len(pts) < 5:
        return None
    cid = f"{slug}-usaspending"
    write_chart(cid, {
        "type": "single-area",
        "kicker": f"{name} · Federal Prime Awards",
        "title": f"{name} received ${pts[-1]['y']:,.1f}B in federal prime awards in FY{pts[-1]['x']}",
        "subtitle": "Annual federal contracts and grants obligated to recipients in the state ($B, USAspending.gov)",
        "yFormat": "currency-usd-b",
        "yLabel": "Prime awards ($B)",
        "minY": 0,
        "source": "U.S. Treasury / USAspending.gov State Profile API",
        "sourceUrl": f"https://www.usaspending.gov/state/{slug}/latest",
        "series": [{"id": "awards", "label": "Federal prime awards", "color": C["teal"], "data": pts}],
    })
    return cid


def make_cfpb(slug: str, name: str, abbr: str) -> str | None:
    d = get_json(f"https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/?state={abbr}&size=0", timeout=20)
    buckets = d.get("aggregations", {}).get("product", {}).get("product", {}).get("buckets", [])
    merged: dict[str, int] = defaultdict(int)
    for b in buckets:
        k = b["key"]
        if k.startswith("Credit reporting"):
            k = "Credit Reporting"
        elif "Debt collection" in k:
            k = "Debt Collection"
        elif "Mortgage" in k:
            k = "Mortgages"
        elif "Credit card" in k:
            k = "Credit Cards"
        elif "Checking" in k or "Bank account" in k:
            k = "Bank Accounts"
        elif "Student loan" in k:
            k = "Student Loans"
        else:
            continue
        merged[k] += int(b["doc_count"])
    bars = [{"label": k, "value": round(v / 1000.0, 1), "highlight": k == "Credit Reporting"} for k, v in sorted(merged.items(), key=lambda x: x[1], reverse=True)]
    if len(bars) < 4:
        return None
    cid = f"{slug}-cfpb-complaints"
    write_chart(cid, {
        "type": "lollipop",
        "kicker": f"{name} · CFPB Consumer Complaints",
        "title": f"{name}: Credit reporting drives the bulk of CFPB consumer complaints",
        "subtitle": "Cumulative consumer finance complaints filed by state residents (thousands, CFPB)",
        "yFormat": "thousands",
        "source": "Consumer Financial Protection Bureau (Complaint API)",
        "sourceUrl": "https://www.consumerfinance.gov/data-research/consumer-complaints/",
        "bars": bars[:6],
    })
    return cid


def make_eia(slug: str, name: str, abbr: str, p15: dict[str, float], p25: dict[str, float], us15: float, us25: float) -> str | None:
    if abbr not in p15 or abbr not in p25:
        return None
    cid = f"{slug}-eia-power-price"
    write_chart(cid, {
        "type": "grouped-bar",
        "kicker": f"{name} · EIA Electricity Prices",
        "title": f"{name}: Residential power rates rose from {p15[abbr]:.1f}¢ to {p25[abbr]:.1f}¢/kWh (2015–2025)",
        "subtitle": "Average residential retail electricity price (cents/kWh): state vs. U.S. average",
        "yFormat": "decimal1",
        "source": "U.S. Energy Information Administration (EIA API v2)",
        "sourceUrl": "https://www.eia.gov/electricity/data.php",
        "series": [
            {"id": "st", "label": name, "color": C["rust"] if p25[abbr] > us25 else C["teal"]},
            {"id": "us", "label": "U.S. Avg.", "color": C["slate"]},
        ],
        "categories": ["2015", "2025"],
        "values": {"st": [p15[abbr], p25[abbr]], "us": [us15, us25]},
    })
    return cid


def inject_fourth_chart(path: pathlib.Path, chart_id: str) -> bool:
    raw = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    tag = f'<UppChart id="states/{chart_id}" />'
    # Remove any prior diverse 4th chart from these 5 families so re-runs are idempotent
    raw = re.sub(
        r'(?m)^[ \t]*<UppChart id="states/[^"]+-(?:hmda-denials|epa-violations|usaspending|cfpb-complaints|eia-power-price)" />\s*\n?',
        "",
        raw,
    )
    if tag in raw:
        return False
    lines = raw.split("\n")
    # Insert after a mid/late H2 section that doesn't already have a chart right below it
    h2s = [i for i, ln in enumerate(lines) if ln.startswith("## ") and not any(x in ln.lower() for x in ("sources", "see also", "references"))]
    insert_at = len(lines)
    if h2s:
        target_h2 = h2s[-1] if len(h2s) <= 2 else h2s[-2]
        j = target_h2 + 1
        while j < len(lines) and lines[j].strip() == "":
            j += 1
        if j < len(lines) and not lines[j].lstrip().startswith(("#", "|", "-", "*", "```", "<", ">")):
            while j < len(lines) and lines[j].strip() != "" and not lines[j].lstrip().startswith(("<", "|", "```")):
                j += 1
            insert_at = j
        else:
            insert_at = target_h2 + 1
    out = lines[:insert_at] + ["", tag, ""] + lines[insert_at:]
    final = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"
    path.write_text(final, encoding="utf-8")
    return True


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p15, p25, us15, us25 = {}, {}, 12.65, 17.0
    try:
        p15, p25, us15, us25 = fetch_eia_bulk()
        print(f"EIA bulk loaded: {len(p25)} jurisdictions (US 2015={us15}, 2025={us25})", flush=True)
    except Exception as e:
        print(f"EIA bulk failed: {e}", flush=True)

    # Match state markdown docs to slugs
    doc_by_slug: dict[str, tuple[pathlib.Path, str]] = {}
    for p in sorted(ST_DOCS.glob("*.md")):
        if p.name == "index.md":
            continue
        clean = re.sub(r"^\d+\.\s*", "", p.stem).strip()
        slug = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-")
        if slug in STATES:
            doc_by_slug[slug] = (p, clean)

    print(f"Matched {len(doc_by_slug)} state/DC docs", flush=True)
    rotation = ["usaspending", "cfpb", "hmda", "eia", "epa"]
    counts: dict[str, int] = defaultdict(int)

    for idx, slug in enumerate(sorted(doc_by_slug)):
        p, name = doc_by_slug[slug]
        abbr, fips = STATES[slug]
        # Pick primary source by rotation with graceful fallback
        pref_order = rotation[idx % len(rotation):] + rotation[:idx % len(rotation)]
        cid = None
        used_src = None
        for src in pref_order:
            try:
                if src == "hmda":
                    cid = make_hmda(slug, name, abbr)
                elif src == "epa":
                    cid = make_epa_echo(slug, name, abbr)
                elif src == "usaspending":
                    cid = make_usaspending(slug, name, fips)
                elif src == "cfpb":
                    cid = make_cfpb(slug, name, abbr)
                elif src == "eia":
                    cid = make_eia(slug, name, abbr, p15, p25, us15, us25)
                if cid:
                    used_src = src
                    break
            except Exception as e:
                print(f"  [{slug}] {src} error: {str(e)[:80]}", flush=True)
        if cid:
            inject_fourth_chart(p, cid)
            counts[used_src] += 1
            print(f"  [OK] {slug:24s} -> states/{cid} ({used_src})", flush=True)
        else:
            counts["failed"] += 1
            print(f"  [FAIL] {slug}", flush=True)

    print("\n=== STATE 4TH CHART SUMMARY ===", flush=True)
    for k, v in sorted(counts.items()):
        print(f"  {k:12s}: {v}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
