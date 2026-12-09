#!/usr/bin/env python3
"""
Idempotent documentation normalizer for firstpub-Platform/docs.

Standardizes:
1. UTF-8 BOM stripping and UTF-8/CP1252 mojibake repair.
2. Removal of raw ChatGPT citation markers (\\ue200...\\ue201).
3. Removal of leftover AI prompt instructions and raw chatbot opener lines.
4. YAML frontmatter normalization (adds missing frontmatter, trims padded titles,
   strips redundant numeric prefixes while preserving sidebar_position, applies
   clean title/label overrides for typos and mangled filenames).
5. Markdown heading hygiene (removes leaked `## title:` / bare `title:` lines in
   body and un-bolds standalone `# **Heading**` / `## **Heading**` / `### **Heading**`).
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# Safe single-sequence fallback replacements for lone mojibake fragments
MOJIBAKE_FALLBACKS = [
    ("\u00e2\u20ac\u201d", "\u2014"),  # em dash
    ("\u00e2\u20ac\u201c", "\u2013"),  # en dash
    ("\u00e2\u20ac\u2122", "\u2019"),  # right single quote
    ("\u00e2\u20ac\u02dc", "\u2018"),  # left single quote
    ("\u00e2\u20ac\u0153", "\u201c"),  # left double quote
    ("\u00e2\u20ac\u009d", "\u201d"),  # right double quote
    ("\u00e2\u20ac\u00a6", "\u2026"),  # ellipsis
    ("\u00e2\u20ac\u00a2", "\u2022"),  # bullet
    ("\u00e2\u20ac\u00af", "\u00a0"),  # narrow nbsp -> nbsp
    ("\u00e2\u20ac\u2018", "-"),       # non-breaking hyphen
    ("\u00c2\u00a0", " "),
    ("\u00c2\u00b7", "\u00b7"),
    ("\u00c2\u00b2", "\u00b2"),
    ("\u00c3\u00a9", "\u00e9"),
    ("\u00c3\u00a8", "\u00e8"),
    ("\u00c3\u00a1", "\u00e1"),
    ("\u00c3\u00ad", "\u00ed"),
    ("\u00c3\u00b3", "\u00f3"),
    ("\u00c3\u00ba", "\u00fa"),
    ("\u00c3\u00b1", "\u00f1"),
    ("\u00c3\u00bc", "\u00fc"),
    ("\u00c3\u00b6", "\u00f6"),
    ("\u00c3\u00a4", "\u00e4"),
    ("\u00c3\u00a7", "\u00e7"),
]

MOJIBAKE_TRIGGER_RE = re.compile(r"[\u00c2-\u00c5\u00e2\u00ee\u00ef]")
NON_ASCII_RUN_RE = re.compile(r"[^\x00-\x7f]+")

TITLE_OVERRIDES: Dict[str, Dict[str, object]] = {
    "5. Foreign Policy/By Country 4/14. Middle East/5. Georgia.md": {
        "title": "Georgia (Country) \u2014 U.S. Foreign Policy",
        "sidebar_label": "Georgia (Country)",
    },
    "6. Endorsements/State By State/10. Georgia.md": {
        "title": "Georgia (U.S. State) \u2014 Policy Report & Progressive Strategy",
        "sidebar_label": "Georgia",
    },
    "Agencies/7. Non-Pro...onnections..md": {
        "title": "Non-Profits & Private Sector Connections",
        "sidebar_label": "Non-Profits & Private Connections",
        "sidebar_position": 7,
    },
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/4. SeeSoil..md": {
        "title": "Soil Health & Regenerative Agriculture",
        "sidebar_label": "Soil Health & Regenerative Agriculture",
        "sidebar_position": 4,
    },
    "Lit Summery/Resistance Athu... Tactics Books.md": {
        "title": "Resistance & Anti-Authoritarianism Books (Extended Notes)",
        "sidebar_label": "Resistance Books (Extended Notes)",
    },
    "Lit Summery/UNRELATED_how_covid_test_works.md": {
        "title": "How COVID-19 Rapid Antigen Tests Work (Reference Note)",
        "sidebar_label": "How COVID Tests Work (Reference)",
    },
    "Lit Summery/UNRELATED_how_covid_test_works_DEEP.md": {
        "title": "COVID-19 Testing & Immunology Deep Dive (Reference)",
        "sidebar_label": "COVID Testing Deep Dive (Reference)",
    },
    "1. Preface End facism/keep track/cabniet.md": {
        "title": "Cabinet & Executive Leadership Tracker",
        "sidebar_label": "Cabinet & Leadership Tracker",
    },
    "1. Preface End facism/9. why is fasicm bad.md": {
        "title": "Why Fascism Is Bad",
        "sidebar_label": "Why Fascism Is Bad",
        "sidebar_position": 9,
    },
    "1. Preface End facism/8. The issues aren_t the problem.md": {
        "title": "The Issues Aren't the Problem",
        "sidebar_label": "The Issues Aren't the Problem",
        "sidebar_position": 8,
    },
    "3. Vision For Progress/combined vision revison.md": {
        "title": "Combined Vision Overview",
        "sidebar_label": "Combined Vision Overview",
        "sidebar_position": 4,
    },
    "3. Vision For Progress/11. Political Philosophy.md": {
        "title": "Political Philosophy & Rights",
        "sidebar_position": 5,
    },
    "3. Vision For Progress/Personal notes on political philosophy.md": {
        "title": "Personal Notes on Political Philosophy",
        "sidebar_label": "Personal Philosophical Notes",
        "sidebar_position": 6,
    },
    "4. Domestic Agenda/1. Economic/8. Regional, SEE by state.md": {
        "title": "Regional Economic Disparities",
        "sidebar_label": "Regional Economic Disparities",
        "sidebar_position": 8,
    },
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/1. See Universal Health Care.md": {
        "title": "Universal Mental Healthcare Access",
        "sidebar_label": "Universal Mental Healthcare Access",
        "sidebar_position": 1,
    },
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/2. See Mental Health Crisis Response.md": {
        "title": "Mental Health Crisis Response",
        "sidebar_label": "Mental Health Crisis Response",
        "sidebar_position": 2,
    },
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/3. See Treatment In Prisons.md": {
        "title": "Mental Health Treatment in Prisons",
        "sidebar_label": "Mental Health Treatment in Prisons",
        "sidebar_position": 3,
    },
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/4. See Universal Basic Income.md": {
        "title": "Economic Security & Mental Health (UBI)",
        "sidebar_label": "Economic Security & Mental Health",
        "sidebar_position": 4,
    },
    "4. Domestic Agenda/4. Political Reform/voting rights.md": {
        "title": "Voting Rights & Election Protection",
        "sidebar_label": "Voting Rights & Election Protection",
        "sidebar_position": 6,
    },
    "4. Domestic Agenda/2. Social/6. Improve Education/3. Vouchers.md": {
        "title": "Prohibiting Private School Vouchers",
        "sidebar_label": "Prohibiting Private School Vouchers",
        "sidebar_position": 3,
    },
    "4. Domestic Agenda/2. Social/6. Improve Education/4. Homeschool and Vouchers.md": {
        "title": "Homeschool Standards & Vouchers",
        "sidebar_label": "Homeschool Standards & Vouchers",
        "sidebar_position": 4,
    },
    "5. Foreign Policy/3. Military/1. Nuclear Proliferation.md": {
        "title": "Nuclear Proliferation & Universal Disarmament",
        "sidebar_label": "Nuclear Proliferation & Disarmament",
        "sidebar_position": 1,
    },
    "5. Foreign Policy/3. Military/2. Cyber Warfare.md": {
        "title": "Cyber Warfare & Civilian Infrastructure Restraint",
        "sidebar_label": "Cyber Warfare & Restraint",
        "sidebar_position": 2,
    },
    "4. Domestic Agenda/2. Social/1. Rights/4. Women\u2019s Rights/gender based v2.md": {
        "title": "Combating Gender-Based Violence & Abuse",
        "sidebar_label": "Gender-Based Violence & Abuse",
        "sidebar_position": 3,
    },
    "12. SEE Comparison To Other Parties.md": {
        "title": "Comparison to Other Parties",
        "sidebar_label": "Comparison to Other Parties",
    },
}

PROMPT_SUBSTRINGS = (
    "this is the single most important section of the proposal",
    "this section should equally match the rigor of the previous one",
)

CHATBOT_OPENER_RE = re.compile(
    r"^(?:Below is (?:an analysis|a revised|a list|a comprehensive|the revised|a new comprehensive|an extensive|a detailed|a standalone|the \*\*same merged|the full paper)"
    r"|Here is a more concise|Here's an engaging overview)\b[^\n]*$",
    re.M,
)

CITE_MARKER_RE = re.compile(r"[ \t]*\ue200[^\ue201\n]*\ue201")
BOLD_HEADING_RE = re.compile(r"^(#{1,4})\s+\*\*([^\n*]+?)\*\*[ \t]*$", re.M)
BODY_TITLE_LEAK_RE = re.compile(r'^#{1,3}\s+title:\s*.*$|^\s*title:\s*\\?["\'].*$', re.M | re.I)


def fix_mojibake_text(text: str) -> str:
    """Safely repair UTF-8 text that was double-decoded through CP1252 or Latin-1."""
    def _repair_run(m: re.Match) -> str:
        seg = m.group(0)
        if not MOJIBAKE_TRIGGER_RE.search(seg):
            return seg
        for enc in ("cp1252", "latin1"):
            try:
                fixed = seg.encode(enc).decode("utf-8")
                if "\ufffd" not in fixed and fixed != seg:
                    return fixed
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
        return seg

    out = NON_ASCII_RUN_RE.sub(_repair_run, text)
    # Second pass catches edge mixed ASCII/CP1252 sequences using known safe replacements
    for bad, good in MOJIBAKE_FALLBACKS:
        if bad in out:
            out = out.replace(bad, good)
    # Normalize unicode narrow no-break space U+202F cleanly if left from repairs -> regular space
    out = out.replace("\u202f", " ").replace("\u2011", "-")
    return out


def parse_frontmatter(text: str) -> Tuple[Optional[List[str]], str]:
    """Return (frontmatter_lines_or_None, body)."""
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", text, flags=re.S)
    if not m:
        return None, text
    return m.group(1).splitlines(), text[m.end():]


def extract_yaml_kv(fm_lines: List[str]) -> Dict[str, str]:
    """Extract simple single-line YAML key -> raw unquoted string."""
    kv: Dict[str, str] = {}
    order: List[str] = []
    for ln in fm_lines:
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", ln)
        if m:
            k, v = m.group(1), m.group(2).strip()
            if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                if v.startswith('"'):
                    v = v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
                else:
                    v = v[1:-1].replace("''", "'")
            kv[k] = v
            if k not in order:
                order.append(k)
    return kv


def clean_title_value(raw_title: str, rel_posix: str) -> str:
    t = raw_title.strip()
    # Don't strip year/EO prefixes on keep track or Executive Orders
    if not rel_posix.startswith(("1. Preface End facism/Executive Orders/", "1. Preface End facism/keep track/chronological_timeline/")):
        t = re.sub(r"^\d+[\.\)]\s+", "", t).strip()
    # Replace escaped quotes accidentally baked into YAML strings
    t = t.replace('\\"', '"').replace("\\'", "'")
    return t


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def normalize_file(p: Path, stats: Dict[str, List[str]]) -> bool:
    rel = p.relative_to(DOCS).as_posix()
    orig = p.read_text(encoding="utf-8", errors="replace")
    txt = orig

    # 1. Strip UTF-8 BOM
    if txt.startswith("\ufeff"):
        txt = txt.lstrip("\ufeff")
        stats["bom_stripped"].append(rel)

    # 2. Mojibake repair
    fixed_moji = fix_mojibake_text(txt)
    if fixed_moji != txt:
        txt = fixed_moji
        stats["mojibake_fixed"].append(rel)

    # 3. Raw ChatGPT cite tokens (\ue200...\ue201)
    fixed_cite = CITE_MARKER_RE.sub("", txt)
    if fixed_cite != txt:
        txt = fixed_cite
        stats["cite_stripped"].append(rel)

    # 4. Fix misplaced ` ---\ntitle: ...\n---` in 1. Encourage Innovation.md before parsing frontmatter
    if rel == "4. Domestic Agenda/5. Technology/1. Encourage Innovation.md":
        m_mis = re.search(r"^\s+---\s*\ntitle:\s*\"([^\"]+)\"\s*\n---\s*\n?", txt, flags=re.M)
        if m_mis and not txt.startswith("---\n"):
            extracted = m_mis.group(1).strip()
            txt = txt[:m_mis.start()] + txt[m_mis.end():]
            txt = f"---\ntitle: {yaml_quote(clean_title_value(extracted, rel))}\n---\n\n" + txt.lstrip()

    fm_lines, body = parse_frontmatter(txt)

    # 5. Strip leftover AI prompt instructions in body
    new_body_lines: List[str] = []
    removed_prompt = False
    for ln in body.splitlines():
        ll = ln.lower()
        if any(sub in ll for sub in PROMPT_SUBSTRINGS):
            stats["prompt_removed"].append(f"{rel}: {ln.strip()[:100]}")
            removed_prompt = True
            continue
        new_body_lines.append(ln)
    if removed_prompt:
        body = "\n".join(new_body_lines) + ("\n" if body.endswith("\n") else "")

    # 6. Strip chatbot opener lines (only outside code blocks / early or standalone intro lines)
    def _strip_chat(m: re.Match) -> str:
        stats["chatbot_removed"].append(f"{rel}: {m.group(0).strip()[:100]}")
        return ""

    new_body = CHATBOT_OPENER_RE.sub(_strip_chat, body)
    if new_body != body:
        # Clean up extra blank lines / leading `---` left directly after removed opener
        new_body = re.sub(r"\n{3,}", "\n\n", new_body)
        new_body = re.sub(
            r"^(<!-- IMPLEMENTATION_BANNER_END -->)\s*\n+---\s*\n+",
            r"\1\n\n",
            new_body,
        )
        body = new_body

    # 7. Strip leaked `## title: ...` or bare `title: "..."` lines inside body
    def _strip_title_leak(m: re.Match) -> str:
        stats["title_leak_removed"].append(f"{rel}: {m.group(0).strip()[:90]}")
        return ""

    new_body = BODY_TITLE_LEAK_RE.sub(_strip_title_leak, body)
    if new_body != body:
        new_body = re.sub(r"\n{3,}", "\n\n", new_body)
        body = new_body

    # 8. Un-bold standalone markdown headings (# **Title** -> # Title)
    new_body = BOLD_HEADING_RE.sub(r"\1 \2", body)
    if new_body != body:
        stats["bold_headings_fixed"].append(rel)
        body = new_body

    # 9. Standardize YAML frontmatter
    extra_kv: Dict[str, str] = {}
    if fm_lines is None:
        stats["frontmatter_added"].append(rel)
        # Derive title from first H1 in body, else filename
        m_h1 = re.search(r"^#\s+([^\n]+)", body, re.M)
        derived = m_h1.group(1).strip() if m_h1 else re.sub(r"^\d+[\.\)]\s+", "", p.stem).replace("_", " ").strip()
        extra_kv["title"] = clean_title_value(derived, rel)
    else:
        extra_kv = extract_yaml_kv(fm_lines)
        if "title" in extra_kv:
            cleaned = clean_title_value(extra_kv["title"], rel)
            if cleaned != extra_kv["title"]:
                stats["titles_cleaned"].append(rel)
            extra_kv["title"] = cleaned
        else:
            m_h1 = re.search(r"^#\s+([^\n]+)", body, re.M)
            derived = m_h1.group(1).strip() if m_h1 else re.sub(r"^\d+[\.\)]\s+", "", p.stem).replace("_", " ").strip()
            extra_kv["title"] = clean_title_value(derived, rel)
            stats["titles_cleaned"].append(rel)

    # Apply curated overrides
    if rel in TITLE_OVERRIDES:
        for ok, ov in TITLE_OVERRIDES[rel].items():
            extra_kv[ok] = str(ov)

    # Auto-add sidebar_position for numbered filenames lacking it (outside timeline/EOs which already sort)
    if "sidebar_position" not in extra_kv and not rel.startswith(("1. Preface End facism/Executive Orders/", "1. Preface End facism/keep track/chronological_timeline/")):
        m_num = re.match(r"^(\d+)\.", p.name)
        if m_num:
            extra_kv["sidebar_position"] = str(int(m_num.group(1)))

    # Reconstruct YAML block preserving existing non-title keys deterministically
    # First handle any complex/multiline keys if present by updating simple keys or cleanly rebuilding when simple
    is_simple = fm_lines is None or all(
        (re.match(r"^[A-Za-z0-9_]+:\s*.*$", ln) or not ln.strip()) for ln in fm_lines
    )
    if is_simple:
        ordered_keys = []
        for preferred in ("id", "title", "sidebar_label", "sidebar_position", "description", "slug"):
            if preferred in extra_kv:
                ordered_keys.append(preferred)
        for k in extra_kv:
            if k not in ordered_keys:
                ordered_keys.append(k)
        new_fm_lines = []
        for k in ordered_keys:
            v = extra_kv[k]
            if k == "sidebar_position" and re.fullmatch(r"-?\d+", str(v)):
                new_fm_lines.append(f"{k}: {v}")
            elif k in ("draft", "unlisted") and v in ("true", "false"):
                new_fm_lines.append(f"{k}: {v}")
            else:
                new_fm_lines.append(f"{k}: {yaml_quote(str(v))}")
        fm_block = "---\n" + "\n".join(new_fm_lines) + "\n---\n\n"
    else:
        # Preserve complex multiline YAML keys intact, only replacing/adding title/sidebar_label/sidebar_position lines
        out_fm = list(fm_lines)
        for target_k in ("title", "sidebar_label", "sidebar_position"):
            if target_k not in extra_kv:
                continue
            val_str = str(extra_kv[target_k])
            rendered = (
                f"{target_k}: {val_str}"
                if (target_k == "sidebar_position" and re.fullmatch(r"-?\d+", val_str))
                else f"{target_k}: {yaml_quote(val_str)}"
            )
            replaced = False
            for idx, ln in enumerate(out_fm):
                if re.match(rf"^{target_k}:\s*", ln):
                    out_fm[idx] = rendered
                    replaced = True
                    break
            if not replaced:
                out_fm.append(rendered)
        fm_block = "---\n" + "\n".join(out_fm) + "\n---\n\n"

    rebuilt = fm_block + body.lstrip("\r\n")
    if not rebuilt.endswith("\n"):
        rebuilt += "\n"

    if rebuilt != orig:
        p.write_text(rebuilt, encoding="utf-8", newline="\n")
        stats["files_modified"].append(rel)
        return True
    return False


def main() -> None:
    stats: Dict[str, List[str]] = {
        "files_modified": [],
        "bom_stripped": [],
        "mojibake_fixed": [],
        "cite_stripped": [],
        "prompt_removed": [],
        "chatbot_removed": [],
        "title_leak_removed": [],
        "bold_headings_fixed": [],
        "frontmatter_added": [],
        "titles_cleaned": [],
    }
    all_docs = sorted(DOCS.rglob("*.md"))
    for p in all_docs:
        normalize_file(p, stats)

    print(f"Scanned {len(all_docs)} docs.")
    for k, v in stats.items():
        print(f"  {k}: {len(v)}")
    if stats["prompt_removed"]:
        print("\nRemoved AI prompt lines:")
        for item in stats["prompt_removed"][:10]:
            print("  -", item)
    if stats["chatbot_removed"]:
        print("\nRemoved chatbot openers:")
        for item in stats["chatbot_removed"]:
            print("  -", item)


if __name__ == "__main__":
    main()
