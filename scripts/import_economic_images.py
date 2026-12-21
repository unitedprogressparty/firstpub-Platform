#!/usr/bin/env python3
"""Import high-resolution, symbolic real Economic Policy photos from Wikimedia Commons / NASA
and generate crisp web-optimized portrait display versions (900x1350).

Outputs:
  - assets/highres/agenda/economic/<slug>.jpg       (original high-res masters)
  - assets/highres/agenda/economic/manifest.json    (credits, licenses, dimensions)
  - static/img/agenda/economic/<slug>.jpg           (900x1350 progressive JPEG display copy)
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
logger = logging.getLogger("import_economic_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "agenda" / "economic"
DISPLAY_DIR = ROOT / "static" / "img" / "agenda" / "economic"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

DISPLAY_SIZE = (900, 1350)

ASSETS: List[Dict[str, Any]] = [
    {"slug": "economic-opener", "commons_file": "File:City Lights of Asia and Middle East 2016.png"},
    {"slug": "income-inequality-opener", "commons_file": "File:Contrasts of Rio de Janeiro - Rocinha, Ipanema, and Mountains at Sunrise.jpg"},
    {"slug": "progressive-tax-code", "commons_file": "File:Terrace field yunnan china denoised.jpg"},
    {"slug": "establish-ubi", "commons_file": "File:Itaipu spillway 4111 filtered.jpg"},
    {"slug": "surplus-extraction", "commons_file": "File:Mina de Chuquicamata, Calama, Chile, 2016-02-01, DD 110-112 PAN.JPG"},
    {"slug": "labor-opener", "commons_file": "File:Tower and cables of the Golden Gate bridge in San Francisco 64.jpg"},
    {"slug": "jobs-programs", "commons_file": "File:Hoover Dam Main Turbine Hall.jpg"},
    {"slug": "job-training", "commons_file": "File:Folklore Furnace.jpg", "centering": (0.85, 0.5)},
    {"slug": "reduce-protectionism", "commons_file": "File:Vallarpadam Container terminal at night IMG 20260505 191934770.jpg"},
    {"slug": "worker-protections-opener", "commons_file": "File:Ironwork detail of the Iron Bridge - geograph.org.uk - 8402797.jpg"},
    {"slug": "unions", "commons_file": "File:Display of Golden Gate Bridge cable cross-section, May 2006.jpg"},
    {"slug": "minimum-wage", "commons_file": "File:Storm Surge at Newhaven Lighthouse, East Sussex, UK.jpg"},
    {"slug": "child-protections", "commons_file": "File:Plantings behind Palm House, Kew Gardens.jpg"},
    {"slug": "pto-safety", "commons_file": "File:Lake Sylvester during the sunrise, Kahurangi, New Zealand.jpg"},
    {"slug": "housing-opener", "commons_file": "File:Barcelona Eixample & Gràcia cityscape from Montjuïc 2026-08-14.jpg"},
    {"slug": "smart-densification", "commons_file": "File:Parco Biblioteca degli alberi.jpg"},
    {"slug": "upzone-resource-land", "commons_file": "File:Lauterbrunnen Valley after sunset.jpg"},
    {"slug": "federal-lands", "commons_file": "File:Salt Lake City Wasatch Mountains.png"},
    {"slug": "eliminate-landowner-subsidies", "commons_file": "File:Dodger Stadium Parking Lot (Full).jpg"},
    {"slug": "expand-public-housing", "commons_file": "File:Döbling (Wien) - Karl-Marx-Hof.JPG"},
    {"slug": "shall-issue-permitting", "commons_file": "File:Calgary sunset with crane (24950805163).jpg", "centering": (0.15, 0.5)},
    {"slug": "food-insecurity-opener", "commons_file": "File:Sunset-over-the-wheat-field-featured.jpg"},
    {"slug": "agricultural-subsidies", "commons_file": "File:Crop circles along the Columbia, Washington, USA.jpg"},
    {"slug": "encourage-advancements", "commons_file": "File:IFarm.fi Vertical farm Finland.jpg"},
    {"slug": "sustainable-farming", "commons_file": "File:NRCSWA84001 - Washington (6775)(NRCS Photo Gallery).jpg"},
    {"slug": "regenerative-soil-health", "commons_file": "File:Mosses, Lichens, and Grasses sparkle on the forest floor in Lac La Hache Provincial Park.png"},
    {"slug": "sustainable-extraction-opener", "commons_file": "File:Intrepid Potash evaporation pond, Moab.jpg"},
    {"slug": "mineral", "commons_file": "File:Pyrite - Huanzala mine, Huallanca, Bolognesi, Ancash, Peru.jpg"},
    {"slug": "ocean", "commons_file": "File:Coral Outcrop Flynn Reef.jpg"},
    {"slug": "gas", "commons_file": "File:Offshore wind farms photographed at the Port of Noshiro, at sunset 20220728.jpg", "centering": (0.18, 0.5)},
    {"slug": "finance-opener", "commons_file": "File:Prism flat rainbow (cropped).jpg"},
    {"slug": "national-debt", "commons_file": "File:Yarm-Viaduct-Stone-Arch-Southern.jpg"},
    {"slug": "interest-rates", "commons_file": "File:Hyper-radiant Fresnel Lens.jpg"},
    {"slug": "social-security", "commons_file": "File:Giant sequoias in Sequoia National Park 2013.jpg"},
    {"slug": "inflation", "commons_file": "File:Pāhoehoe Lava flow.JPG"},
    {"slug": "federal-reserve", "commons_file": "File:Foucault's gyroscope.jpg"},
    {"slug": "infrastructure-opener", "commons_file": "File:Highway interchange at night (35517755855).jpg"},
    {"slug": "transportation", "commons_file": "File:Sunset Takes Me Home (142095889).jpeg"},
    {"slug": "no-public-stadiums", "commons_file": "File:Allianz arena at night Richard Bartz.jpg", "centering": (0.28, 0.5)},
    {"slug": "supergrid", "commons_file": "File:Transmission towers and lines at sunset in East Texas.jpg", "centering": (0.22, 0.5)},
    {"slug": "regional-disparities", "commons_file": "File:North America night.jpg"},
    {"slug": "care-economy", "commons_file": "File:Playground 2958.jpg"},
    {"slug": "tax-loopholes", "commons_file": "File:Bank safe Lisbon October 2014-1a.jpg"},
    {"slug": "consumer-antitrust", "commons_file": "File:ΜA791KC die.jpg"},
    {"slug": "insurance-crisis", "commons_file": "File:Cyclone Catarina from the ISS on March 26 2004.JPG"},
    {"slug": "private-equity", "commons_file": "File:New York Stock Exchange August 2017 04.jpg"},
    {"slug": "crypto-postal-banking", "commons_file": "File:PO boxes at the historic Chico Post Office (2024)-L1005460.jpg"},
    {"slug": "broadband", "commons_file": "File:Red optical fibers.jpg"},
    {"slug": "data-centers", "commons_file": "File:Virginia Tech - data center.jpg"},
    {"slug": "state-capacity", "commons_file": "File:Hoover Dam, Nevada (Arizona-Nevada, USA) -- 2012 -- 6125.jpg"},
    {"slug": "domestic-manufacturing", "commons_file": "File:Wafer 20110212.jpg"},
]

RETRY_BACKOFFS = (3.0, 6.0, 12.0)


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
            and highres_path.stat().st_size > 100_000
            and display_path.exists()
            and display_path.stat().st_size > 20_000
        ):
            logger.info(f"Keeping verified {slug}.jpg")
        else:
            raw = _download_bytes(orig_url)
            highres_path.write_bytes(raw)
            logger.info(f"Downloaded high-res {slug}.jpg ({len(raw):,} bytes)")
            time.sleep(0.6)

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
        logger.info(
            f"Generated display {slug}.jpg: {orig_w}x{orig_h} ({orig_bytes/1024:.0f} KB) -> "
            f"{disp_w}x{disp_h} ({disp_bytes/1024:.0f} KB)"
        )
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
