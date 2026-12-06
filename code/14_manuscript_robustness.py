"""Assess paired buyer prediction errors on a new PSU split and sensitivity to unit-value caps."""
import argparse
import hashlib
import importlib
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from threadpoolctl import threadpool_limits

import survey

bench = importlib.import_module("08_model_comparison")
unit = importlib.import_module("12_unit_gap")
ROOT = Path(__file__).resolve().parents[1]
SEED = 20261207


def cap_analysis(hh, output):
    rows = []
    w = hh.w.to_numpy(float)
    for category in ("mobile", "computer"):
        spend = hh["A_" + category].to_numpy(float)
        units = hh["N_" + category].to_numpy(float)
        buyers = units > 0
        np.testing.assert_array_equal(buyers, spend > 0)
        unit_value = np.divide(spend, units, out=np.zeros_like(spend), where=buyers)
        p99, p95 = survey.weighted_quantiles(unit_value[buyers], w[buyers], [0.99, 0.95])
        for label, cap in [("Uncapped", np.inf), ("99th", p99), ("95th", p95)]:
            adjusted = np.minimum(unit_value, cap) * units
            factors = []
            averages = []
            tail_percent = []
            for sector in (1, 2):
                sample = hh.sector.eq(sector).to_numpy()
                weights = w[sample]
                n = np.dot(weights, units[sample])
                b = np.dot(weights, buyers[sample])
                total = np.dot(weights, adjusted[sample])
                factors.extend([b / weights.sum(), n / b, total / n])
                averages.append(total / weights.sum())
                tail_percent.append(100 * np.dot(weights, (unit_value[sample] > cap)) / b)
            parts = unit.allocate(np.asarray(factors))
            gap = averages[1] - averages[0]
            np.testing.assert_allclose(parts.sum(), gap)
            for name, amount in zip(unit.FACTORS, parts):
                rows.append(dict(category=category, cap_rule=label, cap_rupees=cap if np.isfinite(cap) else np.nan,
                                 buyers=int(buyers.sum()), rural_buyers_above_pct=tail_percent[0],
                                 urban_buyers_above_pct=tail_percent[1], gap=gap, factor=name, contribution=amount,
                                 share_pct=100 * amount / gap))
    frame = pd.DataFrame(rows)
    archived = pd.read_csv(output / "T16_unit_gap.csv").query("acquisitions == 'all'")
    check = frame.query("cap_rule == 'Uncapped'").merge(archived, on=["category", "factor"], validate="one_to_one")
    assert len(check) == 6
    for col in ("gap", "contribution", "share_pct"):
        np.testing.assert_allclose(check[col + "_x"], check[col + "_y"], atol=1e-8)
    frame.to_csv(output / "T19_unit_value_tail.csv", index=False)


def holdout(path, output):
    ms = bench.read_sample(path)
    psus = np.sort(ms.psu_id.unique())
    held = np.random.default_rng(SEED).permutation(psus)[:round(0.30 * len(psus))]
    is_test = ms.psu_id.isin(held)
    train, test = ms.loc[~is_test], ms.loc[is_test]
    assert set(test.psu_id).isdisjoint(train.psu_id)
    design = survey.Design(test.strata_id, test.psu_id, test.w)
    y = test.A.to_numpy(float)
    buyers = y > 0
    w = design.w[buyers]
    predictions = bench.fold_predictions(train, test, SEED)
    gamma_loss = abs(y - predictions[bench.BASELINE][1])
    rows = []
    for name, (_, positive, _) in predictions.items():
        if positive is None:
            continue
        loss = abs(y - positive)
        assert np.isfinite(loss).all()
        difference = loss - gamma_loss
        contrast = survey.ratio(design, difference, domain=buyers)
        rows.append(dict(model=name, mae=np.average(loss[buyers], weights=w),
                         gain=contrast["est"], se=contrast["se"], lo=contrast["lo"], hi=contrast["hi"],
                         gamma_closer_pct=100 * np.average(difference[buyers] > 0, weights=w),
                         tied_pct=100 * np.average(difference[buyers] == 0, weights=w)))
    frame = pd.DataFrame(rows)
    np.testing.assert_allclose(frame.mae - frame.loc[frame.model.eq(bench.BASELINE), "mae"].item(),
                               frame.gain, atol=1e-8)
    frame.to_csv(output / "T18_buyer_holdout.csv", index=False)
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    pd.DataFrame([dict(seed=SEED, train_households=len(train), test_households=len(test),
                       train_buyers=int(train.Y.sum()), test_buyers=int(buyers.sum()),
                       train_psus=train.psu_id.nunique(), test_psus=test.psu_id.nunique(),
                       test_strata=design.n_strata, test_single_psu_strata=int((design.nh == 1).sum()),
                       overlapping_psus=0, input_sha256=digest, test_psu_sha256=bench.digest_psus(held),
                       numpy_version=np.__version__, pandas_version=pd.__version__, sklearn_version=sklearn.__version__)
                  ]).to_csv(output / "T18b_holdout_design.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=bench.DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/tables")
    args = parser.parse_args()
    with threadpool_limits(limits=4):
        cols = ["sector", "w", "A_mobile", "N_mobile", "A_computer", "N_computer"]
        cap_analysis(pd.read_csv(args.input, usecols=cols), args.output_dir)
        holdout(args.input, args.output_dir)
