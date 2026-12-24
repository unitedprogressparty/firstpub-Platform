#!/usr/bin/env python3
"""Discover 208 unique, high-resolution, free-license Wikimedia Commons landmark
and landscape photographs for every page under docs/5. Foreign Policy/By Country 4/
(195 country dossiers + 12 regional indexes + 1 By Country 4 hub index).

Enforces global uniqueness against all existing manifests under assets/highres/.
Writes assets/highres/foreign-policy-countries/selections.json.
"""

from __future__ import annotations

import html
import json
import logging
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("discover_fp_country_images")

ROOT = Path(__file__).resolve().parent.parent
BC_DIR = ROOT / "docs" / "5. Foreign Policy" / "By Country 4"
HIGHRES_ROOT = ROOT / "assets" / "highres"
OUT_DIR = HIGHRES_ROOT / "foreign-policy-countries"
SELECTIONS_PATH = OUT_DIR / "selections.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WP_API = "https://en.wikipedia.org/w/api.php"
RETRY_BACKOFFS = (2.5, 5.0, 10.0)

BANNED = re.compile(
    r"\b(flag|map|locator|orthographic|coat of arms|emblem|seal|crest|logo|chart|graph|diagram|"
    r"collage|montage|stamp|coin|banknote|passport|census|election|portrait|president|minister|"
    r"signature|document|newspaper|poster|plaque|screenshot|relief|topo|blank|outline|location|"
    r"icon|symbol|banner|grave|cemetery|crash|protest|riot|demonstration|manifestation|soldiers|"
    r"military|uniform|arms|heraldry|shield|badge|medal|patch|insignia|bird|butterfly|flower|"
    r"insect|spider|beetle|moth|fungus|mushroom|painting|statue of|bust of|frog|snake|lizard|"
    r"fish|shell|fossil|aircraft|airplane|jet|helicopter|license plate|road sign|reenactment|"
    r"reconstitution|cuirassier|bataille|archive|historical photo|black and white|monochrome|"
    r"meeting|summit|conference|ceremony|parade|troops|warship|tank|soldier|weapon|gun|missile|"
    r"mugshot|headshot|man |woman |people |crowd|rally|march|police|officer|soldier)\b",
    re.I,
)

GOOD_WORDS = re.compile(
    r"\b(cathedral|palace|temple|mosque|bridge|harbor|harbour|mountain|valley|bay|coast|island|"
    r"old town|square|castle|citadel|ruins|waterfall|glacier|desert|sunset|sunrise|night|skyline|"
    r"parliament|capitol|national park|lake|river|fjord|alps|canyon|lagoon|beach|lighthouse|"
    r"view|architecture|basilica|fortress|monument|tower|arch|garden|plaza|cityscape|downtown|"
    r"aerial|church|abbey|medina|kasbah|pyramid|atoll|reef|volcano|port|boulevard|panorama|"
    r"landscape|cliff|horizon|savanna|forest|rainforest|dune|oasis|fjord|strait|canal|dome|"
    r"waterfront|promenade|township|village|harbour|amphitheatre|acropolis|fort|shrine|pagoda)\b",
    re.I,
)

# Normalize markdown filenames to English Wikipedia / Commons canonical names
WP_NAME_OVERRIDES: Dict[str, str] = {
    "côte d_ivoire": "Ivory Coast",
    "cote d_ivoire": "Ivory Coast",
    "timor-leste (east timor)": "East Timor",
    "congo (drc)": "Democratic Republic of the Congo",
    "democratic republic of the congo": "Democratic Republic of the Congo",
    "congo (republic)": "Republic of the Congo",
    "republic of the congo": "Republic of the Congo",
    "czech republic": "Czech Republic",
    "vatican city": "Vatican City",
    "western sahara": "Sahara",
    "melanesia": "Fiji",
    "polynesia": "Bora Bora",
    "micronesia": "Federated States of Micronesia",
    "saint kitts and nevis": "Saint Kitts and Nevis",
    "saint vincent and the grenadines": "Saint Vincent and the Grenadines",
    "sao tome and principe": "São Tomé and Príncipe",
    "são tomé and príncipe": "São Tomé and Príncipe",
    "curacao": "Curaçao",
    "bonaire": "Bonaire",
    "sint maarten": "Sint Maarten",
    "british virgin islands": "British Virgin Islands",
    "turks and caicos islands": "Turks and Caicos Islands",
    "burma": "Myanmar",
    "swaziland": "Eswatini",
    "cape verde": "Cape Verde",
    "cabo verde": "Cape Verde",
    "the gambia": "The Gambia",
    "the bahamas": "The Bahamas",
    "turkey": "Turkey",
    "palestine": "Palestine (region)",
}

