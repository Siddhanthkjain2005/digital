"""Step 4 - survey-weighted descriptive analysis (Objectives 1-4).

All estimates use household multipliers; 95% confidence intervals come from Taylor
linearisation with FSUs as PSUs within strata. Spending refers to the last 365 days.

Outputs (outputs/tables):
  T03_groups.csv            participation, spending and composition: India, sector, quintile,
                            sector x quintile
  T03b_gaps.csv             design-based tests: urban-rural and Q5-Q1 gaps (overall and
                            within quintiles)
  T03c_sector_quintiles.csv same indicators with sector-specific quintiles (robustness)
  T04_categories.csv        mobile / computer / audio indicators by group
  T05_states.csv            State/UT indicators and market-typology quadrant
  T06_market_size.csv       annual household spending totals (Rs crore) by category/component
  T12_segments.csv          ten sector x quintile segments with volume and value shares
  T13_concentration.csv     concentration indices of device spending over adjusted MPCE
  T14_possession.csv        possession of mobile handsets and laptops/PCs on the survey date
  fig_data_concentration.csv
"""
import numpy as np
import pandas as pd

import config as C
import survey as sv
from report_utils import est_cols, md_table

QL = dict(enumerate(C.QUINTILE_LABELS, start=1))


def load():
    hh = pd.read_csv(C.PROCESSED / "hces2022_dde_household.csv.gz", low_memory=False)
    d = sv.Design(hh["strata_id"], hh["psu_id"], hh["w"])
    return hh, d


def weight_scale(hh):
    """Multipliers should sum to India's households; rescale by 1/100 if stored with 2 decimals."""
    persons = (hh["w"] * hh["P1"]).sum()
    return (0.01 if persons > 5e9 else 1.0), persons


def indicators(hh, d, mask, label, scale):
    m = np.asarray(mask, dtype=bool)
    r = {"group": label, "n_households": int(m.sum()), "n_buyers": int((m & (hh["Y"] == 1)).sum()),
         "est_households_mn": float(hh.loc[m, "w"].sum() * scale / 1e6)}
    r.update(est_cols("participation_pct", sv.ratio(d, hh["Y"], None, m), 100))
    r.update(est_cols("mean_A_all_hh", sv.ratio(d, hh["A"], None, m)))
    r.update(est_cols("mean_A_buyers", sv.ratio(d, hh["A"], hh["Y"], m)))
    r.update(est_cols("mean_D_all_hh", sv.ratio(d, hh["D"], None, m)))
    r.update(est_cols("share_new_pct", sv.ratio(d, hh["F"], hh["D"], m), 100))
    r.update(est_cols("share_second_pct", sv.ratio(d, hh["S"], hh["D"], m), 100))
    r.update(est_cols("share_repair_pct", sv.ratio(d, hh["R"], hh["D"], m), 100))
    r.update(est_cols("repair_incidence_pct", sv.ratio(d, hh["any_repair"], None, m), 100))
    r.update(est_cols("second_hand_incidence_pct", sv.ratio(d, hh["any_second"], None, m), 100))
    r.update(est_cols("hire_purchase_pct_of_new_buyers", sv.ratio(d, hh["hire_any"], hh["any_new"], m), 100))
    r["small_cell_flag"] = r["n_buyers"] < C.SMALL_CELL
    return r


def group_masks(hh, qvar="quintile"):
    v = hh["valid_mpce"] == 1
    out = [("All India", np.ones(len(hh), bool))]
    out += [(f"{n}", (hh["sector"] == s).to_numpy()) for s, n in C.SECTOR_CODES.items()]
    out += [(QL[q], (v & (hh[qvar] == q)).to_numpy()) for q in range(1, 6)]
    out += [(f"{n} {QL[q]}", (v & (hh["sector"] == s) & (hh[qvar] == q)).to_numpy())
            for s, n in C.SECTOR_CODES.items() for q in range(1, 6)]
    return out


