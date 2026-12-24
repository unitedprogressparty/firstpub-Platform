"""Discover 57 unique Wikimedia Commons real photographs for U.S. State/Territory spreads.

Strictly enforces:
  - ZERO duplicates against all existing spread_source_url values across docs/**/*.md
    and assets/highres/**/manifest.json
  - Real JPEG photography only (no maps, flags, logos, diagrams, SVGs, plaques, signs, B&W)
  - Skylines & civic architecture strictly <= 10 of 57 (<= 17.5%)
"""

from __future__ import annotations

import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "states"
SELECTIONS_PATH = HIGHRES_DIR / "selections.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# (slug, display_name, category, required_keywords_any, [search queries])
STATE_QUERIES: list[tuple[str, str, str, list[str], list[str]]] = [
    ("usa-overview", "United States Overview", "nature", ["yosemite", "grand canyon"], ["Yosemite Valley", "Grand Canyon South Rim"]),
    ("alabama", "Alabama", "science", ["saturn", "huntsville", "little river", "alabama"], ["Saturn V Huntsville", "Little River Canyon Alabama", "Cheaha State Park"]),
    ("alaska", "Alaska", "nature", ["denali", "mendenhall", "alaska"], ["Denali Wonder Lake", "Mendenhall Glacier"]),
    ("arizona", "Arizona", "nature", ["grand canyon", "horseshoe", "saguaro", "sedona", "arizona"], ["Horseshoe Bend Arizona", "Saguaro National Park", "Grand Canyon sunrise"]),
    ("arkansas", "Arkansas", "nature", ["buffalo", "hawksbill", "petit jean", "arkansas", "ozark"], ["Hawksbill Crag Arkansas", "Buffalo National River"]),
    ("california", "California", "nature", ["big sur", "bixby", "redwood", "california"], ["Big Sur coast California", "Bixby Creek Bridge"]),
    ("colorado", "Colorado", "nature", ["maroon bells", "rocky mountain", "colorado", "aspen"], ["Maroon Bells Colorado", "Rocky Mountain National Park lake"]),
    ("connecticut", "Connecticut", "nature", ["connecticut", "kent falls", "gillette", "mystic"], ["Gillette Castle Connecticut", "Kent Falls Connecticut"]),
    ("delaware", "Delaware", "maritime", ["delaware", "lewes", "henlopen", "rehoboth"], ["Harbor of Refuge Lighthouse", "Cape Henlopen Delaware", "Delaware Breakwater"]),
    ("florida", "Florida", "nature", ["everglades", "tortugas", "florida", "cypress"], ["Everglades cypress", "Dry Tortugas Fort Jefferson"]),
    ("georgia", "Georgia", "nature", ["savannah", "forsyth", "tallulah", "okefenokee", "georgia"], ["Forsyth Park Savannah", "Tallulah Gorge Georgia", "Okefenokee"]),
    ("hawaii", "Hawaii", "nature", ["napali", "na pali", "kauai", "haleakala", "kilauea", "maui", "hawaii"], ["Na Pali Coast Kauai", "Haleakala crater Maui", "Waimea Canyon Kauai"]),
    ("idaho", "Idaho", "nature", ["sawtooth", "shoshone", "stanley", "idaho"], ["Sawtooth Mountains Idaho", "Shoshone Falls Idaho"]),
    ("illinois", "Illinois", "skyline_civic", ["chicago", "illinois"], ["Chicago skyline lakefront", "Chicago River architecture"]),
    ("indiana", "Indiana", "nature", ["indiana dunes", "turkey run", "indiana"], ["Indiana Dunes National Park", "Turkey Run State Park Indiana"]),
    ("iowa", "Iowa", "energy", ["iowa", "wind", "turbine", "loess", "pikes peak"], ["wind turbines Iowa", "Loess Hills Iowa", "Maquoketa Caves"]),
    ("kansas", "Kansas", "energy", ["kansas", "flint hills", "tallgrass", "turbine", "wind"], ["Flint Hills Kansas", "Tallgrass Prairie Kansas", "wind farm Kansas"]),
    ("kentucky", "Kentucky", "nature", ["red river gorge", "natural bridge", "mammoth cave", "kentucky"], ["Red River Gorge Kentucky", "Cumberland Falls Kentucky"]),
    ("louisiana", "Louisiana", "nature", ["atchafalaya", "bayou", "louisiana", "cypress", "lake martin"], ["Atchafalaya Basin", "Lake Martin Louisiana", "Oak Alley Louisiana"]),
    ("maine", "Maine", "maritime", ["maine", "acadia", "portland head", "bass harbor"], ["Portland Head Light", "Bass Harbor Head Lighthouse"]),
    ("maryland", "Maryland", "maritime", ["maryland", "assateague", "chesapeake", "baltimore"], ["Chesapeake Bay Bridge", "Assateague Island Maryland"]),
    ("massachusetts", "Massachusetts", "skyline_civic", ["boston", "cape cod", "massachusetts"], ["Boston Esplanade", "Cape Cod National Seashore"]),
    ("michigan", "Michigan", "bridge", ["mackinac", "pictured rocks", "michigan"], ["Mackinac Bridge", "Pictured Rocks Michigan"]),
    ("minnesota", "Minnesota", "nature", ["boundary waters", "split rock", "minnesota", "superior"], ["Split Rock Lighthouse", "Boundary Waters Minnesota"]),
    ("mississippi", "Mississippi", "nature", ["mississippi", "natchez", "gulf islands", "biloxi"], ["Biloxi Lighthouse", "Natchez Trace Mississippi", "Gulf Islands Mississippi"]),
    ("missouri", "Missouri", "nature", ["ozark", "alley mill", "ha ha tonka", "missouri"], ["Alley Mill Missouri", "Ha Ha Tonka Missouri", "Elephant Rocks Missouri"]),
    ("montana", "Montana", "nature", ["glacier", "saint mary", "logan pass", "montana"], ["Glacier National Park Montana", "Saint Mary Lake Montana"]),
    ("nebraska", "Nebraska", "nature", ["chimney rock", "scotts bluff", "nebraska", "sandhills"], ["Scotts Bluff Nebraska", "Chimney Rock Nebraska"]),
    ("nevada", "Nevada", "nature", ["valley of fire", "red rock", "tahoe", "nevada"], ["Valley of Fire Nevada", "Red Rock Canyon Nevada"]),
    ("new-hampshire", "New Hampshire", "nature", ["kancamagus", "white mountains", "new hampshire", "franconia", "washington"], ["White Mountains autumn New Hampshire", "Flume Gorge New Hampshire"]),
    ("new-jersey", "New Jersey", "maritime", ["cape may", "new jersey", "delaware water gap", "barnegat"], ["Cape May Lighthouse", "Barnegat Lighthouse", "Delaware Water Gap"]),
    ("new-mexico", "New Mexico", "nature", ["white sands", "very large array", "carlsbad", "new mexico"], ["White Sands National Park", "Very Large Array New Mexico"]),
    ("new-york", "New York", "bridge", ["brooklyn bridge", "letchworth", "adirondack", "niagara", "new york"], ["Brooklyn Bridge sunset", "Letchworth State Park"]),
    ("north-carolina", "North Carolina", "nature", ["hatteras", "blue ridge", "linn cove", "north carolina"], ["Cape Hatteras Lighthouse", "Linn Cove Viaduct"]),
    ("north-dakota", "North Dakota", "nature", ["theodore roosevelt", "north dakota", "badlands", "medora"], ["Theodore Roosevelt National Park", "Painted Canyon North Dakota"]),
    ("ohio", "Ohio", "nature", ["cuyahoga", "brandywine", "hocking hills", "ohio"], ["Brandywine Falls Ohio", "Hocking Hills Ohio", "Cuyahoga Valley"]),
    ("oklahoma", "Oklahoma", "nature", ["wichita mountains", "oklahoma", "turner falls", "broken bow"], ["Wichita Mountains Oklahoma", "Turner Falls Oklahoma", "Gloss Mountain Oklahoma"]),
    ("oregon", "Oregon", "nature", ["crater lake", "haystack rock", "cannon beach", "oregon", "multnomah"], ["Crater Lake Oregon", "Haystack Rock Cannon Beach"]),
    ("pennsylvania", "Pennsylvania", "skyline_civic", ["independence hall", "philadelphia", "ricketts glen", "pennsylvania"], ["Independence Hall Philadelphia", "Ricketts Glen waterfalls"]),
    ("rhode-island", "Rhode Island", "maritime", ["beavertail", "block island", "newport", "rhode island"], ["Beavertail Lighthouse", "Block Island Southeast Light", "Newport Cliff Walk"]),
    ("south-carolina", "South Carolina", "nature", ["angel oak", "congaree", "charleston", "south carolina"], ["Angel Oak Tree", "Congaree National Park"]),
    ("south-dakota", "South Dakota", "nature", ["badlands", "sylvan lake", "black hills", "south dakota"], ["Badlands National Park", "Sylvan Lake South Dakota"]),
    ("tennessee", "Tennessee", "nature", ["smoky mountains", "clingmans", "fall creek", "tennessee"], ["Great Smoky Mountains sunrise", "Fall Creek Falls Tennessee"]),
    ("texas", "Texas", "nature", ["big bend", "santa elena", "texas", "guadalupe"], ["Santa Elena Canyon Big Bend", "Big Bend National Park sunset"]),
    ("utah", "Utah", "nature", ["delicate arch", "arches", "zion", "bryce", "utah"], ["Delicate Arch Utah", "Zion National Park"]),
    ("vermont", "Vermont", "nature", ["vermont", "pomfret", "stowe", "green mountains"], ["Stowe Vermont autumn", "Quechee Gorge Vermont", "Vermont covered bridge autumn"]),
    ("virginia", "Virginia", "nature", ["shenandoah", "blue ridge", "great falls", "virginia"], ["Shenandoah National Park", "Great Falls Potomac Virginia"]),
    ("washington", "Washington", "nature", ["rainier", "reflection lake", "ruby beach", "olympic", "washington"], ["Mount Rainier Reflection Lake", "Ruby Beach Olympic"]),
    ("west-virginia", "West Virginia", "bridge", ["new river gorge", "blackwater falls", "west virginia"], ["New River Gorge Bridge", "Blackwater Falls West Virginia"]),
    ("wisconsin", "Wisconsin", "nature", ["apostle islands", "devil", "wisconsin", "superior"], ["Apostle Islands sea caves", "Devils Lake Wisconsin"]),
    ("wyoming", "Wyoming", "nature", ["grand teton", "schwabacher", "yellowstone", "prismatic", "wyoming"], ["Grand Teton Schwabacher", "Grand Prismatic Spring"]),
    ("district-of-columbia", "District of Columbia", "skyline_civic", ["lincoln memorial", "tidal basin", "jefferson memorial", "washington"], ["Lincoln Memorial Reflecting Pool", "Tidal Basin cherry blossoms"]),
    ("puerto-rico", "Puerto Rico", "nature", ["yunque", "morro", "san juan", "puerto rico"], ["Castillo San Felipe del Morro", "El Yunque waterfall"]),
    ("guam", "Guam", "maritime", ["guam", "tumon", "cocos", "ritidian"], ["Tumon Bay Guam", "Two Lovers Point Guam", "Ritidian Point Guam"]),
    ("u-s-virgin-islands", "U.S. Virgin Islands", "maritime", ["trunk bay", "st john", "st. john", "maho", "virgin islands"], ["Trunk Bay", "Maho Bay Virgin Islands", "Cruz Bay"]),
    ("northern-mariana-islands", "Northern Mariana Islands", "maritime", ["saipan", "managaha", "tinian", "mariana", "bird island"], ["Managaha Island Saipan", "Saipan beach lagoon", "Bird Island Saipan"]),
    ("american-samoa", "American Samoa", "nature", ["pago pago", "tutuila", "rainmaker", "american samoa", "ofuse", "ofu"], ["Pago Pago Harbor", "American Samoa National Park", "Ofu Beach American Samoa"]),
]

