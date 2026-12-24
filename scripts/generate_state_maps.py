#!/usr/bin/env python3
"""Generate official 2026 (120th Congress) red/blue Congressional District SVG maps
for all 57 pages under docs/6. Endorsements/State By State/.

Data sources (100% live, public, cached outside git in scratch/cd120/):
  - Boundaries: U.S. Census Bureau TIGERweb Legislative MapServer Layer 0
    (120th Congressional Districts — reflects all 2025-2026 redistricting!)
  - Results: Verified 435 voting + 6 non-voting 120th Congress House roster
    parsed from Wikipedia's 120th_United_States_Congress article.
  - Background context: Natural Earth admin-1 & countries (already cached).

Usage:
    python scripts/generate_state_maps.py
    python scripts/generate_state_maps.py --only kansas,usa-overview
"""

from __future__ import annotations

import argparse
import html
import json
import math
import pathlib
import sys
import time
import urllib.parse
import urllib.request
from typing import Any

from shapely.geometry import Polygon

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import generate_fp_maps as gm

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "static" / "maps" / "states"
NE_DIR = gm.CACHE_DIR
CD_DIR = pathlib.Path(
    r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch\cd120"
)
RESULTS_PATH = CD_DIR / "house_2026_results.json"

TIGERWEB_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer/0/query"
SOURCE_LABEL = "U.S. Census Bureau (120th Congress) & 2026 Election Results"
SOURCE_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer/0"
UA = "UPP-Platform/1.0 (https://unitedprogressparty.com; civic-accountability)"

W = gm.W
H = gm.H
EARTH_RADIUS_KM = gm.EARTH_RADIUS_KM

# (fips, postal, slug, name, region, cap_name, cap_lon, cap_lat)
STATES_51: list[tuple[str, str, str, str, str, str, float, float]] = [
    ("01", "AL", "alabama", "Alabama", "South", "Montgomery", -86.3077, 32.3777),
    ("02", "AK", "alaska", "Alaska", "West", "Juneau", -134.4197, 58.3019),
    ("04", "AZ", "arizona", "Arizona", "West", "Phoenix", -112.0740, 33.4484),
    ("05", "AR", "arkansas", "Arkansas", "South", "Little Rock", -92.2896, 34.7465),
    ("06", "CA", "california", "California", "West", "Sacramento", -121.4944, 38.5816),
    ("08", "CO", "colorado", "Colorado", "West", "Denver", -104.9903, 39.7392),
    ("09", "CT", "connecticut", "Connecticut", "Northeast", "Hartford", -72.6734, 41.7658),
    ("10", "DE", "delaware", "Delaware", "South", "Dover", -75.5244, 39.1582),
    ("12", "FL", "florida", "Florida", "South", "Tallahassee", -84.2807, 30.4383),
    ("13", "GA", "georgia", "Georgia", "South", "Atlanta", -84.3880, 33.7490),
    ("15", "HI", "hawaii", "Hawaii", "West", "Honolulu", -157.8583, 21.3069),
    ("16", "ID", "idaho", "Idaho", "West", "Boise", -116.2023, 43.6150),
    ("17", "IL", "illinois", "Illinois", "Midwest", "Springfield", -89.6501, 39.7817),
    ("18", "IN", "indiana", "Indiana", "Midwest", "Indianapolis", -86.1581, 39.7684),
    ("19", "IA", "iowa", "Iowa", "Midwest", "Des Moines", -93.6250, 41.5868),
    ("20", "KS", "kansas", "Kansas", "Midwest", "Topeka", -95.6752, 39.0473),
    ("21", "KY", "kentucky", "Kentucky", "South", "Frankfort", -84.8733, 38.2009),
    ("22", "LA", "louisiana", "Louisiana", "South", "Baton Rouge", -91.1871, 30.4515),
    ("23", "ME", "maine", "Maine", "Northeast", "Augusta", -69.7795, 44.3106),
    ("24", "MD", "maryland", "Maryland", "South", "Annapolis", -76.4922, 38.9784),
    ("25", "MA", "massachusetts", "Massachusetts", "Northeast", "Boston", -71.0589, 42.3601),
    ("26", "MI", "michigan", "Michigan", "Midwest", "Lansing", -84.5555, 42.7325),
    ("27", "MN", "minnesota", "Minnesota", "Midwest", "Saint Paul", -93.0900, 44.9537),
    ("28", "MS", "mississippi", "Mississippi", "South", "Jackson", -90.1848, 32.2988),
    ("29", "MO", "missouri", "Missouri", "Midwest", "Jefferson City", -92.1735, 38.5767),
    ("30", "MT", "montana", "Montana", "West", "Helena", -112.0391, 46.5884),
    ("31", "NE", "nebraska", "Nebraska", "Midwest", "Lincoln", -96.7026, 40.8136),
    ("32", "NV", "nevada", "Nevada", "West", "Carson City", -119.7674, 39.1638),
    ("33", "NH", "new-hampshire", "New Hampshire", "Northeast", "Concord", -71.5376, 43.2081),
    ("34", "NJ", "new-jersey", "New Jersey", "Northeast", "Trenton", -74.7699, 40.2206),
    ("35", "NM", "new-mexico", "New Mexico", "West", "Santa Fe", -105.9378, 35.6870),
    ("36", "NY", "new-york", "New York", "Northeast", "Albany", -73.7562, 42.6526),
    ("37", "NC", "north-carolina", "North Carolina", "South", "Raleigh", -78.6382, 35.7796),
    ("38", "ND", "north-dakota", "North Dakota", "Midwest", "Bismarck", -100.7837, 46.8083),
    ("39", "OH", "ohio", "Ohio", "Midwest", "Columbus", -82.9988, 39.9612),
    ("40", "OK", "oklahoma", "Oklahoma", "South", "Oklahoma City", -97.5164, 35.4676),
    ("41", "OR", "oregon", "Oregon", "West", "Salem", -123.0351, 44.9429),
    ("42", "PA", "pennsylvania", "Pennsylvania", "Northeast", "Harrisburg", -76.8867, 40.2732),
    ("44", "RI", "rhode-island", "Rhode Island", "Northeast", "Providence", -71.4128, 41.8240),
    ("45", "SC", "south-carolina", "South Carolina", "South", "Columbia", -81.0348, 34.0007),
    ("46", "SD", "south-dakota", "South Dakota", "Midwest", "Pierre", -100.3510, 44.3668),
    ("47", "TN", "tennessee", "Tennessee", "South", "Nashville", -86.7816, 36.1627),
    ("48", "TX", "texas", "Texas", "South", "Austin", -97.7431, 30.2672),
    ("49", "UT", "utah", "Utah", "West", "Salt Lake City", -111.8910, 40.7608),
    ("50", "VT", "vermont", "Vermont", "Northeast", "Montpelier", -72.5754, 44.2601),
    ("51", "VA", "virginia", "Virginia", "South", "Richmond", -77.4360, 37.5407),
    ("53", "WA", "washington", "Washington", "West", "Olympia", -122.9007, 47.0379),
    ("54", "WV", "west-virginia", "West Virginia", "South", "Charleston", -81.6326, 38.3498),
    ("55", "WI", "wisconsin", "Wisconsin", "Midwest", "Madison", -89.4012, 43.0731),
    ("56", "WY", "wyoming", "Wyoming", "West", "Cheyenne", -104.8202, 41.1400),
    ("11", "DC", "district-of-columbia", "District of Columbia", "Federal District", "Washington, D.C.", -77.0369, 38.9072),
]