# Fallback iconic place / landmark search terms when country name alone returns poor hits
LANDMARK_FALLBACKS: Dict[str, str] = {
    "belgium": "Grand Place Brussels",
    "kazakhstan": "Charyn Canyon Kazakhstan",
    "western sahara": "Dakhla lagoon desert",
    "melanesia": "Yasawa Islands Fiji",
    "polynesia": "Moorea Lagoon French Polynesia",
    "aruba": "Oranjestad Aruba coast",
    "curacao": "Willemstad Curacao harbor",
    "bonaire": "Bonaire coast turquoise water",
    "sint maarten": "Sint Maarten Maho Bay coast",
    "nauru": "Nauru aerial reef",
    "tuvalu": "Funafuti lagoon Tuvalu",
    "kiribati": "Tarawa atoll Kiribati",
    "palau": "Rock Islands Palau",
    "marshall islands": "Majuro atoll Marshall Islands",
    "micronesia": "Nan Madol Pohnpei",
    "monaco": "Monte Carlo harbor Monaco",
    "liechtenstein": "Vaduz Castle Liechtenstein",
    "andorra": "Andorra la Vella Pyrenees",
    "san marino": "Guaita tower San Marino",
    "vatican city": "St Peter's Square Vatican",
    "malta": "Valletta Grand Harbour Malta",
    "luxembourg": "Luxembourg City Grund",
    "singapore": "Marina Bay Singapore skyline",
    "bahrain": "Manama skyline Bahrain",
    "kuwait": "Kuwait Towers skyline",
    "qatar": "Doha West Bay skyline",
    "brunei": "Sultan Omar Ali Saifuddien Mosque",
    "djibouti": "Lake Assal Djibouti",
    "eritrea": "Asmara Eritrea architecture",
    "south sudan": "White Nile South Sudan",
    "sudan": "Meroe pyramids Sudan",
    "libya": "Leptis Magna Libya ruins",
    "somalia": "Berbera coast Somalia",
    "equatorial guinea": "Malabo Bioko Equatorial Guinea",
    "gabon": "Loango National Park Gabon",
    "chad": "Ennedi Plateau Chad",
    "niger": "Agadez Mosque Niger",
    "mauritania": "Chinguetti desert Mauritania",
    "guinea-bissau": "Bijagos Islands Guinea-Bissau",
    "comoros": "Moheli Comoros coast",
    "seychelles": "La Digue granite beach Seychelles",
    "mauritius": "Le Morne Brabant Mauritius",
    "cabo verde": "Santo Antao Cape Verde",
    "cape verde": "Santo Antao Cape Verde",
    "haiti": "Citadelle Laferriere Haiti",
    "dominica": "Boiling Lake Dominica",
    "saint lucia": "Pitons Saint Lucia",
    "saint kitts and nevis": "Brimstone Hill Fortress",
    "saint vincent and the grenadines": "Tobago Cays Grenadines",
    "antigua and barbuda": "Nelson's Dockyard Antigua",
    "barbados": "Bathsheba beach Barbados",
    "grenada": "St George's harbour Grenada",
    "trinidad and tobago": "Maracas Bay Trinidad",
    "turks and caicos islands": "Grace Bay Turks and Caicos",
    "british virgin islands": "The Baths Virgin Gorda",
    "belize": "Great Blue Hole Belize",
    "suriname": "Paramaribo wooden architecture",
    "guyana": "Kaieteur Falls Guyana",
    "paraguay": "Jesuit Missions Trinidad Paraguay",
    "uruguay": "Colonia del Sacramento Uruguay",
    "timor-leste (east timor)": "Atauro Island Timor-Leste",
    "papua new guinea": "Kokoda valley Papua New Guinea",
    "solomon islands": "Marovo Lagoon Solomon Islands",
    "vanuatu": "Champagne Beach Vanuatu",
    "tonga": "Tongatapu lagoon Tonga",
    "samoa": "Lalomanu beach Samoa",
    "afghanistan": "Band-e Amir Afghanistan",
    "iraq": "Erbil Citadel Iraq",
    "syria": "Krak des Chevaliers Syria",
    "yemen": "Sanaa Old City Yemen",
    "north korea": "Pyongyang Taedong River skyline",
    "turkmenistan": "Darvaza gas crater Turkmenistan",
    "tajikistan": "Fann Mountains Tajikistan",
    "kyrgyzstan": "Issyk-Kul Tian Shan mountains",
    "uzbekistan": "Registan Samarkand Uzbekistan",
    "algeria": "Tassili n'Ajjer desert Algeria",
    "morocco": "Ait Benhaddou Morocco",
    "tunisia": "El Djem amphitheatre Tunisia",
    "egypt": "Giza pyramids sunrise Egypt",
    "ethiopia": "Simien Mountains Ethiopia",
    "kenya": "Mount Kilimanjaro Amboseli Kenya",
    "nigeria": "Zuma Rock Abuja Nigeria",
    "senegal": "Goree Island Dakar Senegal",
    "ghana": "Cape Coast Castle Ghana",
    "tanzania": "Ngorongoro Crater Tanzania",
    "madagascar": "Avenue of the Baobabs Madagascar",
    "namibia": "Sossusvlei dunes Namibia",
    "botswana": "Okavango Delta Botswana",
    "zimbabwe": "Victoria Falls Zimbabwe",
    "zambia": "Victoria Falls Zambezi Zambia",
    "mozambique": "Bazaruto Archipelago Mozambique",
    "angola": "Kalandula Falls Angola",
    "dr congo": "Nyiragongo volcano Virunga",
    "congo (drc)": "Virunga National Park mountains",
    "congo (republic)": "Odzala rainforest Congo",
    "republic of the congo": "Brazzaville Congo River",
    "cameroon": "Mount Cameroon landscape",
    "côte d_ivoire": "Basilica Our Lady of Peace Yamoussoukro",
    "cote d_ivoire": "Basilica Our Lady of Peace Yamoussoukro",
}

