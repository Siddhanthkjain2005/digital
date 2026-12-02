"""Abstract, Results, Discussion and Conclusion of the paper, written from outputs/tables.

Every number in these sections is read from a pipeline table when the paper is built; the
wording describes the pattern those numbers show for HCES 2022-23. Statements that depend on
a comparison (for example, "not significant") were checked against the same tables. If the
analysis is re-run on other data, re-read the prose: the numbers update, the wording does not.
"""
from pathlib import Path

import pandas as pd

from ieee_docx import ROMAN

# ----------------------------------------------------------------------------- numbering
# Figures and tables are numbered in the order they are inserted; text refers to them by key
# and each insertion asserts that the printed number matches.
FIG_FILES = {
    "participation": "fig1_participation_by_quintile.png",
    "buyers": "fig2_spending_among_buyers.png",
    "categories": "fig4_category_participation_column.png",
    "composition": "fig3_spending_composition.png",
    "concentration": "fig7_concentration_curves.png",
    "typology": "fig6_state_typology.png",
    "predictions": "fig8_two_part_predictions_column.png",
}
FIG_NO = {k: i + 1 for i, k in enumerate(FIG_FILES)}
TAB_KEYS = ["literature", "validation", "groups", "categories", "coefficients", "elasticities",
            "sensitivity", "business"]
TAB_NO = {k: ROMAN[i] for i, k in enumerate(TAB_KEYS)}


def fig(key):
    return f"Fig. {FIG_NO[key]}"


def tab(key):
    return f"Table {TAB_NO[key]}"


def add_figure(pp, figdir, key, caption):
    n = pp.figure(Path(figdir) / FIG_FILES[key], caption)
    assert n == FIG_NO[key], f"figure {key} printed as {n}, text expects {FIG_NO[key]}"


def add_table(pp, key, *args, **kwargs):
    pp.table(*args, **kwargs)
    assert pp.tabn - 1 == TAB_KEYS.index(key), f"table {key} printed as {ROMAN[pp.tabn - 1]}"


# ----------------------------------------------------------------------------- formatting
def n0(x):
    return f"{x:,.0f}"


def n1(x):
    return f"{x:,.1f}"


def n2(x):
    return f"{x:,.2f}"


def _rng(lo, hi, fmt):
    lo_s, hi_s = fmt(lo).replace("-", "−"), fmt(hi).replace("-", "−")
    return f"{lo_s} to {hi_s}" if lo < 0 else f"{lo_s}–{hi_s}"


def ci1(lo, hi):
    return _rng(lo, hi, n1)


def ci2(lo, hi):
    return _rng(lo, hi, n2)


def sgn1(x):
    return n1(x).replace("-", "−")


def words(n):
    """Small whole numbers in words, as in 'one in three'."""
    return {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
            10: "ten"}.get(int(n), f"{int(n):,}")


# ----------------------------------------------------------------------------- data
def load(tables):
    def t(name):
        return pd.read_csv(Path(tables) / name)

    R = {k: t(f) for k, f in {
        "flow": "T01_sample_flow.csv", "val": "T02_validation_national.csv",
        "vals": "T02b_validation_states.csv", "g": "T03_groups.csv", "gap": "T03b_gaps.csv",
        "cat": "T04_categories.csv", "st": "T05_states.csv", "mkt": "T06_market_size.csv",
        "lo": "T07_logit.csv", "jt": "T07b_joint_tests.csv", "ga": "T08_gamma.csv",
        "eff": "T09_two_part_effects.csv", "catm": "T09b_category_models.csv",
        "diag": "T10_diagnostics.csv", "cal": "T10b_calibration.csv", "sens": "T11_sensitivity.csv",
        "seg": "T12_segments.csv", "conc": "T13_concentration.csv", "own": "T14_possession.csv"}.items()}
    codes = Path(tables) / "fig_data_state_codes.csv"   # written by 06_figures.py with Fig. 6
    R["codes"] = pd.read_csv(codes) if codes.exists() else None
    R["F"] = R["flow"].set_index("step")["households"]
    R["V"] = R["val"].set_index("check")
    R["G"] = R["g"].set_index("group")
    R["C"] = {c: d.set_index("group") for c, d in R["cat"].groupby("category")}
    R["E"] = R["eff"].set_index("effect")
    R["M"] = R["catm"].set_index("model")
    R["D"] = pd.to_numeric(R["diag"].set_index("diagnostic")["value"], errors="coerce")
    R["S"] = R["sens"].set_index("scenario")
    R["K"] = R["conc"].set_index("outcome")
    R["O"] = R["own"].set_index("group")
    R["SEG"] = R["seg"].set_index("group")
    R["J"] = R["jt"].set_index("test")
    R["MK"] = R["mkt"].set_index(["category", "component"])
    lo, ga = R["lo"], R["ga"]
    R["L"] = lo[lo["model"] == "Core"].set_index("term")
    R["Lx"] = lo[lo["model"] == "Extended"].set_index("term")
    R["Gm"] = ga[ga["model"] == "Core"].set_index("term")
    return R


def gapv(R, comparison, indicator):
    g = R["gap"]
    return g[(g["comparison"] == comparison) & (g["indicator"] == indicator)].iloc[0]


QUINTILES = ("Q1 (poorest)", "Q2", "Q3", "Q4", "Q5 (richest)")
ELAST = "MPCE elasticity of E(A) - "


