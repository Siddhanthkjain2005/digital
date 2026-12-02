"""Central configuration for the HCES 2022-23 digital-device expenditure analysis.

Every file path, variable name, item code and constant used by the pipeline lives here,
so that each number in the paper can be traced back to an explicit definition.
Variable names follow the official HCES 2022-23 data dictionary (MoSPI catalogue 224).
"""
import os
from pathlib import Path

CODE = Path(__file__).resolve().parent
PHASE2 = CODE.parent
RAW = PHASE2 / "data" / "raw"              # official files, kept unchanged
# temporary extracts from zip archives (safe to delete); set HCES_INTERIM to use another disk
INTERIM = Path(os.environ.get("HCES_INTERIM", PHASE2 / "data" / "interim"))
PROCESSED = PHASE2 / "data" / "processed"  # cleaned household-level dataset
OUT = PHASE2 / "outputs"
TABLES = OUT / "tables"
FIGURES = OUT / "figures"
LOGS = OUT / "logs"
REFERENCE = CODE / "reference"             # published benchmarks (validation only)

for _p in (INTERIM, PROCESSED, TABLES, FIGURES, LOGS):
    _p.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------- identifiers
# Household key used by NSS: FSU serial no. + second-stage stratum + sample household no.
HH_KEY = ["fsu", "b1q1pt11", "b1q1pt12"]
DESIGN = ["sector", "state", "nss_region", "district", "stratum", "sub_stratum", "panel",
          "sub_sample", "fod_subregion"]
WEIGHT = "mult"
SECTOR_CODES = {1: "Rural", 2: "Urban"}

# expected record counts from the official data dictionary (used as integrity checks)
EXPECTED_ROWS = {1: 261_746, 2: 1_127_039, 3: 261_746, 11: 261_746, 13: 4_500_902,
                 14: 8_075_528, 15: 1_046_984}

# --------------------------------------------------------------------------- Level 13 (DGQ Section 14)
L13 = {"item": "b14pt1q2", "fh_n": "b14pt1q3", "hire": "b14pt1q4", "fh_val": "b14pt1q5",
       "repair": "b14pt1q6", "sh_n": "b14pt1q7", "sh_val": "b14pt1q8", "total": "b14pt1q9"}
# Study basket: official item codes from Section 14.1 (Report 591, p. D47)
BASKET = {623: "mobile", 622: "computer", 35: "audio"}
BASKET_LABELS = {"mobile": "Mobile handsets (623)",
                 "computer": "PC/laptop/tablet/peripherals incl. software (622)",
                 "audio": "Headphones, earphones, Bluetooth devices/speakers (035)"}
PERSONAL_GOODS_SUBTOTAL = 629

# --------------------------------------------------------------------------- Level 14 (summary A1/B1/C1)
L14 = {"section": "ba1b1c1_1", "item": "ba1b1c1_2", "value": "ba1b1c1_3"}
# Summary item codes, questionnaire and reference period (Report 591, pp. D29, D41, D54)
# factor converts the recorded value to a 30-day value (7-day x 30/7, 365-day x 30/365)
F7, F30, F365 = 30 / 7, 1.0, 30 / 365
SUMMARY_ITEMS = {
    # FDQ (E1)
    129: ("FDQ", F30, "cereals"), 139: ("FDQ", F30, "cereal substitute"),
    159: ("FDQ", F30, "pulses & products"), 179: ("FDQ", F30, "salt & sugar"),
    169: ("FDQ", F7, "milk & milk products"), 219: ("FDQ", F7, "vegetables"),
    239: ("FDQ", F7, "fruits (fresh)"), 249: ("FDQ", F7, "fruits (dry)"),
    199: ("FDQ", F7, "egg, fish & meat"), 189: ("FDQ", F7, "edible oil"),
    269: ("FDQ", F7, "spices"), 279: ("FDQ", F7, "beverages"),
    289: ("FDQ", F7, "served processed food"), 299: ("FDQ", F7, "packaged processed food"),
    # CSQ (E2)
    349: ("CSQ", F30, "fuel and light"), 459: ("CSQ", F30, "toilet articles"),
    479: ("CSQ", F30, "other household consumables"), 409: ("CSQ", F365, "education"),
    419: ("CSQ", F365, "medical (hospitalization)"),
    429: ("CSQ", F30, "medical (non-hospitalization)"), 519: ("CSQ", F30, "conveyance"),
    499: ("CSQ", F30, "consumer services excl. conveyance"), 439: ("CSQ", F30, "entertainment"),
    529: ("CSQ", F30, "rent"), 539: ("CSQ", F30, "house rent, garage rent (imputed)"),
    899: ("CSQ", F365, "other consumer taxes & cesses"), 309: ("CSQ", F7, "pan"),
    319: ("CSQ", F7, "tobacco"), 329: ("CSQ", F7, "intoxicants"),
    # DGQ (E3)
    379: ("DGQ", F365, "clothing"), 399: ("DGQ", F365, "footwear"),
    389: ("DGQ", F365, "bedding etc."), 629: ("DGQ", F365, "personal goods"),
    609: ("DGQ", F365, "transport equipment"), 99: ("DGQ", F365, "sports goods"),
    619: ("DGQ", F365, "medical equipment"),
    599: ("DGQ", F365, "cooking & other household appliances"),
    579: ("DGQ", F365, "crockery & utensils"), 559: ("DGQ", F365, "furniture & fixtures"),
    569: ("DGQ", F365, "goods for recreation"),
    639: ("DGQ", F365, "residential building, land and other durables"),
    649: ("DGQ", F365, "jewellery & ornaments"),
}
# Recorded in the CSQ summary but NOT part of official MPCE: imputed rent of owner-occupied
# dwellings. Verified on the unit-level data: its person-weighted mean (Rs 115.43 rural,
# Rs 950.18 urban) equals exactly the gap between MPCE including it and Statement 1.
EXCLUDED_FROM_MPCE = {539}
# NSS 'durable goods' group = DGQ Section 14 groups (clothing, bedding, footwear excluded)
DURABLE_GROUP = [629, 609, 99, 619, 599, 579, 559, 569, 639, 649]

