"""Step 7 - interactive dashboard: exploratory data analysis (EDA) and results in one web page.

Part 1 (EDA) computes exploratory summaries from the processed household file and saves them
as E-tables in outputs/tables, so every number on the dashboard can be traced to a CSV file:
  E01_missing_values.csv       missing values in the analysis variables
  E02_spend_distribution.csv   buying households by amount spent (ranges), by device category
  E03_spend_quantiles.csv      spread of spending among buyers (weighted percentiles), by group
  E04_mpce_distribution.csv    households by adjusted-MPCE range: all India, rural, urban
  E05_quintile_cutoffs.csv     adjusted-MPCE range covered by each national quintile
  E06_group_profiles.csv       purchase participation and spending by household characteristic
  E07_correlations.csv         weighted correlations between household variables
  E08_category_profiles.csv    category participation and spending by sector x quintile
  E09_possession_profiles.csv  ownership of mobile handsets and laptops/PCs by sector x quintile
  E10_sample.csv               sample size and survey-design summary
All estimates use the household multipliers; confidence intervals are design-based (as in step 4).

Part 2 (build) packs every result table into one self-contained page,
dashboard/Digital Device Spending Dashboard.html. The page code lives in code/dashboard/ and the
D3 charting library (code/dashboard/vendor/d3.min.js, ISC licence) is copied into the page, so it
opens offline in any modern browser.

    python 07_dashboard.py            # EDA tables, then the page
    python 07_dashboard.py --build    # rebuild the page from the existing tables only
"""
from importlib import import_module
import csv
import json
import sys
from datetime import date

import numpy as np
import pandas as pd

from assistant.site_ui import page_with_nav
import config as C
import survey as sv
from report_utils import est_cols

SRC = C.CODE / "dashboard"
OUT_DIR = C.PHASE2 / "dashboard"
PAGE = OUT_DIR / "Digital Device Spending Dashboard.html"
QL = dict(enumerate(C.QUINTILE_LABELS, start=1))
CATS = ["mobile", "computer", "audio"]
SECTORS = [("All India", None), ("Rural", 1), ("Urban", 2)]

SPEND_EDGES = [0, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000, np.inf]
MPCE_EDGES = [0, 1500, 2000, 2500, 3000, 4000, 5000, 7500, 10000, 15000, np.inf]

# household characteristics compared on the dashboard: (variable, plain name, [(code, label), ...])
CHARACTERISTICS = [
    ("quintile", "Household spending level", [(q, QL[q]) for q in range(1, 6)]),
    ("head_edu_grp", "Education of household head",
     [(v, v) for v in ["Not literate", "Up to primary", "Middle", "Secondary", "Higher secondary",
                       "Graduate & above"]]),
    ("head_age_grp", "Age of household head",
     [("<35", "Under 35"), ("35-49", "35-49"), ("50-64", "50-64"), ("65+", "65 and over")]),
    ("size_grp", "Household size",
     [("1", "1 person"), ("2", "2 persons"), ("3-4", "3-4 persons"), ("5-6", "5-6 persons"),
      ("7+", "7 or more")]),
    ("hh_type_grp", "Household type (main income)",
     [(v, v) for v in ["Self-employed", "Regular wage/salary", "Casual labour", "Others"]]),
    ("social_grp", "Social group",
     [("ST", "Scheduled Tribe"), ("SC", "Scheduled Caste"), ("OBC", "Other Backward Class"),
      ("Others", "Others")]),
    ("internet_grp", "Members who use the internet",
     [("0", "None"), ("1", "1 member"), ("2", "2 members"), ("3+", "3 or more")]),
    ("youth_grp", "Members aged 15-29",
     [("0", "None"), ("1", "1 member"), ("2+", "2 or more")]),
    ("head_sex", "Sex of household head", [("Male", "Male head"), ("Female", "Female head")]),
]

