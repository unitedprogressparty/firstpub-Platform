#!/usr/bin/env python3
"""Wire 2–8 directly topic-relevant, section-aligned, multi-type, multi-source
charts per page across Core/Root, Vision, Wonders, End Fascism, Oligarchy,
Domestic Agenda, Foreign Policy (thematic + 19 regional hubs + 195 countries),
Departments, Independent Agencies, and Branches.

Key diversity guarantees:
  1. Word-boundary TOPIC_RULES regexes (fixes false matches on 'sec', 'index', 'demo', etc.)
  2. Global reuse penalty + soft cap (prevents any single FRED/OWID chart dominating pages)
  3. Per-page source-family AND chart-type diversity in Pass 1
  4. All 195 country dossiers & 19 regional hubs pull from IMF, RSF, SIPRI, WHO, UNHCR
     alongside V-Dem/OWID (breaking the 98.4% World Bank + V-Dem monoculture)
  5. Prunes unreferenced legacy World Bank country chart JSONs so disk matches live usage.
"""

from __future__ import annotations

import json
import pathlib
import re
from collections import Counter, defaultdict
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHARTS_DIR = ROOT / "static" / "data" / "charts"
COUNTRIES_DIR = CHARTS_DIR / "countries"

# Load root chart metadata, types, and normalized source families
CHART_TYPES: dict[str, str] = {}
CHART_TITLES: dict[str, str] = {}
CHART_FAMILY: dict[str, str] = {}


def normalize_source_family(url: str, source: str) -> str:
    host = urlparse(url).netloc.lower().replace("www.", "") if url else ""
    src = (source or "").lower()
    if "sec.gov" in host or "sec edgar" in src:
        return "sec"
    if "usaspending.gov" in host or "usaspending" in src:
        return "usaspending"
    if "propublica.org" in host or "form 990" in src:
        return "propublica"
    if "fec.gov" in host or "openfec" in src:
        return "openfec"
    if "ffiec.cfpb.gov" in host or "hmda" in src:
        return "hmda"
    if "consumerfinance.gov" in host or "cfpb" in src:
        return "cfpb"
    if "fdic.gov" in host or "fdic" in src:
        return "fdic"
    if "cms.gov" in host or "medicare & medicaid" in src:
        return "cms"
    if "fda.gov" in host or "openfda" in src:
        return "fda"
    if "epa.gov" in host:
        return "epa"
    if "noaa.gov" in host or "ncei" in src:
        return "noaa"
    if "nasa.gov" in host or "gistemp" in src:
        return "nasa"
    if "usgs.gov" in host or "geological survey" in src:
        return "usgs"
    if "federalregister.gov" in host or "federal register" in src:
        return "fedreg"
    if "eia.gov" in host:
        return "eia"
    if "cde.ucr.cjis.gov" in host or "fbi" in src:
        return "fbi"
    if "collegescorecard.ed.gov" in host or "ed.gov" in host:
        return "ed"
    if "fiscaldata.treasury.gov" in host or "treasury.gov" in host:
        return "treasury"
    if "oecd.org" in host or "oecd" in src:
        return "oecd"
    if "sipri.org" in host or "sipri" in src:
        return "sipri"
    if "rsf.org" in host or "reporters without borders" in src:
        return "rsf"
    if "imf.org" in host or "international monetary fund" in src:
        return "imf"
    if "unhcr.org" in host or "unhcr" in src:
        return "unhcr"
    if "who.int" in host or "world health organization" in src:
        return "who"
    if "climatewatchdata.org" in host or "climate watch" in src:
        return "climatewatch"
    if "fred.stlouisfed.org" in host or "newyorkfed.org" in host or "federal reserve" in src:
        return "fed"
    if "bls.gov" in host or "dol.gov" in host or "osha.gov" in host or "nlrb.gov" in host:
        return "labor"
    if "worldbank.org" in host:
        return "worldbank"
    if "ourworldindata.org" in host:
        return "owid"
    if "cdc.gov" in host or "kff.org" in host or "rand.org" in host:
        return "health"
    if "usda.gov" in host or "globalforestwatch" in host:
        return "usda"
    if "cbo.gov" in host or "irs.gov" in host or "ssa.gov" in host or "gao.gov" in host or "whitehouse.gov" in host:
        return "fiscal"
    if "opensecrets.org" in host or "pewresearch.org" in host or "gallup.com" in host:
        return "democracy"
    if "huduser.gov" in host or "jchs.harvard.edu" in host or "redfin.com" in host:
        return "housing"
    if host:
        return host.split(".")[-2] if len(host.split(".")) >= 2 else host
    return "other"


