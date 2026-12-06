"""Extend the saved, author-edited IEJ manuscript with two reproducible robustness analyses."""
from pathlib import Path
from shutil import copy2
from zipfile import ZipFile, ZIP_DEFLATED

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.shared import Pt
from matplotlib.ticker import FuncFormatter

import build_economic_journal as base

SOURCE = base.OUT
OUTPUT = SOURCE.parent / "Extended manuscript"
ARTWORK = OUTPUT / "artwork"
FILE = "Device expenditure - anonymous manuscript"
TITLE_PAGE = "Device expenditure - author title page.docx"
SUPPLEMENT = "Device expenditure - replication supplement.zip"
CSV = base.TABLES
BASELINE = "logit_gamma"
models = pd.read_csv(CSV / "T18_buyer_holdout.csv").set_index("model").sort_values("mae")
caps = pd.read_csv(CSV / "T19_unit_value_tail.csv")
design = pd.read_csv(CSV / "T18b_holdout_design.csv").iloc[0]
rules = ["Uncapped", "99th", "95th"]
categories = {"mobile": "Handsets", "computer": "Computers¹"}
ink, teal, muted = "#263840", "#155971", "#63757d"


def chart_file(fig, number):
    fig.savefig(ARTWORK / f"Figure {number}.tiff", dpi=320, facecolor="white",
                pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def draw():
    other = models.drop(BASELINE)
    fig, ax = plt.subplots(figsize=(6.55, 3.01))
    fig.subplots_adjust(left=.345, right=.967, bottom=.22, top=.94)
    ax.axvline(0, color=ink, ls="--", lw=.85)
    ax.set_xlim(-57, 610)
    for i, (_, row) in enumerate(other.iterrows()):
        color = teal if row.lo > 0 else muted
        ax.errorbar(row.gain, i, xerr=[[row.gain-row.lo], [row.hi-row.gain]], marker="o", ms=5.4,
                    ecolor=color, color=color, mfc=color if row.lo > 0 else "white", capsize=3, lw=1.4)
    ax.set_ylim(len(other)-.5, -.5)
    ax.set_yticks(range(len(other)), [base.names[k] for k in other.index])
    ax.tick_params(axis="y", length=0, pad=6)
    ax.set_xticks([0, 150, 300, 450, 600])
    ax.grid(axis="x", color="#d9e1e4", lw=.55)
    ax.set_xlabel("Comparator MAE minus Logit + Gamma MAE (₹ per buyer)")
    chart_file(fig, 8)

    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(6.55, 3.15))
    fig.subplots_adjust(left=.092, right=.975, bottom=.20, top=.85, wspace=.24)
    for ax, category, factor, title in zip(axes, categories,
                                    ["expenditure per unit", "purchase participation"],
                                    ["Handsets · unit value", "Computer goods · participation"]):
        series = caps[(caps.category == category) & (caps.factor == factor)].set_index("cap_rule").loc[rules]
        vals = series.share_pct.to_numpy()
        ax.plot(range(3), vals, color=teal, marker="o", markersize=5.5, lw=1.65)
        for i, val in enumerate(vals):
            ax.annotate(f"{val:.1f}%", (i, val), xytext=(0, 8 if val < 100 else -15),
                        textcoords="offset points", ha="center", color=ink, fontsize=9)
        ax.axhline(100, color=muted, ls="--", lw=.8)
        ax.grid(axis="y", color="#dce2e4", lw=.55)
        ax.set_xlim(-.36, 2.38)
        ax.set_ylim(60, 110)
        ax.set_xticks([0, 1, 2], ["No cap", "99th", "95th"])
        ax.set_title(title, fontsize=10, color=ink, loc="center")
        ax.set_xlabel("Unit-value cap (percentile)", fontsize=8.6)
        ax.tick_params(length=0)
    axes[0].set_yticks([60, 70, 80, 90, 100, 110])
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda val, pos: f"{val:.0f}%"))
    chart_file(fig, 9)


def appendix_heading(doc, text):
    p = base.h(doc, text)
    p.paragraph_format.page_break_before = True


