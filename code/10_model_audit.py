"""Audit Logit + Gamma using the held-out folds and scores archived by step 08.

Run python code/10_model_audit.py after code/08_model_comparison.py. Only
aggregate rows are written. Purchase rates use a 0–1 scale. Positive signed
errors mean overprediction. Annual spending is rupees per eligible household,
including zeros. Counts are unweighted. All averages use household weights.

Calibration groups are survey-weighted deciles of pooled held-out purchase
probabilities. The audit assesses the original probabilities without fitting a
calibrator. Subgroup rows describe observed errors, without uncertainty
intervals, an independent survey wave, or causal/discrimination conclusions.
Each grouping dimension partitions the same complete-case household sample.
"""
import importlib

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import config as C
import survey as sv

bench = importlib.import_module("08_model_comparison")


def check_scores(ms, probability, positive, archived):
    """Fail closed if folds, design, amounts or outputs drift from the benchmark."""
    predictions = {bench.BASELINE: (probability, positive, probability * positive)}
    rows = bench.score_predictions(ms["A"].to_numpy(), ms["w"].to_numpy(), predictions)
    keys = ["target", "metric"]
    calculated = pd.DataFrame(rows).set_index(keys)["value"].sort_index()
    reference = archived.set_index(keys)["value"].sort_index()
    pd.testing.assert_index_equal(calculated.index, reference.index)
    np.testing.assert_allclose(calculated, reference, rtol=1e-8, atol=1e-8)


def heldout_predictions(ms):
    provenance = pd.read_csv(C.TABLES / "T15c_fold_provenance.csv").set_index("fold")
    fold_scores = pd.read_csv(C.TABLES / "T15b_model_comparison_folds.csv")
    pooled_scores = pd.read_csv(C.TABLES / "T15_model_comparison.csv")
    fold_scores = fold_scores.loc[fold_scores["model"] == bench.BASELINE]
    pooled_scores = pooled_scores.loc[pooled_scores["model"] == bench.BASELINE]
    if len(provenance) != 5 or set(provenance.index) != set(range(1, 6)) or provenance["seed"].nunique() != 1:
        raise ValueError("Expected the original five-fold benchmark and one split seed.")
    folds = bench.assign_folds(ms, len(provenance), int(provenance["seed"].iloc[0]))
    probability = np.full(len(ms), np.nan)
    positive = np.full(len(ms), np.nan)
    with threadpool_limits(limits=4):
        for number, recorded in provenance.iterrows():
            heldout = folds == number - 1
            train, test = ms.loc[~heldout], ms.loc[heldout]
            test_psus = test["psu_id"]
            if (set(train["psu_id"]).intersection(test_psus)
                    or bench.digest_psus(test_psus) != recorded["test_psu_sha256"]
                    or len(test) != recorded["test_households"]
                    or int(test["Y"].sum()) != recorded["test_buyers"]
                    or test["w"].sum() != recorded["test_weight"]):
                raise ValueError(f"Split {number} differs from the archived PSU benchmark.")
            amount = train["A"].to_numpy(float)
            bought = amount > 0
            weights = train["w"].to_numpy(float)
            design, scored_design, terms = bench.fold_design(train, test)
            x, xt = bench.glm_design(design, scored_design, terms, bought)
            del design, scored_design
            probability[heldout] = bench.core.expit(xt @ bench.coefficients(x, bought, weights, "logit"))
            gamma = bench.coefficients(x[bought], amount[bought], weights[bought], "gamma")
            positive[heldout] = np.exp(xt @ gamma)
            del x, xt
            check_scores(test, probability[heldout], positive[heldout], fold_scores.loc[fold_scores["fold"] == number])
            print(f"Fold {number}: matched held-out PSUs and benchmark scores for {len(test):,} households", flush=True)
    if not np.isfinite(probability).all() or not np.isfinite(positive).all():
        raise ValueError("Missing or nonfinite out-of-fold predictions.")
    check_scores(ms, probability, positive, pooled_scores)
    return ms.assign(probability=probability, expectation=probability * positive)


