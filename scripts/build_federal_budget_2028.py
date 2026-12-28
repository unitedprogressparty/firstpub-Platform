#!/usr/bin/env python3
"""
Builds static/data/federal-budget-2028-proposal.json — an honest, CBO-anchored
FY 2028 Status-Quo Baseline vs. FY 2028 United Progress Party Proposed Federal Budget
(plus FY 2032 Full Steady-State Run-Rate), reconciled directly against exact FY 2026
U.S. Treasury MTS actuals from static/data/federal-budget-20yr.json.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST_PATH = ROOT / "static" / "data" / "federal-budget-20yr.json"
OUT_PATH = ROOT / "static" / "data" / "federal-budget-2028-proposal.json"


def index_nodes(roots):
    m = {}
    def walk(nodes):
        for n in nodes:
            m[n["id"]] = n
            if "children" in n:
                walk(n["children"])
    walk(roots)
    return m


def main():
    hist = json.loads(HIST_PATH.read_text(encoding="utf-8"))
    nodes = index_nodes(hist["views"]["byFunction"]["roots"])

    def fy26(node_id):
        return round(nodes[node_id]["values"][-1], 1)

    gdp26 = 32642.4
    gdp28 = 35877.1  # IMF WEO USA Nominal GDP projection for 2028 ($B)
    gdp32 = 42500.0  # Nominal GDP (~4.3%/yr nominal growth 2028-2032)

    # =========================================================================
    # SPENDING CATEGORIES: FY26 Actual -> FY28 Status-Quo Baseline -> UPP Policy Deltas -> FY28 Proposed
    # =========================================================================
    spending_specs = [
        {
            "id": "prop-ss",
            "label": "Social Security",
            "color": "#1d6576",
            "fy26": fy26("fn-650"),
            "fy28Baseline": 1875.0,
            "baselineDriver": "Aging boomer retirement rolls + statutory COLA (~6.0%/yr per CBO 2026–2036 Outlook)",
            "fy32Proposed": 2360.0,
            "items": [
                {
                    "id": "ss-protect",
                    "label": "Protect 100% of Scheduled Benefits (Zero Cuts; Solvency Funded via Payroll Cap Repeal)",
                    "delta": 0.0,
                    "note": "No benefit cuts or retirement-age hikes; lifting the payroll tax cap on high earners secures the trust fund.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Financial/Social%20Security",
                },
            ],
        },
        {
            "id": "prop-health",
            "label": "Medicare & Health",
            "color": "#2b7a78",
            "fy26": fy26("fn-health"),
            "fy28Baseline": 2355.0,
            "baselineDriver": "Medicare enrollment + medical inflation (~7.0%/yr) & Medicaid/ACA baseline growth (~5.0%/yr)",
            "fy32Proposed": 2980.0,
            "items": [
                {
                    "id": "hlth-fnh",
                    "label": "Free National Healthcare (Year-1 Federal Hospitals, Public Clinics, Free Dental & 988 Mental Health)",
                    "delta": 220.0,
                    "note": "Builds and staffs totally free federal clinics and hospitals alongside existing private/public insurance plus universal dental and 988 clinical crisis response.",
                    "policyUrl": "/docs/Domestic%20Agenda/Healthcare/Universal%20Access/Free%20National%20Healthcare",
                },
                {
                    "id": "hlth-nih",
                    "label": "Expand NIH Biomedical Research, CDC Pandemic Readiness & Public Drug R&D",
                    "delta": 30.0,
                    "note": "Rebuilds public science capacity and funds open-patent medicines.",
                    "policyUrl": "/docs/Domestic%20Agenda/Healthcare/Disease",
                },
                {
                    "id": "hlth-drugs",
                    "label": "Universal Drug Price Negotiation & End Medicare Advantage Overbilling",
                    "delta": -50.0,
                    "note": "Cuts monopoly Part D/Medicaid drug prices and eliminates documented Medicare Advantage upcoding.",
                    "policyUrl": "/docs/Domestic%20Agenda/Healthcare/Universal%20Access/Public%20Option",
                },
            ],
        },
        {
            "id": "prop-interest",
            "label": "Net Interest on National Debt",
            "color": "#b84a39",
            "fy26": fy26("fn-900"),
            "fy28Baseline": 1200.0,
            "baselineDriver": "Maturing low-yield bonds rolling onto higher Treasury rates + ~$2T/yr status-quo deficits",
            "fy32Proposed": 1060.0,
            "items": [
                {
                    "id": "int-save",
                    "label": "Lower Debt-Service Costs from $1.41T Smaller FY 2028 Deficit",
                    "delta": -50.0,
                    "note": "Slashing FY 2028 borrowing by $1.41T trims first-year Treasury interest immediately and compounds into $250B+/yr in debt-service savings by FY 2032.",
                },
            ],
        },
        {
            "id": "prop-defense",
            "label": "National Defense ($300B Peacetime Cap)",
            "color": "#345995",
            "fy26": fy26("fn-050"),
            "fy28Baseline": 1055.0,
            "baselineDriver": "Status-quo ~4.5%/yr baseline Pentagon procurement, operations & nuclear modernization growth",
            "fy32Proposed": 300.0,
            "items": [
                {
                    "id": "def-bloat",
                    "label": "Close Overseas Sprawl, Shrink Standing Force & Constitutional Downsizing After Unlawful Abuses",
                    "delta": -480.0,
                    "note": "Pulls back imperial bases that manufacture resentment, honors troops by refusing needless corporate wars that send them home broken, and keeps two-ocean homeland defense plus rapid wartime mobilization capacity.",
                    "policyUrl": "/docs/Foreign%20Policy/Defense,%20Peace%20and%20Security/Honor%20the%20Military",
                },
                {
                    "id": "def-nationalize",
                    "label": "Nationalize Major Defense Contractor(s) Into a Public Federal Arsenal & End Cost-Plus Gouging",
                    "delta": -210.0,
                    "note": "Eliminates prime-contractor markups, stock buybacks, lobbying, and legacy boondoggles while maintaining an open-book warm industrial mobilization base.",
                    "policyUrl": "/docs/Preface%20End%20facism/oligarchy/Worst%2050%20Corporations%20and%20Monopolies/Defense,%20Aerospace,%20Rail%20and%20Industrial%20Profiteers",
                },
                {
                    "id": "def-nnsa",
                    "label": "Minimal Strategic Nuclear Reserve & Trim NNSA Weapons Stockpile Bloat",
                    "delta": -90.0,
                    "note": "Replaces bloated Cold War modernization programs with a lean, ultra-safe minimal strategic deterrent inside the $300B ceiling.",
                    "policyUrl": "/docs/Foreign%20Policy/Defense,%20Peace%20and%20Security/Nuclear%20Proliferation",
                },
                {
                    "id": "def-pay",
                    "label": "Raise Enlisted Pay, Upgrade Barracks & Expand Army Corps Domestic Public Works",
                    "delta": 25.0,
                    "note": "Pays a smaller, high-skill volunteer force generously while deploying military engineering for domestic flood defense and infrastructure.",
                    "policyUrl": "/docs/Foreign%20Policy/Defense,%20Peace%20and%20Security/Honor%20the%20Military",
                },
            ],
        },
        {
            "id": "prop-incsec",
            "label": "Income Security, UBI & Public Housing",
            "color": "#d9822b",
            "fy26": fy26("fn-600"),
            "fy28Baseline": 736.0,
            "baselineDriver": "Inflation/COLA on federal retirement, SNAP, SSI, UI, refundable EITC/CTC & HUD rental vouchers (~3%/yr)",
            "fy32Proposed": 1655.0,
            "items": [
                {
                    "id": "inc-zero-assist",
                    "label": "Eliminate ALL Government Housing Assistance (Zero Section 8 Vouchers & Rent Subsidies)",
                    "delta": -68.0,
                    "note": "Absolutely zero public money goes to housing assistance, vouchers, rental checks, or private-landlord subsidies of any kind whatsoever.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Housing%20Affordability/Expand%20Public%20Housing",
                },
                {
                    "id": "inc-retire-eitc",
                    "label": "Retire EITC & Refundable Child Tax Credit (Replaced by Universal Direct UBI)",
                    "delta": -100.0,
                    "note": "Eliminates means-tested IRS tax-credit cliffs and working-class EITC audits completely; replaced cleanly by universal unconditional cash & public goods.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
                {
                    "id": "inc-pub-housing",
                    "label": "Build 100% Publicly Owned Housing & Permanent Supportive Housing (Year-1 Ramp)",
                    "delta": 110.0,
                    "note": "Direct union-built federal construction of permanently affordable, 100% publicly owned mixed-income housing competing alongside private rentals.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Housing%20Affordability/Expand%20Public%20Housing",
                },
                {
                    "id": "inc-ubi",
                    "label": "Universal Basic Income & Climate Dividend — Year-1 Launch ($1,500/Adult, $750/Child)",
                    "delta": 435.0,
                    "note": "Unconditional monthly direct cash floor paid to ~260M adults and ~70M children via IRS/SSA rails; scales higher through FY 2032 as wealth & broader workforce revenues mature.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Establish%20Ubi",
                },
                {
                    "id": "inc-nutr-leave",
                    "label": "Paid Family Leave Reserve & Strengthened Child Nutrition Safety Net",
                    "delta": 40.0,
                    "note": "Funds universal paid family/medical leave administration and expanded nutrition security.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Employment/Worker%20Protections/PTO,%20Safety",
                },
            ],
        },
        {
            "id": "prop-va",
            "label": "Veterans Benefits & Services",
            "color": "#5c6bc0",
            "fy26": fy26("fn-700"),
            "fy28Baseline": 490.0,
            "baselineDriver": "Ongoing PACT Act toxic-exposure disability enrollment & VA medical utilization (~8.5%/yr)",
            "fy32Proposed": 585.0,
            "items": [
                {
                    "id": "va-expand",
                    "label": "Full VA Clinical Staffing, Mental Health Care & Seamless Access to Free National Clinics",
                    "delta": 20.0,
                    "note": "Protects and upgrades the VA while giving veterans unrestricted access to every new federal hospital and clinic.",
                    "policyUrl": "/docs/Foreign%20Policy/Defense,%20Peace%20and%20Security/Honor%20the%20Military",
                },
            ],
        },
        {
            "id": "prop-ed",
            "label": "Education, Training & Social Services",
            "color": "#4c86a8",
            "fy26": fy26("fn-500"),
            "fy28Baseline": 118.0,
            "baselineDriver": "Normalized federal student aid & baseline K–12 Title I / IDEA appropriations",
            "fy32Proposed": 345.0,
            "items": [
                {
                    "id": "ed-college",
                    "label": "Tuition-Free Public Colleges, Universities & Trade Schools",
                    "delta": 85.0,
                    "note": "Covers full public 2-year, 4-year, and accredited vocational tuition nationwide.",
                    "policyUrl": "/docs/Domestic%20Agenda/Social/Improve%20Education/Tuition%20Free%20College",
                },
                {
                    "id": "ed-k12",
                    "label": "Universal K–12 Public Funding, Teacher Pay & Free School Meals (Zero Vouchers)",
                    "delta": 65.0,
                    "note": "Raises teacher salaries, shrinks class sizes, funds universal school breakfast/lunch; $0 to private, religious, or homeschool vouchers.",
                    "policyUrl": "/docs/Domestic%20Agenda/Social/Improve%20Education/Universal%20School",
                },
                {
                    "id": "ed-debt",
                    "label": "Federal Student Debt Cancellation (Annual Forgone-Repayment Cash-Flow Cost)",
                    "delta": 50.0,
                    "note": "Cancels all $1.7T in outstanding federal student loan balances; reflects annual cash-flow impact of foregone borrower repayments rather than new spending.",
                    "policyUrl": "/docs/Domestic%20Agenda/Social/Improve%20Education/Student%20Debt%20Cancellation",
                },
            ],
        },
        {
            "id": "prop-infra",
            "label": "Infrastructure, Science, Energy & Environment",
            "color": "#388e3c",
            "fy26": fy26("fn-infra"),
            "fy28Baseline": 400.0,
            "baselineDriver": "Highway, FAA, FEMA disaster relief, EPA, NASA & DOE baseline inflation (~3.1%/yr)",
            "fy32Proposed": 615.0,
            "items": [
                {
                    "id": "inf-nuclear-grid",
                    "label": "Modern Nuclear Reactors (SMRs/Gen-IV), National HVDC Supergrid & Clean Storage",
                    "delta": 55.0,
                    "note": "Direct public capital for abundant carbon-free baseload nuclear and underground high-voltage grid transmission.",
                    "policyUrl": "/docs/Domestic%20Agenda/Environmental/Nuclear%20Energy",
                },
                {
                    "id": "inf-rail-transit",
                    "label": "Rail Land Reclamation, Existing Rail Upgrades & Fare-Free Local Public Transit",
                    "delta": 50.0,
                    "note": "Reclaims freight corridors over time, modernizes existing rail, and funds fare-free municipal transit—zero greenfield bullet-train boondoggles.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Infrastructure/Transportation",
                },
                {
                    "id": "inf-science-fiber",
                    "label": "NASA, NSF, EPA Clean Water/Air Enforcement & Municipal Public Fiber Broadband",
                    "delta": 30.0,
                    "note": "Rebuilds patient public science, PFAS/lead water cleanup, and open municipal broadband.",
                    "policyUrl": "/docs/Domestic%20Agenda/Technology/Encourage%20Innovation",
                },
                {
                    "id": "inf-climate-ag",
                    "label": "30×30 Biodiversity, Pre-Disaster Mitigation & Regenerative Agriculture Transition",
                    "delta": 20.0,
                    "note": "Replaces agribusiness monoculture giveaways with topsoil, flood defense, and conservation investments.",
                    "policyUrl": "/docs/Domestic%20Agenda/Environmental/Biodiversity",
                },
            ],
        },
        {
            "id": "prop-just",
            "label": "Justice, Homeland, Foreign Affairs & Offsets",
            "color": "#6d597a",
            "fy26": fy26("fn-just"),
            "fy28Baseline": 66.0,
            "baselineDriver": "Expanded FY25–26 ICE/CBP detention surge, federal prisons & courts net of offsetting receipts",
            "fy32Proposed": 35.0,
            "items": [
                {
                    "id": "jus-decarc-ice",
                    "label": "End Mass Incarceration, Private Detention & Roll Back Militarized ICE/Police Surge",
                    "delta": -35.0,
                    "note": "Eliminates private prisons/detention contracts, ends drug-war warehousing, and ends militarized domestic policing transfers.",
                    "policyUrl": "/docs/Domestic%20Agenda/Social/Criminal%20Justice%20Reform/End%20Mass%20Incarceration",
                },
                {
                    "id": "jus-corp-subs",
                    "label": "Repeal Fossil Fuel, Corporate & Private-Stadium Outlay Subsidies",
                    "delta": -15.0,
                    "note": "Ends taxpayer giveaways to extractive corporations and billionaire stadium owners.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Infrastructure/No%20public%20money%20for%20public%20stadiums",
                },
                {
                    "id": "jus-oversight",
                    "label": "High-Wealth IRS Enforcement, GAO/IG Watchdogs, Expanded Courts & Clean Diplomacy",
                    "delta": 20.0,
                    "note": "Funds high-return IRS billionaire audit divisions, permanent watchdog independence, expanded federal judiciary, and democratic diplomacy.",
                    "policyUrl": "/docs/Domestic%20Agenda/Political%20Reform/Judicial",
                },
                {
                    "id": "jus-trump-restore",
                    "label": "Temporary Civic & Institutional Restoration Fund (FY 2028–2030; Sunsets to $0 by FY 2032)",
                    "delta": 45.0,
                    "note": "Rehires purged scientists/IGs & pays Schedule F/DOGE backpay ($8B), rebuilds USAID/EPA/NOAA/CFPB/IRS/Parks ($14B), restarts terminated research/clean grants ($12B), fixes DOGE IT/security breaches ($6B), and funds civil-rights/detention remedies ($5B).",
                    "policyUrl": "/docs/Preface%20End%20facism/Civic%20Restoration",
                },
            ],
        },
    ]

    # =========================================================================
    # REVENUE STREAMS: FY26 Actual -> FY28 Status-Quo Baseline -> UPP Tax Reforms -> FY28 Proposed
    # =========================================================================
    revenue_specs = [
        {
            "id": "revp-indiv",
            "label": "Individual Income, Capital Gains & Dividends Taxes",
            "color": "#1d6576",
            "fy26": fy26("rev-indiv"),
            "fy28Baseline": 3190.0,
            "baselineDriver": "Nominal wage & capital-income growth (~5.9%/yr) under current post-TCJA tax law",
            "fy32Proposed": 4780.0,
            "items": [
                {
                    "id": "tax-brackets",
                    "label": "Smooth-Curve Progressive Income Tax & Base Broadening (Zero Deductions/Credits; up to 70%)",
                    "delta": 295.0,
                    "note": "Expands the tax base in both directions (zero standard/itemized deductions, tiny bottom rate rising smoothly to 70%); removing work barriers grows future taxpayers & wages by FY 2032.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
                {
                    "id": "tax-capgains",
                    "label": "Tax Capital Gains & Dividends on the Same Smooth Curve + Repeal Stepped-Up Basis",
                    "delta": 215.0,
                    "note": "Ends preferential investor rates, taxes buy-borrow-die loans above $10M, and closes carried interest & §199A above $400k.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Financial/Closing%20Corporate%20and%20Billionaire%20Tax%20Loopholes",
                },
                {
                    "id": "tax-irs-indiv",
                    "label": "Dedicated High-Wealth IRS Audit & Partnership Enforcement Recovery",
                    "delta": 80.0,
                    "note": "Recovers taxes already legally owed by top-1% filers, opaque pass-throughs, and offshore accounts.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
            ],
        },
        {
            "id": "revp-payroll",
            "label": "Social Insurance & Payroll Taxes",
            "color": "#2b7a78",
            "fy26": fy26("rev-payroll"),
            "fy28Baseline": 1985.0,
            "baselineDriver": "Payroll wage base growth (~4.7%/yr) under current capped FICA ceiling",
            "fy32Proposed": 2740.0,
            "items": [
                {
                    "id": "tax-fica-cap",
                    "label": "Eliminate the Social Security Payroll Tax Cap & Close Pass-Through FICA Loopholes",
                    "delta": 265.0,
                    "note": "Applies payroll contributions evenly across high earned and active pass-through incomes, locking in long-term Social Security solvency.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
            ],
        },
        {
            "id": "revp-corp",
            "label": "Corporate Income Taxes",
            "color": "#345995",
            "fy26": fy26("rev-corp"),
            "fy28Baseline": 425.0,
            "baselineDriver": "Baseline corporate receipts following FY25–26 effective-rate drop",
            "fy32Proposed": 815.0,
            "items": [
                {
                    "id": "tax-corp-loop",
                    "label": "22% Corporate Rate + Hard Book-Income Minimum & Close 7 Multinational Loopholes",
                    "delta": 240.0,
                    "note": "Formulary apportionment killing Irish/Cayman IP shells, country-by-country minimum tax, GAAP cap on executive stock-option deductions, and economic depreciation.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Financial/Closing%20Corporate%20and%20Billionaire%20Tax%20Loopholes",
                },
            ],
        },
        {
            "id": "revp-wealth",
            "label": "Progressive Net-Worth Wealth Tax (New)",
            "color": "#5c6bc0",
            "fy26": 0.0,
            "fy28Baseline": 0.0,
            "baselineDriver": "No federal wealth tax under status-quo law",
            "fy32Proposed": 445.0,
            "items": [
                {
                    "id": "tax-wealth-yr1",
                    "label": "0.5%–2.0% Net-Worth Tax Above $1M ($2M Primary Home Exempt; Year-1 Phase-In)",
                    "delta": 280.0,
                    "note": "Conservative Year-1 collection (scales to ~$445B/yr by FY 2032 once full global valuation registry & audits mature); protects primary homes up to $2M and small businesses.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
            ],
        },
        {
            "id": "revp-carbon",
            "label": "Carbon Tax ($50/Ton Launch) (New)",
            "color": "#388e3c",
            "fy26": 0.0,
            "fy28Baseline": 0.0,
            "baselineDriver": "No federal carbon price under status-quo law",
            "fy32Proposed": 310.0,
            "items": [
                {
                    "id": "tax-carbon-50",
                    "label": "$50/Metric Ton CO₂ Extraction & Industrial Emissions Fee (Escalating Toward $250/Ton)",
                    "delta": 195.0,
                    "note": "Scored net of ~13% immediate emissions response and industrial transition credits; funds the household Climate Dividend directly.",
                    "policyUrl": "/docs/Domestic%20Agenda/Environmental/Carbon%20Tax",
                },
            ],
        },
        {
            "id": "revp-lvt",
            "label": "Low Federal Land Value Tax (New)",
            "color": "#8f6593",
            "fy26": 0.0,
            "fy28Baseline": 0.0,
            "baselineDriver": "No federal land-value tax under status-quo law",
            "fy32Proposed": 175.0,
            "items": [
                {
                    "id": "tax-lvt-spec",
                    "label": "Modest 0.5% Unimproved Land Value Tax on Speculative & Non-Homestead Holdings",
                    "delta": 115.0,
                    "note": "Taxes raw land appreciation rather than buildings or improvements, penalizing vacant-lot hoarding with zero drag on homebuilding.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Housing%20Affordability/Eliminate%20Subsidies%20For%20Landowners",
                },
            ],
        },
        {
            "id": "revp-estate",
            "label": "Estate & Gift Taxes",
            "color": "#7b6d8d",
            "fy26": fy26("rev-estate"),
            "fy28Baseline": 44.0,
            "baselineDriver": "Minimal collection under high current exemption thresholds",
            "fy32Proposed": 125.0,
            "items": [
                {
                    "id": "tax-estate-prog",
                    "label": "Progressive 5%–45% Inheritance Tax + Close Dynasty Trusts, GRATs & Valuation Discounts",
                    "delta": 45.0,
                    "note": "Spousal & genuine charitable exemptions preserved; shuts down dynastic trust shelters.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
            ],
        },
        {
            "id": "revp-customs",
            "label": "Customs Duties & Tariffs",
            "color": "#b84a39",
            "fy26": fy26("rev-customs"),
            "fy28Baseline": 160.0,
            "baselineDriver": "Elevated baseline under sweeping 2025–2026 tariffs (modestly declining as supply chains reroute)",
            "fy32Proposed": 55.0,
            "items": [
                {
                    "id": "tax-tariff-cut",
                    "label": "Repeal Reckless Broad-Based Consumer Tariffs (Keep Narrow Strategic & Carbon-Border Duties)",
                    "delta": -110.0,
                    "note": "Ends regressive import taxes on everyday household essentials and manufacturing inputs.",
                    "policyUrl": "/docs/Foreign%20Policy/International%20Economic%20Policy/Trade%20Agreements",
                },
            ],
        },
        {
            "id": "revp-excise",
            "label": "Excise Taxes (Zero VAT)",
            "color": "#d9822b",
            "fy26": fy26("rev-excise"),
            "fy28Baseline": 114.0,
            "baselineDriver": "Fuel, aviation, alcohol & tobacco excise levies",
            "fy32Proposed": 60.0,
            "items": [
                {
                    "id": "tax-excise-cut",
                    "label": "Repeal Regressive Federal Fuel & Everyday Excise Levies ($0 VAT Guaranteed)",
                    "delta": -45.0,
                    "note": "Zero Value-Added Tax or national sales tax; shifts highway/transit funding off regressive gas taxes onto progressive revenue.",
                    "policyUrl": "/docs/Domestic%20Agenda/Economic/Income%20Inequality/Progressive%20Tax%20Code",
                },
            ],
        },
        {
            "id": "revp-misc",
            "label": "Fed Remittances, Fees & Watchdog Recoveries",
            "color": "#546e7a",
            "fy26": fy26("rev-misc"),
            "fy28Baseline": 62.0,
            "baselineDriver": "Gradual normalization of Federal Reserve remittances & statutory fees",
            "fy32Proposed": 95.0,
            "items": [
                {
                    "id": "tax-watchdog-rec",
                    "label": "GAO/IG Fraud Recoveries & Wealth-Scaled Corporate Regulatory Penalties",
                    "delta": 15.0,
                    "note": "Fines scaled to corporate/billionaire net worth plus aggressive recovery of contractor fraud.",
                },
                {
                    "id": "tax-trump-clawback",
                    "label": "Clawback of Dropped Trump-Era Corporate Penalties & Contract Fraud Recoupment",
                    "delta": 20.0,
                    "note": "Recovers $18.5B+ in unlawfully dropped SEC, CFPB, EPA, and DOJ corporate assessments plus corrupt sole-source contract overcharges to help offset institutional restoration.",
                    "policyUrl": "/docs/Preface%20End%20facism/keep%20track/transition_blueprints/agency_rulemaking_and_judicial_reversal_manual",
                },
            ],
        },
    ]

    # Compute exact totals and verify mathematical consistency
    def finalize(specs, kind):
        rows = []
        tot26 = 0.0
        tot28b = 0.0
        totDelta = 0.0
        tot28p = 0.0
        tot32p = 0.0
        for s in specs:
            delta = round(sum(it["delta"] for it in s["items"]), 1)
            prop28 = round(s["fy28Baseline"] + delta, 1)
            row = {
                "id": s["id"],
                "label": s["label"],
                "kind": kind,
                "color": s["color"],
                "fy26": round(s["fy26"], 1),
                "fy28Baseline": round(s["fy28Baseline"], 1),
                "delta": delta,
                "fy28Proposed": prop28,
                "fy32Proposed": round(s["fy32Proposed"], 1),
                "baselineDriver": s["baselineDriver"],
                "items": s["items"],
            }
            rows.append(row)
            tot26 += row["fy26"]
            tot28b += row["fy28Baseline"]
            totDelta += delta
            tot28p += prop28
            tot32p += row["fy32Proposed"]
        return rows, {
            "fy26": round(tot26, 1),
            "fy28Baseline": round(tot28b, 1),
            "delta": round(totDelta, 1),
            "fy28Proposed": round(tot28p, 1),
            "fy32Proposed": round(tot32p, 1),
        }

    spend_rows, spend_tot = finalize(spending_specs, "outlay")
    rev_rows, rev_tot = finalize(revenue_specs, "revenue")

    # Verify FY26 sums match exact Treasury MTS totals in federal-budget-20yr.json
    hist_o26 = round(hist["totalOutlays"][-1], 1)
    hist_r26 = round(hist["totalRevenues"][-1], 1)
    assert abs(spend_tot["fy26"] - hist_o26) < 0.6, f"FY26 outlays mismatch: {spend_tot['fy26']} vs {hist_o26}"
    assert abs(rev_tot["fy26"] - hist_r26) < 0.6, f"FY26 revenues mismatch: {rev_tot['fy26']} vs {hist_r26}"

    balance = {
        "fy26": round(rev_tot["fy26"] - spend_tot["fy26"], 1),
        "fy28Baseline": round(rev_tot["fy28Baseline"] - spend_tot["fy28Baseline"], 1),
        "delta": round(rev_tot["delta"] - spend_tot["delta"], 1),
        "fy28Proposed": round(rev_tot["fy28Proposed"] - spend_tot["fy28Proposed"], 1),
        "fy32Proposed": round(rev_tot["fy32Proposed"] - spend_tot["fy32Proposed"], 1),
    }

    # Waterfall bridge steps: FY28 Baseline Deficit -> FY28 UPP Proposed Deficit
    waterfall = [
        {"id": "wf-base", "label": "FY 2028 Status-Quo Baseline Deficit", "shortLines": ["FY28 Base", "Deficit"], "value": balance["fy28Baseline"], "type": "total"},
        {"id": "wf-indiv", "label": "Top Income, Cap Gains & IRS Audits", "shortLines": ["Income &", "Cap Gains"], "value": 590.0, "type": "pos"},
        {"id": "wf-wealth", "label": "Progressive Wealth Tax & Land Value Tax", "shortLines": ["Wealth &", "Land Tax"], "value": 395.0, "type": "pos"},
        {"id": "wf-corp-pay", "label": "Payroll Cap, Corp Loopholes, Estate, Carbon & Penalty Clawbacks (net of Tariffs)", "shortLines": ["Payroll, Corp", "& Clawbacks"], "value": 625.0, "type": "pos"},
        {"id": "wf-defense", "label": "$300B National Defense Cap & Nationalized Public Arsenal (net of Enlisted Pay)", "shortLines": ["$300B Def.", "Cap & Arsenal"], "value": 755.0, "type": "pos"},
        {"id": "wf-cuts", "label": "Zero Housing Assist, Retire EITC/CTC, Drug Negotiation, Interest & Decarceration", "shortLines": ["Retire Credits", "& Waste Cuts"], "value": 318.0, "type": "pos"},
        {"id": "wf-ubi-house", "label": "UBI/Climate Dividend, 100% Public Housing & Paid Leave", "shortLines": ["UBI & Pub.", "Housing"], "value": -585.0, "type": "neg"},
        {"id": "wf-hlth-ed", "label": "Free National Healthcare/Dental, Free College, K–12 & VA Staffing", "shortLines": ["Healthcare", "& Ed"], "value": -470.0, "type": "neg"},
        {"id": "wf-infra-va", "label": "Nuclear/Grid, Rail/Transit, Science, Watchdogs & Trump-Damage Restoration", "shortLines": ["Grid, Rail &", "Restoration"], "value": -220.0, "type": "neg"},
        {"id": "wf-prop", "label": "FY 2028 UPP Proposed Deficit", "shortLines": ["FY28 UPP", "Deficit"], "value": balance["fy28Proposed"], "type": "total"},
    ]

    # Verify waterfall bridge closes to the EXACT dollar!
    wf_check = waterfall[0]["value"] + sum(s["value"] for s in waterfall[1:-1])
    assert abs(wf_check - balance["fy28Proposed"]) < 0.2, f"Waterfall mismatch: {wf_check} vs {balance['fy28Proposed']}"

    payload = {
        "id": "federal-budget-2028-proposal",
        "kicker": "United Progress Party · Proposed FY 2028 Federal Budget",
        "title": "FY 2028 Status-Quo Baseline vs. UPP Proposed Budget",
        "subtitle": "Built from FY 2026 Treasury actuals and CBO demographic/interest cost projections, then scored line-by-line across every UPP tax, spending, and public-option reform.",
        "gdp": {"fy26": gdp26, "fy28": gdp28, "fy32": gdp32},
        "spending": spend_rows,
        "revenues": rev_rows,
        "totals": {
            "spending": spend_tot,
            "revenues": rev_tot,
            "balance": balance,
        },
        "waterfall": waterfall,
        "source": "Baseline anchored to U.S. Treasury FY 2026 MTS Actuals, CBO Budget & Economic Outlook (2026–2036), and IMF WEO Nominal GDP ($35.88T FY 2028); Policy Deltas scored from stated UPP Platform",
        "sourceUrl": "https://www.cbo.gov/data/budget-economic-data",
        "updated": "2026-12",
    }

    OUT_PATH.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")
    print(f"  FY26 Actual:   Outlays=${spend_tot['fy26']:.1f}B | Rev=${rev_tot['fy26']:.1f}B | Bal=${balance['fy26']:.1f}B ({balance['fy26']/gdp26*100:.1f}% GDP)")
    print(f"  FY28 Baseline: Outlays=${spend_tot['fy28Baseline']:.1f}B | Rev=${rev_tot['fy28Baseline']:.1f}B | Bal=${balance['fy28Baseline']:.1f}B ({balance['fy28Baseline']/gdp28*100:.1f}% GDP)")
    print(f"  FY28 Proposed: Outlays=${spend_tot['fy28Proposed']:.1f}B | Rev=${rev_tot['fy28Proposed']:.1f}B | Bal=${balance['fy28Proposed']:.1f}B ({balance['fy28Proposed']/gdp28*100:.1f}% GDP) [Deficit cut: +${balance['delta']:.1f}B]")
    print(f"  FY32 Steady:   Outlays=${spend_tot['fy32Proposed']:.1f}B | Rev=${rev_tot['fy32Proposed']:.1f}B | Bal=${balance['fy32Proposed']:.1f}B ({balance['fy32Proposed']/gdp32*100:.1f}% GDP)")
    print(f"  Waterfall closes exactly: {wf_check:.1f} == {balance['fy28Proposed']:.1f}")


if __name__ == "__main__":
    main()