def appendix_a(doc):
    appendix_heading(doc, "Appendix A. How much does the choice of spending model matter?")
    base.para(doc, f"From the 2022–23 survey, we selected 30% of primary sampling units at random for a second test. All households in a selected unit went into the test set. Each model was fitted to the other {design.train_households:,} households using the original specifications. Among {design.test_buyers:,} held-out buyers in a test sample covering {design.test_psus:,} clusters, how closely did each forecast match annual spending on device acquisitions?")
    base.caption(doc, "Table 9. Prediction error among buying households on the additional split")
    rows = []
    for k, r in models.iterrows():
        rows.append([base.names[k], f"{r.mae:,.2f}", "—" if k == BASELINE else f"{r.gamma_closer_pct:.1f}%"])
    base.table(doc, ["Model", "Mean absolute error (₹)", "Buyers closer with Gamma"], rows, [2.62, 1.65, 2.11])
    base.note(doc, "Source: Authors’ calculations from HCES 2022–23. Both columns use household survey weights. The final column compares two forecasts for each buyer. The dash identifies the reference model.")
    base.figure(doc, 8, "Paired differences in absolute error on the additional split",
                "Paired error differences and pointwise 95% intervals for five alternatives. The intervals for quadratic Gamma and gradient boosting cross zero.")
    base.note(doc, "Source: Authors’ calculations from HCES 2022–23. Positive values favour Logit + Gamma. Bars are pointwise 95% intervals from paired household errors, clustered by survey unit within strata and conditional on these fitted models.")
    ln = models.loc["logit_lognormal"]
    gb = models.loc["gradient_boosted_two_part"]
    base.para(doc, f"Gamma reduced average absolute error by ₹{ln.gain:.0f} relative to log-normal regression (95% interval ₹{ln.lo:.0f} to ₹{ln.hi:.0f}), yet gave the closer estimate for only {ln.gamma_closer_pct:.1f}% of weighted buyers. Its gains on some households therefore outweighed its losses on others. Against boosting, the average advantage was ₹{gb.gain:.0f} (₹−{abs(gb.lo):.0f} to ₹{gb.hi:.0f}). That comparison supports similar forecasting performance. The estimates describe buyers in one survey wave and the intervals exclude variation from refitting on other splits.")

    cell = models.loc["cell_means"]
    all_mae = base.model.query("target == 'expected_spending' and metric == 'mae'").set_index("model").value
    base.para(doc, f"For a retailer with a known buyer, a state–sector–consumption-group average provides a simple forecast. Gamma reduced error against this benchmark by ₹{cell.gain:.0f} per buyer (95% interval ₹{cell.lo:.0f} to ₹{cell.hi:.0f}). The ranking changes when the forecast includes non-buyers. In the original five-fold comparison across all households, boosting had a lower average absolute error (₹{all_mae['gradient_boosted_two_part']:,.0f}) than Gamma (₹{all_mae[BASELINE]:,.0f}).")


def appendix_b(doc):
    appendix_heading(doc, "Appendix B. Do unusually expensive purchases drive the gap?")
    base.para(doc, "A few expensive acquisitions could raise average expenditure per unit, particularly in the smaller computer sample. We calculated each buying household’s expenditure per recorded unit, then capped it at the national buyer-weighted 99th or 95th percentile for its category. Multiplying the capped value by its original unit count gives the adjusted outlay. Each calculation retains every household and its survey weight, including those with zero purchases.")
    base.caption(doc, "Table 10. Urban–rural gap and its components under alternative unit-value caps")
    rows = []
    for category, label in categories.items():
        for rule in rules:
            part = caps[(caps.category==category) & (caps.cap_rule==rule)].set_index("factor")
            first = part.iloc[0]
            rows.append([label, "None" if rule=="Uncapped" else rule,
                         "—" if pd.isna(first.cap_rupees) else f"{first.cap_rupees:,.0f}",
                         *[f"{v:,.1f}".replace("-", "−") for v in [first.gap, *part.loc[["purchase participation","units per buyer","expenditure per unit"], "contribution"]]]])
    base.table(doc, ["Category", "Cap", "Cap (₹/unit)", "Gap (₹)", "Buying (₹)", "Units (₹)", "Value (₹)"], rows,
               [1.17,.62,1.04,.84,.98,.82,.91])
    base.note(doc, "Source: Authors’ calculations from HCES 2022–23. ¹Computers and related goods. Gap and components are annual rupees per household, including non-buyers. Components add to the gap before rounding.")
    base.figure(doc, 9, "Share of the urban–rural spending gap attributed to the leading component",
                "Handset unit-value shares are 75.9%, 75.1% and 73.0%. Computer participation shares are 98.6%, 99.4% and 100.7% with no cap, a 99th-percentile cap and a 95th-percentile cap, respectively.")
    base.note(doc, "Source: Authors’ calculations from HCES 2022–23. Each point divides the component by the gap under the same cap. The dashed line marks 100%. Estimates are descriptive.")
    base.para(doc, "Even at the 95th percentile, unit value accounts for 73.0% of the handset gap. The total gap nevertheless falls from ₹754 to ₹628 per household, so expensive acquisitions matter for its size. For computers, buying participation still accounts for essentially the entire difference. Its share reaches 100.7% because the unit-value contribution turns slightly negative. A handset market study would therefore benefit from collecting model and transaction details, while a computer market study needs good coverage of households that made no purchase.")

    handsets = caps.query("category == 'mobile' and cap_rule == '95th'").iloc[0]
    base.para(doc, f"The ₹{handsets.cap_rupees:,.0f} handset cap affected {handsets.urban_buyers_above_pct:.1f}% of urban buyers and {handsets.rural_buyers_above_pct:.1f}% of rural buyers. Applying one national threshold preserves that geographic difference in exposure to expensive purchases. A unit value still averages the goods a household acquired during the year. The survey cannot isolate the price of an identical handset in the two markets.")