for p in sorted(CHARTS_DIR.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    CHART_TYPES[p.stem] = d.get("type", "multi-line")
    CHART_TITLES[p.stem] = (d.get("title") or p.stem).lower()
    CHART_FAMILY[p.stem] = normalize_source_family(d.get("sourceUrl", ""), d.get("source", ""))

ALL_COUNTRY_CHARTS = {p.stem for p in COUNTRIES_DIR.glob("*.json")}

# Curated high-precision chart lists for flagship, overview, and core pages
CURATED_BY_REL: dict[str, list[str]] = {
    "2. Big Changes.md": [
        "sec-buybacks-corporate-giants",
        "housing-vs-wages",
        "cms-medicare-top-drugs-spend",
        "eia-electricity-price-state-gap",
        "oecd-tax-revenue-gdp-peers",
        "private-union-decline",
        "sipri-top-military-spenders",
        "imf-sovereign-debt-g7",
    ],
    "Federal budget.md": [
        "usaspending-agency-outlays-compare",
        "usaspending-dod-budget-trajectory",
        "federal-revenue-sources",
        "sec-corporate-effective-tax-rates",
        "treasury-avg-debt-interest-rate",
        "usaspending-civilian-agencies-shift",
        "irs-audit-rate-millionaires-vs-eitc",
        "gao-oversight-roi",
    ],
    "Existential threats to us quality of life and global hegemony.md": [
        "nasa-giss-global-temp-anomaly",
        "noaa-mauna-loa-co2-ppm",
        "global-nuclear-warheads-1986-2026",
        "noaa-disasters-cost-by-type",
        "rsf-press-freedom-peers",
        "ai-private-investment",
        "climatewatch-top-emitters-history",
    ],
    "SEE Comparison To Other Parties.md": [
        "oecd-tax-revenue-gdp-peers",
        "who-uhc-vs-physicians-peers",
        "paid-family-leave-peers",
        "electoral-system-turnout",
        "sipri-milex-gdp-share-peers",
    ],

    # End Fascism (top-level)
    "1. Preface End facism/index.md": [
        "fedreg-executive-orders-by-year",
        "rsf-press-freedom-peers",
        "openfec-cycle-spending-surge",
        "trump-eo-action-status",
        "world-pop-regime-type",
        "scotus-public-approval",
    ],
    "1. Preface End facism/1. Post mortem analysis.md": [
        "imf-inflation-shock-peers",
        "housing-vs-wages",
        "rsf-press-freedom-subscores-us",
        "propublica-lobby-trade-assoc-revenue",
        "openfec-cycle-spending-surge",
        "competitive-house-seats-decline",
        "voter-turnout-peers",
    ],
    "1. Preface End facism/oligarchy/index.md": [
        "sec-buybacks-corporate-giants",
        "sec-corporate-effective-tax-rates",
        "usaspending-top-federal-contractors",
        "propublica-lobby-trade-assoc-revenue",
        "openfec-cycle-spending-surge",
        "cfpb-complaints-top-companies",
        "big-three-sp500-voting",
        "agribusiness-four-firm-share",
    ],

    # Domestic Agenda Overviews (6-8 charts, rich primary source mix)
    "4. Domestic Agenda/1. Economic/index.md": [
        "imf-inflation-shock-peers",
        "sec-corporate-effective-tax-rates",
        "oecd-tax-revenue-gdp-peers",
        "fdic-total-bank-assets-growth",
        "cfpb-complaints-by-product",
        "hmda-mortgage-denial-by-race",
        "private-union-decline",
        "agribusiness-four-firm-share",
    ],
    "4. Domestic Agenda/2. Social/index.md": [
        "fbi-violent-crime-long-term",
        "ed-scorecard-debt-by-sector",
        "us-homelessness-pit",
        "hmda-mortgage-denial-by-race",
        "teacher-pay-penalty",
        "firearm-deaths-by-type",
        "local-newsroom-jobs",
    ],
    "4. Domestic Agenda/3. Environmental/index.md": [
        "nasa-giss-global-temp-anomaly",
        "noaa-mauna-loa-co2-ppm",
        "noaa-disasters-cost-by-type",
        "noaa-disasters-count-by-decade",
        "epa-echo-clean-air-violators-states",
        "usgs-colorado-river-flow-decline",
        "eia-electricity-price-state-gap",
    ],
    "4. Domestic Agenda/4. Political Reform/index.md": [
        "openfec-cycle-spending-surge",
        "propublica-chamber-vs-phrma-trend",
        "fedreg-executive-orders-by-year",
        "rsf-press-freedom-subscores-us",
        "competitive-house-seats-decline",
        "scotus-public-approval",
    ],
    "4. Domestic Agenda/5. Technology/index.md": [
        "sec-big-tech-buybacks-vs-rd",
        "big-tech-sp500-share",
        "federal-rd-share-gdp",
        "ai-private-investment",
        "us-data-breach-records",
        "broadband-price-peers",
    ],
    "4. Domestic Agenda/6. Healthcare/index.md": [
        "cms-medicare-top-drugs-spend",
        "cms-medicare-drug-price-growth",
        "sec-pharma-profit-margins",
        "who-uhc-vs-physicians-peers",
        "openfda-recalls-by-year",
        "us-insurance-coverage-status",
        "overdose-deaths-by-substance",
        "rural-hospital-closures",
    ],

    # Flagship Domestic Policy Pages
    "4. Domestic Agenda/1. Economic/1. Income Inequality/1. Taxes.md": [
        "oecd-tax-revenue-gdp-peers",
        "sec-corporate-effective-tax-rates",
        "top-marginal-tax-history",
        "effective-tax-rate-billionaires",
        "irs-audit-rate-millionaires-vs-eitc",
        "tax-haven-profit-shifting",
        "federal-revenue-sources",
    ],
    "4. Domestic Agenda/1. Economic/1. Income Inequality/2. Establish Ubi.md": [
        "wealth-share-top-vs-bottom",
        "productivity-vs-pay",
        "relative-poverty-peers",
        "ceo-worker-pay-ratio",
        "oecd-tax-revenue-gdp-peers",
        "us-wealth-by-generation",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/6. Expand Public Housing.md": [
        "hmda-mortgage-denial-by-race",
        "public-housing-share-peers",
        "renter-cost-burden-breakdown",
        "us-housing-starts-history",
        "corporate-single-family-share",
        "us-homelessness-pit",
    ],
    "4. Domestic Agenda/2. Social/4. End Homelessness.md": [
        "us-homelessness-pit",
        "veteran-homelessness-drop",
        "hmda-mortgage-denial-by-race",
        "renter-cost-burden-breakdown",
        "public-housing-share-peers",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/1. Overhaul Police.md": [
        "fbi-violent-crime-long-term",
        "police-spend-vs-clearance",
        "police-settlement-payouts",
        "incarceration-rate-peers",
        "pretrial-jail-detention-mix",
        "private-prison-inmates",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/2. Free National Healthcare.md": [
        "who-uhc-vs-physicians-peers",
        "cms-medicare-top-drugs-spend",
        "sec-pharma-profit-margins",
        "health-admin-overhead-peers",
        "us-insurance-coverage-status",
        "maternal-mortality-peers",
        "rural-hospital-closures",
    ],

    # Foreign Policy Flagships
    "5. Foreign Policy/index.md": [
        "sipri-top-military-spenders",
        "sipri-milex-gdp-share-peers",
        "unhcr-global-displacement-types",
        "rsf-press-freedom-peers",
        "climatewatch-top-emitters-history",
        "imf-sovereign-debt-g7",
        "usaspending-dod-budget-trajectory",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/2. Nuclear Proliferation.md": [
        "global-nuclear-warheads-1986-2026",
        "sipri-top-military-spenders",
        "sec-defense-primes-revenue",
        "usaspending-dod-budget-trajectory",
        "sipri-milex-gdp-share-peers",
        "armed-conflict-deaths",
    ],
    "5. Foreign Policy/5. International Economic Policy/1. Trade Agreements.md": [
        "imf-inflation-shock-peers",
        "us-effective-tariff-rate",
        "trade-openness-peers",
        "oecd-tax-revenue-gdp-peers",
        "tax-haven-profit-shifting",
        "global-extreme-poverty-1990-2025",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/1. Global Climate Crisis.md": [
        "nasa-giss-global-temp-anomaly",
        "noaa-mauna-loa-co2-ppm",
        "climatewatch-top-emitters-history",
        "noaa-disasters-cost-by-type",
        "noaa-disasters-count-by-decade",
        "global-clean-vs-fossil-invest",
    ],

    # Major Cabinet Departments
    "Departments/Treasury.md": [
        "treasury-avg-debt-interest-rate",
        "sec-corporate-effective-tax-rates",
        "oecd-tax-revenue-gdp-peers",
        "imf-sovereign-debt-g7",
        "irs-audit-rate-millionaires-vs-eitc",
    ],
    "Departments/HHS.md": [
        "cms-medicare-top-drugs-spend",
        "cms-medicare-drug-price-growth",
        "openfda-recalls-by-year",
        "who-uhc-vs-physicians-peers",
        "sec-pharma-profit-margins",
    ],
    "Departments/DoD.md": [
        "usaspending-dod-budget-trajectory",
        "usaspending-top-federal-contractors",
        "sipri-top-military-spenders",
        "sec-defense-primes-revenue",
        "sipri-milex-gdp-share-peers",
    ],
    "Departments/HUD.md": [
        "hmda-mortgage-denial-by-race",
        "renter-cost-burden-breakdown",
        "public-housing-share-peers",
        "us-homelessness-pit",
        "corporate-single-family-share",
    ],
    "Departments/DOE.md": [
        "eia-electricity-price-state-gap",
        "us-power-additions-mix",
        "lcoe-clean-vs-fossil-2010-2024",
        "grid-interconnection-queue",
        "us-renewable-jobs-vs-fossil",
    ],
    "Departments/DOJ.md": [
        "fbi-violent-crime-long-term",
        "incarceration-rate-peers",
        "pretrial-jail-detention-mix",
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
        "ed-scorecard-debt-by-sector",
        "student-debt-by-age",
        "college-tuition-vs-cpi",
        "teacher-pay-penalty",
        "voucher-fiscal-diversion",
    ],
    "Departments/DOS.md": [
        "unhcr-global-displacement-types",
        "foreign-aid-peers",
        "rsf-press-freedom-peers",
        "usaspending-civilian-agencies-shift",
        "global-extreme-poverty-1990-2025",
    ],
    "Departments/DOT.md": [
        "highway-vs-transit-spend",
        "us-vs-peer-rail-transit-share",
        "usaspending-agency-outlays-compare",
        "electric-car-sales-boom",
    ],
    "Agencies/EPA.md": [
        "epa-echo-clean-air-violators-states",
        "noaa-mauna-loa-co2-ppm",
        "noaa-disasters-cost-by-type",
        "clean-air-pm25-progress",
        "fedreg-final-rules-by-agency",
    ],
    "Agencies/FDA.md": [
        "openfda-recalls-by-year",
        "fda-user-fee-share",
        "cms-medicare-top-drugs-spend",
        "sec-pharma-profit-margins",
    ],
    "Agencies/CFPB.md": [
        "cfpb-complaints-top-companies",
        "cfpb-complaints-by-product",
        "cfpb-consumer-relief",
        "hmda-mortgage-denial-by-race",
    ],
    "Agencies/FDIC.md": [
        "fdic-total-bank-assets-growth",
        "fdic-bank-failures-history",
        "top4-bank-asset-share",
        "cfpb-complaints-by-product",
    ],
    "Agencies/FEC.md": [
        "openfec-cycle-spending-surge",
        "dark-money-outside-spending",
        "top-001-campaign-share",
        "propublica-lobby-trade-assoc-revenue",
    ],
    "Agencies/SEC.md": [
        "sec-buybacks-corporate-giants",
        "sec-corporate-effective-tax-rates",
        "sec-big-tech-buybacks-vs-rd",
        "fedreg-final-rules-by-agency",
    ],
    "Agencies/USAID.md": [
        "unhcr-global-displacement-types",
        "foreign-aid-peers",
        "global-extreme-poverty-1990-2025",
        "who-uhc-vs-physicians-peers",
        "global-child-mortality-collapse",
    ],
}

# Fixed word-boundary TOPIC_RULES with primary-source charts prioritized FIRST
TOPIC_RULES: list[tuple[str, list[str]]] = [
    (r"\btax(?:es|ation)?\b|\birs\b|\brevenue\b|billionaire|wealth|hoard|dynast|subsid|haven", [
        "oecd-tax-revenue-gdp-peers", "sec-corporate-effective-tax-rates", "top-marginal-tax-history",
        "effective-tax-rate-billionaires", "corporate-tax-revenue-share", "irs-audit-rate-millionaires-vs-eitc",
        "tax-haven-profit-shifting", "wealth-share-top-vs-bottom", "us-billionaire-wealth-surge",
        "wealth-concentration-gini-peers", "federal-revenue-sources",
    ]),
    (r"housing|rent(?:er|al|s)?|homeless|evict|zoning|densif|land value|mortgage|landlord|suburb", [
        "hmda-mortgage-denial-by-race", "renter-cost-burden-breakdown", "public-housing-share-peers",
        "us-housing-starts-history", "us-median-home-price-income", "corporate-single-family-share",
        "housing-vs-wages", "us-homelessness-pit", "veteran-homelessness-drop",
    ]),
    (r"union|labor|worker|wage|employ(?:ee|ment|er)?|jobs?|leave|childcare|apprentice|\bosha\b|\bnlrb\b|\bgig\b|automation|\bceo\b|overtime", [
        "private-union-decline", "nlrb-union-petitions", "min-wage-vs-productivity", "ceo-worker-pay-ratio",
        "paid-family-leave-peers", "childcare-cost-vs-rent", "osha-inspector-coverage", "working-hours-peers",
        "productivity-vs-pay", "unemployment-rate-peers", "buybacks-vs-wage-growth",
    ]),
    (r"health|medic(?:al|are|aid)?|pharma|drug|insulin|hospital|clinic|nurse|\bfda\b|\bcms\b|\bnih\b|maternal|dental|vision|repro|abortion|long[- ]term|aging", [
        "cms-medicare-top-drugs-spend", "cms-medicare-drug-price-growth", "sec-pharma-profit-margins",
        "who-uhc-vs-physicians-peers", "openfda-recalls-by-year", "us-vs-peer-drug-prices",
        "health-admin-overhead-peers", "us-insurance-coverage-status", "maternal-mortality-peers",
        "rural-hospital-closures", "nih-research-vs-pharma-mkt", "fda-user-fee-share",
        "drug-medical-inflation", "infant-mortality-peers", "pe-nursing-home-outcomes",
    ]),
    (r"mental|addict|overdose|opioid|fentanyl|suicide|\b988\b|crisis|\bsamhsa\b|substance", [
        "overdose-deaths-by-substance", "mental-health-shortage-gap", "us-988-crisis-contacts",
        "us-overdose-crisis", "suicide-rate-trend", "who-uhc-vs-physicians-peers",
    ]),
    (r"police|prison|jail|bail|incarcer|sentenc|rehab|crime|carceral|justice|detention", [
        "fbi-violent-crime-long-term", "police-spend-vs-clearance", "police-settlement-payouts",
        "incarceration-rate-peers", "pretrial-jail-detention-mix", "private-prison-inmates",
        "us-incarceration-vs-spending", "homicide-rate-peers",
    ]),
    (r"\bguns?\b|firearm|shooting|second amendment|\batf\b", [
        "firearm-deaths-by-type", "gun-ownership-vs-homicide", "fbi-violent-crime-long-term",
        "homicide-rate-peers", "suicide-rate-trend",
    ]),
    (r"educat|school|college|student|\bloans?\b|teacher|voucher|homeschool|literacy|universit|tuition", [
        "ed-scorecard-debt-by-sector", "student-debt-by-age", "college-tuition-vs-cpi",
        "teacher-pay-penalty", "voucher-fiscal-diversion", "schooling-years-progress", "global-literacy-rise",
    ]),
    (r"climate|carbon|emission|\bghg\b|warming|disaster|\bfema\b|\bnoaa\b|clean air|pollut|\bpfas\b|\bepa\b|methane|\bgas\b", [
        "nasa-giss-global-temp-anomaly", "noaa-mauna-loa-co2-ppm", "noaa-disasters-cost-by-type",
        "noaa-disasters-count-by-decade", "epa-echo-clean-air-violators-states", "climatewatch-top-emitters-history",
        "us-ghg-by-sector", "clean-air-pm25-progress", "methane-emissions-by-sector", "fema-disaster-fund-outlays",
    ]),
    (r"energy|\bgrid\b|solar|wind|nuclear|battery|electric|renewable|\bpower\b|\bevs?\b|data center|\bhvdc\b|oil|fossil|petroleum", [
        "eia-electricity-price-state-gap", "sec-oil-majors-profit-surge", "us-power-additions-mix",
        "lcoe-clean-vs-fossil-2010-2024", "grid-interconnection-queue", "us-renewable-jobs-vs-fossil",
        "us-electricity-mix", "data-center-electricity-share", "clean-energy-cost-drop",
        "renewable-energy-peers", "electric-car-sales-boom", "global-clean-vs-fossil-invest",
    ]),
    (r"\bwater\b|river|ocean|plastic|forest|deforest|biodiv|animal|\bcafo\b|soil|mineral|extract|mining|farm|food|agri|\bsnap\b", [
        "usgs-colorado-river-flow-decline", "openfda-recalls-by-year", "agribusiness-four-firm-share",
        "food-insecurity-snap-trend", "food-prices-vs-cpi", "us-water-infra-needs", "water-withdrawals-peers",
        "global-deforestation-by-region", "global-plastic-leakage", "critical-minerals-import-reliance",
        "biodiversity-living-planet", "us-factory-farm-share",
    ]),
    (r"transit|\brail\b|highway|bridge|airport|\bfaa\b|\bdot\b|commut|urban|city|cities|stadium|fiber|broadband|telecom", [
        "highway-vs-transit-spend", "us-vs-peer-rail-transit-share", "broadband-price-peers",
        "broadband-penetration-peers", "stadium-subsidy-vs-return", "urbanization-trend", "auto-insurance-surge",
    ]),
    (r"trade|tariff|china|supply chain|manufactur|industrial|small business|imbalance|sanction|export|\busmca\b", [
        "imf-inflation-shock-peers", "us-effective-tariff-rate", "tariff-rates-history",
        "trade-openness-peers", "mfg-output-vs-jobs", "manufacturing-employment",
        "critical-minerals-import-reliance", "tax-haven-profit-shifting",
    ]),
    (r"bank|financ|debt|federal reserve|fed funds|\bsec\b|\bcfpb\b|\bfdic\b|postal|\busps\b|buyback|private equity|asset manager|blackrock|monopol|antitrust|\bftc\b|cartel|insurance|social security|\bssa\b|retire|corporate|compan", [
        "sec-buybacks-corporate-giants", "fdic-total-bank-assets-growth", "fdic-bank-failures-history",
        "cfpb-complaints-top-companies", "cfpb-complaints-by-product", "treasury-avg-debt-interest-rate",
        "imf-sovereign-debt-g7", "top4-bank-asset-share", "big-three-sp500-voting", "buybacks-vs-wage-growth",
        "cfpb-consumer-relief", "ftc-doj-merger-filings-challenges", "postal-banking-global",
        "ss-taxable-cap-share", "ssa-admin-cost-comparison", "us-household-debt-mix",
    ]),
    (r"corrupt|lobby|dark money|\bpacs?\b|bribe|ethics|media|news|journal|algorithm|platform|broadcast|press|\bfcc\b|\bfec\b|campaign", [
        "propublica-lobby-trade-assoc-revenue", "propublica-chamber-vs-phrma-trend",
        "openfec-cycle-spending-surge", "rsf-press-freedom-peers", "rsf-press-freedom-subscores-us",
        "dark-money-outside-spending", "top-001-campaign-share", "top-lobbying-sectors",
        "local-newsroom-jobs", "local-tv-consolidation", "media-conglomerate-share",
        "political-corruption-peers", "press-freedom-peers",
    ]),
    (r"\bvote\b|elect(?:ion|oral)?|gerrymander|ballot|congress|senate|house|\bscotus\b|judic|court|suprem|reform|filibuster|bureau|\bgao\b|\bcbo\b|oversight|agency|agencies|executive order|regulat", [
        "fedreg-executive-orders-by-year", "fedreg-final-rules-by-agency", "usaspending-agency-outlays-compare",
        "usaspending-civilian-agencies-shift", "competitive-house-seats-decline", "congress-reelection-vs-approval",
        "electoral-system-turnout", "voter-turnout-peers", "scotus-public-approval",
        "liberal-democracy-us-peers", "gao-oversight-roi", "trump-eo-action-status",
    ]),
    (r"\btech\b|\bai\b|artificial intelligence|cyber|privacy|\bdata\b|breach|space|\bnasa\b|orbit|patent|intellectual|science|research|\bnsf\b|repair", [
        "sec-big-tech-buybacks-vs-rd", "big-tech-sp500-share", "ai-private-investment",
        "federal-rd-share-gdp", "rd-spending-peers", "us-data-breach-records", "us-cyber-incidents-critical",
        "orbital-launches-by-actor", "space-launches-history", "nasa-budget-share-history",
    ]),
    (r"veteran|military|defense|\bwar\b|nuclear|arms|\bnato\b|security|\bdod\b|pentagon|peace|contractor", [
        "sipri-top-military-spenders", "sipri-milex-gdp-share-peers", "usaspending-dod-budget-trajectory",
        "usaspending-top-federal-contractors", "sec-defense-primes-revenue",
        "us-defense-vs-diplomacy-budget", "global-nuclear-warheads-1986-2026",
        "global-arms-exports-share", "armed-conflict-deaths", "veteran-va-vs-private-satisfaction",
    ]),
    (r"immigra|migra|refugee|asylum|border|\bdhs\b|\bh-?1b\b|visa|citizenship|displace", [
        "unhcr-global-displacement-types", "global-refugees-trend", "migrant-share-peers",
        "h1b-petition-wage-levels", "private-prison-inmates",
    ]),
    (r"racial|civil right|gender|women|minority|indigenous|lgbtq|disabil|equal|poverty|demograph", [
        "hmda-mortgage-denial-by-race", "racial-wealth-gap-history", "gender-pay-gap-trend",
        "women-parliament-peers", "relative-poverty-peers", "global-extreme-poverty-1990-2025",
        "inequality-gini-peers", "us-wealth-by-generation", "aging-population-peers",
    ]),
    (r"democra|authoritar|fascis|appease|internation|institution|soft power|diploma|allies|regional|foreign aid|\busaid\b|marijuana|cannabis", [
        "rsf-press-freedom-peers", "world-pop-regime-type", "unhcr-global-displacement-types",
        "foreign-aid-peers", "usaspending-civilian-agencies-shift", "global-extreme-poverty-1990-2025",
        "us-defense-vs-diplomacy-budget", "cannabis-arrests-legalization", "trump-eo-action-status",
    ]),
]

# Diverse fallback pool (strictly non-FRED!)
FALLBACK_POOL = [
    "usaspending-agency-outlays-compare",
    "oecd-tax-revenue-gdp-peers",
    "sec-corporate-effective-tax-rates",
    "rsf-press-freedom-peers",
    "fedreg-final-rules-by-agency",
    "cfpb-complaints-by-product",
    "who-uhc-vs-physicians-peers",
    "sipri-milex-gdp-share-peers",
    "noaa-disasters-cost-by-type",
    "propublica-lobby-trade-assoc-revenue",
    "ed-scorecard-debt-by-sector",
    "hmda-mortgage-denial-by-race",
]

# Track global chart & source-family usage across thematic docs
GLOBAL_CHART_USES: Counter[str] = Counter()
GLOBAL_FAMILY_USES: Counter[str] = Counter()
PREFERRED_CAP = 14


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


def score_charts(text: str, sibling_leads: set[str], target_n: int) -> list[str]:
    low = text.lower()
    scores: Counter[str] = Counter()
    for pat, cids in TOPIC_RULES:
        hits = len(re.findall(pat, low))
        if hits:
            for rank, cid in enumerate(cids):
                if cid in CHART_TYPES:
                    bonus = 2.5 if CHART_TYPES[cid] in ("stacked-bar", "dumbbell", "grouped-bar", "lollipop", "scatter-outlier", "divergence-area") else 0
                    scores[cid] += min(hits, 5) * (len(cids) - rank) * 0.6 + bonus

    # Apply strong global reuse penalty + slight family diversity penalty
    adjusted: list[tuple[float, str]] = []
    seen = set(scores) | set(FALLBACK_POOL)
    for cid in seen:
        if cid not in CHART_TYPES:
            continue
        base = scores.get(cid, 0.5)
        uses = GLOBAL_CHART_USES[cid]
        fam = CHART_FAMILY[cid]
        fam_penalty = 0.08 * GLOBAL_FAMILY_USES[fam]
        # Strongly discourage FRED/OWID over-concentration
        if fam in ("fed", "owid"):
            fam_penalty += 2.5
        cap_penalty = 20.0 if uses >= PREFERRED_CAP else 0.0
        val = base - (1.25 * uses) - fam_penalty - cap_penalty
        adjusted.append((val, cid))

    adjusted.sort(key=lambda x: x[0], reverse=True)
    ranked = [cid for _, cid in adjusted]

    # Pick lead chart not used by sibling page if possible
    chosen: list[str] = []
    for cid in ranked:
        if cid not in sibling_leads and GLOBAL_CHART_USES[cid] < PREFERRED_CAP:
            chosen.append(cid)
            break
    if not chosen and ranked:
        chosen.append(ranked[0])

    used_types = {CHART_TYPES[c] for c in chosen}
    used_fams = {CHART_FAMILY[c] for c in chosen}

    # Pass 1: BOTH unseen chart type AND unseen source family
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid in chosen:
            continue
        if CHART_TYPES[cid] not in used_types and CHART_FAMILY[cid] not in used_fams:
            chosen.append(cid)
            used_types.add(CHART_TYPES[cid])
            used_fams.add(CHART_FAMILY[cid])

    # Pass 2: unseen source family
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid in chosen:
            continue
        if CHART_FAMILY[cid] not in used_fams:
            chosen.append(cid)
            used_types.add(CHART_TYPES[cid])
            used_fams.add(CHART_FAMILY[cid])

    # Pass 3: unseen chart type
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid in chosen:
            continue
        if CHART_TYPES[cid] not in used_types:
            chosen.append(cid)
            used_types.add(CHART_TYPES[cid])
            used_fams.add(CHART_FAMILY[cid])

    # Pass 4: top adjusted score
    for cid in ranked:
        if len(chosen) >= target_n:
            break
        if cid not in chosen:
            chosen.append(cid)

    return chosen[:target_n]


def pick_country_charts(slug: str, is_region: bool, idx: int) -> list[str]:
    cids = [f"countries/{slug}"]
    if is_region:
        for suf in ("-imf-debt", "-rsf-press", "-sipri-milex"):
            if f"{slug}{suf}" in ALL_COUNTRY_CHARTS:
                cids.append(f"countries/{slug}{suf}")
        # Fallback if a region lacks one of the 3 new sources
        if len(cids) < 3:
            for suf in ("-gdp", "-energy"):
                if f"{slug}{suf}" in ALL_COUNTRY_CHARTS and f"countries/{slug}{suf}" not in cids:
                    cids.append(f"countries/{slug}{suf}")
                    if len(cids) >= 3:
                        break
        return cids[:4]

    # Country dossier: 3 charts from 3 distinct primary sources!
    # Slot 2: IMF macro (fallback to WB -macro)
    if f"{slug}-imf-macro" in ALL_COUNTRY_CHARTS:
        cids.append(f"countries/{slug}-imf-macro")
    elif f"{slug}-macro" in ALL_COUNTRY_CHARTS:
        cids.append(f"countries/{slug}-macro")

    # Slot 3: rotate evenly across RSF Press, SIPRI Defense, WHO Health, UNHCR Displacement!
    rot = ["-rsf-press", "-sipri-defense", "-who-health", "-unhcr-displacement"]
    ordered = rot[idx % len(rot):] + rot[:idx % len(rot)]
    picked_third = False
    for suf in ordered:
        if f"{slug}{suf}" in ALL_COUNTRY_CHARTS:
            cids.append(f"countries/{slug}{suf}")
            picked_third = True
            break
    if not picked_third and f"{slug}-profile" in ALL_COUNTRY_CHARTS:
        cids.append(f"countries/{slug}-profile")
    return cids


def place_charts_cleanly(raw: str, chart_ids: list[str]) -> str:
    raw = raw.replace("\r\n", "\n")
    fm_m = re.match(r"^---\n[\s\S]*?\n---\n*", raw)
    if fm_m:
        fm = fm_m.group(0).rstrip("\n") + "\n\n"
        body = raw[fm_m.end():]
    else:
        fm = ""
        body = raw

    body = re.sub(r"(?m)^import UppChart from ['\"]@site/src/components/Charts/UppChart['\"];?\n?", "", body)
    body = re.sub(r"(?m)^[ \t]*<UppChart\s+[^>]*/>\s*\n?", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).lstrip("\n")

    if not chart_ids:
        return fm + body

    import_line = "import UppChart from '@site/src/components/Charts/UppChart';\n\n"
    other_imports = []
    while True:
        im = re.match(r"^(import [^\n]+;\n+)", body)
        if not im:
            break
        other_imports.append(im.group(1).strip())
        body = body[im.end():]

    header_imports = import_line + ("".join(x + "\n" for x in other_imports) + "\n" if other_imports else "")
    lines = body.split("\n")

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

    in_code = False
    h2_starts: list[int] = []
    for i, ln in enumerate(lines):
        if ln.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if i > lead_idx and re.match(r"^##\s+", ln):
            low_h = ln.lower()
            if any(skip in low_h for skip in ("contents", "countries", "connected", "sources referenced", "see also", "chapters", "key sources")):
                continue
            h2_starts.append(i)

    def safe_after(start: int) -> int:
        j = start + 1
        while j < len(lines) and lines[j].strip() == "":
            j += 1
        if j >= len(lines) or lines[j].lstrip().startswith(("#", "|", "-", "*", "```", ">", "<")):
            return start + 1
        while j < len(lines) and lines[j].strip() != "":
            if lines[j].lstrip().startswith(("```", "|", "<")):
                return start + 1
            j += 1
        return j

    remaining = chart_ids[1:]
    insertions: list[tuple[int, str]] = [(lead_idx, chart_ids[0])]
    if remaining:
        if h2_starts:
            n_sec = len(h2_starts)
            for k, cid in enumerate(remaining):
                if k < n_sec:
                    sec_i = h2_starts[round(k * (n_sec - 1) / max(len(remaining) - 1, 1))] if len(remaining) > 1 and n_sec > 1 else h2_starts[k % n_sec]
                    pos = safe_after(sec_i)
                else:
                    pos = len(lines)
                insertions.append((pos, cid))
        else:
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
    # Seed curated usage counts FIRST so algorithmic scoring respects them
    for rel, cids in CURATED_BY_REL.items():
        for cid in cids:
            if cid in CHART_TYPES:
                GLOBAL_CHART_USES[cid] += 1
                GLOBAL_FAMILY_USES[CHART_FAMILY[cid]] += 1

    sibling_leads: dict[pathlib.Path, set[str]] = defaultdict(set)
    updated_docs = 0
    total_placements = 0
    country_referenced: set[str] = set()
    country_idx = 0

    all_md = sorted(DOCS.rglob("*.md"))
    for p in all_md:
        rel = p.relative_to(DOCS).as_posix()
        if should_skip(rel):
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")

        # Country Dossiers & Regional Hubs
        if rel.startswith("5. Foreign Policy/By Country 4/") and rel != "5. Foreign Policy/By Country 4/index.md":
            m_ch = re.search(r'<UppChart\s+id="countries/([^"]+)"', raw)
            if not m_ch:
                continue
            slug = m_ch.group(1)
            is_reg = (p.name == "index.md")
            cids = pick_country_charts(slug, is_reg, country_idx)
            if not is_reg:
                country_idx += 1
            for cid in cids:
                country_referenced.add(cid.replace("countries/", ""))
            new_raw = place_charts_cleanly(raw, cids)
            if new_raw != raw:
                p.write_text(new_raw, encoding="utf-8")
                updated_docs += 1
            total_placements += len(cids)
            continue

        # Standard thematic / policy / agency / oligarchy / core docs
        body_no_fm = re.sub(r"^---\r?\n[\s\S]*?\r?\n---", "", raw, count=1)
        words = len(re.findall(r"\b[\w'’-]+\b", re.sub(r"(?m)^import .*$|<!--[\s\S]*?-->|<[^>]+>", " ", body_no_fm)))
        if rel in CURATED_BY_REL:
            cids = [c for c in CURATED_BY_REL[rel] if c in CHART_TYPES]
        else:
            target_n = desired_count(rel, words)
            title_m = re.search(r'^title:\s*"?([^"\n]+)"?', raw, re.M)
            t_str = (title_m.group(1) if title_m else p.stem) + " " + p.parent.name
            context = (t_str + " ") * 4 + body_no_fm[:4000]
            cids = score_charts(context, sibling_leads[p.parent], target_n)
            if cids:
                sibling_leads[p.parent].add(cids[0])
            for cid in cids:
                GLOBAL_CHART_USES[cid] += 1
                GLOBAL_FAMILY_USES[CHART_FAMILY[cid]] += 1

        new_raw = place_charts_cleanly(raw, cids)
        if new_raw != raw:
            p.write_text(new_raw, encoding="utf-8")
            updated_docs += 1
        total_placements += len(cids)

    # Prune unreferenced country JSONs so disk reflects active multi-source corpus
    pruned = 0
    for cp in sorted(COUNTRIES_DIR.glob("*.json")):
        if cp.name == "_manifest.json":
            continue
        if cp.stem not in country_referenced:
            cp.unlink()
            pruned += 1

    print(f"Updated docs: {updated_docs} | Total placements (excl. By State): {total_placements}")
    print(f"Pruned unreferenced country JSONs: {pruned} | Active country JSONs: {len(country_referenced)}")
    print("\nTop 15 most reused thematic charts:")
    for cid, cnt in GLOBAL_CHART_USES.most_common(15):
        print(f"  {cnt:3d}  {cid:40s}  [{CHART_FAMILY[cid]}]")
    print("\nTop 15 thematic source families by placements:")
    tot_th = sum(GLOBAL_FAMILY_USES.values())
    for fam, cnt in GLOBAL_FAMILY_USES.most_common(15):
        print(f"  {cnt:4d} ({cnt/tot_th*100:4.1f}%)  {fam}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
