#!/usr/bin/env python3
"""Import high-resolution real photography for all remaining Domestic Agenda pages
(Domestic Agenda opener, 5 cross-section new pages, and 41 Social Policy pages)
and generate crisp 900x1350 progressive JPEG portrait display copies.
"""

from __future__ import annotations

import html
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("import_remaining_agenda_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_BASE = ROOT / "assets" / "highres" / "agenda"
DISPLAY_BASE = ROOT / "static" / "img" / "agenda"
REMAINING_MANIFEST = HIGHRES_BASE / "remaining_manifest.json"
SOCIAL_MANIFEST = HIGHRES_BASE / "social" / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (3.0, 6.0, 12.0)

# section="" means directly under agenda/
ASSETS: List[Dict[str, Any]] = [
    # 1 main opener + 5 cross-section new pages
    {"section": "", "slug": "domestic-agenda-opener", "commons_file": "File:Sunrise at the United States Capitol (50668065918).jpg"},
    {"section": "environmental", "slug": "water-pfas", "commons_file": "File:Horseshoe Bend 13 February 2023.jpg"},
    {"section": "political-reform", "slug": "civil-service", "commons_file": "File:LOC Main Reading Room Highsmith.jpg"},
    {"section": "technology", "slug": "social-media-gambling", "commons_file": "File:Las Vegas (Nevada, USA), The Strip -- 2012 -- 6232.jpg"},
    {"section": "technology", "slug": "domestic-surveillance", "commons_file": "File:Security camera, September 2018.jpg"},
    {"section": "healthcare", "slug": "public-pharma", "commons_file": "File:Pharmacie in Paulista Avenue.jpg"},
    # 41 Social Policy pages
    {"section": "social", "slug": "social-opener", "commons_file": "File:Statue of Liberty, NY.jpg"},
    {"section": "social", "slug": "civil-rights-opener", "commons_file": "File:Martin Luther King memorial during Allt ljus på Uppsala 2008-11-15.jpg"},
    {"section": "social", "slug": "equal-protection", "commons_file": "File:Stained glass window in the Saint Antony church in St. Ulrich in Gröden.jpg"},
    {"section": "social", "slug": "social-voting-rights", "commons_file": "File:Exterior of the Independence Hall, Aug 2019.jpg"},
    {"section": "social", "slug": "lgbtq", "commons_file": "File:Lincoln Center during pride at dusk (93381p).jpg"},
    {"section": "social", "slug": "womens-rights-opener", "commons_file": "File:Equal Suffrage League of Richmond, Va., February 1915.jpg"},
    {"section": "social", "slug": "bodily-autonomy", "commons_file": "File:Lotus flower (978659).jpg"},
    {"section": "social", "slug": "gender-based-violence", "commons_file": "File:Four candles in dark.jpg"},
    {"section": "social", "slug": "pay-inequality", "commons_file": "File:Statue der Justitia (Burgdorf).jpg"},
    {"section": "social", "slug": "gender-based-violence-v2", "commons_file": "File:Chicago Harbor Lighthouse (222274019).jpeg"},
    {"section": "social", "slug": "disability-rights", "commons_file": "File:Solomon R. Guggenheim Museum skylight.jpg"},
    {"section": "social", "slug": "racial-justice", "commons_file": "File:Smithsonian-nmaahc-outside-20160720.jpg"},
    {"section": "social", "slug": "immigration-reform", "commons_file": "File:Ellis island air photo.jpg"},
    {"section": "social", "slug": "end-homelessness", "commons_file": "File:Painted Ladies San Francisco January 2013 panorama 2.jpg"},
    {"section": "social", "slug": "criminal-justice-opener", "commons_file": "File:Panorama of United States Supreme Court Building at Dusk.jpg"},
    {"section": "social", "slug": "overhaul-police", "commons_file": "File:Red and Blue Lights - BLM 4th Precinct Minneapolis Police (23493416345).jpg"},
    {"section": "social", "slug": "end-mass-incarceration", "commons_file": "File:'Lion Gate' to the Walled Garden of Parham House, West Sussex, England.jpg"},
    {"section": "social", "slug": "promote-rehabilitation", "commons_file": "File:NRCS-EQIP-Longleaf and Loblolly Pines Thrive with Prescribed Burns at Poarch Band's Forest (20140405-OC-LSC-1445).jpg"},
    {"section": "social", "slug": "sentencing-title18", "commons_file": "File:Long Room Interior, Trinity College Dublin, Ireland - Diliff.jpg"},
    {"section": "social", "slug": "gun-violence-schools", "commons_file": "File:Cornell University Arts Quad view, Ithaca, NY 07.jpg"},
    {"section": "social", "slug": "education-opener", "commons_file": "File:NYC Public Library Research Room Jan 2006-1- 3.jpg"},
    {"section": "social", "slug": "tuition-free-college", "commons_file": "File:Rotunda UVa from the south east.jpg"},
    {"section": "social", "slug": "universal-school", "commons_file": "File:Colouring pencils.jpg"},
    {"section": "social", "slug": "vouchers", "commons_file": "File:Har-Ber High School facade in Springdale, AR.jpg"},
    {"section": "social", "slug": "homeschool-vouchers", "commons_file": "File:Austria - Göttweig Abbey - 2015.jpg"},
    {"section": "social", "slug": "reduce-admin-bloat", "commons_file": "File:George-peabody-library.jpg"},
    {"section": "social", "slug": "falling-performance", "commons_file": "File:Manitoba Museum Planetarium.jpg"},
    {"section": "social", "slug": "student-debt", "commons_file": "File:Sunrise Along the Highway, AZ 7-31-13g (11501437853).jpg"},
    {"section": "social", "slug": "tax-exempt", "commons_file": "File:United States Treasury building 2023.jpg"},
    {"section": "social", "slug": "gun-rights-opener", "commons_file": "File:Concord Minute Man of 1775 SAAM-1991.193 1.jpg"},
    {"section": "social", "slug": "nationwide-gun-laws", "commons_file": "File:National Archives of the United States - Bill of Rights.jpg"},
    {"section": "social", "slug": "community-violence", "commons_file": "File:Tree at Columbus Park Refectory in the Austin neighborhood of Chicago, Illinois.jpg"},
    {"section": "social", "slug": "marijuana", "commons_file": "File:Complexity (255757059).jpeg"},
    {"section": "social", "slug": "animal-rights", "commons_file": "File:Dülmen, Merfeld, Dülmener Wildpferde in der Wildbahn -- 2016 -- 4740.jpg"},
    {"section": "social", "slug": "corruption-opener", "commons_file": "File:Capitol at Dusk 2.jpg"},
    {"section": "social", "slug": "corruption-govt", "commons_file": "File:Washington Monument night reflection.jpg"},
    {"section": "social", "slug": "corruption-biz-edu", "commons_file": "File:One World Trade Center, Financial District, Manhattan, New York.jpg"},
    {"section": "social", "slug": "legal-bribes", "commons_file": "File:This is a stack of gold coins.jpg"},
    {"section": "social", "slug": "veterans", "commons_file": "File:Vietnam Veterans Memorial reflection in low light.jpg"},
    {"section": "social", "slug": "local-journalism", "commons_file": "File:HPNL Microfilm Stacks (7407982868).jpg"},
    {"section": "social", "slug": "national-service", "commons_file": "File:Sunrise at Yosemite (Unsplash).jpg"},
]


def _strip_html(val: str) -> str:
    if not val:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", val))
    return re.sub(r"\s+", " ", text).strip()


def _fetch_json(url: str, retries: int = 4) -> Dict[str, Any]:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"API HTTP {e.code} retry {attempt + 1} (sleep {wait}s)")
            time.sleep(wait)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"API retry {attempt + 1}: {e} (sleep {wait}s)")
            time.sleep(wait)
    return {}


