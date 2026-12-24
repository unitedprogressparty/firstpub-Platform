#!/usr/bin/env python3
"""Download 1600px masters for all 57 U.S. state/territory spread photos,
generate crisp 900x1350 progressive JPEG portrait spreads under static/img/states/,
and render labeled 6x5 QA contact sheets in the conversation scratch directory.
"""

from __future__ import annotations

import io
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent.parent
HIGHRES_DIR = ROOT / "assets" / "highres" / "states"
DISPLAY_DIR = ROOT / "static" / "img" / "states"
SELECTIONS_PATH = HIGHRES_DIR / "selections.json"
MANIFEST_PATH = HIGHRES_DIR / "manifest.json"
SCRATCH_DIR = Path(r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch")

UA = "UPP-Platform-Builder/1.0 (https://unitedprogressparty.com; civic-accountability)"
DISPLAY_SIZE = (900, 1350)
BACKOFFS = (2.5, 5.0, 10.0, 20.0)


def download_bytes(url: str, retries: int = 5) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if attempt == retries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(BACKOFFS[min(attempt, len(BACKOFFS) - 1)])
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(BACKOFFS[min(attempt, len(BACKOFFS) - 1)])
    raise RuntimeError("Unreachable")


def build_sheets(slugs: list[str]) -> None:
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    cols, rows = 6, 5
    tw, th = 220, 330
    pad = 12
    lbl_h = 24
    per_sheet = cols * rows
    for idx in range(0, len(slugs), per_sheet):
        chunk = slugs[idx:idx + per_sheet]
        cw = cols * tw + (cols + 1) * pad
        ch = rows * (th + lbl_h) + (rows + 1) * pad
        canvas = Image.new("RGB", (cw, ch), (242, 239, 231))
        draw = ImageDraw.Draw(canvas)
        for j, slug in enumerate(chunk):
            r, c = divmod(j, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + lbl_h + pad)
            img_path = DISPLAY_DIR / f"{slug}.jpg"
            if img_path.exists():
                im = Image.open(img_path).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                canvas.paste(im, (x, y))
            draw.rectangle([x, y + th, x + tw, y + th + lbl_h], fill=(16, 43, 58))
            draw.text((x + 6, y + th + 6), slug[:26], fill=(244, 241, 232))
        sheet_num = idx // per_sheet + 1
        out_path = SCRATCH_DIR / f"state_spreads_sheet_{sheet_num}.jpg"
        canvas.save(out_path, "JPEG", quality=88)
        print(f"Saved QA sheet: {out_path} ({out_path.stat().st_size // 1024} KB)")


def main() -> int:
    selections: dict[str, Any] = json.loads(SELECTIONS_PATH.read_text(encoding="utf-8"))
    HIGHRES_DIR.mkdir(parents=True, exist_ok=True)
    DISPLAY_DIR.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {}
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    slugs = sorted(selections.keys())
    failed = []
    for i, slug in enumerate(slugs, 1):
        entry = selections[slug]
        master_path = HIGHRES_DIR / f"{slug}.jpg"
        disp_path = DISPLAY_DIR / f"{slug}.jpg"
        if master_path.exists() and disp_path.exists() and slug in manifest:
            continue
        try:
            raw = download_bytes(entry["download_url"])
            im = Image.open(io.BytesIO(raw))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.save(master_path, "JPEG", quality=92)
            disp = ImageOps.fit(im, DISPLAY_SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
            disp.save(disp_path, "JPEG", quality=84, progressive=True, optimize=True)
            manifest[slug] = {
                "slug": slug,
                "name": entry["name"],
                "category": entry.get("category", "nature"),
                "commons_title": entry["commons_title"],
                "source_url": entry["source_url"],
                "credit": entry["credit"],
                "license": entry["license"],
                "display_path": f"/img/states/{slug}.jpg",
            }
            print(f"[{i:02d}/{len(slugs)}] OK {slug} ({disp_path.stat().st_size // 1024} KB)")
            time.sleep(0.45)
        except Exception as e:
            print(f"[{i:02d}/{len(slugs)}] FAIL {slug}: {e}")
            failed.append(slug)

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Manifest saved: {len(manifest)} / {len(slugs)} | Failed: {len(failed)}")
    if "--sheets" in sys.argv:
        build_sheets(slugs)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
