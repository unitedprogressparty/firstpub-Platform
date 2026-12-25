#!/usr/bin/env python3
"""Explicit, 100% on-topic chart assignment for ALL 343 thematic pages.
Replaces algorithmic cap-penalized matching completely—zero fallbacks,
zero off-topic borrowing, strict coverage assertion.
"""

from __future__ import annotations

import json
import pathlib
import re
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHARTS_DIR = ROOT / "static" / "data" / "charts"

CHART_TYPES: dict[str, str] = {}
for p in sorted(CHARTS_DIR.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    CHART_TYPES[p.stem] = d.get("type", "multi-line")

EXACT_THEMATIC_CHARTS: dict[str, list[str]] = {
    # ------------------------------------------------------------------
    # Core / Root & End Fascism
    # ------------------------------------------------------------------
    "1. Preface End facism/1. Post mortem analysis.md": [
        "imf-inflation-shock-peers", "housing-vs-wages", "rsf-press-freedom-subscores-us",
        "propublica-lobby-trade-assoc-revenue", "openfec-cycle-spending-surge",
        "competitive-house-seats-decline", "voter-turnout-peers",
    ],
    "1. Preface End facism/10. Peaceful Resistance Guide.md": [
        "world-pop-regime-type", "free-expression-peers", "rsf-press-freedom-peers",
        "voter-turnout-peers",
    ],
    "1. Preface End facism/2. How to win.md": [
        "voter-turnout-peers", "electoral-system-turnout", "competitive-house-seats-decline",
    ],
    "1. Preface End facism/4. Top Urgent Priorities Based on Election Sweep.md": [
        "trump-eo-action-status", "fedreg-executive-orders-by-year", "openfec-cycle-spending-surge",
    ],
    "1. Preface End facism/6. Civic Restoration.md": [
        "liberal-democracy-us-peers", "rsf-press-freedom-peers", "local-newsroom-jobs",
    ],
    "1. Preface End facism/7. What has defeated fascism.md": [
        "global-democracy-trend", "world-pop-regime-type", "private-union-decline",
    ],
    "1. Preface End facism/8. The issues aren_t the problem.md": [
        "congress-reelection-vs-approval", "competitive-house-seats-decline", "top-001-campaign-share",
        "dark-money-outside-spending",
    ],
    "1. Preface End facism/9. why is fasicm bad.md": [
        "world-pop-regime-type", "free-expression-peers", "armed-conflict-deaths",
    ],
    "1. Preface End facism/Executive Orders/index.md": [
        "trump-eo-action-status", "fedreg-executive-orders-by-year", "fedreg-final-rules-by-agency",
    ],
    "1. Preface End facism/index.md": [
        "fedreg-executive-orders-by-year", "rsf-press-freedom-peers", "openfec-cycle-spending-surge",
        "trump-eo-action-status", "world-pop-regime-type", "scotus-public-approval",
    ],

    # ------------------------------------------------------------------
    # Oligarchy (all 6 categories + indexes)
    # ------------------------------------------------------------------
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/1. Tech and Platform Oligarchs.md": [
        "sec-big-tech-buybacks-vs-rd", "big-tech-sp500-share", "us-billionaire-wealth-surge",
    ],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/2. Wall Street, Private Equity and Hedge Fund Kings.md": [
        "fdic-bank-failures-history", "big-three-sp500-voting", "pe-nursing-home-outcomes",
    ],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/3. Retail, Inherited and Consumer Dynasties.md": [
        "sec-buybacks-corporate-giants", "ceo-worker-pay-ratio", "us-wealth-by-generation",
    ],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/4. Fossil Fuel, Media and Real Estate Barons.md": [
        "sec-oil-majors-profit-surge", "media-conglomerate-share", "corporate-single-family-share",
    ],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/5. How Billionaire Extraction and Political Capture Work.md": [
        "top-001-campaign-share", "wealth-share-top-vs-bottom", "effective-tax-rate-billionaires",
    ],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/index.md": [
        "us-billionaire-wealth-surge", "effective-tax-rate-billionaires", "wealth-share-top-vs-bottom",
        "top-001-campaign-share",
    ],

    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/1. Big Tech and Surveillance Monopolies.md": [
        "sec-big-tech-buybacks-vs-rd", "big-tech-sp500-share", "us-data-breach-records",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/2. Healthcare, Pharma and Insurance Profiteers.md": [
        "cms-medicare-top-drugs-spend", "sec-pharma-profit-margins", "us-vs-peer-drug-prices",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/3. Fossil Fuel, Chemical and Agribusiness Giants.md": [
        "sec-oil-majors-profit-surge", "epa-echo-clean-air-violators-states", "agribusiness-four-firm-share",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/4. Big Finance, Retail, Telecom and Media Monopolies.md": [
        "fdic-total-bank-assets-growth", "cfpb-complaints-top-companies", "media-conglomerate-share",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/5. Defense, Aerospace, Rail and Industrial Profiteers.md": [
        "usaspending-top-federal-contractors", "sec-defense-primes-revenue", "sipri-top-military-spenders",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/6. Sector Cartels and Four-Firm Chokeholds.md": [
        "agribusiness-four-firm-share", "top4-bank-asset-share", "ftc-doj-merger-filings-challenges",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/7. Biggest Corporate Tax Dodgers and Subsidy Queens.md": [
        "sec-corporate-effective-tax-rates", "corporate-tax-revenue-share", "tax-haven-profit-shifting",
    ],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/index.md": [
        "sec-buybacks-corporate-giants", "sec-corporate-effective-tax-rates", "cfpb-complaints-top-companies",
        "agribusiness-four-firm-share",
    ],

    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/1. Corporate Landlords and Housing Extraction.md": [
        "corporate-single-family-share", "renter-cost-burden-breakdown", "housing-vs-wages",
    ],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/2. Healthcare, Hospital and Nursing Home Stripping.md": [
        "pe-nursing-home-outcomes", "rural-hospital-closures", "health-admin-overhead-peers",
    ],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/3. Leveraged Buyouts, Retail Looting and Debt Loading.md": [
        "sec-buybacks-corporate-giants", "buybacks-vs-wage-growth", "fdic-bank-failures-history",
    ],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/4. The Big Three Index Giants and Common Ownership.md": [
        "big-three-sp500-voting", "top4-bank-asset-share",
    ],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/index.md": [
        "big-three-sp500-voting", "pe-nursing-home-outcomes", "corporate-single-family-share",
        "buybacks-vs-wage-growth",
    ],

    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/1. Judicial Capture and Legal Networks.md": [
        "scotus-public-approval", "propublica-lobby-trade-assoc-revenue",
    ],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/2. Ideological Think Tanks and Model-Bill Mills.md": [
        "propublica-chamber-vs-phrma-trend", "dark-money-outside-spending",
    ],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/3. Trade Associations and Corporate Lobbies.md": [
        "top-lobbying-sectors", "propublica-lobby-trade-assoc-revenue",
    ],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/4. Mega-PACs, Crypto Money and Primary Buying.md": [
        "openfec-cycle-spending-surge", "top-001-campaign-share",
    ],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/index.md": [
        "openfec-cycle-spending-surge", "dark-money-outside-spending", "propublica-chamber-vs-phrma-trend",
        "top-lobbying-sectors",
    ],

    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/1. Broadcast, Cable and Local News Consolidation.md": [
        "local-tv-consolidation", "local-newsroom-jobs", "media-conglomerate-share",
    ],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/2. Billionaire-Owned Newspapers and Media Capture.md": [
        "rsf-press-freedom-subscores-us", "rsf-press-freedom-peers", "media-conglomerate-share",
    ],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/3. Social Platforms, Algorithmic Outrage and Attention Extraction.md": [
        "big-tech-sp500-share", "free-expression-peers", "us-data-breach-records",
    ],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/index.md": [
        "media-conglomerate-share", "local-tv-consolidation", "local-newsroom-jobs",
        "rsf-press-freedom-subscores-us",
    ],

    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/1. Police Unions and Accountability Obstruction.md": [
        "police-spend-vs-clearance", "police-settlement-payouts", "fbi-violent-crime-long-term",
    ],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/2. Private Prison and Detention Contractors.md": [
        "private-prison-inmates", "incarceration-rate-peers", "us-incarceration-vs-spending",
    ],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/3. Prison Telecom, Commissary and Bail Profiteers.md": [
        "pretrial-jail-detention-mix", "private-prison-inmates", "us-incarceration-vs-spending",
    ],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/index.md": [
        "incarceration-rate-peers", "private-prison-inmates", "police-settlement-payouts",
        "pretrial-jail-detention-mix",
    ],

    "1. Preface End facism/oligarchy/index.md": [
        "sec-buybacks-corporate-giants", "sec-corporate-effective-tax-rates", "usaspending-top-federal-contractors",
        "propublica-lobby-trade-assoc-revenue", "openfec-cycle-spending-surge", "cfpb-complaints-top-companies",
        "big-three-sp500-voting", "agribusiness-four-firm-share",
    ],

    # ------------------------------------------------------------------
    # Root Platform Pages, Vision & Wonders
    # ------------------------------------------------------------------
    "12. SEE Comparison To Other Parties.md": [
        "oecd-tax-revenue-gdp-peers", "who-uhc-vs-physicians-peers", "paid-family-leave-peers",
        "electoral-system-turnout", "sipri-milex-gdp-share-peers",
    ],
    "13. Existential threats to us quality of life and global hegemony.md": [
        "nasa-giss-global-temp-anomaly", "noaa-mauna-loa-co2-ppm", "global-nuclear-warheads-1986-2026",
        "noaa-disasters-cost-by-type", "rsf-press-freedom-peers", "climatewatch-top-emitters-history",
    ],
    "2. Big Changes.md": [
        "sec-buybacks-corporate-giants", "housing-vs-wages", "cms-medicare-top-drugs-spend",
        "eia-electricity-price-state-gap", "oecd-tax-revenue-gdp-peers", "private-union-decline",
        "sipri-top-military-spenders", "imf-sovereign-debt-g7",
    ],
    "Federal budget.md": [
        "usaspending-agency-outlays-compare", "usaspending-dod-budget-trajectory", "federal-revenue-sources",
        "sec-corporate-effective-tax-rates", "treasury-avg-debt-interest-rate", "usaspending-civilian-agencies-shift",
        "irs-audit-rate-millionaires-vs-eitc", "gao-oversight-roi",
    ],

    "3. Vision For Progress/1. Economic.md": [
        "productivity-vs-pay", "oecd-tax-revenue-gdp-peers", "private-union-decline",
    ],
    "3. Vision For Progress/11. Political Philosophy.md": [
        "world-pop-regime-type", "voter-turnout-peers", "free-expression-peers",
    ],
    "3. Vision For Progress/2. Social.md": [
        "relative-poverty-peers", "schooling-years-progress", "healthcare-spend-vs-life",
    ],
    "3. Vision For Progress/3. Environmental.md": [
        "nasa-giss-global-temp-anomaly", "clean-air-pm25-progress", "global-clean-vs-fossil-invest",
    ],
    "3. Vision For Progress/Personal notes on political philosophy.md": [
        "global-democracy-trend", "global-literacy-rise",
    ],
    "3. Vision For Progress/index.md": [
        "wealth-share-top-vs-bottom", "liberal-democracy-us-peers", "global-life-expectancy-rise",
        "lcoe-clean-vs-fossil-2010-2024",
    ],

    "7. The Wonders We Have Made/1. What We Built, and What We Build Next.md": [
        "global-life-expectancy-rise", "nasa-budget-share-history", "us-power-additions-mix",
    ],
    "7. The Wonders We Have Made/2. The Good Life, Art, and Discovery.md": [
        "working-hours-peers", "global-literacy-rise", "paid-family-leave-peers",
    ],
    "7. The Wonders We Have Made/3. Why Nothing Rotten Is Permanent.md": [
        "global-child-mortality-collapse", "global-extreme-poverty-1990-2025", "clean-air-pm25-progress",
    ],
    "7. The Wonders We Have Made/index.md": [
        "global-life-expectancy-rise", "global-literacy-rise", "lcoe-clean-vs-fossil-2010-2024",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Economic
    # ------------------------------------------------------------------
    "4. Domestic Agenda/index.md": [
        "wealth-share-top-vs-bottom", "housing-vs-wages", "healthcare-spend-vs-life",
        "lcoe-clean-vs-fossil-2010-2024",
    ],
    "4. Domestic Agenda/1. Economic/index.md": [
        "imf-inflation-shock-peers", "sec-corporate-effective-tax-rates", "oecd-tax-revenue-gdp-peers",
        "fdic-total-bank-assets-growth", "cfpb-complaints-by-product", "hmda-mortgage-denial-by-race",
        "private-union-decline", "agribusiness-four-firm-share",
    ],

    # 1.1 Income Inequality
    "4. Domestic Agenda/1. Economic/1. Income Inequality/1. Progressive Tax Code.md": [
        "oecd-tax-revenue-gdp-peers", "sec-corporate-effective-tax-rates", "top-marginal-tax-history",
        "effective-tax-rate-billionaires", "irs-audit-rate-millionaires-vs-eitc", "tax-haven-profit-shifting",
    ],
    "4. Domestic Agenda/1. Economic/1. Income Inequality/2. Establish Ubi.md": [
        "wealth-share-top-vs-bottom", "productivity-vs-pay", "relative-poverty-peers",
        "ceo-worker-pay-ratio", "oecd-tax-revenue-gdp-peers", "us-wealth-by-generation",
    ],
    "4. Domestic Agenda/1. Economic/1. Income Inequality/3. Surplus extraction (corporate).md": [
        "buybacks-vs-wage-growth", "productivity-vs-pay", "ceo-worker-pay-ratio",
    ],
    "4. Domestic Agenda/1. Economic/1. Income Inequality/index.md": [
        "wealth-share-top-vs-bottom", "inequality-gini-peers", "wealth-concentration-gini-peers",
        "us-wealth-by-generation",
    ],

    # 1.2 Employment / Labor
    "4. Domestic Agenda/1. Economic/2. Employment/1. Jobs Programs.md": [
        "unemployment-rate-peers", "us-renewable-jobs-vs-fossil", "manufacturing-employment",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/2. Job Training.md": [
        "unemployment-rate-peers", "schooling-years-progress", "ed-scorecard-debt-by-sector",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/3. Reduce Protectionism.md": [
        "us-effective-tariff-rate", "tariff-rates-history", "trade-openness-peers",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/1. Unions.md": [
        "private-union-decline", "nlrb-union-petitions",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/2. Minimum Wage.md": [
        "real-minimum-wage-erosion", "min-wage-vs-productivity",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/3. Child Protections.md": [
        "osha-inspector-coverage", "relative-poverty-peers",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/4. PTO, Safety.md": [
        "osha-inspector-coverage", "working-hours-peers", "paid-family-leave-peers",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/index.md": [
        "private-union-decline", "min-wage-vs-productivity", "osha-inspector-coverage",
        "paid-family-leave-peers",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/5. Care Economy and Paid Family Leave.md": [
        "childcare-cost-vs-rent", "paid-family-leave-peers",
    ],
    "4. Domestic Agenda/1. Economic/2. Employment/index.md": [
        "min-wage-vs-productivity", "ceo-worker-pay-ratio", "childcare-cost-vs-rent",
        "unemployment-rate-peers",
    ],

    # 1.3 Housing Affordability
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/1. Smart Densification.md": [
        "us-housing-starts-history", "urbanization-trend", "us-vs-peer-rail-transit-share",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/2. Upzone Resource Land.md": [
        "us-housing-starts-history", "housing-vs-wages",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/3. Federal Ownership Of State Lands.md": [
        "usaspending-doi-budget", "public-housing-share-peers",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/4. Eliminate Subsidies For Landowners.md": [
        "corporate-single-family-share", "us-median-home-price-income",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/6. Expand Public Housing.md": [
        "hmda-mortgage-denial-by-race", "public-housing-share-peers", "renter-cost-burden-breakdown",
        "us-housing-starts-history", "corporate-single-family-share", "us-homelessness-pit",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/7. Shall-Issue Permitting.md": [
        "renter-cost-burden-breakdown", "public-housing-share-peers",
    ],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/index.md": [
        "housing-vs-wages", "renter-cost-burden-breakdown", "us-median-home-price-income",
        "hmda-mortgage-denial-by-race",
    ],

    # 1.4 Food Insecurity & Soil Health
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/1. Agricultural Subsidies.md": [
        "usaspending-usda-budget", "agribusiness-four-firm-share", "us-factory-farm-share",
    ],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/2. Encourage Advancements.md": [
        "fao-cereal-yield-progress", "federal-rd-share-gdp",
    ],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/3. Sustainable Farming.md": [
        "fao-pesticide-use-cropland", "us-factory-farm-share", "fao-arable-land-per-person",
    ],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/4. Soil Health.md": [
        "fao-pesticide-use-cropland", "fao-arable-land-per-person", "us-factory-farm-share", "fao-cereal-yield-progress",
    ],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/index.md": [
        "food-insecurity-snap-trend", "food-prices-vs-cpi", "agribusiness-four-firm-share",
        "fao-arable-land-per-person",
    ],

    # 1.5 Sustainable Extraction
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/1. Mineral.md": [
        "critical-minerals-import-reliance", "usaspending-doi-budget",
    ],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/2. Ocean.md": [
        "fao-overfished-marine-stocks", "global-plastic-leakage", "fao-global-plastics-production",
    ],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/3. Gas.md": [
        "methane-emissions-by-sector", "sec-oil-majors-profit-surge", "lcoe-clean-vs-fossil-2010-2024",
    ],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/index.md": [
        "critical-minerals-import-reliance", "methane-emissions-by-sector", "usaspending-doi-budget",
        "global-deforestation-by-region",
    ],

    # 1.6 Financial
    "4. Domestic Agenda/1. Economic/6. Financial/1. National Debt.md": [
        "imf-sovereign-debt-g7", "treasury-avg-debt-interest-rate", "national-debt-gdp",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/10. Closing Corporate and Billionaire Tax Loopholes.md": [
        "sec-corporate-effective-tax-rates", "tax-haven-profit-shifting", "effective-tax-rate-billionaires", "corporate-tax-revenue-share",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/2. Interest Rates.md": [
        "fed-funds-rate-history", "us-lending-interest-rates",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/3. Social Security.md": [
        "ss-taxable-cap-share", "ssa-admin-cost-comparison", "usaspending-ssa-budget",
        "aging-population-peers",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/4. Inflation.md": [
        "imf-inflation-shock-peers", "family-essentials-inflation", "food-prices-vs-cpi", "auto-insurance-surge",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/5. Federal reserve.md": [
        "fed-funds-rate-history", "us-lending-interest-rates", "fdic-bank-failures-history",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/6. Consumer Protection and Antitrust.md": [
        "cfpb-complaints-top-companies", "cfpb-consumer-relief", "ftc-doj-merger-filings-challenges",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/7. Home and Auto Insurance Crisis.md": [
        "auto-insurance-surge", "noaa-disasters-cost-by-type",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/8. Private Equity and Corporate Takeovers.md": [
        "big-three-sp500-voting", "pe-nursing-home-outcomes", "buybacks-vs-wage-growth",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/9. Crypto, Banking and Postal Banking.md": [
        "postal-banking-global", "fdic-bank-failures-history", "fdic-total-bank-assets-growth",
    ],
    "4. Domestic Agenda/1. Economic/6. Financial/index.md": [
        "fdic-total-bank-assets-growth", "top4-bank-asset-share", "cfpb-complaints-by-product",
        "treasury-avg-debt-interest-rate",
    ],

    # 1.7–1.9 Infrastructure, Regional, Manufacturing
    "4. Domestic Agenda/1. Economic/7. Infrastructure/1. Transportation.md": [
        "highway-vs-transit-spend", "us-vs-peer-rail-transit-share", "electric-car-sales-boom",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/2. No public money for public stadiums.md": [
        "stadium-subsidy-vs-return", "usaspending-agency-outlays-compare",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/3. Broadband and Net Neutrality.md": [
        "broadband-price-peers", "broadband-penetration-peers",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/4. Data Centers and Ratepayer Protection.md": [
        "data-center-electricity-share", "eia-electricity-price-state-gap", "grid-interconnection-queue",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/5. State Capacity and Clean Permitting.md": [
        "grid-interconnection-queue", "us-power-additions-mix",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/index.md": [
        "highway-vs-transit-spend", "us-water-infra-needs", "broadband-price-peers",
        "grid-interconnection-queue",
    ],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/supergrid.md": [
        "grid-interconnection-queue", "us-electricity-mix", "eia-electricity-price-state-gap",
    ],
    "4. Domestic Agenda/1. Economic/8. Regional, SEE by state.md": [
        "eia-electricity-price-state-gap", "rural-hospital-closures", "housing-vs-wages",
    ],
    "4. Domestic Agenda/1. Economic/9. Domestic Manufacturing and Small Business.md": [
        "manufacturing-employment", "mfg-output-vs-jobs", "us-renewable-jobs-vs-fossil",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Social
    # ------------------------------------------------------------------
    "4. Domestic Agenda/2. Social/index.md": [
        "fbi-violent-crime-long-term", "ed-scorecard-debt-by-sector", "us-homelessness-pit",
        "hmda-mortgage-denial-by-race", "teacher-pay-penalty", "firearm-deaths-by-type",
        "local-newsroom-jobs",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/1. Race, Religion, Ethnicity, Gender, Orientation, Ableness.md": [
        "racial-wealth-gap-history", "hmda-mortgage-denial-by-race", "gender-pay-gap-trend",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/2. Voting rights.md": [
        "voter-turnout-peers", "electoral-system-turnout", "racial-wealth-gap-history",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/3. Lgbtq.md": [
        "free-expression-peers", "us-insurance-coverage-status",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/4. Women’s Rights/1. Body autonomy abortion.md": [
        "maternal-mortality-peers", "us-insurance-coverage-status",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/4. Women’s Rights/2. Gender-Based Violence and Abuse.md": [
        "women-parliament-peers", "fbi-violent-crime-long-term",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/4. Women’s Rights/4. Pay inequality.md": [
        "gender-pay-gap-trend", "paid-family-leave-peers",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/4. Women’s Rights/index.md": [
        "gender-pay-gap-trend", "maternal-mortality-peers", "women-parliament-peers",
        "paid-family-leave-peers",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/5. Disability Rights and Accessibility.md": [
        "us-insurance-coverage-status", "relative-poverty-peers",
    ],
    "4. Domestic Agenda/2. Social/1. Rights/index.md": [
        "racial-wealth-gap-history", "gender-pay-gap-trend", "voter-turnout-peers",
        "hmda-mortgage-denial-by-race",
    ],
    "4. Domestic Agenda/2. Social/10. Animal Rights.md": [
        "us-factory-farm-share", "biodiversity-living-planet", "agribusiness-four-firm-share",
    ],
    "4. Domestic Agenda/2. Social/11. Corruption/1. In government.md": [
        "political-corruption-peers", "propublica-lobby-trade-assoc-revenue", "world-pop-regime-type",
    ],
    "4. Domestic Agenda/2. Social/11. Corruption/2. In business and education.md": [
        "propublica-chamber-vs-phrma-trend", "top-lobbying-sectors",
    ],
    "4. Domestic Agenda/2. Social/11. Corruption/index.md": [
        "political-corruption-peers", "dark-money-outside-spending", "top-lobbying-sectors",
        "propublica-lobby-trade-assoc-revenue",
    ],
    "4. Domestic Agenda/2. Social/11. Corruption/legalbribes01.md": [
        "openfec-cycle-spending-surge", "dark-money-outside-spending", "top-001-campaign-share",
        "top-lobbying-sectors",
    ],
    "4. Domestic Agenda/2. Social/12. Veterans and Military Families.md": [
        "usaspending-va-budget", "veteran-va-vs-private-satisfaction", "veteran-homelessness-drop",
    ],
    "4. Domestic Agenda/2. Social/13. Local Journalism, Public Media, and Libraries.md": [
        "local-newsroom-jobs", "local-tv-consolidation", "rsf-press-freedom-subscores-us",
    ],
    "4. Domestic Agenda/2. Social/14. National Service and Civic Renewal.md": [
        "voter-turnout-peers", "local-newsroom-jobs", "usaspending-civilian-agencies-shift",
    ],
    "4. Domestic Agenda/2. Social/2. Combat Racial Inequality.md": [
        "racial-wealth-gap-history", "hmda-mortgage-denial-by-race",
    ],
    "4. Domestic Agenda/2. Social/3. Immigration Reform.md": [
        "migrant-share-peers", "h1b-petition-wage-levels", "usaspending-dhs-budget",
        "unhcr-global-displacement-types",
    ],
    "4. Domestic Agenda/2. Social/4. End Homelessness.md": [
        "us-homelessness-pit", "veteran-homelessness-drop", "hmda-mortgage-denial-by-race",
        "renter-cost-burden-breakdown", "public-housing-share-peers",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/1. Overhaul Police.md": [
        "fbi-violent-crime-long-term", "police-spend-vs-clearance", "police-settlement-payouts",
        "incarceration-rate-peers", "pretrial-jail-detention-mix", "private-prison-inmates",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/2. End Mass Incarceration.md": [
        "incarceration-rate-peers", "us-incarceration-vs-spending", "private-prison-inmates",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/3. Promote Rehabilitation.md": [
        "pretrial-jail-detention-mix", "us-incarceration-vs-spending", "us-overdose-crisis",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/4. Sentencing guidelines, Title 18.md": [
        "incarceration-rate-peers", "fbi-violent-crime-long-term",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/5. Gun violence in schools.md": [
        "firearm-deaths-by-type", "gun-ownership-vs-homicide",
    ],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/index.md": [
        "fbi-violent-crime-long-term", "incarceration-rate-peers", "police-spend-vs-clearance",
        "pretrial-jail-detention-mix",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/1. Tuition Free College.md": [
        "ed-scorecard-debt-by-sector", "student-debt-by-age", "college-tuition-vs-cpi",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/2. Universal School.md": [
        "childcare-cost-vs-rent", "teacher-pay-penalty", "schooling-years-progress",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/3. Vouchers.md": [
        "voucher-fiscal-diversion", "teacher-pay-penalty",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/4. Homeschool and Vouchers.md": [
        "voucher-fiscal-diversion", "schooling-years-progress",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/5. Reduce Administrative Bloat.md": [
        "teacher-pay-penalty", "ed-scorecard-debt-by-sector",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/6. Student Debt Cancellation.md": [
        "student-debt-by-age", "ed-scorecard-debt-by-sector",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/7. Falling Performance.md": [
        "schooling-years-progress", "teacher-pay-penalty", "global-literacy-rise",
    ],
    "4. Domestic Agenda/2. Social/6. Improve Education/index.md": [
        "ed-scorecard-debt-by-sector", "student-debt-by-age", "teacher-pay-penalty",
        "voucher-fiscal-diversion",
    ],
    "4. Domestic Agenda/2. Social/7. Tax Exempt Organizations.md": [
        "propublica-lobby-trade-assoc-revenue", "propublica-chamber-vs-phrma-trend",
    ],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/1. Nationwide gun laws.md": [
        "firearm-deaths-by-type", "gun-ownership-vs-homicide",
    ],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/2. Violence and Mass Shootings.md": [
        "firearm-deaths-by-type", "homicide-rate-peers", "suicide-rate-trend",
    ],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/index.md": [
        "firearm-deaths-by-type", "gun-ownership-vs-homicide", "homicide-rate-peers",
    ],
    "4. Domestic Agenda/2. Social/9. Marajuana.md": [
        "cannabis-arrests-legalization", "incarceration-rate-peers",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Environmental
    # ------------------------------------------------------------------
    "4. Domestic Agenda/3. Environmental/1. Mitigate Impacts.md": [
        "noaa-disasters-cost-by-type", "fema-disaster-fund-outlays", "clean-air-pm25-progress",
        "us-water-infra-needs",
    ],
    "4. Domestic Agenda/3. Environmental/2. Carbon Tax.md": [
        "co2-per-capita-peers", "us-ghg-by-sector", "lcoe-clean-vs-fossil-2010-2024",
    ],
    "4. Domestic Agenda/3. Environmental/3. Nuclear Energy.md": [
        "us-electricity-mix", "us-power-additions-mix", "lcoe-clean-vs-fossil-2010-2024",
        "co2-by-fuel-global",
    ],
    "4. Domestic Agenda/3. Environmental/4. Waste Management.md": [
        "fao-global-plastics-production", "plastic-waste-peers", "global-plastic-leakage",
    ],
    "4. Domestic Agenda/3. Environmental/5. Biodiversity.md": [
        "biodiversity-living-planet", "global-deforestation-by-region", "deforestation-forest-share",
    ],
    "4. Domestic Agenda/3. Environmental/6. Natural Disasters.md": [
        "noaa-disasters-count-by-decade", "noaa-disasters-cost-by-type", "fema-disaster-fund-outlays",
        "natural-disasters-trend",
    ],
    "4. Domestic Agenda/3. Environmental/7. Research.md": [
        "usaspending-nsf-budget", "federal-rd-share-gdp", "nasa-giss-global-temp-anomaly",
    ],
    "4. Domestic Agenda/3. Environmental/8. Water Infrastructure and PFAS.md": [
        "us-water-infra-needs", "usgs-colorado-river-flow-decline", "water-withdrawals-peers",
    ],
    "4. Domestic Agenda/3. Environmental/index.md": [
        "nasa-giss-global-temp-anomaly", "noaa-mauna-loa-co2-ppm", "noaa-disasters-cost-by-type",
        "noaa-disasters-count-by-decade", "epa-echo-clean-air-violators-states",
        "usgs-colorado-river-flow-decline", "eia-electricity-price-state-gap",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Political Reform
    # ------------------------------------------------------------------
    "4. Domestic Agenda/4. Political Reform/1. Statehood.md": [
        "competitive-house-seats-decline", "voter-turnout-peers", "electoral-system-turnout",
    ],
    "4. Domestic Agenda/4. Political Reform/2. Executive.md": [
        "fedreg-executive-orders-by-year", "trump-eo-action-status", "fedreg-final-rules-by-agency",
    ],
    "4. Domestic Agenda/4. Political Reform/3. Judicial.md": [
        "scotus-public-approval", "liberal-democracy-us-peers", "political-corruption-peers",
    ],
    "4. Domestic Agenda/4. Political Reform/4. Legislative.md": [
        "congress-reelection-vs-approval", "competitive-house-seats-decline", "top-lobbying-sectors",
    ],
    "4. Domestic Agenda/4. Political Reform/5. Honor Treaties.md": [
        "usaspending-doi-budget", "hmda-mortgage-denial-by-race", "usgs-colorado-river-flow-decline",
    ],
    "4. Domestic Agenda/4. Political Reform/6. Electoral Systems and Ballot Access.md": [
        "electoral-system-turnout", "voter-turnout-peers", "competitive-house-seats-decline",
    ],
    "4. Domestic Agenda/4. Political Reform/7. Campaign Finance.md": [
        "openfec-cycle-spending-surge", "dark-money-outside-spending", "top-001-campaign-share",
    ],
    "4. Domestic Agenda/4. Political Reform/8. Federal Supremacy and Civil War Prevention Protocol.md": [
        "liberal-democracy-us-peers", "trump-eo-action-status", "scotus-public-approval",
    ],
    "4. Domestic Agenda/4. Political Reform/9. Civil Service and Anti-Privatization.md": [
        "usaspending-civilian-agencies-shift", "fedreg-final-rules-by-agency", "gao-oversight-roi",
    ],
    "4. Domestic Agenda/4. Political Reform/index.md": [
        "openfec-cycle-spending-surge", "propublica-chamber-vs-phrma-trend", "fedreg-executive-orders-by-year",
        "rsf-press-freedom-subscores-us", "competitive-house-seats-decline", "scotus-public-approval",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Technology
    # ------------------------------------------------------------------
    "4. Domestic Agenda/5. Technology/1. Encourage Innovation.md": [
        "federal-rd-share-gdp", "rd-spending-peers", "usaspending-nsf-budget",
    ],
    "4. Domestic Agenda/5. Technology/2. Misinformation.md": [
        "rsf-press-freedom-subscores-us", "us-cyber-incidents-critical", "local-newsroom-jobs",
    ],
    "4. Domestic Agenda/5. Technology/3. Protect Privacy.md": [
        "us-data-breach-records", "sec-big-tech-buybacks-vs-rd",
    ],
    "4. Domestic Agenda/5. Technology/4. Ai And Automation.md": [
        "ai-private-investment", "data-center-electricity-share", "mfg-output-vs-jobs",
    ],
    "4. Domestic Agenda/5. Technology/5. Space.md": [
        "orbital-launches-by-actor", "space-launches-history", "nasa-budget-share-history",
        "usaspending-nasa-budget",
    ],
    "4. Domestic Agenda/5. Technology/6. Genetic Engineering.md": [
        "federal-rd-share-gdp", "rd-spending-peers", "openfda-recalls-by-year",
    ],
    "4. Domestic Agenda/5. Technology/7. Enforcement.md": [
        "us-cyber-incidents-critical", "us-data-breach-records",
    ],
    "4. Domestic Agenda/5. Technology/8. Social Media, Youth, and Gambling Addiction.md": [
        "big-tech-sp500-share", "us-988-crisis-contacts", "media-conglomerate-share",
    ],
    "4. Domestic Agenda/5. Technology/9. Domestic Surveillance and Fourth Amendment.md": [
        "us-data-breach-records", "free-expression-peers", "big-tech-sp500-share",
    ],
    "4. Domestic Agenda/5. Technology/index.md": [
        "sec-big-tech-buybacks-vs-rd", "big-tech-sp500-share", "federal-rd-share-gdp",
        "ai-private-investment", "us-data-breach-records", "broadband-price-peers",
    ],

    # ------------------------------------------------------------------
    # Domestic Agenda — Healthcare & Mental Health
    # ------------------------------------------------------------------
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/1. Public Option.md": [
        "us-vs-peer-drug-prices", "health-admin-overhead-peers", "us-insurance-coverage-status",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/2. Free National Healthcare.md": [
        "who-uhc-vs-physicians-peers", "cms-medicare-top-drugs-spend", "sec-pharma-profit-margins",
        "health-admin-overhead-peers", "us-insurance-coverage-status", "maternal-mortality-peers",
        "rural-hospital-closures",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/3. Dental Care Free To All.md": [
        "us-insurance-coverage-status", "health-admin-overhead-peers",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/4. Prescription Drug Pricing and Public Pharma.md": [
        "cms-medicare-top-drugs-spend", "cms-medicare-drug-price-growth", "us-vs-peer-drug-prices",
        "drug-medical-inflation", "sec-pharma-profit-margins",
    ],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/index.md": [
        "healthcare-spend-vs-life", "us-insurance-coverage-status", "who-uhc-vs-physicians-peers",
        "health-admin-overhead-peers",
    ],
    "4. Domestic Agenda/6. Healthcare/2. Disease.md": [
        "global-life-expectancy-rise", "who-uhc-vs-physicians-peers", "nih-research-vs-pharma-mkt",
    ],
    "4. Domestic Agenda/6. Healthcare/3. Life Extension.md": [
        "aging-population-peers", "global-life-expectancy-rise", "pe-nursing-home-outcomes",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/1. See Universal Health Care.md": [
        "overdose-deaths-by-substance", "health-admin-overhead-peers",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/10. Refocus Dea Fda.md": [
        "fda-user-fee-share", "openfda-recalls-by-year", "cannabis-arrests-legalization",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/2. See Mental Health Crisis Response.md": [
        "us-988-crisis-contacts", "mental-health-shortage-gap",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/3. See Treatment In Prisons.md": [
        "pretrial-jail-detention-mix", "us-overdose-crisis",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/4. See Universal Basic Income.md": [
        "relative-poverty-peers", "us-988-crisis-contacts",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/5. Addiction Treatment.md": [
        "overdose-deaths-by-substance", "us-overdose-crisis", "mental-health-shortage-gap",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/6. School-Based Mental Health Services.md": [
        "mental-health-shortage-gap", "suicide-rate-trend",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/7. Long Term Care.md": [
        "pe-nursing-home-outcomes", "aging-population-peers",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/8. WOTC.md": [
        "unemployment-rate-peers", "mental-health-shortage-gap",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/9. Mental Health Emergency Centers.md": [
        "us-988-crisis-contacts", "mental-health-shortage-gap",
    ],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/index.md": [
        "overdose-deaths-by-substance", "mental-health-shortage-gap", "us-988-crisis-contacts",
        "suicide-rate-trend",
    ],
    "4. Domestic Agenda/6. Healthcare/index.md": [
        "cms-medicare-top-drugs-spend", "cms-medicare-drug-price-growth", "sec-pharma-profit-margins",
        "who-uhc-vs-physicians-peers", "openfda-recalls-by-year", "us-insurance-coverage-status",
        "overdose-deaths-by-substance", "rural-hospital-closures",
    ],

    # ------------------------------------------------------------------
    # Foreign Policy (Thematic — all 48 pages)
    # ------------------------------------------------------------------
    "5. Foreign Policy/1. Foreign Policy Philosophy and Vision.md": [
        "us-defense-vs-diplomacy-budget", "foreign-aid-peers", "world-pop-regime-type",
    ],
    "5. Foreign Policy/2. Rebuilding Trust With Allies in the Global Order.md": [
        "world-pop-regime-type", "sipri-milex-gdp-share-peers", "foreign-aid-peers",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/1. Honor the Military.md": [
        "usaspending-va-budget", "veteran-va-vs-private-satisfaction", "usaspending-dod-budget-trajectory",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/2. Nuclear Proliferation.md": [
        "global-nuclear-warheads-1986-2026", "sipri-top-military-spenders", "sec-defense-primes-revenue",
        "usaspending-dod-budget-trajectory", "sipri-milex-gdp-share-peers", "armed-conflict-deaths",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/3. Ending Current Wars.md": [
        "armed-conflict-deaths", "us-defense-vs-diplomacy-budget", "unhcr-global-displacement-types",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/4. Preventing Future Wars.md": [
        "global-arms-exports-share", "us-defense-vs-diplomacy-budget", "sipri-top-military-spenders",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/5. Redefining 21st-Century Security.md": [
        "nasa-giss-global-temp-anomaly", "unhcr-global-displacement-types", "us-cyber-incidents-critical",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/6. Cyber Warfare and Global Cybersecurity.md": [
        "us-cyber-incidents-critical", "us-data-breach-records",
    ],
    "5. Foreign Policy/3. Defense, Peace and Security/index.md": [
        "sipri-top-military-spenders", "sipri-milex-gdp-share-peers", "global-nuclear-warheads-1986-2026",
        "armed-conflict-deaths",
    ],

    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/1. Democracy and Human Rights.md": [
        "liberal-democracy-us-peers", "rsf-press-freedom-peers", "global-democracy-trend",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/10. Indigenous Peoples Rights.md": [
        "global-extreme-poverty-1990-2025", "world-pop-regime-type",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/2. Countering Global Authoritarianism.md": [
        "world-pop-regime-type", "global-democracy-trend", "rsf-press-freedom-peers",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/3. Anti-Appeasement Doctrine.md": [
        "world-pop-regime-type", "armed-conflict-deaths", "sipri-milex-gdp-share-peers",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/4. Upholding International Law.md": [
        "armed-conflict-deaths", "unhcr-global-displacement-types", "us-defense-vs-diplomacy-budget",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/5. Reforming International Institutions.md": [
        "foreign-aid-peers", "world-pop-regime-type", "unhcr-global-displacement-types",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/6. Regional Integration.md": [
        "trade-openness-peers", "foreign-aid-peers",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/7. Soft Power and Public Diplomacy.md": [
        "foreign-aid-peers", "us-defense-vs-diplomacy-budget",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/8. Global Gender Equality.md": [
        "women-parliament-peers", "gender-pay-gap-trend",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/9. Global Minority Rights.md": [
        "free-expression-peers", "unhcr-global-displacement-types",
    ],
    "5. Foreign Policy/4. Diplomacy, Law and Human Rights/index.md": [
        "world-pop-regime-type", "rsf-press-freedom-peers", "foreign-aid-peers",
        "political-corruption-peers",
    ],

    "5. Foreign Policy/5. International Economic Policy/1. Trade Agreements.md": [
        "imf-inflation-shock-peers", "us-effective-tariff-rate", "trade-openness-peers",
        "oecd-tax-revenue-gdp-peers", "tax-haven-profit-shifting", "global-extreme-poverty-1990-2025",
    ],
    "5. Foreign Policy/5. International Economic Policy/10. Global Poverty and Inequality.md": [
        "global-extreme-poverty-1990-2025", "inequality-gini-peers",
    ],
    "5. Foreign Policy/5. International Economic Policy/2. Strategic Economic Competition With China.md": [
        "trade-openness-peers", "critical-minerals-import-reliance", "rd-spending-peers",
    ],
    "5. Foreign Policy/5. International Economic Policy/3. Global Supply Chains.md": [
        "critical-minerals-import-reliance", "trade-openness-peers",
    ],
    "5. Foreign Policy/5. International Economic Policy/4. Foreign Ownership of US Land and Assets.md": [
        "fao-arable-land-per-person", "tax-haven-profit-shifting",
    ],
    "5. Foreign Policy/5. International Economic Policy/5. Global Economic Imbalances and Debt.md": [
        "imf-sovereign-debt-g7", "tax-haven-profit-shifting",
    ],
    "5. Foreign Policy/5. International Economic Policy/6. International Tax Competition.md": [
        "tax-haven-profit-shifting", "oecd-tax-revenue-gdp-peers", "sec-corporate-effective-tax-rates",
    ],
    "5. Foreign Policy/5. International Economic Policy/7. International Intellectual Property Reform.md": [
        "rd-spending-peers", "us-vs-peer-drug-prices",
    ],
    "5. Foreign Policy/5. International Economic Policy/8. Economic Sanctions Reform.md": [
        "us-effective-tariff-rate", "imf-inflation-shock-peers",
    ],
    "5. Foreign Policy/5. International Economic Policy/9. Development Assistance.md": [
        "foreign-aid-peers", "global-extreme-poverty-1990-2025",
    ],
    "5. Foreign Policy/5. International Economic Policy/index.md": [
        "trade-openness-peers", "tariff-rates-history", "tax-haven-profit-shifting",
        "imf-sovereign-debt-g7",
    ],

    "5. Foreign Policy/6. Climate, Environment and Global Commons/1. Global Climate Crisis.md": [
        "nasa-giss-global-temp-anomaly", "noaa-mauna-loa-co2-ppm", "climatewatch-top-emitters-history",
        "noaa-disasters-cost-by-type", "noaa-disasters-count-by-decade", "global-clean-vs-fossil-invest",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/2. Global Clean Energy and Security.md": [
        "global-clean-vs-fossil-invest", "renewable-energy-peers", "clean-energy-cost-drop",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/3. Global Water Management.md": [
        "water-withdrawals-peers", "usgs-colorado-river-flow-decline",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/4. Global Deforestation.md": [
        "global-deforestation-by-region", "deforestation-forest-share",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/5. Transboundary Pollution.md": [
        "climatewatch-top-emitters-history", "co2-by-fuel-global", "clean-air-pm25-progress",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/6. Sustainable Ocean Governance.md": [
        "fao-overfished-marine-stocks", "global-plastic-leakage", "fao-global-plastics-production",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/7. International Space Governance.md": [
        "orbital-launches-by-actor", "space-launches-history",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/8. Emerging Technologies Governance.md": [
        "ai-private-investment", "rd-spending-peers", "us-cyber-incidents-critical",
    ],
    "5. Foreign Policy/6. Climate, Environment and Global Commons/index.md": [
        "nasa-giss-global-temp-anomaly", "climatewatch-top-emitters-history",
        "global-deforestation-by-region", "fao-overfished-marine-stocks",
    ],

    "5. Foreign Policy/7. Global Health, Food and Human Mobility/1. Global Health and Health Equity.md": [
        "who-uhc-vs-physicians-peers", "global-child-mortality-collapse", "global-life-expectancy-rise",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/2. International Drug Policy.md": [
        "us-overdose-crisis", "overdose-deaths-by-substance", "cannabis-arrests-legalization",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/3. Global Food Security.md": [
        "fao-cereal-yield-progress", "fao-arable-land-per-person", "agribusiness-four-firm-share",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/4. Global Migration and Humane Immigration.md": [
        "unhcr-global-displacement-types", "unhcr-forced-displacement", "migrant-share-peers",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/5. Global Demographic Trends.md": [
        "aging-population-peers", "global-extreme-poverty-1990-2025",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/6. Global Urbanization.md": [
        "urbanization-trend", "us-vs-peer-rail-transit-share",
    ],
    "5. Foreign Policy/7. Global Health, Food and Human Mobility/index.md": [
        "who-uhc-vs-physicians-peers", "unhcr-global-displacement-types",
        "fao-cereal-yield-progress", "aging-population-peers",
    ],

    "5. Foreign Policy/index.md": [
        "sipri-top-military-spenders", "sipri-milex-gdp-share-peers", "unhcr-global-displacement-types",
        "rsf-press-freedom-peers", "climatewatch-top-emitters-history", "imf-sovereign-debt-g7",
        "usaspending-dod-budget-trajectory",
    ],

    # ------------------------------------------------------------------
    # Independent Agencies (all 74 pages)
    # ------------------------------------------------------------------
    "Agencies/2. Independent Agencies.md": [
        "fedreg-final-rules-by-agency", "usaspending-civilian-agencies-shift", "gao-oversight-roi",
    ],
    "Agencies/4. Government-Sponsored Enterprises (GSEs).md": [
        "hmda-mortgage-denial-by-race", "us-median-home-price-income",
    ],
    "Agencies/5. Federally Chartered Corporations.md": [
        "us-vs-peer-rail-transit-share", "postal-banking-global",
    ],
    "Agencies/6. Quasi-Governmental Organizations.md": [
        "usaspending-civilian-agencies-shift", "gao-oversight-roi",
    ],
    "Agencies/7. Independent Audit and Research Bodies.md": [
        "gao-oversight-roi", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/8. Federally Funded Research and Development Centers (FFRDCs).md": [
        "federal-rd-share-gdp", "rd-spending-peers",
    ],
    "Agencies/DOGE_OPM_GSA.md": [
        "usaspending-civilian-agencies-shift", "gao-oversight-roi",
    ],
    "Agencies/EPA.md": [
        "epa-echo-clean-air-violators-states", "noaa-mauna-loa-co2-ppm", "noaa-disasters-cost-by-type",
        "clean-air-pm25-progress", "fedreg-final-rules-by-agency",
    ],
    "Agencies/USAID.md": [
        "unhcr-global-displacement-types", "foreign-aid-peers", "global-extreme-poverty-1990-2025",
        "who-uhc-vs-physicians-peers", "global-child-mortality-collapse",
    ],
    "Agencies/Financial_and_Market_Regulators.md": [
        "cfpb-complaints-top-companies", "fdic-bank-failures-history", "sec-buybacks-corporate-giants",
    ],
    "Agencies/Independent_Commissions_and_IC.md": [
        "nlrb-union-petitions", "usaspending-ssa-budget", "us-defense-vs-diplomacy-budget",
    ],

    # Agencies/financial
    "Agencies/financial/CFPB.md": [
        "cfpb-complaints-top-companies", "cfpb-complaints-by-product", "cfpb-consumer-relief",
        "hmda-mortgage-denial-by-race",
    ],
    "Agencies/financial/CFTC.md": [
        "fdic-bank-failures-history", "agribusiness-four-firm-share",
    ],
    "Agencies/financial/FCA.md": [
        "usaspending-usda-budget", "agribusiness-four-firm-share",
    ],
    "Agencies/financial/FDIC.md": [
        "fdic-total-bank-assets-growth", "fdic-bank-failures-history", "top4-bank-asset-share",
        "cfpb-complaints-by-product",
    ],
    "Agencies/financial/Fed.md": [
        "fed-funds-rate-history", "us-lending-interest-rates", "imf-inflation-shock-peers",
    ],
    "Agencies/financial/FHFA.md": [
        "hmda-mortgage-denial-by-race", "housing-vs-wages",
    ],
    "Agencies/financial/FTC.md": [
        "ftc-doj-merger-filings-challenges", "agribusiness-four-firm-share", "cfpb-consumer-relief",
    ],
    "Agencies/financial/NCUA.md": [
        "fdic-bank-failures-history", "top4-bank-asset-share",
    ],
    "Agencies/financial/SBA.md": [
        "manufacturing-employment", "us-lending-interest-rates", "cfpb-complaints-by-product",
    ],
    "Agencies/financial/SEC.md": [
        "sec-buybacks-corporate-giants", "sec-corporate-effective-tax-rates", "big-three-sp500-voting",
    ],

    # Agencies/infrastructure-energy
    "Agencies/infrastructure-energy/Amtrak.md": [
        "us-vs-peer-rail-transit-share", "usaspending-agency-outlays-compare",
    ],
    "Agencies/infrastructure-energy/CSB.md": [
        "osha-inspector-coverage", "epa-echo-clean-air-violators-states",
    ],
    "Agencies/infrastructure-energy/DNFSB.md": [
        "global-nuclear-warheads-1986-2026", "usaspending-dod-budget-trajectory",
    ],
    "Agencies/infrastructure-energy/FCC.md": [
        "broadband-price-peers", "local-tv-consolidation", "broadband-penetration-peers",
    ],
    "Agencies/infrastructure-energy/FERC.md": [
        "grid-interconnection-queue", "eia-electricity-price-state-gap",
    ],
    "Agencies/infrastructure-energy/FMC.md": [
        "trade-openness-peers", "us-effective-tariff-rate",
    ],
    "Agencies/infrastructure-energy/NRC.md": [
        "us-electricity-mix", "lcoe-clean-vs-fossil-2010-2024",
    ],
    "Agencies/infrastructure-energy/PRC.md": [
        "postal-banking-global", "fedreg-final-rules-by-agency",
    ],
    "Agencies/infrastructure-energy/STB.md": [
        "us-vs-peer-rail-transit-share", "agribusiness-four-firm-share",
    ],
    "Agencies/infrastructure-energy/TVA.md": [
        "us-power-additions-mix", "eia-electricity-price-state-gap",
    ],
    "Agencies/infrastructure-energy/USPS.md": [
        "postal-banking-global", "usaspending-civilian-agencies-shift",
    ],

    # Agencies/intelligence-ethics-civil-service
    "Agencies/intelligence-ethics-civil-service/ACUS.md": [
        "fedreg-final-rules-by-agency", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/intelligence-ethics-civil-service/CIA.md": [
        "us-defense-vs-diplomacy-budget", "rsf-press-freedom-peers",
    ],
    "Agencies/intelligence-ethics-civil-service/EAC.md": [
        "electoral-system-turnout", "voter-turnout-peers",
    ],
    "Agencies/intelligence-ethics-civil-service/FEC.md": [
        "openfec-cycle-spending-surge", "dark-money-outside-spending", "top-001-campaign-share",
    ],
    "Agencies/intelligence-ethics-civil-service/FRTIB.md": [
        "us-wealth-by-generation", "ssa-admin-cost-comparison",
    ],
    "Agencies/intelligence-ethics-civil-service/GSA.md": [
        "usaspending-top-federal-contractors", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/intelligence-ethics-civil-service/MSPB.md": [
        "usaspending-civilian-agencies-shift", "gao-oversight-roi",
    ],
    "Agencies/intelligence-ethics-civil-service/NCPC.md": [
        "public-housing-share-peers", "us-vs-peer-rail-transit-share",
    ],
    "Agencies/intelligence-ethics-civil-service/ODNI.md": [
        "us-defense-vs-diplomacy-budget", "us-cyber-incidents-critical",
    ],
    "Agencies/intelligence-ethics-civil-service/OGE.md": [
        "political-corruption-peers", "top-lobbying-sectors",
    ],
    "Agencies/intelligence-ethics-civil-service/OPM.md": [
        "usaspending-civilian-agencies-shift", "paid-family-leave-peers",
    ],
    "Agencies/intelligence-ethics-civil-service/OSC.md": [
        "political-corruption-peers", "gao-oversight-roi",
    ],
    "Agencies/intelligence-ethics-civil-service/SSS.md": [
        "usaspending-dod-budget-trajectory", "sipri-milex-gdp-share-peers",
    ],
    "Agencies/intelligence-ethics-civil-service/USCCR.md": [
        "racial-wealth-gap-history", "hmda-mortgage-denial-by-race",
    ],

    # Agencies/labor-safety
    "Agencies/labor-safety/CPSC.md": [
        "openfda-recalls-by-year", "cfpb-consumer-relief",
    ],
    "Agencies/labor-safety/EEOC.md": [
        "gender-pay-gap-trend", "racial-wealth-gap-history",
    ],
    "Agencies/labor-safety/FLRA.md": [
        "nlrb-union-petitions", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/labor-safety/FMCS.md": [
        "nlrb-union-petitions", "private-union-decline",
    ],
    "Agencies/labor-safety/FMSHRC.md": [
        "osha-inspector-coverage", "critical-minerals-import-reliance",
    ],
    "Agencies/labor-safety/NLRB.md": [
        "nlrb-union-petitions", "private-union-decline",
    ],
    "Agencies/labor-safety/NMB.md": [
        "private-union-decline", "us-vs-peer-rail-transit-share",
    ],
    "Agencies/labor-safety/NTSB.md": [
        "us-vs-peer-rail-transit-share", "electric-car-sales-boom",
    ],
    "Agencies/labor-safety/OSHRC.md": [
        "osha-inspector-coverage", "private-union-decline",
    ],
    "Agencies/labor-safety/PBGC.md": [
        "ss-taxable-cap-share", "aging-population-peers",
    ],
    "Agencies/labor-safety/RRB.md": [
        "ss-taxable-cap-share", "ssa-admin-cost-comparison",
    ],
    "Agencies/labor-safety/SSA.md": [
        "ss-taxable-cap-share", "ssa-admin-cost-comparison", "usaspending-ssa-budget",
    ],

    # Agencies/science-culture-civic
    "Agencies/science-culture-civic/AmeriCorps.md": [
        "voter-turnout-peers", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/science-culture-civic/IMLS.md": [
        "global-literacy-rise", "rsf-press-freedom-subscores-us",
    ],
    "Agencies/science-culture-civic/NARA.md": [
        "fedreg-executive-orders-by-year", "fedreg-final-rules-by-agency",
    ],
    "Agencies/science-culture-civic/NASA.md": [
        "usaspending-nasa-budget", "nasa-budget-share-history", "orbital-launches-by-actor",
    ],
    "Agencies/science-culture-civic/NEA.md": [
        "free-expression-peers", "usaspending-civilian-agencies-shift",
    ],
    "Agencies/science-culture-civic/NEH.md": [
        "global-literacy-rise", "free-expression-peers",
    ],
    "Agencies/science-culture-civic/NSF.md": [
        "usaspending-nsf-budget", "federal-rd-share-gdp", "rd-spending-peers",
    ],
    "Agencies/science-culture-civic/Peace_Corps.md": [
        "foreign-aid-peers", "us-defense-vs-diplomacy-budget",
    ],
    "Agencies/science-culture-civic/USAGM.md": [
        "rsf-press-freedom-peers", "free-expression-peers",
    ],

    # Agencies/trade-development
    "Agencies/trade-development/ADF.md": [
        "global-extreme-poverty-1990-2025", "foreign-aid-peers",
    ],
    "Agencies/trade-development/DFC.md": [
        "global-clean-vs-fossil-invest", "foreign-aid-peers",
    ],
    "Agencies/trade-development/EXIM.md": [
        "trade-openness-peers", "us-effective-tariff-rate",
    ],
    "Agencies/trade-development/IAF.md": [
        "global-extreme-poverty-1990-2025", "foreign-aid-peers",
    ],
    "Agencies/trade-development/MCC.md": [
        "foreign-aid-peers", "world-pop-regime-type",
    ],
    "Agencies/trade-development/USITC.md": [
        "us-effective-tariff-rate", "tariff-rates-history",
    ],
    "Agencies/trade-development/USTDA.md": [
        "trade-openness-peers", "global-clean-vs-fossil-invest",
    ],

    # ------------------------------------------------------------------
    # Branches & Legislative Agencies
    # ------------------------------------------------------------------
    "Branches/Congress_Legislative_Mandate.md": [
        "top-lobbying-sectors", "usaspending-agency-outlays-compare", "competitive-house-seats-decline",
    ],
    "Branches/Judiciary_and_State_Compacts.md": [
        "scotus-public-approval", "liberal-democracy-us-peers",
    ],
    "Branches/index.md": [
        "usaspending-agency-outlays-compare", "fedreg-final-rules-by-agency", "trump-eo-action-status",
    ],
    "Branches/legislative-agencies/CBO.md": [
        "federal-revenue-sources", "national-debt-gdp",
    ],
    "Branches/legislative-agencies/CRS.md": [
        "federal-rd-share-gdp", "gao-oversight-roi",
    ],
    "Branches/legislative-agencies/GAO.md": [
        "gao-oversight-roi", "irs-audit-rate-millionaires-vs-eitc",
    ],
    "Branches/legislative-agencies/LOC.md": [
        "global-literacy-rise", "rsf-press-freedom-subscores-us",
    ],

    # ------------------------------------------------------------------
    # Cabinet Departments (all 17 pages)
    # ------------------------------------------------------------------
    "Departments/Commerce.md": [
        "trade-openness-peers", "noaa-disasters-cost-by-type", "manufacturing-employment",
    ],
    "Departments/DHS.md": [
        "usaspending-dhs-budget", "fema-disaster-fund-outlays", "unhcr-global-displacement-types",
    ],
    "Departments/DOE.md": [
        "eia-electricity-price-state-gap", "us-power-additions-mix", "lcoe-clean-vs-fossil-2010-2024",
        "grid-interconnection-queue", "us-renewable-jobs-vs-fossil",
    ],
    "Departments/DOI.md": [
        "usaspending-doi-budget", "usgs-colorado-river-flow-decline", "water-withdrawals-peers", "biodiversity-living-planet",
    ],
    "Departments/DOJ.md": [
        "fbi-violent-crime-long-term", "incarceration-rate-peers", "pretrial-jail-detention-mix",
        "ftc-doj-merger-filings-challenges", "private-prison-inmates",
    ],
    "Departments/DOL.md": [
        "osha-inspector-coverage", "private-union-decline", "nlrb-union-petitions",
        "min-wage-vs-productivity", "paid-family-leave-peers",
    ],
    "Departments/DOS.md": [
        "unhcr-global-displacement-types", "foreign-aid-peers", "rsf-press-freedom-peers",
        "usaspending-civilian-agencies-shift", "global-extreme-poverty-1990-2025",
    ],
    "Departments/DOT.md": [
        "highway-vs-transit-spend", "us-vs-peer-rail-transit-share", "usaspending-agency-outlays-compare",
        "electric-car-sales-boom",
    ],
    "Departments/DoD.md": [
        "usaspending-dod-budget-trajectory", "usaspending-top-federal-contractors", "sipri-top-military-spenders",
        "sec-defense-primes-revenue", "sipri-milex-gdp-share-peers",
    ],
    "Departments/ED.md": [
        "ed-scorecard-debt-by-sector", "student-debt-by-age", "college-tuition-vs-cpi",
        "teacher-pay-penalty", "voucher-fiscal-diversion",
    ],
    "Departments/HHS.md": [
        "cms-medicare-top-drugs-spend", "cms-medicare-drug-price-growth", "openfda-recalls-by-year",
        "who-uhc-vs-physicians-peers", "sec-pharma-profit-margins",
    ],
    "Departments/HUD.md": [
        "hmda-mortgage-denial-by-race", "renter-cost-burden-breakdown", "public-housing-share-peers",
        "us-homelessness-pit", "corporate-single-family-share",
    ],
    "Departments/Treasury.md": [
        "treasury-avg-debt-interest-rate", "sec-corporate-effective-tax-rates", "oecd-tax-revenue-gdp-peers",
        "imf-sovereign-debt-g7", "irs-audit-rate-millionaires-vs-eitc",
    ],
    "Departments/USDA.md": [
        "usaspending-usda-budget", "food-insecurity-snap-trend", "agribusiness-four-firm-share",
    ],
    "Departments/VA.md": [
        "usaspending-va-budget", "veteran-va-vs-private-satisfaction", "veteran-homelessness-drop",
    ],
    "Departments/White_House_EOP.md": [
        "fedreg-executive-orders-by-year", "usaspending-agency-outlays-compare", "federal-discretionary-mix",
    ],
    "Departments/index.md": [
        "usaspending-agency-outlays-compare", "usaspending-civilian-agencies-shift", "federal-discretionary-mix",
    ],
}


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
    # 1. Collect actual thematic chart-bearing docs on disk
    actual_docs: set[str] = set()
    for p in sorted(DOCS.rglob("*.md")):
        rel = p.relative_to(DOCS).as_posix()
        if rel.startswith(("5. Foreign Policy/By Country 4/", "6. Endorsements/State By State/")):
            continue
        if "<UppChart " in p.read_text(encoding="utf-8", errors="replace"):
            actual_docs.add(rel)

    mapped_docs = set(EXACT_THEMATIC_CHARTS.keys())
    missing = sorted(actual_docs - mapped_docs)
    extra = sorted(mapped_docs - actual_docs)
    if missing or extra:
        print("COVERAGE MISMATCH!")
        if missing:
            print("  MISSING:", missing)
        if extra:
            print("  EXTRA:", extra)
        return 1

    # 2. Validate every chart ID exists and no duplicates on same page
    bad_ids = []
    dups = []
    for rel, cids in EXACT_THEMATIC_CHARTS.items():
        if len(cids) != len(set(cids)):
            dups.append((rel, cids))
        for cid in cids:
            if cid not in CHART_TYPES:
                bad_ids.append((rel, cid))
    if bad_ids or dups:
        print("VALIDATION ERROR!")
        print("  BAD IDS:", bad_ids)
        print("  DUPS:", dups)
        return 1

    # 3. Rewrite every thematic page cleanly
    updated = 0
    total_place = 0
    same_type_pages = []
    for rel in sorted(EXACT_THEMATIC_CHARTS):
        cids = EXACT_THEMATIC_CHARTS[rel]
        total_place += len(cids)
        if len({CHART_TYPES[c] for c in cids}) < 2:
            same_type_pages.append((rel, cids))
        p = DOCS / rel
        raw = p.read_text(encoding="utf-8", errors="replace")
        new_raw = place_charts_cleanly(raw, cids)
        if new_raw != raw:
            p.write_text(new_raw, encoding="utf-8")
            updated += 1

    print(f"EXACT COVERAGE VERIFIED: {len(actual_docs)}/{len(actual_docs)} thematic pages")
    print(f"Updated docs: {updated} | Total thematic placements: {total_place}")
    print(f"Single-chart-type pages: {len(same_type_pages)}")
    for rel, cids in same_type_pages:
        print(f"  SAME-TYPE: {rel} -> {[(c, CHART_TYPES[c]) for c in cids]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
