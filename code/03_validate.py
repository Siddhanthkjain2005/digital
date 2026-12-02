"""Step 3 - validate the processed data against official published HCES 2022-23 figures.

If our processing of the raw files is right, it must reproduce what MoSPI published:
  * households surveyed (Report 591, Table 1.1),
  * average MPCE by sector and State/UT (Statement 1),
  * durable-goods spending per person (Statements 3R/3U, row 30),
  * relative standard errors of average MPCE (Table C1) - a check on our variance method.
The pipeline stops if all-India MPCE differs from the published value by more than
config.MPCE_TOLERANCE_PCT per cent.

Outputs: outputs/tables/T02_validation_national.csv, T02b_validation_states.csv,
         outputs/logs/validation.md
"""
import json
import sys

import numpy as np
import pandas as pd

import config as C
import survey as sv
from report_utils import md_table


def main():
    hh = pd.read_csv(C.PROCESSED / "hces2022_dde_household.csv.gz", low_memory=False)
    d = sv.Design(hh["strata_id"], hh["psu_id"], hh["w"])
    pub = json.loads((C.REFERENCE / "published_allindia.json").read_text())["all_india"]
    s1 = pd.read_csv(C.REFERENCE / "published_statement1_mpce.csv").set_index("state_name")
    c1 = pd.read_csv(C.REFERENCE / "published_tableC1_rse_ci.csv").set_index("state_name")
    s3 = pd.read_csv(C.REFERENCE / "published_statement3_durable.csv").set_index("state_name")
    rows = []
    for code, name in C.SECTOR_CODES.items():
        key = name.lower()
        dom = (hh["sector"] == code).to_numpy()
        n = int(dom.sum())
        rows.append({"check": f"Households surveyed - {name}", "ours": n,
                     "published": pub["households_surveyed"][key], "ours_rse_pct": None,
                     "published_rse_pct": None})
        m = sv.ratio(d, hh["P1"] * hh["mpce"], hh["P1"], dom)
        rows.append({"check": f"Average MPCE (Rs) - {name}", "ours": m["est"],
                     "published": pub["mpce"][key], "ours_rse_pct": 100 * m["se"] / m["est"],
                     "published_rse_pct": pub["rse_mpce_pct"][key]})
        dg = sv.ratio(d, hh["P1"] * hh["durable_pc"], hh["P1"], dom)
        rows.append({"check": f"Durable goods per person, 30 days (Rs) - {name}", "ours": dg["est"],
                     "published": pub["durable_goods_pc_30d"][key],
                     "ours_rse_pct": 100 * dg["se"] / dg["est"], "published_rse_pct": None})
        # why imputed rent (item 539) is excluded: including it overstates MPCE by exactly its mean
        mi = sv.ratio(d, hh["P1"] * (hh["mpce"] + hh["imputed_rent_pc"]), hh["P1"], dom)
        ir = sv.ratio(d, hh["P1"] * hh["imputed_rent_pc"], hh["P1"], dom)
        rows.append({"check": f"MPCE if imputed rent (item 539) were included - {name}", "ours": mi["est"],
                     "published": pub["mpce"][key], "ours_rse_pct": None, "published_rse_pct": None})
        rows.append({"check": f"Mean imputed rent per person (Rs) - {name}", "ours": ir["est"],
                     "published": None, "ours_rse_pct": None, "published_rse_pct": None})
    nat = pd.DataFrame(rows)
    nat["diff_pct"] = 100 * (nat["ours"] - nat["published"]) / nat["published"]
    nat.to_csv(C.TABLES / "T02_validation_national.csv", index=False)

    st = []
    for (code, sec), g in hh.groupby(["state_name", "sector"]):
        dom = ((hh["state_name"] == code) & (hh["sector"] == sec) & (hh["special_stratum"] != 1)).to_numpy()
        m = sv.ratio(d, hh["P1"] * hh["mpce"], hh["P1"], dom)
        dg = sv.ratio(d, hh["P1"] * hh["durable_pc"], hh["P1"], dom)
        sn = "rural" if sec == 1 else "urban"
        st.append({"state_name": code, "sector": C.SECTOR_CODES[sec], "n_households": int(dom.sum()),
                   "mpce_ours": m["est"], "mpce_published": s1[f"mpce_{sn}"].get(code, np.nan),
                   "rse_ours_pct": 100 * m["se"] / m["est"],
                   "rse_published_pct": c1[f"rse_{sn}_pct"].get(code, np.nan),
                   "durable_ours": dg["est"], "durable_published": s3[f"durable_{sn}"].get(code, np.nan)})
    st = pd.DataFrame(st)
    st["mpce_diff_pct"] = 100 * (st["mpce_ours"] - st["mpce_published"]) / st["mpce_published"]
    st["durable_diff_pct"] = 100 * (st["durable_ours"] - st["durable_published"]) / st["durable_published"]
    st.to_csv(C.TABLES / "T02b_validation_states.csv", index=False)

    W = hh["w"].sum()
    P = (hh["w"] * hh["P1"]).sum()
    lines = ["# Validation against published HCES 2022-23 estimates", "",
             md_table(nat, 3),
             "", f"State x sector cells: {len(st)}; median |MPCE difference| = "
             f"{st['mpce_diff_pct'].abs().median():.3f}%; max = {st['mpce_diff_pct'].abs().max():.3f}%",
             f"Median |durable-goods difference| = {st['durable_diff_pct'].abs().median():.3f}%",
             f"RSE ratio ours/published (median over cells) = "
             f"{(st['rse_ours_pct'] / st['rse_published_pct']).median():.3f}",
             "", f"Sum of multipliers (estimated households) = {W:,.0f}; "
             f"estimated persons = {P:,.0f}"]
    (C.LOGS / "validation.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    worst = nat.loc[nat["check"].str.startswith("Average MPCE (Rs)"), "diff_pct"].abs().max()
    if not np.isfinite(worst) or worst > C.MPCE_TOLERANCE_PCT:
        sys.exit(f"VALIDATION GATE FAILED: all-India MPCE differs by {worst:.3f}% "
                 f"(tolerance {C.MPCE_TOLERANCE_PCT}%). Fix construction before analysis.")
    print("Validation gate passed.")


if __name__ == "__main__":
    main()
