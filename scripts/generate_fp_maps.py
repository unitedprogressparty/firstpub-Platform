"""Generate editorial static SVG locator maps for all 208 UPP Foreign Policy pages.

Covers:
  - 195 country & territory pages under docs/5. Foreign Policy/By Country 4/
  - 12 regional index.md pages
  - 1 top-level By Country 4/index.md world overview map

Uses public-domain Natural Earth vector GeoJSONs cached in the scratch directory
(outside git) and pure-Python Lambert Azimuthal Equal-Area (LAEA) + Equal Earth
projections with shapely simplification for crisp, lightweight SVGs.

Usage:
    python scripts/generate_fp_maps.py
    python scripts/generate_fp_maps.py --only new-zealand
    python scripts/generate_fp_maps.py --only region-caribbean,world-overview
"""

from __future__ import annotations

import argparse
import html
import json
import math
import pathlib
import re
import sys
import urllib.request
from typing import Any

from shapely.geometry import LineString, Polygon

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
OUT_DIR = REPO_ROOT / "static" / "maps" / "countries"
CACHE_DIR = pathlib.Path(
    r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch\natural-earth"
)

NE_BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
NE_FILES = {
    "countries_50m": "ne_50m_admin_0_countries.geojson",
    "countries_10m": "ne_10m_admin_0_countries.geojson",
    "subunits_10m": "ne_10m_admin_0_map_subunits.geojson",
    "land_110m": "ne_110m_land.geojson",
    "places_10m": "ne_10m_populated_places_simple.geojson",
}

W = 760
H = 410
EARTH_RADIUS_KM = 6371.0

# Explicit ISO / group mapping keyed by chart slug (from <UppChart id="countries/<slug>" />)
SLUG_TO_ISOS: dict[str, list[str]] = {
    "timor-leste-east-timor": ["TLS"],
    "myanmar-burma": ["MMR"],
    "georgia": ["GEO"],
    "cape-verde": ["CPV"],
    "cote-d-ivoire": ["CIV"],
    "guinea-bissau": ["GNB"],
    "sao-tome-and-principe": ["STP"],
    "eswatini-swaziland": ["SWZ"],
    "vatican-city": ["VAT"],
    "saint-barthelemy": ["BLM"],
    "bonaire": ["BES"],
    "french-guiana": ["GUF"],
    "melanesia": ["PNG", "SLB", "VUT", "FJI", "NCL"],
    "micronesia": ["FSM"],
    "polynesia": ["WSM", "TON", "PYF", "COK", "NIU", "TUV", "WLF", "ASM", "PCN"],
    "kosovo": ["KOS"],
    "palestine": ["PSX"],
    "western-sahara": ["SAH"],
    "taiwan": ["TWN"],
    "south-sudan": ["SSD"],
    "denmark": ["DNK"],
    "finland": ["FIN"],
    "north-macedonia": ["MKD"],
    "czech-republic": ["CZE"],
    "bosnia-and-herzegovina": ["BIH"],
    "republic-of-the-congo": ["COG"],
    "democratic-republic-of-the-congo": ["COD"],
    "united-states": ["USA"],
    "united-kingdom": ["GBR"],
    "serbia": ["SRB"],
    "tanzania": ["TZA"],
    "bahamas": ["BHS"],
    "gambia": ["GMB"],
    "brunei": ["BRN"],
    "laos": ["LAO"],
    "russia": ["RUS"],
    "syria": ["SYR"],
    "iran": ["IRN"],
    "north-korea": ["PRK"],
    "south-korea": ["KOR"],
    "vietnam": ["VNM"],
    "venezuela": ["VEN"],
    "bolivia": ["BOL"],
    "moldova": ["MDA"],
    "turkey": ["TUR"],
    "aruba": ["ABW"],
    "curacao": ["CUW"],
    "sint-maarten": ["SXM"],
    "turks-and-caicos-islands": ["TCA"],
    "british-virgin-islands": ["VGB"],
    "antigua-and-barbuda": ["ATG"],
    "saint-kitts-and-nevis": ["KNA"],
    "saint-lucia": ["LCA"],
    "saint-vincent-and-the-grenadines": ["VCT"],
    "trinidad-and-tobago": ["TTO"],
    "central-african-republic": ["CAF"],
    "equatorial-guinea": ["GNQ"],
    "sierra-leone": ["SLE"],
    "burkina-faso": ["BFA"],
    "dominican-republic": ["DOM"],
    "el-salvador": ["SLV"],
    "costa-rica": ["CRI"],
    "papua-new-guinea": ["PNG"],
    "solomon-islands": ["SLB"],
    "samoa": ["WSM"],
    "saudi-arabia": ["SAU"],
    "united-arab-emirates": ["ARE"],
    "new-zealand": ["NZL"],
    "south-africa": ["ZAF"],
}

# Restrict target geometry & framing to primary homeland (excludes far-flung overseas territories)
TARGET_BBOX_FILTER: dict[str, tuple[float, float, float, float]] = {
    "france": (-6.0, 41.0, 10.5, 52.0),
    "netherlands": (3.0, 50.5, 7.6, 54.0),
    "french-guiana": (-55.0, 1.8, -51.0, 6.2),
    "bonaire": (-68.48, 11.98, -68.14, 12.36),
    "norway": (4.0, 57.5, 32.0, 72.0),
    "chile": (-80.0, -56.5, -66.0, -17.0),
    "ecuador": (-82.0, -5.2, -75.0, 1.8),
    "portugal": (-10.0, 36.8, -6.0, 42.3),
    "spain": (-9.8, 35.8, 4.8, 44.0),
    "south-africa": (16.0, -35.5, 33.5, -22.0),
    "united-kingdom": (-9.0, 49.5, 2.2, 61.2),
    "denmark": (7.8, 54.4, 15.6, 58.0),
}

# Explicit framing overrides for continental/antimeridian giants & tricky micro-groups
FRAME_OVERRIDES: dict[str, tuple[float, float, float]] = {
    "united-states": (-99.0, 42.5, 3650.0),
    "russia": (95.0, 62.5, 4950.0),
    "canada": (-96.0, 59.5, 3450.0),
    "china": (104.0, 35.8, 3150.0),
    "brazil": (-52.5, -14.2, 2950.0),
    "australia": (134.0, -25.5, 2750.0),
    "india": (79.0, 22.0, 2450.0),
    "indonesia": (118.0, -2.5, 3050.0),
    "melanesia": (161.0, -12.5, 2850.0),
    "polynesia": (-159.0, -16.5, 3350.0),
    "micronesia": (150.5, 7.2, 2050.0),
    "norway": (15.5, 64.5, 1650.0),
    "chile": (-71.5, -36.5, 2750.0),
    "new-zealand": (166.5, -32.6, 3350.0),
    "region-caribbean": (-73.0, 17.5, 1950.0),
    "region-central-america": (-85.2, 12.8, 1250.0),
    "region-south-america": (-59.5, -22.5, 4150.0),
    "region-middle-east": (46.0, 29.0, 2550.0),
    "region-eastern-asia": (112.0, 36.5, 3350.0),
    "region-south-asia": (76.0, 24.0, 2550.0),
    "region-southeast-asia": (114.0, 5.5, 2950.0),
    "region-central-asia": (66.5, 43.0, 2150.0),
    "region-western-europe": (5.8, 48.4, 1650.0),
    "region-northern-europe": (10.5, 61.2, 2450.0),
    "region-eastern-europe": (27.5, 52.0, 2250.0),
    "region-southern-europe": (11.5, 41.2, 1950.0),
    "region-northern-africa": (14.5, 24.0, 3300.0),
    "region-sub-saharan-africa-western-africa": (-4.5, 12.8, 2200.0),
    "region-sub-saharan-africa-eastern-africa": (39.0, -2.5, 4450.0),
    "region-sub-saharan-africa-central-africa": (18.5, 2.5, 2300.0),
    "region-sub-saharan-africa-southern-africa": (23.0, -25.0, 1750.0),
    "region-north-america": (-99.0, 44.0, 4850.0),
    "region-oceania": (158.0, -24.5, 5350.0),
}

REGION_LABEL_SKIP_NAMES: set[str] = {
    "Ashmore and Cartier Is.",
    "Indian Ocean Ter.",
    "Somaliland",
    "Åland",
}

REGION_LABEL_POINT_OVERRIDES: dict[tuple[str, str], tuple[float, float]] = {
    ("region-eastern-europe", "RUS"): (38.0, 55.5),
}

