#!/usr/bin/env python3
"""
Builds static/data/federal-budget-20yr.json — an official, primary-source
20-year U.S. Federal Budget hierarchical dataset (FY 2007 – FY 2026).

Primary Sources:
- FY 2007–2023: OMB Public Budget Database (GovInfo BUDGET-2025-DB: Outlays & Receipts)
  and OMB Historical Table 10.1 (GDP & Composite Outlay Deflator).
- FY 2024–2026: U.S. Treasury Monthly Treasury Statement (Final September FYTD Actuals
  via api.fiscaldata.treasury.gov: MTS Tables 4, 5, and 9) + IMF WEO / BEA Nominal GDP.

Every parent node reconciles exactly to the sum of its children across all 20 years.
"""

import io
import json
import os
import re
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "static" / "data" / "federal-budget-20yr.json"
CACHE_DIR = Path(
    r"C:\Users\kjhgf\.gemini\antigravity\brain\b9d24510-9339-400c-8be4-324f8f6aa922\scratch\budget_cache"
)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

YEARS = list(range(2007, 2027))  # 20 fiscal years: FY2007 .. FY2026
OMB_YEARS = list(range(2007, 2024))  # 2007..2023 actuals from OMB DB
MTS_YEARS = [2024, 2025, 2026]  # 2024..2026 actuals from Treasury MTS


def fetch_cached(url: str, filename: str, use_curl: bool = False) -> bytes:
    p = CACHE_DIR / filename
    if p.exists() and p.stat().st_size > 100:
        return p.read_bytes()
    if use_curl:
        res = subprocess.run(["curl.exe", "-sL", url], capture_output=True, timeout=45)
        if res.returncode != 0 or len(res.stdout) < 50:
            raise RuntimeError(f"curl failed for {url}")
        data = res.stdout
    else:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (UnitedProgressParty-DataBuilder/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    p.write_bytes(data)
    return data


def read_xlsx_rows(xlsx_bytes: bytes):
    xz = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    sst = []
    if "xl/sharedStrings.xml" in xz.namelist():
        root = ET.fromstring(xz.read("xl/sharedStrings.xml"))
        for si in root.findall("a:si", ns):
            sst.append("".join(t.text or "" for t in si.findall(".//a:t", ns)))
    sheet_path = next(
        n for n in xz.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
    )
    rows = []
    with xz.open(sheet_path) as f:
        for _event, elem in ET.iterparse(f, events=("end",)):
            if elem.tag.endswith("}row"):
                row = {}
                for c in elem:
                    ref = c.attrib.get("r", "")
                    m = re.match(r"[A-Z]+", ref)
                    if not m:
                        continue
                    col = m.group(0)
                    t = c.attrib.get("t")
                    v = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                    if v is not None and v.text is not None:
                        val = sst[int(v.text)] if t == "s" else v.text
                    else:
                        is_el = c.find(
                            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}is"
                        )
                        val = "".join(is_el.itertext()) if is_el is not None else ""
                    row[col] = val
                if row:
                    def ci(s):
                        n = 0
                        for ch in s:
                            n = n * 26 + (ord(ch) - 64)
                        return n - 1

                    mx = max(ci(k) for k in row)
                    arr = [""] * (mx + 1)
                    for k, v in row.items():
                        arr[ci(k)] = v
                    rows.append(arr)
                elem.clear()
    return rows


def to_float(v) -> float:
    if v in (None, "", "null"):
        return 0.0
    try:
        return float(str(v).replace(",", ""))
    except Exception:
        return 0.0


def zero_series():
    return {y: 0.0 for y in YEARS}


def add_series(a, b):
    return {y: a[y] + b[y] for y in YEARS}


def sub_series(a, b):
    return {y: a[y] - b[y] for y in YEARS}


def series_list(s):
    return [round(s[y], 2) for y in YEARS]


def make_node(node_id, label, kind, series, color=None, note=None, children=None):
    # If children are provided and series is None, sum children
    if series is None:
        series = zero_series()
        for ch in children or []:
            for idx, y in enumerate(YEARS):
                series[y] += ch["values"][idx]
    node = {
        "id": node_id,
        "label": label,
        "kind": kind,  # 'outlay' | 'revenue' | 'balance'
        "values": series_list(series),
    }
    if color:
        node["color"] = color
    if note:
        node["note"] = note
    if children:
        node["children"] = children
    return node


def ensure_exact_children(parent_series, child_specs, residual_id, residual_label, kind, residual_color="#7a8c96"):
    """
    Given parent_series ({yr: val}) and list of (id, label, series, color, note, subchildren_or_None),
    computes a clean residual row so sum(children) == parent_series exactly for every year.
    """
    children = []
    sum_ch = zero_series()
    for cid, clabel, cser, ccolor, cnote, csub in child_specs:
        # Clamp tiny floating-point noise
        children.append(make_node(cid, clabel, kind, cser, color=ccolor, note=cnote, children=csub))
        sum_ch = add_series(sum_ch, cser)

    resid = sub_series(parent_series, sum_ch)
    # Only include residual if non-trivial in at least one year
    if any(abs(resid[y]) >= 0.05 for y in YEARS):
        children.append(
            make_node(residual_id, residual_label, kind, resid, color=residual_color)
        )
    return children


def load_macro():
    """Load official Fiscal-Year Nominal GDP ($B) & Price Deflator (FY2026 = 1.0)."""
    tab_zip_bytes = fetch_cached(
        "https://www.govinfo.gov/content/pkg/BUDGET-2025-TAB/zip/BUDGET-2025-TAB.zip",
        "BUDGET-2025-TAB.zip",
    )
    zf = zipfile.ZipFile(io.BytesIO(tab_zip_bytes))
    rows = read_xlsx_rows(zf.read("BUDGET-2025-TAB/xls/BUDGET-2025-TAB-11-1.xlsx"))

    omb_gdp = {}
    omb_defl = {}
    for r in rows:
        if not r:
            continue
        m = re.match(r"^(\d{4})", str(r[0]).strip())
        if m:
            y = int(m.group(1))
            if 2007 <= y <= 2026 and len(r) >= 4:
                omb_gdp[y] = to_float(r[1])
                omb_defl[y] = to_float(r[2])  # GDP chained price index (FY17=1.0)

    # Pull IMF WEO USA Nominal GDP for 2024-2026 actual/current revisions
    imf_raw = fetch_cached(
        "https://www.imf.org/external/datamapper/api/v1/NGDPD/USA",
        "imf_usa_ngdpd.json",
        use_curl=True,
    )
    imf_gdp = json.loads(imf_raw.decode("utf-8"))["values"]["NGDPD"]["USA"]

    gdp = {}
    defl_raw = {}
    for y in YEARS:
        if y <= 2023 and y in omb_gdp:
            gdp[y] = round(omb_gdp[y], 1)
        else:
            gdp[y] = round(float(imf_gdp.get(str(y), omb_gdp.get(y, 30000.0))), 1)
        defl_raw[y] = omb_defl.get(y, 1.3074)

    base26 = defl_raw[2026]
    deflator = {y: round(defl_raw[y] / base26, 4) for y in YEARS}  # FY2026 = 1.0000
    return gdp, deflator


def load_mts_tables():
    """Fetch Treasury MTS Tables 4, 5, and 9 for September FYTD of FY2023-FY2026."""
    mts = {4: {}, 5: {}, 9: {}}
    for tbl in (4, 5, 9):
        for yr in [2023, 2024, 2025, 2026]:
            url = (
                f"https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/"
                f"accounting/mts/mts_table_{tbl}"
                f"?filter=record_calendar_month:eq:09,record_fiscal_year:eq:{yr}"
                f"&sort=sequence_number_cd&page[size]=1000"
            )
            raw = fetch_cached(url, f"mts_t{tbl}_{yr}.json")
            mts[tbl][yr] = json.loads(raw.decode("utf-8"))["data"]
    return mts


