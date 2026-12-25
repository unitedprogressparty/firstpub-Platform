#!/usr/bin/env python3
"""Fetch 12 live primary-source gap charts for underserved thematic domains
(soil/agriculture/pesticides/arable land, marine fisheries, plastics, and
official USAspending agency budgets for USDA, DOI, NASA, NSF, SSA, VA, DHS).
Saves static JSON files under static/data/charts/.
"""

from __future__ import annotations

import csv
import io
import json
import math
import pathlib
from collections import defaultdict
from typing import Any

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "static" / "data" / "charts"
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
    "plum": "#6b4c6e",
}

RESULTS: list[tuple[str, bool, str]] = []


def write_chart(obj: dict[str, Any]) -> None:
    obj.setdefault("updated", TODAY)
    raw = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
    (OUT_DIR / f"{obj['id']}.json").write_text(raw + "\n", encoding="utf-8")
    RESULTS.append((obj["id"], True, obj.get("source", "")))
    print(f"  [OK] {obj['id']} ({obj['type']})", flush=True)


def fetch_owid_csv(slug: str) -> tuple[list[str], list[dict[str, str]]]:
    url = f"https://ourworldindata.org/grapher/{slug}.csv"
    r = SESSION.get(url, timeout=25)
    r.raise_for_status()
    reader = csv.DictReader(io.StringIO(r.text))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def owid_series(rows: list[dict[str, str]], col: str, entities: list[tuple[str, str, str]], min_yr: int = 1960, max_yr: int = 2026, ndigits: int = 2) -> list[dict[str, Any]]:
    by_ent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    want = {e[0] for e in entities}
    for row in rows:
        ent = row.get("Entity", "")
        if ent not in want:
            continue
        try:
            yr = int(row["Year"])
            val = float(row[col])
        except Exception:
            continue
        if min_yr <= yr <= max_yr and math.isfinite(val):
            by_ent[ent].append({"x": yr, "y": round(val, ndigits)})
    out = []
    for ent, label, color in entities:
        pts = sorted(by_ent.get(ent, []), key=lambda p: p["x"])
        if len(pts) >= 5:
            out.append({"id": ent.lower().replace(" ", "_"), "label": label, "color": color, "data": pts})
    return out