MISSING_VARS = [
    ("mpce_adj", "Monthly spending per person, devices excluded (adjusted MPCE)", "All analyses"),
    ("A", "Spending on buying devices (new and second-hand)", "All analyses"),
    ("R", "Spending on device repairs", "Descriptive analysis"),
    ("w", "Survey weight (multiplier)", "All analyses"),
    ("state_name", "State/UT", "All analyses"),
    ("P1", "Household size", "Models"),
    ("head_age_grp", "Age group of household head", "Models"),
    ("head_female", "Sex of household head", "Models"),
    ("head_edu_grp", "Education level of household head", "Models"),
    ("hh_type_grp", "Household type (main source of income)", "Models"),
    ("social_grp", "Social group", "Models"),
    ("n_internet", "Members who use the internet", "Extended model"),
    ("n_youth", "Members aged 15-29", "Extended model"),
    ("has_mobile", "Owns a mobile handset", "Descriptive analysis"),
    ("has_laptop", "Owns a laptop or PC", "Descriptive analysis"),
    ("head_edu_years", "Years of schooling of household head", "Not used"),
]

CORR_VARS = [
    ("ln_mpce_adj", "Spending per person (log)"),
    ("P1", "Household size"),
    ("n_children", "Children under 15"),
    ("n_youth", "Members aged 15-29"),
    ("n_elderly", "Members aged 60+"),
    ("n_internet", "Internet users"),
    ("edu_rank", "Education of head"),
    ("head_age", "Age of head"),
    ("urban", "Urban household"),
    ("Y", "Bought a device"),
    ("ln1p_A", "Device spending (log)"),
]
EDU_RANK = {"Not literate": 0, "Up to primary": 1, "Middle": 2, "Secondary": 3, "Higher secondary": 4,
            "Graduate & above": 5}


# =============================================================================== Part 1: EDA
def load():
    hh = pd.read_csv(C.PROCESSED / "hces2022_dde_household.csv.gz", low_memory=False)
    d = sv.Design(hh["strata_id"], hh["psu_id"], hh["w"])
    scale = 0.01 if (hh["w"] * hh["P1"]).sum() > 5e9 else 1.0
    hh["internet_grp"] = pd.cut(hh["n_internet"], [-1, 0, 1, 2, 1e9], labels=["0", "1", "2", "3+"]).astype(str)
    hh["youth_grp"] = pd.cut(hh["n_youth"], [-1, 0, 1, 1e9], labels=["0", "1", "2+"]).astype(str)
    hh["head_sex"] = np.where(hh["head_female"] == 1, "Female", np.where(hh["head_female"] == 0, "Male", None))
    hh["edu_rank"] = hh["head_edu_grp"].map(EDU_RANK)
    hh["ln1p_A"] = np.log1p(hh["A"])
    return hh, d, scale


def sector_mask(hh, code):
    return np.ones(len(hh), bool) if code is None else (hh["sector"] == code).to_numpy()


def missing_values(hh):
    rows = []
    for v, label, used in MISSING_VARS:
        n = int(hh[v].isna().sum())
        note = ""
        if v == "social_grp" and n:
            note = "Not reported; these households are left out of the models only."
        if v == "head_edu_years" and n:
            nl = int((hh[v].isna() & (hh["head_edu_grp"] == "Not literate")).sum())
            note = (f"{nl:,} of these heads are not literate (no years of schooling); the grouped "
                    "education level, which is complete, is used instead.")
        rows.append({"variable": v, "description": label, "used_in": used, "n_missing": n,
                     "pct_missing": n / len(hh) * 100, "note": note})
    return pd.DataFrame(rows)


def binned_shares(values, weights, edges):
    v, w = np.asarray(values, float), np.asarray(weights, float)
    idx = np.digitize(v, edges[1:-1], right=False)
    out = []
    for b in range(len(edges) - 1):
        m = idx == b
        out.append({"bin": b, "bin_lo": edges[b], "bin_hi": edges[b + 1] if np.isfinite(edges[b + 1]) else None,
                    "n": int(m.sum()), "share_pct": w[m].sum() / w.sum() * 100})
    return out


