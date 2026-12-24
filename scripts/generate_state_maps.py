"""Generate editorial static SVG locator maps for all 57 U.S. State/Territory pages.

Covers:
  - 50 U.S. states + District of Columbia (ne_10m_admin_1_states_provinces.geojson)
  - 5 inhabited U.S. territories (PRI, GUM, VIR, MNP, ASM from ne_10m_admin_0_countries.geojson)
  - 1 usa-overview.svg for State By State/index.md (contiguous 48 + AK/HI/PR insets)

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
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import generate_fp_maps as gm

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "static" / "maps" / "states"
NE_DIR = gm.CACHE_DIR

W = gm.W
H = gm.H
EARTH_RADIUS_KM = gm.EARTH_RADIUS_KM

# All 50 states + DC + 5 territories: (postal, slug, name, region, capital_name, cap_lon, cap_lat)
JURISDICTIONS: list[tuple[str, str, str, str, str, float, float]] = [
    ("AL", "alabama", "Alabama", "South", "Montgomery", -86.3077, 32.3777),
    ("AK", "alaska", "Alaska", "West", "Juneau", -134.4197, 58.3019),
    ("AZ", "arizona", "Arizona", "West", "Phoenix", -112.0740, 33.4484),
    ("AR", "arkansas", "Arkansas", "South", "Little Rock", -92.2896, 34.7465),
    ("CA", "california", "California", "West", "Sacramento", -121.4944, 38.5816),
    ("CO", "colorado", "Colorado", "West", "Denver", -104.9903, 39.7392),
    ("CT", "connecticut", "Connecticut", "Northeast", "Hartford", -72.6734, 41.7658),
    ("DE", "delaware", "Delaware", "South", "Dover", -75.5244, 39.1582),
    ("FL", "florida", "Florida", "South", "Tallahassee", -84.2807, 30.4383),
    ("GA", "georgia", "Georgia", "South", "Atlanta", -84.3880, 33.7490),
    ("HI", "hawaii", "Hawaii", "West", "Honolulu", -157.8583, 21.3069),
    ("ID", "idaho", "Idaho", "West", "Boise", -116.2023, 43.6150),
    ("IL", "illinois", "Illinois", "Midwest", "Springfield", -89.6501, 39.7817),
    ("IN", "indiana", "Indiana", "Midwest", "Indianapolis", -86.1581, 39.7684),
    ("IA", "iowa", "Iowa", "Midwest", "Des Moines", -93.6250, 41.5868),
    ("KS", "kansas", "Kansas", "Midwest", "Topeka", -95.6752, 39.0473),
    ("KY", "kentucky", "Kentucky", "South", "Frankfort", -84.8733, 38.2009),
    ("LA", "louisiana", "Louisiana", "South", "Baton Rouge", -91.1871, 30.4515),
    ("ME", "maine", "Maine", "Northeast", "Augusta", -69.7795, 44.3106),
    ("MD", "maryland", "Maryland", "South", "Annapolis", -76.4922, 38.9784),
    ("MA", "massachusetts", "Massachusetts", "Northeast", "Boston", -71.0589, 42.3601),
    ("MI", "michigan", "Michigan", "Midwest", "Lansing", -84.5555, 42.7325),
    ("MN", "minnesota", "Minnesota", "Midwest", "Saint Paul", -93.0900, 44.9537),
    ("MS", "mississippi", "Mississippi", "South", "Jackson", -90.1848, 32.2988),
    ("MO", "missouri", "Missouri", "Midwest", "Jefferson City", -92.1735, 38.5767),
    ("MT", "montana", "Montana", "West", "Helena", -112.0391, 46.5884),
    ("NE", "nebraska", "Nebraska", "Midwest", "Lincoln", -96.7026, 40.8136),
    ("NV", "nevada", "Nevada", "West", "Carson City", -119.7674, 39.1638),
    ("NH", "new-hampshire", "New Hampshire", "Northeast", "Concord", -71.5376, 43.2081),
    ("NJ", "new-jersey", "New Jersey", "Northeast", "Trenton", -74.7699, 40.2206),
    ("NM", "new-mexico", "New Mexico", "West", "Santa Fe", -105.9378, 35.6870),
    ("NY", "new-york", "New York", "Northeast", "Albany", -73.7562, 42.6526),
    ("NC", "north-carolina", "North Carolina", "South", "Raleigh", -78.6382, 35.7796),
    ("ND", "north-dakota", "North Dakota", "Midwest", "Bismarck", -100.7837, 46.8083),
    ("OH", "ohio", "Ohio", "Midwest", "Columbus", -82.9988, 39.9612),
    ("OK", "oklahoma", "Oklahoma", "South", "Oklahoma City", -97.5164, 35.4676),
    ("OR", "oregon", "Oregon", "West", "Salem", -123.0351, 44.9429),
    ("PA", "pennsylvania", "Pennsylvania", "Northeast", "Harrisburg", -76.8867, 40.2732),
    ("RI", "rhode-island", "Rhode Island", "Northeast", "Providence", -71.4128, 41.8240),
    ("SC", "south-carolina", "South Carolina", "South", "Columbia", -81.0348, 34.0007),
    ("SD", "south-dakota", "South Dakota", "Midwest", "Pierre", -100.3510, 44.3668),
    ("TN", "tennessee", "Tennessee", "South", "Nashville", -86.7816, 36.1627),
    ("TX", "texas", "Texas", "South", "Austin", -97.7431, 30.2672),
    ("UT", "utah", "Utah", "West", "Salt Lake City", -111.8910, 40.7608),
    ("VT", "vermont", "Vermont", "Northeast", "Montpelier", -72.5754, 44.2601),
    ("VA", "virginia", "Virginia", "South", "Richmond", -77.4360, 37.5407),
    ("WA", "washington", "Washington", "West", "Olympia", -122.9007, 47.0379),
    ("WV", "west-virginia", "West Virginia", "South", "Charleston", -81.6326, 38.3498),
    ("WI", "wisconsin", "Wisconsin", "Midwest", "Madison", -89.4012, 43.0731),
    ("WY", "wyoming", "Wyoming", "West", "Cheyenne", -104.8202, 41.1400),
    ("DC", "district-of-columbia", "District of Columbia", "Federal District", "Washington, D.C.", -77.0369, 38.9072),
]

TERRITORIES: list[tuple[str, str, str, str, str, str, float, float, tuple[float, float, float]]] = [
    ("PR", "puerto-rico", "Puerto Rico", "PRI", "Caribbean", "San Juan", -66.1057, 18.4655, (-66.5, 18.2, 650.0)),
    ("GU", "guam", "Guam", "GUM", "Western Pacific", "Hagåtña", 144.7489, 13.4757, (144.8, 13.8, 650.0)),
    ("VI", "u-s-virgin-islands", "U.S. Virgin Islands", "VIR", "Caribbean", "Charlotte Amalie", -64.9307, 18.3419, (-65.1, 18.1, 450.0)),
    ("MP", "northern-mariana-islands", "Northern Mariana Islands", "MNP", "Western Pacific", "Saipan", 145.7270, 15.1833, (145.5, 15.8, 700.0)),
    ("AS", "american-samoa", "American Samoa", "ASM", "South Pacific", "Pago Pago", -170.7020, -14.2756, (-170.8, -14.2, 550.0)),
]

STATE_FRAME_OVERRIDES: dict[str, tuple[float, float, float]] = {
    "alaska": (-152.5, 63.8, 2250.0),
    "hawaii": (-157.5, 20.6, 780.0),
    "district-of-columbia": (-77.2, 38.9, 440.0),
    "rhode-island": (-71.5, 41.7, 460.0),
    "delaware": (-75.5, 39.0, 480.0),
    "connecticut": (-72.7, 41.6, 480.0),
    "new-jersey": (-74.6, 40.1, 520.0),
    "massachusetts": (-71.8, 42.2, 540.0),
    "maryland": (-77.0, 39.0, 560.0),
    "vermont": (-72.7, 44.0, 540.0),
    "new-hampshire": (-71.6, 43.9, 540.0),
    "california": (-119.5, 37.2, 1320.0),
    "texas": (-99.5, 31.3, 1550.0),
    "florida": (-83.5, 27.9, 1080.0),
}

TERRITORY_REGION_PEERS: dict[str, list[str]] = {
    "PRI": ["DOM", "HTI", "CUB", "JAM", "VIR", "VGB", "AIA", "KNA", "ATG", "GLP", "DMA", "BRB", "CUW", "ABW"],
    "VIR": ["PRI", "VGB", "AIA", "SXM", "BLM", "KNA", "ATG", "DOM", "MSR", "GLP"],
    "GUM": ["MNP", "FSM", "PLW", "PHL"],
    "MNP": ["GUM", "FSM", "PLW"],
    "ASM": ["WSM", "TON", "COK", "NIU", "WLF", "FJI"],
}

# Clean abbreviations for dense eastern states on the USA overview map
OVERVIEW_ABBR: dict[str, str] = {
    "CT": "CT", "DE": "DE", "MD": "MD", "MA": "MA", "NH": "NH", "NJ": "NJ",
    "RI": "RI", "VT": "VT", "WV": "WV", "DC": "DC",
}


def load_data() -> dict[str, Any]:
    return {
        "states_10m": json.loads((NE_DIR / "ne_10m_admin_1_states_provinces.geojson").read_text(encoding="utf-8")),
        "countries_10m": json.loads((NE_DIR / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8")),
        "countries_50m": json.loads((NE_DIR / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8")),
        "land_110m": json.loads((NE_DIR / "ne_110m_land.geojson").read_text(encoding="utf-8")),
    }


def get_us_states(fc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    by_postal: dict[str, dict[str, Any]] = {}
    for feat in fc["features"]:
        p = feat.get("properties", {})
        if p.get("adm0_a3") != "USA" and p.get("iso_a2") != "US":
            continue
        postal = str(p.get("postal") or "").strip()
        if postal:
            by_postal[postal] = feat
    return by_postal


def state_homeland_polys(postal: str, feat: dict[str, Any]) -> list[Any]:
    polys = list(gm.iter_polygons(feat.get("geometry")))
    if postal == "HI":
        # Restrict framing centroid to main 8 Hawaiian islands (excludes distant NW Hawaiian atolls)
        filtered = gm.filter_polygons_by_bbox(feat.get("geometry"), (-161.0, 18.5, -154.5, 22.5))
        return filtered or polys
    if postal == "AK":
        # Mainland Alaska + Kodiak/SE (exclude far western Aleutians crossing +180°)
        filtered = gm.filter_polygons_by_bbox(feat.get("geometry"), (-172.0, 54.0, -129.0, 72.0))
        return filtered or polys
    return polys


def render_state_map(
    postal: str,
    slug: str,
    name: str,
    region: str,
    cap_name: str,
    cap_lon: float,
    cap_lat: float,
    us_states: dict[str, dict[str, Any]],
    data: dict[str, Any],
) -> pathlib.Path:
    target_feat = us_states.get(postal)
    if not target_feat:
        raise ValueError(f"Missing Natural Earth admin-1 feature for {postal} ({name})")

    probe_polys = state_homeland_polys(postal, target_feat)
    clon, clat, r_km = gm.spherical_centroid_and_radius(probe_polys, (cap_lon, cap_lat))

    if slug in STATE_FRAME_OVERRIDES:
        lon0, lat0, view_radius_km = STATE_FRAME_OVERRIDES[slug]
    else:
        lon0, lat0 = clon, clat
        view_radius_km = max(480.0, min(2200.0, r_km * 3.15))

    ang_rad = view_radius_km / EARTH_RADIUS_KM
    half_x_unit = 2.0 * math.sin(ang_rad / 2.0)
    scale_px = (W / 2.0) / half_x_unit
    cx, cy = W / 2.0, H / 2.0

    land_paths: list[str] = []
    region_paths: list[str] = []
    target_paths: list[str] = []
    highlight_polys: list[Any] = []
    neighbor_candidates: list[tuple[float, str, float, float]] = []
    max_target_span = 0.0

    # Background non-U.S. countries (Canada, Mexico, Russia, Caribbean, etc.)
    for feat in data["countries_50m"]["features"]:
        iso = gm.feature_iso(feat.get("properties", {}))
        if iso == "USA":
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.55)
            if not d:
                continue
            parts = [d]
            for hole in poly[1:]:
                hd, _ = gm.ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=0.55)
                if hd:
                    parts.append(hd)
            land_paths.append(" ".join(parts))

    # U.S. states (neighbors in teal, target in terracotta)
    for st_postal, feat in us_states.items():
        is_target = st_postal == postal
        polys = list(gm.iter_polygons(feat.get("geometry")))
        tol = 0.42 if is_target else 0.55
        bucket = target_paths if is_target else region_paths
        max_span_n = 0.0

        for poly in polys:
            if is_target:
                highlight_polys.append(poly)
            d, span = gm.ring_to_path_data(
                poly[0], lon0, lat0, scale_px, cx, cy, tol=tol, keep_tiny=is_target
            )
            if not d:
                continue
            if is_target:
                max_target_span = max(max_target_span, span)
            else:
                max_span_n = max(max_span_n, span)
            parts = [d]
            for hole in poly[1:]:
                hd, _ = gm.ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=tol)
                if hd:
                    parts.append(hd)
            bucket.append(" ".join(parts))

        if not is_target and max_span_n > 22.0:
            lp = gm.largest_poly(state_homeland_polys(st_postal, feat))
            n_lon, n_lat, _ = gm.spherical_centroid_and_radius(lp)
            xu, yu, cos_c = gm.laea_project(n_lon, n_lat, lon0, lat0)
            if cos_c > 0.15:
                px, py = cx + xu * scale_px, cy - yu * scale_px
                if 34 < px < W - 34 and 26 < py < H - 28:
                    st_name = str(feat.get("properties", {}).get("name") or st_postal)
                    neighbor_candidates.append((max_span_n, st_name, px, py))

    grat_step = 2 if view_radius_km <= 650 else (5 if view_radius_km <= 1500 else 10)
    grat_paths = gm.build_graticule(lon0, lat0, scale_px, cx, cy, step=grat_step)

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = gm.laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    occupied: list[tuple[float, float, float, float]] = [
        (0.0, H - 128.0, 128.0, H),
        (W - 200.0, H - 52.0, W, H),
    ]

    scale_km = gm.choose_scale_km(scale_px)
    bar_px = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0) * scale_px
    sb_x2, sb_y = W - 24, H - 24
    sb_x1 = sb_x2 - bar_px

    t_lon, t_lat, _ = gm.spherical_centroid_and_radius(probe_polys, (cap_lon, cap_lat))
    tx, ty = proj(t_lon, t_lat)

    clip_main = f"upp-map-clip-state-{slug}"
    clip_globe = f"upp-map-globe-clip-state-{slug}"
    globe_lon, globe_lat = (clon, clat) if postal in ("AK", "HI") else (-96.5, 38.5)
    globe_svg = gm.build_globe_inset(
        data["land_110m"],
        probe_polys,
        globe_lon,
        globe_lat,
        gx=68,
        gy=H - 68,
        gr=48,
        clip_id=clip_globe,
        is_region=False,
    )

    kicker = (
        "U.S. Federal District Context"
        if postal == "DC"
        else f"U.S. State Context · {region}"
    )
    subtitle = f"Capital: {cap_name} · {region}" if postal != "DC" else "Federal Capital · Mid-Atlantic"

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-label="Locator map of {html.escape(name)}" '
        f'class="upp-map-svg" '
        f'data-kicker="{html.escape(kicker)}" '
        f'data-title="{html.escape(name)}" '
        f'data-subtitle="{html.escape(subtitle)}" '
        f'data-region="{html.escape(region)}" '
        f'data-projection="Lambert Azimuthal Equal-Area">',
        "  <style>",
        gm.SVG_STYLES,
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

    # Locator ring for tiny jurisdictions (DC, small states)
    if max_target_span < 28.0 and 12 < tx < W - 12 and 12 < ty < H - 12:
        lines.append(f'    <circle cx="{gm.fmt(tx)}" cy="{gm.fmt(ty)}" r="13" class="upp-map-locator-ring" />')
        occupied.append((tx - 15, ty - 15, tx + 15, ty + 15))

    # Target state uppercase label
    label_text = name.upper()
    t_cands = (
        [(0, 22, "middle"), (0, 4, "middle"), (0, -20, "middle"), (18, 5, "start"), (-18, 5, "end")]
        if max_target_span >= 85
        else [(18, 5, "start"), (-18, 5, "end"), (0, -18, "middle"), (0, 22, "middle")]
    )
    t_pos = gm.try_place_label(label_text, tx, ty, 13.0, occupied, t_cands, tracking=0.08)
    if t_pos:
        lx, ly, anch = t_pos
        lines.append(
            f'    <text x="{gm.fmt(lx)}" y="{gm.fmt(ly)}" text-anchor="{anch}" '
            f'class="upp-map-label-target">{html.escape(label_text)}</text>'
        )

    # Capital dot + label
    kx, ky = proj(cap_lon, cap_lat)
    if 14 < kx < W - 14 and 14 < ky < H - 14 and max_target_span >= 28.0:
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="4.3" class="upp-map-cap-ring" />')
        lines.append(f'    <circle cx="{gm.fmt(kx)}" cy="{gm.fmt(ky)}" r="2.8" class="upp-map-cap-dot" />')
        if postal != "DC":
            c_pos = gm.try_place_label(
                cap_name,
                kx,
                ky,
                10.5,
                occupied,
                [(9, 4, "start"), (-9, 4, "end"), (9, -8, "start"), (-9, -8, "end"), (0, 16, "middle"), (0, -10, "middle")],
            )
            if c_pos:
                clx, cly, canch = c_pos
                lines.append(
                    f'    <text x="{gm.fmt(clx)}" y="{gm.fmt(cly)}" text-anchor="{canch}" '
                    f'class="upp-map-label-capital">{html.escape(cap_name)}</text>'
                )

    # Neighboring state labels (up to 6)
    neighbor_candidates.sort(key=lambda item: item[0], reverse=True)
    placed = 0
    seen = {name.lower()}
    for _, nm, px, py in neighbor_candidates:
        if placed >= 6 or nm.lower() in seen:
            continue
        pos = gm.try_place_label(
            nm, px, py, 10.0, occupied, [(0, 4, "middle"), (0, -8, "middle"), (10, 4, "start"), (-10, 4, "end")]
        )
        if pos:
            lx, ly, anch = pos
            lines.append(
                f'    <text x="{gm.fmt(lx)}" y="{gm.fmt(ly)}" text-anchor="{anch}" '
                f'class="upp-map-label-neighbor">{html.escape(nm)}</text>'
            )
            seen.add(nm.lower())
            placed += 1

    lines.extend([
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


def render_territory_map(
    postal: str,
    slug: str,
    name: str,
    iso: str,
    region: str,
    cap_name: str,
    cap_lon: float,
    cap_lat: float,
    frame: tuple[float, float, float],
    data: dict[str, Any],
) -> pathlib.Path:
    idx_10m = gm.build_feature_index(data["countries_10m"])
    lon0, lat0, view_radius_km = frame
    gm.FRAME_OVERRIDES[slug] = frame
    out = gm.render_laea_map(
        slug=slug,
        title=name,
        kicker=f"U.S. Territory Context · {region}",
        subtitle=f"Capital: {cap_name} · {region}",
        region_name=region,
        target_isos=[iso],
        region_isos=TERRITORY_REGION_PEERS.get(iso, []),
        ne_data=data,
        idx_50m=gm.build_feature_index(data["countries_50m"]),
        idx_10m=idx_10m,
        idx_sub10={},
        capitals={iso: (cap_name, cap_lon, cap_lat)},
        is_region=False,
    )
    # Move generated file into static/maps/states/
    dest = OUT_DIR / f"{slug}.svg"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dest.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
    if out.resolve() != dest.resolve() and out.exists():
        out.unlink()
    return dest


def render_usa_overview(us_states: dict[str, dict[str, Any]], data: dict[str, Any]) -> pathlib.Path:
    """Render clean contiguous-48 USA overview + Alaska, Hawaii, and Puerto Rico inset boxes."""
    lon0, lat0, view_radius_km = -96.5, 38.0, 2900.0
    ang_rad = view_radius_km / EARTH_RADIUS_KM
    scale_px = (W / 2.0) / (2.0 * math.sin(ang_rad / 2.0))
    cx, cy = W / 2.0 + 18, H / 2.0 - 16

    land_paths: list[str] = []
    for feat in data["countries_50m"]["features"]:
        iso = gm.feature_iso(feat.get("properties", {}))
        if iso in ("USA", "ATA"):
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.6)
            if d:
                land_paths.append(d)

    conus_paths: list[str] = []
    state_labels: list[tuple[str, float, float]] = []
    for st_postal, feat in us_states.items():
        if st_postal in ("AK", "HI"):
            continue
        for poly in gm.iter_polygons(feat.get("geometry")):
            d, _ = gm.ring_to_path_data(poly[0], lon0, lat0, scale_px, cx, cy, tol=0.45, keep_tiny=True)
            if d:
                conus_paths.append(d)
        lp = gm.largest_poly(state_homeland_polys(st_postal, feat))
        slon, slat, _ = gm.spherical_centroid_and_radius(lp)
        xu, yu, cos_c = gm.laea_project(slon, slat, lon0, lat0)
        if cos_c > 0.2:
            px, py = cx + xu * scale_px, cy - yu * scale_px
            if 20 < px < W - 20 and 20 < py < H - 20:
                if st_postal not in OVERVIEW_ABBR:
                    state_labels.append((st_postal, px, py))

    grat_paths = gm.build_graticule(lon0, lat0, scale_px, cx, cy, step=10)

    def render_inset_box(
        x0: float, y0: float, bw: float, bh: float, label: str, polys: list[Any], ilon0: float, ilat0: float, irad: float, clip_name: str
    ) -> str:
        isc = (bw / 2.0) / (2.0 * math.sin((irad / EARTH_RADIUS_KM) / 2.0))
        icx, icy = x0 + bw / 2.0, y0 + bh / 2.0 - 4
        ds = []
        for poly in polys:
            d, span = gm.ring_to_path_data(poly[0], ilon0, ilat0, isc, icx, icy, tol=0.4, keep_tiny=True)
            if d:
                ds.append(d)
        return "\n".join([
            f'    <g clip-path="url(#{clip_name})">',
            f'      <rect x="{gm.fmt(x0)}" y="{gm.fmt(y0)}" width="{gm.fmt(bw)}" height="{gm.fmt(bh)}" rx="3" class="upp-map-ocean" />',
            f'      <path d="{" ".join(ds)}" class="upp-map-region-focus" />' if ds else "",
            f'      <text x="{gm.fmt(x0 + bw / 2)}" y="{gm.fmt(y0 + bh - 6)}" text-anchor="middle" class="upp-map-scale-text">{html.escape(label)}</text>',
            "    </g>",
            f'    <rect x="{gm.fmt(x0)}" y="{gm.fmt(y0)}" width="{gm.fmt(bw)}" height="{gm.fmt(bh)}" rx="3" class="upp-map-frame" />',
        ])

    ak_polys = state_homeland_polys("AK", us_states["AK"])
    hi_polys = state_homeland_polys("HI", us_states["HI"])
    idx_10m = gm.build_feature_index(data["countries_10m"])
    pr_polys = gm.get_polys_for_isos(["PRI"], idx_10m, idx_10m)

    ak_svg = render_inset_box(16, H - 102, 128, 86, "Alaska", ak_polys, -152.0, 64.0, 1750.0, "upp-usa-inset-ak")
    hi_svg = render_inset_box(152, H - 86, 102, 70, "Hawaii", hi_polys, -157.5, 20.6, 520.0, "upp-usa-inset-hi")
    pr_svg = render_inset_box(262, H - 72, 86, 56, "Puerto Rico", pr_polys, -66.5, 18.2, 185.0, "upp-usa-inset-pr")

    clip_main = "upp-map-clip-usa-overview"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="Overview map of all 50 U.S. states, D.C., and territories" '
        f'class="upp-map-svg" '
        f'data-kicker="National Overview · 56 Jurisdictions" '
        f'data-title="United States: States, D.C. &amp; Territories" '
        f'data-subtitle="50 states, District of Columbia, Puerto Rico, Guam, USVI, CNMI &amp; American Samoa" '
        f'data-region="United States" '
        f'data-projection="Lambert Azimuthal Equal-Area">',
        "  <style>",
        gm.SVG_STYLES,
        "    .upp-map-state-abbr { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 8.5px; font-weight: 700; fill: #f4f7f8; opacity: 0.92; pointer-events: none; }",
        "  </style>",
        "  <defs>",
        f'    <clipPath id="{clip_main}"><rect x="0" y="0" width="{W}" height="{H}" rx="4" /></clipPath>',
        f'    <clipPath id="upp-usa-inset-ak"><rect x="16" y="{H - 102}" width="128" height="86" rx="3" /></clipPath>',
        f'    <clipPath id="upp-usa-inset-hi"><rect x="152" y="{H - 86}" width="102" height="70" rx="3" /></clipPath>',
        f'    <clipPath id="upp-usa-inset-pr"><rect x="262" y="{H - 72}" width="86" height="56" rx="3" /></clipPath>',
        "  </defs>",
        f'  <g clip-path="url(#{clip_main})">',
        f'    <rect x="0" y="0" width="{W}" height="{H}" class="upp-map-ocean" />',
    ]
    for gd in grat_paths:
        lines.append(f'    <path d="{gd}" class="upp-map-graticule" />')
    if land_paths:
        lines.append(f'    <path d="{" ".join(land_paths)}" class="upp-map-land" />')
    if conus_paths:
        lines.append(f'    <path d="{" ".join(conus_paths)}" class="upp-map-region-focus" />')
    for abbr, px, py in state_labels:
        lines.append(
            f'    <text x="{gm.fmt(px)}" y="{gm.fmt(py + 3)}" text-anchor="middle" class="upp-map-state-abbr">{abbr}</text>'
        )
    lines.extend([
        ak_svg,
        hi_svg,
        pr_svg,
        f'    <text x="{W - 18}" y="{H - 18}" text-anchor="end" class="upp-map-scale-text" opacity="0.8">Also covered: Guam · USVI · CNMI · American Samoa</text>',
        "  </g>",
        f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
        "</svg>",
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "usa-overview.svg"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate all 57 U.S. state/territory SVG maps.")
    parser.add_argument("--only", help="Comma-separated slugs to generate.")
    args = parser.parse_args()
    only = set(s.strip() for s in args.only.split(",")) if args.only else None

    data = load_data()
    us_states = get_us_states(data["states_10m"])
    generated = []

    if not only or "usa-overview" in only:
        out = render_usa_overview(us_states, data)
        generated.append(("usa-overview", out.stat().st_size))

    for postal, slug, name, region, cap_name, cap_lon, cap_lat in JURISDICTIONS:
        if only and slug not in only:
            continue
        out = render_state_map(postal, slug, name, region, cap_name, cap_lon, cap_lat, us_states, data)
        generated.append((slug, out.stat().st_size))

    for postal, slug, name, iso, region, cap_name, cap_lon, cap_lat, frame in TERRITORIES:
        if only and slug not in only:
            continue
        out = render_territory_map(postal, slug, name, iso, region, cap_name, cap_lat=cap_lat, cap_lon=cap_lon, frame=frame, data=data)
        generated.append((slug, out.stat().st_size))

    sizes_kb = [s / 1024.0 for _, s in generated]
    print(
        f"Generated {len(generated)} state/territory SVGs | "
        f"min={min(sizes_kb):.1f} KB | avg={sum(sizes_kb)/len(sizes_kb):.1f} KB | "
        f"max={max(sizes_kb):.1f} KB | total={sum(sizes_kb)/1024:.2f} MB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