# =============================================================================== abstract
def abstract(R):
    G, C, E, K, M = R["G"], R["C"], R["E"], R["K"], R["M"]
    el = E.loc[ELAST + "overall"]
    return (
        "Digital devices are the entry point to India's digital economy, yet household spending on them "
        "is rarely measured directly. Using unit-level data on "
        f"{n0(R['F']['Households in LEVEL 01'])} households from the Household Consumption Expenditure Survey "
        "(HCES) 2022–23, processed by a pipeline that reproduces the official consumption estimates, we "
        "estimate purchase participation, spending among buyers and the split between new purchases, "
        "second-hand purchases and repairs for mobile handsets, computers and audio devices. Survey-weighted "
        "estimates with design-based confidence intervals are combined with a two-part model (logit and "
        "Gamma GLM). Over the 365-day reference period, "
        f"{n1(G.loc['All India', 'participation_pct'])}% of households bought a device: "
        f"{n1(C['audio'].loc['All India', 'participation_pct'])}% audio accessories, "
        f"{n1(C['mobile'].loc['All India', 'participation_pct'])}% a mobile handset and "
        f"{n2(C['computer'].loc['All India', 'participation_pct'])}% a computer. Expected device spending "
        f"has a consumption elasticity of {n2(el['est'])} (95% CI {ci2(el['lo'], el['hi'])}): "
        f"{n2(E.loc[ELAST + 'participation', 'est'])} from more households buying and "
        f"{n2(E.loc[ELAST + 'intensity', 'est'])} from buyers spending more. Computers are the most "
        f"consumption-elastic category ({n2(M.loc['computer (all households)', 'elast_overall'])}). Device "
        "spending is far more concentrated than consumption (concentration index "
        f"{n2(K.loc['Device acquisition A (all)', 'concentration_index'])} versus "
        f"{n2(K.loc['Adjusted MPCE x size (total consumption)', 'concentration_index'])}); repairs take "
        f"{n0(G.loc['Q1 (poorest)', 'share_repair_pct'])}% of the poorest households' device spending, and "
        "recorded second-hand purchases are rare. The urban–rural gap in purchasing disappears once "
        "consumption and household characteristics are controlled for, whereas State differences persist. "
        "The results point to consumption-based segmentation, financing and repair services as levers for "
        "device makers, retailers and service providers.")