def spend_distribution(hh):
    rows = []
    for cat in ["all"] + CATS:
        a = hh["A"] if cat == "all" else hh[f"A_{cat}"]
        m = (a > 0).to_numpy()
        for r in binned_shares(a[m], hh.loc[m, "w"], SPEND_EDGES):
            rows.append({"category": cat, **r})
    return pd.DataFrame(rows).rename(columns={"n": "n_buyers"})


def group_masks(hh):
    v = (hh["valid_mpce"] == 1).to_numpy()
    out = [("All India", np.ones(len(hh), bool)), ("Rural", sector_mask(hh, 1)), ("Urban", sector_mask(hh, 2))]
    out += [(QL[q], v & (hh["quintile"] == q).to_numpy()) for q in range(1, 6)]
    return out


def spend_quantiles(hh):
    probs = [0.10, 0.25, 0.50, 0.75, 0.90, 0.99]
    rows = []
    for cat in ["all"] + CATS:
        a = hh["A"] if cat == "all" else hh[f"A_{cat}"]
        for label, gm in group_masks(hh):
            m = gm & (a > 0).to_numpy()
            if m.sum() == 0:
                continue
            w = hh.loc[m, "w"].to_numpy()
            q = sv.weighted_quantiles(a[m], w, probs)
            rows.append({"category": cat, "group": label, "n_buyers": int(m.sum()),
                         "mean": float(np.average(a[m], weights=w)),
                         **{f"p{int(p * 100)}": float(x) for p, x in zip(probs, q)},
                         "small_cell_flag": bool(m.sum() < C.SMALL_CELL)})
    return pd.DataFrame(rows)


def mpce_distribution(hh):
    rows = []
    ok = (hh["valid_mpce"] == 1).to_numpy()
    for label, code in SECTORS:
        m = ok & sector_mask(hh, code)
        for r in binned_shares(hh.loc[m, "mpce_adj"], hh.loc[m, "w"], MPCE_EDGES):
            rows.append({"sector": label, **r})
    return pd.DataFrame(rows).rename(columns={"n": "n_households"})


def quintile_cutoffs(hh):
    ok = hh["valid_mpce"] == 1
    tot = hh.loc[ok, "w"].sum()
    rows = []
    for q in range(1, 6):
        g = hh[ok & (hh["quintile"] == q)]
        rows.append({"quintile": q, "group": QL[q], "mpce_min": g["mpce_adj"].min(), "mpce_max": g["mpce_adj"].max(),
                     "n_households": len(g), "share_pct": g["w"].sum() / tot * 100})
    return pd.DataFrame(rows)


def level_mask(hh, var, code):
    if var == "quintile":
        return ((hh["valid_mpce"] == 1) & (hh["quintile"] == code)).to_numpy()
    return (hh[var].astype(str) == str(code)).to_numpy()


def group_profiles(hh, d, scale):
    rows = []
    for sec, code in SECTORS:
        sm = sector_mask(hh, code)
        w_sec = hh.loc[sm, "w"].sum()
        for var, cname, levels in CHARACTERISTICS:
            for order, (lv, label) in enumerate(levels):
                m = sm & level_mask(hh, var, lv)
                r = {"sector": sec, "characteristic": var, "characteristic_label": cname, "level": str(lv),
                     "level_label": label, "order": order, "n_households": int(m.sum()),
                     "n_buyers": int((m & (hh["Y"] == 1).to_numpy()).sum()),
                     "est_households_mn": float(hh.loc[m, "w"].sum() * scale / 1e6),
                     "households_share_pct": float(hh.loc[m, "w"].sum() / w_sec * 100)}
                r.update(est_cols("participation_pct", sv.ratio(d, hh["Y"], None, m), 100))
                r.update(est_cols("mean_A_buyers", sv.ratio(d, hh["A"], hh["Y"], m)))
                r.update(est_cols("mean_A_all_hh", sv.ratio(d, hh["A"], None, m)))
                r.update(est_cols("share_repair_pct", sv.ratio(d, hh["R"], hh["D"], m), 100))
                r["small_cell_flag"] = r["n_buyers"] < C.SMALL_CELL
                rows.append(r)
    return pd.DataFrame(rows)


