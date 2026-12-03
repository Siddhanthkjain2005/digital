# Cleaning and construction log - HCES 2022-23 digital-device expenditure
Run started 2026-12-03 12:32

## Level 01 - households and survey design
  [flow] Households in LEVEL 01: 261,746 (dictionary: 261,746)
  sector counts: {'Rural': 155014, 'Urban': 106732} (published: Rural 155,014; Urban 106,732)
  state codes matched to Table 1.1: 32 exact of 36 (non-exact rows listed in state_code_map.csv)

## Level 15 - household sizes per questionnaire
  LEVEL 15: 1,046,984 records, 261,746 households; all three sizes present for 261,746

## Level 14 - questionnaire summaries (MPCE components)
  LEVEL 14: 8,075,528 records (dictionary 8,075,528); 261,746 households with summary values
  records of items excluded from official MPCE [539] (imputed rent of owner-occupied dwellings): 105,020

## Level 13 - durable goods (device basket)
  LEVEL 13: 4,500,902 records read (dictionary 4,500,902); 423,667 basket/sub-total rows kept
  rows with a negative value: 0
  household x item combinations with more than one row (summed): 0

## Level 02 - household members
  LEVEL 02: 1,127,039 person records (dictionary 1,127,039)
  households with exactly one head: 261,746; more than one: 0 (first FDQ-member head used)

## Level 03 / Level 11 - household characteristics and assets
  LEVEL 03: 261,746 households
  LEVEL 11: 261,746 households
  multiplier identical in LEVEL 01 and LEVEL 15 for 100.00% of households
  special stratum (uninhabited villages) households: 34 in 4 FSUs - kept in all-India estimates, excluded from State/UT estimates as in Report 591

## Derived variables
  households with no summary values at all: 0
  mobile: recorded total (col. 9) differs from components (cols. 5+6+8) for 0 households
  computer: recorded total (col. 9) differs from components (cols. 5+6+8) for 0 households
  audio: recorded total (col. 9) differs from components (cols. 5+6+8) for 0 households
  personal-goods sub-total: Level 13 vs Level 14 agree for 100.00% of 235,652 households
  national household-weighted quintile cut-points of adjusted MPCE (Rs/month): [2683.0, 3574.0, 4707.0, 6792.0]
  design: 754 strata, 14,838 PSUs (FSUs)
  [flow] All three questionnaires (FDQ, CSQ, DGQ) recorded: 261,746 
  [flow] Valid positive MPCE and weight: 261,746 
  [flow] Valid adjusted MPCE (analysis sample): 261,746 
  [flow] Households recording device acquisition (A > 0): 92,443 

Written hces2022_dde_household.csv.gz: 261,746 households x 117 variables (48 s)
