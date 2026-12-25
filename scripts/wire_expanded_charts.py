#!/usr/bin/env python3
"""Wire 2–8 directly topic-relevant, section-aligned, multi-type charts per page
across Core/Root, Vision, Wonders, End Fascism, Oligarchy, Domestic Agenda,
Foreign Policy (thematic + 19 regional hubs + 195 countries), Departments,
Independent Agencies, and Branches.

Leaves By State (already 3 unique charts/state), Keep Track data logs,
Executive Order dossiers, Research Library, and Party Business untouched.
"""

from __future__ import annotations

import json
import pathlib
import re
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHARTS_DIR = ROOT / "static" / "data" / "charts"
COUNTRIES_DIR = CHARTS_DIR / "countries"

# Load root chart metadata & types
CHART_TYPES: dict[str, str] = {}
CHART_TITLES: dict[str, str] = {}
for p in sorted(CHARTS_DIR.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    CHART_TYPES[p.stem] = d.get("type", "multi-line")
    CHART_TITLES[p.stem] = (d.get("title") or p.stem).lower()

ALL_COUNTRY_CHARTS = {p.stem for p in COUNTRIES_DIR.glob("*.json")}

# Curated high-precision chart lists for flagship, overview, and core pages
# (6-8 charts for broad/flagship pages, 4-5 for major pillars/departments)
CURATED_BY_REL: dict[str, list[str]] = {
    # Root / Core Platform Pages (6-8 charts)
    "2. Big Changes.md": [
        "wealth-share-top-vs-bottom",
        "housing-vs-wages",
        "healthcare-spend-vs-life",
        "us-power-additions-mix",
        "top-marginal-tax-history",
        "private-union-decline",
        "global-nuclear-warheads-1986-2026",
        "us-federal-debt-gdp",
    ],
    "Federal budget.md": [
        "federal-outlays-breakdown",
        "federal-discretionary-mix",
        "federal-revenue-sources",
        "corporate-tax-revenue-share",
        "us-federal-debt-gdp",
        "us-defense-vs-diplomacy-budget",
        "irs-audit-rate-millionaires-vs-eitc",
        "gao-oversight-roi",
    ],
    "Existential threats to us quality of life and global hegemony.md": [
        "global-temperature-anomaly",
        "global-nuclear-warheads-1986-2026",
        "world-pop-regime-type",
        "noaa-billion-dollar-disasters",
        "us-federal-debt-gdp",
        "ai-private-investment",
        "biodiversity-living-planet",
    ],
    "SEE Comparison To Other Parties.md": [
        "top-marginal-tax-history",
        "health-admin-overhead-peers",
        "paid-family-leave-peers",
        "electoral-system-turnout",
        "us-defense-vs-diplomacy-budget",
    ],

    # End Fascism (top-level)
    "1. Preface End facism/index.md": [
        "liberal-democracy-us-peers",
        "trump-eo-action-status",
        "world-pop-regime-type",
        "dark-money-outside-spending",
        "us-effective-tariff-rate",
        "scotus-public-approval",
    ],
    "1. Preface End facism/1. Post mortem analysis.md": [
        "housing-vs-wages",
        "family-essentials-inflation",
        "voter-turnout-peers",
        "media-conglomerate-share",
        "wealth-share-top-vs-bottom",
        "competitive-house-seats-decline",
        "us-wealth-by-generation",
    ],
    "1. Preface End facism/oligarchy/index.md": [
        "us-billionaire-wealth-surge",
        "effective-tax-rate-billionaires",
        "big-three-sp500-voting",
        "top-001-campaign-share",
        "buybacks-vs-wage-growth",
        "agribusiness-four-firm-share",
        "media-conglomerate-share",
        "private-prison-inmates",
    ],

    # Domestic Agenda Overviews (6-8 charts)
    "4. Domestic Agenda/1. Economic/index.md": [
        "family-essentials-inflation",
        "wealth-concentration-gini-peers",
        "top-marginal-tax-history",
        "private-union-decline",
        "renter-cost-burden-breakdown",
        "agribusiness-four-firm-share",
        "us-vs-peer-rail-transit-share",
        "us-effective-tariff-rate",
    ],
    "4. Domestic Agenda/2. Social/index.md": [
        "relative-poverty-peers",
        "us-homelessness-pit",
        "incarceration-rate-peers",
        "teacher-pay-penalty",
        "firearm-deaths-by-type",
        "dark-money-outside-spending",
        "local-newsroom-jobs",
    ],
    "4. Domestic Agenda/3. Environmental/index.md": [
        "global-temperature-anomaly",
        "us-ghg-by-sector",
        "lcoe-clean-vs-fossil-2010-2024",
        "us-power-additions-mix",
        "clean-air-pm25-progress",
        "noaa-billion-dollar-disasters",
        "us-water-infra-needs",
    ],
    "4. Domestic Agenda/4. Political Reform/index.md": [
        "liberal-democracy-us-peers",
        "congress-reelection-vs-approval",
        "competitive-house-seats-decline",
        "electoral-system-turnout",
        "scotus-public-approval",
        "dark-money-outside-spending",
    ],
    "4. Domestic Agenda/5. Technology/index.md": [
        "big-tech-sp500-share",
        "federal-rd-share-gdp",
        "ai-private-investment",
        "us-data-breach-records",
        "broadband-price-peers",
        "data-center-electricity-share",
    ],
    "4. Domestic Agenda/6. Healthcare/index.md": [
        "healthcare-spend-vs-life",
        "us-insurance-coverage-status",
        "us-vs-peer-drug-prices",
        "health-admin-overhead-peers",
        "maternal-mortality-peers",
        "overdose-deaths-by-substance",
        "mental-health-shortage-gap",
        "rural-hospital-closures",
    ],

    # Flagship Domestic Policy Pages (5-8 charts)
    "4. Domestic Agenda/1. Economic/1. Income Inequality/1. Taxes.md": [
        "top-marginal-tax-history",
        "corporate-tax-revenue-share",
        "effective-tax-rate-billionaires",
        "federal-revenue-sources",
        "irs-audit-rate-millionaires-vs-eitc",
        "tax-haven-profit-shifting",
        "tax-revenue-gdp-peers",
    ],
    "4. Domestic Agenda/1. Economic/1. Income Inequality/2. Establish Ubi.md": [
        "wealth-share-top-vs-bottom",
        "productivity-vs-pay",
        "relative-poverty-peers",
        "us-wealth-by-generation",
        "ceo-worker-pay-ratio",
        "inequality-gini-peers",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/6. Expand Public Housing.md": [
        "public-housing-share-peers",
        "renter-cost-burden-breakdown",
        "us-housing-starts-history",
        "us-median-home-price-income",
        "corporate-single-family-share",
        "us-homelessness-pit",
    ],
    "4. Domestic Agenda/2. Social/4. End Homelessness.md": [
        "us-homelessness-pit",
        "veteran-homelessness-drop",
        "renter-cost-burden-breakdown",
        "public-housing-share-peers",
        "mental-health-shortage-gap",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/1. Overhaul Police.md": [
        "police-spend-vs-clearance",
        "police-settlement-payouts",
        "incarceration-rate-peers",
        "pretrial-jail-detention-mix",
        "us-988-crisis-contacts",
        "private-prison-inmates",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/2. Free National Healthcare.md": [
        "healthcare-spend-vs-life",
        "us-insurance-coverage-status",
        "health-admin-overhead-peers",
        "us-vs-peer-drug-prices",
        "maternal-mortality-peers",
        "ssa-admin-cost-comparison",
        "rural-hospital-closures",
    ],

    # Foreign Policy Flagships (6-7 charts)
    "5. Foreign Policy/index.md": [
        "us-defense-vs-diplomacy-budget",
        "world-pop-regime-type",
        "global-nuclear-warheads-1986-2026",
        "global-clean-vs-fossil-invest",
        "unhcr-forced-displacement",
        "us-effective-tariff-rate",
        "global-arms-exports-share",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/2. Nuclear Proliferation.md": [
        "global-nuclear-warheads-1986-2026",
        "nuclear-warheads-history",
        "us-defense-vs-diplomacy-budget",
        "global-arms-exports-share",
        "military-spending-global",
        "armed-conflict-deaths",
    ],
    "5. Foreign Policy/5. International Economic Policy/1. Trade Agreements.md": [
        "us-effective-tariff-rate",
        "trade-openness-peers",
        "tariff-rates-history",
        "tax-haven-profit-shifting",
        "mfg-output-vs-jobs",
        "global-extreme-poverty-1990-2025",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/1. Global Climate Crisis.md": [
        "global-temperature-anomaly",
        "global-clean-vs-fossil-invest",
        "co2-by-fuel-global",
        "co2-per-capita-peers",
        "noaa-billion-dollar-disasters",
        "global-deforestation-by-region",
    ],

    # Major Cabinet Departments (4-5 charts)
    "Departments/Treasury.md": [
        "top-marginal-tax-history",
        "corporate-tax-revenue-share",
        "irs-audit-rate-millionaires-vs-eitc",
        "us-federal-debt-gdp",
        "tax-haven-profit-shifting",
    ],
    "Departments/HHS.md": [
        "healthcare-spend-vs-life",
        "us-vs-peer-drug-prices",
        "overdose-deaths-by-substance",
        "maternal-mortality-peers",
        "fda-user-fee-share",
    ],
    "Departments/DoD.md": [
        "us-defense-vs-diplomacy-budget",
        "military-spending-global",
        "global-arms-exports-share",
        "global-nuclear-warheads-1986-2026",
        "federal-discretionary-mix",
    ],
    "Departments/HUD.md": [
        "renter-cost-burden-breakdown",
        "public-housing-share-peers",
        "us-homelessness-pit",
        "us-housing-starts-history",
        "corporate-single-family-share",
    ],
    "Departments/DOE.md": [
        "us-power-additions-mix",
        "lcoe-clean-vs-fossil-2010-2024",
        "grid-interconnection-queue",
        "us-renewable-jobs-vs-fossil",
        "data-center-electricity-share",
    ],
    "Departments/DOJ.md": [
        "incarceration-rate-peers",
        "pretrial-jail-detention-mix",
        "police-settlement-payouts",
        "ftc-doj-merger-filings-challenges",
        "private-prison-inmates",
    ],
    "Departments/DOL.md": [
        "osha-inspector-coverage",
        "private-union-decline",
        "nlrb-union-petitions",
        "min-wage-vs-productivity",
        "paid-family-leave-peers",
    ],
    "Departments/ED.md": [
        "student-debt-by-age",
        "college-tuition-vs-cpi",
        "teacher-pay-penalty",
        "voucher-fiscal-diversion",
    ],
    "Departments/DOS.md": [
        "us-defense-vs-diplomacy-budget",
        "foreign-aid-peers",
        "world-pop-regime-type",
        "unhcr-forced-displacement",
        "global-extreme-poverty-1990-2025",
    ],
    "Departments/DOT.md": [
        "highway-vs-transit-spend",
        "us-vs-peer-rail-transit-share",
        "electric-car-sales-boom",
        "us-ghg-by-sector",
    ],
    "Agencies/EPA.md": [
        "clean-air-pm25-progress",
        "us-ghg-by-sector",
        "methane-emissions-by-sector",
        "us-water-infra-needs",
        "noaa-billion-dollar-disasters",
    ],
    "Agencies/USAID.md": [
        "foreign-aid-peers",
        "global-extreme-poverty-1990-2025",
        "global-child-mortality-collapse",
        "unhcr-forced-displacement",
        "global-clean-vs-fossil-invest",
    ],
}

# Topic keyword -> ordered pool of strongly matching charts
TOPIC_RULES: list[tuple[str, list[str]]] = [
    (r"tax|irs|revenue|billionaire|wealth|hoard|dynast|subsid|dodge|haven", ["top-marginal-tax-history", "effective-tax-rate-billionaires", "corporate-tax-revenue-share", "irs-audit-rate-millionaires-vs-eitc", "tax-haven-profit-shifting", "wealth-share-top-vs-bottom", "us-billionaire-wealth-surge", "wealth-concentration-gini-peers", "federal-revenue-sources", "tax-revenue-gdp-peers"]),
    (r"housing|rent|homeless|evict|zoning|densif|land value|mortgage|landlord|suburb", ["renter-cost-burden-breakdown", "public-housing-share-peers", "us-housing-starts-history", "us-median-home-price-income", "corporate-single-family-share", "housing-vs-wages", "us-homelessness-pit", "veteran-homelessness-drop"]),
    (r"union|labor|worker|wage|employ|job|leave|childcare|apprentice|osha|nlrb|gig|automation|ceo|overtime", ["private-union-decline", "nlrb-union-petitions", "min-wage-vs-productivity", "ceo-worker-pay-ratio", "paid-family-leave-peers", "childcare-cost-vs-rent", "osha-inspector-coverage", "working-hours-peers", "productivity-vs-pay", "unemployment-rate-peers", "buybacks-vs-wage-growth"]),
    (r"health|medic|pharma|drug|insulin|hospital|clinic|nurse|fda|cms|nih|maternal|dental|vision|repro|abortion|long term|aging", ["healthcare-spend-vs-life", "us-vs-peer-drug-prices", "health-admin-overhead-peers", "us-insurance-coverage-status", "maternal-mortality-peers", "rural-hospital-closures", "nih-research-vs-pharma-mkt", "fda-user-fee-share", "drug-medical-inflation", "infant-mortality-peers", "aging-population-peers", "pe-nursing-home-outcomes"]),
    (r"mental|addict|overdose|opioid|fentanyl|suicide|988|crisis|samhsa|substance", ["overdose-deaths-by-substance", "mental-health-shortage-gap", "us-988-crisis-contacts", "us-overdose-crisis", "suicide-rate-trend", "healthcare-spend-vs-life"]),
    (r"police|prison|jail|bail|incarcer|sentenc|rehab|crime|carceral|justice|detention", ["police-spend-vs-clearance", "police-settlement-payouts", "incarceration-rate-peers", "pretrial-jail-detention-mix", "private-prison-inmates", "us-incarceration-vs-spending", "homicide-rate-peers"]),
    (r"gun|firearm|shooting|second amendment|atf", ["firearm-deaths-by-type", "gun-ownership-vs-homicide", "homicide-rate-peers", "suicide-rate-trend", "us-988-crisis-contacts"]),
    (r"educat|school|college|student|loan|teacher|voucher|homeschool|literacy|universit|tuition", ["student-debt-by-age", "college-tuition-vs-cpi", "teacher-pay-penalty", "voucher-fiscal-diversion", "schooling-years-progress", "childcare-cost-vs-rent", "global-literacy-rise"]),
    (r"climate|carbon|emission|ghg|warming|disaster|fema|noaa|clean air|pollut|pfas|epa|methane|gas", ["global-temperature-anomaly", "us-ghg-by-sector", "noaa-billion-dollar-disasters", "clean-air-pm25-progress", "methane-emissions-by-sector", "co2-by-fuel-global", "co2-per-capita-peers", "fema-disaster-fund-outlays", "natural-disasters-trend"]),
    (r"energy|grid|solar|wind|nuclear|battery|electric|renewable|power|ev |data center|hvdc", ["us-power-additions-mix", "lcoe-clean-vs-fossil-2010-2024", "grid-interconnection-queue", "us-renewable-jobs-vs-fossil", "us-electricity-mix", "data-center-electricity-share", "clean-energy-cost-drop", "renewable-energy-peers", "electric-car-sales-boom", "global-clean-vs-fossil-invest"]),
    (r"water|ocean|plastic|forest|deforest|biodiv|animal|cafo|soil|mineral|extract|mining|farm|food|agri|snap", ["agribusiness-four-firm-share", "food-insecurity-snap-trend", "food-prices-vs-cpi", "us-water-infra-needs", "water-withdrawals-peers", "global-deforestation-by-region", "deforestation-forest-share", "global-plastic-leakage", "plastic-waste-peers", "critical-minerals-import-reliance", "biodiversity-living-planet", "us-factory-farm-share"]),
    (r"transit|rail|highway|bridge|airport|faa|dot|commut|urban|city|cities|stadium|fiber|broadband|telecom", ["highway-vs-transit-spend", "us-vs-peer-rail-transit-share", "broadband-price-peers", "broadband-penetration-peers", "stadium-subsidy-vs-return", "urbanization-trend", "auto-insurance-surge"]),
    (r"trade|tariff|china|supply chain|manufactur|industrial|small business|imbalance|sanction|export|usmca", ["us-effective-tariff-rate", "tariff-rates-history", "trade-openness-peers", "mfg-output-vs-jobs", "manufacturing-employment", "critical-minerals-import-reliance", "tax-haven-profit-shifting"]),
    (r"bank|financ|debt|fed |interest|sec|cfpb|fdic|postal|usps|buyback|private equity|asset manager|index|blackrock|monopol|antitrust|ftc|cartel|insurance|social security|ssa|retire", ["us-federal-debt-gdp", "national-debt-gdp", "us-household-debt-mix", "top4-bank-asset-share", "big-three-sp500-voting", "buybacks-vs-wage-growth", "cfpb-consumer-relief", "fed-funds-rate-history", "us-lending-interest-rates", "ftc-doj-merger-filings-challenges", "postal-banking-global", "ss-taxable-cap-share", "ssa-admin-cost-comparison", "auto-insurance-surge"]),
    (r"corrupt|lobby|dark money|pac|bribe|ethics|media|news|journal|algorithm|platform|broadcast|press|fcc|fec|money", ["dark-money-outside-spending", "top-001-campaign-share", "top-lobbying-sectors", "local-newsroom-jobs", "local-tv-consolidation", "media-conglomerate-share", "political-corruption-peers", "press-freedom-peers", "free-expression-peers"]),
    (r"vote|elect|gerrymander|ballot|campaign|congress|senate|house|scotus|judic|court|suprem|reform|term|filibuster|bureau|gao|cbo|oversight", ["competitive-house-seats-decline", "congress-reelection-vs-approval", "electoral-system-turnout", "voter-turnout-peers", "scotus-public-approval", "liberal-democracy-us-peers", "gao-oversight-roi", "trump-eo-action-status"]),
    (r"tech|ai |cyber|privacy|data|breach|space|nasa|orbit|patent|intellectual|science|research|nsf|repair", ["big-tech-sp500-share", "ai-private-investment", "federal-rd-share-gdp", "rd-spending-peers", "us-data-breach-records", "us-cyber-incidents-critical", "orbital-launches-by-actor", "space-launches-history", "nasa-budget-share-history", "data-center-electricity-share"]),
    (r"veteran|military|defense|war|nuclear|arms|nato|security|dod|pentagon|peace", ["us-defense-vs-diplomacy-budget", "military-spending-global", "global-nuclear-warheads-1986-2026", "nuclear-warheads-history", "global-arms-exports-share", "armed-conflict-deaths", "veteran-va-vs-private-satisfaction", "veteran-homelessness-drop"]),
    (r"immigra|migra|refugee|asylum|border|dhs|h-1b|h1b|visa|citizenship|displace", ["unhcr-forced-displacement", "global-refugees-trend", "migrant-share-peers", "h1b-petition-wage-levels", "private-prison-inmates"]),
    (r"racial|civil right|gender|women|minority|indigenous|lgbtq|disabil|equal|poverty|demo", ["racial-wealth-gap-history", "gender-pay-gap-trend", "women-parliament-peers", "relative-poverty-peers", "global-extreme-poverty-1990-2025", "inequality-gini-peers", "us-wealth-by-generation", "aging-population-peers"]),
    (r"democra|authoritar|fascis|appease|internation|law|institution|soft power|diploma|allies|regional|foreign aid|usaid|marijuana|cannabis", ["world-pop-regime-type", "global-democracy-trend", "liberal-democracy-us-peers", "foreign-aid-peers", "global-extreme-poverty-1990-2025", "us-defense-vs-diplomacy-budget", "cannabis-arrests-legalization", "trump-eo-action-status"]),
]

FALLBACK_POOL = [
    "wealth-share-top-vs-bottom",
    "top-marginal-tax-history",
    "federal-discretionary-mix",
    "liberal-democracy-us-peers",
    "healthcare-spend-vs-life",
    "clean-air-pm25-progress",
    "public-housing-share-peers",
    "us-defense-vs-diplomacy-budget",
    "competitive-house-seats-decline",
    "big-tech-sp500-share",
]


def should_skip(rel: str) -> bool:
    if rel.startswith("6. Endorsements/State By State/"):
        return True
    if rel.startswith("1. Preface End facism/keep track/"):
        return True
    if rel.startswith("1. Preface End facism/Executive Orders/") and not rel.endswith("/index.md"):
        return True
    if rel.startswith("Officials/"):
        return True
    if rel.startswith("Lit Summery/"):
        return True
    if rel.startswith("8. Party Business/"):
        return True
    return False


def desired_count(rel: str, word_count: int) -> int:
    if rel in CURATED_BY_REL:
        return len(CURATED_BY_REL[rel])
    if rel.endswith("/index.md"):
        if rel.startswith(("4. Domestic Agenda/", "5. Foreign Policy/", "1. Preface End facism/oligarchy/")):
            return 4 if word_count >= 250 else 3
        return 3
    if word_count >= 2500:
        return 4
    if word_count >= 1200:
        return 3
    return 2


def score_charts(text: str, existing_ids: list[str], sibling_leads: set[str], target_n: int) -> list[str]:
    low = text.lower()
    scores: Counter[str] = Counter()
    for pat, cids in TOPIC_RULES:
        hits = len(re.findall(pat, low))
        if hits:
            for rank, cid in enumerate(cids):
                if cid in CHART_TYPES:
                    # Boost matches, gently prefer new diverse chart types
                    bonus = 3 if CHART_TYPES[cid] in ("stacked-bar", "dumbbell", "grouped-bar", "lollipop", "scatter-outlier", "divergence-area") else 0
                    scores[cid] += min(hits, 6) * (len(cids) - rank) * 0.6 + bonus

    # Keep existing valid chart in strong contention
    for eid in existing_ids:
        if eid in CHART_TYPES:
            scores[eid] += 8

    ranked = [cid for cid, _ in scores.most_common()]
    for fb in FALLBACK_POOL:
        if fb not in ranked and fb in CHART_TYPES:
            ranked.append(fb)

    # Pick lead chart not used by a sibling page if possible
    chosen: list[str] = []
    for cid in ranked:
        if cid not in sibling_leads:
            chosen.append(cid)
            break
    if not chosen and ranked:
        chosen.append(ranked[0])

    # Fill remaining slots maximizing chart-type diversity!
    used_types = {CHART_TYPES[c] for c in chosen}
    min_types = 3 if target_n >= 4 else 2

    # Pass 1: strictly prefer unseen chart types
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid in chosen:
            continue
        ct = CHART_TYPES[cid]
        if ct not in used_types:
            chosen.append(cid)
            used_types.add(ct)

    # Pass 2: fill any remaining slots by top relevance
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid in chosen:
            continue
        chosen.append(cid)
        used_types.add(CHART_TYPES[cid])

    return chosen[:target_n]


def place_charts_cleanly(raw: str, chart_ids: list[str]) -> str:
    # Ensure LF line endings
    raw = raw.replace("\r\n", "\n")
    fm_m = re.match(r"^---\n[\s\S]*?\n---\n*", raw)
    if fm_m:
        fm = fm_m.group(0).rstrip("\n") + "\n\n"
        body = raw[fm_m.end():]
    else:
        fm = ""
        body = raw

    # Remove existing UppChart imports & tags (keep UppMap and other imports untouched)
    body = re.sub(r"(?m)^import UppChart from ['\"]@site/src/components/Charts/UppChart['\"];?\n?", "", body)
    body = re.sub(r"(?m)^[ \t]*<UppChart\s+[^>]*/>\s*\n?", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).lstrip("\n")

    if not chart_ids:
        return fm + body

    import_line = "import UppChart from '@site/src/components/Charts/UppChart';\n\n"

    # Keep any other imports right after frontmatter
    other_imports = []
    while True:
        im = re.match(r"^(import [^\n]+;\n+)", body)
        if not im:
            break
        other_imports.append(im.group(1).strip())
        body = body[im.end():]

    header_imports = import_line + ("".join(x + "\n" for x in other_imports) + "\n" if other_imports else "")

    lines = body.split("\n")

    # Find safe insertion index for lead chart (after IMPLEMENTATION_BANNER_END or UppMap or H1)
    lead_idx = 0
    for i, ln in enumerate(lines):
        if "<!-- IMPLEMENTATION_BANNER_END -->" in ln:
            lead_idx = i + 1
            break
    if lead_idx == 0:
        for i, ln in enumerate(lines):
            if "<UppMap " in ln:
                lead_idx = i + 1
                break
    if lead_idx == 0:
        for i, ln in enumerate(lines):
            if ln.startswith("# "):
                lead_idx = i + 1
                break

    # Find safe H2 section insertion points (after heading + first prose paragraph if safe)
    in_code = False
    h2_starts: list[int] = []
    for i, ln in enumerate(lines):
        if ln.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if i > lead_idx and re.match(r"^##\s+", ln):
            # Avoid placing inside Contents/Countries/Sources tail lists
            low_h = ln.lower()
            if any(skip in low_h for skip in ("contents", "countries", "connected", "sources referenced", "see also", "chapters", "key sources")):
                continue
            h2_starts.append(i)

    def safe_after(start: int) -> int:
        # Advance past blank lines and 1 prose paragraph (never break a table/list/code fence)
        j = start + 1
        while j < len(lines) and lines[j].strip() == "":
            j += 1
        # If next line is a heading, table, list, code fence, or blockquote, place right before it
        if j >= len(lines) or lines[j].lstrip().startswith(("#", "|", "-", "*", "```", ">", "<")):
            return start + 1
        # Consume 1 paragraph
        while j < len(lines) and lines[j].strip() != "":
            if lines[j].lstrip().startswith(("```", "|", "<")):
                return start + 1
            j += 1
        return j

    remaining = chart_ids[1:]
    insertions: list[tuple[int, str]] = [(lead_idx, chart_ids[0])]

    if remaining:
        if h2_starts:
            # Spread remaining evenly across h2_starts
            n_sec = len(h2_starts)
            for k, cid in enumerate(remaining):
                if k < n_sec:
                    sec_i = h2_starts[round(k * (n_sec - 1) / max(len(remaining) - 1, 1))] if len(remaining) > 1 and n_sec > 1 else h2_starts[k % n_sec]
                    # Prevent two charts collapsing to same H2 when avoidable
                    pos = safe_after(sec_i)
                else:
                    # Extra charts spread after subsequent blank lines in body
                    pos = len(lines)
                insertions.append((pos, cid))
        else:
            # Fallback: spread evenly at paragraph breaks
            paras = [
                i for i in range(lead_idx + 1, len(lines) - 1)
                if lines[i].strip() == "" and not lines[i + 1].lstrip().startswith(("#", "|", "-", "*", ">", "```"))
            ]
            if paras:
                for k, cid in enumerate(remaining):
                    idx = paras[min(len(paras) - 1, round((k + 1) * len(paras) / (len(remaining) + 1)))]
                    insertions.append((idx, cid))
            else:
                for cid in remaining:
                    insertions.append((len(lines), cid))

    # Deduplicate positions cleanly (if two hit same line, keep in order with blank lines)
    grouped: dict[int, list[str]] = defaultdict(list)
    for pos, cid in insertions:
        grouped[pos].append(cid)

    out_lines: list[str] = []
    for i in range(len(lines) + 1):
        if i in grouped:
            if out_lines and out_lines[-1].strip() != "":
                out_lines.append("")
            for cid in grouped[i]:
                out_lines.append(f'<UppChart id="{cid}" />')
                out_lines.append("")
        if i < len(lines):
            out_lines.append(lines[i])

    final_body = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).rstrip() + "\n"
    return fm + header_imports + final_body