def summarize(group, total_weight):
    w = group["w"].to_numpy()
    y = group["Y"].to_numpy()
    p = group["probability"].to_numpy()
    amount = group["A"].to_numpy()
    expectation = group["expectation"].to_numpy()
    observed_rate = np.average(y, weights=w)
    predicted_rate = np.average(p, weights=w)
    return {
        "n_households": len(group),
        "n_buyers": int(y.sum()),
        "n_psus": group["psu_id"].nunique(),
        "weight_share": w.sum() / total_weight,
        "observed_rate": observed_rate,
        "predicted_rate": predicted_rate,
        "gap_pp": 100 * (predicted_rate - observed_rate),
        "observed_spend": np.average(amount, weights=w),
        "predicted_spend": np.average(expectation, weights=w),
        "spend_bias": np.average(expectation - amount, weights=w),
        "spend_mae": np.average(np.abs(expectation - amount), weights=w),
        "brier": np.average((p - y) ** 2, weights=w),
    }


def main():
    ms = heldout_predictions(bench.read_sample(bench.DEFAULT_INPUT))
    # Read the original all-survey quintiles rather than recutting the model subset.
    quintiles = pd.read_csv(bench.DEFAULT_INPUT, usecols=["hh_id", "quintile"], dtype={"hh_id": str})
    ms = ms.merge(quintiles, on="hh_id", how="left", validate="one_to_one")
    ms["quintile"] = ms["quintile"].map({q: f"Q{q}" for q in range(1, 6)})
    ms["sector"] = ms["sector"].map(C.SECTOR_CODES)
    ms["head_sex"] = ms["head_female"].map({1: "Female head", 0: "Other recorded head"})
    ms["decile"], _ = sv.weighted_quantile_groups(ms["probability"], ms["w"], 10)
    total_weight = ms["w"].sum()
    national = summarize(ms, total_weight)
    groups = [{"dimension": "all", "group": "All households", **national}]
    for dimension, column in (("sector", "sector"), ("quintile", "quintile"), ("state", "state_name"), ("head_sex", "head_sex")):
        if ms[column].isna().any():
            raise ValueError(f"Missing {dimension} label on an eligible household.")
        for label, group in ms.groupby(column, sort=True):
            groups.append({"dimension": dimension, "group": label, **summarize(group, total_weight)})
    calibration = pd.DataFrame([
        {"decile": rank, **summarize(group, total_weight)}
        for rank, group in ms.groupby("decile", sort=True)
    ])[["decile", "n_households", "n_buyers", "n_psus", "weight_share", "observed_rate", "predicted_rate", "gap_pp"]]
    subgroups = pd.DataFrame(groups)
    if list(calibration["decile"]) != list(range(1, 11)):
        raise ValueError("The predicted risk distribution did not yield ten populated calibration bins.")
    for table in [calibration, *(part for _, part in subgroups.groupby("dimension"))]:
        if table["n_households"].sum() != len(ms) or table["n_buyers"].sum() != national["n_buyers"]:
            raise ValueError("Grouped household/buyer counts do not partition the audited sample.")
        np.testing.assert_allclose(table["weight_share"].sum(), 1)
        for metric in ("predicted_rate", "observed_rate", "spend_mae", "spend_bias", "brier"):
            if metric in table:
                np.testing.assert_allclose(np.dot(table["weight_share"], table[metric]), national[metric])
    calibration.to_csv(C.TABLES / "T15e_oof_calibration.csv", index=False)
    subgroups.to_csv(C.TABLES / "T15f_oof_subgroups.csv", index=False)
    print(f"Verified pooled scores; wrote {len(calibration)} calibration bins and {len(subgroups)} aggregate groups.")


if __name__ == "__main__":
    main()
