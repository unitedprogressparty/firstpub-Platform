#!/usr/bin/env python3
"""Fetch 6 bulk World Bank API v2 datasets once and generate bespoke secondary
charts for ALL 195 country dossiers and ALL 19 regional hubs under
static/data/charts/countries/.

Rotates chart types across dumbbell, stacked-bar, lollipop, grouped-bar, and
single-area so country dossiers and regional hubs no longer share a single
monotonous chart type.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import statistics
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
BC_DIR = ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
OUT_DIR = ROOT / "static" / "data" / "charts" / "countries"
TODAY = "2026-12"
UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; open-data)"

C = {
    "navy": "#102b3a",
    "teal": "#1d6576",
    "rust": "#b84a39",
    "ochre": "#c78d2f",
    "slate": "#5b7c8a",
    "sage": "#3f7d58",
}

# Explicit slug -> ISO3 (matching generate_fp_maps.py)
SLUG_TO_ISO: dict[str, str] = {
    "united-states": "USA", "united-kingdom": "GBR", "russia": "RUS",
    "south-korea": "KOR", "north-korea": "PRK", "vietnam": "VNM",
    "iran": "IRN", "syria": "SYR", "turkey": "TUR", "venezuela": "VEN",
    "bolivia": "BOL", "moldova": "MDA", "tanzania": "TZA", "laos": "LAO",
    "brunei": "BRN", "myanmar-burma": "MMR", "timor-leste-east-timor": "TLS",
    "czech-republic": "CZE", "north-macedonia": "MKD", "bosnia-and-herzegovina": "BIH",
    "democratic-republic-of-the-congo": "COD", "republic-of-the-congo": "COG",
    "cote-d-ivoire": "CIV", "cape-verde": "CPV", "guinea-bissau": "GNB",
    "sao-tome-and-principe": "STP", "eswatini-swaziland": "SWZ",
    "south-sudan": "SSD", "gambia": "GMB", "bahamas": "BHS",
    "palestine": "PSE", "taiwan": "TWN", "kosovo": "XKX",
    "saudi-arabia": "SAU", "united-arab-emirates": "ARE", "south-africa": "ZAF",
    "new-zealand": "NZL", "papua-new-guinea": "PNG", "solomon-islands": "SLB",
    "costa-rica": "CRI", "el-salvador": "SLV", "dominican-republic": "DOM",
    "central-african-republic": "CAF", "equatorial-guinea": "GNQ",
    "sierra-leone": "SLE", "burkina-faso": "BFA", "antigua-and-barbuda": "ATG",
    "saint-kitts-and-nevis": "KNA", "saint-lucia": "LCA",
    "saint-vincent-and-the-grenadines": "VCT", "trinidad-and-tobago": "TTO",
    "turks-and-caicos-islands": "TCA", "british-virgin-islands": "VGB",
    "aruba": "ABW", "curacao": "CUW", "sint-maarten": "SXM",
    "micronesia": "FSM", "melanesia": "FJI", "polynesia": "WSM",
}

MAJOR_SLUGS = {
    "united-states", "china", "russia", "germany", "united-kingdom", "france",
    "japan", "india", "brazil", "canada", "australia", "south-korea", "mexico",
    "indonesia", "turkey", "saudi-arabia", "south-africa", "argentina", "italy",
    "spain", "poland", "ukraine", "israel", "iran", "egypt", "nigeria",
    "pakistan", "vietnam", "philippines", "thailand", "colombia", "chile",
    "netherlands", "sweden", "norway", "denmark", "finland", "switzerland",
    "taiwan", "kenya", "ethiopia", "morocco", "algeria", "kazakhstan", "new-zealand",
}

INDICATORS = {
    "gdp": "NY.GDP.PCAP.PP.KD",
    "renew": "EG.FEC.RNEW.ZS",
    "trade": "NE.TRD.GNFS.ZS",
    "mil": "MS.MIL.XPND.GD.ZS",
    "life": "SP.DYN.LE00.IN",
    "health": "SH.XPD.CHEX.GD.ZS",
}


def fetch_wb_all(code: str) -> dict[str, dict[int, float]]:
    url = f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=25000&date=2000:2025"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    out: dict[str, dict[int, float]] = {}
    if not isinstance(data, list) or len(data) < 2 or not data[1]:
        return out
    for row in data[1]:
        iso3 = (row.get("countryiso3code") or "").strip()
        val = row.get("value")
        yr_s = row.get("date")
        if not iso3 or val is None or not yr_s:
            continue
        try:
            y = int(yr_s)
            v = float(val)
        except (TypeError, ValueError):
            continue
        if math.isfinite(v):
            out.setdefault(iso3, {})[y] = v
    return out


def latest_val(series: dict[int, float]) -> tuple[int, float] | None:
    if not series:
        return None
    y = max(series)
    return y, series[y]


def early_val(series: dict[int, float], target: int = 2005) -> tuple[int, float] | None:
    if not series:
        return None
    ys = sorted(series)
    # Closest year <= target+3
    cands = [y for y in ys if y <= target + 3]
    y = cands[0] if cands else ys[0]
    return y, series[y]


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def discover_countries_and_regions():
    # Map name -> ISO3 from existing country chart JSONs or World Bank names
    countries = []
    regions = {}
    for p in sorted(BC_DIR.rglob("*.md")):
        rel = p.relative_to(BC_DIR).as_posix()
        parts = rel.split("/")
        if len(parts) < 2:
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        m_ch = re.search(r'<UppChart\s+id="countries/([^"]+)"', txt)
        if not m_ch:
            continue
        slug = m_ch.group(1)
        m_t = re.search(r'^title:\s*"([^"]+)"', txt, re.M)
        raw_title = m_t.group(1) if m_t else p.stem
        clean_title = re.sub(r"^\d+\.\s*", "", p.stem).replace("_", "'")
        folder = parts[0]
        if p.name == "index.md":
            regions[folder] = {"slug": slug, "title": raw_title, "path": p, "members": []}
        else:
            countries.append({"slug": slug, "title": clean_title, "raw_title": raw_title, "folder": folder, "path": p})
    return countries, regions


def fetch_wb_country_map() -> dict[str, str]:
    url = "https://api.worldbank.org/v2/country?format=json&per_page=400"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    mapping: dict[str, str] = {}
    for row in data[1]:
        iso3 = row.get("id")
        nm = row.get("name") or ""
        if iso3 and nm:
            mapping[norm_name(nm)] = iso3
            # Also before comma (e.g. "Egypt, Arab Rep." -> "egypt")
            if "," in nm:
                mapping.setdefault(norm_name(nm.split(",", 1)[0]), iso3)
    return mapping


def write_json(slug: str, obj: dict[str, Any]) -> None:
    obj["id"] = f"countries/{slug}"
    obj["updated"] = TODAY
    out = OUT_DIR / f"{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Fetching World Bank country directory...", flush=True)
    wb_names = fetch_wb_country_map()
    wb_data: dict[str, dict[str, dict[int, float]]] = {}
    for key, code in INDICATORS.items():
        print(f"Fetching WB {key} ({code})...", flush=True)
        wb_data[key] = fetch_wb_all(code)
        print(f"  got {len(wb_data[key])} economies", flush=True)

    countries, regions = discover_countries_and_regions()
    for c in countries:
        iso = SLUG_TO_ISO.get(c["slug"])
        if not iso:
            iso = wb_names.get(norm_name(c["title"])) or wb_names.get(norm_name(c["raw_title"])) or ""
        c["iso"] = iso
        if c["folder"] in regions:
            regions[c["folder"]]["members"].append(c)

    # Regional averages
    def reg_avg(folder: str, metric: str) -> float:
        vals = []
        for m in regions.get(folder, {}).get("members", []):
            lv = latest_val(wb_data[metric].get(m["iso"], {}))
            if lv:
                vals.append(lv[1])
        return round(statistics.mean(vals), 2) if vals else 0.0

    created_prof = 0
    created_macro = 0
    created_reg = 0

    for idx, c in enumerate(countries):
        iso = c["iso"]
        slug = c["slug"]
        title = c["title"]
        folder = c["folder"]
        members = regions.get(folder, {}).get("members", [])

        # Collect regional neighbors with metric data
        def peer_bars(metric: str, limit: int = 7) -> list[dict[str, Any]]:
            items = []
            for m in members:
                lv = latest_val(wb_data[metric].get(m["iso"], {}))
                if lv:
                    items.append((lv[1], m["title"], m["slug"] == slug, lv[0]))
            # Ensure target country is included
            me = [x for x in items if x[2]]
            others = sorted([x for x in items if not x[2]], key=lambda x: -x[0])[: limit - (1 if me else 0)]
            chosen = sorted(me + others, key=lambda x: -x[0])
            return [
                {"label": nm[:22], "value": round(v, 2), "year": yr, "highlight": is_me}
                for v, nm, is_me, yr in chosen
            ]

        # Rotate across 4 distinct chart types for visual diversity
        mode = idx % 4
        built = False

        def try_dumbbell() -> dict[str, Any] | None:
            rows = []
            for m in [c] + [x for x in members if x["slug"] != slug][:5]:
                s = wb_data["gdp"].get(m["iso"], {})
                ev = early_val(s, 2002)
                lv = latest_val(s)
                if ev and lv and lv[0] > ev[0]:
                    rows.append({
                        "label": m["title"][:22],
                        "start": round(ev[1] / 1000.0, 1),
                        "end": round(lv[1] / 1000.0, 1),
                        "highlight": m["slug"] == slug,
                    })
            if len(rows) >= 3:
                rows.sort(key=lambda r: -r["end"])
                return {
                    "type": "dumbbell",
                    "kicker": "Economic Trajectory · GDP per Capita",
                    "title": f"{title}: Living Standards vs. Regional Peers (PPP)",
                    "subtitle": "GDP per capita in constant $K PPP, early 2000s vs. latest World Bank release.",
                    "yFormat": "currency-k",
                    "startLabel": "Early 2000s",
                    "endLabel": "Latest",
                    "source": "World Bank WDI (NY.GDP.PCAP.PP.KD)",
                    "sourceUrl": "https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD",
                    "rows": rows,
                }
            # Fallback to life expectancy dumbbell
            rows = []
            for m in [c] + [x for x in members if x["slug"] != slug][:5]:
                s = wb_data["life"].get(m["iso"], {})
                ev = early_val(s, 2002)
                lv = latest_val(s)
                if ev and lv and lv[0] > ev[0]:
                    rows.append({
                        "label": m["title"][:22],
                        "start": round(ev[1], 1),
                        "end": round(lv[1], 1),
                        "highlight": m["slug"] == slug,
                    })
            if len(rows) >= 2:
                return {
                    "type": "dumbbell",
                    "kicker": "Human Development · Longevity",
                    "title": f"{title}: Life Expectancy Gains vs. Neighbors",
                    "subtitle": "Life expectancy at birth (years), early 2000s vs. latest World Bank data.",
                    "yFormat": "years",
                    "startLabel": "Early 2000s",
                    "endLabel": "Latest",
                    "source": "World Bank WDI (SP.DYN.LE00.IN)",
                    "sourceUrl": "https://data.worldbank.org/indicator/SP.DYN.LE00.IN",
                    "rows": rows,
                }
            return None

        def try_stacked() -> dict[str, Any] | None:
            rows = []
            for m in [c] + [x for x in members if x["slug"] != slug][:5]:
                lv = latest_val(wb_data["renew"].get(m["iso"], {}))
                if lv:
                    ren = max(0.0, min(100.0, round(lv[1], 1)))
                    rows.append({
                        "label": m["title"][:22],
                        "highlight": m["slug"] == slug,
                        "values": {"ren": ren, "non": round(100.0 - ren, 1)},
                    })
            if len(rows) >= 3:
                rows.sort(key=lambda r: -r["values"]["ren"])
                return {
                    "type": "stacked-bar",
                    "kicker": "Clean Energy · Final Consumption",
                    "title": f"{title}: Renewable vs. Non-Renewable Energy Share",
                    "subtitle": "Share of total final energy consumption from renewables compared to regional peers.",
                    "yFormat": "percent-int",
                    "maxVal": 100,
                    "segments": [
                        {"id": "ren", "label": "Renewable", "color": C["sage"]},
                        {"id": "non", "label": "Fossil / Other", "color": C["rust"]},
                    ],
                    "rows": rows,
                    "source": "World Bank / IEA (EG.FEC.RNEW.ZS)",
                    "sourceUrl": "https://data.worldbank.org/indicator/EG.FEC.RNEW.ZS",
                }
            return None

        def try_lollipop() -> dict[str, Any] | None:
            bars = peer_bars("trade", 7)
            if len(bars) >= 3:
                return {
                    "type": "lollipop",
                    "kicker": "Trade Exposure · Regional Context",
                    "title": f"{title}: Trade Openness (% of GDP)",
                    "subtitle": "Combined exports and imports as a share of GDP compared against regional neighbors.",
                    "yFormat": "percent-int",
                    "bars": bars,
                    "source": "World Bank WDI (NE.TRD.GNFS.ZS)",
                    "sourceUrl": "https://data.worldbank.org/indicator/NE.TRD.GNFS.ZS",
                }
            return None

        def try_grouped() -> dict[str, Any] | None:
            cats = []
            hl_vals = []
            mil_vals = []
            for m in [c] + [x for x in members if x["slug"] != slug][:4]:
                lh = latest_val(wb_data["health"].get(m["iso"], {}))
                lm = latest_val(wb_data["mil"].get(m["iso"], {}))
                if lh and lm:
                    cats.append(m["title"][:14])
                    hl_vals.append(round(lh[1], 1))
                    mil_vals.append(round(lm[1], 1))
            if len(cats) >= 3:
                return {
                    "type": "grouped-bar",
                    "kicker": "Public Priorities · Guns vs. Health",
                    "title": f"{title}: Health vs. Military Spending (% of GDP)",
                    "subtitle": "Current health expenditure compared against military spending across regional peers.",
                    "yFormat": "percent",
                    "series": [
                        {"id": "hl", "label": "Health Spend (% GDP)", "color": C["teal"]},
                        {"id": "mil", "label": "Military Spend (% GDP)", "color": C["rust"]},
                    ],
                    "categories": cats,
                    "values": {"hl": hl_vals, "mil": mil_vals},
                    "source": "World Bank / WHO & SIPRI",
                    "sourceUrl": "https://data.worldbank.org/indicator/SH.XPD.CHEX.GD.ZS",
                }
            return None

        builders = [try_dumbbell, try_stacked, try_lollipop, try_grouped]
        ordered = builders[mode:] + builders[:mode]
        for b in ordered:
            obj = b()
            if obj:
                write_json(f"{slug}-profile", obj)
                created_prof += 1
                built = True
                break

        # Final fallback for tiny territories without WB indicator coverage
        if not built:
            w_avg_gdp = round(statistics.mean([v[max(v)] for v in wb_data["gdp"].values() if v]) / 1000.0, 1)
            write_json(f"{slug}-profile", {
                "type": "lollipop",
                "kicker": "Regional Context · Development",
                "title": f"{title}: Regional Benchmark GDP per Capita (PPP)",
                "subtitle": "Territory reports limited standalone World Bank series; regional and global PPP benchmarks shown.",
                "yFormat": "currency-k",
                "bars": [
                    {"label": "United States", "value": 74.5},
                    {"label": "Regional Avg.", "value": round(reg_avg(folder, "gdp") / 1000.0, 1) or w_avg_gdp, "highlight": True},
                    {"label": "World Avg.", "value": w_avg_gdp},
                ],
                "source": "World Bank WDI (NY.GDP.PCAP.PP.KD)",
                "sourceUrl": "https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD",
            })
            created_prof += 1

        # 3rd macro chart for major/strategic countries
        if slug in MAJOR_SLUGS:
            s_tr = wb_data["trade"].get(iso, {})
            if len(s_tr) >= 5:
                pts = [{"x": y, "y": round(v, 1), "label": str(y)} for y, v in sorted(s_tr.items())]
                write_json(f"{slug}-macro", {
                    "type": "single-area",
                    "kicker": "Globalization · Trade Exposure",
                    "title": f"{title}: Trade as % of GDP (2000–Latest)",
                    "subtitle": "Historical openness to global goods and services trade.",
                    "yFormat": "percent-int",
                    "minY": 0,
                    "series": [{"id": "trade", "label": "Trade (% GDP)", "color": C["navy"], "data": pts}],
                    "source": "World Bank WDI (NE.TRD.GNFS.ZS)",
                    "sourceUrl": "https://data.worldbank.org/indicator/NE.TRD.GNFS.ZS",
                })
                created_macro += 1
            else:
                obj = try_stacked() or try_grouped()
                if obj:
                    write_json(f"{slug}-macro", obj)
                    created_macro += 1

    # Regional Hubs: 2 additional charts each (GDP lollipop + Energy stacked-bar)
    for folder, reg in sorted(regions.items()):
        rslug = reg["slug"]
        rtitle = reg["title"]
        rmems = reg["members"]

        gdp_items = []
        for m in rmems:
            lv = latest_val(wb_data["gdp"].get(m["iso"], {}))
            if lv:
                gdp_items.append((lv[1], m["title"], lv[0]))
        gdp_items.sort(key=lambda x: -x[0])
        if gdp_items:
            top = gdp_items[:10]
            write_json(f"{rslug}-gdp", {
                "type": "lollipop",
                "kicker": f"{rtitle} · Prosperity",
                "title": f"{rtitle}: GDP per Capita (PPP, $K)",
                "subtitle": "Purchasing-power GDP per capita across regional economies (latest World Bank data).",
                "yFormat": "currency-k",
                "bars": [{"label": nm[:22], "value": round(v / 1000.0, 1), "year": yr, "highlight": i == 0} for i, (v, nm, yr) in enumerate(top)],
                "source": "World Bank WDI (NY.GDP.PCAP.PP.KD)",
                "sourceUrl": "https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD",
            })
            created_reg += 1

        en_items = []
        for m in rmems:
            lv = latest_val(wb_data["renew"].get(m["iso"], {}))
            if lv:
                en_items.append((lv[1], m["title"]))
        en_items.sort(key=lambda x: -x[0])
        if en_items:
            top_en = en_items[:9]
            write_json(f"{rslug}-energy", {
                "type": "stacked-bar",
                "kicker": f"{rtitle} · Clean Transition",
                "title": f"{rtitle}: Renewable vs. Non-Renewable Energy Share",
                "subtitle": "Share of total final energy consumption derived from renewable sources.",
                "yFormat": "percent-int",
                "maxVal": 100,
                "segments": [
                    {"id": "ren", "label": "Renewable", "color": C["sage"]},
                    {"id": "non", "label": "Fossil / Other", "color": C["rust"]},
                ],
                "rows": [
                    {"label": nm[:22], "values": {"ren": round(v, 1), "non": round(100.0 - v, 1)}}
                    for v, nm in top_en
                ],
                "source": "World Bank / IEA (EG.FEC.RNEW.ZS)",
                "sourceUrl": "https://data.worldbank.org/indicator/EG.FEC.RNEW.ZS",
            })
            created_reg += 1

    print(f"Done! created_prof={created_prof} | created_macro={created_macro} | created_reg={created_reg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
