"""Compare models on identical survey-weighted, PSU-held-out HCES predictions.

Run independently of the published two-part regressions:
    python -m pip install numpy pandas scikit-learn
    python code/08_model_comparison.py

Requires the processed household data produced by 02_build_dataset.py. All
weights are household multipliers. Pooled metrics use one held-out prediction
per household. Fold differences compare the same households against logit/Gamma
and are descriptive, since training samples overlap across the five folds.
Participation metrics use a 0–1 scale. F1, precision, recall, specificity and
accuracy classify probabilities of 0.5 or higher as purchases. Spending R² is
unitless, and weighted MAPE among buyers is expressed as a percentage. Undefined
metrics and their baseline differences are left blank.
"""
import argparse
import hashlib
import importlib
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
import survey as sv

# The original two-part model uses the same training specification, without
# using the full-sample encodings or published predictions.
core = importlib.import_module("05_models")
DEFAULT_INPUT = C.PROCESSED / "hces2022_dde_household.csv.gz"
BASELINE = "logit_gamma"
PURCHASE_THRESHOLD = 0.5
MODEL_SPECS = (
    (BASELINE, "Logit + Gamma", "Core predictors, unpenalized logit and Gamma with log link"),
    ("logit_lognormal", "Logit + lognormal", "Core logit, weighted log-OLS with weighted Duan smearing"),
    ("logit_gamma_quadratic", "Quadratic logit + Gamma", "Core logit and Gamma, with squared log adjusted MPCE in both parts"),
    ("intercept_only", "Intercept only", "Training-fold weighted purchase rate and mean spending among buyers"),
    ("cell_means", "State × sector × MPCE quintile means", "Weighted cell means, training-fold MPCE quintiles, overall fallback"),
    ("gradient_boosted_two_part", "Gradient-boosted two-part model",
     "Log-loss classifier, Poisson-loss regressor, 100 iterations, 15 leaf nodes, min 50 rows per leaf, "
     "learning rate 0.08, L2 regularization 1.0, no early stopping"),
    ("tweedie", "Direct Tweedie GLM", "Core predictors, log link, power 1.5, L2 alpha 0.001, maximum 300 iterations"),
)
NEEDED = core.NEEDED + ["hh_id", "mpce_adj", "valid_mpce", "A", "Y", "w", "psu_id", "strata_id", "sector", "urban"]


def read_sample(path):
    hh = pd.read_csv(path, usecols=NEEDED, dtype={"hh_id": str, "psu_id": str, "strata_id": str})
    eligible = hh["valid_mpce"].eq(1) & hh[core.NEEDED].notna().all(axis=1)
    ms = hh.loc[eligible].reset_index(drop=True)
    lower_positive = ["w", "P1", "mpce_adj"]
    numeric = lower_positive + ["A", "Y", "ln_mpce_adj", "urban", "head_female", "sector"]
    if ms.empty:
        raise ValueError("No households meet the original complete-case model criteria.")
    if ms[NEEDED].isna().any().any() or not np.isfinite(ms[numeric].to_numpy(float)).all():
        raise ValueError("Survey identifiers, weights, outcomes and model inputs must be complete and finite.")
    if ms["hh_id"].duplicated().any():
        raise ValueError("Household identifiers must be unique.")
    if not ms[lower_positive].gt(0).all().all():
        raise ValueError("Household weights, sizes and adjusted MPCE must be positive.")
    if (ms["A"] < 0).any() or not np.array_equal(ms["Y"], ms["A"] > 0):
        raise ValueError("Spending must be nonnegative and the purchase indicator must equal A > 0.")
    return ms


def assign_folds(ms, n_folds, seed):
    """Use the historical assignment rule on sorted globally unique FSU serials."""
    psus = sorted(ms["psu_id"].unique())
    if len(psus) < n_folds:
        raise ValueError(f"Need at least {n_folds} distinct PSUs for this comparison.")
    assigned = np.random.default_rng(seed).permutation(len(psus)) % n_folds
    return ms["psu_id"].map(dict(zip(psus, assigned))).to_numpy(int)


def coefficients(X, y, w, family):
    fit = sv.fit_glm(X, y, w, family)
    if not fit["converged"] or not np.isfinite(fit["beta"]).all():
        raise RuntimeError(f"The weighted {family} fit did not converge.")
    return fit["beta"]