def build_fao_owid_charts() -> None:
    print("--- FAO / OWID Agriculture, Ocean & Plastics ---", flush=True)

    # 1. Pesticide use per hectare of cropland
    try:
        cols, rows = fetch_owid_csv("pesticide-use-per-hectare-of-cropland")
        val_col = [c for c in cols if c not in ("Entity", "Code", "Year")][0]
        ents = [
            ("Brazil", "Brazil", C["rust"]),
            ("China", "China", C["ochre"]),
            ("United States", "United States", C["navy"]),
            ("Germany", "Germany", C["teal"]),
            ("France", "France", C["sage"]),
            ("World", "World avg.", C["slate"]),
        ]
        s = owid_series(rows, val_col, ents, min_yr=1990, ndigits=2)
        if len(s) >= 4:
            write_chart({
                "id": "fao-pesticide-use-cropland",
                "type": "multi-line",
                "kicker": "Soil & Chemical Load · FAOSTAT",
                "title": "Agricultural pesticide intensity (kg/ha) across major farm nations",
                "subtitle": "Pesticide application per hectare of cropland (kg/ha, 1990–latest, FAOSTAT via OWID)",
                "yFormat": "decimal1",
                "yLabel": "kg per hectare",
                "minY": 0,
                "source": "FAOSTAT via Our World in Data",
                "sourceUrl": "https://ourworldindata.org/grapher/pesticide-use-per-hectare-of-cropland",
                "series": s,
            })
        else:
            RESULTS.append(("fao-pesticide-use-cropland", False, f"only {len(s)} series"))
    except Exception as e:
        RESULTS.append(("fao-pesticide-use-cropland", False, str(e)[:120]))
        print(f"  [FAIL] fao-pesticide-use-cropland: {e}", flush=True)

    # 2. Arable land per person
    try:
        cols, rows = fetch_owid_csv("arable-land-use-per-person")
        val_col = [c for c in cols if c not in ("Entity", "Code", "Year")][0]
        ents = [
            ("United States", "United States", C["navy"]),
            ("Brazil", "Brazil", C["sage"]),
            ("World", "World avg.", C["rust"]),
            ("India", "India", C["ochre"]),
            ("China", "China", C["teal"]),
        ]
        s = owid_series(rows, val_col, ents, min_yr=1961, ndigits=2)
        if len(s) >= 4:
            write_chart({
                "id": "fao-arable-land-per-person",
                "type": "multi-line",
                "kicker": "Soil & Land Capacity · FAOSTAT",
                "title": "Arable land per person fell sharply worldwide since 1961",
                "subtitle": "Hectares of arable farmland per capita (1961–latest, FAOSTAT / World Bank via OWID)",
                "yFormat": "decimal",
                "yLabel": "Hectares / person",
                "minY": 0,
                "source": "FAOSTAT / World Bank via Our World in Data",
                "sourceUrl": "https://ourworldindata.org/grapher/arable-land-use-per-person",
                "series": s,
            })
        else:
            RESULTS.append(("fao-arable-land-per-person", False, f"only {len(s)} series"))
    except Exception as e:
        RESULTS.append(("fao-arable-land-per-person", False, str(e)[:120]))
        print(f"  [FAIL] fao-arable-land-per-person: {e}", flush=True)

    # 3. Cereal yield progress
    try:
        cols, rows = fetch_owid_csv("cereal-yield")
        val_col = [c for c in cols if c not in ("Entity", "Code", "Year")][0]
        ents = [
            ("United States", "United States", C["navy"]),
            ("France", "France", C["teal"]),
            ("China", "China", C["rust"]),
            ("World", "World avg.", C["slate"]),
            ("India", "India", C["ochre"]),
        ]
        s = owid_series(rows, val_col, ents, min_yr=1961, ndigits=2)
        if len(s) >= 4:
            write_chart({
                "id": "fao-cereal-yield-progress",
                "type": "multi-line",
                "kicker": "Agricultural Productivity · FAOSTAT",
                "title": "Cereal crop yields tripled globally since 1961",
                "subtitle": "Average cereal yield in tonnes per hectare (1961–latest, FAOSTAT via OWID)",
                "yFormat": "decimal1",
                "yLabel": "Tonnes / hectare",
                "minY": 0,
                "source": "FAOSTAT via Our World in Data",
                "sourceUrl": "https://ourworldindata.org/grapher/cereal-yield",
                "series": s,
            })
        else:
            RESULTS.append(("fao-cereal-yield-progress", False, f"only {len(s)} series"))
    except Exception as e:
        RESULTS.append(("fao-cereal-yield-progress", False, str(e)[:120]))
        print(f"  [FAIL] fao-cereal-yield-progress: {e}", flush=True)

    # 4. Marine fish stocks (biologically sustainable vs overexploited)
    try:
        cols, rows = fetch_owid_csv("fish-stocks-within-sustainable-levels")
        data_cols = [c for c in cols if c not in ("Entity", "Code", "Year")]
        sust_col = next((c for c in data_cols if "sustainable" in c.lower()), data_cols[0])
        over_col = next((c for c in data_cols if "over" in c.lower()), None)
        wrows = [r for r in rows if r.get("Entity") == "World"]
        spts, opts = [], []
        for r in wrows:
            try:
                yr = int(r["Year"])
                if r.get(sust_col):
                    spts.append({"x": yr, "y": round(float(r[sust_col]), 1)})
                if over_col and r.get(over_col):
                    opts.append({"x": yr, "y": round(float(r[over_col]), 1)})
            except Exception:
                continue
        spts.sort(key=lambda p: p["x"])
        opts.sort(key=lambda p: p["x"])
        series = []
        if len(spts) >= 5:
            series.append({"id": "sustainable", "label": "Sustainable share (%)", "color": C["sage"], "data": spts})
        if len(opts) >= 5:
            series.append({"id": "overexploited", "label": "Overfished share (%)", "color": C["rust"], "data": opts})
        if series:
            write_chart({
                "id": "fao-overfished-marine-stocks",
                "type": "multi-line" if len(series) >= 2 else "single-area",
                "kicker": "Ocean Governance · UN FAO SOFIA",
                "title": f"Overfished global marine stocks climbed to {opts[-1]['y']:.1f}%" if opts else "Share of global marine fish stocks at sustainable levels",
                "subtitle": "Percent of assessed global fish stocks within biologically sustainable limits vs. overexploited (UN FAO)",
                "yFormat": "percent",
                "yLabel": "Share of fish stocks (%)",
                "minY": 0,
                "source": "UN FAO State of World Fisheries (SOFIA) via OWID",
                "sourceUrl": "https://ourworldindata.org/grapher/fish-stocks-within-sustainable-levels",
                "series": series,
            })
        else:
            RESULTS.append(("fao-overfished-marine-stocks", False, f"cols={data_cols}"))
    except Exception as e:
        RESULTS.append(("fao-overfished-marine-stocks", False, str(e)[:120]))
        print(f"  [FAIL] fao-overfished-marine-stocks: {e}", flush=True)

    # 5. Global plastics production
    try:
        cols, rows = fetch_owid_csv("global-plastics-production")
        val_col = [c for c in cols if c not in ("Entity", "Code", "Year")][0]
        pts = []
        for r in rows:
            if r.get("Entity") != "World":
                continue
            try:
                yr = int(r["Year"])
                v = float(r[val_col]) / 1e6  # tonnes -> million tonnes
            except Exception:
                continue
            if yr >= 1950 and math.isfinite(v):
                pts.append({"x": yr, "y": round(v, 1)})
        pts.sort(key=lambda p: p["x"])
        if len(pts) >= 20:
            write_chart({
                "id": "fao-global-plastics-production",
                "type": "single-area",
                "kicker": "Waste & Plastics · Global Production",
                "title": f"Global annual plastic production soared to {pts[-1]['y']:,.0f}M tonnes ({pts[-1]['x']})",
                "subtitle": "World primary plastics production (million metric tonnes per year, 1950–latest)",
                "yFormat": "m-tonnes",
                "yLabel": "Million tonnes",
                "minY": 0,
                "source": "OECD / Geyer et al. via Our World in Data",
                "sourceUrl": "https://ourworldindata.org/grapher/global-plastics-production",
                "series": [{"id": "plastics", "label": "Annual production (Mt)", "color": C["rust"], "data": pts}],
            })
        else:
            RESULTS.append(("fao-global-plastics-production", False, f"only {len(pts)} pts"))
    except Exception as e:
        RESULTS.append(("fao-global-plastics-production", False, str(e)[:120]))
        print(f"  [FAIL] fao-global-plastics-production: {e}", flush=True)