# --------------------------------------------------------------------------- Level 15 (sections 1.1, A2, B2, C2)
L15 = {"section": "section", "usual_exp": "ba2b2c2q5", "online_exp": "ba2b2c2q6",
       "hh_size": "ba2b2c2q9"}
# How the 'section' variable identifies each questionnaire. Confirmed by 01_inventory.py on
# the real file; extend this mapping if the inventory shows different codes.
L15_SECTION_MAP = {"A2": "FDQ", "B2": "CSQ", "C2": "DGQ", "1.1": "HCQ", "11": "HCQ",
                   "a2": "FDQ", "b2": "CSQ", "c2": "DGQ"}

# --------------------------------------------------------------------------- Level 3 (HCQ Section 2/4)
L03 = {"hh_size_fdq": "b2q2pt1", "hh_type": "b4q4pt10", "religion": "b4q4pt11",
       "social_group": "b4q4pt12", "owns_land": "b4q4pt13", "dwelling": "b4q4pt17",
       "ration_card": "b4q4pt29"}
# Q4.10 household type (Report 591, p. D5), harmonised across sectors
HH_TYPE_RURAL = {1: "Self-employed", 2: "Self-employed", 3: "Regular wage/salary",
                 4: "Regular wage/salary", 5: "Casual labour", 6: "Casual labour", 9: "Others"}
HH_TYPE_URBAN = {1: "Self-employed", 2: "Regular wage/salary", 3: "Casual labour", 9: "Others"}
SOCIAL_GROUP = {1: "ST", 2: "SC", 3: "OBC", 9: "Others"}

# --------------------------------------------------------------------------- Level 2 (HCQ Section 3)
L02 = {"person": "b3q1", "relation": "b3q3", "gender": "b3q4", "age": "b3q5",
       "edu_level": "b3q7", "edu_years": "b3q8", "internet": "b3q9", "status": "b3q17",
       "fdq_member": "fdq"}
# Col. (7) highest educational level (Report 591, p. D3) -> grouped categories
EDU_GROUP = {1: "Not literate", 2: "Up to primary", 3: "Up to primary", 4: "Up to primary",
             5: "Middle", 6: "Secondary", 8: "Secondary", 7: "Higher secondary",
             10: "Higher secondary", 11: "Graduate & above", 12: "Graduate & above",
             13: "Graduate & above"}

# --------------------------------------------------------------------------- Level 11 (DGQ Section 4.3)
L11 = {"online_mobile": "b4pt34314", "online_personal": "b4pt34315",
       "free_laptop": "b4pt34321_1", "free_tablet": "b4pt34322_1", "free_mobile": "b4pt34323_1",
       "has_laptop": "b4pt34333", "has_mobile": "b4pt34334", "has_tv": "b4pt34331"}

# --------------------------------------------------------------------------- analysis settings
Z95 = 1.959963984540054
SEED = 20261106
MPCE_TOLERANCE_PCT = 0.5      # validation gate vs published all-India MPCE
SMALL_CELL = 100              # flag estimates resting on fewer sampled households
QUINTILE_LABELS = ["Q1 (poorest)", "Q2", "Q3", "Q4", "Q5 (richest)"]
REFERENCE_STATE = "Uttar Pradesh"   # largest sample; reference category in models