def fold_design(train, test, quadratic=False):
    spec = core.Spec(train, quadratic=quadratic)
    x_train, names = spec.X(train)
    x_test, _ = spec.X(test)
    return x_train, x_test, names


def glm_design(x_train, x_test, names, bought):
    keep, _ = core.prune_sparse(x_train, names, bought, bought)
    # Core pruning handles sparse indicators. The complete-case subset may also
    # have constant continuous inputs, e.g. when using a reduced design.
    keep = [i for i in keep if i == 0 or np.ptp(x_train[:, i]) > 0]
    return x_train[:, keep], x_test[:, keep]


def cell_predictions(train, test, y, amount, w, global_p, global_m):
    _, cuts = sv.weighted_quantile_groups(train["mpce_adj"], w)

    def keys(data):
        cells = data[["state_name", "sector"]].copy()
        cells["quintile"] = np.searchsorted(cuts, data["mpce_adj"], side="right") + 1
        return cells

    grouping = ["state_name", "sector", "quintile"]
    sums = keys(train).assign(w=w, wy=w * y, wa=w * amount).groupby(grouping)[["w", "wy", "wa"]].sum()
    fitted = pd.DataFrame({"p": sums["wy"] / sums["w"],
                           "m": sums["wa"] / sums["wy"].replace(0, np.nan)})
    heldout = keys(test).join(fitted, on=grouping)
    return heldout["p"].fillna(global_p).to_numpy(), heldout["m"].fillna(global_m).to_numpy()


def fold_predictions(train, test, seed):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.linear_model import TweedieRegressor
    from threadpoolctl import threadpool_limits

    w = train["w"].to_numpy(float)
    amount = train["A"].to_numpy(float)
    y = amount > 0
    observed = np.average(y, weights=w)
    average = np.average(amount[y], weights=w[y])

    x_train, x_test, names = fold_design(train, test)
    x, xt = glm_design(x_train, x_test, names, y)
    p = core.expit(xt @ coefficients(x, y, w, "logit"))
    g = np.exp(xt @ coefficients(x[y], amount[y], w[y], "gamma"))
    lognormal = sv.wls(x[y], np.log(amount[y]), w[y])
    smear = np.average(np.exp(lognormal["resid"]), weights=w[y])
    smearing_mean = np.exp(xt @ lognormal["beta"]) * smear

    q_train, q_test, q_names = fold_design(train, test, quadratic=True)
    qx, qxt = glm_design(q_train, q_test, q_names, y)
    q_p = core.expit(qxt @ coefficients(qx, y, w, "logit"))
    q_m = np.exp(qxt @ coefficients(qx[y], amount[y], w[y], "gamma"))
    del q_train, q_test, qx, qxt, x, xt, lognormal

    cell_p, cell_m = cell_predictions(train, test, y, amount, w, observed, average)
    params = dict(max_iter=100, max_leaf_nodes=15, min_samples_leaf=50,
                  learning_rate=0.08, l2_regularization=1.0,
                  early_stopping=False, random_state=seed)
    # Weight normalization preserves relative survey weights and places the
    # boosting penalty on the same scale across samples or weight units.
    classifier = HistGradientBoostingClassifier(loss="log_loss", **params)
    regressor = HistGradientBoostingRegressor(loss="poisson", **params)
    buyer_weights = w[y]
    overall = observed * average
    tweedie = TweedieRegressor(power=1.5, link="log", alpha=0.001, max_iter=300)
    # Select OpenMP libraries after the estimators have been imported.
    with threadpool_limits(limits=4):
        classifier.fit(x_train[:, 1:], y, sample_weight=w / w.mean())
        regressor.fit(x_train[y, 1:], amount[y] / average, sample_weight=buyer_weights / buyer_weights.mean())
        tree_p = classifier.predict_proba(x_test[:, 1:])[:, 1]
        tree_m = regressor.predict(x_test[:, 1:]) * average
        tweedie.fit(x_train[:, 1:], amount / overall, sample_weight=w)
        tweedie_mean = tweedie.predict(x_test[:, 1:]) * overall
    if tweedie.n_iter_ == tweedie.max_iter:
        raise RuntimeError("The weighted Tweedie fit reached the iteration cap.")
    return {
        BASELINE: (p, g, p * g),
        "logit_lognormal": (p, smearing_mean, p * smearing_mean),
        "logit_gamma_quadratic": (q_p, q_m, q_p * q_m),
        "intercept_only": (np.full(len(test), observed), np.full(len(test), average), np.full(len(test), overall)),
        "cell_means": (cell_p, cell_m, cell_p * cell_m),
        "gradient_boosted_two_part": (tree_p, tree_m, tree_p * tree_m),
        "tweedie": (None, None, tweedie_mean),
    }


