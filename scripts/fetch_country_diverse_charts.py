#!/usr/bin/env python3
"""Generate diverse, primary-source static charts for ALL 195 country dossiers
and ALL 19 regional hubs under static/data/charts/countries/, breaking the
World Bank + V-Dem monoculture using 5 independent global primary sources:
  1. IMF World Economic Outlook DataMapper (GDP growth, inflation, public debt)
  2. Reporters Without Borders (RSF 2025 World Press Freedom Index, 5 pillars)
  3. SIPRI Military Expenditure Database (2024 XLSX, % of GDP 2000–2024)
  4. WHO Global Health Observatory (UHC Service Coverage Index)
  5. UNHCR Refugee Data Finder (forced displacement 2015–2024)

Reuses cached downloads from scripts/.cache_primary/ when present.
"""

from __future__ import annotations

import csv
import io
import json
import math
import pathlib
import re
import statistics
import time
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from typing import Any

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
BC_DIR = ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
OUT_DIR = ROOT / "static" / "data" / "charts" / "countries"
CACHE_DIR = pathlib.Path(__file__).resolve().parent / ".cache_primary"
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
    "kyrgyzstan": "KGZ", "slovakia": "SVK", "egypt": "EGY", "yemen": "YEM",
    "micronesia": "FSM", "marshall-islands": "MHL", "palau": "PLW",
    "fiji": "FJI", "samoa": "WSM", "tonga": "TON", "vanuatu": "VUT",
    "kiribati": "KIR", "nauru": "NRU", "tuvalu": "TUV", "comoros": "COM",
    "seychelles": "SYC", "mauritius": "MUS", "maldives": "MDV",
    "bahrain": "BHR", "qatar": "QAT", "kuwait": "KWT", "oman": "OMN",
    "jordan": "JOR", "lebanon": "LBN", "iraq": "IRQ", "israel": "ISR",
    "afghanistan": "AFG", "pakistan": "PAK", "india": "IND", "bangladesh": "BGD",
    "sri-lanka": "LKA", "nepal": "NPL", "bhutan": "BTN", "china": "CHN",
    "japan": "JPN", "mongolia": "MNG", "philippines": "PHL", "indonesia": "IDN",
    "malaysia": "MYS", "singapore": "SGP", "thailand": "THA", "cambodia": "KHM",
    "kazakhstan": "KAZ", "uzbekistan": "UZB", "turkmenistan": "TKM", "tajikistan": "TJK",
    "azerbaijan": "AZE", "armenia": "ARM", "georgia": "GEO", "ukraine": "UKR",
    "belarus": "BLR", "poland": "POL", "romania": "ROU", "bulgaria": "BGR",
    "hungary": "HUN", "serbia": "SRB", "croatia": "HRV", "slovenia": "SVN",
    "montenegro": "MNE", "albania": "ALB", "greece": "GRC", "cyprus": "CYP",
    "italy": "ITA", "spain": "ESP", "portugal": "PRT", "malta": "MLT",
    "andorra": "AND", "monaco": "MCO", "san-marino": "SMR", "vatican-city": "VAT",
    "france": "FRA", "germany": "DEU", "netherlands": "NLD", "belgium": "BEL",
    "luxembourg": "LUX", "switzerland": "CHE", "austria": "AUT", "liechtenstein": "LIE",
    "ireland": "IRL", "denmark": "DNK", "norway": "NOR", "sweden": "SWE",
    "finland": "FIN", "iceland": "ISL", "estonia": "EST", "latvia": "LVA",
    "lithuania": "LTU", "canada": "CAN", "mexico": "MEX", "guatemala": "GTM",
    "belize": "BLZ", "honduras": "HND", "nicaragua": "NIC", "panama": "PAN",
    "cuba": "CUB", "jamaica": "JAM", "haiti": "HTI", "barbados": "BRB",
    "dominica": "DMA", "grenada": "GRD", "colombia": "COL", "ecuador": "ECU",
    "peru": "PER", "chile": "CHL", "argentina": "ARG", "uruguay": "URY",
    "paraguay": "PRY", "brazil": "BRA", "guyana": "GUY", "suriname": "SUR",
    "australia": "AUS", "morocco": "MAR", "algeria": "DZA", "tunisia": "TUN",
    "libya": "LBY", "sudan": "SDN", "ethiopia": "ETH", "eritrea": "ERI",
    "djibouti": "DJI", "somalia": "SOM", "kenya": "KEN", "uganda": "UGA",
    "rwanda": "RWA", "burundi": "BDI", "madagascar": "MDG", "mozambique": "MOZ",
    "malawi": "MWI", "zambia": "ZMB", "zimbabwe": "ZWE", "angola": "AGO",
    "namibia": "NAM", "botswana": "BWA", "lesotho": "LSO", "nigeria": "NGA",
    "ghana": "GHA", "senegal": "SEN", "mali": "MLI", "niger": "NER",
    "chad": "TCD", "cameroon": "CMR", "gabon": "GAB", "benin": "BEN",
    "togo": "TGO", "guinea": "GIN", "liberia": "LBR", "mauritania": "MRT",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def pf(s: str) -> float:
    return float(str(s).strip().replace(",", "."))


