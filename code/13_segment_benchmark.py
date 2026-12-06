"""Compare two held-out estimates of segment mean annual spending on the same households."""
from importlib import import_module

import numpy as np
import pandas as pd

import config

benchmark = import_module("08_model_comparison")


def main():
    ms = benchmark.read_sample(benchmark.DEFAULT_INPUT)
    quintiles = pd.read_csv(benchmark.DEFAULT_INPUT, usecols=["hh_id", "quintile"], dtype={"hh_id": str})
    ms = ms.merge(quintiles, on="hh_id", how="left", validate="one_to_one")
    provenance = pd.read_csv(config.TABLES/"T15c_fold_provenance.csv")
    folds = benchmark.assign_folds(ms, len(provenance), int(provenance.seed.iloc[0]))
    estimates = np.empty(len(ms))
    for row in provenance.itertuples():
        test = folds == row.fold - 1
        train = ms.loc[~test]
        assert int(test.sum()) == row.test_households
        assert np.isclose(ms.loc[test,"w"].sum(), row.test_weight)
        estimates[test] = np.average(train.A, weights=train.w)
    checks = pd.read_csv(config.TABLES/"T15_model_comparison.csv").query(
        "target == 'expected_spending' and model == 'intercept_only'").set_index("metric").value
    estimated_error = estimates - ms.A.to_numpy()
    for metric, value in [("mae",np.average(abs(estimated_error), weights=ms.w)),
                          ("mean_error", np.average(estimated_error, weights=ms.w))]:
        np.testing.assert_allclose(value, checks.at[metric], atol=1e-8)
    ms["flat"] = estimates
    ms["fold"] = folds + 1
    ms["weighted_outlay"] = ms["w"] * ms["A"]
    ms["sector"] = ms.sector.map(config.SECTOR_CODES)
    ms["quintile"] = ms.quintile.map({i:f"Q{i}" for i in range(1,6)})
    audited = pd.read_csv(config.TABLES/"T15f_oof_subgroups.csv").set_index(["dimension","group"])
    rows=[]
    fold_totals=[]
    for name in ("sector", "quintile"):
        assert ms[name].notna().all()
        aggregates = ms.groupby(["fold",name]).agg(weight=("w","sum"), weighted_outlay=("weighted_outlay","sum")).reset_index()
        fold_totals.append(aggregates.rename(columns={name:"group"}).assign(dimension=name))
        for label, group in ms.groupby(name):
            ref = audited.loc[(name,label)]
            observed = np.average(group.A,weights=group.w)
            np.testing.assert_allclose(observed,ref.observed_spend)
            assert len(group)==ref.n_households
            flat = np.average(group.flat,weights=group.w)
            rows.append(dict(dimension=name,group=label,households=len(group),observed=observed,
                             national_prediction=flat,gamma_prediction=ref.predicted_spend,
                             national_bias=flat-observed,gamma_bias=ref.spend_bias))
    result=pd.DataFrame(rows)
    result.to_csv(config.TABLES/"T17_segment_benchmark.csv",index=False)
    pd.concat(fold_totals, ignore_index=True).to_csv(config.TABLES/"T17b_segment_fold_totals.csv",index=False)
    print(result.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