def main():
    hh, d = load()
    scale, persons = weight_scale(hh)
    print(f"Estimated persons from multipliers: {persons:,.0f} -> weight scale {scale}")

    # ---------------- T03 groups
    T3 = pd.DataFrame([indicators(hh, d, m, lab, scale) for lab, m in group_masks(hh)])
    T3.to_csv(C.TABLES / "T03_groups.csv", index=False)
    T3c = pd.DataFrame([indicators(hh, d, m, lab, scale) for lab, m in group_masks(hh, "quintile_sector")
                        if lab.startswith(("Rural ", "Urban "))])
    T3c.to_csv(C.TABLES / "T03c_sector_quintiles.csv", index=False)

    # ---------------- T03b gaps (design-based z-tests)
    gaps = []
    v = hh["valid_mpce"] == 1

    def gap(name, ma, mb, var, den=None, mult=1.0):
        ea = sv.ratio(d, hh[var], None if den is None else hh[den], ma)
        eb = sv.ratio(d, hh[var], None if den is None else hh[den], mb)
        t = sv.difference(d, ea, eb)
        gaps.append({"comparison": name, "indicator": var if den is None else f"{var}/{den}",
                     "a": ea["est"] * mult, "b": eb["est"] * mult, "diff": t["diff"] * mult,
                     "diff_lo": t["lo"] * mult, "diff_hi": t["hi"] * mult, "z": t["z"], "p": t["p"]})

    urb, rur = (hh["sector"] == 2).to_numpy(), (hh["sector"] == 1).to_numpy()
    q5, q1 = (v & (hh["quintile"] == 5)).to_numpy(), (v & (hh["quintile"] == 1)).to_numpy()
    for var, den, mult in (("Y", None, 100), ("A", "Y", 1), ("S", "D", 100), ("R", "D", 100)):
        gap("Urban - Rural", urb, rur, var, den, mult)
        gap("Q5 - Q1", q5, q1, var, den, mult)
        for q in range(1, 6):
            gap(f"Urban - Rural within {QL[q]}", (urb & v & (hh["quintile"] == q)).to_numpy(),
                (rur & v & (hh["quintile"] == q)).to_numpy(), var, den, mult)
    pd.DataFrame(gaps).to_csv(C.TABLES / "T03b_gaps.csv", index=False)

    # ---------------- T04 categories
    rows = []
    for cat in C.BASKET.values():
        for lab, m in group_masks(hh)[:8]:
            r = {"category": cat, "group": lab, "n_buyers": int((m & (hh[f"Y_{cat}"] == 1)).sum())}
            r.update(est_cols("participation_pct", sv.ratio(d, hh[f"Y_{cat}"], None, m), 100))
            r.update(est_cols("mean_A_buyers", sv.ratio(d, hh[f"A_{cat}"], hh[f"Y_{cat}"], m)))
            r.update(est_cols("share_of_basket_A_pct", sv.ratio(d, hh[f"A_{cat}"], hh["A"], m), 100))
            r.update(est_cols("share_second_pct", sv.ratio(d, hh[f"S_{cat}"], hh[f"D_{cat}"], m), 100))
            r.update(est_cols("share_repair_pct", sv.ratio(d, hh[f"R_{cat}"], hh[f"D_{cat}"], m), 100))
            r.update(est_cols("hire_pct_of_new_buyers",
                              sv.ratio(d, hh[f"hire_{cat}"], (hh[f"F_{cat}"] > 0).astype(float), m), 100))
            rows.append(r)
    pd.DataFrame(rows).to_csv(C.TABLES / "T04_categories.csv", index=False)

    # ---------------- T05 states + quadrant typology
    nat = T3.iloc[0]
    st = []
    for name in sorted(hh["state_name"].dropna().unique()):
        m = ((hh["state_name"] == name) & (hh["special_stratum"] != 1)).to_numpy()
        r = indicators(hh, d, m, name, scale)
        r["urban_share_hh_pct"] = 100 * hh.loc[m, "w"].mul(hh.loc[m, "urban"]).sum() / hh.loc[m, "w"].sum()
        st.append(r)
    T5 = pd.DataFrame(st)
    hiP = T5["participation_pct"] >= nat["participation_pct"]
    hiS = T5["mean_A_buyers"] >= nat["mean_A_buyers"]
    T5["typology"] = np.select([hiP & hiS, hiP & ~hiS, ~hiP & hiS],
                               ["High reach, high value", "High reach, lower value",
                                "Lower reach, high value"], "Lower reach, lower value")
    T5.to_csv(C.TABLES / "T05_states.csv", index=False)

    # ---------------- T06 market size (annual totals)
    ok_scale = 1.2e9 < persons * scale < 1.6e9
    rows = []
    for cat in list(C.BASKET.values()) + ["all"]:
        sfx = "" if cat == "all" else f"_{cat}"
        for comp, lab in (("F", "First-hand purchases"), ("S", "Second-hand purchases"),
                          ("R", "Repair & maintenance"), ("D", "Total")):
            t = sv.total(d, hh[f"{comp}{sfx}"])
            rows.append({"category": cat, "component": lab, "total_rs_crore": t["est"] * scale / 1e7,
                         "lo": t["lo"] * scale / 1e7, "hi": t["hi"] * scale / 1e7,
                         "weights_plausible": ok_scale})
    pd.DataFrame(rows).to_csv(C.TABLES / "T06_market_size.csv", index=False)

    # ---------------- T12 segments (sector x quintile)
    seg = T3[T3["group"].str.contains("Q") & T3["group"].str.startswith(("Rural", "Urban"))].copy()
    tot_w = hh.loc[v, "w"].sum()
    tot_buy = hh.loc[v, "w"].mul(hh.loc[v, "Y"]).sum()
    tot_A = hh.loc[v, "w"].mul(hh.loc[v, "A"]).sum()
    shares = []
    for lab, m in group_masks(hh)[8:]:
        shares.append({"group": lab,
                       "households_share_pct": 100 * hh.loc[m, "w"].sum() / tot_w,
                       "buyers_share_pct": 100 * hh.loc[m, "w"].mul(hh.loc[m, "Y"]).sum() / tot_buy,
                       "value_share_pct": 100 * hh.loc[m, "w"].mul(hh.loc[m, "A"]).sum() / tot_A})
    seg = seg.merge(pd.DataFrame(shares), on="group")
    seg.to_csv(C.TABLES / "T12_segments.csv", index=False)

    # ---------------- T13 concentration over adjusted MPCE
    vv = v.to_numpy()
    dv = sv.Design(hh.loc[vv, "strata_id"], hh.loc[vv, "psu_id"], hh.loc[vv, "w"])
    sub = hh.loc[vv]
    rows, curves = [], []
    for lab, var in (("Device acquisition A (all)", "A"), ("Mobile", "A_mobile"),
                     ("Computer", "A_computer"), ("Audio", "A_audio"), ("Repairs R", "R"),
                     ("Second-hand S", "S"), ("Adjusted MPCE x size (total consumption)", None)):
        y = sub["mpce_adj"] * sub["P1"] if var is None else sub[var]
        c = sv.concentration(dv, y, sub["mpce_adj"])
        rows.append({"outcome": lab, "concentration_index": c["est"], "lo": c["lo"], "hi": c["hi"]})
        cv = c["curve"].iloc[np.linspace(0, len(c["curve"]) - 1, 201).astype(int)].copy()
        cv["outcome"] = lab
        curves.append(cv)
    pd.DataFrame(rows).to_csv(C.TABLES / "T13_concentration.csv", index=False)
    pd.concat(curves).to_csv(C.TABLES / "fig_data_concentration.csv", index=False)

    # ---------------- T14 possession of devices on the survey date (Section 4.3)
    rows = []
    for lab, m in group_masks(hh)[:8]:
        r = {"group": lab}
        for var, name in (("has_mobile", "owns_mobile_pct"), ("has_laptop", "owns_laptop_pc_pct"),
                          ("free_device", "received_free_device_pct"), ("Y_mobile", "bought_mobile_pct")):
            r.update(est_cols(name, sv.ratio(d, hh[var], None, m), 100))
        rows.append(r)
    pd.DataFrame(rows).to_csv(C.TABLES / "T14_possession.csv", index=False)

    show = ["group", "n_households", "participation_pct", "participation_pct_lo", "participation_pct_hi",
            "mean_A_buyers", "share_second_pct", "share_repair_pct"]
    txt = ["# Descriptive results (survey-weighted)", "", md_table(T3[show], 1), "",
           md_table(pd.DataFrame(gaps).query("comparison in ['Urban - Rural', 'Q5 - Q1']"), 3), "",
           md_table(pd.DataFrame(rows), 3)]
    (C.LOGS / "descriptive_summary.md").write_text("\n".join(txt) + "\n")
    print("\n".join(txt))


if __name__ == "__main__":
    main()
