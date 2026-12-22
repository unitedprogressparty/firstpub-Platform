#!/usr/bin/env python3
"""Import 33 visually screened, unique high-resolution photographs for the
Oligarchy & Corporate Power section and generate crisp 900x1350 progressive
JPEG portrait display copies.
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
logger = logging.getLogger("import_oligarchy_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "oligarchy"
DISPLAY_DIR = ROOT / "static" / "img" / "oligarchy"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (3.0, 6.0, 12.0)
MAX_MASTER_BYTES = 40 * 1024 * 1024

ASSETS: List[Dict[str, Any]] = [
    {"slug": "olig-opener", "commons_file": "File:Wall Street by Paul Strand, 1915.jpg"},
    {"slug": "olig-billionaires-opener", "commons_file": "File:Luxury yacht, Lipari Islands, midnight, 2015-08-14.JPG"},
    {"slug": "olig-tech-oligarchs", "commons_file": "File:Aerial view of Apple Park dllu.jpg"},
    {"slug": "olig-wall-street-kings", "commons_file": "File:Das beleuchtete Sternenbanner am New York Stock Exchange - panoramio.jpg"},
    {"slug": "olig-retail-dynasties", "commons_file": "File:The Breakers Newport.jpg"},
    {"slug": "olig-fossil-media-barons", "commons_file": "File:Pumpjacks.JPG", "centering": (0.35, 0.50)},
    {"slug": "olig-extraction-mechanics", "commons_file": "File:Old Town Hall Bank Museum, vault door (21627676255).jpg"},
    {"slug": "olig-corps-opener", "commons_file": "File:Solow Building 2024.jpg"},
    {"slug": "olig-big-tech", "commons_file": "File:Servers in a Rack.jpg"},
    {"slug": "olig-healthcare-pharma", "commons_file": "File:Pills and medicines 01.jpg"},
    {"slug": "olig-fossil-chem-ag", "commons_file": "File:Blue hour fog over Preemraff oil refinery by Brofjorden.jpg"},
    {"slug": "olig-finance-retail-telecom", "commons_file": "File:Grocery Store Aisle, vermont.jpg"},
    {"slug": "olig-defense-rail", "commons_file": "File:66175 6O32 Margam to Dollands Moor (then to Broekman Group in Rotterdam, the Netherlands or to Myriad in Maubeuge France) (15158420279).jpg"},
    {"slug": "olig-sector-cartels", "commons_file": "File:Glen Canyon Dam and Bridge.JPG"},
    {"slug": "olig-tax-dodgers", "commons_file": "File:Wilmington Delaware skyline.jpg"},
    {"slug": "olig-pe-opener", "commons_file": "File:Battery Park City New York January 2018 002.jpg"},
    {"slug": "olig-corporate-landlords", "commons_file": "File:Banlieue suburban Quebec.jpg"},
    {"slug": "olig-hospital-stripping", "commons_file": "File:Sanfine International Hospital Ward 01.jpg"},
    {"slug": "olig-lbo-looting", "commons_file": "File:Closed Storefronts at the Exton Square Mall.jpg"},
    {"slug": "olig-big-three", "commons_file": "File:Münster, LVM -- 2016 -- 0823.jpg"},
    {"slug": "olig-dark-money-opener", "commons_file": "File:Lincoln Memorial columns night.jpg"},
    {"slug": "olig-judicial-capture", "commons_file": "File:US Supreme Court.JPG"},
    {"slug": "olig-think-tanks", "commons_file": "File:Indiana Supreme Court Law Library rare books shelf.jpg"},
    {"slug": "olig-trade-lobbies", "commons_file": "File:Washington DC K at 17th street winter.JPG"},
    {"slug": "olig-mega-pacs", "commons_file": "File:1 US Dollar Note D85 2891 by Trisorn Triboon.jpg"},
    {"slug": "olig-media-opener", "commons_file": "File:WMTV Broadcast Tower - panoramio.jpg", "centering": (0.90, 0.50)},
    {"slug": "olig-broadcast-local", "commons_file": "File:BBC Kranji downlink and antennas.jpg"},
    {"slug": "olig-billionaire-papers", "commons_file": "File:Web-fed offset press printing newspapers.jpg"},
    {"slug": "olig-social-algorithms", "commons_file": "File:(2005) RaiNY (5692230870).jpg"},
    {"slug": "olig-police-carceral-opener", "commons_file": "File:A watchtower at the famous Guantanamo Bay prison camp, at dusk, January 2011 -a.jpg"},
    {"slug": "olig-police-unions", "commons_file": "File:Fort Meade Military Police during National Night Out 2026.jpg"},
    {"slug": "olig-private-prisons", "commons_file": "File:Guantanamo Cellblock, Camp Delta - 1.jpg"},
    {"slug": "olig-prison-telecom", "commons_file": "File:Payphone off the hook (34766704990).jpg"},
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