def build_mts5_tree(rows):
    """Index MTS Table 5 rows by normalized path / parent department."""
    # Map level-1 seq prefix (e.g. '5') -> dept name
    dept_by_prefix = {}
    for r in rows:
        seq = str(r.get("sequence_number_cd", ""))
        lvl = str(r.get("sequence_level_nbr", ""))
        desc = (r.get("classification_desc") or "").strip()
        if lvl == "1" and "." not in seq:
            dept_by_prefix[seq] = desc.rstrip(":")

    # Build lookup: (dept_name, desc_lower) -> list of (seq, lvl, val_billions)
    entries = []
    for r in rows:
        seq = str(r.get("sequence_number_cd", ""))
        lvl = str(r.get("sequence_level_nbr", ""))
        desc = (r.get("classification_desc") or "").strip()
        amt = r.get("current_fytd_net_outly_amt")
        val = to_float(amt) / 1e9 if amt not in (None, "null", "") else None
        prefix = seq.split(".")[0]
        dept = dept_by_prefix.get(prefix, "")
        entries.append((dept, seq, lvl, desc, val))
    return dept_by_prefix, entries


def mts5_val(entries, dept_substr, desc_exact_or_regex, regex=False, level_filter=None):
    total = 0.0
    found = False
    for dept, seq, lvl, desc, val in entries:
        if val is None:
            continue
        if dept_substr and dept_substr.lower() not in dept.lower():
            continue
        if level_filter and lvl not in level_filter:
            continue
        ok = (
            bool(re.search(desc_exact_or_regex, desc, re.I))
            if regex
            else desc.lower() == desc_exact_or_regex.lower()
        )
        if ok:
            total += val
            found = True
    return total if found else 0.0


def mts5_seq_parent_sum(entries, dept_substr, seq_prefix_parent_desc, child_desc):
    """Find a lvl-2 parent matching seq_prefix_parent_desc under dept, then sum child_desc under it."""
    parent_seq = None
    for dept, seq, lvl, desc, val in entries:
        if dept_substr.lower() in dept.lower() and lvl == "2" and seq_prefix_parent_desc.lower() in desc.lower():
            parent_seq = seq
            break
    if not parent_seq:
        return 0.0
    total = 0.0
    for dept, seq, lvl, desc, val in entries:
        if val is None:
            continue
        if seq.startswith(parent_seq + ".") and desc.lower() == child_desc.lower():
            total += val
    return total