# Explicit display names for capitals & territories missing or ambiguous in ne_10m_populated_places
CAPITAL_OVERRIDES: dict[str, tuple[str, float, float]] = {
    "ABW": ("Oranjestad", -70.0358, 12.5186),
    "BES": ("Kralendijk", -68.2738, 12.1443),
    "CUW": ("Willemstad", -68.9335, 12.1091),
    "SXM": ("Philipsburg", -63.0458, 18.0237),
    "BLM": ("Gustavia", -62.8498, 17.8962),
    "TCA": ("Cockburn Town", -71.1419, 21.4612),
    "VGB": ("Road Town", -64.6208, 18.4286),
    "GUF": ("Cayenne", -52.3333, 4.9372),
    "PSE": ("Ramallah", 35.2034, 31.9038),
    "ESH": ("Laayoune", -13.2033, 27.1536),
    "VAT": ("Vatican City", 12.4534, 41.9029),
    "FSM": ("Palikir", 158.1611, 6.9248),
    "KOS": ("Pristina", 21.1655, 42.6629),
    "TWN": ("Taipei", 121.5654, 25.0330),
    "ZAF": ("Pretoria", 28.1879, -25.7461),
    "NLD": ("Amsterdam", 4.9041, 52.3676),
    "DNK": ("Copenhagen", 12.5683, 55.6761),
    "SSD": ("Juba", 31.5825, 4.8594),
    "CHE": ("Bern", 7.4474, 46.9480),
    "BOL": ("Sucre", -65.2627, -19.0333),
    "LKA": ("Colombo", 79.8612, 6.9271),
    "CIV": ("Yamoussoukro", -5.2767, 6.8276),
    "TZA": ("Dodoma", 35.7516, -6.1630),
    "MMR": ("Naypyidaw", 96.1297, 19.7633),
    "NGA": ("Abuja", 7.4951, 9.0579),
    "BRA": ("Brasília", -47.9292, -15.7801),
    "AUS": ("Canberra", 149.1300, -35.2809),
    "CAN": ("Ottawa", -75.6972, 45.4215),
    "IND": ("New Delhi", 77.2090, 28.6139),
    "PAK": ("Islamabad", 73.0479, 33.6844),
    "TUR": ("Ankara", 32.8597, 39.9334),
    "KAZ": ("Astana", 71.4704, 51.1605),
    "SGP": ("Singapore", 103.8198, 1.3521),
    "MCO": ("Monaco", 7.4246, 43.7384),
    "SMR": ("San Marino", 12.4578, 43.9424),
    "LUX": ("Luxembourg", 6.1319, 49.6116),
    "AND": ("Andorra la Vella", 1.5218, 42.5063),
    "LIE": ("Vaduz", 9.5215, 47.1410),
    "MLT": ("Valletta", 14.5146, 35.8989),
    "BHR": ("Manama", 50.5860, 26.2235),
    "QAT": ("Doha", 51.5310, 25.2854),
    "KWT": ("Kuwait City", 47.9774, 29.3759),
    "DJI": ("Djibouti", 43.1456, 11.5721),
    "CYP": ("Nicosia", 33.3823, 35.1856),
    "ISL": ("Reykjavik", -21.9426, 64.1466),
    "CPV": ("Praia", -23.5133, 14.9330),
    "STP": ("São Tomé", 6.7273, 0.3365),
    "SYC": ("Victoria", 55.4513, -4.6191),
    "MUS": ("Port Louis", 57.5012, -20.1609),
    "COM": ("Moroni", 43.2551, -11.7172),
    "MDV": ("Malé", 73.5093, 4.1755),
    "BTN": ("Thimphu", 89.6393, 27.4728),
    "TLS": ("Dili", 125.5603, -8.5569),
    "BRN": ("Bandar Seri Begawan", 114.9401, 4.9031),
    "BHS": ("Nassau", -77.3554, 25.0443),
    "BRB": ("Bridgetown", -59.6132, 13.0975),
    "DMA": ("Roseau", -61.3870, 15.3017),
    "GRD": ("St. George's", -61.7486, 12.0561),
    "ATG": ("St. John's", -61.8430, 17.1172),
    "KNA": ("Basseterre", -62.7241, 17.2955),
    "LCA": ("Castries", -60.9875, 14.0101),
    "VCT": ("Kingstown", -61.2248, 13.1579),
    "TTO": ("Port of Spain", -61.5086, 10.6596),
    "JAM": ("Kingston", -76.7936, 17.9970),
    "HTI": ("Port-au-Prince", -72.3388, 18.5944),
    "CUB": ("Havana", -82.3666, 23.1136),
    "DOM": ("Santo Domingo", -69.9312, 18.4861),
    "BLZ": ("Belmopan", -88.7676, 17.2510),
    "GUY": ("Georgetown", -58.1553, 6.8013),
    "SUR": ("Paramaribo", -55.2038, 5.8520),
    "GNQ": ("Malabo", 8.7832, 3.7523),
    "SWZ": ("Mbabane", 31.1367, -26.3054),
    "LSO": ("Maseru", 27.4854, -29.3167),
    "NZL": ("Wellington", 174.7762, -41.2865),
}

# Fallback label coordinates for tiny territories/islands without Natural Earth polygons or for clarity
MANUAL_POINTS: dict[str, tuple[float, float]] = {
    "VAT": (12.4534, 41.9029),
    "MCO": (7.4246, 43.7384),
    "SMR": (12.4578, 43.9424),
    "BES": (-68.2738, 12.1784),
    "BLM": (-62.8333, 17.9000),
    "SXM": (-63.0548, 18.0425),
    "FSM": (158.1611, 6.9248),
}

# Clean human display names for folder prefixes
REGION_DISPLAY_NAMES: dict[str, str] = {
    "1. Northern Africa": "Northern Africa",
    "2. Sub-Saharan Africa Western Africa": "Western Africa",
    "3. Sub-Saharan Africa Eastern Africa": "Eastern Africa",
    "4. Sub-Saharan Africa Central Africa": "Central Africa",
    "5. Sub-Saharan Africa Southern Africa": "Southern Africa",
    "6. Western Europe": "Western Europe",
    "7. Northern Europe": "Northern Europe",
    "8. Eastern Europe": "Eastern Europe",
    "9. Southern Europe": "Southern Europe",
    "10. Central Asia": "Central Asia",
    "11. Eastern Asia": "Eastern Asia",
    "12. South Asia": "South Asia",
    "13. Southeast Asia": "Southeast Asia",
    "14. Middle East": "Middle East",
    "15. North America": "North America",
    "16. Central America": "Central America",
    "17. Caribbean": "Caribbean",
    "18. South America": "South America",
    "19. Oceania": "Oceania",
}

# Extra regional peers for context shading
REGION_EXTRA_PEERS: dict[str, list[str]] = {
    "19. Oceania": [
        "AUS", "NZL", "PNG", "SLB", "VUT", "FJI", "NCL",
        "WSM", "TON", "PYF", "COK", "NIU", "TUV", "WLF", "ASM", "FSM", "MHL", "PLW", "KIR", "NRU",
    ],
    "17. Caribbean": ["PRI", "MTQ", "GLP", "CYM", "AIA", "MSR", "BES", "BLM"],
    "14. Middle East": ["EGY", "YEM"],
    "12. South Asia": ["LKA"],
    "6. Western Europe": ["GBR", "IRL", "ESP", "PRT", "ITA", "DNK", "POL", "CZE"],
    "7. Northern Europe": ["DEU", "NLD", "BEL", "POL", "RUS"],
    "8. Eastern Europe": ["EST", "LVA", "LTU", "DEU", "FIN", "GRC"],
    "9. Southern Europe": ["FRA", "CHE", "AUT", "HUN", "BGR", "ROU", "TUR"],
}

# Keep our visually-approved pilot spec verbatim for New Zealand
CURATED_NEW_ZEALAND: dict[str, Any] = {
    "kicker": "Geographic Context · Oceania",
    "title": "New Zealand",
    "subtitle": "Capital: Wellington · South Pacific / Tasman Sea",
    "region": "Oceania",
    "target_isos": ["NZL"],
    "region_isos": [
        "AUS", "FJI", "NCL", "VUT", "TON", "WSM", "SLB", "PNG",
        "COK", "NIU", "PYF", "WLF", "ASM",
    ],
    "center": (166.5, -32.6),
    "view_radius_km": 3350.0,
    "capital": {
        "name": "Wellington",
        "lon": 174.7762,
        "lat": -41.2865,
        "dx": 10,
        "dy": 4,
        "anchor": "start",
    },
    "target_label": {
        "text": "NEW ZEALAND",
        "lon": 173.4,
        "lat": -43.5,
        "dx": 2,
        "dy": 0,
        "anchor": "start",
    },
    "neighbor_labels": [
        {"text": "Australia", "lon": 143.5, "lat": -31.0, "anchor": "middle"},
        {"text": "New Caledonia", "lon": 164.0, "lat": -21.2, "anchor": "end", "dx": -10},
        {"text": "Vanuatu", "lon": 168.0, "lat": -17.5, "anchor": "end", "dx": -8},
        {"text": "Fiji", "lon": 178.4, "lat": -19.2, "anchor": "start", "dx": 10},
        {"text": "Tonga", "lon": -175.2, "lat": -21.2, "anchor": "start", "dx": 9},
    ],
    "water_labels": [
        {"text": "TASMAN SEA", "lon": 160.2, "lat": -36.5},
        {"text": "SOUTH PACIFIC OCEAN", "lon": 186.2, "lat": -32.2},
    ],
    "scale_km": 1000,
}

