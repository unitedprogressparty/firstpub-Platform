#!/usr/bin/env python3
"""
Read-only repository documentation linter for firstpub-Platform/docs.

Validates all Markdown files under docs/ against:
1. UTF-8 mojibake sequences
2. UTF-8 BOM (\\ufeff)
3. Missing YAML frontmatter
4. Padded/leading-whitespace YAML titles
5. Leaked `## title:` or bare `title: "..."` lines inside body
6. Standalone bold markdown headings (`# **Title**`)
7. Leftover AI prompt instructions
8. Raw chatbot preamble lines
9. Uppercase `.MD` extensions
10. Duplicate numeric prefixes in the same folder
11. Directories containing docs without `_category_.json`
12. Broken relative markdown links across docs/
"""

import posixpath
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

MOJIBAKE_RE = re.compile(
    r"Ã¢â‚¬|Ã©|Ã¨|Ã¼|Ã¶|Ã¤|Ã±|â€”|â€“|â€™|â€œ|â€\x9d|Â\xa0|Â·|ï»¿|îˆ€|\ue200|\ue201|\ue202"
)
BOLD_HEADING_RE = re.compile(r"^#{1,4}\s+\*\*([^\n*]+?)\*\*[ \t]*$", re.M)
BODY_TITLE_LEAK_RE = re.compile(r'^#{1,3}\s+title:\s*.*$|^\s*title:\s*\\?["\'].*$', re.M | re.I)
PROMPT_SUBSTRINGS = (
    "this is the single most important section of the proposal",
    "this section should equally match the rigor of the previous one",
)
CHATBOT_OPENER_RE = re.compile(
    r"^(?:Below is (?:an analysis|a revised|a list|a comprehensive|the revised|a new comprehensive|an extensive|a detailed|a standalone|the \*\*same merged|the full paper)"
    r"|Here is a more concise|Here's an engaging overview)\b[^\n]*$",
    re.M,
)
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)")


def strip_fenced_and_inline_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]+`", "", text)


def lint_all() -> int:
    violations = defaultdict(list)

    # Check uppercase .MD extensions
    for p in sorted(DOCS.rglob("*")):
        if p.is_file() and p.suffix != ".md" and p.suffix.lower() in (".md", ".mdx"):
            violations["uppercase_md"].append(p.relative_to(DOCS).as_posix())

    # Check missing _category_.json & duplicate numeric prefixes
    for d in sorted([DOCS] + [x for x in DOCS.rglob("*") if x.is_dir() and not x.name.startswith(".")]):
        if d != DOCS and any(d.rglob("*.md")):
            if not (d / "_category_.json").exists():
                violations["missing_category_json"].append(d.relative_to(DOCS).as_posix())

        if "chronological_timeline" in d.as_posix():
            continue
        nums = defaultdict(list)
        for child in sorted(d.iterdir()):
            if child.name.startswith(".") or child.name in ("_category_.json", "index.md"):
                continue
            m = re.match(r"^(\d+)\.", child.name)
            if m:
                nums[int(m.group(1))].append(child.name)
        for k, names in nums.items():
            if len(names) > 1:
                rel_d = d.relative_to(DOCS).as_posix() if d != DOCS else "<root>"
                violations["duplicate_numeric_prefix"].append(f"{rel_d} [{k}]: {names}")

    # Per-doc checks
    all_docs = sorted(DOCS.rglob("*.md"))
    for p in all_docs:
        rel = p.relative_to(DOCS).as_posix()
        raw = p.read_text(encoding="utf-8", errors="replace")

        if raw.startswith("\ufeff"):
            violations["bom"].append(rel)

        if MOJIBAKE_RE.search(raw):
            violations["mojibake"].append(rel)

        fm_match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", raw, flags=re.S)
        if not fm_match:
            violations["missing_frontmatter"].append(rel)
            body = raw
        else:
            fm = fm_match.group(1)
            body = raw[fm_match.end():]
            if re.search(r'^title:\s*["\']?\s{2,}', fm, re.M):
                violations["padded_yaml_title"].append(rel)

        if BODY_TITLE_LEAK_RE.search(body):
            violations["body_title_leak"].append(rel)

        if BOLD_HEADING_RE.search(body):
            violations["bold_heading"].append(rel)

        bl = body.lower()
        if any(sub in bl for sub in PROMPT_SUBSTRINGS):
            violations["leftover_ai_prompt"].append(rel)

        if CHATBOT_OPENER_RE.search(body):
            violations["chatbot_opener"].append(rel)

        # Broken relative markdown links
        cur_dir = posixpath.dirname(rel)
        clean_body = strip_fenced_and_inline_code(body)
        for m in MD_LINK_RE.finditer(clean_body):
            href = m.group(1)
            if href.startswith(("http://", "https://", "mailto:", "#", "/")):
                continue
            path_part = unquote(href.partition("#")[0])
            if not path_part:
                continue
            target_rel = posixpath.normpath(posixpath.join(cur_dir, path_part))
            target_abs = DOCS / target_rel
            if not target_abs.exists():
                violations["broken_relative_link"].append(f"{rel} -> {href} (resolved: {target_rel})")

    total_issues = sum(len(v) for v in violations.values())
    print(f"Linted {len(all_docs)} docs under docs/. Violations: {total_issues}")
    for kind, items in sorted(violations.items()):
        print(f"  [{kind}] ({len(items)}):")
        for item in items[:25]:
            print(f"    - {item}")
        if len(items) > 25:
            print(f"    ... (+{len(items) - 25} more)")

    return 1 if total_issues > 0 else 0


if __name__ == "__main__":
    sys.exit(lint_all())