def main():
    print("Loading macro GDP & deflators...")
    gdp, deflator = load_macro()

    print("Loading OMB Public Budget Database (FY2007-FY2023)...")
    db_zip_bytes = fetch_cached(
        "https://www.govinfo.gov/content/pkg/BUDGET-2025-DB/zip/BUDGET-2025-DB.zip",
        "BUDGET-2025-DB.zip",
    )
    db_zf = zipfile.ZipFile(io.BytesIO(db_zip_bytes))
    out_rows = read_xlsx_rows(db_zf.read("BUDGET-2025-DB/xls/BUDGET-2025-DB-2.xlsx"))
    rcpt_rows = read_xlsx_rows(db_zf.read("BUDGET-2025-DB/xls/BUDGET-2025-DB-3.xlsx"))

    print("Loading Treasury MTS Tables 4, 5, 9 (FY2023-FY2026)...")
    mts = load_mts_tables()

    # =========================================================================
    # PARSE OMB OUTLAYS (FY2007-FY2023) — units in $thousands -> divide by 1e6 for $B
    # =========================================================================
    ohdr = out_rows[0]
    oy_idx = {y: ohdr.index(str(y)) for y in OMB_YEARS}

    # Buckets for OMB Outlays
    fn_ser = defaultdict(zero_series)       # 3-digit function code ('050', '650', etc.)
    subfn_ser = defaultdict(zero_series)    # 3-digit subfunction code ('551', '571', etc.)
    ag_ser = defaultdict(zero_series)       # Agency Name
    ag_bur_ser = defaultdict(zero_series)   # (Agency Name, Bureau Name)
    ag_acct_ser = defaultdict(zero_series)  # (Agency Name, Account Name)
    dod_branch_cat = defaultdict(zero_series)  # (branch, category)
    omb_total_outlays = zero_series()

    def classify_dod_branch(acct_name: str, bureau_name: str) -> str:
        s = (acct_name + " " + bureau_name).lower()
        if "army" in s:
            return "Army"
        if "navy" in s or "marine corps" in s:
            return "Navy"
        if "air force" in s or "space force" in s:
            return "Air Force"
        return "Defense-Wide"

    def classify_dod_cat(bureau_name: str) -> str:
        b = bureau_name.lower()
        if "military personnel" in b:
            return "Military Personnel"
        if "operation and maintenance" in b:
            return "Operation & Maintenance"
        if "procurement" in b:
            return "Procurement"
        if "research, development" in b:
            return "RDT&E"
        if "military construction" in b or "family housing" in b:
            return "Construction & Housing"
        return "Other"

    for r in out_rows[1:]:
        if len(r) < 12:
            continue
        ag = r[1].strip()
        bur = r[3].strip()
        acct = r[5].strip()
        subfn = r[7].strip().zfill(3)
        fn = subfn[:2] + "0"
        if subfn == "571":
            fn = "570"
        elif subfn.startswith("55"):
            fn = "550"

        for y in OMB_YEARS:
            idx = oy_idx[y]
            if idx >= len(r):
                continue
            v = to_float(r[idx]) / 1e6  # $thousands -> $billions
            if v == 0.0:
                continue
            omb_total_outlays[y] += v
            fn_ser[fn][y] += v
            subfn_ser[subfn][y] += v
            ag_ser[ag][y] += v
            ag_bur_ser[(ag, bur)][y] += v
            ag_acct_ser[(ag, acct)][y] += v
            if ag == "Department of Defense--Military Programs":
                br = classify_dod_branch(acct, bur)
                cat = classify_dod_cat(bur)
                dod_branch_cat[(br, cat)][y] += v
                dod_branch_cat[(br, "TOTAL")][y] += v

    # =========================================================================
    # PARSE OMB RECEIPTS (FY2007-FY2023)
    # =========================================================================
    rhdr = rcpt_rows[0]
    ry_idx = {y: rhdr.index(str(y)) for y in OMB_YEARS}

    rcpt_cat = defaultdict(zero_series)
    rcpt_sub = defaultdict(zero_series)
    rcpt_acct = defaultdict(zero_series)
    omb_total_rcpts = zero_series()

    for r in rcpt_rows[1:]:
        if len(r) < 12:
            continue
        cat = r[1].strip()
        sub = r[3].strip()
        acct = r[9].strip()
        for y in OMB_YEARS:
            idx = ry_idx[y]
            if idx >= len(r):
                continue
            v = to_float(r[idx]) / 1e6
            if v == 0.0:
                continue
            omb_total_rcpts[y] += v
            rcpt_cat[cat][y] += v
            rcpt_sub[(cat, sub)][y] += v
            rcpt_acct[(cat, acct)][y] += v

    # =========================================================================
    # FILL FY2024-FY2026 FROM TREASURY MTS TABLES 9, 4, AND 5
    # =========================================================================
    # Function name -> 3-digit code mapping for MTS Table 9
    MTS9_FN_MAP = {
        "National Defense": "050",
        "International Affairs": "150",
        "General Science, Space, and Technology": "250",
        "Energy": "270",
        "Natural Resources and Environment": "300",
        "Agriculture": "350",
        "Commerce and Housing Credit": "370",
        "Transportation": "400",
        "Community and Regional Development": "450",
        "Education, Training, Employment, and Social Services": "500",
        "Health": "550",
        "Medicare": "570",
        "Income Security": "600",
        "Social Security": "650",
        "Veterans Benefits and Services": "700",
        "Administration of Justice": "750",
        "General Government": "800",
        "Net Interest": "900",
        "Undistributed Offsetting Receipts": "950",
    }

    total_outlays = dict(omb_total_outlays)
    total_rcpts = dict(omb_total_rcpts)

    for y in MTS_YEARS:
        # Table 9: Functions & Top Receipts
        for r in mts[9][y]:
            desc = (r.get("classification_desc") or "").strip()
            seq = str(r.get("sequence_number_cd", ""))
            amt = r.get("current_fytd_rcpt_outly_amt")
            if amt in (None, "null", ""):
                continue
            v = to_float(amt) / 1e9
            if seq == "1.8":
                total_rcpts[y] = v
            elif seq == "2.20":
                total_outlays[y] = v
            elif desc in MTS9_FN_MAP:
                fn_ser[MTS9_FN_MAP[desc]][y] = v

        # Table 4: Detailed Receipts
        t4 = mts[4][y]
        def t4_val(desc_substr, exact=False):
            for r in t4:
                d = (r.get("classification_desc") or "").strip()
                a = r.get("current_fytd_net_rcpt_amt")
                if a in (None, "null", ""):
                    continue
                if (d.lower() == desc_substr.lower()) if exact else (desc_substr.lower() in d.lower()):
                    return to_float(a) / 1e9
            return 0.0

        rcpt_cat["Individual Income Taxes"][y] = t4_val("Total -- Individual Income Taxes", True)
        rcpt_cat["Corporation Income Taxes"][y] = t4_val("Corporation Income Taxes", True)
        rcpt_cat["Social Insurance Taxes and Contributions"][y] = t4_val("Total -- Social Insurance and Retirement Receipts", True)
        rcpt_cat["Excise Taxes"][y] = t4_val("Total -- Excise Taxes", True)
        rcpt_cat["Estate and Gift Taxes"][y] = t4_val("Estate and Gift Taxes", True)
        rcpt_cat["Customs Duties"][y] = t4_val("Customs Duties", True)
        rcpt_cat["Misc. Governmental Receipts"][y] = t4_val("Total -- Miscellaneous Receipts", True)

        # Receipt sub-rows FY2024-2026
        rcpt_sub[("Social Insurance", "OASI")][y] = t4_val("Total -- Federal Old-Age and Survivors Insurance Trust Fund", True)
        rcpt_sub[("Social Insurance", "DI")][y] = t4_val("Total -- Federal Disability Insurance Trust Fund", True)
        rcpt_sub[("Social Insurance", "HI")][y] = t4_val("Total -- Federal Hospital Insurance Trust Fund", True)
        rcpt_sub[("Social Insurance", "UI")][y] = t4_val("Total -- Unemployment Insurance", True)

        rcpt_sub[("Excise", "Highway")][y] = t4_val("Highway Trust Fund", True)
        rcpt_sub[("Excise", "Airport")][y] = t4_val("Airport and Airway Trust Fund", True)
        rcpt_sub[("Misc", "Fed")][y] = t4_val("Deposit of Earnings, Federal Reserve System", True)

    # Extract matching OMB receipt sub-rows for FY2007-FY2023!
    for r in rcpt_rows[1:]:
        if len(r) < 12:
            continue
        cat = r[1].strip()
        sub = r[3].strip()
        acct = r[9].strip().lower()
        for y in OMB_YEARS:
            idx = ry_idx[y]
            if idx >= len(r):
                continue
            v = to_float(r[idx]) / 1e6
            if v == 0.0:
                continue
            if cat == "Social Insurance Taxes and Contributions":
                if "foasi" in acct or "old-age and survivors" in acct or "oasi" in acct:
                    rcpt_sub[("Social Insurance", "OASI")][y] += v
                elif "fdi," in acct or "fdi " in acct or "disability insurance" in acct:
                    rcpt_sub[("Social Insurance", "DI")][y] += v
                elif "fhi " in acct or "fhi," in acct or "hospital insurance" in acct:
                    rcpt_sub[("Social Insurance", "HI")][y] += v
                elif "unemployment" in sub.lower() or "unemployment" in acct:
                    rcpt_sub[("Social Insurance", "UI")][y] += v
            elif cat == "Excise Taxes":
                if "highway" in sub.lower() or "highway" in acct:
                    rcpt_sub[("Excise", "Highway")][y] += v
                elif "airport" in sub.lower() or "airport" in acct:
                    rcpt_sub[("Excise", "Airport")][y] += v
            elif cat == "Misc. Governmental Receipts":
                if "federal reserve" in acct or "deposits of earnings" in acct:
                    rcpt_sub[("Misc", "Fed")][y] += v

    # =========================================================================
    # EXTRACT DETAILED PROGRAM / BUREAU SERIES ACROSS ALL 20 YEARS (OMB + MTS5)
    # =========================================================================
    # Helper to sum OMB rows matching a predicate
    def omb_sum(pred):
        s = zero_series()
        for r in out_rows[1:]:
            if len(r) < 12:
                continue
            if pred(r[1].strip(), r[3].strip(), r[5].strip(), r[7].strip().zfill(3), r[9].strip()):
                for y in OMB_YEARS:
                    idx = oy_idx[y]
                    if idx < len(r):
                        s[y] += to_float(r[idx]) / 1e6
        return s

    # Key Program Series (FY2007-2023 from OMB, then fill FY2024-2026 from MTS Table 5)
    prog = {}

    # Social Security sub-programs
    prog["ss_oasi"] = omb_sum(lambda ag, b, a, sf, bea: sf == "651" and "old-age and survivors" in a.lower())
    prog["ss_di"] = omb_sum(lambda ag, b, a, sf, bea: sf == "651" and "disability insurance" in a.lower())

    # Medicare & Health sub-programs
    prog["medicare"] = dict(fn_ser["570"])
    prog["medicaid_chip"] = omb_sum(
        lambda ag, b, a, sf, bea: sf == "551" and ("medicaid" in a.lower() or "children's health insurance" in a.lower())
    )
    prog["nih"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "national institutes of health" in b.lower())

    # Net Interest sub-programs
    prog["gross_interest"] = omb_sum(lambda ag, b, a, sf, bea: sf == "901")

    # National Defense by branch & category (OMB 2007-2023 already in dod_branch_cat)
    for br in ("Army", "Navy", "Air Force", "Defense-Wide"):
        prog[f"dod_{br}_total"] = dict(dod_branch_cat[(br, "TOTAL")])
        for cat in ("Military Personnel", "Operation & Maintenance", "Procurement", "RDT&E"):
            prog[f"dod_{br}_{cat}"] = dict(dod_branch_cat[(br, cat)])
    prog["dod_nnsa"] = omb_sum(lambda ag, b, a, sf, bea: sf == "053")

    # Income Security sub-programs
    prog["snap_nutr"] = omb_sum(lambda ag, b, a, sf, bea: sf == "605")
    prog["fed_mil_retire"] = omb_sum(lambda ag, b, a, sf, bea: sf == "602")
    prog["ui_outlays"] = omb_sum(lambda ag, b, a, sf, bea: sf == "603")
    prog["housing_assist"] = omb_sum(lambda ag, b, a, sf, bea: sf == "604")
    prog["ssi_outlays"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Social Security Administration" and "supplemental security income" in a.lower())

    # Veterans sub-programs
    prog["va_health"] = omb_sum(lambda ag, b, a, sf, bea: sf == "703")
    prog["va_benefits"] = omb_sum(lambda ag, b, a, sf, bea: sf in ("701", "702"))

    # Education sub-programs
    prog["ed_student_aid"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Education" and "student aid" in b.lower())
    prog["ed_k12_sped"] = omb_sum(
        lambda ag, b, a, sf, bea: ag == "Department of Education"
        and ("elementary and secondary" in b.lower() or "special education" in b.lower())
    )

    # Department Totals (OMB 2007-2023)
    DEPT_LIST = [
        ("hhs", "Department of Health and Human Services", "#1d6576"),
        ("ssa", "Social Security Administration", "#2b7a78"),
        ("treasury", "Department of the Treasury", "#b84a39"),
        ("dod", "Department of Defense--Military Programs", "#345995"),
        ("va", "Department of Veterans Affairs", "#5c6bc0"),
        ("usda", "Department of Agriculture", "#3a8d5c"),
        ("opm", "Office of Personnel Management", "#7b6d8d"),
        ("dot", "Department of Transportation", "#d9822b"),
        ("dhs", "Department of Homeland Security", "#a44a3f"),
        ("ed", "Department of Education", "#4c86a8"),
        ("hud", "Department of Housing and Urban Development", "#8f6593"),
        ("def_civil", "Other Defense--Civil Programs", "#61707d"),
        ("dol", "Department of Labor", "#c07b39"),
        ("doe", "Department of Energy", "#2e7d6f"),
        ("doj", "Department of Justice", "#6d597a"),
        ("state_iap", "Department of State & Foreign Aid (USAID)", "#4f772d"),
        ("nasa", "National Aeronautics and Space Administration", "#2c6e91"),
        ("epa", "Environmental Protection Agency", "#388e3c"),
        ("doi", "Department of the Interior", "#8d6e63"),
        ("commerce", "Department of Commerce", "#546e7a"),
        ("sba", "Small Business Administration", "#9e6b43"),
        ("corps", "Corps of Engineers--Civil Works", "#457b9d"),
        ("nsf", "National Science Foundation", "#3d85c6"),
        ("judicial", "Judicial Branch", "#5c5470"),
        ("legislative", "Legislative Branch", "#6c757d"),
    ]
    dept_ser = {}
    for did, dname, _c in DEPT_LIST:
        if did == "state_iap":
            dept_ser[did] = add_series(
                ag_ser["Department of State"], ag_ser["International Assistance Programs"]
            )
        else:
            dept_ser[did] = dict(ag_ser[dname])

    # Department Bureau series (OMB 2007-2023)
    bur = {}
    # HHS bureaus
    bur["hhs_cms"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "centers for medicare" in b.lower())
    bur["hhs_acf"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "children and families" in b.lower())
    bur["hhs_nih"] = dict(prog["nih"])
    bur["hhs_cdc"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "disease control" in b.lower())
    bur["hhs_hrsa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "health resources and services" in b.lower())
    bur["hhs_ihs"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "indian health" in b.lower())
    bur["hhs_samhsa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "mental health services" in b.lower())
    bur["hhs_fda"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Health and Human Services" and "food and drug" in b.lower())

    # Treasury bureaus
    bur["tr_interest"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of the Treasury" and "interest on the public debt" in b.lower())
    bur["tr_irs"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of the Treasury" and "internal revenue service" in b.lower())

    # USDA bureaus
    bur["usda_fns"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Agriculture" and "food and nutrition" in b.lower())
    bur["usda_farm"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Agriculture" and ("farm service" in b.lower() or "risk management" in b.lower() or "commodity credit" in a.lower()))
    bur["usda_fs"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Agriculture" and "forest service" in b.lower())

    # DHS bureaus
    bur["dhs_fema"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "emergency management" in b.lower())
    bur["dhs_cbp"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "customs and border" in b.lower())
    bur["dhs_ice"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "immigration and customs" in b.lower())
    bur["dhs_uscg"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "coast guard" in b.lower())
    bur["dhs_tsa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "transportation security" in b.lower())
    bur["dhs_uscis"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Homeland Security" and "citizenship and immigration" in b.lower())

    # DOT bureaus
    bur["dot_fhwa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Transportation" and "federal highway" in b.lower())
    bur["dot_faa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Transportation" and "federal aviation" in b.lower())
    bur["dot_fta"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Transportation" and "federal transit" in b.lower())

    # HUD bureaus
    bur["hud_pih"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Housing and Urban Development" and "public and indian housing" in b.lower())
    bur["hud_cpd"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Housing and Urban Development" and "community planning" in b.lower())
    bur["hud_hp"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Housing and Urban Development" and b.lower() == "housing programs")

    # DOJ bureaus
    bur["doj_fbi"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Justice" and "federal bureau of investigation" in b.lower())
    bur["doj_bop"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Justice" and "federal prison" in b.lower())
    bur["doj_dea"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Justice" and "drug enforcement" in b.lower())
    bur["doj_atf"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Justice" and "alcohol, tobacco" in b.lower())

    # DOE bureaus
    bur["doe_nnsa"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Energy" and "national nuclear security" in b.lower())
    bur["doe_energy"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Energy" and "energy programs" in b.lower())
    bur["doe_env"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Energy" and "environmental and other defense" in b.lower())

    # DOL bureaus
    bur["dol_eta"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Labor" and "employment and training" in b.lower())
    bur["dol_osha"] = omb_sum(lambda ag, b, a, sf, bea: ag == "Department of Labor" and "occupational safety" in b.lower())

    # State vs IAP
    bur["state_only"] = dict(ag_ser["Department of State"])
    bur["iap_only"] = dict(ag_ser["International Assistance Programs"])

    # Fill FY2024-FY2026 for ALL programs & bureaus from Treasury MTS Table 5!
    MTS5_DEPT_EXACT = {
        "hhs": "Total--Department of Health and Human Services",
        "ssa": "Total--Social Security Administration",
        "treasury": "Total--Department of the Treasury",
        "dod": "Total--Department of Defense--Military Programs",
        "va": "Total--Department of Veterans Affairs",
        "usda": "Total--Department of Agriculture",
        "opm": "Total--Office of Personnel Management",
        "dot": "Total--Department of Transportation",
        "dhs": "Total--Department of Homeland Security",
        "ed": "Total--Department of Education",
        "hud": "Total--Department of Housing and Urban Development",
        "def_civil": "Total--Other Defense Civil Programs",
        "dol": "Total--Department of Labor",
        "doe": "Total--Department of Energy",
        "doj": "Total--Department of Justice",
        "nasa": "Total--National Aeronautics and Space Administration",
        "epa": "Total--Environmental Protection Agency",
        "doi": "Total--Department of the Interior",
        "commerce": "Total--Department of Commerce",
        "sba": "Total--Small Business Administration",
        "corps": "Total--Corps of Engineers",
        "nsf": "Total--National Science Foundation",
        "judicial": "Total--Judicial Branch",
        "legislative": "Total--Legislative Branch",
    }

    for y in MTS_YEARS:
        _dm, entries = build_mts5_tree(mts[5][y])

        # Department totals
        for did, total_desc in MTS5_DEPT_EXACT.items():
            dept_ser[did][y] = mts5_val(entries, "", total_desc)
        st_v = mts5_val(entries, "", "Total--Department of State")
        iap_v = mts5_val(entries, "", "Total--International Assistance Programs")
        dept_ser["state_iap"][y] = st_v + iap_v
        bur["state_only"][y] = st_v
        bur["iap_only"][y] = iap_v

        # Social Security programs
        prog["ss_oasi"][y] = mts5_val(entries, "Social Security Administration", "Total--Federal Old-Age and Survivors Insurance Trust Fund (Off-Budget)")
        prog["ss_di"][y] = mts5_val(entries, "Social Security Administration", "Total--Federal Disability Insurance Trust Fund (Off-Budget)")
        prog["ssi_outlays"][y] = mts5_val(entries, "Social Security Administration", "Supplemental Security Income Program")

        # Medicare & Health programs
        prog["medicare"][y] = fn_ser["570"][y]
        prog["medicaid_chip"][y] = (
            mts5_val(entries, "Health and Human Services", "Grants to States for Medicaid")
            + mts5_val(entries, "Health and Human Services", "Children's Health Insurance Fund")
        )
        prog["nih"][y] = mts5_val(entries, "Health and Human Services", "National Institutes of Health")

        # Gross Interest
        prog["gross_interest"][y] = mts5_val(entries, "Treasury", "Total--Interest on the Public Debt")

        # DoD branches & categories from MTS5
        branch_mts_label = {
            "Army": "Department of the Army",
            "Navy": "Department of the Navy",
            "Air Force": "Department of the Air Force",
            "Defense-Wide": "Defense Agencies",
        }
        cat_mts_parent = {
            "Military Personnel": "Military Personnel",
            "Operation & Maintenance": "Operation and Maintenance",
            "Procurement": "Procurement",
            "RDT&E": "Research, Development, Test, and Evaluation",
        }
        for br, mts_br in branch_mts_label.items():
            # Total across all DoD sections for this branch
            br_tot = mts5_val(entries, "Defense--Military", mts_br, level_filter={"3"})
            prog[f"dod_{br}_total"][y] = br_tot
            for cat, parent_hdr in cat_mts_parent.items():
                prog[f"dod_{br}_{cat}"][y] = mts5_seq_parent_sum(entries, "Defense--Military", parent_hdr, mts_br)

        # NNSA Atomic Energy Defense
        prog["dod_nnsa"][y] = (
            mts5_val(entries, "Energy", "Total--National Nuclear Security Administration")
            + mts5_val(entries, "Energy", "Total--Environmental and Other Defense Activities")
        )
        if prog["dod_nnsa"][y] == 0:
            prog["dod_nnsa"][y] = (
                mts5_val(entries, "Energy", "Weapons Activities")
                + mts5_val(entries, "Energy", "Defense Nuclear Nonproliferation")
                + mts5_val(entries, "Energy", "Naval Reactors")
                + mts5_val(entries, "Energy", "Defense Environmental Cleanup")
            )

        # Income security programs
        prog["snap_nutr"][y] = mts5_val(entries, "Agriculture", "Total--Food and Nutrition Service")
        prog["fed_mil_retire"][y] = (
            mts5_val(entries, "Personnel Management", "Civil Service Retirement and Disability Fund")
            + mts5_val(entries, "Other Defense Civil", "Military Retirement Fund")
        )
        if prog["fed_mil_retire"][y] < 50:
            # Fallback if titled slightly differently in MTS5
            prog["fed_mil_retire"][y] = (
                mts5_val(entries, "Personnel Management", r"Civil Service Retirement", regex=True)
                + mts5_val(entries, "Other Defense Civil", r"Military Retirement", regex=True)
            )
        prog["ui_outlays"][y] = mts5_val(entries, "Labor", "Unemployment Trust Fund")
        if prog["ui_outlays"][y] < 5:
            prog["ui_outlays"][y] = mts5_val(entries, "Labor", r"Unemployment", regex=True, level_filter={"3", "4"})
        prog["housing_assist"][y] = (
            mts5_val(entries, "Housing and Urban Development", "Total--Public and Indian Housing Programs")
            + mts5_val(entries, "Housing and Urban Development", "HUD Project-Based Rental Assistance")
        )

        # Veterans programs (sum all VHA children under 17.2.*)
        vha_sum = sum(
            val for dept, seq, lvl, desc, val in entries
            if val is not None and "veterans affairs" in dept.lower() and seq.startswith("17.2.") and lvl == "3"
        )
        prog["va_health"][y] = vha_sum or mts5_val(entries, "Veterans Affairs", "Medical Services")
        prog["va_benefits"][y] = mts5_val(entries, "Veterans Affairs", "Total--Benefits Programs")

        # Education programs
        prog["ed_student_aid"][y] = mts5_val(entries, "Education", "Total--Office of Federal Student Aid")
        prog["ed_k12_sped"][y] = (
            mts5_val(entries, "Education", "Total--Office of Elementary and Secondary Education")
            + mts5_val(entries, "Education", "Special Education")
        )

        # Department Bureaus FY2024-2026 (net out CMS intrabudgetary trust-fund transfer to match OMB CMS definition)
        cms_gross = mts5_val(entries, "Health and Human Services", "Total--Centers for Medicare and Medicaid Services")
        cms_xfer = mts5_val(entries, "Health and Human Services", "Payments to Health Care Trust Funds")
        bur["hhs_cms"][y] = cms_gross - cms_xfer
        bur["hhs_acf"][y] = mts5_val(entries, "Health and Human Services", "Total--Administration for Children and Families")
        bur["hhs_nih"][y] = prog["nih"][y]
        bur["hhs_cdc"][y] = mts5_val(entries, "Health and Human Services", "Centers for Disease Control and Prevention")
        bur["hhs_hrsa"][y] = mts5_val(entries, "Health and Human Services", "Health Resources and Services Administration")
        bur["hhs_ihs"][y] = mts5_val(entries, "Health and Human Services", "Indian Health Service")
        bur["hhs_samhsa"][y] = mts5_val(entries, "Health and Human Services", "Substance Abuse and Mental Health Services Administration")
        bur["hhs_fda"][y] = mts5_val(entries, "Health and Human Services", "Food and Drug Administration")

        bur["tr_interest"][y] = prog["gross_interest"][y]
        bur["tr_irs"][y] = mts5_val(entries, "Treasury", "Total--Internal Revenue Service")

        bur["usda_fns"][y] = mts5_val(entries, "Agriculture", "Total--Food and Nutrition Service")
        bur["usda_farm"][y] = (
            mts5_val(entries, "Agriculture", "Total--Farm Service Agency")
            + mts5_val(entries, "Agriculture", "Federal Crop Insurance Corporation Fund")
        )
        bur["usda_fs"][y] = mts5_val(entries, "Agriculture", "Total--Forest Service")

        bur["dhs_fema"][y] = mts5_val(entries, "Homeland Security", "Total--Federal Emergency Management Agency")
        bur["dhs_cbp"][y] = mts5_val(entries, "Homeland Security", "U.S. Customs and Border Protection")
        bur["dhs_ice"][y] = mts5_val(entries, "Homeland Security", "Immigration and Customs Enforcement")
        bur["dhs_uscg"][y] = mts5_val(entries, "Homeland Security", "United States Coast Guard")
        bur["dhs_tsa"][y] = mts5_val(entries, "Homeland Security", "Transportation Security Administration")
        bur["dhs_uscis"][y] = mts5_val(entries, "Homeland Security", "Citizenship and Immigration Services")

        bur["dot_fhwa"][y] = mts5_val(entries, "Transportation", "Total--Federal Highway Administration")
        bur["dot_faa"][y] = mts5_val(entries, "Transportation", "Total--Federal Aviation Administration")
        bur["dot_fta"][y] = mts5_val(entries, "Transportation", "Total--Federal Transit Administration")

        bur["hud_pih"][y] = mts5_val(entries, "Housing and Urban Development", "Total--Public and Indian Housing Programs")
        bur["hud_cpd"][y] = mts5_val(entries, "Housing and Urban Development", "Total--Community Planning and Development")
        bur["hud_hp"][y] = mts5_val(entries, "Housing and Urban Development", "Total--Housing Programs")

        bur["doj_fbi"][y] = mts5_val(entries, "Justice", "Federal Bureau of Investigation")
        bur["doj_bop"][y] = mts5_val(entries, "Justice", "Federal Prison System")
        bur["doj_dea"][y] = mts5_val(entries, "Justice", "Drug Enforcement Administration")
        bur["doj_atf"][y] = mts5_val(entries, "Justice", "Bureau of Alcohol, Tobacco, Firearms, and Explosives")

        bur["doe_nnsa"][y] = (
            mts5_val(entries, "Energy", "Total--National Nuclear Security Administration")
            or (
                mts5_val(entries, "Energy", "Weapons Activities")
                + mts5_val(entries, "Energy", "Defense Nuclear Nonproliferation")
                + mts5_val(entries, "Energy", "Naval Reactors")
            )
        )
        bur["doe_energy"][y] = mts5_val(entries, "Energy", "Total--Energy Programs")
        bur["doe_env"][y] = (
            mts5_val(entries, "Energy", "Total--Environmental and Other Defense Activities")
            or mts5_val(entries, "Energy", "Defense Environmental Cleanup")
        )

        bur["dol_eta"][y] = mts5_val(entries, "Labor", "Total--Employment and Training Administration")
        bur["dol_osha"][y] = mts5_val(entries, "Labor", "Occupational Safety and Health Administration")

    # =========================================================================
    # DIAGNOSTIC CHECK: FY2023 (OMB) vs FY2024 (MTS) CONTINUITY CHECK
    # =========================================================================
    print("\n=== CONTINUITY CHECK (FY2022 -> FY2023 OMB -> FY2024 MTS -> FY2026 MTS) ===")
    for label, s in [
        ("Total Outlays", total_outlays),
        ("Total Revenues", total_rcpts),
        ("Social Security (650)", fn_ser["650"]),
        ("  SS OASI", prog["ss_oasi"]),
        ("  SS DI", prog["ss_di"]),
        ("Medicare (570)", fn_ser["570"]),
        ("Health (550)", fn_ser["550"]),
        ("  Medicaid+CHIP", prog["medicaid_chip"]),
        ("  NIH", prog["nih"]),
        ("Net Interest (900)", fn_ser["900"]),
        ("  Gross Interest", prog["gross_interest"]),
        ("National Defense (050)", fn_ser["050"]),
        ("  Army", prog["dod_Army_total"]),
        ("  Navy", prog["dod_Navy_total"]),
        ("  Air Force", prog["dod_Air Force_total"]),
        ("  Defense-Wide", prog["dod_Defense-Wide_total"]),
        ("  NNSA/Atomic Def", prog["dod_nnsa"]),
        ("Income Security (600)", fn_ser["600"]),
        ("  SNAP & Nutrition", prog["snap_nutr"]),
        ("  Fed & Mil Retire", prog["fed_mil_retire"]),
        ("  UI Outlays", prog["ui_outlays"]),
        ("  Housing Assist", prog["housing_assist"]),
        ("  SSI", prog["ssi_outlays"]),
        ("Veterans (700)", fn_ser["700"]),
        ("  VA Health", prog["va_health"]),
        ("  VA Benefits", prog["va_benefits"]),
        ("Education (500)", fn_ser["500"]),
        ("  Student Aid", prog["ed_student_aid"]),
        ("  K-12 & SpEd", prog["ed_k12_sped"]),
        ("DHS: CBP", bur["dhs_cbp"]),
        ("DHS: ICE", bur["dhs_ice"]),
        ("DHS: FEMA", bur["dhs_fema"]),
        ("Rev: Individual", rcpt_cat["Individual Income Taxes"]),
        ("Rev: Payroll", rcpt_cat["Social Insurance Taxes and Contributions"]),
        ("  Payroll OASI", rcpt_sub[("Social Insurance", "OASI")]),
        ("  Payroll HI", rcpt_sub[("Social Insurance", "HI")]),
        ("Rev: Corporate", rcpt_cat["Corporation Income Taxes"]),
        ("Rev: Customs/Tariffs", rcpt_cat["Customs Duties"]),
        ("Rev: Excise", rcpt_cat["Excise Taxes"]),
    ]:
        print(f"  {label:28s}: 22={s[2022]:8.1f}  23={s[2023]:8.1f}  24={s[2024]:8.1f}  25={s[2025]:8.1f}  26={s[2026]:8.1f}")

    # =========================================================================
    # BUILD VIEW 1: BY BUDGET FUNCTION & PROGRAM
    # =========================================================================
    def build_dod_branch_node(br_key, label, color):
        parent = prog[f"dod_{br_key}_total"]
        specs = [
            (f"dod-{br_key.lower()}-pers", "Military Personnel", prog[f"dod_{br_key}_Military Personnel"], "#4a77b5", None, None),
            (f"dod-{br_key.lower()}-om", "Operation & Maintenance", prog[f"dod_{br_key}_Operation & Maintenance"], "#345995", None, None),
            (f"dod-{br_key.lower()}-proc", "Procurement", prog[f"dod_{br_key}_Procurement"], "#243e6b", None, None),
            (f"dod-{br_key.lower()}-rdte", "Research, Development, Test & Evaluation (RDT&E)", prog[f"dod_{br_key}_RDT&E"], "#6b93c9", None, None),
        ]
        ch = ensure_exact_children(parent, specs, f"dod-{br_key.lower()}-other", "Construction, Housing & Other", "outlay")
        return (f"dod-{br_key.lower()}", label, parent, color, None, ch)

    # Combined super-buckets
    med_health_ser = add_series(fn_ser["570"], fn_ser["550"])
    infra_ser = zero_series()
    for code in ("400", "450", "350", "300", "250", "270"):
        infra_ser = add_series(infra_ser, fn_ser[code])
    justice_other_ser = zero_series()
    for code in ("750", "150", "370", "800", "950"):
        justice_other_ser = add_series(justice_other_ser, fn_ser[code])

    # Build top-level function families
    fn_ss_ch = ensure_exact_children(
        fn_ser["650"],
        [
            ("ss-oasi", "Old-Age & Survivors Insurance (OASI)", prog["ss_oasi"], "#1d6576", "Retirement & survivor monthly benefits", None),
            ("ss-di", "Disability Insurance (DI)", prog["ss_di"], "#2b7a78", "SSDI monthly disability benefits", None),
        ],
        "ss-admin-other",
        "Administration & Trust Offsets",
        "outlay",
    )

    fn_health_ch = ensure_exact_children(
        med_health_ser,
        [
            ("fn-medicare", "Medicare (Parts A, B & D, Net)", prog["medicare"], "#2b7a78", "Senior & disability health insurance", None),
            ("fn-medicaid", "Medicaid & CHIP", prog["medicaid_chip"], "#3a8d5c", "Federal-state healthcare for low-income families & seniors", None),
            ("fn-nih", "National Institutes of Health (NIH)", prog["nih"], "#4c86a8", "Public biomedical research", None),
        ],
        "fn-health-other",
        "ACA Premium Credits, CDC, FDA, SAMHSA & Other Health",
        "outlay",
    )

    fn_int_ch = ensure_exact_children(
        fn_ser["900"],
        [
            ("fn-gross-interest", "Gross Interest on Treasury Public Debt", prog["gross_interest"], "#b84a39", "Total interest paid on federal Treasury securities", None),
        ],
        "fn-interest-offsets",
        "Intragovernmental Trust Fund & Other Interest Offsets",
        "outlay",
    )

    fn_def_ch = ensure_exact_children(
        fn_ser["050"],
        [
            build_dod_branch_node("Army", "Department of the Army", "#345995"),
            build_dod_branch_node("Navy", "Department of the Navy & Marine Corps", "#274c77"),
            build_dod_branch_node("Air Force", "Department of the Air Force & Space Force", "#467599"),
            ("dod-defense-wide", "Defense-Wide Agencies (Health, DARPA, Intel)", prog["dod_Defense-Wide_total"], "#6096ba", None, None),
            ("dod-nnsa", "Atomic Energy Defense (DOE / NNSA)", prog["dod_nnsa"], "#5c6bc0", "Nuclear warheads, naval reactors & defense cleanup", None),
        ],
        "dod-other",
        "Other Defense-Related Activities & Offsets",
        "outlay",
    )

    fn_incsec_ch = ensure_exact_children(
        fn_ser["600"],
        [
            ("inc-retire", "Federal Civilian & Military Retirement", prog["fed_mil_retire"], "#7b6d8d", None, None),
            ("inc-snap", "SNAP & Child Nutrition (USDA)", prog["snap_nutr"], "#3a8d5c", None, None),
            ("inc-ssi", "Supplemental Security Income (SSI)", prog["ssi_outlays"], "#4c86a8", None, None),
            ("inc-housing", "Housing Assistance (HUD Rental Aid)", prog["housing_assist"], "#8f6593", None, None),
            ("inc-ui", "Unemployment Insurance", prog["ui_outlays"], "#d9822b", None, None),
        ],
        "inc-other",
        "EITC, Child Tax Credit, TANF & Family Support",
        "outlay",
    )

    fn_va_ch = ensure_exact_children(
        fn_ser["700"],
        [
            ("va-benefits", "Veterans Compensation, Pensions & GI Bill", prog["va_benefits"], "#5c6bc0", None, None),
            ("va-health", "Veterans Healthcare (VHA Medical Care)", prog["va_health"], "#3d5a80", None, None),
        ],
        "va-other",
        "Other Veterans Services & Facilities",
        "outlay",
    )

    fn_ed_ch = ensure_exact_children(
        fn_ser["500"],
        [
            ("ed-student-aid", "Federal Student Aid & Direct Loans", prog["ed_student_aid"], "#4c86a8", "Includes loan re-estimates & Pell Grants", None),
            ("ed-k12", "Elementary, Secondary & Special Education", prog["ed_k12_sped"], "#2c6e91", "Title I & IDEA grants", None),
        ],
        "ed-other",
        "Job Training, Social Services, Head Start & Higher Ed Offsets",
        "outlay",
    )

    fn_infra_ch = [
        make_node("fn-400", "Transportation (Highways, Aviation/FAA, Transit & Rail)", "outlay", fn_ser["400"], "#d9822b"),
        make_node("fn-450", "Community, Regional & Disaster Relief (FEMA / HUD)", "outlay", fn_ser["450"], "#c07b39"),
        make_node("fn-350", "Agriculture & Farm Programs", "outlay", fn_ser["350"], "#4f772d"),
        make_node("fn-300", "Natural Resources & Environment (EPA, Parks, Water)", "outlay", fn_ser["300"], "#388e3c"),
        make_node("fn-250", "General Science, Space & Technology (NASA, NSF, DOE)", "outlay", fn_ser["250"], "#2c6e91"),
        make_node("fn-270", "Energy (Non-Defense Grid, R&D & Reserves)", "outlay", fn_ser["270"], "#2e7d6f"),
    ]

    fn_just_ch = [
        make_node("fn-750", "Administration of Justice (FBI, Prisons, CBP/ICE, Courts)", "outlay", fn_ser["750"], "#6d597a"),
        make_node("fn-150", "International Affairs (State Dept. & Foreign Aid)", "outlay", fn_ser["150"], "#546e7a"),
        make_node("fn-370", "Commerce & Housing Credit (FDIC, SBA, Postal, Telecom)", "outlay", fn_ser["370"], "#9e6b43"),
        make_node("fn-800", "General Government (IRS, Congress, GSA, Treasury)", "outlay", fn_ser["800"], "#6c757d"),
        make_node("fn-950", "Undistributed Offsetting Receipts (Spectrum, Oil Leases, Agency Shares)", "outlay", fn_ser["950"], "#8d99ae", "Negative outlays that reduce total federal spending"),
    ]

    outlays_by_fn_children = ensure_exact_children(
        total_outlays,
        [
            ("fn-650", "Social Security", fn_ser["650"], "#1d6576", "Old-age, survivors & disability trust funds", fn_ss_ch),
            ("fn-health", "Medicare & Health", med_health_ser, "#2b7a78", "Medicare, Medicaid, CHIP, NIH, CDC & ACA", fn_health_ch),
            ("fn-900", "Net Interest on National Debt", fn_ser["900"], "#b84a39", "Fastest-growing federal outlay since 2022 rate hikes", fn_int_ch),
            ("fn-050", "National Defense", fn_ser["050"], "#345995", "DoD military services + DOE/NNSA nuclear programs", fn_def_ch),
            ("fn-600", "Income Security & Safety Net", fn_ser["600"], "#d9822b", "SNAP, retirement, housing aid, SSI, UI, EITC/CTC", fn_incsec_ch),
            ("fn-700", "Veterans Benefits & Services", fn_ser["700"], "#5c6bc0", "VA healthcare, disability compensation & GI Bill", fn_va_ch),
            ("fn-500", "Education, Training & Social Services", fn_ser["500"], "#4c86a8", "K-12, Pell/student loans & workforce training", fn_ed_ch),
            ("fn-infra", "Infrastructure, Science, Energy & Environment", infra_ser, "#388e3c", "Transportation, FEMA, USDA, EPA, NASA, NSF & DOE", fn_infra_ch),
            ("fn-just", "Justice, Foreign Affairs, Commerce & Offsets", justice_other_ser, "#6d597a", "Courts, FBI/DHS enforcement, State, FDIC/SBA & offsetting receipts", fn_just_ch),
        ],
        "fn-rounding",
        "Statistical / Accounting Adjustment",
        "outlay",
    )

    # Revenues Tree (shared in both views)
    rev_payroll_ch = ensure_exact_children(
        rcpt_cat["Social Insurance Taxes and Contributions"],
        [
            ("rev-oasi", "Social Security — Old-Age & Survivors (OASI)", rcpt_sub[("Social Insurance", "OASI")], "#1d6576", None, None),
            ("rev-hi", "Medicare — Hospital Insurance (Part A)", rcpt_sub[("Social Insurance", "HI")], "#2b7a78", None, None),
            ("rev-di", "Social Security — Disability (DI)", rcpt_sub[("Social Insurance", "DI")], "#4c86a8", None, None),
            ("rev-ui", "Unemployment Insurance Taxes", rcpt_sub[("Social Insurance", "UI")], "#d9822b", None, None),
        ],
        "rev-retire-other",
        "Federal & Railroad Retirement Contributions",
        "revenue",
    )

    rev_excise_ch = ensure_exact_children(
        rcpt_cat["Excise Taxes"],
        [
            ("rev-highway", "Highway Trust Fund (Fuel Taxes)", rcpt_sub[("Excise", "Highway")], "#c07b39", None, None),
            ("rev-airport", "Airport & Airway Trust Fund", rcpt_sub[("Excise", "Airport")], "#4c86a8", None, None),
        ],
        "rev-excise-other",
        "Alcohol, Tobacco & Other Excise Taxes",
        "revenue",
    )

    rev_misc_ch = ensure_exact_children(
        rcpt_cat["Misc. Governmental Receipts"],
        [
            ("rev-fed", "Federal Reserve Earnings Deposits", rcpt_sub[("Misc", "Fed")], "#388e3c", None, None),
        ],
        "rev-misc-other",
        "Fees, Fines, Universal Service & Other Receipts",
        "revenue",
    )

    revenues_children = ensure_exact_children(
        total_rcpts,
        [
            ("rev-indiv", "Individual Income Taxes", rcpt_cat["Individual Income Taxes"], "#1d6576", "Withheld wages, capital gains & non-withheld filings net of refunds", None),
            ("rev-payroll", "Social Insurance & Payroll Taxes", rcpt_cat["Social Insurance Taxes and Contributions"], "#2b7a78", "FICA & SECA taxes funding Social Security, Medicare & UI", rev_payroll_ch),
            ("rev-corp", "Corporate Income Taxes", rcpt_cat["Corporation Income Taxes"], "#345995", "Federal corporate profit taxes (cut sharply after 2017 TCJA)", None),
            ("rev-customs", "Customs Duties & Tariffs", rcpt_cat["Customs Duties"], "#b84a39", "Import tariffs — surged sharply in FY2025–FY2026", None),
            ("rev-excise", "Excise Taxes", rcpt_cat["Excise Taxes"], "#d9822b", "Gasoline, aviation, alcohol & tobacco levies", rev_excise_ch),
            ("rev-estate", "Estate & Gift Taxes", rcpt_cat["Estate and Gift Taxes"], "#7b6d8d", "Federal wealth transfer taxes on largest estates", None),
            ("rev-misc", "Federal Reserve Remittances & Misc. Receipts", rcpt_cat["Misc. Governmental Receipts"], "#546e7a", "Fed surplus remittances, fees & regulatory penalties", rev_misc_ch),
        ],
        "rev-adj",
        "Other / Accounting Adjustment",
        "revenue",
    )

    deficit_ser = sub_series(total_rcpts, total_outlays)

    revenues_node = make_node(
        "total-revenues",
        "Total Federal Revenues (Receipts)",
        "revenue",
        total_rcpts,
        "#1d6576",
        "All taxes, tariffs, payroll contributions & fees collected by the U.S. Treasury",
        revenues_children,
    )
    deficit_node = make_node(
        "federal-balance",
        "Federal Surplus (+) / Deficit (−)",
        "balance",
        deficit_ser,
        "#b84a39",
        "Total Revenues minus Total Outlays",
    )

    by_function_tree = [
        make_node(
            "total-outlays",
            "Total Federal Outlays (Spending)",
            "outlay",
            total_outlays,
            "#102b3a",
            "All mandatory, discretionary, and net interest spending across the U.S. government",
            outlays_by_fn_children,
        ),
        revenues_node,
        deficit_node,
    ]

    # =========================================================================
    # BUILD VIEW 2: BY CABINET DEPARTMENT & AGENCY
    # =========================================================================
    dept_children_map = {
        "hhs": ensure_exact_children(
            dept_ser["hhs"],
            [
                ("hhs-cms", "Centers for Medicare & Medicaid Services (CMS, Net)", bur["hhs_cms"], "#1d6576", None, None),
                ("hhs-acf", "Administration for Children & Families (ACF)", bur["hhs_acf"], "#2b7a78", None, None),
                ("hhs-nih", "National Institutes of Health (NIH)", bur["hhs_nih"], "#4c86a8", None, None),
                ("hhs-hrsa", "Health Resources & Services Admin (HRSA)", bur["hhs_hrsa"], "#3a8d5c", None, None),
                ("hhs-cdc", "Centers for Disease Control & Prevention (CDC)", bur["hhs_cdc"], "#d9822b", None, None),
                ("hhs-ihs", "Indian Health Service (IHS)", bur["hhs_ihs"], "#7b6d8d", None, None),
                ("hhs-samhsa", "Substance Abuse & Mental Health (SAMHSA)", bur["hhs_samhsa"], "#8f6593", None, None),
                ("hhs-fda", "Food & Drug Administration (FDA)", bur["hhs_fda"], "#546e7a", None, None),
            ],
            "hhs-offsets",
            "Medicare Premiums, Intrabudgetary & Other HHS Offsets",
            "outlay",
        ),
        "ssa": ensure_exact_children(
            dept_ser["ssa"],
            [
                ("ssa-oasi", "Old-Age & Survivors Insurance (OASI)", prog["ss_oasi"], "#1d6576", None, None),
                ("ssa-di", "Disability Insurance (DI)", prog["ss_di"], "#2b7a78", None, None),
                ("ssa-ssi", "Supplemental Security Income (SSI)", prog["ssi_outlays"], "#4c86a8", None, None),
            ],
            "ssa-other",
            "Trust Fund Transfers & Admin Offsets",
            "outlay",
        ),
        "treasury": ensure_exact_children(
            dept_ser["treasury"],
            [
                ("tr-interest", "Interest on the Public Debt (Gross)", bur["tr_interest"], "#b84a39", None, None),
                ("tr-irs", "Internal Revenue Service (incl. Refundable Tax Credits)", bur["tr_irs"], "#d9822b", "Includes EITC, Child Tax Credit, ACA credits & IRS operations", None),
            ],
            "tr-other",
            "Treasury Bureaus, Financing & Offsetting Receipts",
            "outlay",
        ),
        "dod": ensure_exact_children(
            dept_ser["dod"],
            [
                build_dod_branch_node("Army", "Department of the Army", "#345995"),
                build_dod_branch_node("Navy", "Department of the Navy & Marine Corps", "#274c77"),
                build_dod_branch_node("Air Force", "Department of the Air Force & Space Force", "#467599"),
                ("dod-d-wide", "Defense-Wide Agencies (DARPA, Health, Intel)", prog["dod_Defense-Wide_total"], "#6096ba", None, None),
            ],
            "dod-d-other",
            "Revolving Funds & Offsetting Receipts",
            "outlay",
        ),
        "va": ensure_exact_children(
            dept_ser["va"],
            [
                ("va-d-ben", "Veterans Benefits Administration (Compensation, Pensions, GI Bill)", prog["va_benefits"], "#5c6bc0", None, None),
                ("va-d-hlth", "Veterans Health Administration (VHA Medical Care)", prog["va_health"], "#3d5a80", None, None),
            ],
            "va-d-other",
            "VA Administration, Construction & Other",
            "outlay",
        ),
        "usda": ensure_exact_children(
            dept_ser["usda"],
            [
                ("usda-fns", "Food & Nutrition Service (SNAP, School Meals, WIC)", bur["usda_fns"], "#3a8d5c", None, None),
                ("usda-farm", "Farm Service Agency & Crop Insurance", bur["usda_farm"], "#4f772d", None, None),
                ("usda-fs", "U.S. Forest Service", bur["usda_fs"], "#2e7d6f", None, None),
            ],
            "usda-other",
            "Rural Development, Research, Food Safety & Offsets",
            "outlay",
        ),
        "dhs": ensure_exact_children(
            dept_ser["dhs"],
            [
                ("dhs-fema", "Federal Emergency Management Agency (FEMA)", bur["dhs_fema"], "#d9822b", None, None),
                ("dhs-cbp", "U.S. Customs & Border Protection (CBP)", bur["dhs_cbp"], "#a44a3f", None, None),
                ("dhs-ice", "Immigration & Customs Enforcement (ICE)", bur["dhs_ice"], "#b84a39", None, None),
                ("dhs-uscg", "U.S. Coast Guard", bur["dhs_uscg"], "#345995", None, None),
                ("dhs-tsa", "Transportation Security Administration (TSA)", bur["dhs_tsa"], "#546e7a", None, None),
                ("dhs-uscis", "Citizenship & Immigration Services (USCIS)", bur["dhs_uscis"], "#4c86a8", None, None),
            ],
            "dhs-other",
            "Secret Service, CISA, Fees & Offsetting Receipts",
            "outlay",
        ),
        "dot": ensure_exact_children(
            dept_ser["dot"],
            [
                ("dot-fhwa", "Federal Highway Administration (FHWA)", bur["dot_fhwa"], "#d9822b", None, None),
                ("dot-faa", "Federal Aviation Administration (FAA)", bur["dot_faa"], "#4c86a8", None, None),
                ("dot-fta", "Federal Transit Administration (FTA)", bur["dot_fta"], "#2b7a78", None, None),
            ],
            "dot-other",
            "Amtrak/FRA Rail, Maritime, NHTSA & Other DOT",
            "outlay",
        ),
        "ed": ensure_exact_children(
            dept_ser["ed"],
            [
                ("ed-d-fsa", "Office of Federal Student Aid", prog["ed_student_aid"], "#4c86a8", None, None),
                ("ed-d-k12", "Elementary, Secondary & Special Education", prog["ed_k12_sped"], "#2c6e91", None, None),
            ],
            "ed-d-other",
            "Loan Repayments, Higher Ed & Offsets",
            "outlay",
        ),
        "hud": ensure_exact_children(
            dept_ser["hud"],
            [
                ("hud-pih", "Public & Indian Housing (incl. Vouchers)", bur["hud_pih"], "#8f6593", None, None),
                ("hud-cpd", "Community Planning & Development (CDBG/Homelessness)", bur["hud_cpd"], "#7b6d8d", None, None),
                ("hud-hp", "Housing Programs (Project-Based Rental & FHA)", bur["hud_hp"], "#5c6bc0", None, None),
            ],
            "hud-other",
            "Ginnie Mae, Management & Offsetting Receipts",
            "outlay",
        ),
        "doj": ensure_exact_children(
            dept_ser["doj"],
            [
                ("doj-fbi", "Federal Bureau of Investigation (FBI)", bur["doj_fbi"], "#345995", None, None),
                ("doj-bop", "Federal Bureau of Prisons", bur["doj_bop"], "#6d597a", None, None),
                ("doj-dea", "Drug Enforcement Administration (DEA)", bur["doj_dea"], "#8f6593", None, None),
                ("doj-atf", "Bureau of Alcohol, Tobacco, Firearms & Explosives (ATF)", bur["doj_atf"], "#a44a3f", None, None),
            ],
            "doj-other",
            "U.S. Attorneys, Marshals, Grants & Offsets",
            "outlay",
        ),
        "doe": ensure_exact_children(
            dept_ser["doe"],
            [
                ("doe-nnsa", "National Nuclear Security Administration (NNSA)", bur["doe_nnsa"], "#5c6bc0", None, None),
                ("doe-energy", "Energy & Science Programs (Clean Energy, Labs, Grid)", bur["doe_energy"], "#2e7d6f", None, None),
                ("doe-env", "Environmental & Defense Nuclear Cleanup", bur["doe_env"], "#8d6e63", None, None),
            ],
            "doe-other",
            "Power Marketing, Admin & Offsets",
            "outlay",
        ),
        "dol": ensure_exact_children(
            dept_ser["dol"],
            [
                ("dol-eta", "Employment & Training Admin (Unemployment & Workforce)", bur["dol_eta"], "#c07b39", None, None),
                ("dol-osha", "Occupational Safety & Health Admin (OSHA)", bur["dol_osha"], "#b84a39", None, None),
            ],
            "dol-other",
            "Workers' Comp, PBGC, BLS, Wage & Hour & Other",
            "outlay",
        ),
        "state_iap": ensure_exact_children(
            dept_ser["state_iap"],
            [
                ("state-dept", "Department of State (Diplomacy & Embassies)", bur["state_only"], "#4f772d", None, None),
                ("state-iap", "International Assistance Programs (USAID & Foreign Aid)", bur["iap_only"], "#3a8d5c", None, None),
            ],
            "state-other",
            "Other International Adjustment",
            "outlay",
        ),
    }

    dept_specs = []
    for did, dname, dcolor in DEPT_LIST:
        label = dname.replace("--Military Programs", " (Military)").replace("--Civil Programs", " (Military Retirement & Civil)").replace("--Civil Works", " (Civil Works)")
        dept_specs.append((f"dept-{did}", label, dept_ser[did], dcolor, None, dept_children_map.get(did)))

    outlays_by_dept_children = ensure_exact_children(
        total_outlays,
        dept_specs,
        "dept-other-offsets",
        "Independent Agencies (FDIC, FCC, SEC, EOP, GSA) & Undistributed Offsetting Receipts",
        "outlay",
        "#8d99ae",
    )

    by_dept_tree = [
        make_node(
            "total-outlays-dept",
            "Total Federal Outlays (By Department & Agency)",
            "outlay",
            total_outlays,
            "#102b3a",
            "Net outlays by executing Cabinet Department, Branch, and Independent Agency",
            outlays_by_dept_children,
        ),
        revenues_node,
        deficit_node,
    ]

    payload = {
        "id": "federal-budget-20yr",
        "kicker": "U.S. Federal Budget Ledger · FY 2007 – FY 2026",
        "title": "Twenty Years of Federal Spending, Revenue, and Deficits",
        "subtitle": "Click any row to expand underlying programs and agencies across 20 fiscal years. Click a row name to focus the chart above.",
        "years": YEARS,
        "gdp": [gdp[y] for y in YEARS],
        "deflator": [deflator[y] for y in YEARS],
        "totalOutlays": series_list(total_outlays),
        "totalRevenues": series_list(total_rcpts),
        "source": "White House OMB Public Budget Database (FY 2007–2023) & U.S. Treasury Monthly Treasury Statement Final Actuals (FY 2024–2026); GDP from OMB Table 10.1 & IMF WEO/BEA",
        "sourceUrl": "https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/summary-of-receipts-outlays-and-the-surplus-deficit-of-the-u-s-government",
        "updated": "2026-12",
        "views": {
            "byFunction": {
                "label": "By Budget Function & Program",
                "roots": by_function_tree,
            },
            "byDepartment": {
                "label": "By Cabinet Department & Agency",
                "roots": by_dept_tree,
            },
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"\nWrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