def correlations(hh):
    names = [v for v, _ in CORR_VARS]
    X = hh[names].astype(float)
    ok = X.notna().all(axis=1).to_numpy()
    Xv, w = X.to_numpy()[ok], hh.loc[ok, "w"].to_numpy()
    mu = np.average(Xv, axis=0, weights=w)
    Z = Xv - mu
    cov = (Z * w[:, None]).T @ Z / w.sum()
    sd = np.sqrt(np.diag(cov))
    R = cov / np.outer(sd, sd)
    labels = dict(CORR_VARS)
    rows = [{"var_x": a, "label_x": labels[a], "var_y": b, "label_y": labels[b], "i": i, "j": j, "r": float(R[i, j]),
             "n": int(ok.sum())} for i, a in enumerate(names) for j, b in enumerate(names)]
    return pd.DataFrame(rows)


def category_profiles(hh, d):
    rows = []
    v = (hh["valid_mpce"] == 1).to_numpy()
    for cat in CATS:
        Y, A, R, Dv = hh[f"Y_{cat}"], hh[f"A_{cat}"], hh[f"R_{cat}"], hh[f"D_{cat}"]
        for sec, code in SECTORS:
            sm = sector_mask(hh, code)
            for label, gm in [("All", sm)] + [(QL[q], sm & v & (hh["quintile"] == q).to_numpy()) for q in range(1, 6)]:
                r = {"category": cat, "sector": sec, "group": label, "n_households": int(gm.sum()),
                     "n_buyers": int((gm & (Y == 1).to_numpy()).sum())}
                r.update(est_cols("participation_pct", sv.ratio(d, Y, None, gm), 100))
                r.update(est_cols("mean_A_buyers", sv.ratio(d, A, Y, gm)))
                r.update(est_cols("share_repair_pct", sv.ratio(d, R, Dv, gm), 100))
                r["small_cell_flag"] = r["n_buyers"] < C.SMALL_CELL
                rows.append(r)
    return pd.DataFrame(rows)


def possession_profiles(hh, d):
    rows = []
    v = (hh["valid_mpce"] == 1).to_numpy()
    for sec, code in SECTORS:
        sm = sector_mask(hh, code)
        for label, gm in [("All", sm)] + [(QL[q], sm & v & (hh["quintile"] == q).to_numpy()) for q in range(1, 6)]:
            r = {"sector": sec, "group": label, "n_households": int(gm.sum())}
            r.update(est_cols("owns_mobile_pct", sv.ratio(d, hh["has_mobile"], None, gm), 100))
            r.update(est_cols("owns_laptop_pc_pct", sv.ratio(d, hh["has_laptop"], None, gm), 100))
            rows.append(r)
    return pd.DataFrame(rows)


def sample_summary(hh, scale):
    over = int((hh["share_internet"] > 1).sum())     # share = internet users / members aged 5+
    rows = [
        ("households", len(hh), "Households surveyed (all three questionnaires)"),
        ("rural", int((hh["sector"] == 1).sum()), "Rural households surveyed"),
        ("urban", int((hh["sector"] == 2).sum()), "Urban households surveyed"),
        ("buyers", int((hh["Y"] == 1).sum()), "Surveyed households that bought a device (last 365 days)"),
        ("zero_spenders_pct", float(hh.loc[hh["Y"] == 0, "w"].sum() / hh["w"].sum() * 100),
         "Households that bought no device (weighted %)"),
        ("psus", int(hh["psu_id"].nunique()), "First-stage units (villages and urban blocks)"),
        ("strata", int(hh["strata_id"].nunique()), "Variance strata (State x sector x stratum x sub-stratum)"),
        ("states", int(hh["state_name"].nunique()), "States and Union Territories"),
        ("est_households_mn", float(hh["w"].sum() * scale / 1e6), "Households represented (million)"),
        ("est_persons_mn", float((hh["w"] * hh["P1"]).sum() * scale / 1e6), "Persons represented (million)"),
        ("internet_share_over_1", over,
         "Households reporting more internet users than members aged 5+ (children under 5 recorded as users)"),
    ]
    return pd.DataFrame(rows, columns=["metric", "value", "description"])


