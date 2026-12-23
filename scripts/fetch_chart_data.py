#!/usr/bin/env python3
"""Fetch live primary public data from FRED (Federal Reserve / BLS) and
Our World in Data (OECD / WHO) to build publication-grade JSON datasets
under static/data/charts/ for the UPP Editorial Chart Kit.
"""

from __future__ import annotations

import csv
import io
import json
import statistics
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "static" / "data" / "charts"
UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; open-data)"

COLORS = {
    "navy": "#102b3a",
    "teal": "#1d6576",
    "rust": "#b84a39",
    "ochre": "#c78d2f",
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_fred_series(series_id: str) -> List[Tuple[str, float]]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    raw = fetch_text(url)
    rows: List[Tuple[str, float]] = []
    reader = csv.reader(io.StringIO(raw))
    next(reader, None)  # header
    for r in reader:
        if len(r) < 2 or r[1] in ("", "."):
            continue
        try:
            rows.append((r[0], float(r[1])))
        except ValueError:
            continue
    return rows


def annual_averages(rows: List[Tuple[str, float]]) -> Dict[int, float]:
    buckets: Dict[int, List[float]] = defaultdict(list)
    for dt, val in rows:
        yr = int(dt[:4])
        buckets[yr].append(val)
    return {yr: sum(vs) / len(vs) for yr, vs in sorted(buckets.items())}


def build_productivity_vs_pay(today_str: str) -> dict:
    prod_a = annual_averages(fetch_fred_series("OPHNFB"))
    wage_a = annual_averages(fetch_fred_series("AHETPI"))
    cpi_a = annual_averages(fetch_fred_series("CPIAUCSL"))

    years = sorted(y for y in set(prod_a) & set(wage_a) & set(cpi_a) if 1964 <= y <= 2026)
    base_year = 1979
    base_prod = prod_a[base_year]
    base_real_wage = wage_a[base_year] / cpi_a[base_year]

    prod_pts = []
    wage_pts = []
    for y in years:
        p_idx = round((prod_a[y] / base_prod) * 100.0, 1)
        w_idx = round(((wage_a[y] / cpi_a[y]) / base_real_wage) * 100.0, 1)
        prod_pts.append({"x": y, "y": p_idx})
        wage_pts.append({"x": y, "y": w_idx})

    last_y = years[-1]
    p_gain = round(prod_pts[-1]["y"] - 100.0)
    w_gain = round(wage_pts[-1]["y"] - 100.0)

    return {
        "id": "productivity-vs-pay",
        "type": "divergence-area",
        "kicker": "Income Inequality · Surplus Extraction",
        "title": f"Productivity rose {p_gain}% since 1979 while typical pay rose just {w_gain}%",
        "subtitle": f"Indexed to 1979 = 100, nonfarm output per hour vs. real production & nonsupervisory hourly pay ({years[0]}–{last_y})",
        "source": "FRED (BLS Series OPHNFB, AHETPI, CPIAUCSL)",
        "sourceUrl": "https://fred.stlouisfed.org/series/OPHNFB",
        "updated": today_str,
        "yFormat": "index",
        "yLabel": "Index (1979 = 100)",
        "gapStart": 1979,
        "gapLabel": "Where the surplus went",
        "series": [
            {"id": "productivity", "label": "Productivity", "color": COLORS["rust"], "data": prod_pts},
            {"id": "pay", "label": "Typical worker pay (real)", "color": COLORS["teal"], "data": wage_pts},
        ],
        "annotations": [
            {"x": 1979, "label": "1979: Pay decouples"},
        ],
    }


def build_wealth_share(today_str: str) -> dict:
    top1 = dict(fetch_fred_series("WFRBST01134"))
    top01 = dict(fetch_fred_series("WFRBSTP1300"))
    bot50 = dict(fetch_fred_series("WFRBSB50215"))

    # Use annual average or Q3/latest quarterly points plotted cleanly by decimal year
    dates = sorted(set(top1) & set(top01) & set(bot50))

    def to_year(dt: str) -> float:
        y = int(dt[:4])
        m = int(dt[5:7])
        return round(y + (m - 1) / 12.0, 2)

    s_top1 = [{"x": to_year(d), "label": d[:7], "y": round(top1[d], 2)} for d in dates]
    s_top01 = [{"x": to_year(d), "label": d[:7], "y": round(top01[d], 2)} for d in dates]
    s_bot50 = [{"x": to_year(d), "label": d[:7], "y": round(bot50[d], 2)} for d in dates]

    last_t01 = s_top01[-1]["y"]
    last_b50 = s_bot50[-1]["y"]
    last_t1 = s_top1[-1]["y"]
    ratio = round(last_t01 / last_b50, 1) if last_b50 > 0 else 0
    last_dt = dates[-1][:7]

    return {
        "id": "wealth-share-top-vs-bottom",
        "type": "multi-line",
        "kicker": "Wealth Concentration · Federal Reserve DFA",
        "title": f"The top 0.1% holds {last_t01:.1f}% of U.S. wealth — {ratio}× the entire bottom half ({last_b50:.1f}%)",
        "subtitle": f"Share of total U.S. household net worth, quarterly (1989–{last_dt}); top 1% now holds {last_t1:.1f}%",
        "source": "Federal Reserve Distributional Financial Accounts via FRED (WFRBST01134, WFRBSTP1300, WFRBSB50215)",
        "sourceUrl": "https://fred.stlouisfed.org/series/WFRBSTP1300",
        "updated": today_str,
        "yFormat": "percent",
        "yLabel": "% of total net worth",
        "series": [
            {"id": "top1", "label": "Top 1%", "color": COLORS["rust"], "data": s_top1},
            {"id": "top01", "label": "Top 0.1%", "color": COLORS["ochre"], "data": s_top01},
            {"id": "bot50", "label": "Bottom 50%", "color": COLORS["teal"], "data": s_bot50},
        ],
        "annotations": [
            {"x": 2001.5, "label": "2001 Bush tax cuts"},
            {"x": 2017.9, "label": "2017 TCJA"},
        ],
    }


def build_housing_vs_wages(today_str: str) -> dict:
    homes_a = annual_averages(fetch_fred_series("CSUSHPINSA"))
    earn_a = annual_averages(fetch_fred_series("LES1252881500Q"))

    years = sorted(y for y in set(homes_a) & set(earn_a) if 2000 <= y <= 2026)
    base_y = 2000
    h_pts = [{"x": y, "y": round((homes_a[y] / homes_a[base_y]) * 100.0, 1)} for y in years]
    e_pts = [{"x": y, "y": round((earn_a[y] / earn_a[base_y]) * 100.0, 1)} for y in years]

    h_gain = round(h_pts[-1]["y"] - 100.0)
    e_gain = round(e_pts[-1]["y"] - 100.0)

    return {
        "id": "housing-vs-wages",
        "type": "divergence-area",
        "kicker": "Housing Affordability · Speculation Gap",
        "title": f"U.S. home prices surged {h_gain}% since 2000 while median earnings grew {e_gain}%",
        "subtitle": f"Indexed to 2000 = 100, nominal S&P Case-Shiller U.S. home prices vs. median weekly earnings ({years[0]}–{years[-1]})",
        "source": "FRED (Case-Shiller CSUSHPINSA & BLS LES1252881500Q)",
        "sourceUrl": "https://fred.stlouisfed.org/series/CSUSHPINSA",
        "updated": today_str,
        "yFormat": "index",
        "yLabel": "Index (2000 = 100)",
        "gapStart": 2000,
        "gapLabel": "Affordability gap",
        "series": [
            {"id": "homes", "label": "U.S. home prices", "color": COLORS["rust"], "data": h_pts},
            {"id": "earnings", "label": "Median worker earnings", "color": COLORS["teal"], "data": e_pts},
        ],
        "annotations": [
            {"x": 2008, "label": "2008 crash"},
            {"x": 2020, "label": "2020 surge"},
        ],
    }


def build_healthcare_outlier(today_str: str) -> dict:
    url = "https://ourworldindata.org/grapher/life-expectancy-vs-health-expenditure.csv"
    raw = fetch_text(url)
    peers = {
        "United States", "Japan", "Switzerland", "South Korea", "Spain",
        "Australia", "Sweden", "Norway", "France", "Italy",
        "Canada", "Netherlands", "Germany", "United Kingdom", "Denmark",
    }
    reader = csv.DictReader(io.StringIO(raw))
    fieldnames = reader.fieldnames or []
    le_col = next(c for c in fieldnames if "life expectancy" in c.lower())
    he_col = next(c for c in fieldnames if "health expenditure" in c.lower())

    latest_by_country: Dict[str, Tuple[int, float, float]] = {}
    for row in reader:
        ent = row.get("Entity", "")
        if ent not in peers:
            continue
        le_s = (row.get(le_col) or "").strip()
        he_s = (row.get(he_col) or "").strip()
        if not le_s or not he_s:
            continue
        try:
            yr = int(row["Year"])
            le = float(le_s)
            he = float(he_s)
        except ValueError:
            continue
        if ent not in latest_by_country or yr > latest_by_country[ent][0]:
            latest_by_country[ent] = (yr, he, le)

    points = []
    peer_spends = []
    peer_lives = []
    for ent, (yr, he, le) in sorted(latest_by_country.items()):
        is_us = ent == "United States"
        points.append({
            "label": ent,
            "x": round(he),
            "y": round(le, 1),
            "year": yr,
            "highlight": is_us,
        })
        if not is_us:
            peer_spends.append(he)
            peer_lives.append(le)

    us_pt = next(p for p in points if p["highlight"])
    med_spend = round(statistics.median(peer_spends))
    med_life = round(statistics.median(peer_lives), 1)
    years_common = max(p["year"] for p in points)

    return {
        "id": "healthcare-spend-vs-life",
        "type": "scatter-outlier",
        "kicker": "Healthcare · Global Outlier",
        "title": f"The U.S. spends ${us_pt['x']:,} per person for {us_pt['y']} years of life — trailing every peer democracy",
        "subtitle": f"Health expenditure per capita (USD, PPP-adjusted) vs. life expectancy at birth ({years_common}); peer median: ${med_spend:,} & {med_life} yrs",
        "source": "Our World in Data (WHO Global Health Expenditure & UN WPP)",
        "sourceUrl": "https://ourworldindata.org/grapher/life-expectancy-vs-health-expenditure",
        "updated": today_str,
        "xLabel": "Health spending per capita (USD, PPP)",
        "yLabel": "Life expectancy (years)",
        "medianX": med_spend,
        "medianY": med_life,
        "points": points,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    builders = [
        build_productivity_vs_pay,
        build_wealth_share,
        build_housing_vs_wages,
        build_healthcare_outlier,
    ]
    for fn in builders:
        chart = fn(today_str)
        out_p = OUT_DIR / f"{chart['id']}.json"
        out_p.write_text(json.dumps(chart, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {out_p.relative_to(ROOT)} | {chart['title']}")


if __name__ == "__main__":
    main()