TERRITORIES: list[tuple[str, str, str, str, str, str, str, float, float, tuple[float, float, float]]] = [
    ("72", "PR", "puerto-rico", "Puerto Rico", "PRI", "Caribbean", "San Juan", -66.1057, 18.4655, (-66.5, 18.2, 650.0)),
    ("66", "GU", "guam", "Guam", "GUM", "Western Pacific", "Hagåtña", 144.7489, 13.4757, (144.8, 13.8, 650.0)),
    ("78", "VI", "u-s-virgin-islands", "U.S. Virgin Islands", "VIR", "Caribbean", "Charlotte Amalie", -64.9307, 18.3419, (-65.1, 18.1, 450.0)),
    ("69", "MP", "northern-mariana-islands", "Northern Mariana Islands", "MNP", "Western Pacific", "Saipan", 145.7270, 15.1833, (145.5, 15.8, 700.0)),
    ("60", "AS", "american-samoa", "American Samoa", "ASM", "South Pacific", "Pago Pago", -170.7020, -14.2756, (-170.8, -14.2, 550.0)),
]

STATE_FRAME_OVERRIDES: dict[str, tuple[float, float, float]] = {
    "alaska": (-152.5, 63.8, 2250.0),
    "hawaii": (-157.5, 20.6, 780.0),
    "district-of-columbia": (-77.12, 38.90, 440.0),
    "rhode-island": (-71.48, 41.70, 450.0),
    "delaware": (-75.50, 39.00, 470.0),
    "connecticut": (-72.70, 41.60, 460.0),
    "new-jersey": (-74.60, 40.10, 490.0),
    "massachusetts": (-71.80, 42.15, 510.0),
    "maryland": (-77.10, 38.95, 520.0),
    "vermont": (-72.70, 44.00, 500.0),
    "new-hampshire": (-71.60, 43.90, 500.0),
    "california": (-119.3, 37.2, 1340.0),
    "texas": (-99.5, 31.3, 1580.0),
    "florida": (-83.2, 27.9, 1080.0),
    "new-york": (-75.8, 42.85, 860.0),
    "pennsylvania": (-77.7, 40.9, 760.0),
    "kansas": (-98.3, 38.5, 760.0),
}

TERRITORY_REGION_PEERS: dict[str, list[str]] = {
    "PRI": ["DOM", "HTI", "CUB", "JAM", "VIR", "VGB", "AIA", "KNA", "ATG", "GLP", "DMA", "BRB", "CUW", "ABW"],
    "VIR": ["PRI", "VGB", "AIA", "SXM", "BLM", "KNA", "ATG", "DOM", "MSR", "GLP"],
    "GUM": ["MNP", "FSM", "PLW", "PHL"],
    "MNP": ["GUM", "FSM", "PLW"],
    "ASM": ["WSM", "TON", "COK", "NIU", "WLF", "FJI"],
}

COMPACT_FIPS = {"09", "10", "11", "24", "25", "33", "34", "44", "50", "60", "66", "69", "72", "78"}

CD_STYLES = """    .upp-map-ocean { fill: #e9f0f3; }
    .upp-map-graticule { fill: none; stroke: rgba(16, 43, 58, 0.09); stroke-width: 0.8; }
    .upp-map-land { fill: #e5e1d6; stroke: #c5bfb0; stroke-width: 0.65; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-neighbor-state { fill: #dce4e8; stroke: #b4c3cb; stroke-width: 0.7; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-dem { fill: #2b6cb0; stroke: #f4f7f9; stroke-width: 0.8; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-rep { fill: #c0483e; stroke: #f4f7f9; stroke-width: 0.8; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-ind { fill: #7a68a6; stroke: #f4f7f9; stroke-width: 0.8; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-dem-us { fill: #2b6cb0; stroke: rgba(244, 247, 249, 0.65); stroke-width: 0.35; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-rep-us { fill: #c0483e; stroke: rgba(244, 247, 249, 0.65); stroke-width: 0.35; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-cd-ind-us { fill: #7a68a6; stroke: rgba(244, 247, 249, 0.65); stroke-width: 0.35; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-state-outline { fill: none; stroke: #f4f7f9; stroke-width: 1.05; stroke-linejoin: round; }
    .upp-map-locator-ring { fill: rgba(16, 43, 58, 0.08); stroke: #102b3a; stroke-width: 1.4; }
    .upp-map-cap-ring { fill: #ffffff; }
    .upp-map-cap-dot { fill: #102b3a; }
    .upp-map-cd-num { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 9.5px; font-weight: 700; fill: #ffffff; paint-order: stroke; stroke: rgba(16, 43, 58, 0.55); stroke-width: 2.2px; stroke-linejoin: round; }
    .upp-map-label-capital { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10.5px; font-weight: 700; fill: #102b3a; paint-order: stroke; stroke: #ffffff; stroke-width: 3.1px; stroke-linejoin: round; }
    .upp-map-label-neighbor { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10px; font-weight: 500; fill: #465b67; paint-order: stroke; stroke: #e9f0f3; stroke-width: 2.9px; stroke-linejoin: round; }
    .upp-map-label-target { font-family: Georgia, 'Times New Roman', serif; font-size: 12.5px; font-weight: 700; letter-spacing: 0.08em; fill: #102b3a; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.4px; stroke-linejoin: round; }
    .upp-map-frame { fill: none; stroke: rgba(16, 43, 58, 0.22); stroke-width: 1; }
    .upp-map-globe-backdrop { fill: rgba(255, 255, 255, 0.82); }
    .upp-map-globe-ocean { fill: #dce7ec; }
    .upp-map-globe-graticule { fill: none; stroke: rgba(16, 43, 58, 0.11); stroke-width: 0.6; }
    .upp-map-globe-land { fill: #d5cfc1; stroke: #b4ad9d; stroke-width: 0.45; }
    .upp-map-globe-target { fill: #1d6576; stroke: #103d48; stroke-width: 0.6; }
    .upp-map-globe-halo { fill: rgba(29, 101, 118, 0.16); stroke: #1d6576; stroke-width: 0.9; }
    .upp-map-globe-rim { fill: none; stroke: rgba(16, 43, 58, 0.42); stroke-width: 1.1; }
    .upp-map-scale-bg { fill: rgba(233, 240, 243, 0.84); }
    .upp-map-scale-line { fill: none; stroke: #102b3a; stroke-width: 1.3; stroke-linecap: square; }
    .upp-map-scale-text { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 9.5px; font-weight: 600; fill: #102b3a; letter-spacing: 0.03em; }
    .upp-map-legend-bg { fill: rgba(255, 255, 255, 0.90); stroke: rgba(16, 43, 58, 0.18); stroke-width: 1; }
    .upp-map-legend-text { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10.5px; font-weight: 650; fill: #102b3a; }"""