def ratio_or_nan(numerator, denominator):
    return numerator / denominator if denominator > 0 else np.nan


def participation_metrics(y, prob, w):
    from sklearn.metrics import average_precision_score

    predicted = prob >= PURCHASE_THRESHOLD
    positive_weight = w[y].sum()
    negative_weight = w[~y].sum()
    predicted_positive_weight = w[predicted].sum()
    true_positive_weight = w[y & predicted].sum()
    true_negative_weight = w[~y & ~predicted].sum()
    clipped = np.clip(prob, 1e-15, 1 - 1e-15)
    loss = -np.where(y, np.log(clipped), np.log1p(-clipped))
    return {
        "auc": sv.weighted_auc(prob, y, w) if positive_weight and negative_weight else np.nan,
        "brier": np.average((prob - y) ** 2, weights=w),
        "log_loss": np.average(loss, weights=w),
        "average_precision": average_precision_score(y, prob, sample_weight=w) if positive_weight else np.nan,
        "f1": ratio_or_nan(2 * true_positive_weight, predicted_positive_weight + positive_weight),
        "precision": ratio_or_nan(true_positive_weight, predicted_positive_weight),
        "recall": ratio_or_nan(true_positive_weight, positive_weight),
        "specificity": ratio_or_nan(true_negative_weight, negative_weight),
        "accuracy": ratio_or_nan(true_positive_weight + true_negative_weight, positive_weight + negative_weight),
    }


def amount_metrics(actual, prediction, w, *, buyer_only=False):
    if not actual.size:
        metrics = dict.fromkeys(("rmse", "mae", "mean_error", "r2"), np.nan)
        if buyer_only:
            metrics["mape"] = np.nan
        return metrics

    error = prediction - actual
    absolute_error = np.abs(error)
    mse = np.average(error ** 2, weights=w)
    variance = 0
    if np.ptp(actual):
        centered = actual - np.average(actual, weights=w)
        variance = np.average(centered ** 2, weights=w)
    metrics = {
        "rmse": np.sqrt(mse),
        "mae": np.average(absolute_error, weights=w),
        "mean_error": np.average(error, weights=w),
        "r2": 1 - ratio_or_nan(mse, variance),
    }
    if buyer_only:
        metrics["mape"] = 100 * np.average(absolute_error / actual, weights=w)
    return metrics


def score_predictions(amount, w, predictions):
    y = amount > 0
    scores = []
    for model, (prob, positive, expectation) in predictions.items():
        metrics = {"expected_spending": amount_metrics(amount, expectation, w)}
        if prob is not None:
            metrics["participation"] = participation_metrics(y, prob, w)
            metrics["positive_spending"] = amount_metrics(amount[y], positive[y], w[y], buyer_only=True)
        for target, target_metrics in metrics.items():
            for metric, value in target_metrics.items():
                scores.append({"model": model, "target": target, "metric": metric, "value": value})

    baseline_scores = {(row["target"], row["metric"]): row["value"]
                       for row in scores if row["model"] == BASELINE}
    for row in scores:
        row["baseline_model"] = BASELINE
        row["delta_vs_baseline"] = row["value"] - baseline_scores[row["target"], row["metric"]]
    return scores


def digest_psus(values):
    assignment = "\n".join(sorted(set(values)))
    return hashlib.sha256(assignment.encode("utf-8")).hexdigest()


