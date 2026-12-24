"""Generate editorial static SVG locator maps for UPP Foreign Policy pages.

Uses public-domain Natural Earth vector GeoJSONs cached in the scratch directory
(outside git) and projects geometry with pure-Python Lambert Azimuthal Equal-Area
(LAEA) + shapely simplification to eliminate antimeridian artifacts and keep SVGs
crisp and lightweight.

Pilot usage:
    python scripts/generate_fp_maps.py --only new-zealand
"""

from __future__ import annotations

import argparse
import html
import json
import math
import pathlib
import sys
import urllib.request
from typing import Any

from shapely.geometry import LineString, Polygon

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "static" / "maps" / "countries"
CACHE_DIR = pathlib.Path(
    r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch\natural-earth"
)

NE_BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
NE_FILES = {
    "countries_50m": "ne_50m_admin_0_countries.geojson",
    "land_110m": "ne_110m_land.geojson",
}

W = 760
H = 410
EARTH_RADIUS_KM = 6371.0

# Curated map specs keyed by output slug (extensible to all 208 country & region pages)
MAP_SPECS: dict[str, dict[str, Any]] = {
    "new-zealand": {
        "kicker": "Geographic Context · Oceania",
        "title": "New Zealand",
        "subtitle": "Capital: Wellington · South Pacific / Tasman Sea",
        "region": "Oceania",
        "target_isos": ["NZL"],
        "region_isos": [
            "AUS",
            "FJI",
            "NCL",
            "VUT",
            "TON",
            "WSM",
            "SLB",
            "PNG",
            "COK",
            "NIU",
            "PYF",
            "WLF",
            "ASM",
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
    },
}


def ensure_ne_data() -> dict[str, dict[str, Any]]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    data: dict[str, dict[str, Any]] = {}
    for key, filename in NE_FILES.items():
        path = CACHE_DIR / filename
        if not path.exists():
            url = NE_BASE + filename
            print(f"Downloading {url} -> {path}")
            req = urllib.request.Request(url, headers={"User-Agent": "UPP-MapGen/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                path.write_bytes(resp.read())
        data[key] = json.loads(path.read_text(encoding="utf-8"))
    return data


def laea_project(
    lon: float, lat: float, lon0: float, lat0: float
) -> tuple[float, float, float]:
    """Project (lon, lat) deg onto unit-sphere LAEA centered at (lon0, lat0).

    Returns (x, y, cos_c). Note y is north-up (+y = north).
    """
    lam = math.radians(lon)
    phi = math.radians(lat)
    lam0 = math.radians(lon0)
    phi0 = math.radians(lat0)

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    sin_phi0 = math.sin(phi0)
    cos_phi0 = math.cos(phi0)
    dlam = lam - lam0
    cos_dlam = math.cos(dlam)
    sin_dlam = math.sin(dlam)

    cos_c = sin_phi0 * sin_phi + cos_phi0 * cos_phi * cos_dlam
    denom = max(1e-9, 1.0 + cos_c)
    k = math.sqrt(2.0 / denom)
    x = k * cos_phi * sin_dlam
    y = k * (cos_phi0 * sin_phi - sin_phi0 * cos_phi * cos_dlam)
    return x, y, cos_c


def ortho_project(
    lon: float, lat: float, lon0: float, lat0: float
) -> tuple[float, float, float]:
    """Orthographic projection onto unit circle centered at (lon0, lat0).

    Returns (x, y, cos_c) where visible hemisphere has cos_c >= 0.
    """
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


def iter_polygons(geom: dict[str, Any]):
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon":
        yield coords
    elif gtype == "MultiPolygon":
        for poly in coords:
            yield poly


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
) -> str:
    pts: list[tuple[float, float]] = []
    for coord in ring:
        x_u, y_u, cos_c = laea_project(coord[0], coord[1], lon0, lat0)
        if cos_c < min_cos_c:
            return ""
        px = cx + x_u * scale_px
        py = cy - y_u * scale_px
        pts.append((px, py))

    if len(pts) < 4:
        return ""

    # Safety guard against wrap-around streaks
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        if math.hypot(dx, dy) > W * 0.4:
            return ""

    # Quick viewport cull
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    margin = 40.0
    if max(xs) < -margin or min(xs) > W + margin or max(ys) < -margin or min(ys) > H + margin:
        return ""

    span = max(max(xs) - min(xs), max(ys) - min(ys))
    if not keep_tiny and span < 0.8:
        return ""

    try:
        poly = Polygon(pts)
        if poly.is_valid and tol > 0 and span > 3.0:
            simp = poly.simplify(tol, preserve_topology=True)
            if not simp.is_empty and simp.geom_type == "Polygon":
                pts = list(simp.exterior.coords)
    except Exception:
        pass

    if len(pts) < 4:
        return ""

    parts = [f"M{fmt(pts[0][0])},{fmt(pts[0][1])}"]
    for px, py in pts[1:]:
        parts.append(f"L{fmt(px)},{fmt(py)}")
    parts.append("Z")
    return "".join(parts)


def feature_iso(props: dict[str, Any]) -> str:
    for field in ("ISO_A3_EH", "ADM0_A3", "ISO_A3", "SOV_A3"):
        val = props.get(field)
        if val and val != "-99":
            return str(val)
    return ""


def build_graticule(
    lon0: float, lat0: float, scale_px: float, cx: float, cy: float, step: int = 10
) -> list[str]:
    paths: list[str] = []

    def project_curve(coords: list[tuple[float, float]]):
        seg: list[tuple[float, float]] = []
        for lon, lat in coords:
            x_u, y_u, cos_c = laea_project(lon, lat, lon0, lat0)
            if cos_c < 0.1:
                if len(seg) >= 2:
                    paths.append(curve_d(seg))
                seg = []
                continue
            px = cx + x_u * scale_px
            py = cy - y_u * scale_px
            if seg and math.hypot(px - seg[-1][0], py - seg[-1][1]) > W * 0.35:
                if len(seg) >= 2:
                    paths.append(curve_d(seg))
                seg = [(px, py)]
            else:
                seg.append((px, py))
        if len(seg) >= 2:
            paths.append(curve_d(seg))

    def curve_d(pts: list[tuple[float, float]]) -> str:
        ls = LineString(pts).simplify(0.8, preserve_topology=False)
        coords = list(ls.coords)
        return "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in coords)

    for lat in range(-80, 81, step):
        project_curve([(lon, lat) for lon in range(-180, 181, 2)])
    for lon in range(-180, 180, step):
        project_curve([(lon, lat) for lat in range(-80, 81, 2)])
    return paths


def build_globe_inset(
    land_fc: dict[str, Any],
    target_features: list[dict[str, Any]],
    lon0: float,
    lat0: float,
    gx: float,
    gy: float,
    gr: float,
    clip_id: str,
) -> str:
    def proj_ring_ortho(ring: list[list[float]], tol: float = 0.5) -> str:
        # Clamp back-hemisphere vertices cleanly to the limb for filled silhouettes
        pts: list[tuple[float, float]] = []
        any_front = False
        for lon, lat in ring:
            xu, yu, cos_c = ortho_project(lon, lat, lon0, lat0)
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

    # Subtle graticule lines on the mini globe
    grat_paths: list[str] = []
    for lat in (-60, -30, 0, 30, 60):
        seg: list[tuple[float, float]] = []
        for lon in range(-180, 181, 5):
            xu, yu, cos_c = ortho_project(lon, lat, lon0, lat0)
            if cos_c >= 0.02:
                seg.append((gx + xu * gr, gy - yu * gr))
            else:
                if len(seg) >= 2:
                    grat_paths.append(
                        "M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in seg)
                    )
                seg = []
        if len(seg) >= 2:
            grat_paths.append("M" + "L".join(f"{fmt(x)},{fmt(y)}" for x, y in seg))

    land_d: list[str] = []
    for feat in land_fc["features"]:
        for poly in iter_polygons(feat["geometry"]):
            d = proj_ring_ortho(poly[0], tol=0.65)
            if d:
                land_d.append(d)

    target_d: list[str] = []
    for feat in target_features:
        for poly in iter_polygons(feat["geometry"]):
            d = proj_ring_ortho(poly[0], tol=0.25)
            if d:
                target_d.append(d)

    # Compute center of highlight dot on globe
    tx, ty, _ = ortho_project(lon0, lat0, lon0, lat0)
    # Better: use target centroid if available
    tlons, tlats = [], []
    for feat in target_features:
        for poly in iter_polygons(feat["geometry"]):
            for c in poly[0]:
                tlons.append(c[0])
                tlats.append(c[1])
    if tlons:
        # Handle dateline averaging safely via unit vectors
        vx = sum(math.cos(math.radians(la)) * math.cos(math.radians(lo)) for lo, la in zip(tlons, tlats))
        vy = sum(math.cos(math.radians(la)) * math.sin(math.radians(lo)) for lo, la in zip(tlons, tlats))
        vz = sum(math.sin(math.radians(la)) for la in tlats)
        clon = math.degrees(math.atan2(vy, vx))
        clat = math.degrees(math.atan2(vz, math.hypot(vx, vy)))
        tx, ty, _ = ortho_project(clon, clat, lon0, lat0)
    hx = gx + tx * gr
    hy = gy - ty * gr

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
        out.append(f'  <path d="{" ".join(target_d)}" class="upp-map-globe-target" />')
    out.append(
        f'  <circle cx="{fmt(hx)}" cy="{fmt(hy)}" r="8.5" class="upp-map-globe-halo" />'
    )
    out.append(
        f'  <circle cx="{fmt(gx)}" cy="{fmt(gy)}" r="{fmt(gr)}" class="upp-map-globe-rim" />'
    )
    out.append("</g>")
    return "\n".join(out)


def generate_map(slug: str, spec: dict[str, Any], ne_data: dict[str, dict[str, Any]]) -> pathlib.Path:
    lon0, lat0 = spec["center"]
    view_radius_km = spec["view_radius_km"]
    # Half-width of viewport in unit-sphere LAEA coordinates
    ang_rad = view_radius_km / EARTH_RADIUS_KM
    half_x_unit = 2.0 * math.sin(ang_rad / 2.0)
    scale_px = (W / 2.0) / half_x_unit
    cx = W / 2.0
    cy = H / 2.0

    countries_fc = ne_data["countries_50m"]
    land_fc = ne_data["land_110m"]

    target_set = set(spec["target_isos"])
    region_set = set(spec["region_isos"])

    land_paths: list[str] = []
    region_paths: list[str] = []
    target_paths: list[str] = []
    target_features: list[dict[str, Any]] = []

    for feat in countries_fc["features"]:
        iso = feature_iso(feat["properties"])
        is_target = iso in target_set
        is_region = iso in region_set
        if is_target:
            target_features.append(feat)
        tol = 0.35 if is_target else 0.55
        bucket = target_paths if is_target else (region_paths if is_region else land_paths)
        for poly in iter_polygons(feat["geometry"]):
            outer_d = ring_to_path_data(
                poly[0], lon0, lat0, scale_px, cx, cy, tol=tol, keep_tiny=is_target
            )
            if not outer_d:
                continue
            d_parts = [outer_d]
            for hole in poly[1:]:
                hd = ring_to_path_data(hole, lon0, lat0, scale_px, cx, cy, tol=tol)
                if hd:
                    d_parts.append(hd)
            bucket.append(" ".join(d_parts))

    grat_paths = build_graticule(lon0, lat0, scale_px, cx, cy, step=10)

    def proj(lon: float, lat: float) -> tuple[float, float]:
        xu, yu, _ = laea_project(lon, lat, lon0, lat0)
        return cx + xu * scale_px, cy - yu * scale_px

    # Scale bar in bottom-right
    scale_km = spec.get("scale_km", 1000)
    bar_unit = 2.0 * math.sin((scale_km / EARTH_RADIUS_KM) / 2.0)
    bar_px = bar_unit * scale_px
    sb_x2 = W - 24
    sb_x1 = sb_x2 - bar_px
    sb_y = H - 24

    clip_main = f"upp-map-clip-{slug}"
    clip_globe = f"upp-map-globe-clip-{slug}"
    globe_svg = build_globe_inset(
        land_fc, target_features, lon0, lat0, gx=68, gy=H - 68, gr=48, clip_id=clip_globe
    )

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-label="Locator map of {html.escape(spec["title"])}" '
        f'class="upp-map-svg" '
        f'data-kicker="{html.escape(spec["kicker"])}" '
        f'data-title="{html.escape(spec["title"])}" '
        f'data-subtitle="{html.escape(spec["subtitle"])}" '
        f'data-region="{html.escape(spec["region"])}" '
        f'data-projection="Lambert Azimuthal Equal-Area">',
        "  <style>",
        "    .upp-map-ocean { fill: #e9f0f3; }",
        "    .upp-map-graticule { fill: none; stroke: rgba(16, 43, 58, 0.09); stroke-width: 0.8; }",
        "    .upp-map-land { fill: #e5e1d6; stroke: #c5bfb0; stroke-width: 0.7; fill-rule: evenodd; stroke-linejoin: round; }",
        "    .upp-map-region { fill: #cce0e4; stroke: #8fb1b9; stroke-width: 0.8; fill-rule: evenodd; stroke-linejoin: round; }",
        "    .upp-map-target { fill: #b84a39; stroke: #7f2c20; stroke-width: 1.05; fill-rule: evenodd; stroke-linejoin: round; }",
        "    .upp-map-cap-ring { fill: #ffffff; }",
        "    .upp-map-cap-dot { fill: #102b3a; }",
        "    .upp-map-label-target { font-family: Georgia, 'Times New Roman', serif; font-size: 13.5px; font-weight: 700; letter-spacing: 0.09em; fill: #6e2318; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.5px; stroke-linejoin: round; }",
        "    .upp-map-label-capital { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 11px; font-weight: 650; fill: #102b3a; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3.2px; stroke-linejoin: round; }",
        "    .upp-map-label-neighbor { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 10.5px; font-weight: 500; fill: #3b5360; paint-order: stroke; stroke: #e9f0f3; stroke-width: 3px; stroke-linejoin: round; }",
        "    .upp-map-label-water { font-family: Georgia, 'Times New Roman', serif; font-size: 10px; font-style: italic; letter-spacing: 0.16em; fill: #5e7e8a; opacity: 0.85; }",
        "    .upp-map-leader { stroke: #102b3a; stroke-width: 0.85; opacity: 0.7; }",
        "    .upp-map-frame { fill: none; stroke: rgba(16, 43, 58, 0.22); stroke-width: 1; }",
        "    .upp-map-globe-backdrop { fill: rgba(255, 255, 255, 0.78); }",
        "    .upp-map-globe-ocean { fill: #dce7ec; }",
        "    .upp-map-globe-graticule { fill: none; stroke: rgba(16, 43, 58, 0.11); stroke-width: 0.6; }",
        "    .upp-map-globe-land { fill: #d5cfc1; stroke: #b4ad9d; stroke-width: 0.45; }",
        "    .upp-map-globe-target { fill: #b84a39; stroke: #7f2c20; stroke-width: 0.6; }",
        "    .upp-map-globe-halo { fill: rgba(184, 74, 57, 0.18); stroke: #b84a39; stroke-width: 0.9; }",
        "    .upp-map-globe-rim { fill: none; stroke: rgba(16, 43, 58, 0.42); stroke-width: 1.1; }",
        "    .upp-map-scale-bg { fill: rgba(233, 240, 243, 0.78); rx: 3; }",
        "    .upp-map-scale-line { fill: none; stroke: #102b3a; stroke-width: 1.3; stroke-linecap: square; }",
        "    .upp-map-scale-text { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 9.5px; font-weight: 600; fill: #102b3a; letter-spacing: 0.03em; }",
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

    # Water labels
    for wl in spec.get("water_labels", []):
        wx, wy = proj(wl["lon"], wl["lat"])
        if 20 < wx < W - 20 and 20 < wy < H - 20:
            lines.append(
                f'    <text x="{fmt(wx)}" y="{fmt(wy)}" text-anchor="middle" '
                f'class="upp-map-label-water">{html.escape(wl["text"])}</text>'
            )

    # Neighbor labels
    for nl in spec.get("neighbor_labels", []):
        nx, ny = proj(nl["lon"], nl["lat"])
        nx += nl.get("dx", 0)
        ny += nl.get("dy", 0)
        if 18 < nx < W - 18 and 18 < ny < H - 18:
            anchor = nl.get("anchor", "middle")
            lines.append(
                f'    <text x="{fmt(nx)}" y="{fmt(ny)}" text-anchor="{anchor}" '
                f'class="upp-map-label-neighbor">{html.escape(nl["text"])}</text>'
            )

    # Target country label
    tl = spec.get("target_label")
    if tl:
        tx, ty = proj(tl["lon"], tl["lat"])
        tx += tl.get("dx", 0)
        ty += tl.get("dy", 0)
        lines.append(
            f'    <text x="{fmt(tx)}" y="{fmt(ty)}" text-anchor="{tl.get("anchor", "middle")}" '
            f'class="upp-map-label-target">{html.escape(tl["text"])}</text>'
        )

    # Capital dot + label
    cap = spec.get("capital")
    if cap:
        kx, ky = proj(cap["lon"], cap["lat"])
        lx = kx + cap.get("dx", 10)
        ly = ky + cap.get("dy", 4)
        lines.append(
            f'    <line x1="{fmt(kx)}" y1="{fmt(ky)}" x2="{fmt(lx - 2)}" y2="{fmt(ly - 3)}" class="upp-map-leader" />'
        )
        lines.append(
            f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="4.6" class="upp-map-cap-ring" />'
        )
        lines.append(
            f'    <circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="3.0" class="upp-map-cap-dot" />'
        )
        lines.append(
            f'    <text x="{fmt(lx)}" y="{fmt(ly)}" text-anchor="{cap.get("anchor", "start")}" '
            f'class="upp-map-label-capital">{html.escape(cap["name"])}</text>'
        )

    # Mini globe inset
    lines.append("    " + globe_svg.replace("\n", "\n    "))

    # Scale bar
    sb_mid = (sb_x1 + sb_x2) / 2.0
    sb_bg_x = sb_x1 - 10
    sb_bg_w = bar_px + 20
    lines.extend(
        [
            '    <g class="upp-map-scale">',
            f'      <rect x="{fmt(sb_bg_x)}" y="{fmt(sb_y - 19)}" width="{fmt(sb_bg_w)}" height="28" rx="3" class="upp-map-scale-bg" />',
            f'      <path d="M{fmt(sb_x1)},{fmt(sb_y - 4)}V{fmt(sb_y)}H{fmt(sb_x2)}V{fmt(sb_y - 4)}" class="upp-map-scale-line" />',
            f'      <line x1="{fmt(sb_mid)}" y1="{fmt(sb_y - 3)}" x2="{fmt(sb_mid)}" y2="{fmt(sb_y)}" class="upp-map-scale-line" />',
            f'      <text x="{fmt(sb_x1)}" y="{fmt(sb_y - 7)}" text-anchor="start" class="upp-map-scale-text">0</text>',
            f'      <text x="{fmt(sb_mid)}" y="{fmt(sb_y - 7)}" text-anchor="middle" class="upp-map-scale-text">{scale_km // 2:,}</text>',
            f'      <text x="{fmt(sb_x2)}" y="{fmt(sb_y - 7)}" text-anchor="end" class="upp-map-scale-text">{scale_km:,} km</text>',
            "    </g>",
            "  </g>",
            f'  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="4" class="upp-map-frame" />',
            "</svg>",
        ]
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{slug}.svg"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate UPP editorial locator maps.")
    parser.add_argument("--only", help="Generate a single map slug (e.g. new-zealand).")
    args = parser.parse_args()

    ne_data = ensure_ne_data()

    targets = [args.only] if args.only else list(MAP_SPECS.keys())
    for slug in targets:
        if slug not in MAP_SPECS:
            print(f"Unknown map slug: {slug}", file=sys.stderr)
            return 1
        out_path = generate_map(slug, MAP_SPECS[slug], ne_data)
        size_kb = out_path.stat().st_size / 1024.0
        print(f"Generated {out_path} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
