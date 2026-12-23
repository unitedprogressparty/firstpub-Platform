#!/usr/bin/env python3
"""Fetch live primary public data from BLS Public API v1, U.S. Treasury
Fiscal Data API, World Bank API, and Our World in Data CSVs to build 27
publication-grade JSON datasets under static/data/charts/.

Does NOT touch fetch_chart_data.py or the 4 pilot JSONs:
  - productivity-vs-pay.json
  - wealth-share-top-vs-bottom.json
  - housing-vs-wages.json
  - healthcare-spend-vs-life.json
"""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "static" / "data" / "charts"
UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; open-data)"

COLORS = {
    "navy": "#102b3a",
    "teal": "#1d6576",
    "rust": "#b84a39",
    "ochre": "#c78d2f",
    "slate": "#5b7c8a",
}

PEER_12 = {
    "United States",
    "Canada",
    "United Kingdom",
    "Germany",
    "France",
    "Japan",
    "Australia",
    "Sweden",
    "Norway",
    "Denmark",
    "Netherlands",
    "South Korea",
}

PEER_12_ISO = "USA;CAN;GBR;DEU;FRA;JPN;AUS;SWE;NOR;DNK;NLD;KOR"

BLS_SERIES = [
    "CUUR0000SA0",     # All items CPI
    "CUUR0000SEHA",    # Rent of primary residence
    "CUUR0000SAM",     # Medical care
    "CUUR0000SEEB01",  # College tuition and fees
    "CUUR0000SEMF01",  # Prescription drugs
    "CUUR0000SETE",    # Motor vehicle insurance
    "CUUR0000SAF11",   # Food at home
    "CUUR0000SEEB03",  # Day care and preschool
    "CES3000000001",   # Manufacturing employment (thousands)
    "LEU0252882800",   # Women median usual weekly earnings
    "LEU0252881900",   # Men median usual weekly earnings
    "LUU0204899600",   # All wage & salary union membership %
    "LUU0204906600",   # Private-sector union membership %
]

BLS_WINDOWS = [
    ("1980", "1989"),
    ("1990", "1999"),
    ("2000", "2009"),
    ("2010", "2019"),
    ("2020", "2025"),
]

SHORT_COUNTRY = {
    "United States": "United States",
    "United Kingdom": "United Kingdom",
    "South Korea": "South Korea",
    "Netherlands": "Netherlands",
    "Saudi Arabia": "Saudi Arabia",
    "Russian Federation": "Russia",
    "Korea, Rep.": "South Korea",
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_json(url: str, payload: Optional[dict] = None) -> dict | list:
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": UA},
        )
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all_bls() -> Dict[str, Dict[int, float]]:
    """Fetch all 13 BLS series across 5 decade chunks (5 POST calls total)."""
    buckets: Dict[str, Dict[int, List[float]]] = defaultdict(lambda: defaultdict(list))
    url = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
    for start_y, end_y in BLS_WINDOWS:
        payload = {"seriesid": BLS_SERIES, "startyear": start_y, "endyear": end_y}
        d = fetch_json(url, payload)
        if d.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(f"BLS API failed for {start_y}-{end_y}: {d.get('message')}")
        for s in d.get("Results", {}).get("series", []):
            sid = s["seriesID"]
            for obs in s.get("data", []):
                period = obs.get("period", "")
                if not (period.startswith("M") and period != "M13") and not period.startswith("Q") and period != "A01":
                    continue
                val_s = (obs.get("value") or "").strip()
                try:
                    val = float(val_s)
                except ValueError:
                    continue
                yr = int(obs["year"])
                buckets[sid][yr].append(val)

    result: Dict[str, Dict[int, float]] = {}
    for sid, yr_map in buckets.items():
        result[sid] = {yr: sum(vs) / len(vs) for yr, vs in sorted(yr_map.items()) if vs}
    return result


def fetch_owid_csv(slug: str) -> Tuple[List[str], List[dict]]:
    url = f"https://ourworldindata.org/grapher/{slug}.csv"
    raw = fetch_text(url)
    reader = csv.DictReader(io.StringIO(raw))
    return list(reader.fieldnames or []), list(reader)


def find_col(fieldnames: List[str], *needles: str) -> str:
    for n in needles:
        nl = n.lower()
        for f in fieldnames:
            if nl in f.lower():
                return f
    raise KeyError(f"No column matching {needles} in {fieldnames}")


def latest_by_entity(rows: List[dict], col: str, entities: set[str]) -> List[Tuple[str, int, float]]:
    best: Dict[str, Tuple[int, float]] = {}
    for r in rows:
        ent = r.get("Entity", "")
        if ent not in entities:
            continue
        raw_v = (r.get(col) or "").strip()
        if not raw_v:
            continue
        try:
            yr = int(r["Year"])
            val = float(raw_v)
        except ValueError:
            continue
        if not math.isfinite(val):
            continue
        if ent not in best or yr > best[ent][0]:
            best[ent] = (yr, val)
    return [(ent, yr, val) for ent, (yr, val) in best.items()]


def series_for_entity(rows: List[dict], col: str, entity: str, min_year: int = 0) -> List[Tuple[int, float]]:
    pts: List[Tuple[int, float]] = []
    for r in rows:
        if r.get("Entity") != entity:
            continue
        raw_v = (r.get(col) or "").strip()
        if not raw_v:
            continue
        try:
            yr = int(r["Year"])
            val = float(raw_v)
        except ValueError:
            continue
        if yr >= min_year and math.isfinite(val):
            pts.append((yr, val))
    pts.sort(key=lambda x: x[0])
    return pts


