#!/usr/bin/env python3
"""Fetch live public U.S. state/territory datasets and build distinct, issue-matched
multi-chart suites (2-3 charts per page, >=2 distinct chart types per page) across
all 57 pages under docs/6. Endorsements/State By State/.

Data sources (100% keyless public APIs/CSVs, cached in scratch dir outside git):
  - FHFA House Price Index CSV (2012-2026 Q3, traditional purchase-only / all-tx)
  - Ember U.S. Subnational Electricity Yearly CSV (2001-2025, 50 states + DC + PR + US)
  - BLS Public API v1 (state avg hourly wages & unemployment rate vs. U.S.)
  - CDC BRFSS Socrata API (adult uninsured % & depression prevalence %)
  - CDC Provisional Drug Overdose Deaths Socrata API (annual 2015-2025)
  - FEMA Disaster Declarations API v2 (1980-2026, deduplicated by disasterNumber)

Outputs:
  - Chart JSONs: static/data/charts/states/*.json
  - Placement manifest: scripts/state_charts_manifest.json
"""

from __future__ import annotations

import csv
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs" / "6. Endorsements" / "State By State"
OUT_DIR = ROOT / "static" / "data" / "charts" / "states"
MANIFEST_PATH = ROOT / "scripts" / "state_charts_manifest.json"
CACHE_DIR = pathlib.Path(
    r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch\state-data"
)

UA = "UPP-Platform/1.0 (https://unitedprogressparty.com; civic-accountability)"
TODAY = "2026-12-23"

# (postal, fips, slug, name)
STATES: list[tuple[str, str, str, str]] = [
    ("AL", "01", "alabama", "Alabama"),
    ("AK", "02", "alaska", "Alaska"),
    ("AZ", "04", "arizona", "Arizona"),
    ("AR", "05", "arkansas", "Arkansas"),
    ("CA", "06", "california", "California"),
    ("CO", "08", "colorado", "Colorado"),
    ("CT", "09", "connecticut", "Connecticut"),
    ("DE", "10", "delaware", "Delaware"),
    ("DC", "11", "district-of-columbia", "District of Columbia"),
    ("FL", "12", "florida", "Florida"),
    ("GA", "13", "georgia", "Georgia"),
    ("HI", "15", "hawaii", "Hawaii"),
    ("ID", "16", "idaho", "Idaho"),
    ("IL", "17", "illinois", "Illinois"),
    ("IN", "18", "indiana", "Indiana"),
    ("IA", "19", "iowa", "Iowa"),
    ("KS", "20", "kansas", "Kansas"),
    ("KY", "21", "kentucky", "Kentucky"),
    ("LA", "22", "louisiana", "Louisiana"),
    ("ME", "23", "maine", "Maine"),
    ("MD", "24", "maryland", "Maryland"),
    ("MA", "25", "massachusetts", "Massachusetts"),
    ("MI", "26", "michigan", "Michigan"),
    ("MN", "27", "minnesota", "Minnesota"),
    ("MS", "28", "mississippi", "Mississippi"),
    ("MO", "29", "missouri", "Missouri"),
    ("MT", "30", "montana", "Montana"),
    ("NE", "31", "nebraska", "Nebraska"),
    ("NV", "32", "nevada", "Nevada"),
    ("NH", "33", "new-hampshire", "New Hampshire"),
    ("NJ", "34", "new-jersey", "New Jersey"),
    ("NM", "35", "new-mexico", "New Mexico"),
    ("NY", "36", "new-york", "New York"),
    ("NC", "37", "north-carolina", "North Carolina"),
    ("ND", "38", "north-dakota", "North Dakota"),
    ("OH", "39", "ohio", "Ohio"),
    ("OK", "40", "oklahoma", "Oklahoma"),
    ("OR", "41", "oregon", "Oregon"),
    ("PA", "42", "pennsylvania", "Pennsylvania"),
    ("RI", "44", "rhode-island", "Rhode Island"),
    ("SC", "45", "south-carolina", "South Carolina"),
    ("SD", "46", "south-dakota", "South Dakota"),
    ("TN", "47", "tennessee", "Tennessee"),
    ("TX", "48", "texas", "Texas"),
    ("UT", "49", "utah", "Utah"),
    ("VT", "50", "vermont", "Vermont"),
    ("VA", "51", "virginia", "Virginia"),
    ("WA", "53", "washington", "Washington"),
    ("WV", "54", "west-virginia", "West Virginia"),
    ("WI", "55", "wisconsin", "Wisconsin"),
    ("WY", "56", "wyoming", "Wyoming"),
    ("PR", "72", "puerto-rico", "Puerto Rico"),
    ("GU", "66", "guam", "Guam"),
    ("VI", "78", "u-s-virgin-islands", "U.S. Virgin Islands"),
    ("MP", "69", "northern-mariana-islands", "Northern Mariana Islands"),
    ("AS", "60", "american-samoa", "American Samoa"),
]

