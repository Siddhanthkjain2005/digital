"""Create searchable, cited facts from the project's aggregate result tables."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TABLES = ROOT / "outputs/tables"
HCES = "https://microdata.gov.in/NADA/index.php/catalog/224"
PRODUCT = {"basket": "The three-device basket", "mobile": "Mobile handsets",
           "computer": "Computers, tablets, peripherals and software", "audio": "Audio and Bluetooth devices"}
PAPERS = [
    ("murugesan", "Murugesan (2023), Sentiment Analysis of Celebrity-endorsed Advertisements",
     "Murugesan used sentimentr on consumer responses to four advertisements. Responses were more positive for brand-congruent and frequently appearing endorsers. The methodological parallel is using a language tool for a defined marketing question.",
     "https://journals.sagepub.com/doi/full/10.1177/0976030X231163380"),
    ("rathee", "Rathee and Kumari (2022), Impact of Virtual Try-On Technology on Customer’s Mental Imagery",
     "Rathee and Kumari collected responses from 142 online customers in Delhi NCR and examined product imagery during virtual try-on. Their study illustrates how to evaluate a retail technology with users on a defined outcome. For this assistant, a parallel outcome would be how accurately a user identifies a spending gap and its source.",
     "https://doi.org/10.1177/0976030X211051095"),
    ("chakravarty", "Chakravarty and Sarma (2021 issue), Non-advertising Sources and Durable Goods",
     "Chakravarty and Sarma analysed responses from a convenience sample of 329 people using two-way ANOVA. Their findings differed for cars and mobile phones. This supports examining products separately when studying buying behaviour.",
     "https://doi.org/10.5958/0976-173X.2021.00005.1"),
    ("jyoti", "Jyoti and Mor (2026), Regional Variations in Electric Vehicle Adoption in India",
     "Jyoti and Mor analysed 29 Indian states and union territories. Population density was positively associated with electric vehicle adoption across model specifications. Their geographic sensitivity analysis offers a precedent for checking whether a regional conclusion is stable.",
     "https://journals.sagepub.com/doi/full/10.1177/0976030X261487053")]
def money(x):
    return f'₹{float(x):,.0f}'

def facts():
    records = []
    def add(key, kind, title, text, source, locator, url, fields=None, **facets):
        records.append(dict(id=key, kind=kind, title=title, text=text, source=source, locator=locator,
                            url=url, fields=fields or {}, **facets))
    def rows(filename):
        with (TABLES / filename).open() as f:
            yield from enumerate(csv.DictReader(f), start=2)
    def rowfact(key, kind, title, text, filename, n, row, columns, **facets):
        add(key, kind, title, text, filename, f"CSV line {n}", "/table/" + filename,
            {c: row[c] for c in columns}, **facets)

    filename = "T15_spending_gap.csv"
    for n, r in rows(filename):
        cat, pair = r["category"], r["pair"]
        title = PRODUCT[cat] + " · " + r["group1"] + " minus " + r["group0"]
        key = f"gap-{pair}-{cat}"
        if r["sparse"] == "True":
            text = f"Only {min(int(r['g0_buyers']), int(r['g1_buyers']))} sampled households bought in the smaller group. The project withholds the computer spending gap between the top and bottom consumption fifths under its 100-buyer rule."
            cols = ["pair","category","g1_buyers","g0_buyers","sparse"]
        else:
            gap, participation, outlay = (float(r[k]) for k in ("gap", "participation", "outlay"))
            text = (f"{PRODUCT[cat]} had a {money(gap)} {r['group1'].lower()} minus {r['group0'].lower()} annual acquisition gap per household "
                    f"(95% interval {money(r['gap_lo'])} to {money(r['gap_hi'])}). The share buying accounted for {money(participation)} "
                    f"({100*participation/gap:.1f}%) and spending per buyer accounted for {money(outlay)} ({100*outlay/gap:.1f}%).")
            cols = ["pair","category","gap","gap_lo","gap_hi","participation","outlay"]
            if pair=="sector" and cat in ("mobile","computer"):
                pilot = ("A handset retailer could check unit counts and the mix of price bands in its invoices. This would help distinguish larger baskets from a different product mix among buyers."
                         if cat=="mobile" else "A computer distributor could pilot order-and-collect in comparable rural outlets. Completed orders and fulfilment costs would help assess whether the service merits expansion.")
                rowfact("pilot-"+cat,"pilot","Proposed retail test · "+PRODUCT[cat],
                        pilot+" This is a proposed follow-up. The survey supplies the group comparison.",filename,n,r,cols,cat=cat,pair=pair)
            lo, hi = (100 * float(r[k]) for k in ("omission_part_share_min", "omission_part_share_max"))
            robustness = (f"For {title.lower()}, the share attributed to participation ranged from {lo:.1f}% to {hi:.1f}% when omitting "
                          f"each of {int(float(r['omissions_valid']))} states or union territories in turn.")
            if hi>100:
                robustness += " Above 100%, the buyer-spending contribution offsets part of the participation gap."
            rowfact(key+"-robust","robust",title,robustness,filename,n,r,
                    ["pair","category","omissions_valid","omission_part_share_min","omission_part_share_max"],cat=cat,pair=pair)
        rowfact(key,"gap",title,text,filename,n,r,cols,cat=cat,pair=pair)

    for file, is_category in [("T03_groups.csv",False), ("T04_categories.csv",True), ("T05_states.csv",False)]:
        for n,r in rows(file):
            cat = r["category"] if is_category else "basket"
            g = r["group"]
            if file=="T03_groups.csv" and g.startswith(("Urban ","Rural ")): continue
            state = file=="T05_states.csv"
            title = f"{PRODUCT[cat]} · {g}"
            nr = int(r["n_buyers"])
            for kind, col in [("purchase","participation_pct"),("buyer","mean_A_buyers"),("repair","share_repair_pct")]:
                if nr<100:
                    text=f"For {title.lower()}, {nr} sampled buying households fall below the project's 100-buyer reporting threshold. This assistant withholds this estimate."
                    cols=["group","n_buyers"]
                else:
                    v=float(r[col]);lo=float(r[col+"_lo"]);hi=float(r[col+"_hi"])
                    if kind=="purchase":
                        text=f"{g}: {v:.2f}% of households bought from the {PRODUCT[cat].lower().removeprefix('the ')} category in the 365-day reference period (95% interval {lo:.2f}% to {hi:.2f}%)."
                    elif kind=="buyer":
                        text=f"{g}: among households buying from the {PRODUCT[cat].lower().removeprefix('the ')} category, mean annual acquisition outlay was {money(v)} (95% interval {money(lo)} to {money(hi)})."
                    else:
                        text=f"{g}: repairs took {v:.1f}% of total {PRODUCT[cat].lower().removeprefix('the ')} expenditure (95% interval {lo:.1f}% to {hi:.1f}%). The denominator includes new purchases, second-hand purchases and repairs."
                    cols=["group","n_buyers",col,col+"_lo",col+"_hi"]
                if is_category: cols=["category"]+cols
                rowfact(f"{kind}-{cat}-{g}",kind,title,text,file,n,r,cols,cat=cat,group=g,state=state)
    file="T14_possession.csv"
    for n,r in rows(file):
        for cat,col in [("mobile","owns_mobile_pct"),("computer","owns_laptop_pc_pct")]:
            label="a mobile handset" if cat=="mobile" else "a laptop or PC"
            rowfact(f"owns-{cat}-{r['group']}","owns",r["group"]+" · possession",
                    f"{r['group']}: {float(r[col]):.1f}% of households possessed {label}. Possession is measured separately from purchases during the previous 365 days.",
                    file,n,r,["group",col,col+"_lo",col+"_hi"],cat=cat,group=r["group"])
    file="T09_two_part_effects.csv"
    for n,r in rows(file):
        if r["effect"] != "MPCE elasticity of E(A) - overall":continue
        rowfact("elasticity","elasticity","Consumption elasticity of acquisition spending",
                f"A 1% higher adjusted monthly consumption per person was associated with approximately {float(r['est']):.2f}% higher expected device acquisition spending in the fitted model (95% interval {float(r['lo']):.2f} to {float(r['hi']):.2f}). This is a consumption elasticity.",
                file,n,r,["effect","est","lo","hi"])
    file="T01_sample_flow.csv"
    for n,r in rows(file):
        if r["step"]=="Valid adjusted MPCE (analysis sample)":
            rowfact("sample","sample","HCES household analysis sample",
                    f"The household analysis covers {int(r['households']):,} households in HCES 2022–23. The underlying file contains one record per household.",file,n,r,["step","households"])
    add("scope","scope","Scope of the device basket",
        "The survey records mobile handsets (623), PCs/laptops/tablets and peripherals including software (622), and audio/Bluetooth devices (035). It groups products within each code and has no brand, model or named seller field. The project studies 2022–23 purchase outlays across channels.",
        "MoSPI HCES 2022–23","Durable Goods Questionnaire, section 14.1, item codes 623, 622 and 035",HCES)
    for key,title,body,url in PAPERS:
        add(key,"paper",title,body,"IIMS Journal of Management Science","Published study",url)
    return records