def compare(ms, seed, input_sha256):
    from threadpoolctl import threadpool_limits

    n_folds = 5
    folds = assign_folds(ms, n_folds, seed)
    amount, weights = ms["A"].to_numpy(float), ms["w"].to_numpy(float)
    oof = {}
    fold_scores = []
    provenance = []
    # This moderate thread count is suitable for both BLAS and OpenMP on desktops.
    with threadpool_limits(limits=4):
        for fold in range(n_folds):
            test = folds == fold
            train = ~test
            if np.unique(amount[train] > 0).size != 2:
                raise ValueError(f"Fold {fold + 1} needs buyers and nonbuyers to train the candidate models.")
            print(f"Fitting fold {fold + 1}/{n_folds} ({test.sum():,} held-out households)", flush=True)
            try:
                predictions = fold_predictions(ms.loc[train], ms.loc[test], seed)
            except (RuntimeError, np.linalg.LinAlgError) as error:
                raise RuntimeError(f"Fold {fold + 1} could not be fitted: {error}") from error
            for model, components in predictions.items():
                if model not in oof:
                    oof[model] = tuple(None if component is None else np.full(len(ms), np.nan)
                                       for component in components)
                for combined, component in zip(oof[model], components):
                    if component is not None:
                        if not np.isfinite(component).all():
                            raise RuntimeError(f"Fold {fold + 1} produced nonfinite predictions for {model}.")
                        combined[test] = component

            fold_scores.extend({**row, "fold": fold + 1}
                               for row in score_predictions(amount[test], weights[test], predictions))
            psu_train, psu_test = ms.loc[train, "psu_id"], ms.loc[test, "psu_id"]
            overlap = len(set(psu_train) & set(psu_test))
            if overlap:
                raise RuntimeError(f"Fold {fold + 1} has overlapping training and held-out PSUs.")
            provenance.append({
                "fold": fold + 1,
                "seed": seed,
                "split": "sorted FSU serials, seeded NumPy permutation modulo five",
                "input_sha256": input_sha256,
                "test_psu_sha256": digest_psus(psu_test),
                "train_households": train.sum(),
                "test_households": test.sum(),
                "train_buyers": (amount[train] > 0).sum(),
                "test_buyers": (amount[test] > 0).sum(),
                "train_psus": psu_train.nunique(),
                "test_psus": psu_test.nunique(),
                "test_strata": ms.loc[test, "strata_id"].nunique(),
                "overlapping_psus": overlap,
                "train_weight": weights[train].sum(),
                "test_weight": weights[test].sum(),
                "test_buyer_weight": weights[test & (amount > 0)].sum(),
            })
    pooled = score_predictions(amount, weights, oof)
    return pd.DataFrame(pooled), pd.DataFrame(fold_scores), pd.DataFrame(provenance)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Processed household CSV or CSV.GZ")
    parser.add_argument("--out-dir", type=Path, default=C.TABLES, help="Directory for the four T15 CSV files")
    parser.add_argument("--seed", type=int, default=C.SEED, help="Random seed for grouped folds and boosted models")
    args = parser.parse_args()
    if not args.input.is_file():
        parser.exit(2, f"Household data are missing at {args.input}. "
                    "Supply the processed file or obtain the official HCES files and run code/02_build_dataset.py.\n")
    if not 0 <= args.seed < 2 ** 32:
        parser.error("--seed must be between 0 and 4294967295.")
    try:
        import sklearn
    except ModuleNotFoundError:
        parser.exit(2, "Install the model-comparison dependencies with python -m pip install scikit-learn.\n")

    with args.input.open("rb") as source:
        input_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
    pooled, fold_scores, provenance = compare(read_sample(args.input), args.seed, input_sha256)
    specs = pd.DataFrame(MODEL_SPECS, columns=["model", "label", "settings"])
    specs["numpy_version"] = np.__version__
    specs["pandas_version"] = pd.__version__
    specs["sklearn_version"] = sklearn.__version__

    args.out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "T15_model_comparison.csv": pooled,
        "T15b_model_comparison_folds.csv": fold_scores,
        "T15c_fold_provenance.csv": provenance,
        "T15d_model_specs.csv": specs,
    }
    for name, table in outputs.items():
        table.to_csv(args.out_dir / name, index=False)
    print(f"Wrote comparison and provenance tables to {args.out_dir}")


if __name__ == "__main__":
    main()
