"""Build the blinded Word manuscript, author file and figures for The Indian Economic Journal."""
from itertools import permutations
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "Indian Economic Journal" / "Revised manuscript"
FIG = OUT / "artwork"
TABLES = ROOT / "outputs" / "tables"
FIG.mkdir(exist_ok=True, parents=True)
gap = pd.read_csv(TABLES / "T15_spending_gap.csv").query("pair == 'sector'").set_index("category")
unit = pd.read_csv(TABLES / "T16_unit_gap.csv")
model = pd.read_csv(TABLES / "T15_model_comparison.csv")
buyer = model.query("target == 'positive_spending' and metric == 'mae'").set_index("model").value.sort_values()
fold_scores = pd.read_csv(TABLES / "T15b_model_comparison_folds.csv")
fold_mae = fold_scores.query("target == 'positive_spending' and metric == 'mae'").pivot(index="fold", columns="model", values="value")
category_models = pd.read_csv(TABLES / "T09b_category_models.csv").set_index("model")
names = {"logit_gamma":"Logit + Gamma", "gradient_boosted_two_part":"Gradient-boosted two-part",
         "logit_gamma_quadratic":"Quadratic logit + Gamma", "logit_lognormal":"Logit + log-normal",
         "cell_means":"State–sector–quintile means", "intercept_only":"Intercept only"}
cats = {"mobile":"Handsets", "computer":"Computers and related goods", "audio":"Audio and Bluetooth", "basket":"Entire basket"}
TITLE = "Geographic and Socioeconomic Patterns in Digital Device Expenditure in India"
ABSTRACT = ("Household device expenditure can rise because more households buy, buyers acquire more units, or the average expenditure per unit rises. We distinguish these margins using 261,746 households in India’s 2022–23 Household Consumption Expenditure Survey. We allocate the urban–rural spending gap across the three margins by averaging all six possible orders of substitution and estimate confidence intervals under the survey design. Of the ₹754 annual handset gap per household, ₹573 came from expenditure per recorded unit and −₹3 from units per buyer. For computers and related goods, purchase participation accounted for ₹163 of a ₹166 gap. These patterns persisted when the analysis was restricted to first-hand purchases. Across the full device basket, expected spending was associated with household consumption with an estimated elasticity of 1.74. Among six models predicting positive expenditure, logit with a Gamma spending equation had the lowest held-out mean absolute error, narrowly ahead of gradient boosting. The results distinguish markets where the main observed difference is the frequency of household participation from those where it is the value of the goods acquired.")
KEYWORDS = "Consumer durables, household expenditure, rural–urban inequality, unit values, survey decomposition"
JEL = "D12, D31, R20, C83"
plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"axes.spines.left":False,
                     "axes.edgecolor":"#74838b","xtick.color":"#39494e","ytick.color":"#1e3037",
                     "font.family":"DejaVu Sans","axes.labelcolor":"#25373e","axes.axisbelow":True})
segments = pd.read_csv(TABLES / "T17_segment_benchmark.csv")
sensitivity = pd.read_csv(TABLES / "T11_sensitivity.csv")
blue, grey = "#174f69", "#69777e"


