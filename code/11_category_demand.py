"""Survey-weighted annual category acquisition rates for the retail price explorer."""
from importlib import import_module

import numpy as np
import pandas as pd

import config as C
import survey as sv

dashboard = import_module("07_dashboard")
THRESHOLDS = (0, 1000, 5000, 10000, 25000, 50000, 100000)
DIMENSIONS = {"quintile", "social_grp", "hh_type_grp", "head_edu_grp", "head_age_grp", "size_grp"}


def main():
    hh, design, _ = dashboard.load()
    groups = [("sector", "Residence", label, dashboard.sector_mask(hh, code)) for label, code in dashboard.SECTORS]
    for key, name, levels in dashboard.CHARACTERISTICS:
        if key in DIMENSIONS:
            groups.extend((key, name, label, dashboard.level_mask(hh, key, value)) for value, label in levels)
    # Include registered price points so a store's exact quote can select a surveyed spending threshold.
    # The public bracket grid still covers retailer price changes between aggregate rebuilds.
    price_points = C.TABLES / "R01_retail_quotes.csv"
    listings = C.PHASE2 / "data/sources/retail_product_listings.csv"
    prices = pd.read_csv(price_points) if price_points.exists() else pd.DataFrame(columns=["product_id", "price_inr"])
    category_ids = pd.read_csv(listings)[["product_id", "category"]].drop_duplicates()
    prices = prices.merge(category_ids, on="product_id", validate="many_to_one")
    rows = []
    for category in dashboard.CATS:
        amounts = hh["A_" + category].to_numpy()
        if not np.isfinite(amounts).all() or (amounts < 0).any():
            raise ValueError("Incomplete category acquisition amounts")
        price_levels = prices.loc[prices.category == category, "price_inr"].dropna()
        for threshold in sorted(set(THRESHOLDS).union(price_levels)):
            spends = amounts >= threshold if threshold else amounts > 0
            for key, dimension, group, mask in groups:
                observed = int(np.count_nonzero(spends & mask))
                row = dict(category=category, threshold=threshold, dimension=key, dimension_label=dimension,
                           group=group, households=int(mask.sum()), qualifying_households=observed)
                # Apply the project's sparse-cell rule to the number meeting this particular threshold.
                if observed >= C.SMALL_CELL:
                    rate = sv.ratio(design, spends, domain=mask)
                    row.update(rate_pct=100*rate["est"], low_pct=100*max(0, rate["lo"]), high_pct=100*min(1, rate["hi"]))
                rows.append(row)
    out = pd.DataFrame(rows)
    reference = pd.read_csv(C.TABLES / "T04_categories.csv")
    national = out.query("dimension == 'sector' and threshold == 0")
    check = national.merge(reference, on=["category", "group"], validate="one_to_one")
    assert len(check) == len(national)
    np.testing.assert_allclose(check.rate_pct, check.participation_pct)
    np.testing.assert_allclose(check.low_pct, check.participation_pct_lo)
    out.to_csv(C.TABLES / "E11_category_demand.csv", index=False)
    print(f"{len(out)} aggregate estimates. All residence purchase rates reproduce T04.")


if __name__ == "__main__":
    main()
