#!/usr/bin/env python3
"""Shrink oversized JPEG/PNG masters under assets/highres/ to max 2400x3600
progressive JPEG quality=90 while updating manifest.json dimensions/bytes.
Keeps crisp print-grade high-res masters while slashing repo bloat dramatically.
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent.parent
HIGHRES = ROOT / "assets" / "highres"
MAX_BYTES = 2 * 1024 * 1024
MAX_DIM = (2400, 3600)


def main() -> None:
    before_total = sum(p.stat().st_size for p in HIGHRES.rglob("*") if p.is_file())
    optimized = 0
    for p in sorted(HIGHRES.rglob("*.jpg")):
        sz = p.stat().st_size
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im)
                w, h = im.size
                if sz <= MAX_BYTES and w <= MAX_DIM[0] and h <= MAX_DIM[1]:
                    continue
                if im.mode != "RGB":
                    im = im.convert("RGB")
                im.thumbnail(MAX_DIM, Image.Resampling.LANCZOS)
                tmp = p.with_suffix(".tmp.jpg")
                im.save(tmp, format="JPEG", quality=90, optimize=True, progressive=True)
            if tmp.stat().st_size < sz:
                tmp.replace(p)
                optimized += 1
            else:
                tmp.unlink(missing_ok=True)
        except Exception as e:
            print(f"SKIP {p}: {e}")

    # Sync manifest.json orig_width / orig_height / orig_bytes
    updated_manifests = 0
    for mf in sorted(HIGHRES.rglob("manifest.json")):
        rows = json.loads(mf.read_text(encoding="utf-8"))
        changed = False
        for row in rows:
            slug = row.get("slug")
            if not slug:
                continue
            img_p = mf.parent / f"{slug}.jpg"
            if img_p.exists():
                new_bytes = img_p.stat().st_size
                if row.get("orig_bytes") != new_bytes:
                    with Image.open(img_p) as im:
                        w, h = im.size
                    row["orig_width"] = w
                    row["orig_height"] = h
                    row["orig_bytes"] = new_bytes
                    changed = True
        if changed:
            mf.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
            updated_manifests += 1

    after_total = sum(p.stat().st_size for p in HIGHRES.rglob("*") if p.is_file())
    print(f"Optimized {optimized} masters, updated {updated_manifests} manifests.")
    print(f"assets/highres total: {before_total/1024/1024:.1f} MB -> {after_total/1024/1024:.1f} MB (saved {(before_total-after_total)/1024/1024:.1f} MB)")


if __name__ == "__main__":
    main()