def figures():
    fig, ax = plt.subplots(figsize=(6.55,2.35))
    for i,(key,name) in enumerate(cats.items()):
        r=gap.loc[key]
        for off,field,marker,col in [(-.14,"participation","o",blue),(.14,"outlay","D",grey)]:
            v=r[field]
            ax.errorbar(v,i+off,xerr=[[v-r[field+"_lo"]],[r[field+"_hi"]-v]],fmt=marker,
                        color=col,capsize=3,markersize=5,label=({"participation":"Purchase participation","outlay":"Outlay per buyer"}[field] if i==0 else None))
    ax.axvline(0,color="#8b9294",lw=.7); ax.grid(axis="x",color="#dce2e4",lw=.6)
    ax.set_yticks(range(len(cats)),list(cats.values())); ax.invert_yaxis(); ax.tick_params(axis="y",length=0)
    ax.set_xlabel("Contribution to annual spending gap (rupees per household)")
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False,fontsize=8.4)
    fig.subplots_adjust(left=.305,right=.975,top=.81,bottom=.24); fig.savefig(FIG/"Figure 1.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"}); plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(6.55,2.48),sharey=True)
    lab=["Households buying","Units per buyer","Rupees per unit"]
    for ax,(c,heading),limits,ticks in zip(axes,[("mobile","Handsets"),("computer","Computers and related goods")],[(-85,700),(-75,230)],[[0,250,500],[0,100,200]]):
        part=unit[(unit.category==c)&(unit.acquisitions=="all")]
        for j,r in enumerate(part.itertuples()):
            ax.errorbar(r.contribution,j,xerr=[[r.contribution-r.lo],[r.hi-r.contribution]],color=blue,fmt="o",capsize=3)
        ax.axvline(0,color="#55626a",lw=.8);ax.set_xlim(limits);ax.set_xticks(ticks);ax.set_ylim(2.5,-.65)
        ax.set_title(heading,fontsize=9.1,fontweight="bold");ax.grid(axis="x",color="#dce2e4",lw=.6);ax.tick_params(axis="y",length=0)
    axes[0].set_yticks(range(3),lab)
    fig.supxlabel("Contribution to annual spending gap (rupees per household)",fontsize=9,y=.035)
    fig.subplots_adjust(left=.205,right=.985,top=.81,bottom=.25,wspace=.22);fig.savefig(FIG/"Figure 2.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)

    fig,ax=plt.subplots(figsize=(6.55,2.60))
    for i,(key,val) in enumerate(buyer.items()):
        col=blue if key=="logit_gamma" else grey
        ax.plot(val,i,marker="D" if key=="logit_gamma" else "o",color=col,ms=5.6)
        ax.annotate(f"{val:,.2f}",(val,i),xytext=(7,0),textcoords="offset points",va="center",fontsize=8.4,color=col)
    ax.set_xlim(5100,5770);ax.set_xticks([5100,5300,5500,5700]);ax.set_yticks(range(len(buyer)),[names[k] for k in buyer.index])
    ax.set_ylim(len(buyer)-.55,-.45);ax.grid(axis="x",color="#dce2e4",lw=.6);ax.tick_params(axis="y",length=0)
    ax.set_xlabel("Survey-weighted mean absolute error (rupees per buying household)")
    fig.subplots_adjust(left=.305,right=.985,top=.95,bottom=.25);fig.savefig(FIG/"Figure 4.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)


    fig, ax = plt.subplots(figsize=(6.55,2.27))
    for i,key in enumerate(("mobile", "computer", "audio", "basket")):
        r=gap.loc[key]
        lo,hi=100*r.omission_part_share_min,100*r.omission_part_share_max
        actual=100*r.participation/r.gap
        ax.plot([lo,hi],[i,i],color=grey,lw=2.6,solid_capstyle="butt")
        ax.plot([lo,hi],[i,i],color=grey,marker="|",linestyle="none",ms=8)
        ax.plot(actual,i,color=blue,marker="D",ms=5)
        ax.text(hi+2,i,f"{lo:.1f}–{hi:.1f}",va="center",fontsize=8)
    ax.axvline(50,color="#72777a",ls="--",lw=.8)
    ax.set_yticks(range(4),[cats[k] for k in ("mobile","computer","audio","basket")])
    ax.set_xlim(0,134);ax.set_xticks([0,25,50,75,100,125]);ax.set_ylim(3.5,-.6);ax.tick_params(axis="y",length=0)
    ax.grid(axis="x",color="#e1e5e6",lw=.6)
    ax.set_xlabel("Purchase participation as a share of the spending gap (%)")
    fig.subplots_adjust(left=.305,right=.975,top=.97,bottom=.26)
    fig.savefig(FIG/"Figure 3.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)

    fig,ax=plt.subplots(figsize=(6.55,2.65))
    ranks=fold_mae.index.to_numpy()
    for key,marker,colour,label in [("logit_lognormal","o",blue,"Log-normal minus Gamma"),
                                     ("gradient_boosted_two_part","D",grey,"Boosting minus Gamma")]:
        differences=fold_mae[key]-fold_mae.logit_gamma
        ax.plot(ranks,differences,marker=marker,color=colour,linestyle="none",label=label,ms=5)
        for x,y in zip(ranks,differences):
            ax.annotate(f"{y:+.1f}",(x,y),xytext=(0,6),textcoords="offset points",ha="center",fontsize=8,color=colour)
    ax.axhline(0,color="#46545b",lw=1);ax.set_xticks(ranks,["Fold "+str(i) for i in ranks])
    ax.set_xlim(.65,5.35);ax.set_ylim(-35,155);ax.set_yticks([0,50,100,150])
    ax.grid(axis="y",color="#dce2e4",lw=.6)
    ax.set_ylabel("MAE difference (₹ per buyer)")
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1.02),ncol=2,frameon=False,fontsize=8.3)
    fig.subplots_adjust(left=.15,right=.975,top=.78,bottom=.15)
    fig.savefig(FIG/"Figure 5.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.55, 2.55))
    labels = ["Rural", "Urban", "Q1 (lowest)", "Q2", "Q3", "Q4", "Q5 (highest)"]
    positions = np.array([0,1,2.5,3.5,4.5,5.5,6.5])
    for which, marker, label, colour in [("national_bias","x","National mean from training fold", grey),
                                          ("gamma_bias","D","Logit + Gamma", blue)]:
        ax.scatter(segments[which], positions, marker=marker, label=label, color=colour, s=23, zorder=3)
    for row,y in zip(segments.itertuples(), positions):
        ax.plot([row.national_bias,row.gamma_bias],[y,y],color="#b2bdc0",lw=.9,zorder=1)
    ax.axvline(0,color="#34464c",lw=.8);ax.set_yticks(positions,labels);ax.tick_params(axis="y",length=0)
    ax.set_ylim(7.1,-.65);ax.set_xlim(-2000,1150);ax.grid(axis="x",color="#e0e4e5",lw=.6)
    ax.set_xlabel("Predicted minus observed group mean (₹ per household per year)")
    ax.legend(loc="lower center",bbox_to_anchor=(.5,1.0),ncol=2,frameon=False,fontsize=8)
    fig.subplots_adjust(left=.16,right=.985,top=.80,bottom=.24)
    fig.savefig(FIG/"Figure 6.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)

    labels = ["Main estimate", "Including repairs", "Capped buyer outlay", "Excluding free-device recipients",
              "Log-normal spending stage", "Unadjusted consumption", "Extended covariates", "Quadratic consumption term"]
    if len(labels) != len(sensitivity) or not sensitivity.scenario.iloc[5].startswith("Unadjusted"):
        raise ValueError("Check sensitivity figure labels against the saved specifications")
    fig, ax = plt.subplots(figsize=(6.55, 2.75))
    for i,r in enumerate(sensitivity.itertuples()):
        ax.errorbar(r.elasticity,i,xerr=[[r.elasticity-r.elasticity_lo],[r.elasticity_hi-r.elasticity]],
                    fmt="D" if i==0 else "o",ms=5 if i==0 else 4,color=blue if i in (0,5) else grey,capsize=2.5)
    ax.set_yticks(range(len(labels)),labels); ax.set_ylim(len(labels)-.5,-.5)
    ax.tick_params(axis="y",length=0); ax.grid(axis="x",color="#e0e4e5",lw=.6)
    ax.set_xlim(1.45,2.27);ax.set_xlabel("Elasticity of annual device outlay with respect to household consumption")
    fig.subplots_adjust(left=.32,right=.98,top=.96,bottom=.22)
    fig.savefig(FIG/"Figure 7.tiff",dpi=320,pil_kwargs={"compression":"tiff_lzw"});plt.close(fig)


def docbase():
    d=Document();s=d.sections[0]
    s.page_width=Inches(8.27);s.page_height=Inches(11.69)
    s.left_margin=s.right_margin=Inches(.93);s.top_margin=Inches(.85);s.bottom_margin=Inches(.84)
    s.footer_distance=Inches(.4)
    d.core_properties.author="";d.core_properties.last_modified_by="";d.core_properties.title=TITLE
    for nm,sz in [("Normal",11.5),("Title",20),("Heading 1",15),("Heading 2",12),("Caption",10)]:
        st=d.styles[nm];st.font.name="Times New Roman";st.font.size=Pt(sz);st.font.color.rgb=RGBColor.from_string("15191A")
        st.font.bold=nm in ("Title","Heading 1","Heading 2"); st.font.italic=False
        f=st.paragraph_format;f.space_before=Pt(0 if nm=="Normal" else 6);f.space_after=Pt(5);f.line_spacing=1.12
        if nm=="Normal": f.line_spacing=1.08; f.space_after=Pt(7)
        if nm in ("Heading 1","Heading 2","Caption"): f.keep_with_next=True
    for el in d.styles["Title"].element.xpath("./w:pPr/w:pBdr"): el.getparent().remove(el)
    p=s.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER;r=p.add_run();r.font.size=Pt(10)
    field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");r._r.addnext(field)
    return d


def para(d,text): return d.add_paragraph(text)
def h(d,t): return d.add_heading(t,level=1)
def sub(d,t): return d.add_heading(t,level=2)
def meta(d,label,text):
    p=d.add_paragraph();p.add_run(label+"  ").bold=True;p.add_run(text);return p
def note(d,t):
    p=d.add_paragraph();p.paragraph_format.space_after=Pt(7);p.paragraph_format.space_before=Pt(2);p.paragraph_format.keep_together=True
    r=p.add_run(t);r.font.size=Pt(10);r.italic=True
def caption(d,t):
    p=d.add_paragraph(style="Caption");p.add_run(t).bold=True
def figure(d,num,text,alt):
    from io import BytesIO
    from PIL import Image
    caption(d,f"Figure {num}. {text}");buf=BytesIO()
    with Image.open(FIG/f"Figure {num}.tiff") as im: im.save(buf,format="PNG")
    p=d.add_paragraph();p.paragraph_format.space_after=Pt(0);p.paragraph_format.keep_with_next=True
    shape=p.add_run().add_picture(buf,width=Inches(6.38));shape._inline.docPr.set("descr",alt)
def table(d,cols,rows,widths):
    t=d.add_table(rows=1,cols=len(cols));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for col,w in zip(t.columns,widths):col.width=Inches(w)
    for ix,values in enumerate([cols]+list(rows)):
        row=t.rows[0] if ix==0 else t.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if not ix: row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for j,(cell,txt,w) in enumerate(zip(row.cells,values,widths)):
            cell.width=Inches(w);p=cell.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.04
            p.paragraph_format.keep_with_next=True
            r=p.add_run(str(txt));r.font.size=Pt(10);r.bold=ix==0
            if ix==0:
                shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"EAF0F2");cell._tc.get_or_add_tcPr().append(shade)
    edges=OxmlElement("w:tblBorders")
    for edge in ("top","bottom","insideH"):
        line=OxmlElement("w:"+edge);line.set(qn("w:val"),"single");line.set(qn("w:sz"),"4");line.set(qn("w:color"),"B9C2C5");edges.append(line)
    t._tbl.tblPr.append(edges)


def manuscript():
    d=docbase();d.add_paragraph(TITLE,"Title");h(d,"Abstract");para(d,ABSTRACT)
    meta(d,"Keywords",KEYWORDS);meta(d,"JEL classification",JEL)
    h(d,"Introduction")
    para(d,"A rural household that bought no computer last year may already own one. Two households that each bought a handset may have spent quite different amounts. An ownership rate misses the second difference, while total expenditure combines both. For a retailer or a researcher studying access to devices, the distinction matters. One market may have relatively few purchasing households. In another, buyers may acquire similar numbers of units but choose goods with different expenditure per unit.")
    para(d,"Indian research has documented changes in durable ownership across economic groups and differences in digital access across locations (Guha & Mukerji, 2021; Ravi & Penumarty, 2025). Research on fuel consumption in rural India illustrates why participation and quantity can respond differently to household characteristics (Daripa & Dinda, 2024). We bring these questions together for handset, computer and audio acquisitions. We ask where the urban–rural spending difference arises and whether the answer changes across products.")
    para(d,"Our contribution is to estimate spending margins on a common national household base, including non-buyers. For the two categories with recorded quantities, we separate the number of units acquired from their average unit value. We report uncertainty for the contributions and examine whether their ordering depends on second-hand purchases or any one state. A separate model assesses household economic position and benchmarks spending predictions.")
    h(d,"Data and methodology")
    sub(d,"Households, devices and economic position")
    para(d,"The National Statistical Office’s Household Consumption Expenditure Survey (HCES) 2022–23 sampled 261,746 households, comprising 155,014 rural and 106,732 urban households. The durable-goods schedule records first-hand and second-hand acquisitions over the 365 days preceding interview. We sum their expenditure and exclude repair and maintenance payments. All amounts are in nominal survey-year rupees. The sample contains 92,443 households reporting positive acquisitions in at least one study category (Ministry of Statistics and Programme Implementation, 2024).")
    para(d,"We use three questionnaire items. Item 623 identifies mobile handsets, including handsets other than smartphones. Item 622 covers computers, laptops, tablets, peripherals and software. Item 035 groups headphones, earphones, Bluetooth devices and speakers. Item 035 has no acquisition count. Items 622 and 623 record counts and values for new and used acquisitions. In each of these two categories every household with positive spending has a positive count, and every positive count has positive spending. We compare the recorded units within each category.")
    para(d,"For an economic ranking, we subtract the device basket’s own recorded contribution, converted to a 30-day per-person amount, from monthly per capita consumption expenditure (MPCE). A large device purchase can otherwise raise the household’s rank through the expenditure being studied. We form national household-weighted fifths of adjusted MPCE. The unadjusted reconstruction reproduces published rural and urban monthly per capita means to two decimals (₹3,773.05 and ₹6,458.69). These checks verify the spending base independently of the device results.")
    sub(d,"Accounting for the gap")
    para(d,"For each sector let p be the weighted proportion of households buying and m the weighted mean expenditure among buyers. Per-household expenditure is p × m. We split the urban-minus-rural gap into the purchase contribution (pᵤ − pᵣ)(mᵤ + mᵣ)/2 and the buyer-outlay contribution (mᵤ − mᵣ)(pᵤ + pᵣ)/2. The terms sum to the observed gap and assign equal weight to each order of substitution, following symmetric rate decomposition (Kitagawa, 1955).")
    para(d,"With unit counts, let q be weighted units per buyer and v be weighted expenditure divided by weighted units. Sector expenditure then equals p × q × v. Starting from the rural factors, we replace each with its urban counterpart. For each factor we average its incremental contribution across all six possible orders (Shorrocks, 2013). Both decompositions reproduce the same total. Interactions are allocated across different numbers of factors, so the components of the two decompositions need not match individually.")
    sub(d,"Survey inference and predictive validation")
    para(d,"We use the released household multipliers. Taylor linearisation combines the joint influence of the factors before aggregation to first-stage units within state, sector, stratum and sub-stratum. For singleton strata we centre the unit contribution on the overall sampling-unit mean. The confidence intervals use a normal approximation. For predictive validation, each first-stage unit appears in one of five test folds, with zero overlap between training and test units within a fold. All scores use test-household survey weights. The same buyer records enter each conditional-model comparison, so differences in the test population cannot explain their ranking.")
    h(d,"Results and discussion")
    sub(d,"The rural–urban gap changes character across products")
    para(d,"Table 1 gives the underlying purchase rates and outlays. In the handset market, the urban purchase rate exceeded the rural rate by 1.54 percentage points, and urban buyers spent about ₹4,901 more across the year. For the computer category, urban purchasing was over three times as frequent. Average expenditure among the small fraction of households buying from that category was similar in the two sectors.")
    caption(d,"Table 1. Annual acquisition in rural and urban households")
    table(d,["Category","Rural buyers, n","Urban buyers, n","Rural buying (%)","Urban buying (%)","Rural outlay per buyer (₹)","Urban outlay per buyer (₹)"],
          [[cats[c],f"{r.g0_buyers:,}",f"{r.g1_buyers:,}",f"{100*r.g0_p:.2f}",f"{100*r.g1_p:.2f}",f"{r.g0_m:,.0f}",f"{r.g1_m:,.0f}"] for c,r in gap.loc[list(cats)].iterrows()],
          [1.46,.68,.68,.78,.78,1.00,1.00])
    note(d,"Source: Authors’ calculations from HCES 2022–23. Counts are unweighted households. Rates and outlays are survey-weighted. Basket buyers can purchase in several categories.")
    figure(d,1,"Participation and outlay contributions to the urban–rural gap","Four category rows compare urban–rural rupee contributions from participation and buyer outlay, with survey-design intervals.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Points show rupees per household, including non-buyers. Whiskers give approximate 95% design-based confidence intervals.")
    para(d,"Figure 1 puts both margins in rupees per household. Handset buyer outlay contributed ₹569 of the ₹754 gap (75.5 per cent), exceeding the participation contribution by ₹384 (95 per cent confidence interval [CI] ₹259 to ₹510). For the computer category, participation contributed ₹163 of ₹166 (98.6 per cent) and exceeded buyer outlay by ₹161 (CI ₹85 to ₹238). In audio, outlay contributed ₹78 of the ₹122 gap. Basket participation counts each buying household once, so individual product participation components do not add to the basket component.")
    sub(d,"What unit counts add to the spending comparison")
    para(d,"Table 2 separates the quantity acquired by a buyer from expenditure per recorded unit. Rural and urban handset buyers acquired about 1.04 units each. Urban households nevertheless spent about ₹4,726 more per recorded handset. For computers, both sectors averaged about 1.07 units per buyer. The computer item encompasses heterogeneous goods, making its mean unit value sensitive to the mix of equipment, peripherals and software.")
    caption(d,"Table 2. Quantities and unit values for categories with recorded counts")
    table(d,["Category","Rural units per buyer","Urban units per buyer","Rural ₹ per unit","Urban ₹ per unit"],
          [[cats[c],f"{part.iloc[1].rural:.3f}",f"{part.iloc[1].urban:.3f}",f"{part.iloc[2].rural:,.0f}",f"{part.iloc[2].urban:,.0f}"] for c in ["mobile","computer"] for part in [unit.query("category == @c and acquisitions == 'all'")]],
          [1.82,1.08,1.08,1.2,1.2])
    note(d,"Source: Authors’ calculations from HCES 2022–23. Unit value divides total weighted acquisition expenditure by total weighted units. It covers the mix of goods actually bought.")
    figure(d,2,"Three contributions to spending per household","For handsets, the unit-value contribution dominates. For computers, participation dominates. The separate horizontal axes use different rupee ranges.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Points are six-order Shapley allocations with 95% design-based intervals. Panels have different rupee scales.")
    para(d,"For handsets, expenditure per unit accounted for ₹573 (CI ₹495 to ₹650), or 75.9 per cent of the gap. Units per buyer contributed −₹3 (CI −₹18 to ₹12). For computers, participation contributed ₹163 (CI ₹119 to ₹208), while expenditure per unit contributed ₹2 (CI −₹51 to ₹55). The small estimates for unit counts and their intervals are visible in Figure 2. An urban–rural difference in unit value can reflect model, quality, condition, seller or quantity mix. An identical-product price premium cannot be identified from these records.")
    para(d,"A fixed order assigns all interactions to whichever factor is changed later. Table 3 quantifies how much this choice matters for the handset result. Two analysts using identical households could assign between ₹534 and ₹611 to unit value simply by adopting different replacement orders. The symmetric estimate assigns ₹573 and is invariant to the ordering chosen for the calculation. Even the lowest unit-value allocation exceeds the largest participation allocation. The identity therefore supports the same substantive interpretation under every ordering.")
    caption(d,"Table 3. Handset gap allocated under alternative substitution orders")
    levels=unit.query("category == 'mobile' and acquisitions == 'all'")
    factors=["Purchase participation","Units per buyer","Expenditure per unit"]
    allocations=[]
    for order in permutations(range(3)):
        x=levels.rural.to_numpy().copy()
        row=np.empty(3)
        for i in order:
            before=x.prod()
            x[i]=levels.urban.iloc[i]
            row[i]=x.prod()-before
        allocations.append(row)
    ordered=np.array(allocations)
    np.testing.assert_allclose(ordered.mean(axis=0),levels.contribution)
    table(d,["Factor","Minimum across orders (₹)","Maximum across orders (₹)","Six-order mean (₹)"],
          [[factor,f"{ordered[:,i].min():.2f}",f"{ordered[:,i].max():.2f}",f"{ordered[:,i].mean():.2f}"] for i,factor in enumerate(factors)],
          [1.94,1.47,1.47,1.50])
    note(d,"Source: Authors’ calculations from HCES 2022–23. Each of the six orders reproduces the same ₹754.33 total. The range measures dependence on the allocation rule, not sampling uncertainty.")
    sub(d,"Does the result depend on used devices or a particular state?")
    para(d,"A difference in the mix of new and used devices could generate a unit-value gap even if households paid similar amounts for new devices. Table 4 repeats the allocation using only first-hand counts and expenditure. Participation is redefined as the purchase of at least one first-hand unit. The reference changes in both sectors, so a first-hand contribution can exceed its all-acquisitions counterpart.")
    para(d,"Unit value accounts for ₹551 of the first-hand handset gap (72.5 per cent, compared with 75.9 per cent when used handsets are included). Participation accounts for ₹164 of the first-hand computer gap (99.5 per cent). Thus, excluding second-hand transactions preserves the largest component in each category.")
    caption(d,"Table 4. Spending-gap contributions with and without second-hand acquisitions")
    rows=[]
    for c, short in [("mobile","Handsets"),("computer","Computer category")]:
        for code,scope in [("all","All"),("first-hand","First-hand")]:
            g=unit.query("category == @c and acquisitions == @code").set_index("factor")
            rows.append([short,scope,f"{g.gap.iloc[0]:.1f}",*[f"{g.loc[k,'contribution']:.1f}" for k in ("purchase participation","units per buyer","expenditure per unit")]])
    table(d,["Category","Purchases","Gap (₹)","Buying (₹)","Units per buyer (₹)","Expenditure per unit (₹)"],rows,[1.38,.85,.69,.81,1.18,1.47])
    note(d,"Source: Authors’ calculations from HCES 2022–23. Amounts are urban minus rural, in rupees per household. Columns may differ from the total by rounding. The replication file includes intervals for every component.")
    figure(d,3,"Geographic sensitivity of the participation share","The minimum and maximum participation shares from 36 leave-one-state-or-territory-out calculations remain below 50 per cent for handsets and above 50 per cent for computers.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Diamonds show full-sample two-factor participation shares. Horizontal lines show omission ranges across 36 refits. The dashed line marks 50%.")
    para(d,"Figure 3 tests whether a single state or union territory determines the result. The handset participation share stays below one-third in all 36 omissions. For computers it stays above 87 per cent. A maximum above 100 per cent means that the buyer-outlay component offsets part of the gap in that refit. These are geographic sensitivity ranges. Sampling uncertainty is shown in Figure 1.")
    sub(d,"Economic position and the performance of the spending model")
    para(d,"Across the highest and lowest adjusted-consumption fifths, the annual basket gap was ₹2,802 per household. Purchase participation accounted for ₹981 and spending among buyers for ₹1,820, rounded independently. Only eight households in the lowest fifth bought a computer-category item. We withhold that fifth-to-fifth category comparison under the analysis rule requiring at least 100 sample buyers in each group.")
    para(d,"We fit a survey-weighted logit for any basket acquisition and a Gamma generalised linear model with log link for expenditure conditional on purchase. Their predictions multiply to expected basket expenditure, including zeros. The specification includes log adjusted MPCE, log household size, residence, state effects, household type, social group and the head’s age group, sex and education. Complete covariates were available for 260,510 households including 91,961 buyers. The Gamma mean is estimated directly on the rupee scale (Manning & Mullahy, 2001).")
    para(d,"The average elasticity of expected expenditure with respect to adjusted MPCE was 1.74 (CI 1.66 to 1.81): 0.75 through purchase participation and 0.98 through buyer expenditure. Capping buyer spending at its 99th percentile yielded 1.66. Retaining device spending inside the consumption measure yielded 2.13. The crude urban basket advantage was ₹1,042, while standardising residence over the model covariates gave −₹154 (CI −₹252 to −₹56). The two estimates answer different questions about the households being compared.")
    figure(d,4,"Held-out prediction of annual basket spending among buyers","Six models ordered by survey-weighted mean absolute error among buyers. Logit plus Gamma leads at ₹5,141.76, followed by gradient boosting at ₹5,147.62.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. All six conditional models use the same five held-out groups of sampling units. Lower mean absolute error indicates smaller average rupee error.")
    para(d,"We focus on buyer absolute error because it expresses average absolute forecast loss in rupees, and report its scope explicitly. In Figure 4, logit + Gamma had the lowest pooled buyer error, by ₹111.87 versus logit + log-normal and ₹5.86 versus boosting. It beat the log-normal model in all five folds and boosting in four. The small lead over boosting is descriptive. For all-household spending, boosting achieved lower absolute error (₹2,282.28 versus ₹2,310.92). Direct Tweedie regression yields an unconditional mean and has no conditional buyer prediction in this comparison.")
    sub(d,"How consistent is the buyer-spending advantage?")
    para(d,"A low pooled error could be driven by one favourable test fold. Table 5 compares Gamma with every competing model that produces a conditional spending estimate. For each alternative it reports the reduction in mean absolute error (MAE) in rupees, the percentage relative to the alternative’s MAE, and the number of test folds in which Gamma led.")
    caption(d,"Table 5. Reduction in buyer-spending MAE with logit + Gamma")
    alternatives=[k for k in buyer.index if k!="logit_gamma"]
    rows=[]
    for key in alternatives:
        gain=buyer[key]-buyer.logit_gamma
        rows.append([names[key],f"{gain:,.2f}",f"{100*gain/buyer[key]:.2f}",f"{(fold_mae.logit_gamma<fold_mae[key]).sum()} of 5"])
    table(d,["Comparator","Lower MAE (₹)","Reduction (%)","Folds favouring Gamma"],rows,[2.35,1.2,1.12,1.71])
    note(d,"Source: Authors’ calculations from five held-out folds of HCES 2022–23. Absolute and percentage reductions use pooled survey-weighted errors. Each fold count gives equal weight to the five comparisons.")
    para(d,"Figure 5 shows the two comparisons most relevant to model choice. Advantages over log-normal are consistent across folds. Against boosting, the pooled reduction is roughly one-tenth of one per cent and one fold favours boosting. The folds share training observations, so the win count is descriptive and does not supply a significance test. For a firm estimating total market expenditure across buyers and non-buyers, the all-household benchmark is the relevant one.")
    para(d,"The choice of benchmark changes the practical reading of the result. Moving from a single average for buyers to Gamma reduces absolute error by about ₹499 per buyer. Moving from boosted trees to Gamma reduces it by about ₹6. A business already using a flexible forecasting model would see much less improvement on this measure than one budgeting from a single average.")
    figure(d,5,"Paired fold comparisons against log-normal and boosted spending models","Gamma has lower buyer error than log-normal in all five folds and lower error than boosting in folds two to five. Negative values favour the comparator.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Positive differences favour Gamma. Each point compares models on the same buyers in the same held-out fold.")
    sub(d,"Which part of the model accounts for the improvement?")
    para(d,"The Gamma and log-normal specifications use the same logit purchase equation, predictors and held-out observations. The log-normal model transforms the positive outcome and applies a training-weighted smearing correction when converting back to rupees. Table 6 isolates the choice of positive-spending equation. Root mean squared error (RMSE) gives greater weight to large misses than MAE. Both criteria favour Gamma in this matched comparison, among buyers and after purchase probabilities are included for all households.")
    caption(d,"Table 6. Matched spending equations under two loss functions")
    results=model.pivot(index=["target","metric"],columns="model",values="value")
    rows=[]
    for target,population in [("positive_spending","Buying households"),("expected_spending","All households")]:
        for metric in ("mae","rmse"):
            scored=results.loc[(target,metric)]
            rows.append([population,metric.upper(),f"{scored.logit_gamma:,.2f}",f"{scored.logit_lognormal:,.2f}",
                         f"{scored.logit_lognormal-scored.logit_gamma:,.2f}"])
    table(d,["Population","Loss","Logit + Gamma (₹)","Logit + log-normal (₹)","Reduction with Gamma (₹)"],rows,[1.48,.60,1.28,1.55,1.47])
    note(d,"Source: Authors’ calculations from HCES 2022–23. All comparisons use pooled survey-weighted out-of-fold predictions. Improvements here are relative to the log-normal specification.")
    sub(d,"Forecasting spending for market segments")
    para(d,"For each test household, we compare the two-part forecast with the national mean from its training fold. Table 7 reports two market gaps. Figure 6 shows predicted minus observed average spending for both sectors and all five consumption groups, using identical test households and survey weights.")
    caption(d,"Table 7. Held-out gaps in mean annual spending (₹ per household)")
    scores=segments.set_index("group")
    rows=[]
    for hi,lo,label in [("Urban","Rural","Urban minus rural"),("Q5","Q1","Highest minus lowest fifth")]:
        diff=scores.loc[hi,["observed","national_prediction","gamma_prediction"]]-scores.loc[lo,["observed","national_prediction","gamma_prediction"]]
        rows.append([label,*[f"{value:,.2f}" for value in diff]])
    table(d,["Group contrast","Observed gap","National-mean forecast","Logit + Gamma forecast"],rows,[2.0,1.10,1.63,1.65])
    note(d,"Source: Authors’ calculations from HCES 2022–23. The national mean varies slightly by training fold. Each gap is the difference between two weighted group means. A forecast can recover their ordering and still overestimate the size of the gap.")
    figure(d,6,"Held-out errors in sector and consumption-group means","Logit plus Gamma is closer to the observed average spending than the national-mean forecast in both sectors and every consumption fifth. Negative errors are underpredictions.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Zero denotes an exact match to the observed group mean. The two sector groups and the five consumption groups are separate partitions of the same sample.")
    para(d,"For rural households, the model’s average prediction exceeded observed annual spending by ₹0.16, compared with ₹325.23 for the national-mean forecast. For the highest consumption fifth, the model overpredicted by ₹132.83, while the national benchmark underpredicted by ₹1,817.59. This improvement concerns the group budget. Overprediction for some households can offset underprediction for others. The buyer-level errors in Figure 4 remain important for individual forecasting.")
    sub(d,"Robustness and economic interpretation")
    para(d,"Economic rank reveals another distinction between the two markets. We rank households by adjusted MPCE and compute the concentration index as twice the weighted covariance of spending with fractional rank, divided by mean spending. A positive value indicates that expenditure is concentrated towards the top of the ranking. The computer-category index was 0.79 (95 per cent CI 0.74 to 0.83), against 0.33 (0.31 to 0.34) for handsets. This uses the whole ranked sample, including zeros, and complements the suppressed computer comparison between extreme fifths. It describes inequality in the flow of purchases.")
    para(d,"Table 8 shows what the two-part specification adds to a single consumption elasticity. In the computer category, most of the modelled spending gradient across living standards operates through the probability of buying. The audio gradient is divided more evenly between purchasing and spending among buyers.")
    caption(d,"Table 8. Elasticity of expected spending with respect to adjusted consumption")
    rows=[]
    for c in ("mobile","computer","audio"):
        r=category_models.loc[c+" (all households)"]
        rows.append([cats[c],f"{int(r.buyers):,}",f"{r.elast_participation:.2f}",f"{r.elast_intensity:.2f}",f"{r.elast_overall:.2f} ({r.elast_overall_lo:.2f}–{r.elast_overall_hi:.2f})"])
    table(d,["Category","Buyers, n","Purchase elasticity","Buyer-outlay elasticity","Total elasticity (95% CI)"],rows,[1.63,.75,1.02,1.24,1.74])
    note(d,"Source: Authors’ calculations from HCES 2022–23. Each product-specific model uses 260,510 complete household records. Component elasticities sum to the total before rounding.")
    para(d,"Figure 7 shows why the definition of living standards matters. Leaving the device basket in MPCE raises the estimated elasticity from 1.74 to 2.13, since part of the outcome also enters the regressor. Removing it avoids that mechanical overlap. The remaining positive gradient persists when buyer outlays are capped, free-device recipients are excluded, or the consumption term is allowed to curve. This sensitivity check supports the direction of the association. Identifying an income effect would require a different research design.")
    figure(d,7,"Sensitivity of the economic gradient to the consumption measure and model specification","All eight specifications give a positive elasticity above one. Leaving the device basket in the consumption measure yields 2.13, compared with 1.74 for adjusted consumption.")
    note(d,"Source: Authors’ calculations from HCES 2022–23. Whiskers show design-based 95% confidence intervals. The capped specification limits buyer spending at its 99th percentile.")
    para(d,"The models serve a separate purpose from this distributional accounting. Logit + Gamma provides an interpretable consumption gradient and competitive positive-spending errors. In the lowest and highest tenths of held-out predicted risk, it overpredicted purchase participation by 2.97 and 3.80 percentage points, respectively. Those deviations matter if a retailer uses household scores as absolute purchase probabilities. The survey decomposition directly recovers the observed difference in spending without depending on a classifier’s threshold or its calibration.")
    para(d,"These findings suggest different follow-up measurements. A retailer studying handsets could compare units, model specifications, new or used condition and transaction values in its own sales records. That would distinguish product mix from a difference in the price of the same item. For computers, the larger margin is whether a household made any purchase during the year. A market study could measure replacement cycles, access to stock and fulfilment costs before testing a distribution or financing change. The survey does not identify which of these explanations is responsible.")
    sub(d,"Limits of inference")
    para(d,"Acquisitions are recalled over a year. A household can own a functioning device while recording no purchase. The computer category had only 1,113 sampled buyers, and the audio category has no count with which to separate quantity from unit value. The analysis uses a single cross-section and nominal rupees. Differences in local prices and unmeasured household characteristics may enter the sector contrasts. Brand shipment shares and contemporary retail quotes cannot be matched to individual purchases in this survey. A second-wave replication should harmonise the item definitions and apply the later survey’s own weights before comparing the spending margins.")
    h(d,"Conclusion")
    para(d,"In 2022–23 rural and urban handset buyers acquired nearly identical numbers of units. Expenditure per unit explained most of their households’ spending gap. For computers, purchase participation accounted for nearly the entire gap. First-hand purchases yielded the same ordering. These findings motivate two distinct investigations: handset product mix and the circumstances under which households buy a computer.")

    h(d,"Data availability")
    para(d,"Anonymised HCES 2022–23 unit-level files, questionnaires and item dictionaries are available through the Ministry of Statistics and Programme Implementation’s National Data Archive, catalogue 224. The unit-value analysis uses item-level first-hand and second-hand acquisition counts and values. The accompanying replication materials include the code for the three-factor allocation and the table of estimates and design-based intervals for both acquisition definitions.")
    para(d,"To reproduce the unit-value estimates, the supplement’s Python script reads levels 01 and 13 from the official CSV archive. It verifies the household identifiers, positive counts for buyers and exact agreement with the independently calculated spending gap. The supplement also provides fold-level weights and expenditure totals, allowing readers to reconstruct the national-mean forecasts in Table 7 without access to individual household predictions.")
    h(d,"Funding");para(d,"This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.")
    h(d,"Use of generative artificial intelligence")
    para(d,"OpenAI Codex assisted with drafting and formatting the manuscript, writing analysis and plotting code, and checking calculations against the survey-derived tables.")
    h(d,"Declaration of conflicting interests");para(d,"The authors declare that there is no conflict of interest.")
    h(d,"References")
    refs=[
        ("Daripa, S., & Dinda, S. (2024). Stage-based non-price determinants of fuel choice and its consumption decision of households in rural India. ","The Indian Economic Journal, 72","(5), 869–884. https://doi.org/10.1177/00194662241238589"),
        ("Guha, A., & Mukerji, M. (2021). Determinants of digital divide using demand-supply framework: Evidence from India. ","Australasian Journal of Information Systems, 25",". https://doi.org/10.3127/ajis.v25i0.3029"),
        ("Kitagawa, E. M. (1955). Components of a difference between two rates. ","Journal of the American Statistical Association, 50","(272), 1168–1194. https://doi.org/10.1080/01621459.1955.10501299"),
        ("Manning, W. G., & Mullahy, J. (2001). Estimating log models: To transform or not to transform? ","Journal of Health Economics, 20","(4), 461–494. https://doi.org/10.1016/S0167-6296(01)00086-8"),
        ("Ministry of Statistics and Programme Implementation. (2024). ","Household Consumption Expenditure Survey: 2022–23"," [Data set]. National Data Archive. https://microdata.gov.in/NADA/index.php/catalog/224"),
        ("Ravi, S., & Penumarty, S. (2025). ","Changes in durable goods ownership in India: Analysis of the Household Consumption Expenditure Survey 2011–12 and 2023–24"," (Working Paper No. 40/2025). Economic Advisory Council to the Prime Minister. https://eacpm.gov.in/reports/changes-in-durable-goods-ownership-in-india/"),
        ("Shorrocks, A. F. (2013). Decomposition procedures for distributional analysis: A unified framework based on the Shapley value. ","The Journal of Economic Inequality, 11","(1), 99–126. https://doi.org/10.1007/s10888-011-9214-z")]
    for first,italic,last in refs:
        p=d.add_paragraph();p.paragraph_format.left_indent=Inches(.25);p.paragraph_format.first_line_indent=Inches(-.25)
        p.paragraph_format.keep_together=True
        p.add_run(first);p.add_run(italic).italic=True;p.add_run(last)
    d.save(OUT/"Device expenditure - anonymous manuscript.docx")


def title_page():
    d=docbase();d.add_paragraph(TITLE,"Title")
    meta(d,"Article type","Research article, The Indian Economic Journal")
    h(d,"Authors")
    para(d,"Rajath V Shanbhogue¹, Siddhanth K Jain¹ and Nandini B²")
    para(d,"¹ Department of Computer Science and Engineering (Data Science), RV College of Engineering, Bengaluru, India")
    para(d,"² Department of Industrial Engineering and Management, RV College of Engineering, Bengaluru, India")
    meta(d,"Institutional address","RV Vidyaniketan Post, Mysuru Road, Bengaluru 560059, Karnataka, India")
    meta(d,"Corresponding author","Nandini B, Department of Industrial Engineering and Management, RV College of Engineering, RV Vidyaniketan Post, Mysuru Road, Bengaluru 560059, Karnataka, India. Email: nandinibiem@rvce.edu.in")
    meta(d,"Student author emails","Rajath V Shanbhogue, rajathvs.cd24@rvce.edu.in\nSiddhanth K Jain, siddhanthkjain.cd24@rvce.edu.in")
    h(d,"Abstract");para(d,ABSTRACT);meta(d,"Keywords",KEYWORDS);meta(d,"JEL classification",JEL)
    h(d,"Acknowledgements");para(d,"The authors acknowledge the National Statistical Office for the survey data and the Department of Industrial Engineering and Management at RV College of Engineering for guidance.")
    d.save(OUT/"Device expenditure - author title page.docx")


def supplement():
    """Bundle non-identifying evidence, including the full validation scorecard."""
    tables = [
        "T01_sample_flow", "T02_validation_national", "T03_groups", "T04_categories",
        "T09_two_part_effects", "T09b_category_models", "T11_sensitivity", "T13_concentration",
        "T15_spending_gap", "T15_model_comparison", "T15b_model_comparison_folds",
        "T15c_fold_provenance", "T15d_model_specs", "T15e_oof_calibration", "T15f_oof_subgroups", "T16_unit_gap", "T17_segment_benchmark", "T17b_segment_fold_totals"]
    instructions = """# Replication materials

The tables are aggregate estimates from India's Household Consumption Expenditure Survey 2022–23. Table T16 contains all twelve three-factor estimates, their sector inputs and survey-design confidence intervals. The tables T15_model_comparison and T15b contain the full pooled and fold-specific scorecards for all evaluated targets, including the outcomes on which other models ranked first. Missing scores correspond to outputs a model did not produce.

## Reproduce the new three-factor analysis from the official data

1. Obtain the 2022–23 CSV archive from the National Data Archive, catalogue 224, https://microdata.gov.in/NADA/index.php/catalog/224. Retain the original ZIP, which contains the household roster in level 01 and durable-goods records in level 13.
2. Extract this supplement. Use Python 3 with NumPy and pandas installed. Run the following from the extracted directory, substituting the path to the official archive.

    python3 code/12_unit_gap.py --raw-csv /path/to/CSV_data_HH_Cons_exp_22_23.zip --output reproduced.csv

3. Compare reproduced.csv with outputs/tables/T16_unit_gap.csv. Item 623 covers handsets and 622 covers computers and related goods. Level 13 columns 3 and 7 supply first-hand and second-hand units, and columns 5 and 8 supply their corresponding expenditure. The unit of the allocation is the annual rupee difference per household. The script checks household identifiers, matching, quantities, additivity, and agreement with the independent two-factor total in T15_spending_gap.csv.

## Figures and model validation

The seven TIFF figures are included in artwork. The figure source data are T15_spending_gap (Figures 1 and 3), T16_unit_gap (Figure 2), T15_model_comparison (Figure 4) and T15b_model_comparison_folds (Figure 5), T17_segment_benchmark (Figure 6) and T11_sensitivity (Figure 7). T15c records the split and sample counts, T15d the model specifications, and T15e held-out calibration. T17 uses the same five folds to compare held-out group mean errors against a national-mean forecast, with rural, urban and all five consumption fifths included. T17b gives the held-out weight and weighted expenditure by fold and group. To reproduce the national benchmark for a test fold, sum expenditure across the other four folds and divide by their summed weights, using just one partition (sector or quintile). For each group, average its five fold forecasts with its test-fold weights. The Gamma side of Figure 6 is the independently archived predicted mean in T15f. The supplied model scorecards are saved results; the raw-archive command above rebuilds the unit-value analysis. No household microdata or author contact details are included.
"""
    with ZipFile(OUT/"Device expenditure - replication supplement.zip","w",compression=ZIP_DEFLATED) as archive:
        archive.writestr("README.md",instructions)
        for name in ["12_unit_gap.py","survey.py"]:
            archive.write(ROOT/"code"/name, "code/"+name)
        for stem in tables:
            path=TABLES/(stem+".csv")
            archive.write(path,"outputs/tables/"+path.name)
        for path in sorted(FIG.glob("Figure *.tiff")):
            archive.write(path,"artwork/"+path.name)


if __name__ == "__main__":
    figures();manuscript();title_page();supplement()