# Issue-matched primary chart choices per jurisdiction:
#   sec3: 'housing' | 'wages' | 'unemployment'
#   sec4: 'uninsured' | 'overdose' | 'depression'
#   sec5: 'power_mix' | 'clean_trend' | 'disasters_hazard' | 'disasters_time'
# Every state is tuned to its actual documented crises and mixes chart types!
ISSUE_PROFILES: dict[str, tuple[str, str, str]] = {
    "AL": ("wages", "uninsured", "disasters_hazard"),
    "AK": ("unemployment", "uninsured", "disasters_time"),
    "AZ": ("housing", "overdose", "clean_trend"),
    "AR": ("wages", "depression", "disasters_hazard"),
    "CA": ("housing", "overdose", "power_mix"),
    "CO": ("housing", "depression", "power_mix"),
    "CT": ("housing", "overdose", "power_mix"),
    "DE": ("housing", "overdose", "disasters_time"),
    "DC": ("housing", "overdose", "clean_trend"),
    "FL": ("housing", "uninsured", "disasters_hazard"),
    "GA": ("housing", "uninsured", "power_mix"),
    "HI": ("housing", "depression", "power_mix"),
    "ID": ("housing", "uninsured", "disasters_time"),
    "IL": ("wages", "depression", "power_mix"),
    "IN": ("wages", "overdose", "power_mix"),
    "IA": ("wages", "depression", "power_mix"),
    "KS": ("wages", "uninsured", "power_mix"),
    "KY": ("wages", "overdose", "power_mix"),
    "LA": ("unemployment", "overdose", "disasters_hazard"),
    "ME": ("housing", "overdose", "power_mix"),
    "MD": ("housing", "overdose", "clean_trend"),
    "MA": ("housing", "overdose", "power_mix"),
    "MI": ("unemployment", "overdose", "power_mix"),
    "MN": ("wages", "depression", "power_mix"),
    "MS": ("wages", "uninsured", "disasters_hazard"),
    "MO": ("wages", "overdose", "power_mix"),
    "MT": ("housing", "depression", "power_mix"),
    "NE": ("wages", "uninsured", "power_mix"),
    "NV": ("unemployment", "overdose", "clean_trend"),
    "NH": ("housing", "depression", "power_mix"),
    "NJ": ("housing", "overdose", "power_mix"),
    "NM": ("unemployment", "overdose", "clean_trend"),
    "NY": ("housing", "overdose", "power_mix"),
    "NC": ("housing", "uninsured", "disasters_hazard"),
    "ND": ("wages", "depression", "power_mix"),
    "OH": ("wages", "overdose", "power_mix"),
    "OK": ("wages", "uninsured", "disasters_hazard"),
    "OR": ("housing", "depression", "power_mix"),
    "PA": ("wages", "overdose", "power_mix"),
    "RI": ("housing", "overdose", "power_mix"),
    "SC": ("housing", "uninsured", "disasters_hazard"),
    "SD": ("wages", "uninsured", "power_mix"),
    "TN": ("housing", "uninsured", "disasters_time"),
    "TX": ("wages", "uninsured", "power_mix"),
    "UT": ("housing", "uninsured", "clean_trend"),
    "VT": ("housing", "depression", "power_mix"),
    "VA": ("housing", "depression", "power_mix"),
    "WA": ("housing", "overdose", "power_mix"),
    "WV": ("wages", "overdose", "power_mix"),
    "WI": ("wages", "uninsured", "power_mix"),
    "WY": ("wages", "uninsured", "power_mix"),
    # Territories
    "PR": ("unemployment", "uninsured", "power_mix"),
    "GU": ("disasters_time", "uninsured", "disasters_hazard"),
    "VI": ("disasters_time", "uninsured", "disasters_hazard"),
    "MP": ("disasters_time", "none", "disasters_hazard"),
    "AS": ("disasters_time", "none", "disasters_hazard"),
}

SOURCE_COLORS = {
    "Wind": "#1d6576",
    "Solar": "#c88a2e",
    "Nuclear": "#4b7b57",
    "Hydro": "#3a88a0",
    "Bioenergy": "#6d8c54",
    "Other renewables": "#5a9a7e",
    "Gas": "#8c6d53",
    "Coal": "#5a534f",
    "Other fossil": "#7d6860",
}
CLEAN_SOURCES = {"Wind", "Solar", "Nuclear", "Hydro", "Bioenergy", "Other renewables"}