BAD_TITLE_WORDS = (
    "flag", "map", "seal", "coat of arms", "logo", "locator", "icon", "svg",
    "diagram", "chart", "stamp", "coin", "historic", "189", "190", "191", "192",
    "193", "194", "195", "196", "197", "bw", "black and white", "monochrome",
    "postcard", "drawing", "engraving", "painting", "plan", "census", "county",
    "plaque", "sign", "pillbox", "marker", "memorial tablet", "panoramio",
    "screenshot", "bird on", "flower", "leaf", "herbarium", "specimen", "toned",
    "dsc0", "img_", "docks on the river", "mt. marcy", "leptecophylla",
)


def collect_used_titles() -> set[str]:
    used: set[str] = set()
    for p in (ROOT / "docs").rglob("*.md"):
        txt = p.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'spread_source_url:\s*"https://commons\.wikimedia\.org/wiki/([^"]+)"', txt):
            used.add(urllib.parse.unquote(m.group(1)).lower().strip())
    for mp in (ROOT / "assets" / "highres").rglob("manifest.json"):
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        items = data.values() if isinstance(data, dict) else data
        for item in items:
            if not isinstance(item, dict):
                continue
            for k in ("commons_title", "title", "source_url"):
                v = item.get(k)
                if isinstance(v, str) and v:
                    vv = urllib.parse.unquote(v.split("/wiki/")[-1]).lower().strip()
                    used.add(vv)
    return used


