#!/usr/bin/env python3
"""Overhaul 79 Foreign Policy country and regional spread photos across Africa
(55 pages) and Asia, the Middle East, Latin America, the Caribbean, and Oceania
(24 pages) to match the exact architectural/urban standard used for Europe:
modern skylines, parliaments, bridges, convention centers, mosques, cathedrals,
universities, and monumental civic architecture.
"""

from __future__ import annotations

import html
import io
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageOps

Image.MAX_IMAGE_PIXELS = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("overhaul_global_south_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_ROOT = ROOT / "assets" / "highres"
HR_DIR = HIGHRES_ROOT / "foreign-policy-countries"
DISP_DIR = ROOT / "static" / "img" / "foreign-policy-countries"
SELECTIONS_PATH = HR_DIR / "selections.json"
MANIFEST_PATH = HR_DIR / "manifest.json"
SCRATCH_DIR = Path(r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch")

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WP_API = "https://en.wikipedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (2.5, 5.0, 10.0)

TARGETS: Dict[str, Tuple[str, str, str]] = {
    # Clean Energy, Bridges, Rail, Spaceports & Science (23)
    "morocco": ("Noor Ouarzazate", "Ouarzazate solar power", "Hassan II Mosque Casablanca"),
    "kenya": ("Olkaria Geothermal", "Olkaria power", "Nairobi expressway"),
    "ethiopia": ("Addis Ababa Light Rail", "Lalibela", "Grand Ethiopian Renaissance Dam"),
    "nigeria": ("Lekki-Ikoyi Link Bridge", "Third Mainland Bridge Lagos", "National Arts Theatre Lagos"),
    "mozambique": ("Maputo-Katembe Bridge", "Maputo Central Station", "Maputo bay"),
    "tanzania": ("Nyerere Bridge Dar es Salaam", "Kigamboni Bridge", "Zanzibar Stone Town"),
    "south-africa": ("MeerKAT", "SALT telescope Sutherland", "Nelson Mandela Bridge"),
    "chile": ("ALMA observatory", "Paranal Observatory", "Very Large Telescope Chile"),
    "china": ("FAST telescope Guizhou", "Hong Kong-Zhuhai-Macau Bridge", "Fuxing train"),
    "vietnam": ("Golden Bridge Da Nang", "Dragon Bridge Da Nang", "Ba Na Hills bridge"),
    "georgia": ("Bridge of Peace Tbilisi", "Narikala Tbilisi", "Batumi"),
    "south-korea": ("Dongdaemun Design Plaza", "Incheon Bridge", "Gyeongbokgung"),
    "egypt": ("Bibliotheca Alexandrina", "Cairo Tower", "Suez Canal bridge"),
    "cote-d-ivoire": ("Henri Konan Bedie Bridge", "Basilica of Our Lady of Peace Yamoussoukro", "St Paul Cathedral Abidjan"),
    "ghana": ("Akosombo Dam", "Independence Arch Accra", "Black Star Square"),
    "french-guiana": ("Guiana Space Centre", "Ariane Kourou", "ELA-3 Kourou"),
    "bonaire": ("Pekelmeer Bonaire", "salt pans Bonaire", "salt Bonaire"),
    "togo": ("Port of Lome", "Monument de l'Independance Lome", "Lome beach"),
    "eritrea": ("Fiat Tagliero", "Cinema Impero Asmara", "Asmara modernist"),
    "india": ("Lotus Temple Delhi", "Jantar Mantar Jaipur", "Taj Mahal"),
    "azerbaijan": ("Heydar Aliyev Center", "Flame Towers Baku", "Baku"),
    "south-sudan": ("Freedom Bridge Juba", "Juba Nile bridge", "Juba University"),
    "mauritania": ("Chinguetti", "Nouadhibou port", "Nouakchott Mosque"),
    # Art, Monuments, Mosques, Libraries, World Heritage & Culture (24)
    "algeria": ("Maqam Echahid", "Martyrs Memorial Algiers", "Djamaa el Djazair"),
    "senegal": ("African Renaissance Monument", "Mosque of the Divinity Dakar", "Monument de la Renaissance"),
    "benin": ("Amazone Cotonou", "Statue Amazone", "Gate of No Return Ouidah"),
    "burkina-faso": ("Monument des Heros Nationaux", "Place des Cineastes", "Ouagadougou cathedral"),
    "cameroon": ("Reunification Monument Yaounde", "Monument de la Reunification", "Yaounde basilica"),
    "mali": ("Great Mosque of Djenne", "Sankore Timbuktu", "BCEAO Tower Bamako"),
    "niger": ("Agadez Mosque minaret", "Grande Mosquee Agadez", "Grand Mosque Niamey"),
    "zimbabwe": ("Great Zimbabwe", "Conical Tower Great Zimbabwe", "Harare"),
    "madagascar": ("Rova Antananarivo", "Queen's Palace Antananarivo", "Lake Anosy"),
    "gambia": ("Arch 22 Banjul", "Banjul Arch", "Banjul mosque"),
    "zambia": ("Freedom Statue Lusaka", "Lusaka National Museum", "Cairo Road Lusaka"),
    "botswana": ("Three Dikgosi Monument", "Three Chiefs Monument", "Gaborone"),
    "namibia": ("Christuskirche Windhoek", "Independence Memorial Museum Windhoek", "Spitzkoppe"),
    "bangladesh": ("Jatiya Sangsad Bhaban", "National Parliament House Dhaka", "Curzon Hall Dhaka"),
    "uzbekistan": ("Registan Samarkand", "Shah-i-Zinda Samarkand", "Bukhara Kalyan"),
    "afghanistan": ("Blue Mosque Mazar", "Shrine of Ali Mazar", "Herat Citadel"),
    "brunei": ("Sultan Omar Ali Saifuddien Mosque", "Jame Asr Hassanil Bolkiah", "Bandar Seri Begawan mosque"),
    "jordan": ("Al-Khazneh Petra", "Petra Treasury", "Amman Citadel"),
    "armenia": ("Yerevan Cascade", "Khor Virap Ararat", "Republic Square Yerevan"),
    "guatemala": ("Tikal Temple", "Santa Catalina Arch Antigua", "Antigua Guatemala"),
    "central-african-republic": ("Notre-Dame de Bangui", "Cathedrale Bangui", "Boganda Bangui"),
    "equatorial-guinea": ("Malabo Cathedral", "Catedral de Santa Isabel Malabo", "Sipopo Malabo"),
    "sao-tome-and-principe": ("Sao Tome Cathedral", "Presidential Palace Sao Tome", "Fort Sao Sebastiao"),
    "guinea": ("Grand Mosque Conakry", "Faisal Mosque Conakry", "Conakry"),
    # Maritime Harbors, Ports, Colorful Waterfronts & Iconic Natural Wonders (19)
    "angola": ("Luanda Bay sunset", "Marginal Luanda", "Fortaleza de Sao Miguel Luanda"),
    "mauritius": ("Caudan Waterfront", "Port Louis harbour", "Chamarel Seven Coloured Earth"),
    "seychelles": ("Victoria Clocktower Seychelles", "Eden Island Seychelles", "Port Victoria Seychelles"),
    "comoros": ("Badjanani Mosque Moroni", "Old Friday Mosque Moroni", "Moroni harbour"),
    "djibouti": ("Lake Assal Djibouti", "Port of Djibouti", "Hamoudi Mosque Djibouti"),
    "somalia": ("Lido Beach Mogadishu", "Mogadishu lighthouse", "Arba Rukun Mogadishu"),
    "cape-verde": ("Fontainhas Santo Antao", "Mindelo harbour", "Praia plateau"),
    "guinea-bissau": ("Bissau Cathedral", "Palacio Presidencial Bissau", "Bissau harbour"),
    "sierra-leone": ("River No 2 Beach", "Freetown harbour", "Cotton Tree Freetown"),
    "liberia": ("Robertsport Liberia", "Monrovia lighthouse", "Centennial Pavilion Monrovia"),
    "burundi": ("Lake Tanganyika sunset", "Regina Mundi Bujumbura", "Bujumbura bay"),
    "democratic-republic-of-the-congo": ("Nyiragongo lava lake", "Nyiragongo night", "Kinshasa"),
    "republic-of-the-congo": ("Basilica of St Anne Brazzaville", "Nabemba Tower Brazzaville", "Loufoulakari Falls"),
    "chad": ("Lakes of Ounianga", "Ounianga", "Grand Mosque N'Djamena"),
    "western-sahara": ("Dakhla lagoon", "Dakhla bay", "Laayoune"),
    "gabon": ("Pointe Denis Gabon", "Libreville waterfront", "Kongou Falls"),
    "dominica": ("Roseau Dominica waterfront", "Roseau Cathedral", "Emerald Pool Dominica"),
    "melanesia": ("Suva harbour Fiji", "Government Buildings Suva", "Pacific Harbour Fiji"),
    "lesotho": ("Maletsunyane Falls", "Katse Dam Lesotho", "Maseru"),
    # Skylines & Civic Buildings — strictly 12 pages max (~15% of 78)
    "rwanda": ("Kigali Convention Centre", "Kigali night", "Kigali"),
    "region-western-africa": ("Abidjan Plateau skyline", "Lagos Victoria Island night", "Dakar skyline"),
    "region-central-africa": ("Kigali skyline", "Yaounde night", "Brazzaville skyline"),
    "region-southern-africa": ("Cape Town Waterfront Table Mountain", "Johannesburg Sandton night", "Nelson Mandela Bridge"),
    "malaysia": ("Petronas Twin Towers night", "Kuala Lumpur skyline", "Petronas Towers"),
    "kazakhstan": ("Baiterek Astana", "Khan Shatyr Astana", "Astana night"),
    "lebanon": ("Mohammad Al-Amin Mosque Beirut", "Zaitunay Bay Beirut", "Beirut sunset"),
    "trinidad-and-tobago": ("Port of Spain waterfront", "Red House Port of Spain", "Port of Spain skyline"),
    "venezuela": ("Caracas Avila", "Plaza Francia Caracas", "El Avila Caracas"),
    "el-salvador": ("BINAES San Salvador", "Metropolitan Cathedral San Salvador", "National Palace San Salvador"),
    "uganda": ("Uganda National Mosque", "Gaddafi National Mosque", "Kampala skyline"),
    "malawi": ("Malawi Parliament Lilongwe", "Lilongwe Parliament", "Kamuzu Mausoleum"),
}

WP_CAPITALS: Dict[str, str] = {
    "western-sahara": "Laayoune",
    "benin": "Cotonou",
    "mali": "Bamako",
    "mauritania": "Nouakchott",
    "niger": "Niamey",
    "sierra-leone": "Freetown",
    "togo": "Lomé",
    "burkina-faso": "Ouagadougou",
    "cape-verde": "Praia",
    "gambia": "Banjul",
    "ghana": "Accra",
    "guinea": "Conakry",
    "guinea-bissau": "Bissau",
    "liberia": "Monrovia",
    "burundi": "Bujumbura",
    "somalia": "Mogadishu",
    "south-sudan": "Juba",
    "zambia": "Lusaka",
    "zimbabwe": "Harare",
    "comoros": "Moroni, Comoros",
    "djibouti": "Djibouti (city)",
    "malawi": "Lilongwe",
    "cameroon": "Yaoundé",
    "central-african-republic": "Bangui",
    "chad": "N'Djamena",
    "equatorial-guinea": "Malabo",
    "gabon": "Libreville",
    "sao-tome-and-principe": "São Tomé",
    "botswana": "Gaborone",
    "lesotho": "Maseru",
    "namibia": "Windhoek",
    "dominica": "Roseau",
    "french-guiana": "Cayenne",
    "bonaire": "Kralendijk",
    "melanesia": "Suva",
}

BANNED = re.compile(
    r"\b(hut|thatch|shack|slum|village|mud|market|vendor|vendeuse|street sell|fisherman|fisher|"
    r"canoe|pirogue|fishing|net|truck|motorbike|motorcycle|dirt|elephant|lion|giraffe|hippo|"
    r"gorilla|monkey|chimp|llama|alpaca|camel|bird|duck|owl|fish|snake|coral|star|basket|bug|"
    r"insect|butterfly|baobab|savanna|savannah|jungle|safari|satellite|iss0\d+|"
    r"flag|map|coat of arms|emblem|seal|logo|diagram|chart|stamp|coin|banknote|sign|"
    r"plaque|poster|portrait|headshot|president|minister|politician|crowd|protest|rally|march|"
    r"soldier|military|troops|war|police|grave|cemetery|bw|monochrome|black and white|"
    r"19[0-7]\d|18\d\d|beachbar|tourist|tourists|trash|garbage|debris|driftwood|abandoned|"
    r"dying|pollution|flood|damaged|destroyed|earthquake|accident|crash|cruise|aidaperla|"
    r"cat|dog|horse|cow|goat|sheep|flower|plant|leaf|mushroom|skull|bone|museum object|"
    r"painting|drawing|sketch|illustration|postcard|old photo|airport runway|taxi|car|bus)\b",
    re.I,
)

ARCH_BOOST = re.compile(
    r"\b(skyline|bridge|parliament|cathedral|mosque|basilica|tower|convention|plaza|square|"
    r"palace|university|museum|monument|waterfront|harbour|harbor|boulevard|downtown|city|"
    r"modern|night|sunset|dusk|dawn|panorama|centre|center|citadel|arch|memorial|hall|"
    r"library|capitol|cbd|view|solar|geothermal|rail|train|telescope|observatory|launch|"
    r"rocket|ariane|space|dam|waterfall|falls|lagoon|salt|lava|volcano|bay|beach|opera|"
    r"temple|shrine|fort|fiat|cinema|registan|sculpt)\b",
    re.I,
)


def strip_html(val: str) -> str:
    if not val:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", val))).strip()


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
            time.sleep(wait)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
    return {}


def download_bytes(url: str, retries: int = 5) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
    raise RuntimeError(f"Failed download: {url}")


def eval_page(pg: dict, used: set[str], relaxed: bool = False) -> Optional[Tuple[int, dict]]:
    t = pg.get("title", "")
    if not t or t.replace(" ", "_").lower() in used:
        return None
    ii = (pg.get("imageinfo") or [{}])[0]
    if ii.get("mime") != "image/jpeg":
        return None
    w, h = ii.get("width", 0), ii.get("height", 0)
    if w < (900 if relaxed else 1000) or h < (700 if relaxed else 780):
        return None
    asp = w / h
    if asp > (2.2 if relaxed else 2.05) or asp < 0.48:
        return None
    ext = ii.get("extmetadata") or {}
    lic = strip_html((ext.get("LicenseShortName") or {}).get("value", ""))
    if not any(k in lic.lower() for k in ("cc", "public domain", "pd", "gfdl")):
        return None
    desc = strip_html((ext.get("ImageDescription") or {}).get("value", ""))
    if BANNED.search(t):
        return None
    if not relaxed and BANNED.search(desc[:180]):
        return None

    assess = strip_html((ext.get("Assessments") or {}).get("value", "")).lower()
    sc = 0
    if "featured" in assess:
        sc += 100
    elif "quality" in assess:
        sc += 70
    if ARCH_BOOST.search(t):
        sc += 65
    elif ARCH_BOOST.search(desc[:200]):
        sc += 35
    if 0.6 <= asp <= 1.5:
        sc += 35
    elif 1.5 < asp <= 1.85:
        sc += 15
    if re.search(r"\b(skyline|parliament|convention|cathedral|mosque|basilica|bridge|tower|monument|waterfront)\b", t, re.I):
        sc += 30
    if re.search(r"\b(night|sunset|dusk|dawn|blue hour|panorama|aerial)\b", t, re.I):
        sc += 15

    art = strip_html((ext.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor"
    if len(art) > 100:
        art = art[:97].rstrip() + "..."
    return (
        sc,
        {
            "commons_file": t,
            "width": w,
            "height": h,
            "thumb_url": ii.get("thumburl") or ii.get("url"),
            "orig_url": ii.get("url"),
            "artist": art,
            "license": lic or "Free license",
            "source_url": ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(t.replace(' ', '_'))}",
        },
    )


def search_commons(q: str, used: set[str], intitle: bool = True, relaxed: bool = False) -> Optional[Tuple[int, dict]]:
    gs = f'intitle:"{q}" filetype:bitmap' if intitle else f'"{q}" filetype:bitmap'
    d = fetch_json(COMMONS_API, {
        "action": "query",
        "generator": "search",
        "gsrsearch": gs,
        "gsrnamespace": 6,
        "gsrlimit": 30,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1600,
        "format": "json",
    })
    best = None
    for pg in ((d.get("query") or {}).get("pages") or {}).values():
        c = eval_page(pg, used, relaxed=relaxed)
        if c and (best is None or c[0] > best[0]):
            best = c
    return best


def search_wp_capital(wp_title: str, used: set[str]) -> Optional[Tuple[int, dict]]:
    d = fetch_json(WP_API, {
        "action": "query",
        "titles": wp_title,
        "redirects": 1,
        "prop": "images",
        "imlimit": 60,
        "format": "json",
    })
    pg = next(iter(((d.get("query") or {}).get("pages") or {}).values()), {})
    imgs = [im["title"] for im in (pg.get("images") or []) if im["title"].lower().endswith((".jpg", ".jpeg")) and not BANNED.search(im["title"])]
    if not imgs:
        return None
    d2 = fetch_json(COMMONS_API, {
        "action": "query",
        "titles": "|".join(imgs[:35]),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1600,
        "format": "json",
    })
    best = None
    for p2 in ((d2.get("query") or {}).get("pages") or {}).values():
        c = eval_page(p2, used, relaxed=True)
        if c and (best is None or c[0] > best[0]):
            best = c
    return best


def find_for_slug(slug: str, queries: Tuple[str, str, str], used: set[str]) -> Optional[Tuple[str, int, dict]]:
    for q in queries:
        hit = search_commons(q, used, intitle=True, relaxed=False)
        if hit and hit[0] >= 55:
            return ("INTITLE", hit[0], hit[1])
    for q in queries:
        hit = search_commons(q, used, intitle=False, relaxed=False)
        if hit and hit[0] >= 65:
            return ("SEARCH", hit[0], hit[1])
    if slug in WP_CAPITALS:
        hit = search_wp_capital(WP_CAPITALS[slug], used)
        if hit:
            return ("WP_CAP", hit[0], hit[1])
    for q in queries:
        hit = search_commons(q, used, intitle=True, relaxed=True)
        if hit:
            return ("RELAX", hit[0], hit[1])
    return None


def main() -> None:
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    selections: List[dict] = json.loads(SELECTIONS_PATH.read_text(encoding="utf-8"))
    by_slug = {x["slug"]: x for x in selections}

    # Global uniqueness across ALL manifests recursively, excluding our target slugs
    used: set[str] = set()
    for mf in HIGHRES_ROOT.rglob("manifest.json"):
        data = json.loads(mf.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            continue
        for it in data:
            if mf.parent.name == "foreign-policy-countries" and it.get("slug") in TARGETS:
                continue
            cf = (it.get("commons_file") or "").replace(" ", "_").lower()
            if cf:
                used.add(cf)

    logger.info(f"Overhauling {len(TARGETS)} Global South spreads (excluding {len(used)} already-used Commons files).")

    replaced: List[str] = []
    missed: List[str] = []
    failed_dl: List[str] = []

    for idx, (slug, queries) in enumerate(TARGETS.items(), 1):
        if slug not in by_slug:
            logger.error(f"Unknown slug: {slug}")
            missed.append(slug)
            continue

        found = find_for_slug(slug, queries, used)
        if not found:
            logger.error(f"[{idx}/{len(TARGETS)}] MISS {slug} ({queries})")
            missed.append(slug)
            continue

        tier, sc, info = found
        used.add(info["commons_file"].replace(" ", "_").lower())

        try:
            raw = download_bytes(info["thumb_url"] or info["orig_url"])
            hp = HR_DIR / f"{slug}.jpg"
            dp = DISP_DIR / f"{slug}.jpg"
            with Image.open(io.BytesIO(raw)) as big:
                big = ImageOps.exif_transpose(big).convert("RGB")
                if max(big.size) > 2200:
                    big.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
                big.save(hp, format="JPEG", quality=88, optimize=True, progressive=True)
                fitted = ImageOps.fit(big, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
                fitted.save(dp, format="JPEG", quality=84, optimize=True, progressive=True)
        except Exception as e:
            logger.error(f"[{idx}/{len(TARGETS)}] DL FAIL {slug}: {e}")
            failed_dl.append(f"{slug}: {e}")
            continue

        it = by_slug[slug]
        it["commons_file"] = info["commons_file"]
        it["width"], it["height"] = info["width"], info["height"]
        it["thumb_url"], it["orig_url"] = info["thumb_url"], info["orig_url"]
        it["artist"], it["license"], it["source_url"] = info["artist"], info["license"], info["source_url"]
        it["centering"] = [0.5, 0.5]
        it["alt"] = re.sub(r"^File:|\.[A-Za-z0-9]+$", "", info["commons_file"]).replace("_", " ").strip()[:120] + f" ({it['display_name']})"
        it["tier"] = tier
        it["score"] = sc
        replaced.append(slug)
        logger.info(f"[{idx}/{len(TARGETS)}] {tier:7s} s={sc:3d} {slug:32s} -> {info['commons_file']}")
        time.sleep(0.18)

    # Save updated selections & manifest
    ordered = sorted(by_slug.values(), key=lambda x: x["doc_rel"])
    SELECTIONS_PATH.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")

    man = []
    for it in ordered:
        sl = it["slug"]
        hp, dp = HR_DIR / f"{sl}.jpg", DISP_DIR / f"{sl}.jpg"
        with Image.open(hp) as im:
            ow, oh = im.size
        man.append({
            "slug": sl,
            "doc_rel": it["doc_rel"],
            "commons_file": it["commons_file"],
            "orig_width": ow,
            "orig_height": oh,
            "orig_bytes": hp.stat().st_size,
            "display_width": DISPLAY_SIZE[0],
            "display_height": DISPLAY_SIZE[1],
            "display_bytes": dp.stat().st_size,
            "artist": it["artist"],
            "license": it["license"],
            "source_url": it["source_url"],
            "centering": it.get("centering", [0.5, 0.5]),
        })
    MANIFEST_PATH.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build labeled 6x6 QA contact sheets covering all replaced tiles
    tw, th, cols, rows, pad, lh = 220, 330, 6, 6, 10, 26
    per = cols * rows
    for s0 in range(0, len(replaced), per):
        chunk = replaced[s0 : s0 + per]
        snum = s0 // per + 1
        canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + lh) + (rows + 1) * pad), (244, 241, 232))
        draw = ImageDraw.Draw(canvas)
        for i, sl in enumerate(chunk):
            r, c = i // cols, i % cols
            x, y = pad + c * (tw + pad), pad + r * (th + lh + pad)
            with Image.open(DISP_DIR / f"{sl}.jpg") as im:
                canvas.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
            draw.rectangle([x, y + th, x + tw, y + th + lh], fill=(16, 43, 58))
            draw.text((x + 5, y + th + 6), f"{s0 + i + 1}. {by_slug[sl]['display_name'][:22]}", fill=(244, 241, 232))
        outp = SCRATCH_DIR / f"fp-dignity-sheet-{snum}.jpg"
        canvas.save(outp, format="JPEG", quality=82, optimize=True)
        logger.info(f"Wrote QA sheet {outp}")

    logger.info(f"Replaced: {len(replaced)}/{len(TARGETS)} | Missed: {len(missed)} | Failed DL: {len(failed_dl)}")
    if missed:
        print("MISSED:", missed)
    if failed_dl:
        print("FAILED DL:", failed_dl)


if __name__ == "__main__":
    main()
