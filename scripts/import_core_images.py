#!/usr/bin/env python3
"""Import 13 unique high-resolution photographs for the final core narrative
pages (4 top-level openers + 9 End Fascism essays) and generate crisp 900x1350
progressive JPEG portrait display copies.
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
logger = logging.getLogger("import_core_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "core"
DISPLAY_DIR = ROOT / "static" / "img" / "core"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (3.0, 6.0, 12.0)
MAX_MASTER_BYTES = 40 * 1024 * 1024

ASSETS: List[Dict[str, Any]] = [
    {"slug": "core-big-changes", "commons_file": "File:East Front of the U.S. Capitol at Sunrise (51871801028).jpg"},
    {"slug": "core-federal-budget", "commons_file": "File:U.S. Treasury Building and Albert Gallatin Statue.jpg"},
    {"slug": "core-existential-threats", "commons_file": "File:NASA Releases Images of 1st Notable Solar Flare of 2015 (16086588490).jpg"},
    {"slug": "core-party-comparison", "commons_file": "File:Trail Ridge Road, Rocky Mountains National Park 20110824 1.jpg"},
    {"slug": "core-end-fascism", "commons_file": "File:Independence Hall at Night.jpg"},
    {"slug": "core-post-mortem", "commons_file": "File:A picture of Sloss Furnace.jpg"},
    {"slug": "core-how-to-win", "commons_file": "File:Aerial view of marchers in the shadow of the Washington Monument.jpg"},
    {"slug": "core-urgent-priorities", "commons_file": "File:Capitol Dome 01.jpg"},
    {"slug": "core-reeducation", "commons_file": "File:Bates Hall - Boston Public Library.jpg"},
    {"slug": "core-defeated-fascism", "commons_file": "File:Atardeceres.JPG"},
    {"slug": "core-issues-problem", "commons_file": "File:Clock Cogs.jpg"},
    {"slug": "core-why-fascism-bad", "commons_file": "File:(2) Memorial do holocausto em Berlim, Alemanha.jpg"},
    {"slug": "core-peaceful-resistance", "commons_file": "File:View of Edmund Pettus Bridge, Selma AL 20160713 1.jpg", "centering": (0.24, 0.50)},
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
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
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
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)])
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

        data = _fetch_json(f"{COMMONS_API}?" + urllib.parse.urlencode({
            "action": "query",
            "titles": commons_file,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "format": "json",
        }))
        pg = next(iter((data.get("query") or {}).get("pages", {}).values()), {})
        ii_list = pg.get("imageinfo") or []
        if not ii_list:
            raise RuntimeError(f"Commons file not found: {commons_file}")
        ii = ii_list[0]
        extmeta = ii.get("extmetadata") or {}
        artist = _strip_html((extmeta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons contributor"
        if len(artist) > 95:
            artist = artist[:92].rstrip() + "..."
        lic = _strip_html((extmeta.get("LicenseShortName") or {}).get("value", "")) or "Free license"
        desc_url = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(commons_file.replace(' ', '_'))}"

        highres_path = HIGHRES_DIR / f"{slug}.jpg"
        display_path = DISPLAY_DIR / f"{slug}.jpg"

        if not (
            prev_by_slug.get(slug) == commons_file
            and highres_path.exists()
            and highres_path.stat().st_size > 50_000
        ):
            raw = _download_bytes(ii["url"])
            with Image.open(io.BytesIO(raw)) as big:
                big = ImageOps.exif_transpose(big).convert("RGB")
                if len(raw) > 2 * 1024 * 1024 or big.size[0] > 2400 or big.size[1] > 3600:
                    big.thumbnail((2400, 3600), Image.Resampling.LANCZOS)
                big.save(highres_path, format="JPEG", quality=90, optimize=True, progressive=True)
            time.sleep(0.5)

        with Image.open(highres_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            orig_w, orig_h = im.size
            fitted = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=centering)
            fitted.save(display_path, format="JPEG", quality=85, optimize=True, progressive=True)
            disp_w, disp_h = fitted.size

        manifest.append({
            "slug": slug,
            "commons_file": commons_file,
            "orig_width": orig_w,
            "orig_height": orig_h,
            "orig_bytes": highres_path.stat().st_size,
            "display_width": disp_w,
            "display_height": disp_h,
            "display_bytes": display_path.stat().st_size,
            "artist": artist,
            "license": lic,
            "source_url": desc_url,
        })
        logger.info(f"OK {slug}: {orig_w}x{orig_h} -> {disp_w}x{disp_h} ({display_path.stat().st_size/1024:.0f} KB)")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote manifest with {len(manifest)} entries.")


if __name__ == "__main__":
    main()