def main() -> int:
    sibling_leads: dict[pathlib.Path, set[str]] = defaultdict(set)
    updated_docs = 0
    total_placements = 0
    chart_counts_dist: Counter[int] = Counter()

    all_md = sorted(DOCS.rglob("*.md"))
    for p in all_md:
        rel = p.relative_to(DOCS).as_posix()
        if should_skip(rel):
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")

        # Handle Country Dossiers & Regional Hubs with bespoke World Bank charts!
        if rel.startswith("5. Foreign Policy/By Country 4/") and rel != "5. Foreign Policy/By Country 4/index.md":
            m_ch = re.search(r'<UppChart\s+id="countries/([^"]+)"', raw)
            if not m_ch:
                continue
            slug = m_ch.group(1)
            cids = [f"countries/{slug}"]
            if p.name == "index.md":
                for suf in ("-gdp", "-energy"):
                    if f"{slug}{suf}" in ALL_COUNTRY_CHARTS:
                        cids.append(f"countries/{slug}{suf}")
            else:
                if f"{slug}-profile" in ALL_COUNTRY_CHARTS:
                    cids.append(f"countries/{slug}-profile")
                if f"{slug}-macro" in ALL_COUNTRY_CHARTS:
                    cids.append(f"countries/{slug}-macro")
            new_raw = place_charts_cleanly(raw, cids)
            if new_raw != raw:
                p.write_text(new_raw, encoding="utf-8")
                updated_docs += 1
            total_placements += len(cids)
            chart_counts_dist[len(cids)] += 1
            continue

        # Standard thematic / policy / agency / oligarchy / core docs
        existing_ids = re.findall(r'<UppChart\s+id="([^"]+)"', raw)
        body_no_fm = re.sub(r"^---\r?\n[\s\S]*?\r?\n---", "", raw, count=1)
        words = len(re.findall(r"\b[\w'’-]+\b", re.sub(r"(?m)^import .*$|<!--[\s\S]*?-->|<[^>]+>", " ", body_no_fm)))
        if rel in CURATED_BY_REL:
            cids = [c for c in CURATED_BY_REL[rel] if c in CHART_TYPES]
        else:
            target_n = desired_count(rel, words)
            # Weight title + folder path heavily for relevance
            title_m = re.search(r'^title:\s*"?([^"\n]+)"?', raw, re.M)
            t_str = (title_m.group(1) if title_m else p.stem) + " " + p.parent.name
            context = (t_str + " ") * 4 + body_no_fm[:4000]
            cids = score_charts(context, existing_ids, sibling_leads[p.parent], target_n)
            if cids:
                sibling_leads[p.parent].add(cids[0])

        new_raw = place_charts_cleanly(raw, cids)
        if new_raw != raw:
            p.write_text(new_raw, encoding="utf-8")
            updated_docs += 1
        total_placements += len(cids)
        chart_counts_dist[len(cids)] += 1

    print(f"Updated docs: {updated_docs} | Total placements (excl. By State): {total_placements}")
    print("Charts-per-page distribution:", dict(sorted(chart_counts_dist.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