def supplement():
    notes = """
## Additional validation and sensitivity analyses

Figure 8 and Table 9 use T18_buyer_holdout. T18b_holdout_design records the split seed, cluster fingerprint, counts, input fingerprint and software versions. Figure 9 and Table 10 use T19_unit_value_tail. Rupee values in the CSVs are unrounded. Inputs and scripts retain the survey weights.

To reproduce both additions, supply the processed HCES household file to Python 3.12 with NumPy, pandas, scikit-learn and threadpoolctl installed:

    python3 code/14_manuscript_robustness.py --input /path/to/hces2022_dde_household.csv.gz

To build that file from the official HCES 2022–23 SPSS archive, place the original SPSS_data_HH_Cons_exp_22_23.zip in data/raw/, run python3 code/02_build_dataset.py, then run python3 code/14_manuscript_robustness.py. The sample-count benchmark used by the builder is included in code/reference/. The script for the earlier raw-CSV check above is a separate route to T16. The archived five-fold scores and additional split are distinct evaluations. T15c and T18b contain fingerprints of the respective compressed input files. Compressed-file hashes depend on the exact archive bytes.

For the additional split, randomly permute sorted unique PSU identifiers with NumPy seed 20261207 and assign the first round(0.30 × number of PSUs) to testing. Keep the original benchmark specifications. A direct Tweedie mean forecasts all households and supplies no buyer-conditional prediction. T18 covers all six models producing such a prediction. For each model, take the weighted mean of the difference between its absolute error and Gamma’s absolute error over buyers. Linearised intervals treat the training fit and split as fixed, use held-out PSU totals within survey strata and centre singleton-stratum PSUs on the grand mean. They are individual, approximate 95% intervals with no multiplicity adjustment.

For each category in T19, compute the weighted empirical quantiles of annual household outlay per recorded unit among buyers, pooled across sectors. Apply the cap to each buyer’s unit value, retain its count, and re-run the six-order allocation. The code verifies that the uncapped cells agree with T16 and that the three signed contributions sum to the observed gap under every cap. Shares can exceed 100% when another component offsets the gap.
"""
    with ZipFile(SOURCE/SUPPLEMENT) as old, ZipFile(OUTPUT/SUPPLEMENT, "w", compression=ZIP_DEFLATED) as new:
        for item in old.namelist():
            content = old.read(item)
            if item == "README.md":
                content = (content.decode().replace("The seven TIFF figures", "The first seven TIFF figures") + notes).encode()
            new.writestr(item, content)
        for relative in ["code/14_manuscript_robustness.py", "code/02_build_dataset.py", "code/hces_io.py",
                         "code/05_models.py", "code/08_model_comparison.py", "code/config.py", "code/report_utils.py",
                         "code/reference/published_table1_1_sample.csv", "outputs/tables/T18_buyer_holdout.csv",
                         "outputs/tables/T18b_holdout_design.csv", "outputs/tables/T19_unit_value_tail.csv"]:
            new.write(base.ROOT / relative, relative)
        for n in (8, 9):
            new.write(ARTWORK/f"Figure {n}.tiff", f"artwork/Figure {n}.tiff")


def set_project_title(doc):
    title = next(p for p in doc.paragraphs if p.style.name == "Title")
    if title.text != base.TITLE:
        title.runs[0].text = base.TITLE
        for run in title.runs[1:]:
            run.text = ""
    doc.core_properties.title = base.TITLE


def main():
    ARTWORK.mkdir(parents=True, exist_ok=True)
    for path in (SOURCE/"artwork").glob("Figure *.tiff"):
        copy2(path, ARTWORK/path.name)
    base.FIG = ARTWORK
    draw()
    doc = Document(SOURCE/(FILE+".docx"))
    set_project_title(doc)
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)
    for p in doc.paragraphs:
        if p.text.startswith("Our contribution is to estimate"):
            p.runs[0].text = ("We separate purchase participation, units per buyer and expenditure per unit on a common household base. We estimate uncertainty and check whether second-hand purchases or any one state drive the ordering. A separate model relates spending to household economic position. Appendices A and B test buyer forecasts on another split and examine the influence of expensive purchases.")
        if p.text.strip() == "Groq api key for summaries.":
            p.runs[0].text = "The authors used Groq for summaries. OpenAI’s Codex assisted with the appendix analyses, figures and drafting."
            for r in p.runs[1:]:
                r.text = ""
    appendix_a(doc)
    appendix_b(doc)
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.comments = ""
    doc.save(OUTPUT/(FILE+".docx"))
    author_page = Document(SOURCE/TITLE_PAGE)
    set_project_title(author_page)
    author_page.save(OUTPUT/TITLE_PAGE)
    supplement()


if __name__ == "__main__":
    main()
