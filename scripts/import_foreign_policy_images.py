#!/usr/bin/env python3
"""Import 52 visually screened, unique high-resolution photographs for the
thematic Foreign Policy pages and generate crisp 900x1350 progressive JPEG
portrait display copies.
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
from typing import Any, Dict, List

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("import_foreign_policy_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "foreign-policy"
DISPLAY_DIR = ROOT / "static" / "img" / "foreign-policy"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (3.0, 6.0, 12.0)
MAX_MASTER_BYTES = 40 * 1024 * 1024

ASSETS: List[Dict[str, Any]] = [
    {"slug": "fp-opener", "commons_file": "File:Image of aurora at night from the ISS 04.jpg"},
    {"slug": "fp-rebuilding-trust", "commons_file": "File:Finnish Flag-Raising Ceremony at NATO Headquarters (52807658997).jpg"},
    {"slug": "fp-philosophy-vision", "commons_file": "File:Armillary sphere-BHM 2094c-P6141299-gradient.jpg"},
    {"slug": "fp-military-opener", "commons_file": "File:USS John S McCain South China Sea 1.JPG"},
    {"slug": "fp-honor-military", "commons_file": "File:Sapphire Cherry Blossom Cemetery - HDR (19497274363).jpg"},
    {"slug": "fp-nuclear-proliferation", "commons_file": "File:Atomic Bomb Dome and Motoyaso River, Hiroshima, Northwest view 20190417 1.jpg", "centering": (0.35, 0.50)},
    {"slug": "fp-cyber-warfare", "commons_file": "File:RibbonCutout1.jpg"},
    {"slug": "fp-economic-opener", "commons_file": "File:Panama Canal Miraflores Locks.jpg"},
    {"slug": "fp-foreign-land", "commons_file": "File:Sutton on Sea and adjacent farmland, aerial 2026 - geograph.org.uk - 8304953.jpg"},
    {"slug": "fp-trade-agreements", "commons_file": "File:Port of Oakland.jpg"},
    {"slug": "fp-economic-imbalances", "commons_file": "File:Letter balance.jpg"},
    {"slug": "fp-debt-opener", "commons_file": "File:Millau Viaduct (2724132217).jpg"},
    {"slug": "fp-competing-china", "commons_file": "File:Precision Wafer Processing in a Cleanroom.png"},
    {"slug": "fp-energy-security", "commons_file": "File:Westermost Rough wind farm from Barmston beach.jpg"},
    {"slug": "fp-supply-chains", "commons_file": "File:CN Chappell Yard in Saskatoon.jpg"},
    {"slug": "fp-development-assistance", "commons_file": "File:Water pump in Village from Rwanda.jpg"},
    {"slug": "fp-intellectual-property", "commons_file": "File:AstraZeneca COVID-19 vaccine vials (4ml).jpg"},
    {"slug": "fp-tax-competition", "commons_file": "File:Panorama von Monaco-La Turbie.jpg"},
    {"slug": "fp-economic-sanctions", "commons_file": "File:Military laser experiment.jpg", "centering": (0.40, 0.50)},
    {"slug": "fp-global-poverty", "commons_file": "File:Mumbai 03-2016 50 Dharavi near Mahim Junction.jpg"},
    {"slug": "fp-space-governance", "commons_file": "File:Tracy Caldwell Dyson in Cupola ISS.jpg", "centering": (0.72, 0.50)},
    {"slug": "fp-ocean-opener", "commons_file": "File:Kelp forest at Strawberry Rocks PC013138.jpg"},
    {"slug": "fp-fishing-waters", "commons_file": "File:Aerial View of Great Barrier Reef (Ank Kumar) 09.jpg"},
    {"slug": "fp-political-opener", "commons_file": "File:RIAN archive 828797 Mikhail Gorbachev addressing UN General Assembly session.jpg"},
    {"slug": "fp-democracy-human-rights", "commons_file": "File:Hong Kong Demonstration 20200604 Victoria Park-1.jpg"},
    {"slug": "fp-ending-wars", "commons_file": "File:Corroded iron tank in abandoned mine on White Island.jpg"},
    {"slug": "fp-preventing-wars", "commons_file": "File:Geneva Wilson Globe.jpg"},
    {"slug": "fp-intl-institutions", "commons_file": "File:La haye palais paix jardin face.JPG", "centering": (0.36, 0.50)},
    {"slug": "fp-security", "commons_file": "File:Navy-Radome.jpg"},
    {"slug": "fp-cybersecurity", "commons_file": "File:Fujikura optic fiber at Science Museum.jpg"},
    {"slug": "fp-intl-law", "commons_file": "File:Peace Palace dome.jpg"},
    {"slug": "fp-soft-power", "commons_file": "File:Musikverein, Viena, Austria, 2020-01-31, DD 170-172 HDR.jpg"},
    {"slug": "fp-authoritarianism", "commons_file": "File:Interior of the Reichstag dome 2015 2.jpg"},
    {"slug": "fp-urbanization", "commons_file": "File:Oasia Hotel Downtown, Singapore - Facade A (2019).jpg"},
    {"slug": "fp-anti-appeasement", "commons_file": "File:Isla de Mouro, waves crashing over lighthouse.jpg", "centering": (0.45, 0.50)},
    {"slug": "fp-social-opener", "commons_file": "File:North America from low orbiting satellite Suomi NPP.jpg"},
    {"slug": "fp-climate-change", "commons_file": "File:Trekking at Perito Moreno Glacier.jpg"},
    {"slug": "fp-water-management", "commons_file": "File:The Waimakariri River from the air, 17 April 2026.jpg"},
    {"slug": "fp-deforestation", "commons_file": "File:CSIRO ScienceImage 1336 Rainforest Canopy.jpg"},
    {"slug": "fp-food-security", "commons_file": "File:Longsheng Rice Terraces November 2017 014.jpg"},
    {"slug": "fp-pollution", "commons_file": "File:Morning light. - Flickr - simon berger.jpg", "centering": (0.16, 0.50)},
    {"slug": "fp-demographics", "commons_file": "File:Father Adam Studziński Square, Old Town, bird's eye view 2025, Kraków, Poland.jpg"},
    {"slug": "fp-global-health", "commons_file": "File:Pfizer-BioNTech COVID-19 vaccine (2021) G.jpg"},
    {"slug": "fp-migration", "commons_file": "File:Lamprotornis hildebrandti -Tanzania-8-2c.jpg"},
    {"slug": "fp-gender-equality", "commons_file": "File:Blue way.jpg"},
    {"slug": "fp-minority-freedom", "commons_file": "File:2018-09-22 Iran, Shiraz, Nasir al-Mulk Mosque (winter prayer hall) (2).jpg"},
    {"slug": "fp-indigenous-rights", "commons_file": "File:Beech Forest (AU), Great Otway National Park, Californian Redwoods -- 2019 -- 1404.jpg"},
    {"slug": "fp-health-disparities", "commons_file": "File:SINA Mobile Clinic at Dawood Chali.jpg"},
    {"slug": "fp-clean-energy", "commons_file": "File:Ivanpah Solar Electric Generating System Tower.jpg"},
    {"slug": "fp-emerging-tech", "commons_file": "File:Dilution Fridge with Quantum Processors Enclosed 008 8K.png"},
    {"slug": "fp-regional-integration", "commons_file": "File:Oresund Bridge at sunset - 2018.jpg"},
    {"slug": "fp-drug-policy", "commons_file": "File:Стаклењак, Ботаничка башта Јевремовац (greenhouse Jevremovac Botanical Garden, Belgrade, Serbia).jpg"},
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
            with urllib.request.urlopen(req, timeout=180) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download HTTP {e.code} retry {attempt + 1} (sleep {wait}s)")
            time.sleep(wait)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download retry {attempt + 1}: {e} (sleep {wait}s)")
            time.sleep(wait)
    raise RuntimeError(f"Failed to download {url}")


def main() -> None:
    HIGHRES_DIR.mkdir(parents=True, exist_ok=True)
    DISPLAY_DIR.mkdir(parents=True, exist_ok=True)

    prev_by_slug: Dict[str, str] = {}
    if MANIFEST_PATH.exists():
        try:
            for prev in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                prev_by_slug[prev["slug"]] = prev.get("commons_file", "")
        except Exception:
            pass

    manifest: List[Dict[str, Any]] = []
    for item in ASSETS:
        slug = item["slug"]
        commons_file = item["commons_file"]
        centering = tuple(item.get("centering", (0.5, 0.5)))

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

        highres_path = HIGHRES_DIR / f"{slug}.jpg"
        display_path = DISPLAY_DIR / f"{slug}.jpg"

        if (
            prev_by_slug.get(slug) == commons_file
            and highres_path.exists()
            and highres_path.stat().st_size > 50_000
            and display_path.exists()
            and display_path.stat().st_size > 15_000
        ):
            logger.info(f"Keeping verified {slug}.jpg")
        else:
            raw = _download_bytes(orig_url)
            is_png = commons_file.lower().endswith(".png")
            if len(raw) > MAX_MASTER_BYTES or is_png:
                with Image.open(io.BytesIO(raw)) as big:
                    big = ImageOps.exif_transpose(big).convert("RGB")
                    if len(raw) > MAX_MASTER_BYTES:
                        logger.info(f"Master {slug} is {len(raw)/1024/1024:.1f} MB > 40 MB; resizing master to 2400px JPEG")
                        big.thumbnail((2400, 4200), Image.Resampling.LANCZOS)
                    big.save(highres_path, format="JPEG", quality=92, optimize=True, progressive=True)
            else:
                highres_path.write_bytes(raw)
            logger.info(f"Saved high-res {slug}.jpg ({highres_path.stat().st_size:,} bytes)")
            time.sleep(0.5)

        with Image.open(highres_path) as im:
            im = ImageOps.exif_transpose(im)
            orig_w, orig_h = im.size
            if im.mode != "RGB":
                im = im.convert("RGB")
            fitted = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=centering)
            fitted.save(display_path, format="JPEG", quality=85, optimize=True, progressive=True)
            disp_w, disp_h = fitted.size

        disp_bytes = display_path.stat().st_size
        orig_bytes = highres_path.stat().st_size
        logger.info(f"Generated {slug}.jpg: {orig_w}x{orig_h} ({orig_bytes/1024:.0f} KB) -> {disp_w}x{disp_h} ({disp_bytes/1024:.0f} KB)")
        manifest.append(
            {
                "slug": slug,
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
        )

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote manifest with {len(manifest)} entries to {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
