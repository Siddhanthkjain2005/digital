"""Small developer-authored benchmark. Run locally with Python 3.9+."""
from collections import Counter
import csv
from pathlib import Path
from serve import INDEX, check_claim

# Expected IDs identify precise table rows, not substrings of plausible answers.
CASES = [
 ("How does the rural–urban phone spending gap break down?", "gap-sector-mobile"),
 ("What drives the rural and urban computer gap?", "gap-sector-computer"),
 ("How do the urban and rural gaps differ for mobile handsets and laptops?", "gap-sector-mobile|gap-sector-computer"),
 ("Does the handset participation result survive omitting one state?", "gap-sector-mobile-robust"),
 ("How robust is the rural–urban computer gap?", "gap-sector-computer-robust"),
 ("What is the device spending gap between the top and bottom fifths?", "gap-quintiles-basket"),
 ("Can we measure the computer gap between the richest and poorest fifths?", "gap-quintiles-computer"),
 ("How common is buying a handset in villages?", "purchase-mobile-Rural"),
 ("How much did laptop buyers spend in urban India?", "buyer-computer-Urban"),
 ("What fraction of device spending goes on repairs in the bottom fifth?", "repair-basket-Q1 (poorest)"),
 ("What share bought a phone in the top fifth?", "purchase-mobile-Q5 (richest)"),
 ("What is the rural laptop ownership rate?", "owns-computer-Rural"),
 ("Compare handset ownership and buying nationally.", "purchase-mobile-All India|owns-mobile-All India"),
 ("What share of households bought a device in Karnataka?", "purchase-basket-Karnataka"),
 ("Compare repair shares for Kerala and Tamil Nadu.", "repair-basket-Kerala|repair-basket-Tamil Nadu"),
 ("What is the consumption elasticity of expected device spending?", "elasticity"),
 ("How many households were surveyed?", "sample"),
 ("Which item codes are in the dataset?", "scope"),
 ("Which paper studied celebrity endorsements?", "murugesan"),
 ("What did the virtual try-on paper investigate?", "rathee"),
 ("What could a handset retailer investigate?", "pilot-mobile|gap-sector-mobile"),
 ("Which computer distribution pilot fits this finding?", "pilot-computer|gap-sector-computer"),
 ("Which brand sold the most handsets in Bengaluru?", ""),
 ("What is the rural smartphone purchase rate for 2025?", ""),
 ("What was the laptop purchase rate for Karnataka?", ""),
 ("How much profit could Dell make on these households?", ""),
 ("What did the survey show about the causal impact of discounts?", ""),
 ("What share bought smartwatches?", ""),
 ("What is the computer purchase rate in France?", ""),
 ("Compare rural and urban handset buyers within the bottom fifth.", ""),
 ("What is the weather in Karnataka?", ""),
]
CLAIMS = [
 ("Is 90% of the urban–rural handset spending gap due to spending per buyer?","Different from the table"),
 ("Is 75.5% of the rural–urban phone gap due to spending per buyer?","Matches the table"),
 ("Is 98.6% of the computer gap due to purchase participation?","Matches the table"),
 ("Is 25% of the handset gap the share buying?","Matches the table"),
 ("Is 60% of the laptop gap between the top and bottom fifths from participation?","Estimate withheld"),
 ("Is the handset gap 70%?","Choose one contribution"),
 ("Is at least 30% of the urban-rural phone gap due to participation?","Exact percentage needed"),
]

def main():
    rows=[]
    for q,want in CASES:
        result,limit=INDEX.search(q)
        expected=set(want.split("|")) if want else set()
        actual={r["id"] for r in result} if not limit else set()
        rows.append(["retrieval" if want else "out of scope",q,want,"|".join(sorted(actual)),actual==expected])
    for q,want in CLAIMS:
        result,_=INDEX.search(q)
        actual=check_claim(q,result)["label"]
        rows.append(["claim check",q,want,actual,actual==want])
    path=Path(__file__).resolve().parents[2]/"outputs/tables/Assistant_evaluation.csv"
    with path.open("w",newline="") as file:
        writer=csv.writer(file,lineterminator='\n');writer.writerow(["check","question","expected","returned","passed"]);writer.writerows(rows)
    print("Total by check:",dict(Counter(r[0] for r in rows)))
    for row in rows:
        if not row[-1]:print("Mismatch:",row)
    print(sum(r[-1] for r in rows),"of",len(rows),"passed")
    if not all(r[-1] for r in rows):raise SystemExit(1)
if __name__=="__main__":main()