def fetch_cd120_state(fips: str) -> dict[str, Any]:
    CD_DIR.mkdir(parents=True, exist_ok=True)
    path = CD_DIR / f"cd120_{fips}.geojson"
    if path.exists() and path.stat().st_size > 200:
        return json.loads(path.read_text(encoding="utf-8"))

    offset = "0.015" if fips == "02" else ("0.002" if fips in COMPACT_FIPS else "0.008")
    params = urllib.parse.urlencode({
        "where": f"STATE='{fips}'",
        "outFields": "STATE,CD120,BASENAME,NAME,GEOID,INTPTLAT,INTPTLON",
        "maxAllowableOffset": offset,
        "geometryPrecision": "4",
        "f": "geojson",
    })
    url = f"{TIGERWEB_URL}?{params}"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=60).read()
            gj = json.loads(raw.decode("utf-8"))
            path.write_bytes(raw)
            return gj
        except Exception as e:
            if attempt == 3:
                raise
            print(f"  TIGERweb retry {attempt+1} for FIPS {fips}: {e}")
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def fetch_all_cd120() -> dict[str, dict[str, Any]]:
    all_fips = [row[0] for row in STATES_51] + [row[0] for row in TERRITORIES]
    out: dict[str, dict[str, Any]] = {}
    fetched = 0
    for fips in all_fips:
        p = CD_DIR / f"cd120_{fips}.geojson"
        existed = p.exists() and p.stat().st_size > 200
        out[fips] = fetch_cd120_state(fips)
        if not existed:
            fetched += 1
            print(f"  Fetched CD120 FIPS {fips}: {len(out[fips].get('features', []))} district(s)")
            time.sleep(0.15)
    print(f"CD120 ready: {len(out)} jurisdictions ({fetched} newly downloaded)")
    return out


def party_class(party: str, national: bool = False) -> str:
    suf = "-us" if national else ""
    if party == "D":
        return f"upp-map-cd-dem{suf}"
    if party == "R":
        return f"upp-map-cd-rep{suf}"
    return f"upp-map-cd-ind{suf}"


def build_legend_svg(items: list[tuple[str, str]]) -> tuple[str, tuple[float, float, float, float]]:
    """Build top-right editorial legend pill: items = [(hex_color, label_text), ...]."""
    pad_x = 12.0
    gap = 14.0
    widths = [14.0 + len(lbl) * 6.3 for _, lbl in items]
    total_w = pad_x * 2 + sum(widths) + gap * max(0, len(items) - 1)
    bh = 28.0
    x0 = W - 18.0 - total_w
    y0 = 14.0
    parts = [
        f'    <g class="upp-map-legend">',
        f'      <rect x="{gm.fmt(x0)}" y="{gm.fmt(y0)}" width="{gm.fmt(total_w)}" height="{gm.fmt(bh)}" rx="14" class="upp-map-legend-bg" />',
    ]
    cx = x0 + pad_x
    for (col, lbl), iw in zip(items, widths):
        parts.append(f'      <circle cx="{gm.fmt(cx + 4.5)}" cy="{gm.fmt(y0 + bh / 2)}" r="4.5" fill="{col}" />')
        parts.append(f'      <text x="{gm.fmt(cx + 13)}" y="{gm.fmt(y0 + bh / 2 + 3.5)}" class="upp-map-legend-text">{html.escape(lbl)}</text>')
        cx += iw + gap
    parts.append("    </g>")
    return "\n".join(parts), (x0 - 4, y0 - 4, W, y0 + bh + 6)


def filter_homeland(fips: str, geom: dict[str, Any]) -> list[Any]:
    polys = list(gm.iter_polygons(geom))
    if fips == "15":
        f = gm.filter_polygons_by_bbox(geom, (-161.0, 18.5, -154.5, 22.5))
        return f or polys
    if fips == "02":
        f = gm.filter_polygons_by_bbox(geom, (-172.0, 54.0, -129.0, 72.0))
        return f or polys
    return polys