def api_get(params: dict[str, str]) -> dict[str, Any]:
    url = COMMONS_API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def search_best(queries: list[str], req_kws: list[str], used: set[str]) -> dict[str, Any] | None:
    for q in queries:
        try:
            res = api_get({
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": "6",
                "gsrlimit": "20",
                "gsrsearch": f"{q} filetype:bitmap",
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": "1600",
            })
        except Exception as e:
            print(f"  search err ({q}): {e}")
            time.sleep(0.8)
            continue

        pages = list(res.get("query", {}).get("pages", {}).values())
        scored: list[tuple[float, dict[str, Any]]] = []
        for pg in pages:
            title = str(pg.get("title") or "")
            tl = title.lower()
            if tl in used or tl.replace(" ", "_") in used:
                continue
            if any(bad in tl for bad in BAD_TITLE_WORDS):
                continue
            meta = (pg.get("imageinfo") or [{}])[0].get("extmetadata") or {}
            desc = re.sub(r"<[^>]+>", "", str(meta.get("ImageDescription", {}).get("value") or "")).lower()
            # Must match at least one state/landmark keyword in title OR description
            if not any(kw in tl or kw in desc for kw in req_kws):
                continue
            ii = (pg.get("imageinfo") or [None])[0]
            if not ii or ii.get("mime") != "image/jpeg":
                continue
            w = int(ii.get("width") or 0)
            h = int(ii.get("height") or 0)
            if w < 1000 or h < 750:
                continue
            ratio = h / max(1, w)
            if ratio < 0.52 or ratio > 1.85:
                continue
            lic = str(meta.get("LicenseShortName", {}).get("value") or "").strip()
            if not lic or any(x in lic.lower() for x in ("non-commercial", "nc", "nd", "fair use")):
                continue
            artist = re.sub(r"<[^>]+>", "", str(meta.get("Artist", {}).get("value") or "")).strip() or "Wikimedia Commons"
            artist = re.sub(r"\s+", " ", artist)[:90]
            src_url = f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'), safe=':(),._-')}"
            dl_url = ii.get("thumburl") or ii.get("url")
            # Strong bonus for keyword in filename itself + portrait/balanced framing + high res
            kw_title_bonus = 30.0 if any(kw in tl for kw in req_kws) else 0.0
            portrait_bonus = 22.0 if ratio >= 1.0 else (12.0 if ratio >= 0.72 else 0.0)
            res_bonus = min(18.0, (w * h) / 600_000.0)
            scored.append((kw_title_bonus + portrait_bonus + res_bonus, {
                "commons_title": title,
                "download_url": dl_url,
                "source_url": src_url,
                "width": w,
                "height": h,
                "credit": artist,
                "license": lic,
            }))
        if scored:
            scored.sort(key=lambda x: x[0], reverse=True)
            best = scored[0][1]
            used.add(best["commons_title"].lower().strip())
            used.add(best["commons_title"].replace(" ", "_").lower().strip())
            return best
        time.sleep(0.2)
    return None


def main() -> int:
    HIGHRES_DIR.mkdir(parents=True, exist_ok=True)
    used = collect_used_titles()
    sky_count = sum(1 for _, _, cat, _, _ in STATE_QUERIES if cat == "skyline_civic")
    print(f"Existing reserved assets: {len(used)} | Planned skyline/civic: {sky_count} / {len(STATE_QUERIES)} ({100*sky_count/len(STATE_QUERIES):.1f}%)")
    if sky_count > 10:
        raise ValueError(f"Skyline/civic cap exceeded: {sky_count} > 10")

    selections: dict[str, Any] = {}
    missing = []
    for slug, name, cat, req_kws, queries in STATE_QUERIES:
        best = search_best(queries, req_kws, used)
        if not best:
            missing.append(slug)
            print(f"MISS {slug}")
            continue
        best["name"] = name
        best["category"] = cat
        selections[slug] = best
        print(f"OK   {slug:28s} [{cat:13s}] {best['commons_title'][:62]} ({best['width']}x{best['height']})")
        time.sleep(0.18)

    SELECTIONS_PATH.write_text(json.dumps(selections, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(selections)} / {len(STATE_QUERIES)} selections -> {SELECTIONS_PATH}")
    if missing:
        print("MISSING:", missing)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