# Preferred short display names for neighbor/region labels
SHORT_COUNTRY_NAMES: dict[str, str] = {
    "United States of America": "United States",
    "Russian Federation": "Russia",
    "Dem. Rep. Congo": "DR Congo",
    "Democratic Republic of the Congo": "DR Congo",
    "Central African Rep.": "CAR",
    "Central African Republic": "CAR",
    "S. Sudan": "South Sudan",
    "Eq. Guinea": "Eq. Guinea",
    "Equatorial Guinea": "Eq. Guinea",
    "Bosnia and Herz.": "Bosnia & Herz.",
    "Bosnia and Herzegovina": "Bosnia & Herz.",
    "Dominican Rep.": "Dominican Rep.",
    "Czechia": "Czech Rep.",
    "United Kingdom": "UK",
    "United Arab Emirates": "UAE",
    "North Macedonia": "N. Macedonia",
    "St. Vincent and the Grenadines": "St. Vincent",
    "Antigua and Barbuda": "Antigua & Barb.",
    "Saint Kitts and Nevis": "St. Kitts & Nevis",
    "Trinidad and Tobago": "Trinidad & Tobago",
    "São Tomé and Príncipe": "São Tomé",
    "Papua New Guinea": "Papua New Guinea",
    "Solomon Is.": "Solomon Is.",
    "Turks and Caicos Is.": "Turks & Caicos",
    "British Virgin Is.": "British Virgin Is.",
    "U.S. Virgin Is.": "U.S. Virgin Is.",
    "Swaziland": "Eswatini",
    "eSwatini": "Eswatini",
    "Ivory Coast": "Côte d'Ivoire",
    "East Timor": "Timor-Leste",
    "Myanmar": "Myanmar",
    "Falkland Is.": "Falklands",
    "Fr. Polynesia": "Fr. Polynesia",
}

SVG_STYLES = """    .upp-map-ocean { fill: #e9f0f3; }
    .upp-map-graticule { fill: none; stroke: rgba(16, 43, 58, 0.09); stroke-width: 0.8; }
    .upp-map-land { fill: #e5e1d6; stroke: #c5bfb0; stroke-width: 0.7; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-region { fill: #cce0e4; stroke: #8fb1b9; stroke-width: 0.8; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-region-focus { fill: #1d6576; stroke: #e9f0f3; stroke-width: 0.85; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-target { fill: #b84a39; stroke: #7f2c20; stroke-width: 1.05; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-locator-ring { fill: rgba(184, 74, 57, 0.16); stroke: #b84a39; stroke-width: 1.4; }
    .upp-map-cap-ring { fill: #ffffff; }
    .upp-map-cap-dot { fill: #102b3a; }
    .upp-map-label-target { font-family: Georgia, 'Times New Roman', serif; font-size: 13px; font-weight: 700; letter-spacing: 0.08em; fill: #6e2318; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.5px; stroke-linejoin: round; }
    .upp-map-label-capital { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10.5px; font-weight: 650; fill: #102b3a; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.1px; stroke-linejoin: round; }
    .upp-map-label-neighbor { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10px; font-weight: 500; fill: #3b5360; paint-order: stroke; stroke: #e9f0f3; stroke-width: 2.9px; stroke-linejoin: round; }
    .upp-map-label-region-item { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10px; font-weight: 650; fill: #102b3a; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3px; stroke-linejoin: round; }
    .upp-map-label-water { font-family: Georgia, 'Times New Roman', serif; font-size: 10px; font-style: italic; letter-spacing: 0.16em; fill: #5e7e8a; opacity: 0.85; }
    .upp-map-leader { stroke: #102b3a; stroke-width: 0.85; opacity: 0.7; }
    .upp-map-frame { fill: none; stroke: rgba(16, 43, 58, 0.22); stroke-width: 1; }
    .upp-map-globe-backdrop { fill: rgba(255, 255, 255, 0.80); }
    .upp-map-globe-ocean { fill: #dce7ec; }
    .upp-map-globe-graticule { fill: none; stroke: rgba(16, 43, 58, 0.11); stroke-width: 0.6; }
    .upp-map-globe-land { fill: #d5cfc1; stroke: #b4ad9d; stroke-width: 0.45; }
    .upp-map-globe-target { fill: #b84a39; stroke: #7f2c20; stroke-width: 0.6; }
    .upp-map-globe-target-region { fill: #1d6576; stroke: #103d48; stroke-width: 0.5; }
    .upp-map-globe-halo { fill: rgba(184, 74, 57, 0.18); stroke: #b84a39; stroke-width: 0.9; }
    .upp-map-globe-halo-region { fill: rgba(29, 101, 118, 0.16); stroke: #1d6576; stroke-width: 0.9; }
    .upp-map-globe-rim { fill: none; stroke: rgba(16, 43, 58, 0.42); stroke-width: 1.1; }
    .upp-map-scale-bg { fill: rgba(233, 240, 243, 0.80); }
    .upp-map-scale-line { fill: none; stroke: #102b3a; stroke-width: 1.3; stroke-linecap: square; }
    .upp-map-scale-text { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 9.5px; font-weight: 600; fill: #102b3a; letter-spacing: 0.03em; }
    .upp-map-world-ocean { fill: #e9f0f3; stroke: rgba(16, 43, 58, 0.25); stroke-width: 1; }
    .upp-map-world-land { fill: #257082; stroke: #e9f0f3; stroke-width: 0.5; fill-rule: evenodd; stroke-linejoin: round; }
    .upp-map-world-label { font-family: Georgia, 'Times New Roman', serif; font-size: 10px; font-weight: 700; letter-spacing: 0.12em; fill: #102b3a; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.2px; stroke-linejoin: round; }"""