def run_eda():
    hh, d, scale = load()
    out = {
        "E01_missing_values": missing_values(hh),
        "E02_spend_distribution": spend_distribution(hh),
        "E03_spend_quantiles": spend_quantiles(hh),
        "E04_mpce_distribution": mpce_distribution(hh),
        "E05_quintile_cutoffs": quintile_cutoffs(hh),
        "E06_group_profiles": group_profiles(hh, d, scale),
        "E07_correlations": correlations(hh),
        "E08_category_profiles": category_profiles(hh, d),
        "E09_possession_profiles": possession_profiles(hh, d),
        "E10_sample": sample_summary(hh, scale),
    }
    for name, df in out.items():
        df.to_csv(C.TABLES / f"{name}.csv", index=False)
        print(f"  {name}: {len(df)} rows")
    # consistency checks against the step-4 tables (same estimators, same data)
    t3 = pd.read_csv(C.TABLES / "T03_groups.csv").set_index("group")
    g6 = out["E06_group_profiles"]
    q = g6[(g6["sector"] == "All India") & (g6["characteristic"] == "quintile")].set_index("level_label")
    gap = (q["participation_pct"] - t3.loc[q.index, "participation_pct"]).abs().max()
    t14 = pd.read_csv(C.TABLES / "T14_possession.csv").set_index("group")
    e9 = out["E09_possession_profiles"]
    e9a = e9[(e9["sector"] == "All India") & (e9["group"] != "All")].set_index("group")
    gap2 = (e9a["owns_mobile_pct"] - t14.loc[e9a.index, "owns_mobile_pct"]).abs().max()
    print(f"  check vs T03 (quintile participation): max difference {gap:.2e} points")
    print(f"  check vs T14 (mobile ownership by quintile): max difference {gap2:.2e} points")
    assert gap < 1e-6 and gap2 < 1e-6, "EDA estimates do not reproduce the step-4 tables"


# =============================================================================== Part 2: build
TABLE_FILES = ["T01_sample_flow", "T02_validation_national", "T02b_validation_states", "T03_groups", "T03b_gaps",
               "T04_categories", "T05_states", "T06_market_size", "T07_logit", "T07b_joint_tests", "T08_gamma",
               "T09_two_part_effects", "T09b_category_models", "T09c_engel_curve", "T10_diagnostics",
               "T10b_calibration", "T11_sensitivity", "T12_segments", "T13_concentration", "T14_possession",
               "E01_missing_values", "E02_spend_distribution", "E03_spend_quantiles", "E04_mpce_distribution",
               "E05_quintile_cutoffs", "E06_group_profiles", "E07_correlations", "E08_category_profiles",
               "E09_possession_profiles", "E10_sample", "fig_data_state_codes"]


COMPARISON_TABLES = ["T15_model_comparison", "T15b_model_comparison_folds",
                     "T15c_fold_provenance", "T15d_model_specs",
                     "T15e_oof_calibration", "T15f_oof_subgroups"]


def records(df):
    df = df.astype(object).where(pd.notna(df), None)
    return df.to_dict(orient="records")