# =============================================================================== results
def write_results(pp, R, figdir):
    F, G, V, C, K, E, M, D, S = (R[k] for k in ("F", "G", "V", "C", "K", "E", "M", "D", "S"))
    L, Gm, Lx, O = R["L"], R["Gm"], R["Lx"], R["O"]
    vs = R["vals"]
    a = G.loc["All India"]

    # ------------------------------------------------------------- A. validation
    pp.h2("Validation and sample")
    max_state = vs["mpce_diff_pct"].abs().max()
    max_dur = vs["durable_diff_pct"].abs().max()
    rse_ratio = (vs["rse_ours_pct"] / vs["rse_published_pct"]).median()
    n_all = F["Households in LEVEL 01"]
    n_model = F["Complete covariates (model sample)"]
    v = lambda row, col: V.loc[row, col]  # noqa: E731
    pp.para(
        f"The unit-level files contain {n0(n_all)} households, each with all three consumption "
        "questionnaires, matching the published sample. Our MPCE reproduces the published all-India averages "
        f"of Rs {n2(v('Average MPCE (Rs) - Rural', 'published'))} (rural) and Rs "
        f"{n2(v('Average MPCE (Rs) - Urban', 'published'))} (urban) to the paisa, and all 72 State/UT × sector "
        f"averages, which are published rounded to the rupee, within {max_state:.3f}% ({tab('validation')}). "
        "Reproduction requires excluding the imputed rent of owner-occupied dwellings (item 539), which the "
        "CSQ summary records but official MPCE omits: including it would raise average MPCE by exactly its own "
        f"mean, Rs {n2(v('Mean imputed rent per person (Rs) - Rural', 'ours'))} (rural) and Rs "
        f"{n2(v('Mean imputed rent per person (Rs) - Urban', 'ours'))} (urban). Durable-goods spending per "
        f"person also matches, nationally and for every State/UT within {max_dur:.3f}%. Our linearized standard "
        "errors are slightly conservative: across the 72 cells, the median ratio of our relative standard errors "
        f"to the published ones is {rse_ratio:.2f}. Thirty-four households in a special stratum of villages that "
        "were uninhabited at the 2011 Census are kept in all-India estimates and excluded from State/UT "
        f"estimates, as in the official tables [@nso2024]. The model sample omits {n0(n_all - n_model)} households "
        f"({(n_all - n_model) / n_all * 100:.1f}%) whose social group was not reported.")
    rows = []
    for lab, key in (("Average MPCE, rural (Rs)", "Average MPCE (Rs) - Rural"),
                     ("Average MPCE, urban (Rs)", "Average MPCE (Rs) - Urban"),
                     ("Durable goods per person, rural (Rs)", "Durable goods per person, 30 days (Rs) - Rural"),
                     ("Durable goods per person, urban (Rs)", "Durable goods per person, 30 days (Rs) - Urban")):
        rows.append([lab, n2(v(key, "published")), n2(v(key, "ours")), f"{v(key, 'diff_pct'):.3f}%"])
    rows.append(["State/UT × sector MPCE (72 cells)", "Statement 1", "—", f"max {max_state:.3f}%"])
    rows.append(["RSE of average MPCE, rural / urban",
                 f"{v('Average MPCE (Rs) - Rural', 'published_rse_pct'):.2f}% / "
                 f"{v('Average MPCE (Rs) - Urban', 'published_rse_pct'):.2f}%",
                 f"{v('Average MPCE (Rs) - Rural', 'ours_rse_pct'):.2f}% / "
                 f"{v('Average MPCE (Rs) - Urban', 'ours_rse_pct'):.2f}%", "—"])
    rows.append(["MPCE if item 539 included, urban (Rs)", n2(v("Average MPCE (Rs) - Urban", "published")),
                 n2(v("MPCE if imputed rent (item 539) were included - Urban", "ours")),
                 f"+{v('MPCE if imputed rent (item 539) were included - Urban', 'diff_pct'):.1f}%"])
    add_table(pp, "validation", ["Check", "Published [@nso2024]", "This study", "Difference"], rows,
              "Replication of official HCES 2022–23 estimates", widths_mm=[34, 19, 19, 16], size=6.8,
              note="Published State/UT values are rounded to the rupee. The last row shows why imputed rent "
                   "(item 539) is excluded. RSE: relative standard error.")

    # ------------------------------------------------------------- B. participation and spending
    pp.h2("Participation and spending")
    ur, q51 = gapv(R, "Urban - Rural", "Y"), gapv(R, "Q5 - Q1", "Y")
    within = {q: gapv(R, f"Urban - Rural within {q}", "Y") for q in QUINTILES}
    within_spend_p = min(gapv(R, f"Urban - Rural within {q}", "A/Y")["p"] for q in QUINTILES)
    pp.para(
        f"Over the 365-day reference period, {n1(a['participation_pct'])}% of households (95% CI "
        f"{ci1(a['participation_pct_lo'], a['participation_pct_hi'])}) acquired at least one device in the basket "
        f"({tab('groups')}). Participation was {n1(G.loc['Urban', 'participation_pct'])}% in urban and "
        f"{n1(G.loc['Rural', 'participation_pct'])}% in rural areas, a gap of {n1(ur['diff'])} percentage points "
        f"({ci1(ur['diff_lo'], ur['diff_hi'])}), and rose from {n1(G.loc['Q1 (poorest)', 'participation_pct'])}% in the "
        f"poorest to {n1(G.loc['Q5 (richest)', 'participation_pct'])}% in the richest quintile of adjusted MPCE, a "
        f"gap of {n1(q51['diff'])} points ({fig('participation')}). Within quintiles the urban–rural gap is small: "
        f"{n1(within['Q1 (poorest)']['diff'])} and {n1(within['Q2']['diff'])} points in the two poorest quintiles "
        f"(p = {within['Q1 (poorest)']['p']:.2f} and {within['Q2']['p']:.2f}) and "
        f"{n1(within['Q4']['diff'])}–{n1(within['Q5 (richest)']['diff'])} points in the two richest.")
    pp.para(
        f"Buying households spent Rs {n0(a['mean_A_buyers'])} on acquisitions on average, from Rs "
        f"{n0(G.loc['Q1 (poorest)', 'mean_A_buyers'])} in the poorest to Rs {n0(G.loc['Q5 (richest)', 'mean_A_buyers'])} "
        f"in the richest quintile, and Rs {n0(G.loc['Rural', 'mean_A_buyers'])} in rural against Rs "
        f"{n0(G.loc['Urban', 'mean_A_buyers'])} in urban areas ({fig('buyers')}). Within quintiles, urban and rural "
        f"buyers' spending does not differ significantly (all p ≥ {within_spend_p:.2f}). Averaged over all "
        f"households, acquisition spending was Rs {n0(a['mean_A_all_hh'])} a year, "
        f"{G.loc['Q5 (richest)', 'mean_A_all_hh'] / G.loc['Q1 (poorest)', 'mean_A_all_hh']:.1f} times higher in the "
        "richest quintile than in the poorest.")
    add_figure(pp, figdir, "participation",
               "Share of households acquiring any device in the basket (mobile handset, computer/tablet, audio "
               "device) in the last 365 days, by national quintile of adjusted MPCE. Bands: 95% confidence "
               "intervals.")
    add_figure(pp, figdir, "buyers",
               "Mean acquisition spending (first-hand plus second-hand) per buying household, last 365 days. "
               "Bands: 95% confidence intervals.")
    rows = []
    for gname in ("All India", "Rural", "Urban") + QUINTILES:
        r = G.loc[gname]
        rows.append([gname, f"{n1(r['participation_pct'])} ({ci1(r['participation_pct_lo'], r['participation_pct_hi'])})",
                     n0(r["mean_A_buyers"]), n0(r["mean_A_all_hh"]), n1(r["share_repair_pct"]),
                     n1(r["share_second_pct"])])
    add_table(pp, "groups", ["Group", "Buying % (95% CI)", "Rs per buyer", "Rs per household", "Repair %",
                             "Second-hand %"], rows,
              "Device purchase participation, spending and composition", widths_mm=[16, 20, 13, 14, 11, 14],
              size=6.8, note="Spending over 365 days. Repair and second-hand shares are percentages of total "
                             "device spending (acquisition plus repairs). Quintiles of adjusted MPCE.")

    # ------------------------------------------------------------- C. categories
    pp.h2("Device categories")
    mo, co, au = C["mobile"], C["computer"], C["audio"]
    pp.para(
        "The basket's participation rate is driven by inexpensive audio accessories and its value by mobile "
        f"handsets ({tab('categories')}). During the reference period, {n1(au.loc['All India', 'participation_pct'])}% "
        f"of households bought audio devices (Rs {n0(au.loc['All India', 'mean_A_buyers'])} per buyer), "
        f"{n1(mo.loc['All India', 'participation_pct'])}% a mobile handset (Rs {n0(mo.loc['All India', 'mean_A_buyers'])}) "
        f"and {n2(co.loc['All India', 'participation_pct'])}% a computer or tablet (Rs "
        f"{n0(co.loc['All India', 'mean_A_buyers'])}). Handsets account for "
        f"{n1(mo.loc['All India', 'share_of_basket_A_pct'])}% of acquisition spending. Handset buying rises from "
        f"{n1(mo.loc['Q1 (poorest)', 'participation_pct'])}% in the poorest to "
        f"{n1(mo.loc['Q5 (richest)', 'participation_pct'])}% in the richest quintile, whereas computer buying is "
        f"almost confined to the top quintile ({n2(co.loc['Q5 (richest)', 'participation_pct'])}% against "
        f"{n2(co.loc['Q1 (poorest)', 'participation_pct'])}% in the poorest; {fig('categories')}). About one in ten "
        f"households buying a new handset used hire purchase ({n1(mo.loc['All India', 'hire_pct_of_new_buyers'])}%; "
        f"{n1(mo.loc['Urban', 'hire_pct_of_new_buyers'])}% in urban areas). Ownership is a different quantity: "
        f"{n1(O.loc['All India', 'owns_mobile_pct'])}% of households owned a mobile handset on the survey date, but "
        f"only {n1(O.loc['All India', 'owns_laptop_pc_pct'])}% a laptop or PC "
        f"({n1(O.loc['Q1 (poorest)', 'owns_laptop_pc_pct'])}% in the poorest and "
        f"{n1(O.loc['Q5 (richest)', 'owns_laptop_pc_pct'])}% in the richest quintile).")
    add_figure(pp, figdir, "categories",
               "Share of households buying each device category in the last 365 days, by quintile of adjusted "
               "MPCE (note the different scales). Bars: 95% confidence intervals.")
    rows = []
    for cat, lab, kname in (("mobile", "Mobile handsets (623)", "Mobile"),
                            ("computer", "PC/laptop/tablet (622)", "Computer"),
                            ("audio", "Audio devices (035)", "Audio")):
        r = C[cat].loc["All India"]
        rows.append([lab, (n2 if cat == "computer" else n1)(r["participation_pct"]), n0(r["mean_A_buyers"]),
                     n1(r["share_of_basket_A_pct"]), n1(r["share_repair_pct"]), n2(K.loc[kname, "concentration_index"])])
    add_table(pp, "categories", ["Category", "Buying %", "Rs per buyer", "Value share %", "Repair %", "Conc. index"],
              rows, "Indicators by device category, all India", widths_mm=[25, 11, 13, 13, 11, 13], size=6.8,
              note="Value share: share of basket acquisition spending. Repair %: share of the category's total "
                   "spending. Concentration index of acquisition spending over adjusted MPCE.")

    # ------------------------------------------------------------- D. composition and concentration
    pp.h2("New, second-hand and repair spending")
    pp.para(
        f"First-hand purchases dominate device spending: second-hand purchases make up {n1(a['share_second_pct'])}% "
        f"and repairs {n1(a['share_repair_pct'])}% ({fig('composition')}, {tab('groups')}), and "
        f"{n0(a['repair_incidence_pct'])}% of households paid for a device repair during the period. Repairs absorb a "
        f"larger share of poorer households' device budgets, {n1(G.loc['Q1 (poorest)', 'share_repair_pct'])}% in the "
        f"poorest quintile against {n1(G.loc['Q5 (richest)', 'share_repair_pct'])}% in the richest, and the "
        f"second-hand share falls from {n1(G.loc['Q1 (poorest)', 'share_second_pct'])}% to "
        f"{n1(G.loc['Q5 (richest)', 'share_second_pct'])}%. Only {n1(a['second_hand_incidence_pct'])}% of households "
        "recorded a second-hand purchase.")
    add_figure(pp, figdir, "composition",
               "Composition of device spending (first-hand purchases, second-hand purchases, repair and "
               "maintenance) by sector and quintile of adjusted MPCE.")
    kA, kC = K.loc["Device acquisition A (all)"], K.loc["Adjusted MPCE x size (total consumption)"]
    kS = K.loc["Second-hand S"]
    pp.para(
        "Device acquisition is more unequally distributed than consumption: its concentration index is "
        f"{n2(kA['concentration_index'])} ({ci2(kA['lo'], kA['hi'])}) against {n2(kC['concentration_index'])} for total "
        f"household consumption ({fig('concentration')}). Computer spending is extremely concentrated "
        f"({n2(K.loc['Computer', 'concentration_index'])}), mobile and audio spending less so "
        f"({n2(K.loc['Mobile', 'concentration_index'])} and {n2(K.loc['Audio', 'concentration_index'])}). Repair "
        f"spending is no more concentrated than consumption itself ({n2(K.loc['Repairs R', 'concentration_index'])}), and "
        f"second-hand spending is not concentrated at all ({n2(kS['concentration_index'])}; 95% CI "
        f"{ci2(kS['lo'], kS['hi'])}).")
    add_figure(pp, figdir, "concentration",
               "Concentration curves of device spending and of total consumption, households ranked by adjusted "
               "MPCE. Curves further below the diagonal indicate spending concentrated among better-off "
               "households.")

    # ------------------------------------------------------------- E. States
    pp.h2("States and Union Territories")
    st = R["st"]
    p_nat, v_nat = a["participation_pct"], a["mean_A_buyers"]
    big = st[st["est_households_mn"] >= 1]
    lo_p, hi_p = st.nsmallest(2, "participation_pct"), st.nlargest(3, "participation_pct")
    lo_v, hi_v = big.nsmallest(1, "mean_A_buyers").iloc[0], big.nlargest(1, "mean_A_buyers").iloc[0]
    counts = st["typology"].value_counts()
    # examples: largest States/UTs that lie clearly inside their quadrant
    clear = ((st["participation_pct"] - p_nat).abs() >= 1) & ((st["mean_A_buyers"] / v_nat - 1).abs() >= 0.05)
    on_line = st[(st["participation_pct"] - p_nat).abs() < 0.5].sort_values("est_households_mn", ascending=False)

    def ex(name, k=4):
        d = st[clear & (st["typology"] == name)].sort_values("est_households_mn", ascending=False)
        return ", ".join(d["group"].head(k))
    J = R["J"]
    on_line_txt = (f" {' and '.join(on_line['group'])} lie almost exactly on the national participation line."
                   if len(on_line) else "")
    pp.para(
        f"Participation ranges from {n1(lo_p.iloc[0]['participation_pct'])}% in {lo_p.iloc[0]['group']} and "
        f"{n1(lo_p.iloc[1]['participation_pct'])}% in {lo_p.iloc[1]['group']} to "
        f"{n1(hi_p.iloc[2]['participation_pct'])}% in {hi_p.iloc[2]['group']}, "
        f"{n1(hi_p.iloc[1]['participation_pct'])}% in {hi_p.iloc[1]['group']} and "
        f"{n1(hi_p.iloc[0]['participation_pct'])}% in {hi_p.iloc[0]['group']}. Among States with at least one million "
        f"households, spending per buyer ranges from Rs {n0(lo_v['mean_A_buyers'])} in {lo_v['group']} to Rs "
        f"{n0(hi_v['mean_A_buyers'])} in {hi_v['group']}. Classifying States/UTs by whether reach (participation) and "
        "value (spending per buyer) lie above the national figures gives four groups of similar size "
        f"({fig('typology')}): high reach and high value ({counts.get('High reach, high value', 0)}, e.g. "
        f"{ex('High reach, high value')}); high reach and lower value ({counts.get('High reach, lower value', 0)}, e.g. "
        f"{ex('High reach, lower value')}); lower reach and high value ({counts.get('Lower reach, high value', 0)}, e.g. "
        f"{ex('Lower reach, high value')}); and lower reach and lower value "
        f"({counts.get('Lower reach, lower value', 0)}, e.g. {ex('Lower reach, lower value')}).{on_line_txt} State "
        "effects remain jointly significant after controlling for household characteristics "
        f"(χ²({int(J.loc['State/UT effects (logit)', 'df'])}) = {n1(J.loc['State/UT effects (logit)', 'chi2'])} in the "
        f"participation model and {n1(J.loc['State/UT effects (gamma)', 'chi2'])} in the spending model; "
        "p < 0.001).")
    key = ""
    if R["codes"] is not None:
        key = (" Labelled: States/UTs with at least one million households and the two highest values on each "
               "axis (" + ", ".join(f"{c} {s}" for c, s in zip(R["codes"]["code"], R["codes"]["state"])) + ").")
    add_figure(pp, figdir, "typology",
               "State/UT market typology: participation (reach) against spending per buying household (value). "
               "Lines mark the national values; bubble area is proportional to the number of households." + key)

    # ------------------------------------------------------------- F. two-part model
    pp.h2("Two-part model")
    el, ep, ei = (E.loc[ELAST + k] for k in ("overall", "participation", "intensity"))
    ame_u_p, ame_u_a = E.loc["AME on P(A>0) x 100: Urban vs rural"], E.loc["AME on E(A) (Rs/yr): Urban vs rural"]
    ame_f = E.loc["AME on P(A>0) x 100: Female vs male head"]
    ame_g = E.loc["AME on E(A) (Rs/yr): graduate vs not-literate head"]
    rur, urb = M.loc["Rural households (basket)"], M.loc["Urban households (basket)"]
    mob, com, aud = (M.loc[f"{c} (all households)"] for c in ("mobile", "computer", "audio"))
    edu_or = L.loc[[t for t in L.index if t.startswith("head_edu_grp: ")], "exp_coef"]
    grad = Gm.loc["head_edu_grp: Graduate & above"]
    pp.para(
        f"The elasticity of expected acquisition spending with respect to adjusted MPCE is {n2(el['est'])} (95% CI "
        f"{ci2(el['lo'], el['hi'])}; {tab('elasticities')}): device spending rises more than proportionally with "
        f"consumption. The participation margin contributes {n2(ep['est'])} and the intensity margin "
        f"{n2(ei['est'])}. The elasticity is higher in rural ({n2(rur['elast_overall'])}, "
        f"{ci2(rur['elast_overall_lo'], rur['elast_overall_hi'])}) than in urban areas ({n2(urb['elast_overall'])}, "
        f"{ci2(urb['elast_overall_lo'], urb['elast_overall_hi'])}), mainly through participation "
        f"({n2(rur['elast_participation'])} against {n2(urb['elast_participation'])}). By category it is highest for "
        f"computers ({n2(com['elast_overall'])}, of which {n2(com['elast_participation'])} through participation), "
        f"followed by mobile handsets ({n2(mob['elast_overall'])}; participation {n2(mob['elast_participation'])}, "
        f"intensity {n2(mob['elast_intensity'])}) and audio devices ({n2(aud['elast_overall'])}).")
    pp.para(
        "Conditional on consumption and the other characteristics, urban households are not more likely to buy "
        f"(average marginal effect {sgn1(ame_u_p['est'])} points, {ci1(ame_u_p['lo'], ame_u_p['hi'])}), and urban buyers "
        f"spend {(1 - Gm.loc['Urban', 'exp_coef']) * 100:.0f}% less ({tab('coefficients')}), lowering expected spending "
        f"by Rs {n0(-ame_u_a['est'])} a year. The raw urban advantage therefore reflects higher urban consumption. "
        f"Larger households are much more likely to buy (odds ratio {n2(L.loc['ln household size', 'exp_coef'])} per log "
        f"unit of size). Households with heads under 35 are more likely to buy (OR "
        f"{n2(L.loc['head_age_grp: <35', 'exp_coef'])}) and those with heads aged 65 or over less likely "
        f"({n2(L.loc['head_age_grp: 65+', 'exp_coef'])}). The head's education is related mainly to how much buyers "
        f"spend: buyers in households with graduate heads spend {(grad['exp_coef'] - 1) * 100:.0f}% more than those "
        f"with non-literate heads ({ci2(grad['exp_lo'], grad['exp_hi'])}), raising expected spending by Rs "
        f"{n0(ame_g['est'])} ({n0(ame_g['lo'])}–{n0(ame_g['hi'])}) a year, whereas its associations with whether a "
        f"household buys are small and not monotonic (odds ratios {n2(edu_or.min())}–{n2(edu_or.max())}). "
        f"Female-headed households are slightly more likely to buy (+{n1(ame_f['est'])} points, "
        f"{ci1(ame_f['lo'], ame_f['hi'])}), and casual-labour households spend "
        f"{(1 - Gm.loc['hh_type_grp: Casual labour', 'exp_coef']) * 100:.0f}% less when they buy. Social-group "
        "differences are small and not significant in either part once these factors are controlled. In the "
        f"extended model, the share of members using the internet (OR {n2(Lx.loc['Share of members using internet', 'exp_coef'])} "
        f"from none to all members) and the number of members aged 15–29 (OR {n2(Lx.loc['Members aged 15-29', 'exp_coef'])} "
        "each) are strongly associated with buying, and the consumption elasticity falls to "
        f"{n2(S.loc['Extended covariates (internet use, members 15-29)', 'elasticity'])}.")
    keep = [("ln adjusted MPCE", "Adjusted MPCE (log)"), ("Urban", "Urban"), ("ln household size", "Household size (log)"),
            ("Female head", "Female head"), ("head_age_grp: <35", "Head aged <35"), ("head_age_grp: 65+", "Head aged 65+"),
            ("head_edu_grp: Higher secondary", "Head: higher secondary"), ("head_edu_grp: Graduate & above", "Head: graduate+"),
            ("hh_type_grp: Regular wage/salary", "Regular wage/salary"), ("hh_type_grp: Casual labour", "Casual labour"),
            ("social_grp: SC", "Scheduled Caste"), ("social_grp: ST", "Scheduled Tribe")]
    rows = []
    for term, lab in keep:
        lr, gr = L.loc[term], Gm.loc[term]
        rows.append([lab, f"{n2(lr['exp_coef'])} ({ci2(lr['exp_lo'], lr['exp_hi'])})",
                     f"{n2(gr['exp_coef'])} ({ci2(gr['exp_lo'], gr['exp_hi'])})"])
    add_table(pp, "coefficients", ["Variable", "Odds ratio: buying", "Ratio: spending if buying"], rows,
              "Two-part model of device acquisition (selected terms)", widths_mm=[28, 30, 30], size=6.8,
              note=f"n = {n0(n_model)} households, {n0(F['Buyers in model sample (positive part)'])} buyers; "
                   "survey-weighted; 95% design-based CIs. References: head aged 35–49, not literate, "
                   "self-employed, social group 'others', Uttar Pradesh. Both parts include State/UT effects.")
    rows = [["All households", f"{n2(el['est'])} ({ci2(el['lo'], el['hi'])})", n2(ep["est"]), n2(ei["est"])]]
    for model, lab in (("Rural households (basket)", "Rural"), ("Urban households (basket)", "Urban"),
                       ("mobile (all households)", "Mobile handsets"), ("computer (all households)", "Computers/tablets"),
                       ("audio (all households)", "Audio devices")):
        r = M.loc[model]
        rows.append([lab, f"{n2(r['elast_overall'])} ({ci2(r['elast_overall_lo'], r['elast_overall_hi'])})",
                     n2(r["elast_participation"]), n2(r["elast_intensity"])])
    add_table(pp, "elasticities", ["Model", "Elasticity (95% CI)", "Participation", "Intensity"], rows,
              "Consumption elasticity of expected device spending", widths_mm=[25, 27, 18, 18], size=6.8,
              note="Average over households of β₁(1 − p) + α₁; the participation and intensity margins add up to "
                   "the total.")
    add_figure(pp, figdir, "predictions",
               "Two-part model predictions as adjusted MPCE varies, averaged over the observed characteristics of "
               "rural and urban households: probability of buying, spending per buyer and expected spending per "
               "household. Bands: 95% confidence intervals.")

    # ------------------------------------------------------------- G. diagnostics and robustness
    pp.h2("Diagnostics and robustness")
    cal = R["cal"].set_index("decile")
    c_lo, c_hi = cal.loc[cal.index.min()], cal.loc[cal.index.max()]
    elas = S["elasticity"]
    others = elas.drop(["Unadjusted MPCE"])
    vif_max = max(val for k, val in D.items() if str(k).startswith("VIF"))
    pp.para(
        f"The participation model discriminates moderately (weighted AUC {D['in_sample_auc']:.3f}; "
        f"{D['cv_auc']:.3f} under five-fold cross-validation that holds out whole first-stage units) and is "
        "reasonably well calibrated, with over-prediction in the lowest and highest deciles of predicted probability "
        f"(observed {n1(c_lo['observed_pct'])}% against predicted {n1(c_lo['predicted_pct'])}%, and "
        f"{n1(c_hi['observed_pct'])}% against {n1(c_hi['predicted_pct'])}%). The modified Park test gives "
        f"λ = {D['park_test_lambda']:.2f} (SE {D['park_test_lambda_se']:.2f}), close to the Gamma value of 2, and "
        "cross-validated errors for buyers favour the Gamma over the log-normal model (RMSE Rs "
        f"{n0(D['cv_rmse_positive_gamma'])} against Rs {n0(D['cv_rmse_positive_lognormal'])}). For expected spending, "
        "the two-part model improves modestly on cell means by sector × quintile × State (cross-validated MAE Rs "
        f"{n0(D['cv_mae_EA_two_part'])} against Rs {n0(D['cv_mae_EA_cell_means'])}), as expected given the large "
        "household-level variation in durable purchases. Pregibon's link test detects remaining non-linearity in "
        f"the participation index (z = {sgn1(D['link_test_logit_eta2_z'])}) and, less strongly, in the spending index "
        f"(z = {sgn1(D['link_test_gamma_eta2_z'])}), which is unsurprising with {n0(n_model)} observations. Adding a "
        f"squared log-MPCE term leaves the average elasticity almost unchanged "
        f"({n2(S.loc['Quadratic in ln MPCE (average elasticity)', 'elasticity'])}), although the test remains "
        f"significant (z = {sgn1(D['link_test_logit_eta2_z_quadratic_spec'])}). Variance inflation factors for log MPCE, "
        f"log household size, urban and female head are at most {vif_max:.2f}. Across the sensitivity analyses the "
        f"elasticity stays between {n2(others.min())} and {n2(others.max())} ({tab('sensitivity')}); only unadjusted "
        f"MPCE, in which device spending appears on both sides, raises it to {n2(elas['Unadjusted MPCE'])}.")
    labels = {"Main: acquisition A, Gamma, adjusted MPCE": "Main specification",
              "Outcome includes repairs (D = A + R)": "Outcome includes repairs",
              "Excluding households that received a free device": "Excl. free-device recipients",
              "Log-normal positive part (WLS on ln A)": "Log-normal positive part",
              "Unadjusted MPCE": "Unadjusted MPCE",
              "Extended covariates (internet use, members 15-29)": "Extended covariates",
              "Quadratic in ln MPCE (average elasticity)": "Quadratic in log MPCE"}
    rows = []
    for scen, r in S.iterrows():
        lab = labels.get(scen, "Winsorized at buyers' 99th pct." if scen.startswith("A winsorised") else scen)
        rows.append([lab, f"{n2(r['elasticity'])} ({ci2(r['elasticity_lo'], r['elasticity_hi'])})",
                     n2(r["participation_elasticity"]), n2(r["intensity_elasticity"]), n2(r["or_urban"])])
    add_table(pp, "sensitivity", ["Scenario", "Elasticity (95% CI)", "Particip.", "Intensity", "OR urban"], rows,
              "Sensitivity of the main estimates", widths_mm=[26, 22, 13, 15, 12], size=6.6,
              note="Particip. and Intensity: the two margins of the elasticity. OR urban: odds ratio of buying, "
                   "urban against rural, in the participation model.")