def ensure_ne_data() -> dict[str, dict[str, Any]]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    data: dict[str, dict[str, Any]] = {}
    for key, filename in NE_FILES.items():
        path = CACHE_DIR / filename
        if not path.exists():
            url = NE_BASE + filename
            print(f"Downloading {filename} ...")
            req = urllib.request.Request(url, headers={"User-Agent": "UPP-MapGen/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                path.write_bytes(resp.read())
        data[key] = json.loads(path.read_text(encoding="utf-8"))
    return data


def feature_iso(props: dict[str, Any]) -> str:
    # Handle Natural Earth "-99" quirks explicitly
    name = str(props.get("ADMIN") or props.get("NAME") or "").lower()
    subunit = str(props.get("SUBUNIT") or props.get("BRK_NAME") or "").lower()
    if "kosovo" in name or "kosovo" in subunit:
        return "KOS"
    if "western sahara" in name or "western sahara" in subunit:
        return "SAH"
    if "palestine" in name or "west bank" in subunit or "gaza" in subunit:
        return "PSX"
    if "bonaire" in subunit or "bonaire" in name:
        return "BES"
    if "french guiana" in subunit or "french guiana" in name:
        return "GUF"
    if "saint barthelemy" in name or "saint barthélemy" in name or "st. barth" in name:
        return "BLM"
    if "somaliland" in name:
        return "SOM"
    for field in ("ISO_A3_EH", "ADM0_A3", "SU_A3", "ISO_A3", "SOV_A3"):
        val = props.get(field)
        if val and val != "-99":
            return "SSD" if str(val) == "SDS" else str(val)
    return ""


def short_name(raw: str) -> str:
    return SHORT_COUNTRY_NAMES.get(raw, raw)


def iter_polygons(geom: dict[str, Any]):
    if not geom:
        return
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon":
        yield coords
    elif gtype == "MultiPolygon":
        for poly in coords:
            yield poly


def poly_bbox(ring: list[list[float]]) -> tuple[float, float, float, float]:
    lons = [c[0] for c in ring]
    lats = [c[1] for c in ring]
    return min(lons), min(lats), max(lons), max(lats)


def filter_polygons_by_bbox(
    geom: dict[str, Any], bbox: tuple[float, float, float, float]
) -> list[Any]:
    minx, miny, maxx, maxy = bbox
    kept = []
    for poly in iter_polygons(geom):
        x0, y0, x1, y1 = poly_bbox(poly[0])
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if minx <= cx <= maxx and miny <= cy <= maxy:
            kept.append(poly)
    return kept


def laea_project(
    lon: float, lat: float, lon0: float, lat0: float
) -> tuple[float, float, float]:
    lam = math.radians(lon)
    phi = math.radians(lat)
    lam0 = math.radians(lon0)
    phi0 = math.radians(lat0)

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    sin_phi0 = math.sin(phi0)
    cos_phi0 = math.cos(phi0)
    dlam = lam - lam0

    cos_c = sin_phi0 * sin_phi + cos_phi0 * cos_phi * math.cos(dlam)
    denom = max(1e-9, 1.0 + cos_c)
    k = math.sqrt(2.0 / denom)
    x = k * cos_phi * math.sin(dlam)
    y = k * (cos_phi0 * sin_phi - sin_phi0 * cos_phi * math.cos(dlam))
    return x, y, cos_c


def ortho_project(
    lon: float, lat: float, lon0: float, lat0: float
) -> tuple[float, float, float]:
    lam = math.radians(lon)
    phi = math.radians(lat)
    lam0 = math.radians(lon0)
    phi0 = math.radians(lat0)

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    sin_phi0 = math.sin(phi0)
    cos_phi0 = math.cos(phi0)
    dlam = lam - lam0

    cos_c = sin_phi0 * sin_phi + cos_phi0 * cos_phi * math.cos(dlam)
    x = cos_phi * math.sin(dlam)
    y = cos_phi0 * sin_phi - sin_phi0 * cos_phi * math.cos(dlam)
    return x, y, cos_c


def equal_earth_project(lon: float, lat: float) -> tuple[float, float]:
    """Equal Earth pseudocylindrical projection (Šavrič et al. 2018)."""
    A1 = 1.340264
    A2 = -0.081106
    A3 = 0.000893
    A4 = 0.003796
    phi = math.radians(lat)
    lam = math.radians(lon)
    theta = math.asin((math.sqrt(3.0) / 2.0) * math.sin(phi))
    t2 = theta * theta
    t6 = t2 * t2 * t2
    x = (
        2.0 * math.sqrt(3.0) * lam * math.cos(theta)
    ) / (3.0 * (9.0 * A4 * t6 * t2 + 7.0 * A3 * t6 + 3.0 * A2 * t2 + A1))
    y = theta * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r_lon1, r_lat1 = math.radians(lon1), math.radians(lat1)
    r_lon2, r_lat2 = math.radians(lon2), math.radians(lat2)
    dlon = r_lon2 - r_lon1
    dlat = r_lat2 - r_lat1
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(r_lat1) * math.cos(r_lat2) * math.sin(dlon / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def spherical_centroid_and_radius(
    polys: list[Any], fallback: tuple[float, float] | None = None
) -> tuple[float, float, float]:
    pts: list[tuple[float, float]] = []
    for poly in polys:
        ring = poly[0]
        step = max(1, len(ring) // 40)
        for c in ring[::step]:
            pts.append((c[0], c[1]))
    if not pts:
        if fallback:
            return fallback[0], fallback[1], 100.0
        return 0.0, 0.0, 500.0
    vx = sum(math.cos(math.radians(la)) * math.cos(math.radians(lo)) for lo, la in pts)
    vy = sum(math.cos(math.radians(la)) * math.sin(math.radians(lo)) for lo, la in pts)
    vz = sum(math.sin(math.radians(la)) for _, la in pts)
    norm = math.sqrt(vx * vx + vy * vy + vz * vz) or 1.0
    clon = math.degrees(math.atan2(vy / norm, vx / norm))
    clat = math.degrees(math.asin(max(-1.0, min(1.0, vz / norm))))
    max_r = max(haversine_km(clon, clat, lo, la) for lo, la in pts)
    return clon, clat, max_r


def fmt(v: float) -> str:
    return f"{v:.1f}"


def ring_to_path_data(
    ring: list[list[float]],
    lon0: float,
    lat0: float,
    scale_px: float,
    cx: float,
    cy: float,
    tol: float = 0.55,
    min_cos_c: float = 0.05,
    keep_tiny: bool = False,
) -> tuple[str, float]:
    pts: list[tuple[float, float]] = []
    for coord in ring:
        x_u, y_u, cos_c = laea_project(coord[0], coord[1], lon0, lat0)
        if cos_c < min_cos_c:
            return "", 0.0
        pts.append((cx + x_u * scale_px, cy - y_u * scale_px))

    if len(pts) < 4:
        return "", 0.0

    for i in range(1, len(pts)):
        if math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) > W * 0.42:
            return "", 0.0

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    margin = 45.0
    if max(xs) < -margin or min(xs) > W + margin or max(ys) < -margin or min(ys) > H + margin:
        return "", 0.0

    span = max(max(xs) - min(xs), max(ys) - min(ys))
    if not keep_tiny and span < 0.7:
        return "", 0.0

    if tol > 0 and span > 3.5:
        try:
            poly = Polygon(pts)
            if poly.is_valid:
                simp = poly.simplify(tol, preserve_topology=True)
                if not simp.is_empty and simp.geom_type == "Polygon":
                    pts = list(simp.exterior.coords)
        except Exception:
            pass

    if len(pts) < 4:
        return "", 0.0

    d = "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts) + "Z"
    return d, span


def choose_scale_km(scale_px: float) -> int:
    candidates = [25, 50, 100, 200, 250, 500, 1000, 2000]
    best = 500
    best_dist = 1e9
    for km in candidates:
        px = 2.0 * math.sin((km / EARTH_RADIUS_KM) / 2.0) * scale_px
        if 105.0 <= px <= 185.0:
            return km
        dist = abs(px - 140.0)
        if dist < best_dist:
            best_dist = dist
            best = km
    return best


def largest_poly(polys: list[Any]) -> list[Any]:
    """Return the single largest polygon (by rough lon/lat bbox area) for clean homeland labeling."""
    if len(polys) <= 1:
        return polys
    best = polys[0]
    best_area = -1.0
    for p in polys:
        x0, y0, x1, y1 = poly_bbox(p[0])
        dx = x1 - x0
        if dx > 180.0:
            dx = 360.0 - dx
        area = dx * (y1 - y0)
        if area > best_area:
            best_area = area
            best = p
    return [best]


def build_graticule(
    lon0: float, lat0: float, scale_px: float, cx: float, cy: float, step: int = 10
) -> list[str]:
    paths: list[str] = []

    def curve_d(pts: list[tuple[float, float]]) -> str:
        ls = LineString(pts).simplify(0.8, preserve_topology=False)
        return "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in ls.coords)

    def project_curve(coords: list[tuple[float, float]]):
        seg: list[tuple[float, float]] = []
        for lon, lat in coords:
            x_u, y_u, cos_c = laea_project(lon, lat, lon0, lat0)
            if cos_c < 0.08:
                if len(seg) >= 2:
                    paths.append(curve_d(seg))
                seg = []
                continue
            px, py = cx + x_u * scale_px, cy - y_u * scale_px
            if seg and math.hypot(px - seg[-1][0], py - seg[-1][1]) > W * 0.35:
                if len(seg) >= 2:
                    paths.append(curve_d(seg))
                seg = [(px, py)]
            else:
                seg.append((px, py))
        if len(seg) >= 2:
            paths.append(curve_d(seg))

    for lat in range(-80, 81, step):
        project_curve([(lon, lat) for lon in range(-180, 181, 2)])
    for lon in range(-180, 180, step):
        project_curve([(lon, lat) for lat in range(-80, 81, 2)])
    return paths


def build_globe_inset(
    land_fc: dict[str, Any],
    highlight_polys: list[Any],
    center_lon: float,
    center_lat: float,
    gx: float,
    gy: float,
    gr: float,
    clip_id: str,
    is_region: bool = False,
) -> str:
    def proj_ring_ortho(ring: list[list[float]], tol: float = 0.5) -> str:
        pts: list[tuple[float, float]] = []
        any_front = False
        for lon, lat in ring:
            xu, yu, cos_c = ortho_project(lon, lat, center_lon, center_lat)
            if cos_c >= 0:
                any_front = True
            else:
                r = math.hypot(xu, yu)
                if r > 1e-6:
                    xu /= r
                    yu /= r
            pts.append((gx + xu * gr, gy - yu * gr))
        if not any_front or len(pts) < 4:
            return ""
        try:
            ls = LineString(pts).simplify(tol, preserve_topology=False)
            if len(ls.coords) >= 4:
                pts = list(ls.coords)
        except Exception:
            pass
        return "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts) + "Z"

    grat_paths: list[str] = []
    for lat in (-60, -30, 0, 30, 60):
        seg: list[tuple[float, float]] = []
        for lon in range(-180, 181, 5):
            xu, yu, cos_c = ortho_project(lon, lat, center_lon, center_lat)
            if cos_c >= 0.02:
                seg.append((gx + xu * gr, gy - yu * gr))
            else:
                if len(seg) >= 2:
                    grat_paths.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in seg))
                seg = []
        if len(seg) >= 2:
            grat_paths.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in seg))

    land_d = [
        d
        for feat in land_fc["features"]
        for poly in iter_polygons(feat["geometry"])
        if (d := proj_ring_ortho(poly[0], tol=0.65))
    ]
    target_d = [
        d
        for poly in highlight_polys
        if (d := proj_ring_ortho(poly[0], tol=0.35))
    ]

    hl_lon, hl_lat, _ = spherical_centroid_and_radius(highlight_polys, (center_lon, center_lat))
    tx, ty, _ = ortho_project(hl_lon, hl_lat, center_lon, center_lat)
    hx = gx + tx * gr
    hy = gy - ty * gr

    t_cls = "upp-map-globe-target-region" if is_region else "upp-map-globe-target"
    h_cls = "upp-map-globe-halo-region" if is_region else "upp-map-globe-halo"
    halo_r = 12.0 if is_region else 8.5

    out = [
        f'<g class="upp-map-globe" clip-path="url(#{clip_id})">',
        f'  <circle cx="{fmt(gx)}" cy="{fmt(gy)}" r="{fmt(gr + 3.5)}" class="upp-map-globe-backdrop" />',
        f'  <circle cx="{fmt(gx)}" cy="{fmt(gy)}" r="{fmt(gr)}" class="upp-map-globe-ocean" />',
    ]
    for gd in grat_paths:
        out.append(f'  <path d="{gd}" class="upp-map-globe-graticule" />')
    if land_d:
        out.append(f'  <path d="{" ".join(land_d)}" class="upp-map-globe-land" />')
    if target_d:
        out.append(f'  <path d="{" ".join(target_d)}" class="{t_cls}" />')
    out.append(f'  <circle cx="{fmt(hx)}" cy="{fmt(hy)}" r="{halo_r:.1f}" class="{h_cls}" />')
    out.append(f'  <circle cx="{fmt(gx)}" cy="{fmt(gy)}" r="{fmt(gr)}" class="upp-map-globe-rim" />')
    out.append("</g>")
    return "\n".join(out)


def boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def estimate_text_box(
    text: str, x: float, y: float, font_size: float, anchor: str = "middle", tracking: float = 0.0
) -> tuple[float, float, float, float]:
    width = len(text) * (font_size * (0.58 + tracking)) + 6.0
    height = font_size + 4.0
    if anchor == "start":
        x0, x1 = x - 2.0, x + width - 2.0
    elif anchor == "end":
        x0, x1 = x - width + 2.0, x + 2.0
    else:
        x0, x1 = x - width / 2.0, x + width / 2.0
    return (x0, y - height + 2.0, x1, y + 3.0)


def try_place_label(
    text: str,
    px: float,
    py: float,
    font_size: float,
    occupied: list[tuple[float, float, float, float]],
    candidates: list[tuple[float, float, str]],
    tracking: float = 0.0,
) -> tuple[float, float, str] | None:
    for dx, dy, anchor in candidates:
        x, y = px + dx, py + dy
        box = estimate_text_box(text, x, y, font_size, anchor, tracking)
        if box[0] < 10 or box[2] > W - 10 or box[1] < 10 or box[3] > H - 10:
            continue
        if any(boxes_overlap(box, b) for b in occupied):
            continue
        occupied.append(box)
        return (x, y, anchor)
    return None


def load_capitals(places_fc: dict[str, Any]) -> dict[str, tuple[str, float, float]]:
    caps: dict[str, tuple[str, float, float]] = {}
    for feat in places_fc["features"]:
        p = feat.get("properties", {})
        is_cap = p.get("adm0cap") == 1 or p.get("ADM0CAP") == 1
        if not is_cap:
            continue
        iso = str(
            p.get("adm0_a3")
            or p.get("ADM0_A3")
            or p.get("sov_a3")
            or p.get("ISO_A3")
            or ""
        )
        if not iso or iso == "-99":
            continue
        name = str(p.get("name") or p.get("NAME") or "").strip()
        coords = feat.get("geometry", {}).get("coordinates")
        if name and coords and len(coords) >= 2:
            caps[iso] = (name, float(coords[0]), float(coords[1]))
    caps.update(CAPITAL_OVERRIDES)
    return caps


