#!/usr/bin/env python3
"""Fetch 35 additional live-sourced thematic charts from Our World in Data,
World Bank API v2, and existing verified BLS CPI data (college-tuition-vs-cpi.json)
to reach 66 total thematic charts under static/data/charts/.

Does NOT touch the 31 existing pilot / Wave 1 JSON files.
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
from typing import Callable, Dict, List, Optional, Tuple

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

SHORT_COUNTRY = {
    "Russian Federation": "Russia",
    "Korea, Rep.": "South Korea",
    "Congo, Dem. Rep.": "DR Congo",
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_json(url: str) -> dict | list:
    return json.loads(fetch_text(url))


def fetch_owid(slug: str) -> Tuple[List[str], List[dict]]:
    raw = fetch_text(f"https://ourworldindata.org/grapher/{slug}.csv")
    reader = csv.DictReader(io.StringIO(raw))
    return list(reader.fieldnames or []), list(reader)


def find_col(fns: List[str], *needles: str) -> str:
    for n in needles:
        nl = n.lower()
        for f in fns:
            if nl in f.lower():
                return f
    raise KeyError(f"No column matching {needles} in {fns}")


def entity_series(rows: List[dict], col: str, entity: str, min_year: int = 0, scale: float = 1.0, digits: int = 2) -> List[dict]:
    pts: List[Tuple[int, float]] = []
    for r in rows:
        if r.get("Entity") != entity:
            continue
        vs = (r.get(col) or "").strip()
        if not vs:
            continue
        try:
            yr = int(r["Year"])
            v = float(vs) * scale
        except ValueError:
            continue
        if yr >= min_year and math.isfinite(v):
            pts.append((yr, round(v, digits)))
    pts.sort(key=lambda x: x[0])
    return [{"x": y, "y": v} for y, v in pts]


def latest_by_entity(rows: List[dict], col: str, entities: set[str], scale: float = 1.0) -> List[Tuple[str, int, float]]:
    best: Dict[str, Tuple[int, float]] = {}
    for r in rows:
        ent = r.get("Entity", "")
        if ent not in entities:
            continue
        vs = (r.get(col) or "").strip()
        if not vs:
            continue
        try:
            yr = int(r["Year"])
            v = float(vs) * scale
        except ValueError:
            continue
        if not math.isfinite(v):
            continue
        if ent not in best or yr > best[ent][0]:
            best[ent] = (yr, v)
    return [(ent, yr, val) for ent, (yr, val) in best.items()]


def peer_bar(
    chart_id: str,
    slug: str,
    col_needles: Tuple[str, ...],
    entities: set[str],
    kicker: str,
    title_fn: Callable[[float, float, int], str],
    subtitle_prefix: str,
    source: str,
    source_url: str,
    y_format: str,
    today: str,
    scale: float = 1.0,
    digits: int = 1,
    ref_suffix: str = "",
) -> dict:
    fns, rows = fetch_owid(slug)
    col = find_col(fns, *col_needles)
    items = latest_by_entity(rows, col, entities, scale=scale)
    items.sort(key=lambda x: x[2], reverse=True)
    us = next(x for x in items if x[0] == "United States")
    peers = [x[2] for x in items if x[0] != "United States"]
    med = statistics.median(peers)
    ref_val = round(med, digits)
    fmt_med = f"{ref_val:.{digits}f}{ref_suffix}"
    return {
        "id": chart_id,
        "type": "horizontal-bar",
        "kicker": kicker,
        "title": title_fn(us[2], med, us[1]),
        "subtitle": f"{subtitle_prefix} (latest year per country; U.S. {us[1]})",
        "source": source,
        "sourceUrl": source_url,
        "updated": today,
        "yFormat": y_format,
        "referenceLine": {"value": ref_val, "label": f"Peer median: {fmt_med}"},
        "bars": [
            {
                "label": ent,
                "value": round(val, digits),
                "highlight": ent == "United States",
                "year": yr,
            }
            for ent, yr, val in items
        ],
    }


def write_chart(c: dict) -> None:
    p = OUT_DIR / f"{c['id']}.json"
    p.write_text(json.dumps(c, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {p.name:42s} | {c['title']}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    charts: List[dict] = []

    # 1. liberal-democracy-us-peers
    fns, rows = fetch_owid("liberal-democracy-index")
    col = find_col(fns, "Liberal democracy index")
    defs = [
        ("Sweden", "sweden", COLORS["teal"]),
        ("Germany", "germany", COLORS["navy"]),
        ("Japan", "japan", COLORS["slate"]),
        ("United States", "usa", COLORS["rust"]),
        ("Hungary", "hungary", COLORS["ochre"]),
        ("World", "world", "#7f8c8d"),
    ]
    ser = []
    for ent, sid, c in defs:
        pts = entity_series(rows, col, ent, 1975, digits=2)
        if pts:
            ser.append({"id": sid, "label": ent, "color": c, "data": pts})
    us_l = next(s["data"][-1] for s in ser if s["id"] == "usa")
    se_l = next(s["data"][-1] for s in ser if s["id"] == "sweden")
    charts.append({
        "id": "liberal-democracy-us-peers",
        "type": "multi-line",
        "kicker": "Democratic Health · V-Dem Index",
        "title": f"U.S. liberal democracy ({us_l['y']:.2f}) trails peer democracies like Sweden ({se_l['y']:.2f})",
        "subtitle": f"V-Dem Liberal Democracy Index (0–1 scale, higher = stronger checks, rights & rule of law; 1975–{us_l['x']})",
        "source": "Our World in Data (V-Dem Institute)",
        "sourceUrl": "https://ourworldindata.org/grapher/liberal-democracy-index",
        "updated": today,
        "yFormat": "score",
        "yLabel": "Index (0–1)",
        "minY": 0,
        "series": ser,
    })

    # 2. global-democracy-trend (reusing lib rows + electoral rows)
    efns, erows = fetch_owid("electoral-democracy-index")
    ecol = find_col(efns, "Electoral democracy index")
    e_wld = entity_series(erows, ecol, "World", 1950, digits=2)
    l_wld = entity_series(rows, col, "World", 1950, digits=2)
    peak_e = max(e_wld, key=lambda d: d["y"])
    charts.append({
        "id": "global-democracy-trend",
        "type": "multi-line",
        "kicker": "Global Order · Democracy vs. Backsliding",
        "title": f"Global electoral democracy peaked at {peak_e['y']:.2f} ({peak_e['x']}) and sits at {e_wld[-1]['y']:.2f} in {e_wld[-1]['x']}",
        "subtitle": f"World average V-Dem Electoral and Liberal Democracy indices (0–1 scale, 1950–{e_wld[-1]['x']})",
        "source": "Our World in Data (V-Dem Institute)",
        "sourceUrl": "https://ourworldindata.org/grapher/electoral-democracy-index",
        "updated": today,
        "yFormat": "score",
        "yLabel": "Index (0–1)",
        "minY": 0,
        "series": [
            {"id": "electoral", "label": "Electoral democracy", "color": COLORS["teal"], "data": e_wld},
            {"id": "liberal", "label": "Liberal democracy", "color": COLORS["rust"], "data": l_wld},
        ],
    })

    # 3. political-corruption-peers
    charts.append(peer_bar(
        "political-corruption-peers",
        "corruption-perception-index",
        ("Corruption Perceptions Index",),
        PEER_12,
        "Anti-Corruption · Public Integrity",
        lambda us, med, yr: f"U.S. corruption score ({round(us)}/100) lags peer democracies (median {round(med)}/100)",
        "Transparency International Corruption Perceptions Index (0 = most corrupt, 100 = cleanest)",
        "Our World in Data (Transparency International)",
        "https://ourworldindata.org/grapher/corruption-perception-index",
        "number",
        today,
        digits=0,
    ))

    # 4. homicide-rate-peers
    charts.append(peer_bar(
        "homicide-rate-peers",
        "homicide-rate-unodc",
        ("Homicide rate",),
        PEER_12,
        "Public Safety · Violent Crime",
        lambda us, med, yr: f"The U.S. homicide rate ({us:.1f} per 100k) is {us/med:.1f}× the peer democracy median ({med:.1f})",
        "Intentional homicides per 100,000 inhabitants",
        "Our World in Data (UNODC)",
        "https://ourworldindata.org/grapher/homicide-rate-unodc",
        "decimal1",
        today,
        digits=1,
    ))

    # 5. suicide-rate-trend
    fns, rows = fetch_owid("suicide-rate-who-mdb")
    col = find_col(fns, "self-inflicted injuries")
    sdefs = [
        ("United States", "usa", COLORS["rust"]),
        ("Japan", "japan", COLORS["navy"]),
        ("Canada", "canada", COLORS["ochre"]),
        ("Germany", "germany", COLORS["slate"]),
        ("United Kingdom", "uk", COLORS["teal"]),
    ]
    sser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1980, digits=1)} for ent, sid, c in sdefs]
    sser = [s for s in sser if s["data"]]
    us_s = next(s["data"][-1] for s in sser if s["id"] == "usa")
    charts.append({
        "id": "suicide-rate-trend",
        "type": "multi-line",
        "kicker": "Mental Health · Deaths of Despair",
        "title": f"U.S. suicide rates reached {us_s['y']:.1f} per 100k in {us_s['x']} — diverging from peer democracies",
        "subtitle": f"Age-standardized death rate from self-inflicted injuries per 100,000 people (1980–{us_s['x']})",
        "source": "Our World in Data (WHO Mortality Database)",
        "sourceUrl": "https://ourworldindata.org/grapher/suicide-rate-who-mdb",
        "updated": today,
        "yFormat": "decimal1",
        "yLabel": "Deaths per 100k",
        "minY": 0,
        "series": sser,
    })

    # 6. infant-mortality-peers (OWID CSV is % of live births -> x10 for per 1,000)
    charts.append(peer_bar(
        "infant-mortality-peers",
        "infant-mortality",
        ("Infant mortality rate",),
        PEER_12,
        "Health Outcomes · Infant Survival",
        lambda us, med, yr: f"U.S. infant mortality ({us:.1f} per 1,000 births) is {us/med:.1f}× the peer median ({med:.1f})",
        "Infant deaths per 1,000 live births",
        "Our World in Data (UN Inter-agency Group for Child Mortality Estimation)",
        "https://ourworldindata.org/grapher/infant-mortality",
        "decimal1",
        today,
        scale=10.0,
        digits=1,
    ))

    # 7. global-child-mortality-collapse
    fns, rows = fetch_owid("child-mortality")
    col = find_col(fns, "Under-five mortality")
    cm_pts = entity_series(rows, col, "World", 1950, digits=2)
    drop_pct = round(100.0 * (1.0 - cm_pts[-1]["y"] / cm_pts[0]["y"]))
    charts.append({
        "id": "global-child-mortality-collapse",
        "type": "single-area",
        "kicker": "Global Progress · Child Survival",
        "title": f"Global child mortality fell {drop_pct}% since 1950 ({cm_pts[0]['y']:.1f}% to {cm_pts[-1]['y']:.1f}%)",
        "subtitle": f"Share of newborns dying before age five, worldwide (1950–{cm_pts[-1]['x']})",
        "source": "Our World in Data (UN IGME)",
        "sourceUrl": "https://ourworldindata.org/child-mortality",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% dying before age 5",
        "minY": 0,
        "series": [{"id": "cm", "label": "Global child mortality", "color": COLORS["teal"], "data": cm_pts}],
    })

    # 8. global-life-expectancy-rise
    fns, rows = fetch_owid("life-expectancy")
    col = find_col(fns, "Life expectancy")
    ldefs = [
        ("Japan", "japan", COLORS["teal"]),
        ("South Korea", "korea", COLORS["ochre"]),
        ("Germany", "germany", COLORS["navy"]),
        ("United States", "usa", COLORS["rust"]),
        ("World", "world", COLORS["slate"]),
    ]
    lser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1950, digits=1)} for ent, sid, c in ldefs]
    w0 = next(s["data"][0] for s in lser if s["id"] == "world")
    w1 = next(s["data"][-1] for s in lser if s["id"] == "world")
    charts.append({
        "id": "global-life-expectancy-rise",
        "type": "multi-line",
        "kicker": "Longevity & Progress · Life Expectancy",
        "title": f"Global life expectancy climbed {w1['y'] - w0['y']:.1f} years since 1950 ({w0['y']:.1f} to {w1['y']:.1f})",
        "subtitle": f"Period life expectancy at birth in years (1950–{w1['x']})",
        "source": "Our World in Data (UN World Population Prospects)",
        "sourceUrl": "https://ourworldindata.org/life-expectancy",
        "updated": today,
        "yFormat": "decimal1",
        "yLabel": "Years",
        "series": lser,
    })

    # 9. foreign-aid-peers
    charts.append(peer_bar(
        "foreign-aid-peers",
        "foreign-aid-given-as-a-share-of-national-income",
        ("ODA by donor",),
        PEER_12,
        "Development Aid · Soft Power",
        lambda us, med, yr: f"U.S. foreign aid ({us:.2f}% of GNI) trails the peer median ({med:.2f}%)",
        "Official development assistance (ODA) given as % of gross national income",
        "Our World in Data (OECD DAC)",
        "https://ourworldindata.org/grapher/foreign-aid-given-as-a-share-of-national-income",
        "decimal",
        today,
        digits=2,
        ref_suffix="%",
    ))

    # 10. trade-openness-peers
    fns, rows = fetch_owid("trade-as-share-of-gdp")
    col = find_col(fns, "Trade (% of GDP)")
    tdefs = [
        ("Germany", "germany", COLORS["teal"]),
        ("Canada", "canada", COLORS["navy"]),
        ("United Kingdom", "uk", COLORS["slate"]),
        ("World", "world", "#7f8c8d"),
        ("China", "china", COLORS["ochre"]),
        ("United States", "usa", COLORS["rust"]),
    ]
    tser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1970, digits=1)} for ent, sid, c in tdefs]
    us_t = next(s["data"][-1] for s in tser if s["id"] == "usa")
    de_t = next(s["data"][-1] for s in tser if s["id"] == "germany")
    charts.append({
        "id": "trade-openness-peers",
        "type": "multi-line",
        "kicker": "Global Trade · Exports + Imports",
        "title": f"Trade represents {us_t['y']:.0f}% of U.S. GDP vs. {de_t['y']:.0f}% in Germany",
        "subtitle": f"Sum of exports and imports of goods & services as % of GDP (1970–{us_t['x']})",
        "source": "Our World in Data (World Bank)",
        "sourceUrl": "https://ourworldindata.org/grapher/trade-as-share-of-gdp",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% of GDP",
        "minY": 0,
        "series": tser,
    })

    # 11. tariff-rates-history
    fns, rows = fetch_owid("tariff-rate-applied-weighted-mean-all-products")
    col = find_col(fns, "Tariff rate")
    trdefs = [
        ("India", "india", COLORS["ochre"]),
        ("China", "china", COLORS["navy"]),
        ("United States", "usa", COLORS["rust"]),
        ("Japan", "japan", COLORS["teal"]),
        ("Germany", "germany", COLORS["slate"]),
    ]
    trser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1990, digits=2)} for ent, sid, c in trdefs]
    trser = [s for s in trser if s["data"]]
    us_tr = next(s["data"][-1] for s in trser if s["id"] == "usa")
    charts.append({
        "id": "tariff-rates-history",
        "type": "multi-line",
        "kicker": "Trade Policy · Applied Tariffs",
        "title": f"Average applied tariffs fell globally for decades — U.S. stood at {us_tr['y']:.2f}% in {us_tr['x']}",
        "subtitle": f"Weighted mean applied tariff rate across all traded products (%, 1990–{us_tr['x']})",
        "source": "Our World in Data (World Bank / UNCTAD)",
        "sourceUrl": "https://ourworldindata.org/grapher/tariff-rate-applied-weighted-mean-all-products",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "Weighted mean tariff (%)",
        "minY": 0,
        "series": trser,
    })

    # 12. urbanization-trend
    fns, rows = fetch_owid("share-of-population-urban")
    col = find_col(fns, "Urban")
    udefs = [
        ("Japan", "japan", COLORS["teal"]),
        ("United States", "usa", COLORS["rust"]),
        ("Germany", "germany", COLORS["navy"]),
        ("China", "china", COLORS["ochre"]),
        ("World", "world", COLORS["slate"]),
    ]
    user = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1950, digits=1)} for ent, sid, c in udefs]
    uw = next(s["data"][-1] for s in user if s["id"] == "world")
    charts.append({
        "id": "urbanization-trend",
        "type": "multi-line",
        "kicker": "Cities & Density · Urbanization",
        "title": f"{uw['y']:.1f}% of the world now lives in cities, driving modern housing and transit needs",
        "subtitle": f"Share of population living in urban areas (1950–{uw['x']})",
        "source": "Our World in Data (UN World Urbanization Prospects)",
        "sourceUrl": "https://ourworldindata.org/grapher/share-of-population-urban",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% urban",
        "minY": 0,
        "series": user,
    })

    # 13. schooling-years-progress
    fns, rows = fetch_owid("mean-years-of-schooling-long-run")
    col = find_col(fns, "Average years of schooling")
    scdefs = [
        ("United States", "usa", COLORS["rust"]),
        ("Germany", "germany", COLORS["navy"]),
        ("Japan", "japan", COLORS["teal"]),
        ("South Korea", "korea", COLORS["ochre"]),
        ("World", "world", COLORS["slate"]),
    ]
    scser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1950, digits=1)} for ent, sid, c in scdefs]
    kr0 = next(s["data"][0] for s in scser if s["id"] == "korea")
    kr1 = next(s["data"][-1] for s in scser if s["id"] == "korea")
    charts.append({
        "id": "schooling-years-progress",
        "type": "multi-line",
        "kicker": "Public Education · Educational Attainment",
        "title": f"South Korea leaped from {kr0['y']:.1f} to {kr1['y']:.1f} average years of schooling since 1950",
        "subtitle": f"Mean years of schooling among adults aged 15+ (1950–{kr1['x']})",
        "source": "Our World in Data (Lee-Lee / Barro-Lee / UNDP)",
        "sourceUrl": "https://ourworldindata.org/grapher/mean-years-of-schooling-long-run",
        "updated": today,
        "yFormat": "decimal1",
        "yLabel": "Years of schooling",
        "minY": 0,
        "series": scser,
    })

    # 14. global-literacy-rise
    fns, rows = fetch_owid("literacy-rate-by-country")
    col = find_col(fns, "Literacy rate")
    lit_pts = entity_series(rows, col, "World", 1950, digits=1)
    charts.append({
        "id": "global-literacy-rise",
        "type": "single-area",
        "kicker": "Civic Renewal · Global Literacy",
        "title": f"Adult literacy worldwide reached {lit_pts[-1]['y']:.1f}% in {lit_pts[-1]['x']}",
        "subtitle": f"Share of the global adult population able to read and write ({lit_pts[0]['x']}–{lit_pts[-1]['x']})",
        "source": "Our World in Data (UNESCO)",
        "sourceUrl": "https://ourworldindata.org/grapher/literacy-rate-by-country",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% literate",
        "minY": 0,
        "series": [{"id": "lit", "label": "Global adult literacy", "color": COLORS["teal"], "data": lit_pts}],
    })

    # 15. press-freedom-peers
    charts.append(peer_bar(
        "press-freedom-peers",
        "press-freedom-index-rsf",
        ("Press Freedom Index",),
        PEER_12,
        "Journalism & Media · Press Freedom",
        lambda us, med, yr: f"U.S. press-freedom risk score ({us:.1f}) is worse than the peer median ({med:.1f}; lower is freer)",
        "Reporters Without Borders Press Freedom Index (lower score = freer press; 2021 scale)",
        "Our World in Data (Reporters Without Borders)",
        "https://ourworldindata.org/grapher/press-freedom-index-rsf",
        "decimal1",
        today,
        digits=1,
    ))

    # 16. free-expression-peers
    charts.append(peer_bar(
        "free-expression-peers",
        "freedom-of-expression-index",
        ("Freedom of expression",),
        set(PEER_12) | {"Russia", "China"},
        "Cognitive Liberty · Free Expression",
        lambda us, med, yr: f"U.S. free expression score ({us:.2f}) vs. peer median ({med:.2f}; higher = freer)",
        "V-Dem Freedom of Expression & Alternative Sources of Information Index (0–1 scale, higher = freer)",
        "Our World in Data (V-Dem Institute)",
        "https://ourworldindata.org/grapher/freedom-of-expression-index",
        "score",
        today,
        digits=2,
    ))

    # 17. migrant-share-peers
    charts.append(peer_bar(
        "migrant-share-peers",
        "migrant-stock-share",
        ("born in another country",),
        PEER_12,
        "Immigration · Foreign-Born Share",
        lambda us, med, yr: f"Foreign-born residents make up {us:.1f}% of the U.S. — close to the peer median ({med:.1f}%)",
        "Share of population born in another country",
        "Our World in Data (UN DESA)",
        "https://ourworldindata.org/grapher/migrant-stock-share",
        "percent",
        today,
        digits=1,
        ref_suffix="%",
    ))

    # 18. global-refugees-trend
    fns, rows = fetch_owid("refugee-population-by-country-or-territory-of-asylum")
    col = find_col(fns, "Refugees by country")
    yr_sums: Dict[int, float] = defaultdict(float)
    for r in rows:
        code = (r.get("Code") or "").strip()
        if len(code) != 3:
            continue
        vs = (r.get(col) or "").strip()
        if not vs:
            continue
        try:
            yr = int(r["Year"])
            yr_sums[yr] += float(vs)
        except ValueError:
            continue
    ref_pts = [{"x": y, "y": round(v / 1e6, 2)} for y, v in sorted(yr_sums.items()) if y >= 1960]
    charts.append({
        "id": "global-refugees-trend",
        "type": "single-area",
        "kicker": "Global Displacement · Refugees",
        "title": f"Worldwide refugees reached {ref_pts[-1]['y']:.1f} million in {ref_pts[-1]['x']}",
        "subtitle": f"Total refugees summed by country of asylum worldwide (millions, 1960–{ref_pts[-1]['x']})",
        "source": "Our World in Data (UNHCR)",
        "sourceUrl": "https://ourworldindata.org/grapher/refugee-population-by-country-or-territory-of-asylum",
        "updated": today,
        "yFormat": "millions",
        "yLabel": "Refugees (millions)",
        "minY": 0,
        "series": [{"id": "ref", "label": "Global refugees", "color": COLORS["rust"], "data": ref_pts}],
    })

    # 19. armed-conflict-deaths
    fns, rows = fetch_owid("deaths-in-state-based-conflicts-by-region")
    col = find_col(fns, "Deaths in state-based conflicts")
    cd_pts = entity_series(rows, col, "World", 1950, digits=0)
    charts.append({
        "id": "armed-conflict-deaths",
        "type": "single-area",
        "kicker": "War & Peace · State-Based Conflicts",
        "title": f"Global state-based conflict deaths stood at {round(cd_pts[-1]['y']):,} in {cd_pts[-1]['x']}",
        "subtitle": f"Estimated annual deaths in state-based armed conflicts worldwide (1950–{cd_pts[-1]['x']})",
        "source": "Our World in Data (Uppsala Conflict Data Program)",
        "sourceUrl": "https://ourworldindata.org/grapher/deaths-in-state-based-conflicts-by-region",
        "updated": today,
        "yFormat": "number",
        "yLabel": "Deaths per year",
        "minY": 0,
        "series": [{"id": "cd", "label": "Conflict deaths", "color": COLORS["rust"], "data": cd_pts}],
    })

    # 20. renewable-energy-peers
    charts.append(peer_bar(
        "renewable-energy-peers",
        "renewable-share-energy",
        ("Renewables",),
        set(PEER_12) | {"China"},
        "Energy Transition · Renewable Share",
        lambda us, med, yr: f"Renewables supply {us:.1f}% of U.S. primary energy vs. {med:.1f}% peer median",
        "Share of primary energy consumption from renewable sources (hydro, solar, wind, bio & geothermal)",
        "Our World in Data (Energy Institute Statistical Review)",
        "https://ourworldindata.org/renewable-energy",
        "percent",
        today,
        digits=1,
        ref_suffix="%",
    ))

    # 21. electric-car-sales-boom
    fns, rows = fetch_owid("electric-car-sales")
    col = find_col(fns, "Electric cars sold")
    evdefs = [
        ("World", "world", COLORS["navy"]),
        ("China", "china", COLORS["ochre"]),
        ("Europe", "europe", COLORS["teal"]),
        ("United States", "usa", COLORS["rust"]),
    ]
    evser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 2012, scale=1e-6, digits=2)} for ent, sid, c in evdefs]
    ev_w = next(s["data"][-1] for s in evser if s["id"] == "world")
    ev_c = next(s["data"][-1] for s in evser if s["id"] == "china")
    charts.append({
        "id": "electric-car-sales-boom",
        "type": "multi-line",
        "kicker": "Clean Transport · EV Adoption",
        "title": f"Global EV sales hit {ev_w['y']:.1f} million in {ev_w['x']}, led by China ({ev_c['y']:.1f}M)",
        "subtitle": f"Annual battery-electric and plug-in hybrid passenger car sales (millions, 2012–{ev_w['x']})",
        "source": "Our World in Data (IEA Global EV Data Explorer)",
        "sourceUrl": "https://ourworldindata.org/grapher/electric-car-sales",
        "updated": today,
        "yFormat": "millions",
        "yLabel": "Vehicles sold (millions)",
        "minY": 0,
        "series": evser,
    })

    # 22. plastic-waste-peers
    charts.append(peer_bar(
        "plastic-waste-peers",
        "plastic-waste-generation-total",
        ("Plastic waste generation",),
        set(PEER_12) | {"China", "India"},
        "Waste Management · Plastic Pollution",
        lambda us, med, yr: f"The U.S. generated {us:.1f} million tonnes of plastic waste ({yr}) — far above peers",
        "Total annual plastic waste generation (million metric tonnes; latest dataset year)",
        "Our World in Data (Jambeck et al.)",
        "https://ourworldindata.org/grapher/plastic-waste-generation-total",
        "m-tonnes",
        today,
        scale=1e-6,
        digits=1,
        ref_suffix=" Mt",
    ))

    # 23. water-withdrawals-peers
    charts.append(peer_bar(
        "water-withdrawals-peers",
        "water-withdrawals-per-capita",
        ("Total water withdrawal",),
        PEER_12,
        "Water Policy · Consumption",
        lambda us, med, yr: f"U.S. water withdrawals ({round(us):,} m³/person) are {us/med:.1f}× the peer median ({round(med):,})",
        "Annual freshwater withdrawals per capita (cubic meters per person per year)",
        "Our World in Data (FAO AQUASTAT)",
        "https://ourworldindata.org/grapher/water-withdrawals-per-capita",
        "number",
        today,
        digits=0,
    ))

    # 24. natural-disasters-trend
    fns, rows = fetch_owid("number-of-natural-disaster-events")
    col = find_col(fns, "Disasters")
    nd_pts = entity_series(rows, col, "All disasters", 1960, digits=0)
    charts.append({
        "id": "natural-disasters-trend",
        "type": "single-area",
        "kicker": "Disaster Resilience · Recorded Events",
        "title": f"Recorded global disaster events reached {round(nd_pts[-1]['y']):,} in {nd_pts[-1]['x']}",
        "subtitle": f"Annual reported natural disasters worldwide, all types (1960–{nd_pts[-1]['x']}; improved reporting explains part of pre-1990 rise)",
        "source": "Our World in Data (EM-DAT International Disaster Database)",
        "sourceUrl": "https://ourworldindata.org/grapher/number-of-natural-disaster-events",
        "updated": today,
        "yFormat": "number",
        "yLabel": "Events per year",
        "minY": 0,
        "series": [{"id": "nd", "label": "All disasters", "color": COLORS["rust"], "data": nd_pts}],
    })

    # 25. space-launches-history
    fns, rows = fetch_owid("cumulative-number-of-objects-launched-into-outer-space")
    col = find_col(fns, "Cumulative number of objects")
    spdefs = [
        ("United States", "usa", COLORS["rust"]),
        ("Russia", "russia", COLORS["ochre"]),
        ("China", "china", COLORS["teal"]),
        ("United Kingdom", "uk", COLORS["navy"]),
    ]
    spser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 1960, digits=0)} for ent, sid, c in spdefs]
    us_sp = next(s["data"][-1] for s in spser if s["id"] == "usa")
    charts.append({
        "id": "space-launches-history",
        "type": "multi-line",
        "kicker": "Space Governance · Orbital Objects",
        "title": f"The U.S. has launched {round(us_sp['y']):,} cumulative objects into orbit through {us_sp['x']}",
        "subtitle": f"Cumulative satellites, probes, landers & station modules launched into outer space (1960–{us_sp['x']})",
        "source": "Our World in Data (UN Office for Outer Space Affairs)",
        "sourceUrl": "https://ourworldindata.org/grapher/cumulative-number-of-objects-launched-into-outer-space",
        "updated": today,
        "yFormat": "number",
        "yLabel": "Objects launched",
        "minY": 0,
        "series": spser,
    })

    # 26. ai-private-investment
    fns, rows = fetch_owid("private-investment-in-artificial-intelligence")
    col = find_col(fns, "Private investment in AI")
    aidefs = [
        ("World", "world", COLORS["navy"]),
        ("United States", "usa", COLORS["rust"]),
        ("China", "china", COLORS["ochre"]),
        ("Europe", "europe", COLORS["teal"]),
    ]
    aiser = [{"id": sid, "label": ent, "color": c, "data": entity_series(rows, col, ent, 2013, scale=1e-9, digits=1)} for ent, sid, c in aidefs]
    us_ai = next(s["data"][-1] for s in aiser if s["id"] == "usa")
    cn_ai = next(s["data"][-1] for s in aiser if s["id"] == "china")
    charts.append({
        "id": "ai-private-investment",
        "type": "multi-line",
        "kicker": "AI & Automation · Private Capital",
        "title": f"U.S. private AI investment reached ${us_ai['y']:.1f}B in {us_ai['x']} — vs. ${cn_ai['y']:.1f}B in China",
        "subtitle": f"Annual private investment in artificial intelligence (billions of USD, 2013–{us_ai['x']})",
        "source": "Our World in Data (Stanford AI Index / Quid)",
        "sourceUrl": "https://ourworldindata.org/grapher/private-investment-in-artificial-intelligence",
        "updated": today,
        "yFormat": "billions",
        "yLabel": "USD (billions)",
        "minY": 0,
        "series": aiser,
    })

    # 27. women-parliament-peers
    charts.append(peer_bar(
        "women-parliament-peers",
        "share-of-women-in-parliament",
        ("Lower chamber female legislators",),
        PEER_12,
        "Representation · Women in Office",
        lambda us, med, yr: f"Women hold {us:.1f}% of U.S. House seats — trailing the peer median ({med:.1f}%)",
        "Share of seats held by women in the lower or single national legislative chamber",
        "Our World in Data (V-Dem / IPU)",
        "https://ourworldindata.org/grapher/share-of-women-in-parliament",
        "percent",
        today,
        digits=1,
        ref_suffix="%",
    ))

    # 28. tax-revenue-gdp-peers
    charts.append(peer_bar(
        "tax-revenue-gdp-peers",
        "tax-revenues-as-a-share-of-gdp-unu-wider",
        ("Taxes including social contributions",),
        PEER_12,
        "Tax Capacity · Peer Democracies",
        lambda us, med, yr: f"Total U.S. taxes ({us:.1f}% of GDP) are well below the peer democracy median ({med:.1f}%)",
        "Total government tax revenue including social contributions (% of GDP)",
        "Our World in Data (UNU-WIDER GRD)",
        "https://ourworldindata.org/grapher/tax-revenues-as-a-share-of-gdp-unu-wider",
        "percent",
        today,
        digits=1,
        ref_suffix="%",
    ))

    # 29. co2-by-fuel-global
    fns, rows = fetch_owid("co2-emissions-by-fuel-line")
    coal_c, oil_c, gas_c = find_col(fns, "Coal"), find_col(fns, "Oil"), find_col(fns, "Gas")
    fser = [
        {"id": "coal", "label": "Coal", "color": COLORS["navy"], "data": entity_series(rows, coal_c, "World", 1950, scale=1e-9, digits=2)},
        {"id": "oil", "label": "Oil", "color": COLORS["rust"], "data": entity_series(rows, oil_c, "World", 1950, scale=1e-9, digits=2)},
        {"id": "gas", "label": "Natural gas", "color": COLORS["ochre"], "data": entity_series(rows, gas_c, "World", 1950, scale=1e-9, digits=2)},
    ]
    c_l = fser[0]["data"][-1]
    charts.append({
        "id": "co2-by-fuel-global",
        "type": "multi-line",
        "kicker": "Fossil Fuels · Global Emissions by Fuel",
        "title": f"Coal ({c_l['y']:.1f} Gt), oil ({fser[1]['data'][-1]['y']:.1f} Gt), and gas ({fser[2]['data'][-1]['y']:.1f} Gt) still drive global CO₂",
        "subtitle": f"Annual global CO₂ emissions by fossil fuel type in gigatonnes (Gt, 1950–{c_l['x']})",
        "source": "Our World in Data (Global Carbon Budget)",
        "sourceUrl": "https://ourworldindata.org/grapher/co2-emissions-by-fuel-line",
        "updated": today,
        "yFormat": "b-tonnes",
        "yLabel": "Gigatonnes CO₂",
        "minY": 0,
        "series": fser,
    })

    # 30. ghg-by-sector-us
    fns, rows = fetch_owid("ghg-emissions-by-sector")
    sector_cols = [c for c in fns if c not in ("Entity", "Code", "Year")]
    us_ghg = sorted([r for r in rows if r.get("Entity") == "United States"], key=lambda x: int(x["Year"]))[-1]
    ghg_yr = int(us_ghg["Year"])
    bars = []
    short_sec = {
        "Manufacturing and construction": "Manufacturing & constr.",
        "Land-use change and forestry": "Land use & forestry",
        "Electricity and heat": "Electricity & heat",
        "Other fuel combustion": "Other fuel combustion",
        "Aviation and shipping": "Aviation & shipping",
        "Fugitive emissions": "Fugitive emissions",
    }
    for sc in sector_cols:
        vs = (us_ghg.get(sc) or "").strip()
        if not vs:
            continue
        v = float(vs) / 1e6
        if v <= 0:
            continue
        lbl = short_sec.get(sc, sc)
        bars.append({"label": lbl, "value": round(v, 1), "highlight": sc in ("Electricity and heat", "Transport"), "year": ghg_yr})
    bars.sort(key=lambda b: b["value"], reverse=True)
    top_sec = bars[0]
    charts.append({
        "id": "ghg-by-sector-us",
        "type": "horizontal-bar",
        "kicker": f"U.S. Emissions · By Sector ({ghg_yr})",
        "title": f"{top_sec['label']} ({top_sec['value']:,.0f} Mt) and {bars[1]['label']} ({bars[1]['value']:,.0f} Mt) lead U.S. emissions",
        "subtitle": f"U.S. greenhouse gas emissions by economic sector (million tonnes CO₂-equivalent, {ghg_yr})",
        "source": "Our World in Data (Climate Watch / Jones et al.)",
        "sourceUrl": "https://ourworldindata.org/grapher/ghg-emissions-by-sector",
        "updated": today,
        "yFormat": "m-tonnes",
        "bars": bars,
    })

    # 31. aging-population-peers (World Bank)
    wb_age = fetch_json("https://api.worldbank.org/v2/country/USA;JPN;DEU;GBR;FRA;CAN;KOR/indicator/SP.POP.65UP.TO.ZS?date=1960:2025&format=json&per_page=600")
    age_by: Dict[str, List[dict]] = defaultdict(list)
    for row in wb_age[1]:
        if row.get("value") is None:
            continue
        ent = SHORT_COUNTRY.get(row["country"]["value"], row["country"]["value"])
        age_by[ent].append({"x": int(row["date"]), "y": round(float(row["value"]), 1)})
    age_cmap = {"Japan": COLORS["navy"], "Germany": COLORS["slate"], "France": COLORS["teal"], "South Korea": COLORS["ochre"], "Canada": "#7f8c8d", "United States": COLORS["rust"]}
    aser = []
    for k, col_hex in age_cmap.items():
        if k in age_by:
            pts = sorted(age_by[k], key=lambda d: d["x"])
            aser.append({"id": k.lower().replace(" ", "_"), "label": k, "color": col_hex, "data": pts})
    jp_a = next(s["data"][-1] for s in aser if s["label"] == "Japan")
    us_a = next(s["data"][-1] for s in aser if s["label"] == "United States")
    charts.append({
        "id": "aging-population-peers",
        "type": "multi-line",
        "kicker": "Demographics · Aging Society",
        "title": f"Share aged 65+ hit {us_a['y']:.1f}% in the U.S. and {jp_a['y']:.1f}% in Japan ({us_a['x']})",
        "subtitle": f"Population aged 65 and above as a share of total population (%, 1960–{us_a['x']})",
        "source": "World Bank (SP.POP.65UP.TO.ZS)",
        "sourceUrl": "https://data.worldbank.org/indicator/SP.POP.65UP.TO.ZS",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% aged 65+",
        "minY": 0,
        "series": aser,
    })

    # 32. unemployment-rate-peers (World Bank)
    wb_u = fetch_json("https://api.worldbank.org/v2/country/USA;DEU;GBR;FRA;JPN;CAN/indicator/SL.UEM.TOTL.ZS?date=1991:2025&format=json&per_page=400")
    u_by: Dict[str, List[dict]] = defaultdict(list)
    for row in wb_u[1]:
        if row.get("value") is None:
            continue
        ent = SHORT_COUNTRY.get(row["country"]["value"], row["country"]["value"])
        u_by[ent].append({"x": int(row["date"]), "y": round(float(row["value"]), 1)})
    u_cmap = {"France": COLORS["navy"], "Canada": COLORS["ochre"], "United States": COLORS["rust"], "United Kingdom": COLORS["slate"], "Germany": COLORS["teal"], "Japan": "#7f8c8d"}
    user_s = []
    for k, col_hex in u_cmap.items():
        if k in u_by:
            user_s.append({"id": k.lower().replace(" ", "_"), "label": k, "color": col_hex, "data": sorted(u_by[k], key=lambda d: d["x"])})
    us_u = next(s["data"][-1] for s in user_s if s["label"] == "United States")
    charts.append({
        "id": "unemployment-rate-peers",
        "type": "multi-line",
        "kicker": "Labor Market · Unemployment",
        "title": f"U.S. unemployment stood at {us_u['y']:.1f}% in {us_u['x']}, with sharper spikes during downturns",
        "subtitle": f"Total unemployment rate (% of total labor force, modeled ILO estimate; 1991–{us_u['x']})",
        "source": "World Bank / ILO (SL.UEM.TOTL.ZS)",
        "sourceUrl": "https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "Unemployment (%)",
        "minY": 0,
        "series": user_s,
    })

    # 33. us-lending-interest-rates (World Bank)
    wb_i = fetch_json("https://api.worldbank.org/v2/country/USA/indicator/FR.INR.LEND?date=1970:2025&format=json&per_page=100")
    i_pts = sorted(
        [{"x": int(r["date"]), "y": round(float(r["value"]), 2)} for r in wb_i[1] if r.get("value") is not None],
        key=lambda d: d["x"],
    )
    pk_i = max(i_pts, key=lambda d: d["y"])
    charts.append({
        "id": "us-lending-interest-rates",
        "type": "single-area",
        "kicker": "Monetary Policy · Bank Lending Rate",
        "title": f"U.S. prime lending rates ranged from {pk_i['y']:.1f}% ({pk_i['x']}) down to {i_pts[-1]['y']:.2f}% ({i_pts[-1]['x']})",
        "subtitle": f"Average bank lending rate charged to prime borrowers ({i_pts[0]['x']}–{i_pts[-1]['x']})",
        "source": "World Bank / IMF (FR.INR.LEND)",
        "sourceUrl": "https://data.worldbank.org/indicator/FR.INR.LEND",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "Annual rate (%)",
        "minY": 0,
        "series": [{"id": "lend", "label": "Lending rate", "color": COLORS["teal"], "data": i_pts}],
    })

    # 34. deforestation-forest-share (World Bank)
    wb_f = fetch_json("https://api.worldbank.org/v2/country/WLD;BRA;IDN;COD;USA/indicator/AG.LND.FRST.ZS?date=1990:2025&format=json&per_page=400")
    f_by: Dict[str, List[dict]] = defaultdict(list)
    for row in wb_f[1]:
        if row.get("value") is None:
            continue
        ent = SHORT_COUNTRY.get(row["country"]["value"], row["country"]["value"])
        f_by[ent].append({"x": int(row["date"]), "y": round(float(row["value"]), 1)})
    f_cmap = {"Brazil": COLORS["rust"], "DR Congo": COLORS["ochre"], "Indonesia": COLORS["navy"], "United States": COLORS["teal"], "World": COLORS["slate"]}
    fser_s = [{"id": k.lower().replace(" ", "_"), "label": k, "color": c, "data": sorted(f_by[k], key=lambda d: d["x"])} for k, c in f_cmap.items() if k in f_by]
    br0, br1 = fser_s[0]["data"][0], fser_s[0]["data"][-1]
    charts.append({
        "id": "deforestation-forest-share",
        "type": "multi-line",
        "kicker": "Forests & Climate · Land Cover",
        "title": f"Brazil's forest cover fell from {br0['y']:.1f}% ({br0['x']}) to {br1['y']:.1f}% ({br1['x']})",
        "subtitle": f"Forest area as a percentage of total land area (1990–{br1['x']})",
        "source": "World Bank / FAO (AG.LND.FRST.ZS)",
        "sourceUrl": "https://data.worldbank.org/indicator/AG.LND.FRST.ZS",
        "updated": today,
        "yFormat": "percent",
        "yLabel": "% forest cover",
        "minY": 0,
        "series": fser_s,
    })

    # 35. real-minimum-wage-erosion (statutory FLSA deflated with BLS CPI from college-tuition-vs-cpi.json)
    tuit_json = json.loads((OUT_DIR / "college-tuition-vs-cpi.json").read_text(encoding="utf-8"))
    cpi_series = next(s["data"] for s in tuit_json["series"] if s["id"] == "cpi")
    cpi_map = {int(pt["x"]): float(pt["y"]) for pt in cpi_series}
    last_cpi_y = max(cpi_map)
    last_cpi_v = cpi_map[last_cpi_y]

    def statutory_mw(yr: int) -> float:
        if yr < 1990:
            return 3.35
        if yr == 1990:
            return 3.80
        if yr < 1996:
            return 4.25
        if yr == 1996:
            return 4.75
        if yr < 2007:
            return 5.15
        if yr == 2007:
            return 5.85
        if yr == 2008:
            return 6.55
        return 7.25

    mw_pts = [
        {"x": y, "y": round(statutory_mw(y) * (last_cpi_v / cpi_map[y]), 2)}
        for y in sorted(cpi_map)
    ]
    pk_mw = max(mw_pts, key=lambda d: d["y"])
    charts.append({
        "id": "real-minimum-wage-erosion",
        "type": "single-area",
        "kicker": "Worker Protections · Real Minimum Wage",
        "title": f"In {last_cpi_y} dollars, the federal minimum wage dropped from ${pk_mw['y']:.2f} ({pk_mw['x']}) to ${mw_pts[-1]['y']:.2f}",
        "subtitle": f"FLSA statutory federal minimum wage adjusted into constant {last_cpi_y} USD via BLS CPI-U (1985–{last_cpi_y})",
        "source": "U.S. Department of Labor (FLSA rates) & BLS (CPI-U)",
        "sourceUrl": "https://www.dol.gov/agencies/whd/minimum-wage/history/chart",
        "updated": today,
        "yFormat": "decimal",
        "yLabel": f"Constant {last_cpi_y} USD/hr",
        "minY": 0,
        "series": [{"id": "mw", "label": f"Real min. wage ({last_cpi_y}$)", "color": COLORS["rust"], "data": mw_pts}],
        "annotations": [
            {"x": 2009, "label": "2009: Frozen at $7.25"},
        ],
    })

    for c in charts:
        write_chart(c)
    print(f"\nDone. Wrote {len(charts)} new thematic chart JSONs.")


if __name__ == "__main__":
    main()