# =============================================================================== discussion
def write_discussion(pp, R):
    G, C, M, K, O, SEG, MK, Gm = (R[k] for k in ("G", "C", "M", "K", "O", "SEG", "MK", "Gm"))
    E = R["E"]
    mob, com = M.loc["mobile (all households)"], M.loc["computer (all households)"]

    pp.h2("Economic interpretation")
    pp.para(
        "Device spending behaves like a luxury good at the household level: expected spending rises more than "
        "proportionally with consumption, consistent with the strong expenditure response of durables in Indian "
        "household data [@sinha2022] and with Engel-curve reasoning [@deaton1980]. The decomposition shows that "
        "demand grows differently by product. For mobile handsets most of the response comes from more households "
        f"buying ({n2(mob['elast_participation'])} of {n2(mob['elast_overall'])}), while buyers' spending rises less "
        "than proportionally, consistent with entry-level purchases dominating lower consumption groups. For "
        f"computers the response is almost entirely about who buys at all ({n2(com['elast_participation'])} of "
        f"{n2(com['elast_overall'])}), reflecting a high price threshold. Near-universal phone ownership "
        f"({n0(O.loc['All India', 'owns_mobile_pct'])}% of households) combined with an annual handset purchase rate "
        f"of {n0(C['mobile'].loc['All India', 'participation_pct'])}% suggests replacement-driven handset demand, "
        f"whereas computer ownership ({n1(O.loc['All India', 'owns_laptop_pc_pct'])}%) remains far from saturation.")
    ame_u_p = E.loc["AME on P(A>0) x 100: Urban vs rural"]
    pp.para(
        "At the same adjusted MPCE, predicted participation is higher for rural than for urban households "
        f"({fig('predictions')}). Only a small, statistically insignificant part of this difference "
        f"({sgn1(ame_u_p['est'])} points) is attributable to urban residence itself; the rest reflects differences "
        "in household characteristics, notably larger rural households. Even with characteristics held equal, "
        f"urban buyers spend about {(1 - Gm.loc['Urban', 'exp_coef']) * 100:.0f}% less. One plausible explanation is "
        "that a given nominal MPCE corresponds to a higher real standard of living where prices are lower, so "
        "nominal comparisons understate rural purchasing power; the data used here cannot test this directly. "
        "Either way, the raw urban advantage in device purchases reflects higher urban consumption rather than "
        "urban residence, which matters for how markets are segmented.")

    pp.h2("Inequality and digital inclusion")
    ratio = (K.loc["Device acquisition A (all)", "concentration_index"]
             / K.loc["Adjusted MPCE x size (total consumption)", "concentration_index"])
    pp.para(
        f"Device acquisition is about {ratio:.1f} times as concentrated as consumption, and computers far more so. "
        "Because devices are the gateway to digital services, new-device access remains strongly stratified by "
        "economic status even where phones are almost universal, extending access-based evidence on the digital "
        "divide [@kumar2024; @chandra2024; @guha2021] to expenditure. Repairs take a larger share of poorer "
        "households' device budgets, which suggests that keeping existing devices working is an important part of "
        "how lower-income households stay connected.")

    pp.h2("Implications for business")
    rural = SEG.loc[[f"Rural {q}" for q in QUINTILES]].sum()
    top_u = SEG.loc["Urban Q5 (richest)"]
    low_r = SEG.loc[["Rural Q1 (poorest)", "Rural Q2"]].sum()
    pp.para(
        "Market value is concentrated, but not only in cities. Urban households in the richest quintile are "
        f"{n1(top_u['households_share_pct'])}% of households but account for {n1(top_u['value_share_pct'])}% of "
        f"acquisition spending, whereas rural households as a whole ({n1(rural['households_share_pct'])}% of "
        f"households) account for {n1(rural['value_share_pct'])}%. Rural households in the two poorest quintiles are "
        f"{n1(low_r['households_share_pct'])}% of households and {n1(low_r['buyers_share_pct'])}% of buyers, but only "
        f"{n1(low_r['value_share_pct'])}% of spending: they buy often enough to matter for volume, at low price "
        f"points. {tab('business')} summarizes the segment evidence.")
    au, mo, co = C["audio"], C["mobile"], C["computer"]
    rows = [
        ["Audio accessories", f"{n1(au.loc['All India', 'participation_pct'])}% buy; Rs "
         f"{n0(au.loc['All India', 'mean_A_buyers'])} per buyer; {n0(au.loc['Q1 (poorest)', 'participation_pct'])}% buy "
         f"even in the poorest quintile", "Wide distribution and low price points; bundling with handsets"],
        ["Mobile handsets", f"{n1(mo.loc['All India', 'participation_pct'])}% buy; participation elasticity "
         f"{n2(mob['elast_participation'])}; {n0(mo.loc['All India', 'hire_pct_of_new_buyers'])}% of new buyers use "
         "hire purchase", "Entry models and financing to turn rising consumption into purchases"],
        ["Computers/tablets", f"{n2(co.loc['All India', 'participation_pct'])}% buy; "
         f"{n2(co.loc['Q5 (richest)', 'participation_pct'])}% in top quintile; elasticity {n2(com['elast_overall'])}",
         "Target top-quintile households; affordability schemes needed to widen the market"],
        ["Repair services", f"{n1(G.loc['All India', 'share_repair_pct'])}% of device spending; "
         f"{n1(G.loc['Q1 (poorest)', 'share_repair_pct'])}% in the poorest quintile",
         "Repair networks and spare-part supply in lower-income and rural markets"],
        ["Resale", f"Second-hand {n1(G.loc['All India', 'share_second_pct'])}% of spending; concentration index "
         f"{n2(K.loc['Second-hand S', 'concentration_index'])}",
         "Recorded resale market is small; certified-refurbished channels need separate validation"],
        ["Regional strategy", f"Four State/UT groups by reach and value ({fig('typology')})",
         "Volume-led offers in high-reach, lower-value States; premium ranges where value is high"],
    ]
    add_table(pp, "business", ["Segment", "Evidence from this study", "Possible business response"], rows,
              "Segment evidence and possible business responses", widths_mm=[19, 37, 32], size=6.5)
    tot, mob_tot = MK.loc[("all", "Total")], MK.loc[("mobile", "Total")]
    pp.para(
        "These are possible uses of category-level evidence for firms in the device value chain; HCES has no brand "
        "or seller field, so the results cannot be attributed to particular companies. Aggregating household "
        f"reports with the survey multipliers gives about Rs {n0(tot['total_rs_crore'])} crore (95% CI "
        f"{n0(tot['lo'])}–{n0(tot['hi'])}) of device spending over the reference year, Rs "
        f"{n0(mob_tot['total_rs_crore'])} crore of it on handsets. Survey aggregates are likely to understate market "
        "size, for example through recall error over 365 days and incomplete coverage of the richest households, so "
        "the evidence is best used for relative patterns (who buys, how much, and what share goes to repairs) rather "
        "than for absolute market sizing.")

    pp.h2("Connection to management and economics")
    pp.para(
        "The study applies core PoME concepts: the income (consumption) elasticity of demand and the distinction "
        "between necessities and luxuries; household budget allocation across new purchases, second-hand goods "
        "and maintenance; consumption inequality; and market segmentation, targeting and positioning for "
        "managerial decisions. Its computational contribution, a validated and reproducible pipeline from raw "
        "survey files to design-based estimates, shows how data science supports these economic analyses.")

    pp.h2("Limitations")
    pp.para(
        "The data describe one survey year and support associations rather than causal effects. The three item "
        "codes are combined categories without brand, model or seller information, and no quantities are recorded "
        "for audio devices, so the analysis uses values. Second-hand purchases cannot be distinguished from "
        "certified refurbished devices, and a zero purchase does not mean that a household lacks a device. Nominal "
        "rupee differences across regions also reflect prices and product mix. Pregibon's test points to some "
        "remaining misspecification of the participation index, although the main estimate is robust to the "
        "alternatives tested. Business uses of the findings require validation with recent market data.")