def build_feature_index(fc: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    idx: dict[str, list[dict[str, Any]]] = {}
    for feat in fc["features"]:
        iso = feature_iso(feat.get("properties", {}))
        if iso:
            idx.setdefault(iso, []).append(feat)
    return idx


def get_polys_for_isos(
    isos: list[str],
    primary_idx: dict[str, list[dict[str, Any]]],
    fallback_idx: dict[str, list[dict[str, Any]]],
    bbox_filter: tuple[float, float, float, float] | None = None,
) -> list[Any]:
    polys: list[Any] = []
    for iso in isos:
        feats = primary_idx.get(iso) or fallback_idx.get(iso) or []
        for feat in feats:
            geom = feat.get("geometry")
            if not geom:
                continue
            if bbox_filter:
                polys.extend(filter_polygons_by_bbox(geom, bbox_filter))
            else:
                polys.extend(list(iter_polygons(geom)))
    return polys


def render_world_overview(ne_data: dict[str, dict[str, Any]]) -> pathlib.Path:
    """Render equal-area Equal Earth world overview map."""
    fc = ne_data["countries_50m"]
    # Equal Earth max extents: x in [-2.6813, 2.6813], y in [-1.3174, 1.3174]
    max_x, _ = equal_earth_project(180, 0)
    _, max_y = equal_earth_project(0, 90)
    pad_x, pad_y = 22.0, 18.0
    scale = min((W - 2 * pad_x) / (2 * max_x), (H - 2 * pad_y) / (2 * max_y))
    cx, cy = W / 2.0, H / 2.0

    def p(lon: float, lat: float) -> tuple[float, float]:
        x, y = equal_earth_project(lon, lat)
        return cx + x * scale, cy - y * scale

    # Outer Equal Earth oval outline
    outline_pts = [p(-180, lat) for lat in range(-90, 91, 2)]
    outline_pts += [p(180, lat) for lat in range(90, -91, -2)]
    outline_d = "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in outline_pts) + "Z"

    grat: list[str] = []
    for lat in range(-60, 61, 30):
        pts = [p(lon, lat) for lon in range(-180, 181, 4)]
        grat.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts))
    for lon in range(-150, 151, 30):
        pts = [p(lon, lat) for lat in range(-88, 89, 4)]
        grat.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts))

    land_d: list[str] = []
    for feat in fc["features"]:
        iso = feature_iso(feat.get("properties", {}))
        if iso == "ATA":
            continue
        for poly in iter_polygons(feat.get("geometry")):
            pts = [p(c[0], c[1]) for c in poly[0]]
            if len(pts) < 4:
                continue
            # Check seam jump
            if any(abs(pts[i][0] - pts[i - 1][0]) > W * 0.45 for i in range(1, len(pts))):
                continue
            xs = [pt[0] for pt in pts]
            ys = [pt[1] for pt in pts]
            if max(max(xs) - min(xs), max(ys) - min(ys)) < 0.7:
                continue
            try:
                poly_sh = Polygon(pts)
                if poly_sh.is_valid:
                    s = poly_sh.simplify(0.65, preserve_topology=True)
                    if not s.is_empty and s.geom_type == "Polygon":
                        pts = list(s.exterior.coords)
            except Exception:
                pass
            if len(pts) >= 4:
                land_d.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in pts) + "Z")

    labels = [
        ("NORTH AMERICA", -102, 46),
        ("SOUTH AMERICA", -60, -16),
        ("EUROPE", 15, 53),
        ("AFRICA", 21, 5),
        ("MIDDLE EAST", 45, 29),
        ("ASIA", 94, 46),
        ("OCEANIA", 142, -25),
    ]

    clip_id = "upp-map-clip-world-overview"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="Global overview map of U.S. Foreign Policy regions" '
        f'class="upp-map-svg" '
        f'data-kicker="Global Coverage · 195 Countries &amp; Territories" '
        f'data-title="U.S. Foreign Policy by Region" '
        f'data-subtitle="Equal-area global overview of country and regional dossiers" '
        f'data-region="Global" '
        f'data-projection="Equal Earth">',
        "  <style>",
        SVG_STYLES,
        "  </style>",
        "  <defs>",
        f'    <clipPath id="{clip_id}"><path d="{outline_d}" /></clipPath>',
        "  </defs>",
        f'  <path d="{outline_d}" class="upp-map-world-ocean" />',
        f'  <g clip-path="url(#{clip_id})">',
    ]
    for gd in grat:
        lines.append(f'    <path d="{gd}" class="upp-map-graticule" />')
    lines.append(f'    <path d="{" ".join(land_d)}" class="upp-map-world-land" />')
    for text, lon, lat in labels:
        lx, ly = p(lon, lat)
        lines.append(
            f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="middle" '
            f'class="upp-map-world-label">{html.escape(text)}</text>'
        )
    lines.append("  </g>")
    lines.append(f'  <path d="{outline_d}" fill="none" class="upp-map-frame" />')
    lines.append("</svg>")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "world-overview.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def render_curated_new_zealand(ne_data: dict[str, dict[str, Any]]) -> pathlib.Path:
    spec = CURATED_NEW_ZEALAND
    lon0, lat0 = spec["center"]
    view_radius_km = spec["view_radius_km"]
    ang_rad = view_radius_km / EARTH_RADIUS_KM
    half_x_unit = 2.0 * math.sin(ang_rad / 2.0)
    scale_px = (W / 2.0) / half_x_unit
    cx, cy = W / 2.0, H / 2.0

    countries_fc = ne_data["countries_50m"]
    land_fc = ne_data["land_110m"]
    target_set = set(spec["target_isos"])
    region_set = set(spec["region_isos"])

    land_paths, region_paths, target_paths, target_polys = [], [], [], []
    for feat in countries_fc["features"]:
        iso = feature_iso(feat.get("properties", {}))
        is_target = iso in target_set
        is_region = iso in region_set
        tol = 0.35 if is_target else 0.55
        bucket = target_paths if is_target else (region_paths if is_region else land_paths)
        for poly in iter_polygons(feat.get("geometry")):
            if is_target:
                target_polys.append(poly)
            outer_d, _ = ring_to_path_data(
                poly[0], lon0, lat0, scale_px, cx, cy, tol=tol, keep_tiny=is_target
            )
            if not outer_d:
                continue
            d_parts = [outer_d]
            for hole in poly[1:]:
                hd, _ = ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=tol)
                if hd:
                    d_parts.append(hd)
            bucket.append(" ".join(d_parts))

    grat_paths = build_graticule(lon0, lat0, scale_px, cx, cy, step=10)

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    scale_km = spec["scale_km"]
    bar_px = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0) * scale_px
    sb_x2, sb_y = W - 24, H - 24
    sb_x1 = sb_x2 - bar_px

    clip_main = "upp-map-clip-new-zealand"
    clip_globe = "upp-map-globe-clip-new-zealand"
    globe_svg = build_globe_inset(
        land_fc, target_polys, lon0, lat0, gx=68, gy=H - 68, gr=48, clip_id=clip_globe
    )

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-label="Locator map of New Zealand" '
        f'class="upp-map-svg" '
        f'data-kicker="{html.escape(spec["kicker"])}" '
        f'data-title="{html.escape(spec["title"])}" '
        f'data-subtitle="{html.escape(spec["subtitle"])}" '
        f'data-region="{html.escape(spec["region"])}" '
        f'data-projection="Lambert Azimuthal Equal-Area">',
        "  <style>",
        SVG_STYLES,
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
    if region_paths:
        lines.append(f'    <path d="{" ".join(region_paths)}" class="upp-map-region" />')
    if target_paths:
        lines.append(f'    <path d="{" ".join(target_paths)}" class="upp-map-target" />')
    for wl in spec["water_labels"]:
        wx, wy = proj(wl["lon"], wl["lat"])
        if 20 < wx < W - 20 and 20 < wy < H - 20:
            lines.append(
                f'    <text x="{fmt(wx)}" y="{fmt(wy)}" text-anchor="middle" '
                f'class="upp-map-label-water">{html.escape(wl["text"])}</text>'
            )
    for nl in spec["neighbor_labels"]:
        nx, ny = proj(nl["lon"], nl["lat"])
        nx += nl.get("dx", 0)
        ny += nl.get("dy", 0)
        if 18 < nx < W - 18 and 18 < ny < H - 18:
            lines.append(
                f'    <text x="{fmt(nx)}" y="{fmt(ny)}" text-anchor="{nl.get("anchor", "middle")}" '
                f'class="upp-map-label-neighbor">{html.escape(nl["text"])}</text>'
            )
    tl = spec["target_label"]
    tx, ty = proj(tl["lon"], tl["lat"])
    lines.append(
        f'    <text x="{fmt(tx + tl.get("dx", 0))}" y="{fmt(ty + tl.get("dy", 0))}" '
        f'text-anchor="{tl.get("anchor", "start")}" '
        f'class="upp-map-label-target">{html.escape(tl["text"])}</text>'
    )
    cap = spec["capital"]
    kx, ky = proj(cap["lon"], cap["lat"])
    lx, ly = kx + cap["dx"], ky + cap["dy"]
    lines.extend([
        f'    <line x1="{fmt(kx)}" y1="{fmt(ky)}" x2="{fmt(lx - 2)}" y2="{fmt(ly - 3)}" class="upp-map-leader" />',
        f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="4.6" class="upp-map-cap-ring" />',
        f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="3.0" class="upp-map-cap-dot" />',
        f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="{cap["anchor"]}" '
        f'class="upp-map-label-capital">{html.escape(cap["name"])}</text>',
        "    " + globe_svg.replace("\n", "\n    "),
        '    <g class="upp-map-scale">',
        f'      <rect x="{fmt(sb_x1 - 10)}" y="{fmt(sb_y - 19)}" width="{fmt(bar_px + 20)}" height="28" rx="3" class="upp-map-scale-bg" />',
        f'      <path d="M{fmt(sb_x1)},{fmt(sb_y - 4)}V{fmt(sb_y)}H{fmt(sb_x2)}V{fmt(sb_y - 4)}" class="upp-map-scale-line" />',
        f'      <line x1="{fmt((sb_x1 + sb_x2) / 2)}" y1="{fmt(sb_y - 3)}" x2="{fmt((sb_x1 + sb_x2) / 2)}" y2="{fmt(sb_y)}" class="upp-map-scale-line" />',
        f'      <text x="{fmt(sb_x1)}" y="{fmt(sb_y - 7)}" text-anchor="start" class="upp-map-scale-text">0</text>',
        (
            f'      <text x="{fmt((sb_x1 + sb_x2) / 2)}" y="{fmt(sb_y - 7)}" text-anchor="middle" class="upp-map-scale-text">{scale_km // 2:,}</text>'
            if bar_px >= 95.0
            else ""
        ),
        f'      <text x="{fmt(sb_x2)}" y="{fmt(sb_y - 7)}" text-anchor="end" class="upp-map-scale-text">{scale_km:,} km</text>',
        "    </g>",
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])
    out = OUT_DIR / "new-zealand.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def render_laea_map(
    slug: str,
    title: str,
    kicker: str,
    subtitle: str,
    region_name: str,
    target_isos: list[str],
    region_isos: list[str],
    ne_data: dict[str, dict[str, Any]],
    idx_50m: dict[str, list[dict[str, Any]]],
    idx_10m: dict[str, list[dict[str, Any]]],
    idx_sub10: dict[str, list[dict[str, Any]]],
    capitals: dict[str, tuple[str, float, float]],
    is_region: bool = False,
) -> pathlib.Path:
    bbox_filter = TARGET_BBOX_FILTER.get(slug)

    # First locate target geometry using best available source (subunits for BES/GUF)
    def lookup_target_polys(primary_idx, fallback_idx):
        if slug in ("bonaire", "french-guiana"):
            return get_polys_for_isos(target_isos, idx_sub10, fallback_idx, bbox_filter)
        return get_polys_for_isos(target_isos, primary_idx, fallback_idx, bbox_filter)

    probe_polys = lookup_target_polys(idx_10m, idx_50m)
    fallback_pt = MANUAL_POINTS.get(target_isos[0]) if len(target_isos) == 1 else None
    clon, clat, r_km = spherical_centroid_and_radius(probe_polys, fallback_pt)

    if slug in FRAME_OVERRIDES:
        lon0, lat0, view_radius_km = FRAME_OVERRIDES[slug]
    elif is_region:
        lon0, lat0 = clon, clat
        view_radius_km = max(900.0, min(4600.0, r_km * 1.45))
    else:
        lon0, lat0 = clon, clat
        view_radius_km = max(420.0, min(5200.0, r_km * 3.05))

    # Choose 10m for zoomed views or microstates/territories missing from 50m
    use_10m = (
        view_radius_km <= 1150.0
        or any(iso not in idx_50m for iso in target_isos)
        or slug in ("bonaire", "french-guiana", "vatican-city", "saint-barthelemy", "sint-maarten")
    )
    fc_main = ne_data["countries_10m"] if use_10m else ne_data["countries_50m"]
    tol_other = 0.65 if use_10m else 0.55
    tol_target = 0.40 if use_10m else 0.38

    ang_rad = view_radius_km / EARTH_RADIUS_KM
    half_x_unit = 2.0 * math.sin(ang_rad / 2.0)
    scale_px = (W / 2.0) / half_x_unit
    cx, cy = W / 2.0, H / 2.0

    target_set = set(target_isos)
    region_set = set(region_isos)

    land_paths: list[str] = []
    region_paths: list[str] = []
    target_paths: list[str] = []
    highlight_polys: list[Any] = []
    neighbor_candidates: list[tuple[float, str, float, float, bool]] = []
    max_target_span = 0.0

    for feat in fc_main["features"]:
        props = feat.get("properties", {})
        iso = feature_iso(props)
        is_target = iso in target_set
        is_region_peer = iso in region_set

        # Skip mainland France polygon as target when rendering French Guiana, and vice versa
        if slug == "french-guiana" and iso == "FRA":
            is_target = False
        if slug == "bonaire" and iso == "NLD":
            is_target = False

        polys = list(iter_polygons(feat.get("geometry")))
        if is_target and bbox_filter:
            # Render filtered homeland as target, rest as neutral/region land
            in_polys = filter_polygons_by_bbox(feat.get("geometry"), bbox_filter)
            out_polys = [p for p in polys if p not in in_polys]
        else:
            in_polys = polys if is_target else []
            out_polys = [] if is_target else polys

        if is_target:
            for poly in in_polys:
                highlight_polys.append(poly)
                d, span = ring_to_path_data(
                    poly[0], lon0, lat0, scale_px, cx, cy, tol=tol_target, keep_tiny=True
                )
                if not d:
                    continue
                max_target_span = max(max_target_span, span)
                parts = [d]
                for hole in poly[1:]:
                    hd, _ = ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=tol_target)
                    if hd:
                        parts.append(hd)
                target_paths.append(" ".join(parts))

            if is_region and len(in_polys) > 0:
                lp = largest_poly(in_polys)
                p_lon, p_lat, p_r = spherical_centroid_and_radius(lp)
                if (slug, iso) in REGION_LABEL_POINT_OVERRIDES:
                    p_lon, p_lat = REGION_LABEL_POINT_OVERRIDES[(slug, iso)]
                    p_r = max(p_r, 1200.0)
                xu, yu, cos_c = laea_project(p_lon, p_lat, lon0, lat0)
                if cos_c > 0.15:
                    px, py = cx + xu * scale_px, cy - yu * scale_px
                    if 28 < px < W - 28 and 24 < py < H - 24:
                        raw_nm = str(props.get("NAME") or props.get("ADMIN") or iso)
                        nm = short_name(raw_nm)
                        if raw_nm not in REGION_LABEL_SKIP_NAMES and nm not in REGION_LABEL_SKIP_NAMES:
                            neighbor_candidates.append((p_r, nm, px, py, True))

        if out_polys:
            bucket = region_paths if (is_region_peer and not is_region) else land_paths
            max_span_n = 0.0
            for poly in out_polys:
                d, span = ring_to_path_data(
                    poly[0], lon0, lat0, scale_px, cx, cy, tol=tol_other, keep_tiny=False
                )
                if not d:
                    continue
                max_span_n = max(max_span_n, span)
                parts = [d]
                for hole in poly[1:]:
                    hd, _ = ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=tol_other)
                    if hd:
                        parts.append(hd)
                bucket.append(" ".join(parts))

            if not is_region and max_span_n > 20.0 and iso != "ATA":
                lp = largest_poly(out_polys)
                n_lon, n_lat, _ = spherical_centroid_and_radius(lp)
                xu, yu, cos_c = laea_project(n_lon, n_lat, lon0, lat0)
                if cos_c > 0.15:
                    px, py = cx + xu * scale_px, cy - yu * scale_px
                    if 36 < px < W - 36 and 28 < py < H - 30:
                        nm = short_name(str(props.get("NAME") or props.get("ADMIN") or iso))
                        if nm.lower() != title.lower():
                            neighbor_candidates.append((max_span_n, nm, px, py, False))

    # Overlay subunit polygon explicitly for Bonaire / French Guiana if not yet captured in target_paths
    if slug in ("bonaire", "french-guiana"):
        target_paths = []
        highlight_polys = []
        max_target_span = 0.0
        for poly in get_polys_for_isos(target_isos, idx_sub10, idx_10m, bbox_filter):
            highlight_polys.append(poly)
            d, span = ring_to_path_data(
                poly[0], lon0, lat0, scale_px, cx, cy, tol=0.35, keep_tiny=True
            )
            if d:
                max_target_span = max(max_target_span, span)
                target_paths.append(d)

    # Graticule step scales cleanly with zoom
    grat_step = 5 if view_radius_km <= 1100 else (10 if view_radius_km <= 3200 else 15)
    grat_paths = build_graticule(lon0, lat0, scale_px, cx, cy, step=grat_step)

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    # Exclusion zones for collision-free labels
    occupied: list[tuple[float, float, float, float]] = [
        (0.0, H - 128.0, 128.0, H),       # mini globe inset
        (W - 200.0, H - 52.0, W, H),      # scale bar
    ]

    scale_km = choose_scale_km(scale_px)
    bar_px = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0) * scale_px
    sb_x2, sb_y = W - 24, H - 24
    sb_x1 = sb_x2 - bar_px

    # Compute target point for locator ring & label
    t_lon, t_lat, _ = spherical_centroid_and_radius(highlight_polys, fallback_pt)
    tx, ty = proj(t_lon, t_lat)

    clip_main = f"upp-map-clip-{slug}"
    clip_globe = f"upp-map-globe-clip-{slug}"
    globe_svg = build_globe_inset(
        ne_data["land_110m"],
        highlight_polys,
        lon0,
        lat0,
        gx=68,
        gy=H - 68,
        gr=48,
        clip_id=clip_globe,
        is_region=is_region,
    )

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-label="Locator map of {html.escape(title)}" '
        f'class="upp-map-svg" '
        f'data-kicker="{html.escape(kicker)}" '
        f'data-title="{html.escape(title)}" '
        f'data-subtitle="{html.escape(subtitle)}" '
        f'data-region="{html.escape(region_name)}" '
        f'data-projection="Lambert Azimuthal Equal-Area">',
        "  <style>",
        SVG_STYLES,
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
    if region_paths and not is_region:
        lines.append(f'    <path d="{" ".join(region_paths)}" class="upp-map-region" />')
    if target_paths:
        t_class = "upp-map-region-focus" if is_region else "upp-map-target"
        lines.append(f'    <path d="{" ".join(target_paths)}" class="{t_class}" />')

    # Locator ring for tiny countries/islands/microstates
    if not is_region and max_target_span < 26.0 and 12 < tx < W - 12 and 12 < ty < H - 12:
        lines.append(
            f'    <circle cx="{fmt(tx)}" cy="{fmt(ty)}" r="13" class="upp-map-locator-ring" />'
        )
        occupied.append((tx - 15, ty - 15, tx + 15, ty + 15))

    # Labels
    if is_region:
        # Label up to 18 largest member countries cleanly inside the region
        neighbor_candidates.sort(key=lambda item: item[0], reverse=True)
        placed = 0
        seen_names: set[str] = set()
        for _, nm, px, py, _ in neighbor_candidates:
            if placed >= 18 or nm in seen_names:
                continue
            pos = try_place_label(
                nm,
                px,
                py,
                10.0,
                occupied,
                [
                    (0, 4, "middle"),
                    (0, -9, "middle"),
                    (0, 15, "middle"),
                    (12, 4, "start"),
                    (-12, 4, "end"),
                    (12, -8, "start"),
                    (-12, -8, "end"),
                    (12, 14, "start"),
                    (-12, 14, "end"),
                ],
            )
            if pos:
                lx, ly, anch = pos
                lines.append(
                    f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="{anch}" '
                    f'class="upp-map-label-region-item">{html.escape(nm)}</text>'
                )
                seen_names.add(nm)
                placed += 1
    else:
        # 1. Target country uppercase label (offset gently south if huge so northern capitals like Paris/Moscow/Beijing fit)
        label_text = title.upper()
        if len(label_text) > 26:
            label_text = short_name(title).upper()
        t_cands = (
            [(0, 24, "middle"), (0, 4, "middle"), (0, -20, "middle"), (18, 5, "start"), (-18, 5, "end")]
            if max_target_span >= 85
            else [
                (0, 4, "middle") if max_target_span >= 65 else (18, 5, "start"),
                (0, -18, "middle"),
                (18, 5, "start"),
                (-18, 5, "end"),
                (0, 22, "middle"),
                (18, -14, "start"),
                (-18, -14, "end"),
            ]
        )
        t_pos = try_place_label(label_text, tx, ty, 13.0, occupied, t_cands, tracking=0.08)
        if t_pos:
            lx, ly, anch = t_pos
            lines.append(
                f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="{anch}" '
                f'class="upp-map-label-target">{html.escape(label_text)}</text>'
            )

        # 2. Capital dot + label (skip on multi-country groups or duplicate city-state names)
        if len(target_isos) == 1 and target_isos[0] in capitals:
            cap_name, cap_lon, cap_lat = capitals[target_isos[0]]
            kx, ky = proj(cap_lon, cap_lat)
            if 14 < kx < W - 14 and 14 < ky < H - 14:
                show_cap_label = cap_name.lower() not in (title.lower(), label_text.lower())
                if max_target_span >= 24.0:
                    lines.append(
                        f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="4.3" class="upp-map-cap-ring" />'
                    )
                    lines.append(
                        f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="2.8" class="upp-map-cap-dot" />'
                    )
                    if show_cap_label:
                        c_pos = try_place_label(
                            cap_name,
                            kx,
                            ky,
                            10.5,
                            occupied,
                            [
                                (9, 4, "start"),
                                (-9, 4, "end"),
                                (9, -8, "start"),
                                (-9, -8, "end"),
                                (0, 16, "middle"),
                                (0, -10, "middle"),
                            ],
                        )
                        if c_pos:
                            clx, cly, canch = c_pos
                            lines.append(
                                f'    <text x="{fmt(clx)}" y="{fmt(cly)}" text-anchor="{canch}" '
                                f'class="upp-map-label-capital">{html.escape(cap_name)}</text>'
                            )

        # 3. Sparse neighbor labels (up to 6 largest visible neighbors)
        neighbor_candidates.sort(key=lambda item: item[0], reverse=True)
        placed = 0
        seen_names = {title.lower(), label_text.lower()}
        for _, nm, px, py, _ in neighbor_candidates:
            if placed >= 6 or nm.lower() in seen_names:
                continue
            pos = try_place_label(
                nm,
                px,
                py,
                10.0,
                occupied,
                [(0, 4, "middle"), (0, -8, "middle"), (10, 4, "start"), (-10, 4, "end")],
            )
            if pos:
                lx, ly, anch = pos
                lines.append(
                    f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="{anch}" '
                    f'class="upp-map-label-neighbor">{html.escape(nm)}</text>'
                )
                seen_names.add(nm.lower())
                placed += 1

    # Globe inset + scale bar
    lines.extend([
        "    " + globe_svg.replace("\n", "\n    "),
        '    <g class="upp-map-scale">',
        f'      <rect x="{fmt(sb_x1 - 10)}" y="{fmt(sb_y - 19)}" width="{fmt(bar_px + 20)}" height="28" rx="3" class="upp-map-scale-bg" />',
        f'      <path d="M{fmt(sb_x1)},{fmt(sb_y - 4)}V{fmt(sb_y)}H{fmt(sb_x2)}V{fmt(sb_y - 4)}" class="upp-map-scale-line" />',
        f'      <line x1="{fmt((sb_x1 + sb_x2) / 2)}" y1="{fmt(sb_y - 3)}" x2="{fmt((sb_x1 + sb_x2) / 2)}" y2="{fmt(sb_y)}" class="upp-map-scale-line" />',
        f'      <text x="{fmt(sb_x1)}" y="{fmt(sb_y - 7)}" text-anchor="start" class="upp-map-scale-text">0</text>',
        (
            f'      <text x="{fmt((sb_x1 + sb_x2) / 2)}" y="{fmt(sb_y - 7)}" text-anchor="middle" class="upp-map-scale-text">{scale_km // 2:,}</text>'
            if bar_px >= 95.0
            else ""
        ),
        f'      <text x="{fmt(sb_x2)}" y="{fmt(sb_y - 7)}" text-anchor="end" class="upp-map-scale-text">{scale_km:,} km</text>',
        "    </g>",
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{slug}.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def discover_all_pages(
    ne_name_to_iso: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    files = sorted(DOCS_DIR.rglob("*.md"))
    region_isos: dict[str, list[str]] = {}
    pages: list[dict[str, Any]] = []

    for f in files:
        rel = f.relative_to(DOCS_DIR).as_posix()
        parts = rel.split("/")
        txt = f.read_text(encoding="utf-8", errors="replace")
        m_chart = re.search(r'<UppChart\s+id="([^"]+)"', txt)
        chart_id = m_chart.group(1) if m_chart else ""
        m_title = re.search(r'^title:\s*"([^"]+)"', txt, re.M)
        raw_title = m_title.group(1) if m_title else f.stem

        if rel == "index.md":
            pages.append({"slug": "world-overview", "kind": "world", "rel": rel})
            continue

        folder = parts[0]
        if f.name == "index.md":
            slug = chart_id.split("/", 1)[1] if "/" in chart_id else f"region-{folder.lower()}"
            pages.append({
                "slug": slug,
                "kind": "region",
                "folder": folder,
                "region_name": REGION_DISPLAY_NAMES.get(folder, folder),
                "rel": rel,
            })
            continue

        slug = chart_id.split("/", 1)[1] if "/" in chart_id else f.stem.lower().replace(" ", "-")
        # Clean display title (handle Georgia's long frontmatter title)
        display_title = "Georgia" if slug == "georgia" else (
            re.sub(r"^\d+\.\s*", "", f.stem).replace("_", "'")
        )
        isos = SLUG_TO_ISOS.get(slug)
        if not isos:
            key = raw_title.lower().strip()
            iso = ne_name_to_iso.get(key) or ne_name_to_iso.get(display_title.lower())
            isos = [iso] if iso else []

        if isos:
            region_isos.setdefault(folder, [])
            for iso in isos:
                if iso not in region_isos[folder]:
                    region_isos[folder].append(iso)

        pages.append({
            "slug": slug,
            "kind": "country",
            "folder": folder,
            "region_name": REGION_DISPLAY_NAMES.get(folder, folder),
            "title": display_title,
            "isos": isos,
            "rel": rel,
        })

    return pages, region_isos


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate all 208 UPP editorial locator maps.")
    parser.add_argument("--only", help="Comma-separated list of slugs to generate.")
    args = parser.parse_args()

    ne_data = ensure_ne_data()
    idx_50m = build_feature_index(ne_data["countries_50m"])
    idx_10m = build_feature_index(ne_data["countries_10m"])
    idx_sub10 = build_feature_index(ne_data["subunits_10m"])
    capitals = load_capitals(ne_data["places_10m"])

    ne_name_to_iso: dict[str, str] = {}
    for key_fields in (("ADMIN", "NAME", "NAME_LONG", "BRK_NAME", "GEOUNIT"), ("SOVEREIGNT",)):
        for fc in (ne_data["countries_50m"], ne_data["countries_10m"]):
            for feat in fc["features"]:
                p = feat.get("properties", {})
                iso = feature_iso(p)
                if not iso:
                    continue
                for k in key_fields:
                    v = p.get(k)
                    if v:
                        ne_name_to_iso.setdefault(str(v).lower().strip(), iso)

    pages, region_isos = discover_all_pages(ne_name_to_iso)
    only_set = set(s.strip() for s in args.only.split(",")) if args.only else None

    unmatched = []
    generated = []
    for pg in pages:
        slug = pg["slug"]
        if only_set and slug not in only_set:
            continue

        if pg["kind"] == "world":
            out = render_world_overview(ne_data)
            generated.append((slug, out.stat().st_size))
        elif slug == "new-zealand":
            out = render_curated_new_zealand(ne_data)
            generated.append((slug, out.stat().st_size))
        elif pg["kind"] == "region":
            folder = pg["folder"]
            members = list(region_isos.get(folder, []))
            count = sum(1 for p in pages if p.get("kind") == "country" and p.get("folder") == folder)
            out = render_laea_map(
                slug=slug,
                title=pg["region_name"],
                kicker="Regional Overview",
                subtitle=f"{count} countries & territories covered",
                region_name=pg["region_name"],
                target_isos=members,
                region_isos=members,
                ne_data=ne_data,
                idx_50m=idx_50m,
                idx_10m=idx_10m,
                idx_sub10=idx_sub10,
                capitals=capitals,
                is_region=True,
            )
            generated.append((slug, out.stat().st_size))
        else:
            isos = pg["isos"]
            if not isos:
                unmatched.append(pg)
                continue
            folder = pg["folder"]
            peers = list(set(region_isos.get(folder, [])) | set(REGION_EXTRA_PEERS.get(folder, [])))
            cap_label = ""
            if len(isos) == 1 and isos[0] in capitals:
                cap_label = f"Capital: {capitals[isos[0]][0]} · "
            out = render_laea_map(
                slug=slug,
                title=pg["title"],
                kicker=f"Geographic Context · {pg['region_name']}",
                subtitle=f"{cap_label}{pg['region_name']}",
                region_name=pg["region_name"],
                target_isos=isos,
                region_isos=peers,
                ne_data=ne_data,
                idx_50m=idx_50m,
                idx_10m=idx_10m,
                idx_sub10=idx_sub10,
                capitals=capitals,
                is_region=False,
            )
            generated.append((slug, out.stat().st_size))

    sizes_kb = [s / 1024.0 for _, s in generated]
    total_mb = sum(sizes_kb) / 1024.0
    print(f"Generated: {len(generated)} SVGs | Unmatched: {len(unmatched)}")
    if sizes_kb:
        print(
            f"Size stats: min={min(sizes_kb):.1f} KB | avg={sum(sizes_kb)/len(sizes_kb):.1f} KB "
            f"| max={max(sizes_kb):.1f} KB | total={total_mb:.2f} MB"
        )
    for u in unmatched:
        print("  UNMATCHED:", u["rel"], u["title"])
    return 1 if unmatched else 0


if __name__ == "__main__":
    raise SystemExit(main())
