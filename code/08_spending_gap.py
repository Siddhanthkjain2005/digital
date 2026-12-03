"""Rebuild T15 and the standalone spending-gap explorer from the Phase II household file.

Run from any directory with the same Python, NumPy and pandas as the main pipeline.
Both component estimates are survey-weighted rupee amounts per household per 365 days.
"""
import json
import sys
from assistant.site_ui import page_with_nav
from pathlib import Path

import numpy as np
import pandas as pd

import config
from survey import Design, Z95, ratio


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
TEMPLATE = Path(__file__).parent / "dashboard" / "gap_explorer.html"
OUTPUT = ROOT / "dashboard" / "Device Spending Gap Explorer.html"
GROUPS = {"Urban": "Urban", "Rural": "Rural", "Top fifth": "Q5 (richest)", "Bottom fifth": "Q1 (poorest)"}
CATEGORIES = {"basket": "All three device categories", "mobile": "Mobile handsets",
              "computer": "Computers, tablets and peripherals", "audio": "Audio and Bluetooth devices"}


def components(design, amount, positive, masks):
    """Return joint linearised estimates for t = participation × buyer mean."""
    group_stats = []
    for mask in masks:
        group_stats.append((ratio(design, positive, domain=mask),
                            ratio(design, amount, positive, domain=mask)))
    (p1, m1), (p0, m0) = group_stats
    dp = p1["est"] - p0["est"]
    dm = m1["est"] - m0["est"]
    pmid = (p1["est"] + p0["est"]) / 2
    mmid = (m1["est"] + m0["est"]) / 2
    part, outlay = dp * mmid, dm * pmid
    u_part = (p1["u"] - p0["u"]) * mmid + dp * (m1["u"] + m0["u"]) / 2
    u_outlay = (m1["u"] - m0["u"]) * pmid + dm * (p1["u"] + p0["u"]) / 2
    direct = [ratio(design, amount, domain=mask) for mask in masks]
    np.testing.assert_allclose(part + outlay, direct[0]["est"] - direct[1]["est"])
    np.testing.assert_allclose(u_part + u_outlay, direct[0]["u"] - direct[1]["u"], atol=1e-12)
    estimates = (part + outlay, part, outlay, outlay - part)
    influences = np.column_stack([u_part + u_outlay, u_part, u_outlay, u_outlay - u_part])
    ses = np.sqrt(np.diag(design.vcov(influences)))
    results = {}
    for key, value, se in zip(("gap", "participation", "outlay", "outlay_minus_participation"), estimates, ses):
        results.update({key: value, key + "_lo": value - Z95 * se, key + "_hi": value + Z95 * se})
    return results, group_stats


def leave_one_state_out(hh, amount, positive, masks):
    """Recalculate the share accounted for by participation after each State/UT omission."""
    state_ids, codes = np.unique(hh.state.to_numpy(), return_inverse=True)
    margins = []
    weights = hh.w.to_numpy()
    for mask in masks:
        group_weight = weights * mask
        retained = []
        for values in (group_weight, group_weight * positive, group_weight * amount, mask * positive):
            by_state = np.bincount(codes, weights=values, minlength=len(state_ids))
            retained.append(by_state.sum() - by_state)
        weight, buyer_weight, spending, buyers = retained
        margins.append((buyer_weight / weight, spending / buyer_weight, buyers))
    (p1, m1, n1), (p0, m0, n0) = margins
    gap = p1 * m1 - p0 * m0
    valid = (n1 >= config.SMALL_CELL) & (n0 >= config.SMALL_CELL) & (gap > 0)
    share = ((p1 - p0) * (m1 + m0) / 2)[valid] / gap[valid]
    return {"omissions_total": len(state_ids), "omissions_valid": int(valid.sum()),
            "omission_part_share_min": float(share.min()) if share.size else None,
            "omission_part_share_max": float(share.max()) if share.size else None}


def main():
    columns = ["w", "strata_id", "psu_id", "state", "sector", "quintile", "valid_mpce", "A",
               "A_mobile", "A_computer", "A_audio"]
    hh = pd.read_csv(ROOT / "data/processed/hces2022_dde_household.csv.gz", usecols=columns)
    design = Design(hh.strata_id, hh.psu_id, hh.w)
    np.testing.assert_allclose(hh.A, hh.A_mobile + hh.A_computer + hh.A_audio)
    groups = {"Urban": hh.sector.eq(2), "Rural": hh.sector.eq(1),
              "Top fifth": hh.quintile.eq(5) & hh.valid_mpce.eq(1),
              "Bottom fifth": hh.quintile.eq(1) & hh.valid_mpce.eq(1)}
    existing = pd.read_csv(TABLES / "T03_groups.csv").assign(category="basket")
    refs = pd.concat([existing, pd.read_csv(TABLES / "T04_categories.csv")]).set_index(["category", "group"])
    rows = []
    for pair, (higher, lower) in {"sector": ("Urban", "Rural"), "quintiles": ("Top fifth", "Bottom fifth")}.items():
        for category in CATEGORIES:
            amount = hh["A" if category == "basket" else "A_" + category].to_numpy()
            assert np.isfinite(amount).all() and np.min(amount) >= 0
            positive = (amount > 0).astype(float)
            masks = [groups[name].to_numpy() for name in (higher, lower)]
            row = dict(pair=pair, category=category, group1=higher, group0=lower)
            stats, pairs = components(design, amount, positive, masks)
            for prefix, name, mask, (rate, mean) in zip(("g1", "g0"), (higher, lower), masks, pairs):
                ref = refs.loc[(category, GROUPS[name])]
                count = int(positive[mask].sum())
                np.testing.assert_equal(count, int(ref.n_buyers))
                np.testing.assert_allclose([rate["est"] * 100, mean["est"]],
                                           [ref.participation_pct, ref.mean_A_buyers])
                row.update({prefix + "_n": int(mask.sum()), prefix + "_buyers": count,
                            prefix + "_p": rate["est"], prefix + "_m": mean["est"],
                            prefix + "_per_hh": rate["est"] * mean["est"]})
            row["sparse"] = min(row["g1_buyers"], row["g0_buyers"]) < config.SMALL_CELL
            if row["sparse"]:
                for key in list(row):
                    if key.startswith(("g1_", "g0_")) and not key.endswith(("_n", "_buyers")):
                        row[key] = None
            else:
                row.update(stats)
                row.update(leave_one_state_out(hh, amount, positive, masks))
            rows.append(row)
    pd.DataFrame(rows).to_csv(TABLES / "T15_spending_gap.csv", index=False)
    build_page()
    print(pd.DataFrame(rows)[["pair", "category", "gap", "participation", "outlay", "sparse"]].to_string(index=False))


def build_page():
    rows = pd.read_csv(TABLES / "T15_spending_gap.csv")
    records = rows.astype(object).where(rows.notna(), None).to_dict(orient="records")
    basket = next(r for r in records if r["pair"] == "sector" and r["category"] == "basket")
    data = {"rows": records, "categories": CATEGORIES, "sample": basket["g1_n"] + basket["g0_n"], "small": config.SMALL_CELL}
    content = TEMPLATE.read_text().replace("__DATA__", json.dumps(data, allow_nan=False))
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(page_with_nav(content, "gaps", standalone=True))


if __name__ == "__main__":
    build_page() if "--build" in sys.argv else main()