REGION_QUERIES: Dict[str, Tuple[str, str]] = {
    "10. Central Asia": ("Central Asia", "Tian Shan mountains lake Kyrgyzstan Kazakhstan"),
    "11. Eastern Asia": ("Eastern Asia", "Zhangjiajie mountains mist sunrise China"),
    "12. South Asia": ("South Asia", "Himalayas Annapurna sunrise mountains Nepal"),
    "13. Southeast Asia": ("Southeast Asia", "Ha Long Bay limestone islands Vietnam"),
    "14. Middle East": ("Middle East", "Wadi Rum desert sunset sandstone Jordan"),
    "16. Central America": ("Central America", "Lake Atitlan volcanoes Guatemala sunrise"),
    "17. Caribbean": ("Caribbean", "Exuma cays turquoise sandbar Bahamas aerial"),
    "18. South America": ("South America", "Torres del Paine granite peaks Patagonia Chile"),
    "2. Sub-Saharan Africa Western Africa": ("Western Africa", "Bandiagara cliff Dogon village Mali"),
    "4. Sub-Saharan Africa Central Africa": ("Central Africa", "Congo River rainforest aerial canopy"),
    "5. Sub-Saharan Africa Southern Africa": ("Southern Africa", "Namib desert dunes aerial sunrise"),
    "6. Western Europe": ("Western Europe", "Lauterbrunnen valley Alps waterfall Switzerland"),
}


def strip_html(val: str) -> str:
    if not val:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", val))).strip()


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def clean_name(md_path: Path) -> str:
    return re.sub(r"^\d+\.\s*", "", md_path.stem).strip()


def fetch_json(base: str, params: dict, retries: int = 4) -> dict:
    url = f"{base}?{urllib.parse.urlencode(params)}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"HTTP {e.code} retry {attempt + 1} ({wait}s)")
            time.sleep(wait)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Retry {attempt + 1}: {e} ({wait}s)")
            time.sleep(wait)
    return {}


def load_existing_used() -> set[str]:
    used: set[str] = set()
    for mf in HIGHRES_ROOT.glob("*/manifest.json"):
        if mf.parent.name == "foreign-policy-countries":
            continue
        try:
            for item in json.loads(mf.read_text(encoding="utf-8")):
                cf = item.get("commons_file")
                if cf:
                    used.add(cf.replace(" ", "_").lower())
        except Exception:
            pass
    return used