def write_chart(slug: str, obj: dict[str, Any]) -> None:
    obj["id"] = f"countries/{slug}"
    obj["updated"] = TODAY
    raw = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
    (OUT_DIR / f"{slug}.json").write_text(raw + "\n", encoding="utf-8")


def load_or_fetch_json(cache_name: str, url: str) -> Any:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cp = CACHE_DIR / cache_name
    if cp.exists():
        return json.loads(cp.read_text(encoding="utf-8"))
    r = SESSION.get(url, timeout=30)
    r.raise_for_status()
    data = r.json()
    cp.write_text(json.dumps(data), encoding="utf-8")
    return data


def load_or_fetch_bytes(cache_name: str, url: str) -> bytes:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cp = CACHE_DIR / cache_name
    if cp.exists():
        return cp.read_bytes()
    r = SESSION.get(url, timeout=35)
    r.raise_for_status()
    cp.write_bytes(r.content)
    return r.content


def parse_xlsx_sheet(xlsx_bytes: bytes, sheet_name: str) -> list[list[Any]]:
    z = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        ss_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in ss_root.findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
    wb_root = ET.fromstring(z.read("xl/workbook.xml"))
    rels_root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid_to_target = {rel.attrib.get("Id"): rel.attrib.get("Target", "").lstrip("/") for rel in rels_root}
    target = None
    for sh in wb_root.findall(".//m:sheet", ns):
        if sh.attrib.get("name", "").strip().lower() == sheet_name.strip().lower():
            rid = sh.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target = rid_to_target.get(rid)
            break
    if not target:
        raise ValueError(f"Sheet {sheet_name} not found")
    if not target.startswith("xl/"):
        target = "xl/" + target
    ws_root = ET.fromstring(z.read(target))

    def col_idx(ref: str) -> int:
        m = re.match(r"([A-Z]+)", ref)
        idx = 0
        for ch in (m.group(1) if m else "A"):
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
        return idx - 1

    rows: list[list[Any]] = []
    for row_el in ws_root.findall(".//m:sheetData/m:row", ns):
        rm: dict[int, Any] = {}
        mc = -1
        for c_el in row_el.findall("m:c", ns):
            ci = col_idx(c_el.attrib.get("r", "A1"))
            mc = max(mc, ci)
            t = c_el.attrib.get("t", "")
            v_el = c_el.find("m:v", ns)
            if t == "inlineStr":
                t_el = c_el.find(".//m:t", ns)
                val = t_el.text if t_el is not None else ""
            elif v_el is None or v_el.text is None:
                val = None
            elif t == "s":
                val = shared[int(v_el.text)]
            elif t == "str":
                val = v_el.text
            else:
                try:
                    val = float(v_el.text)
                except ValueError:
                    val = v_el.text
            rm[ci] = val
        if mc >= 0:
            rows.append([rm.get(i) for i in range(mc + 1)])
    return rows