def concentration_curves():
    c = pd.read_csv(C.TABLES / "fig_data_concentration.csv")
    out = []
    for name, g in c.groupby("outcome", sort=False):
        g = g.sort_values("pop_share")
        grid = np.linspace(0, 1, 101)
        out += [{"outcome": name, "pop_share": float(p), "y_share": float(np.interp(p, g["pop_share"], g["y_share"]))}
                for p in grid]
    return out


def build_page():
    missing = [n for n in TABLE_FILES if not (C.TABLES / f"{n}.csv").exists()]
    if missing:
        raise SystemExit(f"Missing tables (run the earlier steps first): {', '.join(missing)}")
    optional = [n for n in COMPARISON_TABLES if (C.TABLES / f"{n}.csv").is_file()]
    table_files = TABLE_FILES + optional + ["T15_spending_gap"]
    sources = C.PHASE2 / "data" / "sources"
    with (sources / "india_brand_shipments_2023.csv").open() as stream:
        brand_rows = list(csv.DictReader(stream))
    retrieval_file = C.OUT / "rag-comparison" / "brand_graph_benchmark.csv"
    brand_retrieval = records(pd.read_csv(retrieval_file))
    scoring_file = C.TABLES / "dashboard_scoring.json"
    data = {"meta": {"built": date.today().isoformat(), "source": "HCES 2022-23 unit-level data (MoSPI, catalogue 224)",
                     "tables": table_files},
            "tables": {n: records(pd.read_csv(C.TABLES / f"{n}.csv")) for n in table_files},
            "concentration": concentration_curves(),
            "brandMarket": {"observations": brand_rows, "retrieval": brand_retrieval, "sources": json.loads((sources / "india_brand_sources.json").read_text())},
            "geography": json.loads((SRC / "market_geography.json").read_text(encoding="utf-8")),
            "research": json.loads((SRC / "research.json").read_text(encoding="utf-8")),
            "comparisonTestScores": json.loads((SRC / "comparison_test_scores.json").read_text(encoding="utf-8")),
            "comparisonSettings": {key: settings for key, _, settings
                                   in import_module("08_model_comparison").MODEL_SPECS},
            "scoring": json.loads(scoring_file.read_text(encoding="utf-8")) if scoring_file.is_file() else {}}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (SRC / "template.html").read_text(encoding="utf-8")
    parts = {"/*__STYLES__*/": "\n".join((SRC / f).read_text(encoding="utf-8")
                                         for f in ("theme.css", "styles.css", "lab.css", "comparison.css", "page-evidence.css", "pipeline.css")),
             "/*__D3__*/": (SRC / "vendor" / "d3.min.js").read_text(encoding="utf-8").replace("</script", "<\\/script"),
             "/*__DATA__*/": f"window.DASHBOARD_DATA = {blob};",
             "/*__FINDINGS__*/": (SRC / "page-findings.js").read_text(encoding="utf-8"),
             "/*__EVIDENCE__*/": (SRC / "research-context.js").read_text(encoding="utf-8"),
             "/*__APP__*/": (SRC / "app.js").read_text(encoding="utf-8"),
             "/*__COMPARISON__*/": (SRC / "comparison.js").read_text(encoding="utf-8"),
             "/*__PIPELINE__*/": (SRC / "pipeline.js").read_text(encoding="utf-8"),
             "/*__SCENARIO__*/": (SRC / "scenario.js").read_text(encoding="utf-8"),
             "/*__MARKET__*/": (SRC / "market.js").read_text(encoding="utf-8"),
             "__BUILD_DATE__": data["meta"]["built"]}
    for k, v in parts.items():
        assert page.count(k) >= 1, f"placeholder {k} missing from template"
        page = page.replace(k, v)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page_with_nav(page, "home", standalone=True), encoding="utf-8")
    print(f"  wrote {PAGE.relative_to(C.PHASE2)} ({PAGE.stat().st_size / 1e6:.2f} MB)")


def main():
    if "--build" not in sys.argv:
        run_eda()
    build_page()


if __name__ == "__main__":
    main()