def extract_candidate(
    pg: dict,
    match_hint: str,
    used: set[str],
    relaxed: bool = False,
) -> Optional[Tuple[int, dict]]:
    title = pg.get("title", "")
    if not title or title.replace(" ", "_").lower() in used:
        return None
    ii_list = pg.get("imageinfo") or []
    if not ii_list:
        return None
    ii = ii_list[0]
    if ii.get("mime") != "image/jpeg":
        return None
    w = ii.get("width", 0)
    h = ii.get("height", 0)
    min_w, min_h = (850, 600) if relaxed else (1000, 850)
    if w < min_w or h < min_h:
        return None
    aspect = w / h
    if aspect > (2.35 if relaxed else 2.1) or aspect < 0.45:
        return None
    ext = ii.get("extmetadata") or {}
    desc = strip_html((ext.get("ImageDescription") or {}).get("value", ""))
    lic = strip_html((ext.get("LicenseShortName") or {}).get("value", ""))
    assess = strip_html((ext.get("Assessments") or {}).get("value", "")).lower()
    if not any(k in lic.lower() for k in ("cc", "public domain", "pd", "gfdl")):
        return None
    if BANNED.search(title) or BANNED.search(desc[:260]):
        return None

    score = 0
    if "featured" in assess:
        score += 120
    elif "quality" in assess:
        score += 80
    elif "valued" in assess:
        score += 30
    if 0.58 <= aspect <= 1.55:
        score += 35
    elif 1.55 < aspect <= 1.85:
        score += 15
    if GOOD_WORDS.search(title):
        score += 45
    elif GOOD_WORDS.search(desc[:260]):
        score += 25
    hint_l = match_hint.lower()
    if hint_l in title.lower():
        score += 20
    if len(desc) >= 20:
        score += 5

    artist = strip_html((ext.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor"
    if len(artist) > 100:
        artist = artist[:97].rstrip() + "..."
    desc_url = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"

    return (
        score,
        {
            "commons_file": title,
            "width": w,
            "height": h,
            "thumb_url": ii.get("thumburl") or ii.get("url"),
            "orig_url": ii.get("url"),
            "artist": artist,
            "license": lic or "Free license",
            "source_url": desc_url,
            "description": desc[:180],
            "assess": assess,
        },
    )


def pick_best(pages: dict, match_hint: str, used: set[str], relaxed: bool = False) -> Optional[Tuple[int, dict]]:
    best: Optional[Tuple[int, dict]] = None
    for pg in (pages or {}).values():
        cand = extract_candidate(pg, match_hint, used, relaxed=relaxed)
        if cand is None:
            continue
        if best is None or cand[0] > best[0]:
            best = cand
    return best


def search_commons(query: str, match_hint: str, used: set[str], relaxed: bool = False, limit: int = 25) -> Optional[Tuple[int, dict]]:
    d = fetch_json(COMMONS_API, {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": limit,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1600,
        "format": "json",
    })
    return pick_best((d.get("query") or {}).get("pages") or {}, match_hint, used, relaxed=relaxed)


def discover_country(name: str, wp_name: str, used: set[str]) -> Optional[Tuple[str, int, dict]]:
    key = name.lower()

    # Optional explicit landmark override first for hard-to-hit or previously noisy places
    if key in LANDMARK_FALLBACKS:
        hit = search_commons(LANDMARK_FALLBACKS[key], wp_name, used, relaxed=False, limit=25)
        if hit and hit[0] >= 55:
            return ("LANDMARK", hit[0], hit[1])

    # Tier 1: Commons Quality / Featured categories
    for cat in (f"Category:Featured pictures of {wp_name}", f"Category:Quality images of {wp_name}"):
        d = fetch_json(COMMONS_API, {
            "action": "query",
            "generator": "categorymembers",
            "gcmtitle": cat,
            "gcmtype": "file",
            "gcmlimit": 40,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1600,
            "format": "json",
        })
        hit = pick_best((d.get("query") or {}).get("pages") or {}, wp_name, used)
        if hit and hit[0] >= 120:
            return ("CAT", hit[0], hit[1])

    # Tier 2: Wikipedia main article images (curated iconic landmarks)
    d_wp = fetch_json(WP_API, {
        "action": "query",
        "titles": wp_name,
        "redirects": 1,
        "prop": "images",
        "imlimit": 60,
        "format": "json",
    })
    wp_pg = next(iter(((d_wp.get("query") or {}).get("pages") or {}).values()), {})
    imgs = [
        im["title"]
        for im in (wp_pg.get("images") or [])
        if im["title"].lower().endswith((".jpg", ".jpeg")) and not BANNED.search(im["title"])
    ]
    if imgs:
        d_ii = fetch_json(COMMONS_API, {
            "action": "query",
            "titles": "|".join(imgs[:35]),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1600,
            "format": "json",
        })
        hit = pick_best((d_ii.get("query") or {}).get("pages") or {}, wp_name, used)
        if hit and hit[0] >= 40:
            return ("WP", hit[0], hit[1])

    # Tier 3: Commons search
    for relaxed in (False, True):
        for q in (
            LANDMARK_FALLBACKS.get(key, f'intitle:"{wp_name}"'),
            f'"{wp_name}" (landscape OR skyline OR coast OR mountain OR cathedral OR mosque OR palace)',
            f'"{wp_name}"',
        ):
            hit = search_commons(q, wp_name, used, relaxed=relaxed, limit=25)
            if hit:
                return ("SEARCH_RELAX" if relaxed else "SEARCH", hit[0], hit[1])

    return None


def make_alt(display_name: str, commons_file: str, desc: str) -> str:
    # Clean descriptive alt text from description or Commons filename
    stem = re.sub(r"^File:", "", commons_file)
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", stem)
    stem = stem.replace("_", " ").strip()
    if len(desc) >= 25 and len(desc) <= 135 and not BANNED.search(desc):
        return desc.rstrip(".")
    if len(stem) > 120:
        stem = stem[:117].rstrip() + "..."
    return f"{stem} ({display_name})"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    used = load_existing_used()
    logger.info(f"Loaded {len(used)} already-used Commons files from existing manifests.")

    all_docs = sorted(BC_DIR.rglob("*.md"))
    logger.info(f"Scanning {len(all_docs)} docs under {BC_DIR.relative_to(ROOT)}")

    selections: List[dict] = []
    used_slugs: set[str] = set()
    missing: List[str] = []

    for idx, md in enumerate(all_docs, 1):
        rel = md.relative_to(ROOT / "docs").as_posix()
        is_root = md == BC_DIR / "index.md"
        is_region = md.name == "index.md" and not is_root

        if is_root:
            slug = "bc-index"
            display_name = "Countries & Regions"
            kicker = "Country-by-Country Policy"
            caption = "Tailored democratic diplomacy, trade, and security posture across every nation and region."
            res = search_commons("Earth horizon blue atmosphere ISS NASA", "Earth", used, limit=25)
            found = ("ROOT", res[0], res[1]) if res else None
        elif is_region:
            rdir_name = md.parent.name
            rlabel, rquery = REGION_QUERIES[rdir_name]
            slug = f"region-{slugify(rlabel)}"
            display_name = rlabel
            kicker = rlabel
            caption = f"Regional foreign policy priorities and democratic alignment across {rlabel}."
            res = search_commons(rquery, rlabel, used, limit=25)
            if not res:
                res = search_commons(f'"{rlabel}" landscape', rlabel, used, relaxed=True, limit=25)
            found = ("REGION", res[0], res[1]) if res else None
        else:
            name = clean_name(md)
            base_slug = slugify(name)
            slug = base_slug if base_slug not in used_slugs else f"{base_slug}-{slugify(md.parent.name)}"
            wp_name = WP_NAME_OVERRIDES.get(name.lower(), name)
            display_name = name
            kicker = name
            caption = f"U.S. diplomatic posture, human rights benchmarks, and strategic ties with {name}."
            found = discover_country(name, wp_name, used)

        used_slugs.add(slug)
        if not found:
            missing.append(rel)
            logger.error(f"[{idx}/{len(all_docs)}] MISSING: {rel}")
            continue

        tier, score, info = found
        used.add(info["commons_file"].replace(" ", "_").lower())
        alt = make_alt(display_name, info["commons_file"], info["description"])
        selections.append({
            "slug": slug,
            "doc_rel": rel,
            "display_name": display_name,
            "kicker": kicker,
            "caption": caption,
            "alt": alt,
            "commons_file": info["commons_file"],
            "width": info["width"],
            "height": info["height"],
            "thumb_url": info["thumb_url"],
            "orig_url": info["orig_url"],
            "artist": info["artist"],
            "license": info["license"],
            "source_url": info["source_url"],
            "score": score,
            "tier": tier,
            "centering": [0.5, 0.5],
        })
        if idx % 20 == 0 or idx == len(all_docs) or tier in ("SEARCH_RELAX", "ROOT", "REGION"):
            logger.info(f"[{idx}/{len(all_docs)}] {tier:12s} s={score:3d} {slug:32s} -> {info['commons_file']}")
        time.sleep(0.12)

    SELECTIONS_PATH.write_text(json.dumps(selections, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote {len(selections)} selections to {SELECTIONS_PATH.relative_to(ROOT)} | Missing: {len(missing)}")
    if missing:
        for m in missing:
            print("MISSING:", m)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
