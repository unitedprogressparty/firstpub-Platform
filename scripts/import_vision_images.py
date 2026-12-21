#!/usr/bin/env python3
"""Import symbolic high-resolution photography for Vision for Progress
and generate crisp 900x1350 progressive JPEG portrait display copies.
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
logger = logging.getLogger("import_vision_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "vision"
DISPLAY_DIR = ROOT / "static" / "img" / "vision"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (3.0, 6.0, 12.0)
MAX_MASTER_BYTES = 40 * 1024 * 1024  # Cap giant telescope masters cleanly for git

ASSETS: List[Dict[str, Any]] = [
    {
        "slug": "vision-opener",
        "commons_file": "File:NASA Earthrise AS08-14-2383 Apollo 8 1968-12-24.jpg",
        "centering": (0.62, 0.50),
    },
    {
        "slug": "vision-economic",
        "commons_file": "File:Waxlake 2014298 lrg.jpg",
        "centering": (0.52, 0.50),
    },
    {
        "slug": "vision-social",
        "commons_file": "File:Double Rainbow over Mid-City New Orleans, 2018.jpg",
        "centering": (0.48, 0.45),
    },
    {
        "slug": "vision-environmental",
        "commons_file": "File:Sunrise from ISS 5.jpg",
        "centering": (0.43, 0.50),
    },
    {
        "slug": "vision-political-philosophy",
        "commons_file": "File:Iowa State Capitol Rotunda.jpg",
        "centering": (0.50, 0.50),
    },
    {
        "slug": "vision-personal-notes",
        "commons_file": "File:Webb's First Deep Field.jpg",
        "centering": (0.50, 0.50),
    },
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
            and highres_path.stat().st_size > 100_000
            and display_path.exists()
            and display_path.stat().st_size > 20_000
        ):
            logger.info(f"Keeping verified {slug}.jpg")
        else:
            raw = _download_bytes(orig_url)
            if len(raw) > MAX_MASTER_BYTES:
                logger.info(f"Master {slug} is {len(raw)/1024/1024:.1f} MB > 40 MB; saving crisp 2400px-wide JPEG master")
                with Image.open(io.BytesIO(raw)) as big:
                    big = ImageOps.exif_transpose(big).convert("RGB")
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
        logger.info(f"Generated display {slug}.jpg: {orig_w}x{orig_h} ({orig_bytes/1024:.0f} KB) -> {disp_w}x{disp_h} ({disp_bytes/1024:.0f} KB)")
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