# =============================================================================== conclusion
def write_conclusion(pp, R):
    G, C, E, M = R["G"], R["C"], R["E"], R["M"]
    el = E.loc[ELAST + "overall"]
    p_all = G.loc["All India", "participation_pct"]
    p_mob = C["mobile"].loc["All India", "participation_pct"]
    p_com = C["computer"].loc["All India", "participation_pct"]
    rur, urb = M.loc["Rural households (basket)"], M.loc["Urban households (basket)"]
    pp.para(
        "Using unit-level HCES 2022–23 data whose processing reproduces the official consumption estimates, this "
        f"study finds that about one in {words(round(100 / p_all))} Indian households bought a digital device over "
        f"the survey's 365-day reference period ({n1(p_all)}%), mostly inexpensive audio accessories; about one in "
        f"{words(round(100 / p_mob))} bought a mobile handset ({n1(p_mob)}%) and about one in "
        f"{words(round(100 / p_com, -1))} a computer ({n2(p_com)}%). Device spending rises more than proportionally with consumption (elasticity "
        f"{n2(el['est'])}), more so in rural ({n2(rur['elast_overall'])}) than in urban areas "
        f"({n2(urb['elast_overall'])}), and is far more concentrated than consumption. Urban–rural differences in "
        "purchasing disappear once consumption and household characteristics are controlled for, while State "
        "differences persist. Repairs are a large part of poorer households' device spending, and recorded "
        "second-hand purchases are rare.")
    pp.para("The findings suggest the following recommendations.", indent=True)
    pp.bullets([
        "*Firms*: segment by consumption level and State rather than by rural or urban status; pair entry handsets "
        "with financing; strengthen repair networks in lower-income markets.",
        "*Policy*: computers are both the most unequally distributed and the most consumption-elastic category, "
        "which points to affordability as the main barrier to wider computer access.",
        "*Official statistics*: separate smartphones, feature phones, laptops and tablets in future survey rounds, "
        "and record quantities for audio devices.",
        "*Future research*: compare with HCES 2023–24 to measure change, adjust for regional prices, and validate "
        "the segment patterns against firm-level sales data.",
    ])
