#!/usr/bin/env python3
"""Resumably download 1600px high-res masters for all 208 Foreign Policy country
& regional spreads from assets/highres/foreign-policy-countries/selections.json
and generate crisp 900x1350 progressive JPEG portrait display copies under
static/img/foreign-policy-countries/.

Also builds labeled 6x6 QA contact sheets in the conversation scratch directory
when run with --sheets.
"""

from __future__ import annotations

import io
import json
import logging
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageOps

Image.MAX_IMAGE_PIXELS = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("import_fp_country_images")

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "foreign-policy-countries"
DISPLAY_DIR = ROOT / "static" / "img" / "foreign-policy-countries"
SELECTIONS_PATH = HIGHRES_DIR / "selections.json"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"
SCRATCH_DIR = Path(r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch")

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISPLAY_SIZE = (900, 1350)
RETRY_BACKOFFS = (2.5, 5.0, 10.0, 20.0)


def download_bytes(url: str, retries: int = 5) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download HTTP {e.code} retry {attempt + 1} ({wait}s)")
            time.sleep(wait)
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = RETRY_BACKOFFS[min(attempt, len(RETRY_BACKOFFS) - 1)]
            logger.warning(f"Download retry {attempt + 1}: {e} ({wait}s)")
            time.sleep(wait)
    raise RuntimeError(f"Failed to download {url}")


def resolve_commons_urls(commons_file: str) -> Dict[str, Any]:
    params = {
        "action": "query",
        "titles": commons_file,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1600,
        "format": "json",
    }
    url = f"{COMMONS_API}?{urllib.parse.urlencode(params)}"
    raw = download_bytes(url)
    d = json.loads(raw.decode("utf-8"))
    pg = next(iter((d.get("query") or {}).get("pages", {}).values()), {})
    ii = (pg.get("imageinfo") or [{}])[0]
    if not ii.get("url"):
        raise RuntimeError(f"Commons file not found: {commons_file}")
    return ii


def build_contact_sheets(selections: List[dict]) -> None:
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    tw, th = 220, 330
    cols, rows = 6, 6
    per_sheet = cols * rows
    pad = 10
    lbl_h = 26

    for s_idx in range(0, len(selections), per_sheet):
        chunk = selections[s_idx : s_idx + per_sheet]
        sheet_num = s_idx // per_sheet + 1
        sw = cols * tw + (cols + 1) * pad
        sh = rows * (th + lbl_h) + (rows + 1) * pad
        canvas = Image.new("RGB", (sw, sh), (244, 241, 232))
        draw = ImageDraw.Draw(canvas)

        for i, item in enumerate(chunk):
            r = i // cols
            c = i % cols
            x = pad + c * (tw + pad)
            y = pad + r * (th + lbl_h + pad)
            dp = DISPLAY_DIR / f"{item['slug']}.jpg"
            if dp.exists():
                with Image.open(dp) as im:
                    thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
                    canvas.paste(thumb, (x, y))
            label = f"{s_idx + i + 1}. {item['display_name'][:22]}"
            draw.rectangle([x, y + th, x + tw, y + th + lbl_h], fill=(16, 43, 58))
            draw.text((x + 5, y + th + 6), label, fill=(244, 241, 232))

        out_p = SCRATCH_DIR / f"fp-countries-sheet-{sheet_num}.jpg"
        canvas.save(out_p, format="JPEG", quality=82, optimize=True)
        logger.info(f"Wrote QA contact sheet {out_p}")


def main() -> None:
    HIGHRES_DIR.mkdir(parents=True, exist_ok=True)
    DISPLAY_DIR.mkdir(parents=True, exist_ok=True)

    selections: List[dict] = json.loads(SELECTIONS_PATH.read_text(encoding="utf-8"))
    prev_by_slug: Dict[str, dict] = {}
    if MANIFEST_PATH.exists():
        try:
            for prev in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")):
                prev_by_slug[prev["slug"]] = prev
        except Exception:
            pass

    manifest: List[dict] = []
    failed: List[str] = []

    for idx, item in enumerate(selections, 1):
        slug = item["slug"]
        cf = item["commons_file"]
        centering = tuple(item.get("centering", [0.5, 0.5]))
        hp = HIGHRES_DIR / f"{slug}.jpg"
        dp = DISPLAY_DIR / f"{slug}.jpg"

        prev = prev_by_slug.get(slug)
        same_file = prev and prev.get("commons_file") == cf
        need_download = not (same_file and hp.exists() and hp.stat().st_size > 20_000)

        try:
            if need_download:
                dl_url = item.get("thumb_url") or item.get("orig_url")
                if not dl_url:
                    ii = resolve_commons_urls(cf)
                    dl_url = ii.get("thumburl") or ii.get("url")
                try:
                    raw = download_bytes(dl_url)
                except Exception:
                    ii = resolve_commons_urls(cf)
                    raw = download_bytes(ii.get("thumburl") or ii.get("url"))
                with Image.open(io.BytesIO(raw)) as big:
                    big = ImageOps.exif_transpose(big).convert("RGB")
                    if max(big.size) > 2200:
                        big.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
                    big.save(hp, format="JPEG", quality=88, optimize=True, progressive=True)
                time.sleep(0.25)

            # Regenerate display crop whenever downloaded, missing, or centering changed
            prev_c = tuple(prev.get("centering", [0.5, 0.5])) if prev else None
            if need_download or not dp.exists() or dp.stat().st_size < 10_000 or prev_c != centering:
                with Image.open(hp) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    orig_w, orig_h = im.size
                    fitted = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=centering)
                    fitted.save(dp, format="JPEG", quality=84, optimize=True, progressive=True)
            else:
                with Image.open(hp) as im:
                    orig_w, orig_h = im.size

            manifest.append({
                "slug": slug,
                "doc_rel": item["doc_rel"],
                "commons_file": cf,
                "orig_width": orig_w,
                "orig_height": orig_h,
                "orig_bytes": hp.stat().st_size,
                "display_width": DISPLAY_SIZE[0],
                "display_height": DISPLAY_SIZE[1],
                "display_bytes": dp.stat().st_size,
                "artist": item["artist"],
                "license": item["license"],
                "source_url": item["source_url"],
                "centering": list(centering),
            })
            if idx % 20 == 0 or idx == len(selections) or need_download:
                logger.info(f"[{idx}/{len(selections)}] {'DL' if need_download else 'OK'} {slug}.jpg ({dp.stat().st_size/1024:.0f} KB)")
        except Exception as e:
            logger.error(f"[{idx}/{len(selections)}] FAIL {slug} ({cf}): {e}")
            failed.append(f"{slug}: {e}")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote manifest with {len(manifest)} entries | Failed: {len(failed)}")

    if "--sheets" in sys.argv:
        build_contact_sheets(selections)

    if failed:
        for f in failed:
            print("FAIL:", f)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