def build_usaspending_agency_budgets() -> None:
    print("--- USAspending.gov Agency Budgetary Resources ---", flush=True)
    agencies = [
        ("usaspending-usda-budget", "012", "USDA", "Department of Agriculture", C["sage"], "usda"),
        ("usaspending-doi-budget", "014", "DOI", "Department of the Interior", C["teal"], "department-of-the-interior"),
        ("usaspending-nasa-budget", "080", "NASA", "NASA", C["navy"], "national-aeronautics-and-space-administration"),
        ("usaspending-nsf-budget", "049", "NSF", "National Science Foundation", C["teal"], "national-science-foundation"),
        ("usaspending-ssa-budget", "028", "SSA", "Social Security Administration", C["navy"], "social-security-administration"),
        ("usaspending-va-budget", "036", "VA", "Department of Veterans Affairs", C["ochre"], "department-of-veterans-affairs"),
        ("usaspending-dhs-budget", "070", "DHS", "Department of Homeland Security", C["rust"], "department-of-homeland-security"),
    ]
    for cid, code, abbr, name, color, slug in agencies:
        try:
            r = SESSION.get(f"https://api.usaspending.gov/api/v2/agency/{code}/budgetary_resources/", timeout=20)
            r.raise_for_status()
            d = r.json()
            pts = []
            for row in d.get("agency_data_by_year", []):
                fy = row.get("fiscal_year")
                amt = row.get("agency_budgetary_resources")
                if fy and amt and 2017 <= int(fy) <= 2026:
                    pts.append({"x": int(fy), "y": round(float(amt) / 1e9, 1)})
            pts.sort(key=lambda p: p["x"])
            if len(pts) >= 5:
                write_chart({
                    "id": cid,
                    "type": "single-area",
                    "kicker": f"{abbr} Budget · USAspending.gov",
                    "title": f"{name} budgetary resources stood at ${pts[-1]['y']:,.1f}B in FY{pts[-1]['x']}",
                    "subtitle": f"Annual total budgetary resources for {name} ($B, FY{pts[0]['x']}–FY{pts[-1]['x']}, USAspending.gov)",
                    "yFormat": "currency-usd-b",
                    "yLabel": "Budgetary resources ($B)",
                    "minY": 0,
                    "source": f"U.S. Treasury / USAspending.gov ({abbr} {code})",
                    "sourceUrl": f"https://www.usaspending.gov/agency/{slug}",
                    "series": [{"id": abbr.lower(), "label": f"{abbr} resources ($B)", "color": color, "data": pts}],
                })
            else:
                RESULTS.append((cid, False, f"only {len(pts)} pts"))
        except Exception as e:
            RESULTS.append((cid, False, str(e)[:120]))
            print(f"  [FAIL] {cid}: {e}", flush=True)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_fao_owid_charts()
    build_usaspending_agency_budgets()
    ok = [r for r in RESULTS if r[1]]
    bad = [r for r in RESULTS if not r[1]]
    print(f"\n=== GAP CHARTS SUMMARY: {len(ok)} written, {len(bad)} failed ===", flush=True)
    for cid, _, msg in bad:
        print(f"  FAILED: {cid} -> {msg}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
