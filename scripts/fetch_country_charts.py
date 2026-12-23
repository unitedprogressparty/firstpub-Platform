#!/usr/bin/env python3
"""Download 3 OWID datasets once (electoral-democracy-index,
gdp-per-capita-worldbank, life-expectancy) and generate live editorial JSON
charts under static/data/charts/countries/ for all 195 country dossiers and
12 regional index pages under docs/5. Foreign Policy/By Country 4/.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import statistics
import unicodedata
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
BC_DIR = ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
OUT_DIR = ROOT / "static" / "data" / "charts" / "countries"
UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; open-data)"

COLORS = {
    "teal": "#1d6576",
    "rust": "#b84a39",
    "slate": "#5b7c8a",
    "navy": "#102b3a",
}

ALIASES: Dict[str, str] = {
    "dr congo": "Democratic Republic of Congo",
    "drc": "Democratic Republic of Congo",
    "democratic republic of the congo": "Democratic Republic of Congo",
    "congo, democratic republic of the": "Democratic Republic of Congo",
    "republic of the congo": "Congo",
    "republic of congo": "Congo",
    "congo-brazzaville": "Congo",
    "congo-kinshasa": "Democratic Republic of Congo",
    "ivory coast": "Cote d'Ivoire",
    "cote d'ivoire": "Cote d'Ivoire",
    "cote d_ivoire": "Cote d'Ivoire",
    "côte d'ivoire": "Cote d'Ivoire",
    "côte d_ivoire": "Cote d'Ivoire",
    "melanesia": "Fiji",
    "polynesia": "Samoa",
    "burma": "Myanmar",
    "czech republic": "Czechia",
    "east timor": "East Timor",
    "timor-leste": "East Timor",
    "cape verde": "Cape Verde",
    "cabo verde": "Cape Verde",
    "swaziland": "Eswatini",
    "macedonia": "North Macedonia",
    "turkiye": "Turkey",
    "türkiye": "Turkey",
    "st kitts and nevis": "Saint Kitts and Nevis",
    "st. kitts and nevis": "Saint Kitts and Nevis",
    "st lucia": "Saint Lucia",
    "st. lucia": "Saint Lucia",
    "st vincent and the grenadines": "Saint Vincent and the Grenadines",
    "st. vincent and the grenadines": "Saint Vincent and the Grenadines",
    "sao tome and principe": "Sao Tome and Principe",
    "são tomé and príncipe": "Sao Tome and Principe",
    "vatican city": "Vatican",
    "holy see": "Vatican",
    "micronesia": "Micronesia (country)",
    "federated states of micronesia": "Micronesia (country)",
    "palestinian territories": "Palestine",
    "palestinian territory": "Palestine",
    "west bank and gaza": "Palestine",
    "usa": "United States",
    "united states of america": "United States",
    "uk": "United Kingdom",
    "great britain": "United Kingdom",
    "republic of korea": "South Korea",
    "dprk": "North Korea",
    "lao pdr": "Laos",
    "brunei darussalam": "Brunei",
    "syrian arab republic": "Syria",
    "russian federation": "Russia",
    "islamic republic of iran": "Iran",
    "united arab emirates (uae)": "United Arab Emirates",
    "uae": "United Arab Emirates",
    "the gambia": "Gambia",
    "the bahamas": "Bahamas",
    "antigua & barbuda": "Antigua and Barbuda",
    "trinidad & tobago": "Trinidad and Tobago",
    "bosnia & herzegovina": "Bosnia and Herzegovina",
    "saint kitts & nevis": "Saint Kitts and Nevis",
    "saint vincent & the grenadines": "Saint Vincent and the Grenadines",
    "sao tome & principe": "Sao Tome and Principe",
    "korea, north": "North Korea",
    "korea, south": "South Korea",
    "congo (drc)": "Democratic Republic of Congo",
    "congo (republic)": "Congo",
    "congo": "Congo",
    "the netherlands": "Netherlands",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = s.replace("\u2019", "'").replace("`", "'")
    s = re.sub(r"\s+", " ", s)
    return s


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def load_owid_dict(slug: str, col_needle: str, min_year: int) -> Tuple[str, Dict[str, List[Tuple[int, float]]]]:
    url = f"https://ourworldindata.org/grapher/{slug}.csv"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode("utf-8")
    reader = csv.DictReader(io.StringIO(raw))
    col = next(c for c in (reader.fieldnames or []) if col_needle.lower() in c.lower())
    data: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for row in reader:
        ent = (row.get("Entity") or "").strip()
        vs = (row.get(col) or "").strip()
        if not ent or not vs:
            continue
        try:
            yr = int(row["Year"])
            val = float(vs)
        except ValueError:
            continue
        if yr >= min_year and math.isfinite(val):
            data[ent].append((yr, val))
    for k in data:
        data[k].sort(key=lambda x: x[0])
    return col, dict(data)


def country_display_name(md_path: Path) -> str:
    stem = md_path.stem
    stem = re.sub(r"^\d+\.\s*", "", stem).strip()
    return stem


def resolve_entity(name: str, all_entities: set[str], norm_map: Dict[str, str]) -> Optional[str]:
    if name in all_entities:
        return name
    n = norm(name)
    if n in ALIASES and ALIASES[n] in all_entities:
        return ALIASES[n]
    if n in norm_map:
        return norm_map[n]
    # Remove parenthetical suffix like " (something)"
    n2 = re.sub(r"\s*\(.*?\)\s*", "", n).strip()
    if n2 in ALIASES and ALIASES[n2] in all_entities:
        return ALIASES[n2]
    if n2 in norm_map:
        return norm_map[n2]
    # Try "and" <-> "&"
    n3 = n.replace(" & ", " and ")
    if n3 in norm_map:
        return norm_map[n3]
    # Try prefix match only if unique
    hits = [e for k, e in norm_map.items() if k.startswith(n2 + " ") or n2.startswith(k + " ")]
    if len(hits) == 1:
        return hits[0]
    return None


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    print("Downloading 3 OWID datasets (democracy, GDP/capita, life expectancy)...")
    _, dem = load_owid_dict("electoral-democracy-index", "Electoral democracy index", 1975)
    _, gdp = load_owid_dict("gdp-per-capita-worldbank", "GDP per capita", 1990)
    _, life = load_owid_dict("life-expectancy", "Life expectancy", 1960)

    all_ents = set(dem) | set(gdp) | set(life)
    norm_map = {norm(e): e for e in all_ents}

    dem_world = dem["World"]
    gdp_world = gdp["World"]
    life_world = life["World"]
    dem_world_last = dem_world[-1][1]

    country_files = sorted(f for f in BC_DIR.rglob("*.md") if f.name != "index.md")
    region_indexes = sorted(f for f in BC_DIR.rglob("index.md") if f.parent != BC_DIR)

    counts = {"democracy": 0, "gdp": 0, "life": 0, "unmatched": 0}
    unmatched: List[str] = []
    manifest: Dict[str, str] = {}
    used_slugs: set[str] = set()
    region_buckets: Dict[Path, List[Tuple[str, Optional[str]]]] = defaultdict(list)

    for cf in country_files:
        name = country_display_name(cf)
        rel = cf.relative_to(ROOT / "docs").as_posix()
        base_slug = slugify(name)
        slug = base_slug
        if slug in used_slugs:
            slug = f"{base_slug}-{slugify(cf.parent.name)}"
        used_slugs.add(slug)
        cid = f"countries/{slug}"

        ent = resolve_entity(name, all_ents, norm_map)
        label_name = name
        if name == "Melanesia" and ent == "Fiji":
            label_name = "Melanesia (Fiji benchmark)"
        elif name == "Polynesia" and ent == "Samoa":
            label_name = "Polynesia (Samoa benchmark)"
        region_buckets[cf.parent].append((name, ent))

        chart = None
        if ent and ent in dem and len(dem[ent]) >= 3:
            pts = dem[ent]
            last_y, last_v = pts[-1]
            w_same = dict(dem_world).get(last_y, dem_world_last)
            color = COLORS["teal"] if last_v >= w_same else COLORS["rust"]
            cmp = "above" if last_v >= w_same else "below"
            chart = {
                "id": cid,
                "type": "multi-line",
                "kicker": f"{label_name} · Democratic Governance",
                "title": f"{label_name}'s electoral democracy score is {last_v:.2f} ({last_y}) — {cmp} the global average ({w_same:.2f})",
                "subtitle": f"V-Dem Electoral Democracy Index vs. world average (0–1 scale, higher = freer elections & rights; {pts[0][0]}–{last_y})",
                "source": "Our World in Data (V-Dem Institute)",
                "sourceUrl": "https://ourworldindata.org/grapher/electoral-democracy-index",
                "updated": today,
                "yFormat": "score",
                "yLabel": "Index (0–1)",
                "minY": 0,
                "series": [
                    {"id": "country", "label": ent[:18], "color": color, "data": [{"x": y, "y": round(v, 2)} for y, v in pts]},
                    {"id": "world", "label": "World avg", "color": COLORS["slate"], "data": [{"x": y, "y": round(v, 2)} for y, v in dem_world if y >= pts[0][0]]},
                ],
            }
            counts["democracy"] += 1
        elif ent and ent in gdp and len(gdp[ent]) >= 3:
            pts = gdp[ent]
            last_y, last_v = pts[-1]
            w_same = dict(gdp_world).get(last_y, gdp_world[-1][1])
            color = COLORS["teal"] if last_v >= w_same else COLORS["rust"]
            cmp = "above" if last_v >= w_same else "below"
            chart = {
                "id": cid,
                "type": "multi-line",
                "kicker": f"{label_name} · Economic Output",
                "title": f"{label_name}'s GDP per capita is ${round(last_v):,} ({last_y}) — {cmp} the world average (${round(w_same):,})",
                "subtitle": f"GDP per capita (PPP, constant international $) vs. world average ({pts[0][0]}–{last_y})",
                "source": "Our World in Data (World Bank)",
                "sourceUrl": "https://ourworldindata.org/grapher/gdp-per-capita-worldbank",
                "updated": today,
                "yFormat": "currency",
                "yLabel": "USD (PPP)",
                "minY": 0,
                "series": [
                    {"id": "country", "label": ent[:18], "color": color, "data": [{"x": y, "y": round(v)} for y, v in pts]},
                    {"id": "world", "label": "World avg", "color": COLORS["slate"], "data": [{"x": y, "y": round(v)} for y, v in gdp_world if y >= pts[0][0]]},
                ],
            }
            counts["gdp"] += 1
        elif ent and ent in life and len(life[ent]) >= 3:
            pts = life[ent]
            last_y, last_v = pts[-1]
            w_same = dict(life_world).get(last_y, life_world[-1][1])
            color = COLORS["teal"] if last_v >= w_same else COLORS["rust"]
            cmp = "above" if last_v >= w_same else "below"
            chart = {
                "id": cid,
                "type": "multi-line",
                "kicker": f"{name} · Human Development",
                "title": f"{name}'s life expectancy reached {last_v:.1f} years ({last_y}) — {cmp} the world average ({w_same:.1f})",
                "subtitle": f"Period life expectancy at birth vs. world average ({pts[0][0]}–{last_y})",
                "source": "Our World in Data (UN WPP)",
                "sourceUrl": "https://ourworldindata.org/life-expectancy",
                "updated": today,
                "yFormat": "decimal1",
                "yLabel": "Years",
                "series": [
                    {"id": "country", "label": name[:18], "color": color, "data": [{"x": y, "y": round(v, 1)} for y, v in pts]},
                    {"id": "world", "label": "World avg", "color": COLORS["slate"], "data": [{"x": y, "y": round(v, 1)} for y, v in life_world if y >= pts[0][0]]},
                ],
            }
            counts["life"] += 1
        else:
            counts["unmatched"] += 1
            unmatched.append(f"{rel} (name='{name}', ent={ent})")
            continue

        (OUT_DIR / f"{slug}.json").write_text(json.dumps(chart, indent=2, ensure_ascii=False), encoding="utf-8")
        manifest[rel] = cid

    # Regional index horizontal-bar charts
    reg_count = 0
    for ridx in region_indexes:
        rdir = ridx.parent
        rname = re.sub(r"^\d+\.\s*", "", rdir.name).strip()
        rslug = f"region-{slugify(rname)}"
        rcid = f"countries/{rslug}"
        rel = ridx.relative_to(ROOT / "docs").as_posix()

        members = region_buckets.get(rdir, [])
        dem_bars = []
        for mname, ent in members:
            if ent and ent in dem and dem[ent]:
                yr, val = dem[ent][-1]
                dem_bars.append({"label": mname[:22], "value": round(val, 2), "highlight": val < dem_world_last, "year": yr})
        if len(dem_bars) >= 3:
            dem_bars.sort(key=lambda b: b["value"], reverse=True)
            dem_bars = dem_bars[:14]
            med = statistics.median(b["value"] for b in dem_bars)
            chart = {
                "id": rcid,
                "type": "horizontal-bar",
                "kicker": f"{rname} · Regional Snapshot",
                "title": f"{rname}: Electoral democracy across {len(dem_bars)} tracked states (median {med:.2f})",
                "subtitle": f"V-Dem Electoral Democracy Index (0–1 scale; teal ≥ global avg {dem_world_last:.2f}, rust < global avg)",
                "source": "Our World in Data (V-Dem Institute)",
                "sourceUrl": "https://ourworldindata.org/grapher/electoral-democracy-index",
                "updated": today,
                "yFormat": "score",
                "referenceLine": {"value": round(dem_world_last, 2), "label": f"World avg: {dem_world_last:.2f}"},
                "bars": dem_bars,
            }
        else:
            life_bars = []
            for mname, ent in members:
                if ent and ent in life and life[ent]:
                    yr, val = life[ent][-1]
                    life_bars.append({"label": mname[:22], "value": round(val, 1), "highlight": val < life_world[-1][1], "year": yr})
            life_bars.sort(key=lambda b: b["value"], reverse=True)
            life_bars = life_bars[:14]
            w_l = round(life_world[-1][1], 1)
            chart = {
                "id": rcid,
                "type": "horizontal-bar",
                "kicker": f"{rname} · Regional Snapshot",
                "title": f"{rname}: Life expectancy across {len(life_bars)} states",
                "subtitle": f"Life expectancy at birth in years vs. global average ({w_l} yrs)",
                "source": "Our World in Data (UN WPP)",
                "sourceUrl": "https://ourworldindata.org/life-expectancy",
                "updated": today,
                "yFormat": "decimal1",
                "referenceLine": {"value": w_l, "label": f"World avg: {w_l}"},
                "bars": life_bars,
            }
        (OUT_DIR / f"{rslug}.json").write_text(json.dumps(chart, indent=2, ensure_ascii=False), encoding="utf-8")
        manifest[rel] = rcid
        reg_count += 1

    # Save lookup manifest for wire_all_remaining_charts.py (in scratch or scripts)
    manifest_p = OUT_DIR / "_manifest.json"
    manifest_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Country charts: {counts}")
    print(f"Region charts: {reg_count}")
    if unmatched:
        print("UNMATCHED:")
        for u in unmatched:
            print(" ", u)


if __name__ == "__main__":
    main()