def write_chart(chart: dict) -> None:
    out_p = OUT_DIR / f"{chart['id']}.json"
    out_p.write_text(json.dumps(chart, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out_p.relative_to(ROOT)} | {chart['title']}")


def index_series(annual: Dict[int, float], base_year: int, start_year: int, end_year: int) -> List[dict]:
    if base_year not in annual:
        base_year = min(y for y in annual if y >= base_year)
    base = annual[base_year]
    return [
        {"x": y, "y": round((annual[y] / base) * 100.0, 1)}
        for y in range(start_year, end_year + 1)
        if y in annual
    ]


def build_treasury_charts(today: str) -> List[dict]:
    charts: List[dict] = []

    # Find latest completed FY (month 09) in MTS Table 9
    mts_meta = fetch_json(
        "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_9"
        "?filter=record_calendar_month:eq:09&sort=-record_fiscal_year&page[size]=50"
    )
    latest_fy = max(int(r["record_fiscal_year"]) for r in mts_meta["data"])
    mts_rows = fetch_json(
        "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/mts/mts_table_9"
        f"?filter=record_calendar_month:eq:09,record_fiscal_year:eq:{latest_fy}&page[size]=100"
    )["data"]

    # 1. federal-revenue-sources
    rev_raw: Dict[str, float] = {}
    for r in mts_rows:
        if r.get("record_type_cd") != "RSG":
            continue
        amt_s = r.get("current_fytd_rcpt_outly_amt")
        if not amt_s or amt_s == "null":
            continue
        try:
            rev_raw[r["classification_desc"].strip()] = float(amt_s) / 1e9
        except ValueError:
            continue

    payroll = (
        rev_raw.get("Employment and General Retirement", 0.0)
        + rev_raw.get("Unemployment Insurance", 0.0)
        + rev_raw.get("Other Retirement", 0.0)
    )
    rev_items = [
        ("Individual Income Tax", rev_raw.get("Individual Income Taxes", 0.0), False, COLORS["navy"], "Wage & personal income taxes"),
        ("Payroll / Social Ins.", payroll, False, COLORS["teal"], "Social Security, Medicare & UI payroll taxes"),
        ("Corporate Income Tax", rev_raw.get("Corporation Income Taxes", 0.0), True, COLORS["rust"], "Corporate profits tax"),
        ("Customs Duties", rev_raw.get("Customs Duties", 0.0), False, COLORS["slate"], "Import tariffs"),
        ("Excise Taxes", rev_raw.get("Excise Taxes", 0.0), False, COLORS["slate"], "Fuel, tobacco, air travel & other excise"),
        ("Misc. Receipts", rev_raw.get("Miscellaneous Receipts", 0.0), False, COLORS["slate"], "Federal Reserve earnings & fees"),
        ("Estate & Gift Taxes", rev_raw.get("Estate and Gift Taxes", 0.0), True, COLORS["ochre"], "Wealth transfer taxes"),
    ]
    rev_items = [x for x in rev_items if x[1] > 0]
    rev_items.sort(key=lambda x: x[1], reverse=True)
    total_rev = sum(x[1] for x in rev_items)
    worker_share = round(100.0 * (rev_raw.get("Individual Income Taxes", 0.0) + payroll) / total_rev)
    corp_estate_share = round(
        100.0 * (rev_raw.get("Corporation Income Taxes", 0.0) + rev_raw.get("Estate and Gift Taxes", 0.0)) / total_rev,
        1,
    )

    charts.append({
        "id": "federal-revenue-sources",
        "type": "horizontal-bar",
        "kicker": f"Federal Revenue · FY{latest_fy}",
        "title": f"Income & payroll taxes supply {worker_share}% of federal revenue; corporate & estate taxes just {corp_estate_share}%",
        "subtitle": f"U.S. federal budget receipts by source, FY{latest_fy} (billions of USD; total: ${total_rev/1000:.2f}T)",
        "source": "U.S. Treasury Fiscal Data (Monthly Treasury Statement, Table 9)",
        "sourceUrl": "https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/summary-of-receipts-outlays-and-the-deficit-surplus-of-the-u-s-government",
        "updated": today,
        "yFormat": "currency-usd-b",
        "bars": [
            {
                "label": lbl,
                "value": round(val, 1),
                "highlight": hi,
                "color": col,
                "year": latest_fy,
                "note": f"{100.0 * val / total_rev:.1f}% of total · {note}",
            }
            for lbl, val, hi, col, note in rev_items
        ],
    })

    # 2. federal-outlays-breakdown
    short_outlay = {
        "Social Security": "Social Security",
        "Medicare": "Medicare",
        "Health": "Health (incl. Medicaid)",
        "Net Interest": "Net Interest",
        "National Defense": "National Defense",
        "Income Security": "Income Security",
        "Veterans Benefits and Services": "Veterans Benefits",
        "Transportation": "Transportation",
        "Natural Resources and Environment": "Natural Resources",
        "Administration of Justice": "Admin. of Justice",
        "Community and Regional Development": "Community & Regional",
        "Education, Training, Employment, and Social Services": "Education & Training",
        "Agriculture": "Agriculture",
        "International Affairs": "International Affairs",
        "General Science, Space, and Technology": "Science, Space & Tech",
        "General Government": "General Government",
        "Energy": "Energy",
    }
    out_items = []
    for r in mts_rows:
        if r.get("record_type_cd") != "F":
            continue
        amt_s = r.get("current_fytd_rcpt_outly_amt")
        if not amt_s or amt_s == "null":
            continue
        val = float(amt_s) / 1e9
        if val <= 0:
            continue
        desc = r["classification_desc"].strip()
        lbl = short_outlay.get(desc, desc[:24])
        is_int = desc == "Net Interest"
        is_def = desc == "National Defense"
        out_items.append((lbl, val, is_int, COLORS["rust"] if is_int else (COLORS["ochre"] if is_def else COLORS["teal"]), desc))
    out_items.sort(key=lambda x: x[1], reverse=True)
    out_top = out_items[:12]
    net_int_val = next((x[1] for x in out_items if x[0] == "Net Interest"), 0.0)
    def_val = next((x[1] for x in out_items if x[0] == "National Defense"), 0.0)
    out_cmp = (
        f"Net interest (${net_int_val:,.0f}B) now exceeds National Defense (${def_val:,.0f}B)"
        if net_int_val > def_val
        else f"Net interest (${net_int_val:,.0f}B) rivals National Defense (${def_val:,.0f}B)"
    )

    charts.append({
        "id": "federal-outlays-breakdown",
        "type": "horizontal-bar",
        "kicker": f"Federal Spending · FY{latest_fy}",
        "title": f"{out_cmp} in FY{latest_fy}",
        "subtitle": f"Top 12 positive federal budget functions, FY{latest_fy} (billions of USD)",
        "source": "U.S. Treasury Fiscal Data (Monthly Treasury Statement, Table 9)",
        "sourceUrl": "https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/summary-of-receipts-outlays-and-the-deficit-surplus-of-the-u-s-government",
        "updated": today,
        "yFormat": "currency-usd-b",
        "bars": [
            {
                "label": lbl,
                "value": round(val, 1),
                "highlight": hi,
                "color": col,
                "year": latest_fy,
                "note": full_desc,
            }
            for lbl, val, hi, col, full_desc in out_top
        ],
    })

    # 3. national-debt-gdp
    debt_rows = fetch_json(
        "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_outstanding"
        "?filter=record_date:gte:1966-01-01&page[size]=100"
    )["data"]
    debt_by_yr: Dict[int, float] = {}
    for r in debt_rows:
        yr = int(r["record_fiscal_year"])
        debt_by_yr[yr] = float(r["debt_outstanding_amt"])

    wb_gdp_raw = fetch_json(
        "https://api.worldbank.org/v2/country/USA/indicator/NY.GDP.MKTP.CD?date=1966:2025&format=json&per_page=100"
    )
    gdp_by_yr = {
        int(x["date"]): float(x["value"])
        for x in wb_gdp_raw[1]
        if x.get("value") is not None
    }
    common_yrs = sorted(y for y in set(debt_by_yr) & set(gdp_by_yr) if gdp_by_yr[y] > 0)
    debt_pts = [{"x": y, "y": round(100.0 * debt_by_yr[y] / gdp_by_yr[y], 1)} for y in common_yrs]
    last_y = debt_pts[-1]["x"]
    last_pct = debt_pts[-1]["y"]
    first_pct = debt_pts[0]["y"]

    charts.append({
        "id": "national-debt-gdp",
        "type": "single-area",
        "kicker": "Fiscal Policy · Gross Federal Debt",
        "title": f"Gross federal debt climbed from {first_pct:.0f}% of GDP in {common_yrs[0]} to {last_pct:.0f}% in {last_y}",
        "subtitle": f"Total U.S. public debt outstanding divided by nominal GDP ({common_yrs[0]}–{last_y})",
        "source": "U.S. Treasury Fiscal Data (Debt Outstanding) & World Bank (GDP)",
        "sourceUrl": "https://fiscaldata.treasury.gov/datasets/historical-debt-outstanding/historical-debt-outstanding",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% of GDP",
        "minY": 0,
        "series": [
            {"id": "debt_gdp", "label": "Gross debt / GDP", "color": COLORS["rust"], "data": debt_pts},
        ],
        "annotations": [
            {"x": 1981, "label": "1981 cuts"},
            {"x": 2001, "label": "2001 cuts & wars"},
            {"x": 2017, "label": "2017 TCJA"},
        ],
    })

    return charts


def build_bls_charts(bls: Dict[str, Dict[int, float]], today: str) -> List[dict]:
    charts: List[dict] = []

    # 4. family-essentials-inflation
    cpi = bls["CUUR0000SA0"]
    tuition = bls["CUUR0000SEEB01"]
    med = bls["CUUR0000SAM"]
    child = bls["CUUR0000SEEB03"]
    rent = bls["CUUR0000SEHA"]
    end_y = min(max(cpi), max(tuition), max(med), max(child), max(rent))

    s_tuit = index_series(tuition, 2000, 2000, end_y)
    s_med = index_series(med, 2000, 2000, end_y)
    s_child = index_series(child, 2000, 2000, end_y)
    s_rent = index_series(rent, 2000, 2000, end_y)
    s_cpi = index_series(cpi, 2000, 2000, end_y)

    tuit_gain = round(s_tuit[-1]["y"] - 100.0)
    cpi_gain = round(s_cpi[-1]["y"] - 100.0)

    charts.append({
        "id": "family-essentials-inflation",
        "type": "multi-line",
        "kicker": "Cost of Living · BLS Consumer Price Index",
        "title": f"College tuition jumped {tuit_gain}% since 2000 — outpacing overall inflation ({cpi_gain}%)",
        "subtitle": f"Indexed to 2000 = 100, U.S. city average consumer price indices (2000–{end_y})",
        "source": "U.S. Bureau of Labor Statistics (CPI-U Series)",
        "sourceUrl": "https://www.bls.gov/cpi/",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (2000 = 100)",
        "series": [
            {"id": "tuition", "label": "College tuition", "color": COLORS["rust"], "data": s_tuit},
            {"id": "childcare", "label": "Childcare & preschool", "color": COLORS["navy"], "data": s_child},
            {"id": "medical", "label": "Medical care", "color": COLORS["ochre"], "data": s_med},
            {"id": "rent", "label": "Rent", "color": COLORS["slate"], "data": s_rent},
            {"id": "cpi", "label": "Overall CPI", "color": COLORS["teal"], "data": s_cpi},
        ],
    })

    # 5. auto-insurance-surge
    auto = bls["CUUR0000SETE"]
    auto_end = min(max(auto), max(cpi))
    sa = index_series(auto, 2000, 2000, auto_end)
    sc = index_series(cpi, 2000, 2000, auto_end)
    a_gain = round(sa[-1]["y"] - 100.0)
    c_gain = round(sc[-1]["y"] - 100.0)

    charts.append({
        "id": "auto-insurance-surge",
        "type": "divergence-area",
        "kicker": "Insurance Crisis · Auto Premiums",
        "title": f"Auto insurance surged {a_gain}% since 2000 — versus {c_gain}% for overall inflation",
        "subtitle": f"Indexed to 2000 = 100, BLS motor vehicle insurance CPI vs. all items CPI (2000–{auto_end})",
        "source": "U.S. Bureau of Labor Statistics (CUUR0000SETE, CUUR0000SA0)",
        "sourceUrl": "https://data.bls.gov/timeseries/CUUR0000SETE",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (2000 = 100)",
        "gapStart": 2000,
        "gapLabel": "Excess premium surge",
        "series": [
            {"id": "auto", "label": "Auto insurance", "color": COLORS["rust"], "data": sa},
            {"id": "cpi", "label": "Overall CPI", "color": COLORS["teal"], "data": sc},
        ],
        "annotations": [
            {"x": 2021, "label": "2021 spike"},
        ],
    })

    # 6. private-union-decline
    u_all = bls["LUU0204899600"]
    u_priv = bls["LUU0204906600"]
    u_yrs = sorted(y for y in set(u_all) & set(u_priv) if y >= 1983)
    s_u_all = [{"x": y, "y": round(u_all[y], 1)} for y in u_yrs]
    s_u_priv = [{"x": y, "y": round(u_priv[y], 1)} for y in u_yrs]

    charts.append({
        "id": "private-union-decline",
        "type": "multi-line",
        "kicker": "Worker Power · Private-Sector Unions",
        "title": f"Private-sector union membership fell from {s_u_priv[0]['y']:.1f}% in {u_yrs[0]} to {s_u_priv[-1]['y']:.1f}% in {u_yrs[-1]}",
        "subtitle": f"Share of U.S. wage and salary workers represented by union membership ({u_yrs[0]}–{u_yrs[-1]})",
        "source": "U.S. Bureau of Labor Statistics (CPS Union Membership: LUU0204899600, LUU0204906600)",
        "sourceUrl": "https://www.bls.gov/news.release/union2.toc.htm",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "Union membership (%)",
        "minY": 0,
        "series": [
            {"id": "all_workers", "label": "All workers", "color": COLORS["navy"], "data": s_u_all},
            {"id": "private", "label": "Private sector", "color": COLORS["rust"], "data": s_u_priv},
        ],
    })

    # 8. manufacturing-employment
    man = bls["CES3000000001"]
    m_yrs = sorted(y for y in man if y >= 1980)
    m_pts = [{"x": y, "y": round(man[y] / 1000.0, 2)} for y in m_yrs]
    peak_pt = max(m_pts, key=lambda p: p["y"])
    lost_m = round(peak_pt["y"] - m_pts[-1]["y"], 1)

    charts.append({
        "id": "manufacturing-employment",
        "type": "single-area",
        "kicker": "Industrial Policy · Domestic Manufacturing",
        "title": f"U.S. manufacturing jobs fell by {lost_m:.1f} million from their {peak_pt['x']} peak ({peak_pt['y']:.1f}M to {m_pts[-1]['y']:.1f}M)",
        "subtitle": f"Annual average U.S. manufacturing payroll employment, millions ({m_yrs[0]}–{m_yrs[-1]})",
        "source": "U.S. Bureau of Labor Statistics (CES3000000001)",
        "sourceUrl": "https://data.bls.gov/timeseries/CES3000000001",
        "updated": today,
        "yFormat": "millions",
        "yLabel": "Jobs (millions)",
        "minY": 0,
        "series": [
            {"id": "manemp", "label": "Manufacturing jobs", "color": COLORS["teal"], "data": m_pts},
        ],
        "annotations": [
            {"x": 1994, "label": "1994 NAFTA"},
            {"x": 2001, "label": "2001 China WTO"},
            {"x": 2008, "label": "2008 crash"},
        ],
    })

    # 9. food-prices-vs-cpi
    food = bls["CUUR0000SAF11"]
    f_end = min(max(food), max(cpi))
    sf = index_series(food, 2015, 2015, f_end)
    scf = index_series(cpi, 2015, 2015, f_end)
    f_gain = round(sf[-1]["y"] - 100.0)
    cf_gain = round(scf[-1]["y"] - 100.0)

    charts.append({
        "id": "food-prices-vs-cpi",
        "type": "multi-line",
        "kicker": "Food Security · Grocery Prices",
        "title": f"Grocery prices rose {f_gain}% since 2015 alongside {cf_gain}% overall inflation",
        "subtitle": f"Indexed to 2015 = 100, BLS food at home CPI vs. all items CPI (2015–{f_end})",
        "source": "U.S. Bureau of Labor Statistics (CUUR0000SAF11, CUUR0000SA0)",
        "sourceUrl": "https://data.bls.gov/timeseries/CUUR0000SAF11",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (2015 = 100)",
        "series": [
            {"id": "food", "label": "Food at home", "color": COLORS["rust"], "data": sf},
            {"id": "cpi", "label": "Overall CPI", "color": COLORS["teal"], "data": scf},
        ],
        "annotations": [
            {"x": 2020, "label": "2020 shock"},
        ],
    })

    # 12. college-tuition-vs-cpi
    t_end = min(max(tuition), max(cpi))
    st = index_series(tuition, 1985, 1985, t_end)
    sct = index_series(cpi, 1985, 1985, t_end)
    tg = round(st[-1]["y"] - 100.0)
    cg = round(sct[-1]["y"] - 100.0)

    charts.append({
        "id": "college-tuition-vs-cpi",
        "type": "divergence-area",
        "kicker": "Higher Education · Tuition Inflation",
        "title": f"College tuition surged {tg}% since 1985 — {(tg / cg):.1f}× faster than overall prices ({cg}%)",
        "subtitle": f"Indexed to 1985 = 100, BLS college tuition & fees CPI vs. all items CPI (1985–{t_end})",
        "source": "U.S. Bureau of Labor Statistics (CUUR0000SEEB01, CUUR0000SA0)",
        "sourceUrl": "https://data.bls.gov/timeseries/CUUR0000SEEB01",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (1985 = 100)",
        "gapStart": 1985,
        "gapLabel": "Tuition runaway gap",
        "series": [
            {"id": "tuition", "label": "College tuition & fees", "color": COLORS["rust"], "data": st},
            {"id": "cpi", "label": "Overall CPI", "color": COLORS["teal"], "data": sct},
        ],
    })

    # 14. gender-pay-gap-trend
    women = bls["LEU0252882800"]
    men = bls["LEU0252881900"]
    g_yrs = sorted(y for y in set(women) & set(men) if y >= 1980 and men[y] > 0)
    g_pts = [{"x": y, "y": round(100.0 * women[y] / men[y], 1)} for y in g_yrs]
    print(f"  [check] gender pay ratio: {g_pts[0]} -> {g_pts[-1]}")

    charts.append({
        "id": "gender-pay-gap-trend",
        "type": "single-area",
        "kicker": "Pay Equality · Earnings Ratio",
        "title": f"Women earned {g_pts[-1]['y']:.1f}¢ per dollar men earned in {g_yrs[-1]}, up from {g_pts[0]['y']:.1f}¢ in {g_yrs[0]}",
        "subtitle": f"Women's median usual weekly earnings as a share of men's, full-time workers ({g_yrs[0]}–{g_yrs[-1]}; y-axis starts at 50%)",
        "source": "U.S. Bureau of Labor Statistics (CPS LEU0252882800 / LEU0252881900)",
        "sourceUrl": "https://www.bls.gov/cps/earnings.htm",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "Women's / Men's (%)",
        "minY": 50,
        "series": [
            {"id": "ratio", "label": "Women's pay % of men's", "color": COLORS["teal"], "data": g_pts},
        ],
        "annotations": [
            {"x": 2001, "label": "2001: Progress slows"},
        ],
    })

    # 21. drug-medical-inflation
    rx = bls["CUUR0000SEMF01"]
    d_end = min(max(rx), max(med), max(cpi))
    s_rx = index_series(rx, 1985, 1985, d_end)
    s_m85 = index_series(med, 1985, 1985, d_end)
    s_c85 = index_series(cpi, 1985, 1985, d_end)
    rx_g = round(s_rx[-1]["y"] - 100.0)
    m_g = round(s_m85[-1]["y"] - 100.0)
    c_g = round(s_c85[-1]["y"] - 100.0)

    charts.append({
        "id": "drug-medical-inflation",
        "type": "multi-line",
        "kicker": "Healthcare Costs · Rx & Medical Prices",
        "title": f"Prescription drugs rose {rx_g}% and medical care {m_g}% since 1985 — vs. {c_g}% overall",
        "subtitle": f"Indexed to 1985 = 100, BLS CPI for prescription drugs, medical care, and all items (1985–{d_end})",
        "source": "U.S. Bureau of Labor Statistics (CUUR0000SEMF01, CUUR0000SAM, CUUR0000SA0)",
        "sourceUrl": "https://data.bls.gov/timeseries/CUUR0000SEMF01",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (1985 = 100)",
        "series": [
            {"id": "rx", "label": "Prescription drugs", "color": COLORS["rust"], "data": s_rx},
            {"id": "med", "label": "Medical care", "color": COLORS["ochre"], "data": s_m85},
            {"id": "cpi", "label": "Overall CPI", "color": COLORS["teal"], "data": s_c85},
        ],
    })

    return charts


def build_wb_charts(today: str) -> List[dict]:
    charts: List[dict] = []

    # 10. inequality-gini-peers
    gini_raw = fetch_json(
        f"https://api.worldbank.org/v2/country/{PEER_12_ISO}/indicator/SI.POV.GINI?date=2015:2024&format=json&per_page=300"
    )
    gini_best: Dict[str, Tuple[int, float]] = {}
    for row in gini_raw[1]:
        if row.get("value") is None:
            continue
        ent = SHORT_COUNTRY.get(row["country"]["value"], row["country"]["value"])
        yr = int(row["date"])
        val = float(row["value"])
        if ent not in gini_best or yr > gini_best[ent][0]:
            gini_best[ent] = (yr, val)
    gini_sorted = sorted(gini_best.items(), key=lambda kv: kv[1][1], reverse=True)
    us_gini = gini_best["United States"][1]
    peer_med = statistics.median(v[1] for k, v in gini_best.items() if k != "United States")

    charts.append({
        "id": "inequality-gini-peers",
        "type": "horizontal-bar",
        "kicker": "Inequality · Peer Democracies",
        "title": f"The U.S. has the widest income inequality ({us_gini:.1f} Gini) among peer democracies",
        "subtitle": f"World Bank Gini index (0 = perfect equality, 100 = max inequality), latest available year per country; peer median: {peer_med:.1f}",
        "source": "World Bank (SI.POV.GINI)",
        "sourceUrl": "https://data.worldbank.org/indicator/SI.POV.GINI",
        "updated": today,
        "yFormat": "decimal1",
        "referenceLine": {"value": round(peer_med, 1), "label": f"Peer median: {peer_med:.1f}"},
        "bars": [
            {
                "label": k,
                "value": round(v, 1),
                "highlight": k == "United States",
                "year": yr,
            }
            for k, (yr, v) in gini_sorted
        ],
    })

    # 26. military-spending-global
    top_mil_iso = "USA;CHN;RUS;IND;DEU;GBR;SAU;FRA;JPN;KOR;UKR"
    mil_raw = fetch_json(
        f"https://api.worldbank.org/v2/country/{top_mil_iso}/indicator/MS.MIL.XPND.CD?date=2018:2025&format=json&per_page=300"
    )
    mil_best: Dict[str, Tuple[int, float]] = {}
    for row in mil_raw[1]:
        if row.get("value") is None:
            continue
        ent = SHORT_COUNTRY.get(row["country"]["value"], row["country"]["value"])
        yr = int(row["date"])
        val = float(row["value"]) / 1e9
        if ent not in mil_best or yr > mil_best[ent][0]:
            mil_best[ent] = (yr, val)
    mil_sorted = sorted(mil_best.items(), key=lambda kv: kv[1][1], reverse=True)[:10]
    us_mil = mil_best["United States"][1]
    us_yr = mil_best["United States"][0]
    next_9 = sum(val for k, (_, val) in mil_sorted if k != "United States")
    next_9_ratio = round(us_mil / next_9, 2) if next_9 else 0

    charts.append({
        "id": "military-spending-global",
        "type": "horizontal-bar",
        "kicker": "Defense Spending · Global Comparison",
        "title": f"The U.S. spends ${us_mil:,.0f}B on defense — nearly matching the next 9 countries combined (${next_9:,.0f}B)",
        "subtitle": f"Annual military expenditure in billions of current USD, latest available year ({us_yr} for U.S.)",
        "source": "World Bank / SIPRI (MS.MIL.XPND.CD)",
        "sourceUrl": "https://data.worldbank.org/indicator/MS.MIL.XPND.CD",
        "updated": today,
        "yFormat": "currency-usd-b",
        "bars": [
            {
                "label": k,
                "value": round(val, 1),
                "highlight": k == "United States",
                "year": yr,
                "note": f"Ratio vs next 9 combined: {next_9_ratio}×" if k == "United States" else None,
            }
            for k, (yr, val) in mil_sorted
        ],
    })

    return charts


def make_peer_bar(
    chart_id: str,
    slug: str,
    col_needles: Tuple[str, ...],
    entities: set[str],
    kicker: str,
    title_fn,
    subtitle_prefix: str,
    source: str,
    source_url: str,
    y_format: str,
    today: str,
    round_digits: int = 1,
) -> dict:
    fns, rows = fetch_owid_csv(slug)
    col = find_col(fns, *col_needles)
    items = latest_by_entity(rows, col, entities)
    items.sort(key=lambda x: x[2], reverse=True)
    us_entry = next(x for x in items if x[0] == "United States")
    peer_vals = [x[2] for x in items if x[0] != "United States"]
    med = statistics.median(peer_vals)
    ref_val = round(med, round_digits)
    ref_lbl = (
        f"Peer median: {round(med):,} hrs"
        if y_format == "hours"
        else f"Peer median: {ref_val:.1f}%"
        if y_format == "percent"
        else f"Peer median: {round(med):,}"
        if y_format == "per-100k"
        else f"Peer median: {ref_val:.1f} t"
        if y_format == "tons"
        else f"Peer median: {ref_val:.1f}"
    )

    return {
        "id": chart_id,
        "type": "horizontal-bar",
        "kicker": kicker,
        "title": title_fn(us_entry[2], med, us_entry[1]),
        "subtitle": f"{subtitle_prefix} (latest year per country, U.S. {us_entry[1]})",
        "source": source,
        "sourceUrl": source_url,
        "updated": today,
        "yFormat": y_format,
        "referenceLine": {"value": ref_val, "label": ref_lbl},
        "bars": [
            {
                "label": ent,
                "value": round(val, round_digits),
                "highlight": ent == "United States",
                "year": yr,
            }
            for ent, yr, val in items
        ],
    }


def build_owid_charts(today: str) -> List[dict]:
    charts: List[dict] = []

    # 7. working-hours-peers
    charts.append(make_peer_bar(
        chart_id="working-hours-peers",
        slug="annual-working-hours-per-worker",
        col_needles=("Working hours per worker",),
        entities=PEER_12,
        kicker="Work & Leisure · Annual Hours",
        title_fn=lambda us, med, yr: f"American workers log {round(us):,} hours a year — {round(us - med):,} more than the peer median",
        subtitle_prefix="Average annual hours worked per employed person",
        source="Our World in Data (Penn World Table / Huberman & Minns)",
        source_url="https://ourworldindata.org/working-hours",
        y_format="hours",
        today=today,
        round_digits=0,
    ))

    # 11. relative-poverty-peers
    charts.append(make_peer_bar(
        chart_id="relative-poverty-peers",
        slug="relative-poverty-share-of-people-below-50-of-the-median",
        col_needles=("50% of the median", "poverty"),
        entities=PEER_12,
        kicker="Poverty & Safety Net · Peer Democracies",
        title_fn=lambda us, med, yr: f"{us:.1f}% of Americans live in relative poverty — vs. {med:.1f}% across peer democracies",
        subtitle_prefix="Share of population living below 50% of median household income",
        source="Our World in Data (LIS / OECD)",
        source_url="https://ourworldindata.org/grapher/relative-poverty-share-of-people-below-50-of-the-median",
        y_format="percent",
        today=today,
        round_digits=1,
    ))

    # 13. incarceration-rate-peers
    charts.append(make_peer_bar(
        chart_id="incarceration-rate-peers",
        slug="prison-population-rate",
        col_needles=("Prison population rate",),
        entities=PEER_12,
        kicker="Criminal Justice · Mass Incarceration",
        title_fn=lambda us, med, yr: f"The U.S. incarcerates {round(us)} per 100,000 people — {us/med:.1f}× the peer democracy median",
        subtitle_prefix="Total prison population per 100,000 residents",
        source="Our World in Data (World Prison Brief)",
        source_url="https://ourworldindata.org/grapher/prison-population-rate",
        y_format="per-100k",
        today=today,
        round_digits=0,
    ))

    # 15. maternal-mortality-peers
    charts.append(make_peer_bar(
        chart_id="maternal-mortality-peers",
        slug="maternal-mortality",
        col_needles=("Maternal mortality ratio",),
        entities=PEER_12,
        kicker="Healthcare Outcomes · Maternal Health",
        title_fn=lambda us, med, yr: f"U.S. maternal mortality ({us:.1f} per 100k births) is {us/med:.1f}× the peer median ({med:.1f})",
        subtitle_prefix="Maternal deaths per 100,000 live births",
        source="Our World in Data (WHO / UN Maternal Mortality Estimation)",
        source_url="https://ourworldindata.org/maternal-mortality",
        y_format="decimal1",
        today=today,
        round_digits=1,
    ))

    # 16. global-temperature-anomaly
    fns, rows = fetch_owid_csv("temperature-anomaly")
    tcol = find_col(fns, "Average")
    t_pts = series_for_entity(rows, tcol, "World", min_year=1880)
    base_pre = [v for y, v in series_for_entity(rows, tcol, "World", min_year=1850) if 1850 <= y <= 1900]
    mean_base = sum(base_pre) / len(base_pre) if base_pre else 0
    baseline_lbl = "pre-industrial levels (1850–1900)" if abs(mean_base) < 0.08 else "historical baseline"
    last_ty, last_tv = t_pts[-1]

    charts.append({
        "id": "global-temperature-anomaly",
        "type": "single-area",
        "kicker": "Climate Change · Global Surface Temperature",
        "title": f"Global temperatures hit +{last_tv:.2f}°C above {baseline_lbl} in {last_ty}",
        "subtitle": f"Annual global average land & sea surface temperature anomaly relative to {baseline_lbl} (1880–{last_ty})",
        "source": "Our World in Data (HadCRUT5 / Met Office Hadley Centre)",
        "sourceUrl": "https://ourworldindata.org/grapher/temperature-anomaly",
        "updated": today,
        "yFormat": "temp-c",
        "yLabel": "Anomaly (°C)",
        "zeroLine": True,
        "series": [
            {"id": "temp", "label": "Global anomaly", "color": COLORS["rust"], "data": [{"x": y, "y": round(v, 2)} for y, v in t_pts]},
        ],
        "annotations": [
            {"x": 1980, "label": "1980: Acceleration"},
            {"x": 2015, "label": "2015 Paris"},
        ],
    })

    # 17. co2-per-capita-peers
    co2_entities = set(PEER_12) | {"China"}
    charts.append(make_peer_bar(
        chart_id="co2-per-capita-peers",
        slug="co-emissions-per-capita",
        col_needles=("CO₂ emissions per capita", "CO2 emissions per capita"),
        entities=co2_entities,
        kicker="Climate & Carbon Tax · Per-Capita Emissions",
        title_fn=lambda us, med, yr: f"Each American emits {us:.1f} metric tons of CO₂ yearly — vs. {med:.1f} tons peer median",
        subtitle_prefix="Annual territorial CO₂ emissions from fossil fuels & industry per person (tonnes)",
        source="Our World in Data (Global Carbon Budget)",
        source_url="https://ourworldindata.org/co2-emissions",
        y_format="tons",
        today=today,
        round_digits=1,
    ))

    # 18. us-electricity-mix
    fns, rows = fetch_owid_csv("share-elec-by-source")
    coal_c = find_col(fns, "Coal")
    gas_c = find_col(fns, "Gas")
    nuc_c = find_col(fns, "Nuclear")
    wind_c = find_col(fns, "Wind")
    sol_c = find_col(fns, "Solar")
    s_coal, s_gas, s_nuc, s_ws = [], [], [], []
    for r in rows:
        if r.get("Entity") != "United States":
            continue
        yr = int(r["Year"])
        if yr < 1985:
            continue
        try:
            c_v = float(r[coal_c] or 0)
            g_v = float(r[gas_c] or 0)
            n_v = float(r[nuc_c] or 0)
            ws_v = float(r[wind_c] or 0) + float(r[sol_c] or 0)
        except ValueError:
            continue
        s_coal.append({"x": yr, "y": round(c_v, 1)})
        s_gas.append({"x": yr, "y": round(g_v, 1)})
        s_nuc.append({"x": yr, "y": round(n_v, 1)})
        s_ws.append({"x": yr, "y": round(ws_v, 1)})
    s_coal.sort(key=lambda d: d["x"])
    s_gas.sort(key=lambda d: d["x"])
    s_nuc.sort(key=lambda d: d["x"])
    s_ws.sort(key=lambda d: d["x"])
    el_end = s_gas[-1]["x"]

    charts.append({
        "id": "us-electricity-mix",
        "type": "multi-line",
        "kicker": "Energy Transition · U.S. Power Grid",
        "title": f"Wind & solar reached {s_ws[-1]['y']:.1f}% of U.S. electricity in {el_end} as coal fell to {s_coal[-1]['y']:.1f}%",
        "subtitle": f"Share of U.S. electricity generation by source (1985–{el_end}); gas supplies {s_gas[-1]['y']:.1f}% and nuclear {s_nuc[-1]['y']:.1f}%",
        "source": "Our World in Data (Ember / Energy Institute)",
        "sourceUrl": "https://ourworldindata.org/electricity-mix",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% of electricity",
        "minY": 0,
        "series": [
            {"id": "gas", "label": "Natural gas", "color": COLORS["ochre"], "data": s_gas},
            {"id": "nuclear", "label": "Nuclear", "color": COLORS["slate"], "data": s_nuc},
            {"id": "wind_solar", "label": "Wind + solar", "color": COLORS["teal"], "data": s_ws},
            {"id": "coal", "label": "Coal", "color": COLORS["navy"], "data": s_coal},
        ],
    })

    # 19. clean-energy-cost-drop
    fns, rows = fetch_owid_csv("levelized-cost-of-energy")
    sol_lc = find_col(fns, "Solar photovoltaic")
    on_lc = find_col(fns, "Onshore wind")
    off_lc = find_col(fns, "Offshore wind")
    pts_sol = [{"x": y, "y": round(v, 3)} for y, v in series_for_entity(rows, sol_lc, "World", 2010)]
    pts_on = [{"x": y, "y": round(v, 3)} for y, v in series_for_entity(rows, on_lc, "World", 2010)]
    pts_off = [{"x": y, "y": round(v, 3)} for y, v in series_for_entity(rows, off_lc, "World", 2010)]
    sol_drop = round(100.0 * (1.0 - pts_sol[-1]["y"] / pts_sol[0]["y"]))
    lc_end = pts_sol[-1]["x"]

    charts.append({
        "id": "clean-energy-cost-drop",
        "type": "multi-line",
        "kicker": "Clean Energy · Cost Collapse",
        "title": f"Solar power costs plunged {sol_drop}% since 2010 — making clean energy the cheapest power",
        "subtitle": f"Global weighted-average levelized cost of electricity (USD per kWh, 2010–{lc_end})",
        "source": "Our World in Data (IRENA Renewable Power Generation Costs)",
        "sourceUrl": "https://ourworldindata.org/grapher/levelized-cost-of-energy",
        "updated": today,
        "yFormat": "cents-kwh",
        "yLabel": "USD / kWh",
        "minY": 0,
        "series": [
            {"id": "solar", "label": "Solar PV", "color": COLORS["rust"], "data": pts_sol},
            {"id": "offshore", "label": "Offshore wind", "color": COLORS["ochre"], "data": pts_off},
            {"id": "onshore", "label": "Onshore wind", "color": COLORS["teal"], "data": pts_on},
        ],
    })

    # 20. biodiversity-living-planet
    fns, rows = fetch_owid_csv("global-living-planet-index")
    lpi_col = find_col(fns, "Central estimate")
    lpi_raw = series_for_entity(rows, lpi_col, "World", min_year=1970)
    scale = 100.0 if lpi_raw and lpi_raw[0][1] <= 2.0 else 1.0
    lpi_pts = [(y, round(v * scale, 1)) for y, v in lpi_raw]
    lpi_drop = round(100.0 - lpi_pts[-1][1])
    lpi_end = lpi_pts[-1][0]

    charts.append({
        "id": "biodiversity-living-planet",
        "type": "single-area",
        "kicker": "Biodiversity · Wildlife Populations",
        "title": f"Monitored global wildlife populations fell {lpi_drop}% since 1970",
        "subtitle": f"WWF Living Planet Index, relative abundance of vertebrate populations (1970 = 100, 1970–{lpi_end})",
        "source": "Our World in Data (WWF & Zoological Society of London)",
        "sourceUrl": "https://ourworldindata.org/grapher/global-living-planet-index",
        "updated": today,
        "yFormat": "index",
        "yLabel": "Index (1970 = 100)",
        "minY": 0,
        "series": [
            {"id": "lpi", "label": "Living Planet Index", "color": COLORS["rust"], "data": [{"x": y, "y": v} for y, v in lpi_pts]},
        ],
    })

    # 22. us-overdose-crisis
    fns, rows = fetch_owid_csv("drug-overdose-death-rates")
    any_op = find_col(fns, "Any opioids")
    syn_op = find_col(fns, "Synthetic opioids")
    rx_op = find_col(fns, "Prescription opioids")
    her_op = find_col(fns, "Heroin")
    p_any = [{"x": y, "y": round(v, 1)} for y, v in series_for_entity(rows, any_op, "United States", 1999)]
    p_syn = [{"x": y, "y": round(v, 1)} for y, v in series_for_entity(rows, syn_op, "United States", 1999)]
    p_rx = [{"x": y, "y": round(v, 1)} for y, v in series_for_entity(rows, rx_op, "United States", 1999)]
    p_her = [{"x": y, "y": round(v, 1)} for y, v in series_for_entity(rows, her_op, "United States", 1999)]
    od_end = p_any[-1]["x"]

    charts.append({
        "id": "us-overdose-crisis",
        "type": "multi-line",
        "kicker": "Mental Health & Addiction · Opioid Crisis",
        "title": f"Synthetic opioids (mostly fentanyl) drove U.S. opioid death rates to {p_any[-1]['y']:.1f} per 100k in {od_end}",
        "subtitle": f"U.S. age-adjusted drug overdose death rates per 100,000 population by opioid type (1999–{od_end})",
        "source": "Our World in Data (CDC WONDER)",
        "sourceUrl": "https://ourworldindata.org/grapher/drug-overdose-death-rates",
        "updated": today,
        "yFormat": "decimal1",
        "yLabel": "Deaths per 100k",
        "minY": 0,
        "series": [
            {"id": "any", "label": "Any opioids", "color": COLORS["navy"], "data": p_any},
            {"id": "synth", "label": "Synthetic / fentanyl", "color": COLORS["rust"], "data": p_syn},
            {"id": "rx", "label": "Prescription opioids", "color": COLORS["ochre"], "data": p_rx},
            {"id": "heroin", "label": "Heroin", "color": COLORS["teal"], "data": p_her},
        ],
    })

    # 23. voter-turnout-peers
    charts.append(make_peer_bar(
        chart_id="voter-turnout-peers",
        slug="voter-turnout-of-voting-age-population",
        col_needles=("Voter turnout of voting-age population",),
        entities=PEER_12,
        kicker="Political Reform · Democratic Participation",
        title_fn=lambda us, med, yr: f"U.S. voting-age turnout ({us:.1f}%) trails the peer democracy median ({med:.1f}%)",
        subtitle_prefix="Share of voting-age population casting ballots in national elections",
        source="Our World in Data (International IDEA)",
        source_url="https://ourworldindata.org/grapher/voter-turnout-of-voting-age-population",
        y_format="percent",
        today=today,
        round_digits=1,
    ))

    # 24. rd-spending-peers
    fns, rows = fetch_owid_csv("research-and-development-expenditure-of-gdp")
    rd_col = find_col(fns, "Research and development")
    rd_defs = [
        ("South Korea", "korea", COLORS["ochre"]),
        ("United States", "usa", COLORS["rust"]),
        ("Japan", "japan", COLORS["navy"]),
        ("Germany", "germany", COLORS["slate"]),
        ("China", "china", COLORS["teal"]),
    ]
    rd_series = []
    for ent, sid, col in rd_defs:
        pts = [{"x": y, "y": round(v, 2)} for y, v in series_for_entity(rows, rd_col, ent, 1996)]
        if pts:
            rd_series.append({"id": sid, "label": ent, "color": col, "data": pts})
    cn_last = next(s["data"][-1] for s in rd_series if s["id"] == "china")
    us_last = next(s["data"][-1] for s in rd_series if s["id"] == "usa")

    charts.append({
        "id": "rd-spending-peers",
        "type": "multi-line",
        "kicker": "Technology & Science · R&D Investment",
        "title": f"China's R&D share surged to {cn_last['y']:.2f}% of GDP as the U.S. stands at {us_last['y']:.2f}%",
        "subtitle": f"Gross domestic spending on research & development as % of GDP (1996–{max(us_last['x'], cn_last['x'])})",
        "source": "Our World in Data (UNESCO / World Bank)",
        "sourceUrl": "https://ourworldindata.org/grapher/research-and-development-expenditure-of-gdp",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% of GDP",
        "minY": 0,
        "series": rd_series,
    })

    # 25. broadband-penetration-peers
    charts.append(make_peer_bar(
        chart_id="broadband-penetration-peers",
        slug="fixed-broadband-subscriptions-per-100-people",
        col_needles=("Fixed broadband subscriptions",),
        entities=PEER_12,
        kicker="Infrastructure · Broadband Access",
        title_fn=lambda us, med, yr: (
            f"U.S. fixed broadband adoption ({us:.1f} per 100) {'trails' if us < med else 'compares to'} the peer median ({med:.1f})"
        ),
        subtitle_prefix="Fixed broadband subscriptions per 100 inhabitants",
        source="Our World in Data (ITU / World Bank)",
        source_url="https://ourworldindata.org/grapher/fixed-broadband-subscriptions-per-100-people",
        y_format="decimal1",
        today=today,
        round_digits=1,
    ))

    # 27. nuclear-warheads-history
    fns, rows = fetch_owid_csv("nuclear-warhead-stockpiles-lines")
    nw_col = find_col(fns, "Number of nuclear warheads")
    nw_defs = [
        ("Russia", "russia", "Russia / USSR", COLORS["ochre"]),
        ("United States", "usa", "United States", COLORS["rust"]),
        ("China", "china", "China", COLORS["teal"]),
        ("France", "france", "France", COLORS["slate"]),
        ("United Kingdom", "uk", "United Kingdom", COLORS["navy"]),
    ]
    nw_series = []
    for ent, sid, lbl, col in nw_defs:
        pts = [{"x": y, "y": round(v)} for y, v in series_for_entity(rows, nw_col, ent, 1950)]
        if pts:
            nw_series.append({"id": sid, "label": lbl, "color": col, "data": pts})
    ru_l = next(s["data"][-1] for s in nw_series if s["id"] == "russia")
    us_l = next(s["data"][-1] for s in nw_series if s["id"] == "usa")
    nw_yr = max(ru_l["x"], us_l["x"])

    charts.append({
        "id": "nuclear-warheads-history",
        "type": "multi-line",
        "kicker": "Foreign Policy · Nuclear Proliferation",
        "title": f"Russia ({ru_l['y']:,}) and the U.S. ({us_l['y']:,}) still hold the vast majority of nuclear warheads",
        "subtitle": f"Estimated total nuclear warhead stockpiles by country, including retired warheads awaiting dismantlement (1950–{nw_yr})",
        "source": "Our World in Data (Federation of American Scientists)",
        "sourceUrl": "https://ourworldindata.org/nuclear-weapons",
        "updated": today,
        "yFormat": "number",
        "yLabel": "Warheads",
        "minY": 0,
        "series": nw_series,
    })

    return charts


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    print("Fetching BLS Public API v1 (5 decade batches)...")
    bls = fetch_all_bls()

    all_charts: List[dict] = []
    print("Building Treasury Fiscal Data charts...")
    all_charts.extend(build_treasury_charts(today))

    print("Building BLS charts...")
    all_charts.extend(build_bls_charts(bls, today))

    print("Building World Bank charts...")
    all_charts.extend(build_wb_charts(today))

    print("Building OWID charts...")
    all_charts.extend(build_owid_charts(today))

    for c in all_charts:
        write_chart(c)
    print(f"Done. Wrote {len(all_charts)} policy chart JSONs.")


if __name__ == "__main__":
    main()
