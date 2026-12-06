"""Allocate the urban–rural spending gap across purchase, unit count and unit value.

Rebuild with python3 code/12_unit_gap.py after constructing the 2022–23 household file.
"""
import argparse
from itertools import permutations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from survey import Design, Z95, ratio

ROOT = Path(__file__).resolve().parents[1]
FACTORS = ("purchase participation", "units per buyer", "expenditure per unit")


def allocate(values):
    rural, urban = values.reshape(2, 3)
    effects = np.zeros(3, dtype=values.dtype)
    for order in permutations(range(3)):
        current = rural.copy()
        for j in order:
            before = current.prod()
            current[j] = urban[j]
            effects[j] += (current.prod() - before) / 6
    return effects


def calculate(hh, design, category, sample):
    spend = hh[("A_" if sample == "all" else "F_") + category].to_numpy()
    units = hh[("N_" if sample == "all" else "Nnew_") + category].to_numpy()
    buyer = (spend > 0).astype(float)
    assert np.isfinite(spend).all() and np.isfinite(units).all()
    assert (units >= 0).all() and (spend >= 0).all()
    np.testing.assert_array_equal(units, np.floor(units))
    np.testing.assert_array_equal(units > 0, buyer.astype(bool))
    factors, totals = [], []
    for sector in (1, 2):
        domain = hh.sector.eq(sector).to_numpy()
        factors.extend(ratio(design, y, x, domain) for y, x in ((buyer, None), (units, buyer), (spend, units)))
        totals.append(ratio(design, spend, domain=domain))
    values = np.array([r["est"] for r in factors])
    result = allocate(values)
    # Complex-step derivatives are exact to floating-point accuracy for these polynomials.
    jac = np.column_stack([allocate(values + 1e-20j * direction).imag / 1e-20 for direction in np.eye(6)])
    u = np.column_stack([r["u"] for r in factors]) @ jac.T
    total = totals[1]["est"] - totals[0]["est"]
    np.testing.assert_allclose(result.sum(), total)
    np.testing.assert_allclose(u.sum(axis=1), totals[1]["u"] - totals[0]["u"], atol=1e-12)
    ses = np.sqrt(np.diag(design.vcov(u)))
    return [dict(category=category, acquisitions=sample, factor=factor, rural=values[j], urban=values[j+3],
                 gap=total, contribution=result[j], share_pct=100*result[j]/total,
                 lo=result[j]-Z95*ses[j], hi=result[j]+Z95*ses[j]) for j, factor in enumerate(FACTORS)]


def load_official_zip(path):
    """Construct the handset and computer inputs from the original CSV levels 01 and 13."""
    key = ["fsu", "b1q1pt11", "b1q1pt12"]
    design = ["state", "sector", "stratum", "sub_stratum", "mult"]
    item = "b14pt1q2"
    fields = {"b14pt1q3": "Nnew", "b14pt1q5": "F", "b14pt1q7": "Nsec", "b14pt1q8": "S"}
    categories = {623: "mobile", 622: "computer"}
    with ZipFile(path) as archive:
        def level(number):
            marker = f"level - {number:02d}"
            matches = [name for name in archive.namelist() if Path(name).name.lower().startswith(marker) and name.lower().endswith(".csv")]
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one CSV for {marker}")
            return archive.open(matches[0])
        with level(1) as stream:
            households = pd.read_csv(stream, usecols=key + design)
        if households.duplicated(key).any():
            raise ValueError("Household identifiers are not unique for this survey file")
        parts = []
        with level(13) as stream:
            for chunk in pd.read_csv(stream, usecols=key + [item] + list(fields), chunksize=250_000):
                parts.append(chunk.loc[chunk[item].isin(categories)].copy())
    lines = pd.concat(parts, ignore_index=True).rename(columns=fields)
    lines["category"] = lines[item].map(categories)
    wide = lines.groupby(key + ["category"])[list(fields.values())].sum().unstack("category")
    wide.columns = ["_".join(names) for names in wide.columns]
    households = households.set_index(key)
    if not wide.index.isin(households.index).all():
        raise ValueError("Unmatched household in durable-goods records")
    hh = households.join(wide).reset_index()
    hh[wide.columns] = hh[wide.columns].fillna(0)
    for category in categories.values():
        hh["A_"+category] = hh["F_"+category] + hh["S_"+category]
        hh["N_"+category] = hh["Nnew_"+category] + hh["Nsec_"+category]
    hh["strata_id"] = hh[design[:4]].astype("int64").astype(str).agg("-".join,axis=1)
    return hh.rename(columns={"fsu":"psu_id","mult":"w"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-csv", type=Path, help="Official 2022–23 CSV ZIP with levels 01 and 13")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/tables/T16_unit_gap.csv")
    args = parser.parse_args()
    categories = ("mobile", "computer")
    cols = ["strata_id", "psu_id", "sector", "w"] + [f"{v}_{c}" for c in categories for v in ("A", "N", "F", "Nnew")]
    hh = load_official_zip(args.raw_csv) if args.raw_csv else pd.read_csv(ROOT / "data/processed/hces2022_dde_household.csv.gz", usecols=cols)
    design = Design(hh.strata_id, hh.psu_id, hh.w)
    frame = pd.DataFrame([r for c in categories for sample in ("all", "first-hand")
                          for r in calculate(hh, design, c, sample)])
    refs = pd.read_csv(ROOT / "outputs/tables/T15_spending_gap.csv").query("pair == 'sector'").set_index("category")
    for c, part in frame.query("acquisitions == 'all'").groupby("category"):
        np.testing.assert_allclose(part.contribution.sum(), refs.loc[c, "gap"])
    frame.to_csv(args.output, index=False)
    print(frame.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