def fetch_json_cached(cache_name: str, url: str) -> Any:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / cache_name
    if path.exists() and path.stat().st_size > 10:
        return json.loads(path.read_text(encoding="utf-8"))
    print(f"Fetching {cache_name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        raw = r.read()
    path.write_bytes(raw)
    return json.loads(raw.decode("utf-8"))


def fetch_bls_cached() -> dict[str, dict[int, float]]:
    """Fetch BLS v1 avg hourly earnings & unemployment for 50 states + DC + PR + US.

    Cached immediately so re-runs never burn BLS unauthenticated daily quota.
    """
    cache_path = CACHE_DIR / "bls_states_cache.json"
    if cache_path.exists() and cache_path.stat().st_size > 100:
        return json.loads(cache_path.read_text(encoding="utf-8"))

    # Build series list: national benchmarks + 52 jurisdictions (wages + unemp)
    series_ids = ["CES0500000003", "LNS14000000"]
    for postal, fips, _, _ in STATES:
        if postal in ("GU", "VI", "MP", "AS"):
            continue
        series_ids.append(f"SMU{fips}000000500000003")  # Private avg hourly earnings
        series_ids.append(f"LASST{fips}0000000000003")  # Unemployment rate

    # BLS v1 allows max 25 series per POST
    batches = [series_ids[i:i + 25] for i in range(0, len(series_ids), 25)]
    print(f"Fetching BLS v1 in {len(batches)} batches ({len(series_ids)} series)...")
    result: dict[str, dict[str, float]] = {}

    for b_idx, batch in enumerate(batches, 1):
        payload = json.dumps({
            "seriesid": batch,
            "startyear": "2015",
            "endyear": "2026",
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.bls.gov/publicAPI/v1/timeseries/data/",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": UA},
        )
        resp = json.loads(urllib.request.urlopen(req, timeout=45).read().decode("utf-8"))
        status = resp.get("status")
        if status != "REQUEST_SUCCEEDED":
            print(f"  BLS batch {b_idx} status={status}: {resp.get('message')}")
        for s in resp.get("Results", {}).get("series", []):
            sid = s["seriesID"]
            by_yr: dict[str, list[float]] = defaultdict(list)
            for d in s.get("data", []):
                if d.get("period", "").startswith("M") and d["period"] != "M13":
                    try:
                        by_yr[d["year"]].append(float(d["value"]))
                    except ValueError:
                        pass
            if by_yr:
                result[sid] = {yr: round(sum(vals) / len(vals), 2) for yr, vals in sorted(by_yr.items())}
        print(f"  BLS batch {b_idx}/{len(batches)} done (total series cached: {len(result)})")
        time.sleep(1.0)

    cache_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def parse_fhfa() -> dict[str, dict[int, float]]:
    """Return {postal_or_USA: {year: index_normalized_to_2015_100}}."""
    raw_by_state: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    with (CACHE_DIR / "fhfa_hpi_master.csv").open(encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            if row["hpi_type"] != "traditional" or row["frequency"] != "quarterly":
                continue
            flavor = row["hpi_flavor"]
            lvl = row["level"]
            pid = row["place_id"]
            yr = int(row["yr"])
            if yr < 2012:
                continue
            if lvl == "State" and flavor == "purchase-only":
                key = pid
            elif lvl == "USA or Census Division" and pid == "USA" and flavor == "purchase-only":
                key = "USA"
            elif lvl == "Puerto Rico" and flavor == "all-transactions":
                key = "PR"
            else:
                continue
            val = row.get("index_sa") or row.get("index_nsa")
            if val:
                raw_by_state[key][yr].append(float(val))

    out: dict[str, dict[int, float]] = {}
    for key, yrs in raw_by_state.items():
        annual = {yr: sum(vs) / len(vs) for yr, vs in sorted(yrs.items())}
        base = annual.get(2015) or annual.get(min(annual))
        if base and base > 0:
            out[key] = {yr: round((v / base) * 100.0, 1) for yr, v in annual.items()}
    return out


def parse_ember() -> tuple[dict[str, dict[str, float]], dict[str, dict[int, float]], int]:
    """Return (latest_mix_pct_by_state, clean_share_trend_by_state, latest_year)."""
    mix_raw: dict[str, dict[int, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    clean_raw: dict[str, dict[int, float]] = defaultdict(dict)
    latest_year = 2001

    with (CACHE_DIR / "ember_us_generation_yearly.csv").open(encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            st = row["State code"]
            yr = int(row["Year"])
            if yr > latest_year:
                latest_year = yr
            src = row["Electricity source"]
            agg = row["Is aggregated source"] == "True"
            share_s = row["Share of generation (%)"]
            if not share_s:
                continue
            share = float(share_s)
            if not agg:
                mix_raw[st][yr][src] = share
            elif src == "Clean":
                clean_raw[st][yr] = round(share, 1)

    latest_mix: dict[str, dict[str, float]] = {}
    for st, yr_map in mix_raw.items():
        best_yr = max(yr_map.keys())
        latest_mix[st] = {k: round(v, 1) for k, v in yr_map[best_yr].items() if v >= 0.5}
    return latest_mix, clean_raw, latest_year


def parse_brfss() -> tuple[dict[str, dict[int, float]], dict[str, dict[int, float]]]:
    q_unins = "Adults aged 18-64 who have any kind of health care coverage (variable calculated from one or more BRFSS questions)"
    q_dep = "Ever told you that you have a form of depression?"

    url_unins = "https://data.cdc.gov/resource/dttw-5yxu.json?" + urllib.parse.urlencode({
        "$select": "year,locationabbr,response,data_value",
        "question": q_unins,
        "break_out": "Overall",
        "response": "Do not have some form of health insurance",
        "$limit": "50000",
    })
    url_dep = "https://data.cdc.gov/resource/dttw-5yxu.json?" + urllib.parse.urlencode({
        "$select": "year,locationabbr,response,data_value",
        "question": q_dep,
        "break_out": "Overall",
        "response": "Yes",
        "$limit": "50000",
    })

    unins_rows = fetch_json_cached("brfss_uninsured.json", url_unins)
    dep_rows = fetch_json_cached("brfss_depression.json", url_dep)

    unins: dict[str, dict[int, float]] = defaultdict(dict)
    for r in unins_rows:
        st, yr, val = r.get("locationabbr"), r.get("year"), r.get("data_value")
        if st and yr and val is not None:
            unins[st][int(yr)] = round(float(val), 1)

    dep: dict[str, dict[int, float]] = defaultdict(dict)
    for r in dep_rows:
        st, yr, val = r.get("locationabbr"), r.get("year"), r.get("data_value")
        if st and yr and val is not None:
            dep[st][int(yr)] = round(float(val), 1)

    # Compute U.S. median per year for comparison
    for d in (unins, dep):
        yrs = sorted({y for m in d.values() for y in m})
        med: dict[int, float] = {}
        for y in yrs:
            vals = sorted(m[y] for st, m in d.items() if len(st) == 2 and y in m)
            if vals:
                med[y] = round(vals[len(vals) // 2], 1)
        d["US_MED"] = med

    return unins, dep


def parse_overdose() -> dict[str, dict[int, int]]:
    url = "https://data.cdc.gov/resource/xkb8-kh2a.json?" + urllib.parse.urlencode({
        "$select": "state,year,month,data_value,predicted_value",
        "month": "December",
        "indicator": "Number of Drug Overdose Deaths",
        "$limit": "5000",
    })
    rows = fetch_json_cached("cdc_overdose_dec.json", url)
    out: dict[str, dict[int, int]] = defaultdict(dict)
    for r in rows:
        st = r.get("state")
        yr = r.get("year")
        val = r.get("data_value") or r.get("predicted_value")
        if st and yr and val is not None:
            try:
                out[st][int(yr)] = int(round(float(val)))
            except ValueError:
                pass
    return out


def parse_fema() -> tuple[dict[str, dict[str, int]], dict[str, dict[str, int]]]:
    """Return deduplicated (hazards_by_state, period_counts_by_state) 1980-2026."""
    cache_path = CACHE_DIR / "fema_dedup_1980_2026.json"
    if cache_path.exists() and cache_path.stat().st_size > 100:
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        return obj["hazards"], obj["periods"]

    print("Fetching FEMA Disaster Declarations API v2 (1980-2026)...")
    seen: set[tuple[str, int]] = set()
    hazards: dict[str, Counter] = defaultdict(Counter)
    periods: dict[str, Counter] = defaultdict(Counter)
    skip = 0
    top = 10000
    while True:
        url = "https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?" + urllib.parse.urlencode({
            "$select": "state,declarationDate,incidentType,disasterNumber",
            "$filter": "declarationDate ge '1980-01-01T00:00:00.000Z'",
            "$top": str(top),
            "$skip": str(skip),
        })
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        data = json.loads(urllib.request.urlopen(req, timeout=90).read().decode("utf-8"))
        rows = data.get("DisasterDeclarationsSummaries", [])
        if not rows:
            break
        for r in rows:
            st = str(r.get("state") or "").strip()
            dn = r.get("disasterNumber")
            if not st or dn is None:
                continue
            key = (st, int(dn))
            if key in seen:
                continue
            seen.add(key)
            inc = str(r.get("incidentType") or "Other").strip()
            hazards[st][inc] += 1
            yr = int(str(r.get("declarationDate"))[:4])
            # 5-year buckets
            b_start = (yr // 5) * 5
            b_end = min(2026, b_start + 4)
            label = f"{b_start}–{b_end}" if b_start < 2025 else "2025–26"
            periods[st][label] += 1
        if len(rows) < top:
            break
        skip += top
        print(f"  FEMA fetched offset {skip} (unique disasters: {len(seen)})")

    out = {
        "hazards": {st: dict(c.most_common()) for st, c in hazards.items()},
        "periods": {st: dict(sorted(c.items())) for st, c in periods.items()},
    }
    cache_path.write_text(json.dumps(out), encoding="utf-8")
    print(f"  FEMA cached {len(seen)} unique disasters across {len(hazards)} jurisdictions.")
    return out["hazards"], out["periods"]


def write_chart(chart_id: str, obj: dict[str, Any]) -> str:
    full_id = f"states/{chart_id}"
    obj["id"] = full_id
    obj["updated"] = TODAY
    path = OUT_DIR / f"{chart_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return full_id


def build_chart(
    kind: str,
    postal: str,
    fips: str,
    slug: str,
    name: str,
    fhfa: dict[str, dict[int, float]],
    ember_mix: dict[str, dict[str, float]],
    ember_clean: dict[str, dict[int, float]],
    ember_latest: int,
    bls: dict[str, dict[str, float]],
    unins: dict[str, dict[int, float]],
    dep: dict[str, dict[int, float]],
    overdose: dict[str, dict[int, int]],
    fema_haz: dict[str, dict[str, int]],
    fema_per: dict[str, dict[str, int]],
) -> tuple[str, str] | None:
    """Return (chart_id, chart_type) or None if data unavailable for jurisdiction."""
    if kind == "housing":
        st_h = fhfa.get(postal)
        us_h = fhfa.get("USA")
        if not st_h or not us_h:
            return None
        yrs = sorted(set(st_h) & set(us_h))
        if len(yrs) < 5:
            return None
        latest_st = st_h[yrs[-1]]
        latest_us = us_h[yrs[-1]]
        gap_txt = f"+{latest_st - 100:.0f}%" if latest_st >= 100 else f"{latest_st - 100:.0f}%"
        cid = write_chart(f"{slug}-housing", {
            "type": "line-gap",
            "kicker": f"Housing Affordability · {name}",
            "title": f"{name} Home Prices vs. U.S. Average",
            "subtitle": f"FHFA House Price Index indexed to 2015 = 100 ({gap_txt} in {name} through {yrs[-1]})",
            "yFormat": "decimal1",
            "yLabel": "Index (2015 = 100)",
            "zeroLine": False,
            "source": "Federal Housing Finance Agency (FHFA)",
            "sourceUrl": "https://www.fhfa.gov/data/hpi/datasets",
            "series": [
                {"id": "state", "label": name, "color": "#b84a39", "data": [{"x": y, "y": st_h[y], "label": str(y)} for y in yrs]},
                {"id": "us", "label": "U.S. Avg", "color": "#1d6576", "data": [{"x": y, "y": us_h[y], "label": str(y)} for y in yrs]},
            ],
        })
        return cid, "line-gap"

    if kind == "wages":
        st_s = bls.get(f"SMU{fips}000000500000003")
        us_s = bls.get("CES0500000003")
        if not st_s or not us_s:
            return None
        yrs = sorted(set(st_s) & set(us_s))
        if len(yrs) < 4:
            return None
        cid = write_chart(f"{slug}-wages", {
            "type": "line-gap",
            "kicker": f"Wages & Labor · {name}",
            "title": f"Average Hourly Wages: {name} vs. U.S.",
            "subtitle": f"Private-sector average hourly earnings, nominal USD/hr ({yrs[0]}–{yrs[-1]})",
            "yFormat": "currency",
            "yLabel": "$/hour",
            "source": "U.S. Bureau of Labor Statistics (BLS)",
            "sourceUrl": "https://www.bls.gov/sae/",
            "series": [
                {"id": "state", "label": name, "color": "#b84a39", "data": [{"x": int(y), "y": st_s[y], "label": y} for y in yrs]},
                {"id": "us", "label": "U.S. Avg", "color": "#1d6576", "data": [{"x": int(y), "y": us_s[y], "label": y} for y in yrs]},
            ],
        })
        return cid, "line-gap"

    if kind == "unemployment":
        st_s = bls.get(f"LASST{fips}0000000000003")
        us_s = bls.get("LNS14000000")
        if not st_s or not us_s:
            return None
        yrs = sorted(set(st_s) & set(us_s))
        if len(yrs) < 4:
            return None
        cid = write_chart(f"{slug}-unemployment", {
            "type": "line-gap",
            "kicker": f"Labor Market · {name}",
            "title": f"Unemployment Rate: {name} vs. U.S.",
            "subtitle": f"Annual average unemployment rate, percent of labor force ({yrs[0]}–{yrs[-1]})",
            "yFormat": "percent",
            "yLabel": "Unemployment (%)",
            "source": "U.S. Bureau of Labor Statistics (LAUS / CPS)",
            "sourceUrl": "https://www.bls.gov/lau/",
            "series": [
                {"id": "state", "label": name, "color": "#b84a39", "data": [{"x": int(y), "y": st_s[y], "label": y} for y in yrs]},
                {"id": "us", "label": "U.S. Avg", "color": "#1d6576", "data": [{"x": int(y), "y": us_s[y], "label": y} for y in yrs]},
            ],
        })
        return cid, "line-gap"

    if kind == "uninsured":
        st_u = unins.get(postal)
        us_u = unins.get("US_MED")
        if not st_u or not us_u:
            return None
        yrs = sorted(set(st_u) & set(us_u))
        if len(yrs) < 4:
            return None
        cid = write_chart(f"{slug}-uninsured", {
            "type": "line-gap",
            "kicker": f"Healthcare Access · {name}",
            "title": f"Uninsured Adults (18–64): {name} vs. U.S. Median",
            "subtitle": f"Share of working-age adults without health coverage ({yrs[0]}–{yrs[-1]})",
            "yFormat": "percent",
            "yLabel": "Uninsured (%)",
            "source": "CDC BRFSS Prevalence Data",
            "sourceUrl": "https://data.cdc.gov/Behavioral-Risk-Factors/Behavioral-Risk-Factor-Surveillance-System-BRFSS-P/dttw-5yxu",
            "series": [
                {"id": "state", "label": name, "color": "#b84a39", "data": [{"x": y, "y": st_u[y], "label": str(y)} for y in yrs]},
                {"id": "us", "label": "U.S. Median", "color": "#1d6576", "data": [{"x": y, "y": us_u[y], "label": str(y)} for y in yrs]},
            ],
        })
        return cid, "line-gap"

    if kind == "depression":
        st_d = dep.get(postal)
        if not st_d or len(st_d) < 4:
            return None
        yrs = sorted(st_d)
        cid = write_chart(f"{slug}-mental-health", {
            "type": "single-area",
            "kicker": f"Behavioral Health · {name}",
            "title": f"Adults Ever Diagnosed With Depression in {name}",
            "subtitle": f"Share of adults reporting a depression diagnosis ({yrs[0]}–{yrs[-1]})",
            "yFormat": "percent",
            "yLabel": "Share of adults (%)",
            "source": "CDC BRFSS Prevalence Data",
            "sourceUrl": "https://data.cdc.gov/Behavioral-Risk-Factors/Behavioral-Risk-Factor-Surveillance-System-BRFSS-P/dttw-5yxu",
            "series": [
                {"id": "dep", "label": name, "color": "#b84a39", "data": [{"x": y, "y": st_d[y], "label": str(y)} for y in yrs]},
            ],
        })
        return cid, "single-area"

    if kind == "overdose":
        st_o = overdose.get(postal)
        if not st_o or len(st_o) < 4:
            return None
        yrs = sorted(st_o)
        cid = write_chart(f"{slug}-overdoses", {
            "type": "single-area",
            "kicker": f"Public Health & 988 Crisis · {name}",
            "title": f"Annual Drug Overdose Deaths in {name}",
            "subtitle": f"12-month-ending December provisional overdose fatalities ({yrs[0]}–{yrs[-1]})",
            "yFormat": "integer",
            "yLabel": "Deaths",
            "source": "CDC NCHS Provisional Drug Overdose Counts",
            "sourceUrl": "https://data.cdc.gov/NCHS/VSRR-Provisional-Drug-Overdose-Death-Counts/xkb8-kh2a",
            "series": [
                {"id": "od", "label": name, "color": "#b84a39", "data": [{"x": y, "y": st_o[y], "label": str(y)} for y in yrs]},
            ],
        })
        return cid, "single-area"

    if kind == "power_mix":
        mix = ember_mix.get(postal)
        if not mix:
            return None
        bars = [
            {
                "label": src,
                "value": pct,
                "year": ember_latest,
                "color": SOURCE_COLORS.get(src, "#1d6576"),
                "highlight": src not in CLEAN_SOURCES,
                "note": "Clean / zero-carbon" if src in CLEAN_SOURCES else "Fossil generation",
            }
            for src, pct in sorted(mix.items(), key=lambda kv: kv[1], reverse=True)
        ]
        clean_pct = round(sum(v for k, v in mix.items() if k in CLEAN_SOURCES), 1)
        cid = write_chart(f"{slug}-power-mix", {
            "type": "horizontal-bar",
            "kicker": f"Electricity Grid · {name}",
            "title": f"{name} Electricity Generation Mix ({ember_latest})",
            "subtitle": f"Share of power generated by source ({clean_pct}% clean / zero-carbon)",
            "yFormat": "percent",
            "source": "Ember U.S. Electricity Data",
            "sourceUrl": "https://ember-energy.org/data/us-electricity-data/",
            "bars": bars,
        })
        return cid, "horizontal-bar"

    if kind == "clean_trend":
        st_c = ember_clean.get(postal)
        us_c = ember_clean.get("US")
        if not st_c or not us_c:
            return None
        yrs = sorted(y for y in set(st_c) & set(us_c) if y >= 2005)
        if len(yrs) < 5:
            return None
        cid = write_chart(f"{slug}-clean-power", {
            "type": "line-gap",
            "kicker": f"Energy Transition · {name}",
            "title": f"Clean Electricity Share: {name} vs. U.S.",
            "subtitle": f"Renewables plus nuclear share of electricity generation ({yrs[0]}–{yrs[-1]})",
            "yFormat": "percent",
            "yLabel": "Clean share (%)",
            "source": "Ember U.S. Electricity Data",
            "sourceUrl": "https://ember-energy.org/data/us-electricity-data/",
            "series": [
                {"id": "state", "label": name, "color": "#1d6576", "data": [{"x": y, "y": st_c[y], "label": str(y)} for y in yrs]},
                {"id": "us", "label": "U.S. Avg", "color": "#8c7a6b", "data": [{"x": y, "y": us_c[y], "label": str(y)} for y in yrs]},
            ],
        })
        return cid, "line-gap"

    if kind == "disasters_hazard":
        hz = fema_haz.get(postal)
        if not hz:
            return None
        items = list(hz.items())[:7]
        bars = [
            {
                "label": inc,
                "value": cnt,
                "highlight": idx == 0,
                "color": "#b84a39" if idx == 0 else "#1d6576",
            }
            for idx, (inc, cnt) in enumerate(items)
        ]
        total = sum(hz.values())
        cid = write_chart(f"{slug}-disasters", {
            "type": "horizontal-bar",
            "kicker": f"Climate & Disasters · {name}",
            "title": f"Federal Disaster Declarations by Hazard in {name}",
            "subtitle": f"{total:,} unique FEMA declarations since 1980 (top hazard types)",
            "yFormat": "integer",
            "source": "FEMA OpenFEMA Disaster Declarations",
            "sourceUrl": "https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2",
            "bars": bars,
        })
        return cid, "horizontal-bar"

    if kind == "disasters_time":
        per = fema_per.get(postal)
        if not per:
            return None
        keys = sorted(per.keys())
        data = [{"x": i, "y": per[k], "label": k} for i, k in enumerate(keys)]
        cid = write_chart(f"{slug}-disaster-trend", {
            "type": "single-area",
            "kicker": f"Climate & Disasters · {name}",
            "title": f"Federal Disaster Declarations in {name} (1980–2026)",
            "subtitle": "Unique FEMA declarations grouped by 5-year period",
            "yFormat": "integer",
            "yLabel": "Declarations",
            "source": "FEMA OpenFEMA Disaster Declarations",
            "sourceUrl": "https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2",
            "series": [
                {"id": "fema", "label": name, "color": "#b84a39", "data": data},
            ],
        })
        return cid, "single-area"

    return None


def build_index_charts(
    fhfa: dict[str, dict[int, float]],
    bls: dict[str, dict[str, float]],
) -> list[str]:
    # 1. Top 15 states by documented accountability events (parsed from index.md)
    idx_txt = (DOCS_DIR / "index.md").read_text(encoding="utf-8")
    events: list[tuple[str, int]] = []
    for m in re.finditer(r"\[\*\*([^\*]+)\*\*\].*?\*\*(\d+)\*\*\s+events", idx_txt):
        events.append((m.group(1), int(m.group(2))))
    events.sort(key=lambda x: x[1], reverse=True)
    top15 = events[:15]
    c1 = write_chart("usa-accountability-events", {
        "type": "horizontal-bar",
        "kicker": "Accountability Database · 56 Jurisdictions",
        "title": "Top 15 States by Documented Federal Accountability Events",
        "subtitle": "Verified Term-1 and Term-2 events tagged to state jurisdictions in the UPP Explorer",
        "yFormat": "integer",
        "source": "UPP Accountability Explorer Database",
        "sourceUrl": "https://unitedprogressparty.com/explorer/",
        "bars": [
            {
                "label": st,
                "value": cnt,
                "highlight": i < 3,
                "color": "#b84a39" if i < 3 else "#1d6576",
            }
            for i, (st, cnt) in enumerate(top15)
        ],
    })

    # 2. Scatter outlier: FHFA 2015->latest home price growth (%) vs. BLS avg hourly wage ($/hr)
    pts = []
    for postal, fips, slug, name in STATES:
        if postal in ("PR", "GU", "VI", "MP", "AS"):
            continue
        hp = fhfa.get(postal)
        wg = bls.get(f"SMU{fips}000000500000003")
        if not hp or not wg:
            continue
        hy = max(hp.keys())
        wy = max(wg.keys())
        h_growth = round(hp[hy] - 100.0, 1)
        wage = wg[wy]
        pts.append({
            "label": name,
            "year": hy,
            "x": wage,
            "y": h_growth,
            "highlight": postal in ("CA", "HI", "FL", "ID", "MT", "TN", "KS", "NY", "TX"),
        })
    c2 = write_chart("usa-housing-vs-wages", {
        "type": "scatter-outlier",
        "kicker": "Affordability Squeeze · 50 States & D.C.",
        "title": "Home Price Surge vs. Average Hourly Wages by State",
        "subtitle": "FHFA home price growth since 2015 (%) compared with BLS private-sector average hourly earnings ($/hr)",
        "xLabel": "Avg Hourly Wage ($/hr)",
        "yLabel": "Home Price Growth Since 2015 (%)",
        "xFormat": "currency",
        "yFormat": "percent-int",
        "source": "FHFA House Price Index & U.S. BLS",
        "sourceUrl": "https://www.fhfa.gov/data/hpi/datasets",
        "points": pts,
    })
    return [c1, c2]


def main() -> int:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    fhfa = parse_fhfa()
    print(f"FHFA loaded: {len(fhfa)} jurisdictions")
    ember_mix, ember_clean, ember_latest = parse_ember()
    print(f"Ember loaded: {len(ember_mix)} jurisdictions (latest {ember_latest})")
    bls = fetch_bls_cached()
    print(f"BLS loaded: {len(bls)} series")
    unins, dep = parse_brfss()
    print(f"BRFSS loaded: uninsured={len(unins)}, depression={len(dep)}")
    overdose = parse_overdose()
    print(f"CDC Overdose loaded: {len(overdose)} jurisdictions")
    fema_haz, fema_per = parse_fema()
    print(f"FEMA loaded: {len(fema_haz)} jurisdictions")

    # Clean old generated JSONs if re-running cleanly
    manifest: dict[str, dict[str, str]] = {}
    total_charts = 0

    for postal, fips, slug, name in STATES:
        p3, p4, p5 = ISSUE_PROFILES[postal]
        picks: dict[str, str] = {}
        types_used: set[str] = set()

        def try_pick(sec_key: str, primary: str, fallbacks: list[str]) -> None:
            nonlocal total_charts
            if primary == "none":
                return
            for cand in [primary] + fallbacks:
                res = build_chart(
                    cand, postal, fips, slug, name,
                    fhfa, ember_mix, ember_clean, ember_latest,
                    bls, unins, dep, overdose, fema_haz, fema_per,
                )
                if res:
                    cid, ctype = res
                    # Ensure type diversity across the page if possible
                    if len(picks) >= 1 and ctype in types_used and cand != fallbacks[-1]:
                        # Try next fallback with a different chart type first
                        for alt in fallbacks:
                            if alt == cand:
                                continue
                            alt_res = build_chart(
                                alt, postal, fips, slug, name,
                                fhfa, ember_mix, ember_clean, ember_latest,
                                bls, unins, dep, overdose, fema_haz, fema_per,
                            )
                            if alt_res and alt_res[1] not in types_used:
                                picks[sec_key] = alt_res[0]
                                types_used.add(alt_res[1])
                                total_charts += 1
                                return
                    picks[sec_key] = cid
                    types_used.add(ctype)
                    total_charts += 1
                    return

        try_pick("sec3", p3, ["housing", "wages", "unemployment", "disasters_time"])
        try_pick("sec4", p4, ["uninsured", "overdose", "depression"])
        try_pick("sec5", p5, ["power_mix", "disasters_hazard", "disasters_time", "clean_trend"])

        if len(picks) < 2:
            print(f"WARN: {postal} only got {len(picks)} chart(s): {picks}")
        manifest[slug] = picks

    index_charts = build_index_charts(fhfa, bls)
    manifest["usa-overview"] = {"sec_intro_1": index_charts[0], "sec_intro_2": index_charts[1]}
    total_charts += len(index_charts)

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    # Remove any unreferenced JSONs under OUT_DIR
    referenced = {cid.split("/", 1)[1] + ".json" for m in manifest.values() for cid in m.values()}
    for p in list(OUT_DIR.glob("*.json")):
        if p.name not in referenced:
            p.unlink()

    print(f"Wrote {len(referenced)} unique chart JSONs across {len(manifest)} jurisdictions -> {OUT_DIR}")
    print(f"Manifest saved -> {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