def _download_bytes(url: str, retries: int = 4) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download HTTP {e.code} retry {attempt + 1} for {url[:80]} (sleep {wait}s)")
            time.sleep(wait)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download retry {attempt + 1} for {url[:80]}: {e} (sleep {wait}s)")
            time.sleep(wait)
    raise RuntimeError(f"Failed to download {url}")


def main() -> None:
    prev_by_key: Dict[str, str] = {}
    if REMAINING_MANIFEST.exists():
        try:
            for prev in json.loads(REMAINING_MANIFEST.read_text(encoding="utf-8")):
                prev_by_key[f"{prev.get('section', '')}/{prev['slug']}"] = prev.get("commons_file", "")
        except Exception:
            pass

    manifest: List[Dict[str, Any]] = []
    social_entries: List[Dict[str, Any]] = []

    for item in ASSETS:
        section = item["section"]
        slug = item["slug"]
        commons_file = item["commons_file"]
        centering = tuple(item.get("centering", (0.5, 0.5)))

        hr_dir = HIGHRES_BASE / section if section else HIGHRES_BASE
        disp_dir = DISPLAY_BASE / section if section else DISPLAY_BASE
        hr_dir.mkdir(parents=True, exist_ok=True)
        disp_dir.mkdir(parents=True, exist_ok=True)

        params = {
            "action": "query",
            "titles": commons_file,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "format": "json",
        }
        data = _fetch_json(f"{COMMONS_API}?{urllib.parse.urlencode(params)}")
        pg = next(iter((data.get("query") or {}).get("pages", {}).values()), {})
        ii_list = pg.get("imageinfo") or []
        if not ii_list:
            raise RuntimeError(f"Commons file not found: {commons_file}")
        ii = ii_list[0]

        orig_url = ii["url"]
        extmeta = ii.get("extmetadata") or {}
        artist = _strip_html((extmeta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor"
        if len(artist) > 100:
            artist = artist[:97].rstrip() + "..."
        lic = _strip_html((extmeta.get("LicenseShortName") or {}).get("value", "")) or "Free license"
        desc_url = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(commons_file.replace(' ', '_'))}"

        highres_path = hr_dir / f"{slug}.jpg"
        display_path = disp_dir / f"{slug}.jpg"
        key = f"{section}/{slug}"

        if (
            prev_by_key.get(key) == commons_file
            and highres_path.exists()
            and highres_path.stat().st_size > 100_000
            and display_path.exists()
            and display_path.stat().st_size > 20_000
        ):
            logger.info(f"Keeping verified {key}.jpg")
        else:
            raw = _download_bytes(orig_url)
            highres_path.write_bytes(raw)
            logger.info(f"Downloaded high-res {key}.jpg ({len(raw):,} bytes)")
            time.sleep(0.5)

        with Image.open(highres_path) as im:
            im = ImageOps.exif_transpose(im)
            orig_w, orig_h = im.size
            if im.mode != "RGB":
                im = im.convert("RGB")
            fitted = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=centering)
            fitted.save(display_path, format="JPEG", quality=84, optimize=True, progressive=True)
            disp_w, disp_h = fitted.size

        disp_bytes = display_path.stat().st_size
        orig_bytes = highres_path.stat().st_size
        web_path = f"/img/agenda/{section}/{slug}.jpg" if section else f"/img/agenda/{slug}.jpg"
        logger.info(
            f"Generated display {web_path}: {orig_w}x{orig_h} ({orig_bytes/1024:.0f} KB) -> "
            f"{disp_w}x{disp_h} ({disp_bytes/1024:.0f} KB)"
        )
        entry = {
            "section": section,
            "slug": slug,
            "web_path": web_path,
            "commons_file": commons_file,
            "orig_width": orig_w,
            "orig_height": orig_h,
            "orig_bytes": orig_bytes,
            "display_width": disp_w,
            "display_height": disp_h,
            "display_bytes": disp_bytes,
            "artist": artist,
            "license": lic,
            "source_url": desc_url,
        }
        manifest.append(entry)
        if section == "social":
            social_entries.append(entry)

    REMAINING_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    SOCIAL_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    SOCIAL_MANIFEST.write_text(json.dumps(social_entries, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote {len(manifest)} entries to {REMAINING_MANIFEST} and {len(social_entries)} to {SOCIAL_MANIFEST}")


if __name__ == "__main__":
    main()