def render_state_cd_map(
    fips: str,
    postal: str,
    slug: str,
    name: str,
    region: str,
    cap_name: str,
    cap_lon: float,
    cap_lat: float,
    cd_gj: dict[str, Any],
    results: dict[str, dict[str, Any]],
    us_states_ne: dict[str, dict[str, Any]],
    data: dict[str, Any],
) -> pathlib.Path:
    state_feat_ne = us_states_ne.get(postal)
    probe_polys = filter_homeland(fips, state_feat_ne["geometry"]) if state_feat_ne else []
    clon, clat, r_km = gm.spherical_centroid_and_radius(probe_polys, (cap_lon, cap_lat))

    if slug in STATE_FRAME_OVERRIDES:
        lon0, lat0, view_radius_km = STATE_FRAME_OVERRIDES[slug]
    else:
        lon0, lat0 = clon, clat
        view_radius_km = max(480.0, min(2200.0, r_km * 3.1))

    ang_rad = view_radius_km / EARTH_RADIUS_KM
    scale_px = (W / 2.0) / (2.0 * math.sin(ang_rad / 2.0))
    cx, cy = W / 2.0, H / 2.0

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = gm.laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    # Background non-U.S. countries
    land_paths: list[str] = []
    for feat in data["countries_50m"]["features"]:
        if gm.feature_iso(feat.get("properties", {})) == "USA":
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.55)
            if d:
                parts = [d]
                for hole in poly[1:]:
                    hd, _ = gm.ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=0.55)
                    if hd:
                        parts.append(hd)
                land_paths.append(" ".join(parts))

    # Neighboring U.S. states (muted slate)
    neighbor_paths: list[str] = []
    neighbor_candidates: list[tuple[float, str, float, float]] = []
    for st_postal, feat in us_states_ne.items():
        if st_postal == postal:
            continue
        max_span_n = 0.0
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, span = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.55)
            if d:
                max_span_n = max(max_span_n, span)
                parts = [d]
                for hole in poly[1:]:
                    hd, _ = gm.ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=0.55)
                    if hd:
                        parts.append(hd)
                neighbor_paths.append(" ".join(parts))
        if max_span_n > 22.0:
            lp = gm.largest_poly(filter_homeland("15" if st_postal == "HI" else ("02" if st_postal == "AK" else ""), feat["geometry"]))
            nlon, nlat, _ = gm.spherical_centroid_and_radius(lp)
            xu, yu, cos_c = gm.laea_project(nlon, nlat, lon0, lat0)
            if cos_c > 0.15:
                px, py = cx + xu * scale_px, cy - yu * scale_px
                if 36 < px < W - 36 and 32 < py < H - 30:
                    neighbor_candidates.append((max_span_n, str(feat["properties"].get("name") or st_postal), px, py))

    # Target state's 120th Congressional Districts
    cd_svg_paths: list[str] = []
    cd_label_candidates: list[tuple[float, str, float, float]] = []
    party_counts: dict[str, int] = {"D": 0, "R": 0, "I": 0}
    max_target_span = 0.0
    features = [f for f in cd_gj.get("features", []) if str(f.get("properties", {}).get("CD120") or "00").zfill(2) != "ZZ"]
    for feat in features:
        props = feat.get("properties", {})
        cd_code = str(props.get("CD120") or "00").zfill(2)
        key = f"{fips}{cd_code}"
        rec = results.get(key)
        if not rec:
            raise ValueError(f"Unmatched district key {key} in {name} ({props})")
        party = rec["party"]
        party_counts[party] = party_counts.get(party, 0) + 1
        cls = party_class(party, national=False)

        polys = list(gm.iter_polygons(feat.get("geometry")))
        best_poly = None
        best_span = 0.0
        ds: list[str] = []
        for poly in polys:
            d, span = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.4, keep_tiny=True)
            if not d:
                continue
            max_target_span = max(max_target_span, span)
            if span > best_span:
                best_span = span
                best_poly = poly
            parts = [d]
            for hole in poly[1:]:
                hd, _ = gm.ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=0.4)
                if hd:
                    parts.append(hd)
            ds.append(" ".join(parts))

        if ds:
            cd_svg_paths.append(f'    <path d="{" ".join(ds)}" class="{cls}" />')

        if best_poly and best_span >= 24.0:
            # Compute visual representative point in projected screen space
            try:
                pts_scr = [proj(c[0], c[1]) for c in best_poly[0]]
                rp = Polygon(pts_scr).representative_point()
                lx, ly = rp.x, rp.y
            except Exception:
                plon, plat, _ = gm.spherical_centroid_and_radius([best_poly])
                lx, ly = proj(plon, plat)
            lbl = "AL" if cd_code == "00" else ("DC" if cd_code == "98" else str(int(cd_code)))
            if 18 < lx < W - 18 and 18 < ly < H - 18:
                cd_label_candidates.append((best_span, lbl, lx, ly))

    # Legend pill
    if fips == "11":
        p = results["1198"]["party"]
        col = "#2b6cb0" if p == "D" else "#c0483e"
        legend_items = [(col, f"Delegate ({p})")]
        subtitle = "2026 House: Non-Voting Delegate (D) · Federal District" if p == "D" else f"2026 House: Non-Voting Delegate ({p})"
    elif len(features) == 1:
        only_p = "D" if party_counts.get("D", 0) else "R"
        col = "#2b6cb0" if only_p == "D" else "#c0483e"
        legend_items = [(col, f"At-Large ({only_p})")]
        subtitle = f"Capital: {cap_name} · 2026 House: At-Large ({only_p})"
    else:
        legend_items = []
        if party_counts.get("D", 0):
            legend_items.append(("#2b6cb0", f"Dem {party_counts['D']}"))
        if party_counts.get("R", 0):
            legend_items.append(("#c0483e", f"Rep {party_counts['R']}"))
        if party_counts.get("I", 0):
            legend_items.append(("#7a68a6", f"Ind {party_counts['I']}"))
        subtitle = f"Capital: {cap_name} · 2026 U.S. House: {party_counts.get('D',0)}D – {party_counts.get('R',0)}R"

    legend_svg, legend_box = build_legend_svg(legend_items)

    # Collision exclusion zones
    occupied: list[tuple[float, float, float, float]] = [
        (0.0, H - 128.0, 128.0, H),       # mini globe
        (W - 200.0, H - 52.0, W, H),      # scale bar
        legend_box,                        # top-right seat-split legend
    ]

    # Graticule
    grat_step = 2 if view_radius_km <= 650 else (5 if view_radius_km <= 1500 else 10)
    grat_paths = gm.build_graticule(lon0, lat0, scale_px, cx, cy, step=grat_step)

    scale_km = gm.choose_scale_km(scale_px)
    bar_px = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0) * scale_px
    sb_x2, sb_y = W - 24, H - 24
    sb_x1 = sb_x2 - bar_px

    t_lon, t_lat, _ = gm.spherical_centroid_and_radius(probe_polys, (cap_lon, cap_lat))
    tx, ty = proj(t_lon, t_lat)

    globe_lon, globe_lat = (clon, clat) if fips in ("02", "15") else (-96.5, 38.5)
    clip_main = f"upp-map-clip-cd-{slug}"
    clip_globe = f"upp-map-globe-clip-cd-{slug}"
    globe_svg = gm.build_globe_inset(
        data["land_110m"], probe_polys, globe_lon, globe_lat,
        gx=68, gy=H - 68, gr=48, clip_id=clip_globe, is_region=False,
    )

    kicker = "2026 Congressional Districts · Federal District" if fips == "11" else f"2026 Congressional Districts · {region}"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="2026 Congressional district map of {html.escape(name)}" '
        f'class="upp-map-svg" '
        f'data-kicker="{html.escape(kicker)}" '
        f'data-title="{html.escape(name)}" '
        f'data-subtitle="{html.escape(subtitle)}" '
        f'data-region="{html.escape(region)}" '
        f'data-projection="Lambert Azimuthal Equal-Area" '
        f'data-source="{html.escape(SOURCE_LABEL)}" '
        f'data-source-url="{html.escape(SOURCE_URL)}">',
        "  <style>",
        CD_STYLES,
        "  </style>",
        "  <defs>",
        f'    <clipPath id="{clip_main}"><rect x="0" y="0" width="{W}" height="{H}" rx="4" /></clipPath>',
        f'    <clipPath id="{clip_globe}"><circle cx="68" cy="{H - 68}" r="52" /></clipPath>',
        "  </defs>",
        f'  <g clip-path="url(#{clip_main})">',
        f'    <rect x="0" y="0" width="{W}" height="{H}" class="upp-map-ocean" />',
    ]
    for gd in grat_paths:
        lines.append(f'    <path d="{gd}" class="upp-map-graticule" />')
    if land_paths:
        lines.append(f'    <path d="{" ".join(land_paths)}" class="upp-map-land" />')
    if neighbor_paths:
        lines.append(f'    <path d="{" ".join(neighbor_paths)}" class="upp-map-neighbor-state" />')
    lines.extend(cd_svg_paths)

    # Locator ring for tiny DC
    if max_target_span < 28.0 and 12 < tx < W - 12 and 12 < ty < H - 12:
        lines.append(f'    <circle cx="{gm.fmt(tx)}" cy="{gm.fmt(ty)}" r="13" class="upp-map-locator-ring" />')
        occupied.append((tx - 15, ty - 15, tx + 15, ty + 15))
        lines.append(f'    <text x="{gm.fmt(tx + 17)}" y="{gm.fmt(ty + 4)}" text-anchor="start" class="upp-map-label-target">WASHINGTON, D.C.</text>')

    # Neighbor state labels (up to 6)
    neighbor_candidates.sort(key=lambda item: item[0], reverse=True)
    placed_n = 0
    seen_n = {name.lower()}
    for _, nm, px, py in neighbor_candidates:
        if placed_n >= 6 or nm.lower() in seen_n:
            continue
        pos = gm.try_place_label(nm, px, py, 10.0, occupied, [(0, 4, "middle"), (0, -8, "middle")])
        if pos:
            lines.append(f'    <text x="{gm.fmt(pos[0])}" y="{gm.fmt(pos[1])}" text-anchor="{pos[2]}" class="upp-map-label-neighbor">{html.escape(nm)}</text>')
            seen_n.add(nm.lower())
            placed_n += 1

    # Capital dot + label (reserve dot space first)
    kx, ky = proj(cap_lon, cap_lat)
    if 14 < kx < W - 14 and 14 < ky < H - 14 and fips != "11" and max_target_span >= 28.0:
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="4.4" class="upp-map-cap-ring" />')
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="2.8" class="upp-map-cap-dot" />')
        occupied.append((kx - 6, ky - 6, kx + 6, ky + 6))
        c_pos = gm.try_place_label(
            cap_name, kx, ky, 10.5, occupied,
            [(9, 4, "start"), (-9, 4, "end"), (9, -8, "start"), (-9, -8, "end"), (0, 16, "middle"), (0, -10, "middle")],
        )
        if c_pos:
            lines.append(f'    <text x="{gm.fmt(c_pos[0])}" y="{gm.fmt(c_pos[1])}" text-anchor="{c_pos[2]}" class="upp-map-label-capital">{html.escape(cap_name)}</text>')

    # District number labels (largest districts first, zero collisions)
    cd_label_candidates.sort(key=lambda item: item[0], reverse=True)
    for _, lbl, lx, ly in cd_label_candidates:
        pos = gm.try_place_label(lbl, lx, ly, 9.5, occupied, [(0, 3.5, "middle"), (0, -6, "middle"), (0, 12, "middle")])
        if pos:
            lines.append(f'    <text x="{gm.fmt(pos[0])}" y="{gm.fmt(pos[1])}" text-anchor="{pos[2]}" class="upp-map-cd-num">{html.escape(lbl)}</text>')

    lines.extend([
        legend_svg,
        "    " + globe_svg.replace("\n", "\n    "),
        '    <g class="upp-map-scale">',
        f'      <rect x="{gm.fmt(sb_x1 - 10)}" y="{gm.fmt(sb_y - 19)}" width="{gm.fmt(bar_px + 20)}" height="28" rx="3" class="upp-map-scale-bg" />',
        f'      <path d="M{gm.fmt(sb_x1)},{gm.fmt(sb_y - 4)}V{gm.fmt(sb_y)}H{gm.fmt(sb_x2)}V{gm.fmt(sb_y - 4)}" class="upp-map-scale-line" />',
        f'      <line x1="{gm.fmt((sb_x1 + sb_x2) / 2)}" y1="{gm.fmt(sb_y - 3)}" x2="{gm.fmt((sb_x1 + sb_x2) / 2)}" y2="{gm.fmt(sb_y)}" class="upp-map-scale-line" />',
        f'      <text x="{gm.fmt(sb_x1)}" y="{gm.fmt(sb_y - 7)}" text-anchor="start" class="upp-map-scale-text">0</text>',
        *(
            [f'      <text x="{gm.fmt((sb_x1 + sb_x2) / 2)}" y="{gm.fmt(sb_y - 7)}" text-anchor="middle" class="upp-map-scale-text">{scale_km // 2:,}</text>']
            if bar_px >= 95.0
            else []
        ),
        f'      <text x="{gm.fmt(sb_x2)}" y="{gm.fmt(sb_y - 7)}" text-anchor="end" class="upp-map-scale-text">{scale_km:,} km</text>',
        "    </g>",
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{slug}.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def render_territory_cd_map(
    fips: str,
    postal: str,
    slug: str,
    name: str,
    iso: str,
    region: str,
    cap_name: str,
    cap_lon: float,
    cap_lat: float,
    frame: tuple[float, float, float],
    cd_gj: dict[str, Any],
    results: dict[str, dict[str, Any]],
    data: dict[str, Any],
) -> pathlib.Path:
    rec = results[f"{fips}98"]
    party = rec["party"]
    cls = party_class(party, national=False)
    col = "#2b6cb0" if party == "D" else "#c0483e"
    role_lbl = "Resident Commissioner" if fips == "72" else "Non-Voting Delegate"

    lon0, lat0, view_radius_km = frame
    ang_rad = view_radius_km / EARTH_RADIUS_KM
    scale_px = (W / 2.0) / (2.0 * math.sin(ang_rad / 2.0))
    cx, cy = W / 2.0, H / 2.0

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = gm.laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    peers = set(TERRITORY_REGION_PEERS.get(iso, []))
    land_paths: list[str] = []
    peer_paths: list[str] = []
    target_paths: list[str] = []
    target_polys: list[Any] = []
    neighbor_cands: list[tuple[float, str, float, float]] = []
    max_target_span = 0.0

    # Target territory polygon (prefer TIGERweb CD120, fallback to Natural Earth 10m)
    cd_feats = cd_gj.get("features", [])
    if cd_feats:
        for feat in cd_feats:
            for poly in gm.iter_polygons(feat.get("geometry")):
                target_polys.append(poly)
                d, span = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.4, keep_tiny=True)
                if d:
                    max_target_span = max(max_target_span, span)
                    target_paths.append(d)

    for feat in data["countries_10m"]["features"]:
        fiso = gm.feature_iso(feat.get("properties", {}))
        if fiso == iso:
            if not target_paths:
                for poly in gm.iter_polygons(feat.get("geometry")):
                    target_polys.append(poly)
                    d, span = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.4, keep_tiny=True)
                    if d:
                        max_target_span = max(max_target_span, span)
                        target_paths.append(d)
            continue
        bucket = peer_paths if fiso in peers else land_paths
        max_sp = 0.0
        polys = list(gm.iter_polygons(feat.get("geometry")))
        for poly in polys:
            d, span = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.6)
            if d:
                max_sp = max(max_sp, span)
                bucket.append(d)
        if max_sp > 16.0:
            lp = gm.largest_poly(polys)
            nlon, nlat, _ = gm.spherical_centroid_and_radius(lp)
            px, py = proj(nlon, nlat)
            if 36 < px < W - 36 and 32 < py < H - 30:
                nm = gm.short_name(str(feat["properties"].get("NAME") or fiso))
                neighbor_cands.append((max_sp, nm, px, py))

    legend_svg, legend_box = build_legend_svg([(col, f"{role_lbl} ({party})")])
    occupied = [(0.0, H - 128.0, 128.0, H), (W - 200.0, H - 52.0, W, H), legend_box]

    grat_paths = gm.build_graticule(lon0, lat0, scale_px, cx, cy, step=5)
    scale_km = gm.choose_scale_km(scale_px)
    bar_px = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0) * scale_px
    sb_x2, sb_y = W - 24, H - 24
    sb_x1 = sb_x2 - bar_px

    t_lon, t_lat, _ = gm.spherical_centroid_and_radius(target_polys, (cap_lon, cap_lat))
    tx, ty = proj(t_lon, t_lat)

    clip_main = f"upp-map-clip-cd-{slug}"
    clip_globe = f"upp-map-globe-clip-cd-{slug}"
    globe_svg = gm.build_globe_inset(
        data["land_110m"], target_polys, lon0, lat0,
        gx=68, gy=H - 68, gr=48, clip_id=clip_globe, is_region=False,
    )

    subtitle = f"Capital: {cap_name} · 2026 {role_lbl}: {rec['member']} ({party})"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="2026 Congressional representation map of {html.escape(name)}" '
        f'class="upp-map-svg" '
        f'data-kicker="2026 Congressional Representation · {html.escape(region)}" '
        f'data-title="{html.escape(name)}" '
        f'data-subtitle="{html.escape(subtitle)}" '
        f'data-region="{html.escape(region)}" '
        f'data-projection="Lambert Azimuthal Equal-Area" '
        f'data-source="{html.escape(SOURCE_LABEL)}" '
        f'data-source-url="{html.escape(SOURCE_URL)}">',
        "  <style>",
        CD_STYLES,
        "  </style>",
        "  <defs>",
        f'    <clipPath id="{clip_main}"><rect x="0" y="0" width="{W}" height="{H}" rx="4" /></clipPath>',
        f'    <clipPath id="{clip_globe}"><circle cx="68" cy="{H - 68}" r="52" /></clipPath>',
        "  </defs>",
        f'  <g clip-path="url(#{clip_main})">',
        f'    <rect x="0" y="0" width="{W}" height="{H}" class="upp-map-ocean" />',
    ]
    for gd in grat_paths:
        lines.append(f'    <path d="{gd}" class="upp-map-graticule" />')
    if land_paths:
        lines.append(f'    <path d="{" ".join(land_paths)}" class="upp-map-land" />')
    if peer_paths:
        lines.append(f'    <path d="{" ".join(peer_paths)}" class="upp-map-neighbor-state" />')
    if target_paths:
        lines.append(f'    <path d="{" ".join(target_paths)}" class="{cls}" />')
    if max_target_span < 28.0:
        lines.append(f'    <circle cx="{gm.fmt(tx)}" cy="{gm.fmt(ty)}" r="13" class="upp-map-locator-ring" />')
        occupied.append((tx - 15, ty - 15, tx + 15, ty + 15))

    t_pos = gm.try_place_label(name.upper(), tx, ty, 12.5, occupied, [(18, 5, "start"), (-18, 5, "end"), (0, 22, "middle"), (0, -18, "middle")], tracking=0.08)
    if t_pos:
        lines.append(f'    <text x="{gm.fmt(t_pos[0])}" y="{gm.fmt(t_pos[1])}" text-anchor="{t_pos[2]}" class="upp-map-label-target">{html.escape(name.upper())}</text>')

    kx, ky = proj(cap_lon, cap_lat)
    if max_target_span >= 28.0 and 14 < kx < W - 14 and 14 < ky < H - 14:
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="4.3" class="upp-map-cap-ring" />')
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="2.8" class="upp-map-cap-dot" />')
        c_pos = gm.try_place_label(cap_name, kx, ky, 10.5, occupied, [(9, 4, "start"), (-9, 4, "end"), (0, -10, "middle")])
        if c_pos:
            lines.append(f'    <text x="{gm.fmt(c_pos[0])}" y="{gm.fmt(c_pos[1])}" text-anchor="{c_pos[2]}" class="upp-map-label-capital">{html.escape(cap_name)}</text>')

    neighbor_cands.sort(key=lambda x: x[0], reverse=True)
    for _, nm, px, py in neighbor_cands[:5]:
        pos = gm.try_place_label(nm, px, py, 10.0, occupied, [(0, 4, "middle"), (0, -8, "middle")])
        if pos:
            lines.append(f'    <text x="{gm.fmt(pos[0])}" y="{gm.fmt(pos[1])}" text-anchor="{pos[2]}" class="upp-map-label-neighbor">{html.escape(nm)}</text>')

    lines.extend([
        legend_svg,
        "    " + globe_svg.replace("\n", "\n    "),
        '    <g class="upp-map-scale">',
        f'      <rect x="{gm.fmt(sb_x1 - 10)}" y="{gm.fmt(sb_y - 19)}" width="{gm.fmt(bar_px + 20)}" height="28" rx="3" class="upp-map-scale-bg" />',
        f'      <path d="M{gm.fmt(sb_x1)},{gm.fmt(sb_y - 4)}V{gm.fmt(sb_y)}H{gm.fmt(sb_x2)}V{gm.fmt(sb_y - 4)}" class="upp-map-scale-line" />',
        f'      <line x1="{gm.fmt((sb_x1 + sb_x2) / 2)}" y1="{gm.fmt(sb_y - 3)}" x2="{gm.fmt((sb_x1 + sb_x2) / 2)}" y2="{gm.fmt(sb_y)}" class="upp-map-scale-line" />',
        f'      <text x="{gm.fmt(sb_x1)}" y="{gm.fmt(sb_y - 7)}" text-anchor="start" class="upp-map-scale-text">0</text>',
        *(
            [f'      <text x="{gm.fmt((sb_x1 + sb_x2) / 2)}" y="{gm.fmt(sb_y - 7)}" text-anchor="middle" class="upp-map-scale-text">{scale_km // 2:,}</text>']
            if bar_px >= 95.0
            else []
        ),
        f'      <text x="{gm.fmt(sb_x2)}" y="{gm.fmt(sb_y - 7)}" text-anchor="end" class="upp-map-scale-text">{scale_km:,} km</text>',
        "    </g>",
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{slug}.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def render_usa_overview_cd(
    all_cd: dict[str, dict[str, Any]],
    results: dict[str, dict[str, Any]],
    us_states_ne: dict[str, dict[str, Any]],
    data: dict[str, Any],
) -> pathlib.Path:
    """Render all 435 official 2026 red/blue House districts + AK, HI, PR inset boxes."""
    lon0, lat0, view_radius_km = -96.5, 38.0, 2900.0
    scale_px = (W / 2.0) / (2.0 * math.sin((view_radius_km / EARTH_RADIUS_KM) / 2.0))
    cx, cy = W / 2.0 + 18, H / 2.0 - 16

    land_paths: list[str] = []
    for feat in data["countries_50m"]["features"]:
        iso = gm.feature_iso(feat.get("properties", {}))
        if iso in ("USA", "ATA"):
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.65)
            if d:
                land_paths.append(d)

    dem_paths: list[str] = []
    rep_paths: list[str] = []
    ind_paths: list[str] = []
    d_total, r_total, i_total = 0, 0, 0

    for fips, postal, slug, name, *_ in STATES_51:
        feats = all_cd.get(fips, {}).get("features", [])
        for feat in feats:
            cd_code = str(feat.get("properties", {}).get("CD120") or "00").zfill(2)
            if cd_code == "ZZ":
                continue
            rec = results.get(f"{fips}{cd_code}")
            if not rec:
                raise ValueError(f"Missing result for {fips}{cd_code}")
            p = rec["party"]
            if fips != "11":
                if p == "D":
                    d_total += 1
                elif p == "R":
                    r_total += 1
                else:
                    i_total += 1
            if fips in ("02", "15"):
                continue
            bucket = dem_paths if p == "D" else (rep_paths if p == "R" else ind_paths)
            for poly in gm.iter_polygons(feat.get("geometry")):
                d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.72, keep_tiny=True)
                if d:
                    bucket.append(d)

    # Crisp state borders drawn over district fills
    state_outlines: list[str] = []
    for st_postal, feat in us_states_ne.items():
        if st_postal in ("AK", "HI"):
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.65)
            if d:
                state_outlines.append(d)

    def inset_box(x0, y0, bw, bh, label, fips, ilon0, ilat0, irad, clip_name):
        isc = (bw / 2.0) / (2.0 * math.sin((irad / EARTH_RADIUS_KM) / 2.0))
        icx, icy = x0 + bw / 2.0, y0 + bh / 2.0 - 4
        lines_in = [
            f'    <g clip-path="url(#{clip_name})">',
            f'      <rect x="{gm.fmt(x0)}" y="{gm.fmt(y0)}" width="{gm.fmt(bw)}" height="{gm.fmt(bh)}" rx="3" class="upp-map-ocean" />',
        ]
        for feat in all_cd.get(fips, {}).get("features", []):
            cd_code = str(feat.get("properties", {}).get("CD120") or "00").zfill(2)
            if cd_code == "ZZ":
                continue
            p = results[f"{fips}{cd_code}"]["party"]
            cls = party_class(p, national=True)
            ds = []
            for poly in filter_homeland(fips, feat.get("geometry")):
                d, _ = gm.ring_to_path_data(poly[0], ilon0, ilat0, isc, icx, icy, tol=0.45, keep_tiny=True)
                if d:
                    ds.append(d)
            if ds:
                lines_in.append(f'      <path d="{" ".join(ds)}" class="{cls}" />')
        lines_in.extend([
            f'      <text x="{gm.fmt(x0 + bw / 2)}" y="{gm.fmt(y0 + bh - 6)}" text-anchor="middle" class="upp-map-scale-text">{html.escape(label)}</text>',
            "    </g>",
            f'    <rect x="{gm.fmt(x0)}" y="{gm.fmt(y0)}" width="{gm.fmt(bw)}" height="{gm.fmt(bh)}" rx="3" class="upp-map-frame" />',
        ])
        return "\n".join(lines_in)

    ak_svg = inset_box(16, H - 102, 128, 86, "Alaska (R)", "02", -152.0, 64.0, 1750.0, "upp-usa-cd-ak")
    hi_svg = inset_box(152, H - 86, 102, 70, "Hawaii (2D)", "15", -157.5, 20.6, 520.0, "upp-usa-cd-hi")
    pr_svg = inset_box(262, H - 72, 86, 56, "Puerto Rico (D)", "72", -66.5, 18.2, 185.0, "upp-usa-cd-pr")

    # Update AK/HI/PR inset labels dynamically from parsed results
    ak_p = results["0200"]["party"]
    hi_d = sum(1 for k, v in results.items() if v["state_fips"] == "15" and v["party"] == "D")
    hi_r = sum(1 for k, v in results.items() if v["state_fips"] == "15" and v["party"] == "R")
    hi_lbl = f"Hawaii ({hi_d}D" + (f"–{hi_r}R)" if hi_r else ")")
    pr_p = results["7298"]["party"]
    ak_svg = inset_box(16, H - 102, 128, 86, f"Alaska ({ak_p})", "02", -152.0, 64.0, 1750.0, "upp-usa-cd-ak")
    hi_svg = inset_box(152, H - 86, 102, 70, hi_lbl, "15", -157.5, 20.6, 520.0, "upp-usa-cd-hi")
    pr_svg = inset_box(262, H - 72, 86, 56, f"Puerto Rico ({pr_p})", "72", -66.5, 18.2, 185.0, "upp-usa-cd-pr")

    legend_items = [("#2b6cb0", f"Dem {d_total}"), ("#c0483e", f"Rep {r_total}")]
    if i_total:
        legend_items.append(("#7a68a6", f"Ind {i_total}"))
    legend_svg, _ = build_legend_svg(legend_items)

    grat_paths = gm.build_graticule(lon0, lat0, scale_px, cx, cy, step=10)
    clip_main = "upp-map-clip-usa-overview-cd"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="2026 U.S. House Congressional District map (120th Congress)" '
        f'class="upp-map-svg" '
        f'data-kicker="2026 U.S. House Results · 120th Congress" '
        f'data-title="Congressional Districts: {d_total}D – {r_total}R" '
        f'data-subtitle="All 435 voting districts plus D.C. &amp; 5 territories (Nov. 2026 election)" '
        f'data-region="United States" '
        f'data-projection="Lambert Azimuthal Equal-Area" '
        f'data-source="{html.escape(SOURCE_LABEL)}" '
        f'data-source-url="{html.escape(SOURCE_URL)}">',
        "  <style>",
        CD_STYLES,
        "  </style>",
        "  <defs>",
        f'    <clipPath id="{clip_main}"><rect x="0" y="0" width="{W}" height="{H}" rx="4" /></clipPath>',
        f'    <clipPath id="upp-usa-cd-ak"><rect x="16" y="{H - 102}" width="128" height="86" rx="3" /></clipPath>',
        f'    <clipPath id="upp-usa-cd-hi"><rect x="152" y="{H - 86}" width="102" height="70" rx="3" /></clipPath>',
        f'    <clipPath id="upp-usa-cd-pr"><rect x="262" y="{H - 72}" width="86" height="56" rx="3" /></clipPath>',
        "  </defs>",
        f'  <g clip-path="url(#{clip_main})">',
        f'    <rect x="0" y="0" width="{W}" height="{H}" class="upp-map-ocean" />',
    ]
    for gd in grat_paths:
        lines.append(f'    <path d="{gd}" class="upp-map-graticule" />')
    if land_paths:
        lines.append(f'    <path d="{" ".join(land_paths)}" class="upp-map-land" />')
    if dem_paths:
        lines.append(f'    <path d="{" ".join(dem_paths)}" class="upp-map-cd-dem-us" />')
    if rep_paths:
        lines.append(f'    <path d="{" ".join(rep_paths)}" class="upp-map-cd-rep-us" />')
    if ind_paths:
        lines.append(f'    <path d="{" ".join(ind_paths)}" class="upp-map-cd-ind-us" />')
    if state_outlines:
        lines.append(f'    <path d="{" ".join(state_outlines)}" class="upp-map-state-outline" />')
    lines.extend([
        legend_svg,
        ak_svg,
        hi_svg,
        pr_svg,
        f'    <text x="{W - 18}" y="{H - 18}" text-anchor="end" class="upp-map-scale-text" opacity="0.82">Delegates: DC (D) · PR (D) · GU (D) · VI (D) · MP (R) · AS (R)</text>',
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "usa-overview.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 57 2026 red/blue CD120 SVG maps.")
    parser.add_argument("--only", help="Comma-separated slugs to generate.")
    args = parser.parse_args()
    only = set(s.strip() for s in args.only.split(",")) if args.only else None

    if not RESULTS_PATH.exists():
        raise FileNotFoundError(f"Missing verified results file: {RESULTS_PATH}")
    results: dict[str, dict[str, Any]] = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    voting_cnt = sum(1 for v in results.values() if v["cd"] != "98")
    nv_cnt = sum(1 for v in results.values() if v["cd"] == "98")
    assert voting_cnt == 435 and nv_cnt == 6, f"Expected 435+6 seats, got {voting_cnt}+{nv_cnt}"

    all_cd = fetch_all_cd120()
    data = {
        "states_10m": json.loads((NE_DIR / "ne_10m_admin_1_states_provinces.geojson").read_text(encoding="utf-8")),
        "countries_10m": json.loads((NE_DIR / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8")),
        "countries_50m": json.loads((NE_DIR / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8")),
        "land_110m": json.loads((NE_DIR / "ne_110m_land.geojson").read_text(encoding="utf-8")),
    }
    us_states_ne: dict[str, dict[str, Any]] = {}
    for feat in data["states_10m"]["features"]:
        p = feat.get("properties", {})
        if (p.get("adm0_a3") == "USA" or p.get("iso_a2") == "US") and p.get("postal"):
            us_states_ne[str(p["postal"]).strip()] = feat

    generated = []
    if not only or "usa-overview" in only:
        out = render_usa_overview_cd(all_cd, results, us_states_ne, data)
        generated.append(("usa-overview", out.stat().st_size))

    for fips, postal, slug, name, region, cap_name, cap_lon, cap_lat in STATES_51:
        if only and slug not in only:
            continue
        out = render_state_cd_map(
            fips, postal, slug, name, region, cap_name, cap_lon, cap_lat,
            all_cd[fips], results, us_states_ne, data,
        )
        generated.append((slug, out.stat().st_size))

    for fips, postal, slug, name, iso, region, cap_name, cap_lon, cap_lat, frame in TERRITORIES:
        if only and slug not in only:
            continue
        out = render_territory_cd_map(
            fips, postal, slug, name, iso, region, cap_name, cap_lon, cap_lat,
            frame, all_cd[fips], results, data,
        )
        generated.append((slug, out.stat().st_size))

    sizes_kb = [s / 1024.0 for _, s in generated]
    print(
        f"Generated {len(generated)} red/blue CD120 SVGs | "
        f"min={min(sizes_kb):.1f} KB | avg={sum(sizes_kb)/len(sizes_kb):.1f} KB | "
        f"max={max(sizes_kb):.1f} KB | total={sum(sizes_kb)/1024:.2f} MB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