def discover():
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
        clean_title = re.sub(r"^\d+\.\s*", "", p.stem).replace("_", "'")
        folder = parts[0]
        if p.name == "index.md":
            regions[folder] = {"slug": slug, "title": re.sub(r"^\d+\.\s*", "", folder), "path": p, "members": []}
        else:
            countries.append({"slug": slug, "title": clean_title, "folder": folder, "path": p})
    for c in countries:
        if c["folder"] in regions:
            regions[c["folder"]]["members"].append(c)
    return countries, regions


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    countries, regions = discover()
    print(f"Discovered {len(countries)} countries, {len(regions)} regions", flush=True)

    # 1. Load IMF DataMapper (debt, inflation, GDP growth)
    print("Loading IMF DataMapper...", flush=True)
    imf_debt_raw = load_or_fetch_json("imf_debt.json", "https://www.imf.org/external/datamapper/api/v1/GGXWDG_NGDP")
    imf_debt = imf_debt_raw["values"]["GGXWDG_NGDP"] if "values" in imf_debt_raw else imf_debt_raw
    imf_infl_raw = load_or_fetch_json("imf_infl.json", "https://www.imf.org/external/datamapper/api/v1/PCPIPCH")
    imf_infl = imf_infl_raw["values"]["PCPIPCH"] if "values" in imf_infl_raw else imf_infl_raw
    imf_gdp_raw = load_or_fetch_json("imf_gdp.json", "https://www.imf.org/external/datamapper/api/v1/NGDP_RPCH")
    imf_gdp = imf_gdp_raw["values"]["NGDP_RPCH"] if "values" in imf_gdp_raw else imf_gdp_raw

    # 2. Load RSF 2025 CSV
    print("Loading RSF 2025 Press Freedom...", flush=True)
    rsf_bytes = load_or_fetch_bytes("rsf_2025.csv", "https://rsf.org/sites/default/files/import_classement/2025.csv")
    rsf_by_iso: dict[str, dict[str, str]] = {}
    rsf_name_to_iso: dict[str, str] = {}
    rsf_scores: list[float] = []
    for row in csv.DictReader(io.StringIO(rsf_bytes.decode("utf-8-sig", errors="replace")), delimiter=";"):
        iso = (row.get("ISO") or "").strip().upper()
        if not iso:
            continue
        rsf_by_iso[iso] = row
        nm = (row.get("Country_EN") or "").strip()
        if nm:
            rsf_name_to_iso[norm(nm)] = iso
        try:
            rsf_scores.append(pf(row["Score 2025"]))
        except Exception:
            pass
    rsf_median = round(statistics.median(rsf_scores), 1) if rsf_scores else 55.0

    # 3. Load SIPRI 2024 XLSX Share of GDP
    print("Parsing SIPRI 2024 XLSX...", flush=True)
    sipri_bytes = load_or_fetch_bytes("sipri_2024.xlsx", "https://www.sipri.org/sites/default/files/SIPRI-Milex-data-1949-2024.xlsx")
    srows = parse_xlsx_sheet(sipri_bytes, "Share of GDP")
    shdr_idx = next(i for i, r in enumerate(srows[:15]) if r and str(r[0]).strip().lower() == "country")
    shdr = srows[shdr_idx]
    yr_cols = [(i, int(h)) for i, h in enumerate(shdr) if isinstance(h, (int, float)) and 2000 <= int(h) <= 2025]
    sipri_by_name: dict[str, dict[int, float]] = {}
    for r in srows[shdr_idx + 1:]:
        if not r or not r[0]:
            continue
        nm = norm(str(r[0]))
        ym = {}
        for ci, yr in yr_cols:
            if ci < len(r) and isinstance(r[ci], (int, float)) and math.isfinite(r[ci]) and r[ci] >= 0:
                ym[yr] = round(float(r[ci]) * 100.0, 2)
        if len(ym) >= 5:
            sipri_by_name[nm] = ym

    # SIPRI alias map to ISO3
    sipri_iso_aliases = {
        "united states of america": "USA", "russian federation": "RUS",
        "korea south": "KOR", "korea north": "PRK", "iran": "IRN",
        "syria": "SYR", "turkiye": "TUR", "turkey": "TUR", "czechia": "CZE",
        "bosnia and herzegovina": "BIH", "congo democratic republic of the": "COD",
        "congo republic of the": "COG", "cote d ivoire": "CIV",
        "myanmar": "MMR", "timor leste": "TLS", "eswatini": "SWZ",
        "brunei": "BRN", "laos": "LAO", "viet nam": "VNM", "vietnam": "VNM",
        "tanzania": "TZA", "venezuela": "VEN", "bolivia": "BOL", "moldova": "MDA",
        "north macedonia": "MKD", "cape verde": "CPV", "gambia": "GMB",
        "guinea bissau": "GNB", "united kingdom": "GBR",
    }

    # 4. Load WHO UHC Service Coverage Index
    print("Loading WHO GHO UHC...", flush=True)
    who_raw = load_or_fetch_json("who_uhc.json", "https://ghoapi.azureedge.net/api/UHC_INDEX_REPORTED")
    who_list = who_raw.get("value", []) if isinstance(who_raw, dict) else who_raw
    who_by_iso: dict[str, dict[int, float]] = defaultdict(dict)
    for r in who_list:
        if r.get("SpatialDimType") != "COUNTRY":
            continue
        iso = r.get("SpatialDim")
        yr = r.get("TimeDim")
        val = r.get("NumericValue")
        if iso and yr and val is not None:
            who_by_iso[iso][int(yr)] = round(float(val), 1)
    who_lat_vals = [ym[max(ym)] for ym in who_by_iso.values() if ym]
    who_median = round(statistics.median(who_lat_vals), 1) if who_lat_vals else 68.0

    # 5. Load UNHCR country-of-origin displacement (bulk paginated)
    print("Loading UNHCR country displacement...", flush=True)
    unhcr_by_iso: dict[str, dict[int, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: {"ref": 0.0, "asy": 0.0, "idp": 0.0}))
    try:
        for page in range(1, 6):
            d = SESSION.get(f"https://api.unhcr.org/population/v1/population/?limit=1000&page={page}&yearFrom=2015&yearTo=2024&coo_all=true", timeout=25).json()
            items = d.get("items", [])
            if not items:
                break
            for it in items:
                iso = (it.get("coo_iso") or "").strip().upper()
                yr = it.get("year")
                if not iso or iso == "-" or not yr:
                    continue
                yr_i = int(yr)
                unhcr_by_iso[iso][yr_i]["ref"] += float(it.get("refugees") or 0)
                unhcr_by_iso[iso][yr_i]["asy"] += float(it.get("asylum_seekers") or 0)
                unhcr_by_iso[iso][yr_i]["idp"] += float(it.get("idps") or 0)
            if page >= int(d.get("maxPages") or 1):
                break
            time.sleep(0.1)
    except Exception as e:
        print(f"  UNHCR warning: {e}", flush=True)

    # Map SIPRI names -> ISO3 via exact/alias/rsf
    wb_name_to_iso: dict[str, str] = {}
    for s, iso in SLUG_TO_ISO.items():
        wb_name_to_iso[norm(s)] = iso
    wb_name_to_iso.update(rsf_name_to_iso)
    wb_name_to_iso.update(sipri_iso_aliases)

    sipri_by_iso: dict[str, dict[int, float]] = {}
    for nm, ym in sipri_by_name.items():
        iso = wb_name_to_iso.get(nm)
        if iso and iso not in sipri_by_iso:
            sipri_by_iso[iso] = ym

    # Generate per-country charts
    counts = defaultdict(int)
    for c in countries:
        slug = c["slug"]
        title = c["title"]
        iso = SLUG_TO_ISO.get(slug) or rsf_name_to_iso.get(norm(title))
        if not iso:
            counts["no_iso"] += 1
            continue
        c["iso"] = iso

        # A. IMF Macro (Real GDP Growth vs Inflation, 2005-2026)
        g_ym = imf_gdp.get(iso, {})
        i_ym = imf_infl.get(iso, {})
        d_ym = imf_debt.get(iso, {})
        g_pts = [{"x": int(y), "y": round(float(v), 1)} for y, v in sorted(g_ym.items()) if 2005 <= int(y) <= 2026 and v is not None and -40 <= float(v) <= 60]
        i_pts = [{"x": int(y), "y": round(float(v), 1)} for y, v in sorted(i_ym.items()) if 2005 <= int(y) <= 2026 and v is not None and -15 <= float(v) <= 150]
        d_pts = [{"x": int(y), "y": round(float(v), 1)} for y, v in sorted(d_ym.items()) if 2005 <= int(y) <= 2026 and v is not None and 0 <= float(v) <= 350]
        if len(g_pts) >= 8 and len(i_pts) >= 8:
            write_chart(f"{slug}-imf-macro", {
                "type": "multi-line",
                "kicker": f"{title} · IMF Economic Outlook",
                "title": f"{title}: Real GDP growth vs. consumer inflation (2005–2026)",
                "subtitle": "Annual % change in real GDP and CPI inflation (IMF World Economic Outlook, incl. projections)",
                "yFormat": "percent",
                "yLabel": "Annual % change",
                "source": "International Monetary Fund (World Economic Outlook)",
                "sourceUrl": "https://www.imf.org/external/datamapper/",
                "series": [
                    {"id": "gdp", "label": "Real GDP growth", "color": C["teal"], "data": g_pts},
                    {"id": "infl", "label": "Inflation (CPI)", "color": C["rust"], "data": i_pts},
                ],
            })
            counts["imf"] += 1
        elif len(d_pts) >= 8:
            write_chart(f"{slug}-imf-macro", {
                "type": "single-area",
                "kicker": f"{title} · IMF Fiscal Data",
                "title": f"{title}: Public debt-to-GDP trajectory (2005–2026)",
                "subtitle": "General government gross debt as % of GDP (IMF World Economic Outlook)",
                "yFormat": "percent",
                "yLabel": "% of GDP",
                "minY": 0,
                "source": "International Monetary Fund (World Economic Outlook)",
                "sourceUrl": "https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO",
                "series": [{"id": "debt", "label": "Govt debt (% GDP)", "color": C["navy"], "data": d_pts}],
            })
            counts["imf"] += 1

        # B. RSF 2025 Press Freedom 5 Pillars
        rrow = rsf_by_iso.get(iso)
        if rrow:
            try:
                overall = round(pf(rrow["Score 2025"]), 1)
                rank = rrow.get("Rank", "").strip()
                bars = [
                    {"label": "Political", "value": round(pf(rrow["Political Context"]), 1)},
                    {"label": "Economic", "value": round(pf(rrow["Economic Context"]), 1)},
                    {"label": "Legal", "value": round(pf(rrow["Legal Context"]), 1)},
                    {"label": "Social", "value": round(pf(rrow["Social Context"]), 1)},
                    {"label": "Safety", "value": round(pf(rrow["Safety"]), 1)},
                ]
                bars.sort(key=lambda b: b["value"])
                for b in bars[:2]:
                    b["highlight"] = True
                write_chart(f"{slug}-rsf-press", {
                    "type": "lollipop",
                    "kicker": f"{title} · Press Freedom (RSF 2025)",
                    "title": f"{title} ranked #{rank} globally in press freedom ({overall}/100)",
                    "subtitle": "RSF 2025 World Press Freedom pillar scores (0–100, higher = freer press)",
                    "yFormat": "decimal1",
                    "source": "Reporters Without Borders (RSF World Press Freedom Index 2025)",
                    "sourceUrl": "https://rsf.org/en/index",
                    "referenceLine": {"value": rsf_median, "label": f"Global median: {rsf_median}"},
                    "bars": bars,
                })
                counts["rsf"] += 1
            except Exception:
                pass

        # C. SIPRI Military Spending (% GDP)
        sym = sipri_by_iso.get(iso)
        if sym:
            pts = [{"x": y, "y": sym[y]} for y in sorted(sym) if 2000 <= y <= 2024]
            if len(pts) >= 6:
                write_chart(f"{slug}-sipri-defense", {
                    "type": "single-area",
                    "kicker": f"{title} · SIPRI Defense Data",
                    "title": f"{title}: Military spending stood at {pts[-1]['y']:.1f}% of GDP ({pts[-1]['x']})",
                    "subtitle": "Annual military expenditure as % of GDP (2000–2024, SIPRI)",
                    "yFormat": "percent",
                    "yLabel": "% of GDP",
                    "minY": 0,
                    "source": "Stockholm International Peace Research Institute (SIPRI)",
                    "sourceUrl": "https://www.sipri.org/databases/milex",
                    "series": [{"id": "mil", "label": "Military (% GDP)", "color": C["rust"], "data": pts}],
                })
                counts["sipri"] += 1

        # D. WHO UHC Service Coverage Index
        wym = who_by_iso.get(iso)
        if wym and len(wym) >= 2:
            ys = sorted(wym)
            e_y, l_y = ys[0], ys[-1]
            if l_y > e_y:
                write_chart(f"{slug}-who-health", {
                    "type": "horizontal-bar",
                    "kicker": f"{title} · WHO Health Coverage",
                    "title": f"{title}: UHC Service Coverage Index moved from {wym[e_y]:.0f} ({e_y}) to {wym[l_y]:.0f} ({l_y})",
                    "subtitle": "WHO Universal Health Coverage Service Coverage Index (0–100) vs. global median",
                    "yFormat": "number",
                    "source": "World Health Organization (Global Health Observatory)",
                    "sourceUrl": "https://www.who.int/data/gho",
                    "referenceLine": {"value": who_median, "label": f"Global median: {who_median:.0f}"},
                    "bars": [
                        {"label": f"{title} ({e_y})", "value": round(wym[e_y], 0), "highlight": False},
                        {"label": f"{title} ({l_y})", "value": round(wym[l_y], 0), "highlight": True},
                        {"label": "Global median", "value": round(who_median, 0), "highlight": False},
                    ],
                })
                counts["who"] += 1

        # E. UNHCR Forced Displacement (if >= 5,000 displaced in peak year)
        uym = unhcr_by_iso.get(iso)
        if uym:
            ys = sorted(uym)
            peak = max(uym[y]["ref"] + uym[y]["asy"] + uym[y]["idp"] for y in ys)
            if peak >= 10000 and len(ys) >= 5:
                rpts = [{"x": y, "y": round(uym[y]["ref"] / 1000.0, 1)} for y in ys]
                ipts = [{"x": y, "y": round(uym[y]["idp"] / 1000.0, 1)} for y in ys]
                apts = [{"x": y, "y": round(uym[y]["asy"] / 1000.0, 1)} for y in ys]
                slist = [{"id": "ref", "label": "Refugees (K)", "color": C["rust"], "data": rpts}]
                if max(p["y"] for p in ipts) >= 5:
                    slist.append({"id": "idp", "label": "Internally displaced (K)", "color": C["navy"], "data": ipts})
                if max(p["y"] for p in apts) >= 2:
                    slist.append({"id": "asy", "label": "Asylum seekers (K)", "color": C["ochre"], "data": apts})
                write_chart(f"{slug}-unhcr-displacement", {
                    "type": "multi-line",
                    "kicker": f"{title} · UNHCR Displacement",
                    "title": f"Forced displacement originating from {title} (thousands, {ys[0]}–{ys[-1]})",
                    "subtitle": "Refugees, asylum seekers, and internally displaced persons (thousands, UNHCR)",
                    "yFormat": "thousands",
                    "yLabel": "People (thousands)",
                    "minY": 0,
                    "source": "UNHCR Refugee Data Finder API",
                    "sourceUrl": "https://www.unhcr.org/refugee-statistics/",
                    "series": slist,
                })
                counts["unhcr"] += 1

    # Regional Hub Charts (IMF Debt, RSF Press, SIPRI Defense)
    for folder, reg in sorted(regions.items()):
        rslug = reg["slug"]
        rtitle = reg["title"]
        members = [m for m in reg["members"] if m.get("iso")]

        # IMF Debt
        dbars = []
        for m in members:
            ym = imf_debt.get(m["iso"], {})
            ys = [int(y) for y in ym if 2020 <= int(y) <= 2025 and ym[y] is not None]
            if ys:
                ly = max(ys)
                dbars.append({"label": m["title"][:20], "value": round(float(ym[str(ly)]), 1), "year": ly})
        dbars.sort(key=lambda b: b["value"], reverse=True)
        if len(dbars) >= 3:
            med = round(statistics.median(b["value"] for b in dbars), 1)
            for b in dbars[:2]:
                b["highlight"] = True
            write_chart(f"{rslug}-imf-debt", {
                "type": "lollipop",
                "kicker": f"{rtitle} · IMF Fiscal Outlook",
                "title": f"{rtitle}: Government gross debt as % of GDP across regional economies",
                "subtitle": "Latest general government gross debt (% of GDP, IMF World Economic Outlook)",
                "yFormat": "percent",
                "source": "International Monetary Fund (World Economic Outlook)",
                "sourceUrl": "https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO",
                "referenceLine": {"value": med, "label": f"Regional median: {med}%"},
                "bars": dbars[:12],
            })
            counts["reg_imf"] += 1

        # RSF Press Freedom
        rbars = []
        for m in members:
            rr = rsf_by_iso.get(m["iso"])
            if rr:
                try:
                    rbars.append({"label": m["title"][:20], "value": round(pf(rr["Score 2025"]), 1)})
                except Exception:
                    pass
        rbars.sort(key=lambda b: b["value"], reverse=True)
        if len(rbars) >= 3:
            for b in rbars[-2:]:
                b["highlight"] = True
            write_chart(f"{rslug}-rsf-press", {
                "type": "horizontal-bar",
                "kicker": f"{rtitle} · Press Freedom (RSF 2025)",
                "title": f"{rtitle}: Press freedom scores vary widely across the region",
                "subtitle": "RSF 2025 World Press Freedom Index (0–100, higher = freer press)",
                "yFormat": "decimal1",
                "source": "Reporters Without Borders (RSF World Press Freedom Index 2025)",
                "sourceUrl": "https://rsf.org/en/index",
                "referenceLine": {"value": rsf_median, "label": f"Global median: {rsf_median}"},
                "bars": rbars[:12],
            })
            counts["reg_rsf"] += 1

        # SIPRI Defense
        mbars = []
        for m in members:
            ym = sipri_by_iso.get(m["iso"])
            if ym:
                ly = max(ym)
                mbars.append({"label": m["title"][:20], "value": round(ym[ly], 2), "year": ly})
        mbars.sort(key=lambda b: b["value"], reverse=True)
        if len(mbars) >= 3:
            for b in mbars[:2]:
                b["highlight"] = True
            write_chart(f"{rslug}-sipri-milex", {
                "type": "horizontal-bar",
                "kicker": f"{rtitle} · SIPRI Defense Spending",
                "title": f"{rtitle}: Military spending as % of GDP across regional states",
                "subtitle": "Latest defense expenditure as % of GDP (SIPRI Military Expenditure Database)",
                "yFormat": "percent",
                "source": "Stockholm International Peace Research Institute (SIPRI)",
                "sourceUrl": "https://www.sipri.org/databases/milex",
                "bars": mbars[:12],
            })
            counts["reg_sipri"] += 1

    print("\n=== COUNTRY/REGIONAL DIVERSE CHARTS SUMMARY ===", flush=True)
    for k, v in sorted(counts.items()):
        print(f"  {k:12s}: {v}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
