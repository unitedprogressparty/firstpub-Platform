#!/usr/bin/env python3
"""Import high-resolution, vivid sci-fi / grand real Healthcare photos from Wikimedia Commons
and generate crisp web-optimized portrait display versions (900x1350).

Outputs:
  - assets/highres/agenda/healthcare/<slug>.jpg       (original high-res masters)
  - assets/highres/agenda/healthcare/manifest.json    (credits, licenses, dimensions)
  - static/img/agenda/healthcare/<slug>.jpg           (900x1350 progressive JPEG display copy)
"""

from __future__ import annotations

import html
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
        "commons_file": "File:National Synchrotron Light Source II interior overview.jpg",
    },
    {
        "slug": "universal-access-opener",
        "commons_file": "File:Australian Bragg Centre for Proton Therapy and Research in Adelaide (028A1260).jpg",
    },
    {
        "slug": "public-option",
        "commons_file": "File:Cristal de vitamina C con luz polarizada formando un molino.jpg",
    },
    {
        "slug": "free-national-healthcare",
        "commons_file": "File:Center for Brain Health gf 422.jpg",
    },
    {
        "slug": "dental-care",
        "commons_file": "File:Bismuth crystal macro.jpg",
    },
    {
        "slug": "disease",
        "commons_file": "File:Fluorescence microscopy of the oral cancer cells.jpg",
    },
    {
        "slug": "life-extension",
        "commons_file": "File:Microtubule binding domain fused with GFP-tag reveals microtubule network of HeLa cell line.jpg",
    },
    {
        "slug": "behavioral-health-opener",
        "commons_file": "File:Corte cerebro pez cebra visto con microscopio confocal.jpg",
    },
    {
        "slug": "universal-mental-healthcare",
        "commons_file": "File:Corte longitudinal cerebro pez cebra.jpg",
    },
    {
        "slug": "mental-health-crisis-response",
        "commons_file": "File:A Deep Breath.png",
    },
    {
        "slug": "treatment-in-prisons",
        "commons_file": "File:Alcatraz Windows - Flickr - Corey Leopold.jpg",
    },
    {
        "slug": "economic-security-ubi",
        "commons_file": "File:Aurora Borealis over Vancouver BC.jpg",
    },
    {
        "slug": "addiction-treatment",
        "commons_file": "File:Crystals of vitamin B6.jpg",
    },
    {
        "slug": "school-based-mental-health",
        "commons_file": "File:Light inside Sagrada Família.jpg",
    },
    {
        "slug": "long-term-care",
        "commons_file": "File:Bioluminescence of Omphalotus olearius from Lausanne, Switzerland.png",
    },
    {
        "slug": "wotc-recovery",
        "commons_file": "File:Welding Sparks (3843951412).jpg",
    },
    {
        "slug": "behavioral-health-er",
        "commons_file": "File:Mitotic LLC-PK1 cells, fluorescence microscopy (23700644352).jpg",
    },
    {
        "slug": "refocus-dea-fda",
        "commons_file": "File:Crystals of vitamin C.jpg",
    },
]


def _strip_html(val: str) -> str:
    if not val:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", val))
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
            time.sleep(0.25)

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
