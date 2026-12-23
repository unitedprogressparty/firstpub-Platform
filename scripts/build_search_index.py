#!/usr/bin/env python3
"""Build a compact zero-dependency search index at static/search-index.json."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
OUT_PATH = ROOT / "static" / "search-index.json"

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
NUM_PREFIX_RE = re.compile(r"^\d+\.\s*")


def strip_num_prefix(segment: str) -> str:
    return NUM_PREFIX_RE.sub("", segment)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line or line.startswith((" ", "\t", "-")):
            continue
        k, v = line.split(":", 1)
        val = v.strip().strip('"').strip("'")
        meta[k.strip()] = val
    return meta, text[match.end() :]


def compute_url(rel_path: Path, meta: dict[str, str] | None = None) -> str:
    parts = [strip_num_prefix(p) for p in rel_path.parts]
    stem = parts[-1]
    if stem.lower().endswith(".mdx"):
        stem = stem[:-4]
    elif stem.lower().endswith(".md"):
        stem = stem[:-3]
    parts[-1] = stem
    if parts[-1].lower() == "index":
        parts = parts[:-1]
    slug = (meta or {}).get("slug", "").strip()
    if slug:
        if slug.startswith("/"):
            return "/docs" + quote(slug.rstrip("/") or "/", safe="/")
        parent = parts[:-1] if stem.lower() != "index" else parts
        return "/docs/" + "/".join(quote(p, safe="") for p in parent) + ("/" if parent else "") + quote(slug.strip("/"), safe="/")
    if not parts:
        return "/docs"
    return "/docs/" + "/".join(quote(p, safe="") for p in parts)


def extract_title(meta: dict[str, str], body: str, rel_path: Path) -> str:
    if meta.get("title"):
        return meta["title"]
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return re.sub(r"[*_`]+", "", s[2:].strip())
    stem = strip_num_prefix(rel_path.stem)
    return stem.replace("_", " ").strip() or "United Progress Party"


def classify_section(rel_posix: str) -> str:
    low = rel_posix.lower()
    if "keep track/by_topic/" in low:
        return "By Topic"
    if "keep track/by_victim/" in low:
        return "By Victim"
    if "keep track/by_agency/" in low:
        return "By Agency"
    if "keep track/chronological_timeline/" in low:
        return "Timeline"
    if "keep track/by_solution/" in low or "keep track/project_2025" in low or "keep track/" in low:
        return "Keep Track"
    if "executive orders/" in low:
        return "Executive Orders"
    if "officials/" in low:
        return "Officials"
    if "party business/" in low:
        return "Party Business"
    if "lit summery/" in low:
        return "Research Library"
    if "departments/" in low or "agencies/" in low or "branches/" in low:
        return "By Department"
    if "domestic agenda/" in low or "foreign policy/" in low or "federal budget" in low or "endorsements/" in low:
        return "Policy Agenda"
    if "oligarchy/" in low:
        return "Oligarchy"
    if "preface end facism/" in low:
        return "End Fascism"
    return "Vision"


def clean_excerpt(body: str, limit: int = 220) -> str:
    lines: list[str] = []
    in_code = False
    for raw in body.splitlines():
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s:
            continue
        if s.startswith(("import ", "export ", ":::", "---", "| ---", "|---")):
            continue
        if s.startswith("#"):
            continue
        if s.startswith("!["):
            continue
        if s.startswith(">"):
            s = s.lstrip(">").strip()
            if s.startswith("[!"):
                continue
        if s.startswith("<") and s.endswith(">"):
            continue
        if "Implementation Status" in s or "under active development" in s.lower():
            continue
        # Strip markdown links, HTML tags, table pipes, emphasis
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = re.sub(r"[*_`~]+", "", s)
        s = s.replace("|", " ")
        s = re.sub(r"\s+", " ", s).strip()
        if len(s) < 20:
            continue
        lines.append(s)
        if sum(len(x) for x in lines) >= limit + 80:
            break
    text = " ".join(lines)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "..."
    return text


def main() -> None:
    entries: list[dict[str, str]] = []
    for path in sorted(DOCS_DIR.rglob("*")):
        if path.suffix.lower() not in {".md", ".mdx"}:
            continue
        rel = path.relative_to(DOCS_DIR)
        rel_posix = rel.as_posix()
        try:
            raw = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        meta, body = parse_frontmatter(raw)
        if meta.get("draft", "").lower() == "true":
            continue
        title = extract_title(meta, body, rel)
        url = compute_url(rel, meta)
        section = classify_section(rel_posix)
        excerpt = clean_excerpt(body, limit=180)
        entry: dict[str, str] = {"t": title, "u": url, "s": section}
        if excerpt:
            entry["x"] = excerpt
        entries.append(entry)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(entries, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Wrote {len(entries)} entries to {OUT_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
