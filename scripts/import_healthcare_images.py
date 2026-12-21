#!/usr/bin/env python3
"""Import high-resolution Healthcare photos from Wikimedia Commons
and generate crisp web-optimized portrait display versions (900x1350).

Outputs:
  - assets/highres/agenda/healthcare/<slug>.jpg       (original high-res masters)
  - assets/highres/agenda/healthcare/manifest.json    (credits, licenses, dimensions)
  - static/img/agenda/healthcare/<slug>.jpg           (900x1350 progressive JPEG display copy)
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageOps

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("import_healthcare_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "agenda" / "healthcare"
DISPLAY_DIR = ROOT / "static" / "img" / "agenda" / "healthcare"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

DISPLAY_SIZE = (900, 1350)

ASSETS: List[Dict[str, str]] = [
    {
        "slug": "healthcare-opener",
        "commons_file": "File:Bellevue_atrium.jpg",
    },
    {
        "slug": "universal-access-opener",
        "commons_file": "File:NIH Clinical Center South Entrance.jpg",
    },
    {
        "slug": "public-option",
        "commons_file": "File:Ochsner Medical Center, Main Campus complex, exterior, riverwards side, January 2023 - 01.jpg",
    },
    {
        "slug": "free-national-healthcare",
        "commons_file": "File:Corridor on the second level - NÄL hospital 3.jpg",
    },
    {
        "slug": "dental-care",
        "commons_file": "File:A dental chair in a dentist clinic in North Carolina, United States.jpg",
    },
    {
        "slug": "disease",
        "commons_file": "File:BSC with microscope.jpg",
    },
    {
        "slug": "life-extension",
        "commons_file": "File:Harvard Medical School Center for Bioethics Exterior, 2022.jpg",
    },
    {
        "slug": "behavioral-health-opener",
        "commons_file": "File:Park bench in Opal A. Daniels Neighborhood Park.jpg",
    },
    {
        "slug": "universal-mental-healthcare",
        "commons_file": "File:A typical examination room and exam table in a doctor's office. 01.jpg",
    },
    {
        "slug": "mental-health-crisis-response",
        "commons_file": "File:COVID-19 emergency ambulance.jpg",
    },
    {
        "slug": "treatment-in-prisons",
        "commons_file": "File:Interior of Cellblock Housing Death Row - Eastern State Penitentiary - Philadelphia - Pennsylvania.jpg",
    },
    {
        "slug": "economic-security-ubi",
        "commons_file": "File:Isham Park bench 1.jpg",
    },
    {
        "slug": "addiction-treatment",
        "commons_file": "File:Hospital Pharmacy.JPG",
    },
    {
        "slug": "school-based-mental-health",
        "commons_file": "File:Madison High School Library 05.jpg",
    },
    {
        "slug": "long-term-care",
        "commons_file": "File:Ashfield Nursing Home, Ashfield, Wetherby (25th August 2022).jpg",
    },
    {
        "slug": "wotc-recovery",
        "commons_file": "File:PalmercarpenterA.jpg",
    },
    {
        "slug": "behavioral-health-er",
        "commons_file": "File:FEMA_-_18213_-_Photograph_by_Robert_Kaufmann_taken_on_10-25-2005_in_Louisiana.jpg",
    },
    {
        "slug": "refocus-dea-fda",
        "commons_file": "File:US Navy 030819-N-9593R-078 A Navy hospital corpsman unwraps medication to replenish one of the hundreds of bins in the pharmacy at the National Naval Medical Center in Bethesda, Maryland.jpg",
    },
]


def _strip_html(val: str) -> str:
    if not val:
        return ""
    text = re.sub(r"<[^>]+>", " ", val)
    return re.sub(r"\s+", " ", text).strip()


def _fetch_json(url: str, retries: int = 3) -> Dict[str, Any]:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 2.0 * (attempt + 1)
            logger.warning(f"API retry {attempt + 1}: {e} (sleep {wait}s)")
            time.sleep(wait)
    return {}


def _download_bytes(url: str, retries: int = 3) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return resp.read()
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 2.5 * (attempt + 1)
            logger.warning(f"Download retry {attempt + 1} for {url[:80]}: {e} (sleep {wait}s)")
            time.sleep(wait)
    raise RuntimeError(f"Failed to download {url}")


def main() -> None:
    HIGHRES_DIR.mkdir(parents=True, exist_ok=True)
    DISPLAY_DIR.mkdir(parents=True, exist_ok=True)

    manifest: List[Dict[str, Any]] = []

    for item in ASSETS:
        slug = item["slug"]
        commons_file = item["commons_file"]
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

        if not (highres_path.exists() and highres_path.stat().st_size > 100_000):
            raw = _download_bytes(orig_url)
            highres_path.write_bytes(raw)
            logger.info(f"Downloaded high-res {slug}.jpg ({len(raw):,} bytes)")
            time.sleep(0.35)
        else:
            logger.info(f"Reusing existing high-res {slug}.jpg ({highres_path.stat().st_size:,} bytes)")

        with Image.open(highres_path) as im:
            im = ImageOps.exif_transpose(im)
            orig_w, orig_h = im.size
            if im.mode != "RGB":
                im = im.convert("RGB")
            fitted = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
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
