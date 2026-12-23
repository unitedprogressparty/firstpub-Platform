#!/usr/bin/env python3
"""Idempotently wire UPP editorial <UppChart id="..." /> embeds and properly
spaced MDX imports into ALL remaining target pages:
  - <root> (100%)
  - 4. Domestic Agenda/ (100%)
  - 5. Foreign Policy/ thematic + By Country 4/ (100%)
  - 1. Preface End facism/ core essays & Oligarchy (100%; excludes keep track & Executive Orders)
  - 3. Vision For Progress/ (100%)
  - 7. The Wonders We Have Made/ (100%)
  - Agencies/, Departments/, Branches/ (100%)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHARTS = ROOT / "static" / "data" / "charts"
IMPORT_LINE = "import UppChart from '@site/src/components/Charts/UppChart';"
W = "4. Women\u2019s Rights"

# Explicit per-page thematic chart assignments
EXPLICIT: Dict[str, List[str]] = {
    # Root (remaining 2)
    "12. SEE Comparison To Other Parties.md": ["tax-revenue-gdp-peers"],
    "13. Existential threats to us quality of life and global hegemony.md": ["natural-disasters-trend", "global-temperature-anomaly"],

    # 3. Vision For Progress (6)
    "3. Vision For Progress/index.md": ["global-life-expectancy-rise"],
    "3. Vision For Progress/1. Economic.md": ["productivity-vs-pay"],
    "3. Vision For Progress/2. Social.md": ["global-child-mortality-collapse"],
    "3. Vision For Progress/3. Environmental.md": ["clean-energy-cost-drop"],
    "3. Vision For Progress/11. Political Philosophy.md": ["liberal-democracy-us-peers"],
    "3. Vision For Progress/Personal notes on political philosophy.md": ["free-expression-peers"],

    # 7. The Wonders We Have Made (6)
    "7. The Wonders We Have Made/index.md": ["global-literacy-rise"],
    "7. The Wonders We Have Made/1. The Wonders Already Here.md": ["global-life-expectancy-rise"],
    "7. The Wonders We Have Made/2. A Normal Week in the Good Life.md": ["working-hours-peers"],
    "7. The Wonders We Have Made/3. Building Public Cathedrals Again.md": ["urbanization-trend"],
    "7. The Wonders We Have Made/4. Art, Play, and Discovery.md": ["space-launches-history"],
    "7. The Wonders We Have Made/5. Why Nothing Rotten Is Permanent.md": ["global-child-mortality-collapse"],

    # 1. Preface End facism core essays (10)
    "1. Preface End facism/index.md": ["liberal-democracy-us-peers"],
    "1. Preface End facism/1. Post mortem analysis.md": ["wealth-share-top-vs-bottom"],
    "1. Preface End facism/2. How to win.md": ["voter-turnout-peers"],
    "1. Preface End facism/4. Top Urgent Priorities Based on Election Sweep.md": ["liberal-democracy-us-peers"],
    "1. Preface End facism/6. Reeducation.md": ["schooling-years-progress"],
    "1. Preface End facism/7. What has defeated fascism.md": ["global-democracy-trend"],
    "1. Preface End facism/8. The issues aren_t the problem.md": ["political-corruption-peers"],
    "1. Preface End facism/9. why is fasicm bad.md": ["free-expression-peers"],
    "1. Preface End facism/10. Peaceful Resistance Guide.md": ["global-democracy-trend"],

    # Oligarchy (remaining 31)
    "1. Preface End facism/oligarchy/index.md": ["wealth-share-top-vs-bottom"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/index.md": ["wealth-share-top-vs-bottom"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/1. Tech and Platform Oligarchs.md": ["ai-private-investment"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/2. Wall Street, Private Equity and Hedge Fund Kings.md": ["wealth-share-top-vs-bottom"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/3. Retail, Inherited and Consumer Dynasties.md": ["inequality-gini-peers"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/4. Fossil Fuel, Media and Real Estate Barons.md": ["co2-by-fuel-global"],
    "1. Preface End facism/oligarchy/1. Billionaires and Dynasties/5. How Billionaire Extraction and Political Capture Work.md": ["productivity-vs-pay"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/index.md": ["productivity-vs-pay"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/1. Big Tech and Surveillance Monopolies.md": ["ai-private-investment"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/2. Healthcare, Pharma and Insurance Profiteers.md": ["drug-medical-inflation"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/3. Fossil Fuel, Chemical and Agribusiness Giants.md": ["co2-by-fuel-global"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/4. Big Finance, Retail, Telecom and Media Monopolies.md": ["broadband-penetration-peers"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/5. Defense, Aerospace, Rail and Industrial Profiteers.md": ["military-spending-global"],
    "1. Preface End facism/oligarchy/2. Worst 50 Corporations and Monopolies/6. Sector Cartels and Four-Firm Chokeholds.md": ["auto-insurance-surge"],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/index.md": ["wealth-share-top-vs-bottom"],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/1. Corporate Landlords and Housing Extraction.md": ["housing-vs-wages"],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/2. Healthcare, Hospital and Nursing Home Stripping.md": ["healthcare-spend-vs-life"],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/3. Leveraged Buyouts, Retail Looting and Debt Loading.md": ["private-union-decline"],
    "1. Preface End facism/oligarchy/3. Private Equity and Asset Managers/4. The Big Three Index Giants and Common Ownership.md": ["productivity-vs-pay"],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/index.md": ["political-corruption-peers"],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/1. Judicial Capture and Legal Networks.md": ["liberal-democracy-us-peers"],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/2. Ideological Think Tanks and Model-Bill Mills.md": ["tax-revenue-gdp-peers"],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/3. Trade Associations and Corporate Lobbies.md": ["political-corruption-peers"],
    "1. Preface End facism/oligarchy/4. Dark Money, Think Tanks and Lobbying/4. Mega-PACs, Crypto Money and Primary Buying.md": ["voter-turnout-peers"],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/index.md": ["press-freedom-peers"],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/1. Broadcast, Cable and Local News Consolidation.md": ["press-freedom-peers"],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/2. Billionaire-Owned Newspapers and Media Capture.md": ["press-freedom-peers"],
    "1. Preface End facism/oligarchy/5. Media and Algorithm Oligopoly/3. Social Platforms, Algorithmic Outrage and Attention Extraction.md": ["free-expression-peers"],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/1. Police Unions and Accountability Obstruction.md": ["homicide-rate-peers"],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/2. Private Prison and Detention Contractors.md": ["incarceration-rate-peers"],
    "1. Preface End facism/oligarchy/6. Police Unions and Carceral Profiteers/3. Prison Telecom, Commissary and Bail Profiteers.md": ["relative-poverty-peers"],

    # 4. Domestic Agenda (remaining 95)
    "4. Domestic Agenda/index.md": ["family-essentials-inflation"],
    "4. Domestic Agenda/1. Economic/2. Employment/index.md": ["unemployment-rate-peers"],
    "4. Domestic Agenda/1. Economic/2. Employment/2. Job Training.md": ["schooling-years-progress"],
    "4. Domestic Agenda/1. Economic/2. Employment/3. Reduce Protectionism.md": ["tariff-rates-history"],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/index.md": ["real-minimum-wage-erosion"],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/2. Minimum Wage.md": ["real-minimum-wage-erosion"],
    "4. Domestic Agenda/1. Economic/2. Employment/4. Worker Protections/3. Child Protections.md": ["relative-poverty-peers"],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/1. Smart Densification.md": ["urbanization-trend"],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/2. Upzone Resource Land.md": ["housing-vs-wages"],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/3. Federal Ownership Of State Lands.md": ["deforestation-forest-share"],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/4. Eliminate Subsidies For Landowners.md": ["housing-vs-wages"],
    "4. Domestic Agenda/1. Economic/3. Housing Affordability/7. Shall-Issue Permitting.md": ["urbanization-trend"],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/1. Agricultural Subsidies.md": ["food-prices-vs-cpi"],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/2. Encourage Advancements.md": ["rd-spending-peers"],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/3. Sustainable Farming.md": ["deforestation-forest-share"],
    "4. Domestic Agenda/1. Economic/4. Food Insecurity/4. SeeSoil..md": ["biodiversity-living-planet"],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/index.md": ["co2-by-fuel-global"],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/1. Mineral.md": ["electric-car-sales-boom"],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/2. Ocean.md": ["plastic-waste-peers"],
    "4. Domestic Agenda/1. Economic/5. Sustainable Extraction/3. Gas.md": ["co2-by-fuel-global"],
    "4. Domestic Agenda/1. Economic/6. Financial/index.md": ["national-debt-gdp"],
    "4. Domestic Agenda/1. Economic/6. Financial/2. Interest Rates.md": ["us-lending-interest-rates"],
    "4. Domestic Agenda/1. Economic/6. Financial/3. Social Security.md": ["aging-population-peers"],
    "4. Domestic Agenda/1. Economic/6. Financial/5. Federal reserve.md": ["us-lending-interest-rates"],
    "4. Domestic Agenda/1. Economic/6. Financial/6. Consumer Protection and Antitrust.md": ["auto-insurance-surge"],
    "4. Domestic Agenda/1. Economic/6. Financial/8. Private Equity and Corporate Takeovers.md": ["wealth-share-top-vs-bottom"],
    "4. Domestic Agenda/1. Economic/6. Financial/9. Crypto, Banking and Postal Banking.md": ["us-lending-interest-rates"],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/index.md": ["ghg-by-sector-us"],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/1. Transportation.md": ["electric-car-sales-boom"],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/2. No public money for public stadiums.md": ["federal-outlays-breakdown"],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/4. Data Centers and Ratepayer Protection.md": ["ai-private-investment"],
    "4. Domestic Agenda/1. Economic/7. Infrastructure/5. State Capacity and Clean Permitting.md": ["clean-energy-cost-drop"],
    "4. Domestic Agenda/1. Economic/8. Regional, SEE by state.md": ["inequality-gini-peers"],

    "4. Domestic Agenda/2. Social/index.md": ["relative-poverty-peers"],
    "4. Domestic Agenda/2. Social/1. Rights/index.md": ["liberal-democracy-us-peers"],
    "4. Domestic Agenda/2. Social/1. Rights/1. Race, Religion, Ethnicity, Gender, Orientation, Ableness.md": ["inequality-gini-peers"],
    "4. Domestic Agenda/2. Social/1. Rights/3. Lgbtq.md": ["free-expression-peers"],
    f"4. Domestic Agenda/2. Social/1. Rights/{W}/index.md": ["women-parliament-peers"],
    f"4. Domestic Agenda/2. Social/1. Rights/{W}/2. Gender-Based Violence and Abuse.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/1. Rights/5. Disability Rights and Accessibility.md": ["relative-poverty-peers"],
    "4. Domestic Agenda/2. Social/2. Combat Racial Inequality.md": ["inequality-gini-peers"],
    "4. Domestic Agenda/2. Social/3. Immigration Reform.md": ["migrant-share-peers"],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/1. Overhaul Police.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/3. Promote Rehabilitation.md": ["incarceration-rate-peers"],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/4. Sentencing guidelines, Title 18.md": ["incarceration-rate-peers"],
    "4. Domestic Agenda/2. Social/5. Criminal Justice Reform/5. Gun violence in schools.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/6. Improve Education/2. Universal School.md": ["schooling-years-progress"],
    "4. Domestic Agenda/2. Social/6. Improve Education/3. Vouchers.md": ["schooling-years-progress"],
    "4. Domestic Agenda/2. Social/6. Improve Education/4. Homeschool and Vouchers.md": ["global-literacy-rise"],
    "4. Domestic Agenda/2. Social/6. Improve Education/5. Reduce Administrative Bloat.md": ["college-tuition-vs-cpi"],
    "4. Domestic Agenda/2. Social/6. Improve Education/falling performance, prepare for the future.md": ["schooling-years-progress"],
    "4. Domestic Agenda/2. Social/7. Tax Exempt Organizations.md": ["tax-revenue-gdp-peers"],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/index.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/1. Nationwide gun laws.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/8. Gun Violence And Gun Rights/2. Violence, mass sho.md": ["homicide-rate-peers"],
    "4. Domestic Agenda/2. Social/9. Marajuana.md": ["us-overdose-crisis"],
    "4. Domestic Agenda/2. Social/10. Animal Rights.md": ["biodiversity-living-planet"],
    "4. Domestic Agenda/2. Social/11. Corruption/index.md": ["political-corruption-peers"],
    "4. Domestic Agenda/2. Social/11. Corruption/1. In government.md": ["political-corruption-peers"],
    "4. Domestic Agenda/2. Social/11. Corruption/2. In business and education.md": ["political-corruption-peers"],
    "4. Domestic Agenda/2. Social/11. Corruption/legalbribes01.md": ["political-corruption-peers"],
    "4. Domestic Agenda/2. Social/12. Veterans and Military Families.md": ["military-spending-global"],
    "4. Domestic Agenda/2. Social/13. Local Journalism, Public Media, and Libraries.md": ["press-freedom-peers"],
    "4. Domestic Agenda/2. Social/14. National Service and Civic Renewal.md": ["voter-turnout-peers"],

    "4. Domestic Agenda/3. Environmental/4. Waste Management.md": ["plastic-waste-peers"],
    "4. Domestic Agenda/3. Environmental/8. Water Infrastructure and PFAS.md": ["water-withdrawals-peers"],

    "4. Domestic Agenda/4. Political Reform/1. Statehood.md": ["voter-turnout-peers"],
    "4. Domestic Agenda/4. Political Reform/2. Executive.md": ["liberal-democracy-us-peers"],
    "4. Domestic Agenda/4. Political Reform/3. Judicial.md": ["liberal-democracy-us-peers"],
    "4. Domestic Agenda/4. Political Reform/4. Legislative.md": ["women-parliament-peers"],
    "4. Domestic Agenda/4. Political Reform/5. Honor Treaties.md": ["deforestation-forest-share"],
    "4. Domestic Agenda/4. Political Reform/7. Campaign Finance.md": ["political-corruption-peers"],
    "4. Domestic Agenda/4. Political Reform/8. Federal Supremacy and Civil War Prevention Protocol.md": ["liberal-democracy-us-peers"],
    "4. Domestic Agenda/4. Political Reform/9. Civil Service and Anti-Privatization.md": ["political-corruption-peers"],

    "4. Domestic Agenda/5. Technology/2. Misinformation.md": ["free-expression-peers"],
    "4. Domestic Agenda/5. Technology/3. Protect Privacy.md": ["free-expression-peers"],
    "4. Domestic Agenda/5. Technology/4. Ai And Automation.md": ["ai-private-investment"],
    "4. Domestic Agenda/5. Technology/5. Space.md": ["space-launches-history"],
    "4. Domestic Agenda/5. Technology/6. Genetic Engineering.md": ["rd-spending-peers"],
    "4. Domestic Agenda/5. Technology/7. Enforcement.md": ["ai-private-investment"],
    "4. Domestic Agenda/5. Technology/8. Social Media, Youth, and Gambling Addiction.md": ["suicide-rate-trend"],
    "4. Domestic Agenda/5. Technology/9. Domestic Surveillance and Fourth Amendment.md": ["free-expression-peers"],

    "4. Domestic Agenda/6. Healthcare/1. Universal Access/index.md": ["healthcare-spend-vs-life"],
    "4. Domestic Agenda/6. Healthcare/1. Universal Access/3. Dental Care Free To All.md": ["drug-medical-inflation"],
    "4. Domestic Agenda/6. Healthcare/2. Disease.md": ["infant-mortality-peers"],
    "4. Domestic Agenda/6. Healthcare/3. Life Extension.md": ["global-life-expectancy-rise"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/1. See Universal Health Care.md": ["healthcare-spend-vs-life"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/2. See Mental Health Crisis Response.md": ["suicide-rate-trend"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/3. See Treatment In Prisons.md": ["incarceration-rate-peers"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/4. See Universal Basic Income.md": ["relative-poverty-peers"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/6. School-Based Mental Health Services.md": ["suicide-rate-trend"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/7. Long Term Care,.md": ["aging-population-peers"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/8. WOTC.md": ["unemployment-rate-peers"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/9. Mental Health Substance Er.md": ["us-overdose-crisis"],
    "4. Domestic Agenda/6. Healthcare/4. Mental Health/10. Refocus Dea Fda.md": ["drug-medical-inflation"],

    # 5. Foreign Policy thematic (remaining 49)
    "5. Foreign Policy/1. Rebuilding trust with allies and faith in global order.md": ["global-democracy-trend"],
    "5. Foreign Policy/2. Philosophy, Vision.md": ["global-life-expectancy-rise"],
    "5. Foreign Policy/3. Military/1. Honor the military.md": ["military-spending-global"],
    "5. Foreign Policy/3. Military/3. Cyber Warfare.md": ["rd-spending-peers"],
    "5. Foreign Policy/4. Economic/index.md": ["trade-openness-peers"],
    "5. Foreign Policy/4. Economic/1. Foreign Ownership Of US land.md": ["housing-vs-wages"],
    "5. Foreign Policy/4. Economic/2. Trade Agreements.md": ["tariff-rates-history"],
    "5. Foreign Policy/4. Economic/3. Economic Imbalances.md": ["trade-openness-peers"],
    "5. Foreign Policy/4. Economic/4. Investment And Debt/index.md": ["national-debt-gdp"],
    "5. Foreign Policy/4. Economic/4. Investment And Debt/1. Lots of profit to be made competing with china.md": ["rd-spending-peers"],
    "5. Foreign Policy/4. Economic/5. Energy Security.md": ["renewable-energy-peers"],
    "5. Foreign Policy/4. Economic/6. Supply Chains.md": ["trade-openness-peers"],
    "5. Foreign Policy/4. Economic/7. Development Assistance.md": ["foreign-aid-peers"],
    "5. Foreign Policy/4. Economic/8. Intellectual Property.md": ["rd-spending-peers"],
    "5. Foreign Policy/4. Economic/9. Tax Competition.md": ["tax-revenue-gdp-peers"],
    "5. Foreign Policy/4. Economic/10. Economic Sanctions And Their Effectiveness.md": ["armed-conflict-deaths"],
    "5. Foreign Policy/4. Economic/11. Poverty And Inequality.md": ["relative-poverty-peers"],
    "5. Foreign Policy/4. Economic/12. Space Governance.md": ["space-launches-history"],
    "5. Foreign Policy/4. Economic/13. Ocean Governance/index.md": ["plastic-waste-peers"],
    "5. Foreign Policy/4. Economic/13. Ocean Governance/1. Fishing and territorial water and resource extraction.md": ["biodiversity-living-planet"],
    "5. Foreign Policy/5. Political Issues/index.md": ["global-democracy-trend"],
    "5. Foreign Policy/5. Political Issues/1. Democracy And Human Rights.md": ["liberal-democracy-us-peers"],
    "5. Foreign Policy/5. Political Issues/2. Ending Current Wars.md": ["armed-conflict-deaths"],
    "5. Foreign Policy/5. Political Issues/3. Preventing Future Wars.md": ["armed-conflict-deaths"],
    "5. Foreign Policy/5. Political Issues/4. International Institutions.md": ["foreign-aid-peers"],
    "5. Foreign Policy/5. Political Issues/5. Security.md": ["military-spending-global"],
    "5. Foreign Policy/5. Political Issues/6. Cybersecurity.md": ["ai-private-investment"],
    "5. Foreign Policy/5. Political Issues/7. International Law.md": ["global-democracy-trend"],
    "5. Foreign Policy/5. Political Issues/8. Soft Power.md": ["foreign-aid-peers"],
    "5. Foreign Policy/5. Political Issues/9. Authoritarianism.md": ["global-democracy-trend"],
    "5. Foreign Policy/5. Political Issues/10. Urbanization.md": ["urbanization-trend"],
    "5. Foreign Policy/5. Political Issues/11. Anti-Appeasement and Early Fascist Containment.md": ["armed-conflict-deaths"],
    "5. Foreign Policy/6. Social Issues/index.md": ["global-life-expectancy-rise"],
    "5. Foreign Policy/6. Social Issues/1. Climate Change.md": ["global-temperature-anomaly"],
    "5. Foreign Policy/6. Social Issues/2. Water Management.md": ["water-withdrawals-peers"],
    "5. Foreign Policy/6. Social Issues/3. Deforestation.md": ["deforestation-forest-share"],
    "5. Foreign Policy/6. Social Issues/4. Food Security.md": ["food-prices-vs-cpi"],
    "5. Foreign Policy/6. Social Issues/5. Pollution.md": ["plastic-waste-peers"],
    "5. Foreign Policy/6. Social Issues/6. Demographic Trends.md": ["aging-population-peers"],
    "5. Foreign Policy/6. Social Issues/8. Health.md": ["global-child-mortality-collapse"],
    "5. Foreign Policy/6. Social Issues/9. Migration And Immigration.md": ["global-refugees-trend"],
    "5. Foreign Policy/6. Social Issues/10. Gender Equality.md": ["women-parliament-peers"],
    "5. Foreign Policy/6. Social Issues/11. Minority Freedom.md": ["free-expression-peers"],
    "5. Foreign Policy/6. Social Issues/12. Indigenous Rights.md": ["deforestation-forest-share"],
    "5. Foreign Policy/6. Social Issues/13. Health Disparities.md": ["infant-mortality-peers"],
    "5. Foreign Policy/6. Social Issues/14. Energy.md": ["renewable-energy-peers"],
    "5. Foreign Policy/6. Social Issues/15. Emerging Technologies.md": ["ai-private-investment"],
    "5. Foreign Policy/6. Social Issues/16. Regional Integration.md": ["trade-openness-peers"],
    "5. Foreign Policy/6. Social Issues/18. drugs.md": ["us-overdose-crisis"],

    # By Country 4 root hub
    "5. Foreign Policy/By Country 4/index.md": ["global-democracy-trend"],

    # Departments (17)
    "Departments/index.md": ["federal-outlays-breakdown"],
    "Departments/Commerce.md": ["trade-openness-peers"],
    "Departments/DHS.md": ["global-refugees-trend"],
    "Departments/DoD.md": ["military-spending-global"],
    "Departments/DOE.md": ["us-electricity-mix"],
    "Departments/DOI.md": ["deforestation-forest-share"],
    "Departments/DOJ.md": ["incarceration-rate-peers"],
    "Departments/DOL.md": ["private-union-decline"],
    "Departments/DOS.md": ["foreign-aid-peers"],
    "Departments/DOT.md": ["electric-car-sales-boom"],
    "Departments/ED.md": ["college-tuition-vs-cpi"],
    "Departments/HHS.md": ["healthcare-spend-vs-life"],
    "Departments/HUD.md": ["housing-vs-wages"],
    "Departments/Treasury.md": ["federal-revenue-sources"],
    "Departments/USDA.md": ["food-prices-vs-cpi"],
    "Departments/VA.md": ["suicide-rate-trend"],
    "Departments/White_House_EOP.md": ["federal-outlays-breakdown"],

    # Branches (7)
    "Branches/index.md": ["liberal-democracy-us-peers"],
    "Branches/Congress_Legislative_Mandate.md": ["women-parliament-peers"],
    "Branches/Judiciary_and_State_Compacts.md": ["liberal-democracy-us-peers"],
    "Branches/legislative-agencies/CBO.md": ["national-debt-gdp"],
    "Branches/legislative-agencies/CRS.md": ["rd-spending-peers"],
    "Branches/legislative-agencies/GAO.md": ["federal-outlays-breakdown"],
    "Branches/legislative-agencies/LOC.md": ["global-literacy-rise"],

    # Agencies (74)
    "Agencies/2. Independent Agencies.md": ["federal-outlays-breakdown"],
    "Agencies/4. Government-Sponsored Enterprises (GSEs).md": ["housing-vs-wages"],
    "Agencies/5. Federally Chartered Corporations.md": ["electric-car-sales-boom"],
    "Agencies/6. Quasi-Governmental Organizations.md": ["rd-spending-peers"],
    "Agencies/7. Independent Audit and Research Bodies.md": ["political-corruption-peers"],
    "Agencies/8. Federally Funded Research and Development Centers (FFRDCs).md": ["rd-spending-peers"],
    "Agencies/DOGE_OPM_GSA.md": ["political-corruption-peers"],
    "Agencies/EPA.md": ["ghg-by-sector-us"],
    "Agencies/Financial_and_Market_Regulators.md": ["wealth-share-top-vs-bottom"],
    "Agencies/Independent_Commissions_and_IC.md": ["liberal-democracy-us-peers"],
    "Agencies/USAID.md": ["foreign-aid-peers"],

    "Agencies/financial/CFPB.md": ["auto-insurance-surge"],
    "Agencies/financial/CFTC.md": ["co2-by-fuel-global"],
    "Agencies/financial/FCA.md": ["food-prices-vs-cpi"],
    "Agencies/financial/FDIC.md": ["us-lending-interest-rates"],
    "Agencies/financial/Fed.md": ["us-lending-interest-rates"],
    "Agencies/financial/FHFA.md": ["housing-vs-wages"],
    "Agencies/financial/FTC.md": ["productivity-vs-pay"],
    "Agencies/financial/NCUA.md": ["us-lending-interest-rates"],
    "Agencies/financial/SBA.md": ["manufacturing-employment"],
    "Agencies/financial/SEC.md": ["wealth-share-top-vs-bottom"],

    "Agencies/infrastructure-energy/Amtrak.md": ["electric-car-sales-boom"],
    "Agencies/infrastructure-energy/CSB.md": ["ghg-by-sector-us"],
    "Agencies/infrastructure-energy/DNFSB.md": ["nuclear-warheads-history"],
    "Agencies/infrastructure-energy/FCC.md": ["broadband-penetration-peers"],
    "Agencies/infrastructure-energy/FERC.md": ["us-electricity-mix"],
    "Agencies/infrastructure-energy/FMC.md": ["trade-openness-peers"],
    "Agencies/infrastructure-energy/NRC.md": ["us-electricity-mix"],
    "Agencies/infrastructure-energy/PRC.md": ["broadband-penetration-peers"],
    "Agencies/infrastructure-energy/STB.md": ["trade-openness-peers"],
    "Agencies/infrastructure-energy/TVA.md": ["clean-energy-cost-drop"],
    "Agencies/infrastructure-energy/USPS.md": ["family-essentials-inflation"],

    "Agencies/intelligence-ethics-civil-service/ACUS.md": ["liberal-democracy-us-peers"],
    "Agencies/intelligence-ethics-civil-service/CIA.md": ["global-democracy-trend"],
    "Agencies/intelligence-ethics-civil-service/EAC.md": ["voter-turnout-peers"],
    "Agencies/intelligence-ethics-civil-service/FEC.md": ["political-corruption-peers"],
    "Agencies/intelligence-ethics-civil-service/FRTIB.md": ["aging-population-peers"],
    "Agencies/intelligence-ethics-civil-service/GSA.md": ["federal-outlays-breakdown"],
    "Agencies/intelligence-ethics-civil-service/MSPB.md": ["political-corruption-peers"],
    "Agencies/intelligence-ethics-civil-service/NCPC.md": ["urbanization-trend"],
    "Agencies/intelligence-ethics-civil-service/ODNI.md": ["armed-conflict-deaths"],
    "Agencies/intelligence-ethics-civil-service/OGE.md": ["political-corruption-peers"],
    "Agencies/intelligence-ethics-civil-service/OPM.md": ["unemployment-rate-peers"],
    "Agencies/intelligence-ethics-civil-service/OSC.md": ["political-corruption-peers"],
    "Agencies/intelligence-ethics-civil-service/SSS.md": ["military-spending-global"],
    "Agencies/intelligence-ethics-civil-service/USCCR.md": ["inequality-gini-peers"],

    "Agencies/labor-safety/CPSC.md": ["family-essentials-inflation"],
    "Agencies/labor-safety/EEOC.md": ["gender-pay-gap-trend"],
    "Agencies/labor-safety/FLRA.md": ["private-union-decline"],
    "Agencies/labor-safety/FMCS.md": ["private-union-decline"],
    "Agencies/labor-safety/FMSHRC.md": ["co2-by-fuel-global"],
    "Agencies/labor-safety/NLRB.md": ["private-union-decline"],
    "Agencies/labor-safety/NMB.md": ["private-union-decline"],
    "Agencies/labor-safety/NTSB.md": ["electric-car-sales-boom"],
    "Agencies/labor-safety/OSHRC.md": ["working-hours-peers"],
    "Agencies/labor-safety/PBGC.md": ["aging-population-peers"],
    "Agencies/labor-safety/RRB.md": ["aging-population-peers"],
    "Agencies/labor-safety/SSA.md": ["aging-population-peers"],

    "Agencies/science-culture-civic/AmeriCorps.md": ["voter-turnout-peers"],
    "Agencies/science-culture-civic/IMLS.md": ["global-literacy-rise"],
    "Agencies/science-culture-civic/NARA.md": ["press-freedom-peers"],
    "Agencies/science-culture-civic/NASA.md": ["space-launches-history"],
    "Agencies/science-culture-civic/NEA.md": ["global-literacy-rise"],
    "Agencies/science-culture-civic/NEH.md": ["schooling-years-progress"],
    "Agencies/science-culture-civic/NSF.md": ["rd-spending-peers"],
    "Agencies/science-culture-civic/Peace_Corps.md": ["foreign-aid-peers"],
    "Agencies/science-culture-civic/USAGM.md": ["press-freedom-peers"],

    "Agencies/trade-development/ADF.md": ["foreign-aid-peers"],
    "Agencies/trade-development/DFC.md": ["foreign-aid-peers"],
    "Agencies/trade-development/EXIM.md": ["trade-openness-peers"],
    "Agencies/trade-development/IAF.md": ["foreign-aid-peers"],
    "Agencies/trade-development/MCC.md": ["foreign-aid-peers"],
    "Agencies/trade-development/USITC.md": ["tariff-rates-history"],
    "Agencies/trade-development/USTDA.md": ["foreign-aid-peers"],
}


def is_target_doc(rel: str) -> bool:
    if "/" not in rel:
        return True
    top = rel.split("/")[0]
    if top in (
        "3. Vision For Progress",
        "4. Domestic Agenda",
        "5. Foreign Policy",
        "7. The Wonders We Have Made",
        "Agencies",
        "Branches",
        "Departments",
    ):
        return True
    if top == "1. Preface End facism":
        if "/keep track/" in rel or "/Executive Orders/" in rel:
            return False
        return True
    return False


def split_frontmatter(text: str) -> Tuple[str, str]:
    m = re.match(r"^(---\r?\n.*?\r?\n---)\r?\n?(.*)$", text, flags=re.S)
    if not m:
        raise ValueError("Missing YAML frontmatter")
    return m.group(1), m.group(2)


def make_chart_block(chart_ids: List[str], nl: str) -> str:
    return (nl + nl).join(f'<UppChart id="{cid}" />' for cid in chart_ids)


def wire_doc(rel: str, raw: str, chart_ids: List[str]) -> Tuple[str, str]:
    nl = "\r\n" if "\r\n" in raw else "\n"
    fm, body = split_frontmatter(raw)

    has_import = IMPORT_LINE in body
    missing_ids = [cid for cid in chart_ids if f'<UppChart id="{cid}"' not in body]
    if not missing_ids and has_import:
        return raw, "unchanged"

    body_work = body
    if not has_import:
        body_work = f"{IMPORT_LINE}{nl}{nl}" + body_work.lstrip("\r\n")
    else:
        # Guarantee blank line directly after existing import
        body_work = re.sub(
            r"(import UppChart from '@site/src/components/Charts/UppChart';)(\r?\n)(?!\r?\n)",
            r"\1\2\2",
            body_work,
        )

    if not missing_ids:
        return f"{fm}{nl}{nl}{body_work.lstrip()}", "import-only"

    block = make_chart_block(missing_ids, nl)

    # Hub index pages: insert right before "## Section Contents" or "## Contents"
    if Path(rel).name == "index.md":
        m = re.search(r"^(## (?:Section )?Contents\b)", body_work, flags=re.M)
        if m:
            idx = m.start()
            body_work = body_work[:idx].rstrip() + nl + nl + block + nl + nl + body_work[idx:]
            return f"{fm}{nl}{nl}{body_work.lstrip()}", "before-contents"

    # Regular doc: after IMPLEMENTATION_BANNER_END (or after import line)
    start_pos = 0
    bm = re.search(r"<!-- IMPLEMENTATION_BANNER_END -->", body_work)
    if bm:
        start_pos = bm.end()
    else:
        im = re.search(r"^import UppChart.*$", body_work, flags=re.M)
        if im:
            start_pos = im.end()

    tail = body_work[start_pos:]
    hm = re.search(r"^[ \t]*# [^\r\n]+(?:\r?\n)+", tail, flags=re.M)
    if hm and hm.start() < 260:
        after_h1 = hm.end()
        rest = tail[after_h1:]
        pm = re.match(r"([^\r\n#>\-*|`!\d<][^\r\n]*(?:\r?\n[^\r\n#>\-*|`!\d<][^\r\n]*)*)(\r?\n){2,}", rest)
        if pm:
            ins = start_pos + after_h1 + pm.end()
            body_work = body_work[:ins].rstrip() + nl + nl + block + nl + nl + body_work[ins:].lstrip("\r\n")
            return f"{fm}{nl}{nl}{body_work.lstrip()}", "after-h1-intro"
        ins = start_pos + after_h1
        body_work = body_work[:ins].rstrip() + nl + nl + block + nl + nl + body_work[ins:].lstrip("\r\n")
        return f"{fm}{nl}{nl}{body_work.lstrip()}", "after-h1"

    body_work = body_work[:start_pos].rstrip() + nl + nl + block + nl + nl + body_work[start_pos:].lstrip("\r\n")
    return f"{fm}{nl}{nl}{body_work.lstrip()}", "after-banner"


def main() -> None:
    dry = "--dry-run" in sys.argv
    country_manifest = json.loads((CHARTS / "countries" / "_manifest.json").read_text(encoding="utf-8"))

    # Merge explicit + country manifest
    mapping: Dict[str, List[str]] = dict(EXPLICIT)
    for rel, cid in country_manifest.items():
        mapping[rel] = [cid]

    # Verify every target doc without an existing <UppChart is mapped
    missing_docs: List[str] = []
    missing_jsons: List[str] = []
    for p in sorted(DOCS.rglob("*.md")):
        rel = p.relative_to(DOCS).as_posix()
        if not is_target_doc(rel):
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        if "<UppChart" in txt:
            continue
        if rel not in mapping:
            missing_docs.append(rel)

    for rel, cids in mapping.items():
        if not (DOCS / rel).exists():
            missing_docs.append(f"MAP TARGET NOT ON DISK: {rel}")
        for cid in cids:
            if not (CHARTS / f"{cid}.json").exists():
                missing_jsons.append(f"{cid}.json (for {rel})")

    if missing_docs or missing_jsons:
        for m in missing_docs:
            print("MISSING DOC:", m)
        for m in missing_jsons:
            print("MISSING JSON:", m)
        sys.exit(1)

    updated = 0
    mode_counts: Dict[str, int] = {}
    for rel, cids in sorted(mapping.items()):
        p = DOCS / rel
        raw = p.read_text(encoding="utf-8")
        new_raw, mode = wire_doc(rel, raw, cids)
        mode_counts[mode] = mode_counts.get(mode, 0) + 1
        if new_raw != raw:
            updated += 1
            if not dry:
                p.write_text(new_raw, encoding="utf-8")

    print(f"Total mapped: {len(mapping)} | {'Would update' if dry else 'Updated'}: {updated}")
    print(f"Placement modes: {mode_counts}")


if __name__ == "__main__":
    main()
