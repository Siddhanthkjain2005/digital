"""Step 2 - build the cleaned household-level analysis dataset.

Reads only the levels needed (01, 02, 03, 11, 13, 14, 15), one household per row:
  * official MPCE (Report 591, Appendix B, para 3.5): MPCE = E1/P1 + E2/P2 + E3/P3,
    where E1, E2, E3 are 30-day food, consumables/services and durables expenditure from
    the questionnaire summaries (Level 14) and P1, P2, P3 the household sizes recorded when
    each questionnaire was canvassed (Level 15);
  * device-basket outcomes from Level 13 (items 623, 622, 035; last 365 days);
  * household characteristics (Levels 02, 03, 11) and survey design variables (Level 01).

Outputs: data/processed/hces2022_dde_household.csv.gz, data/processed/codebook.csv,
         outputs/logs/cleaning_log.md, outputs/tables/T01_sample_flow.csv,
         outputs/tables/state_code_map.csv
"""
import pickle
import sys
import time

import numpy as np
import pandas as pd

import config as C
from hces_io import iter_level, level_metadata, read_level
import survey as sv

LOG = []
FLOW = []


def log(msg=""):
    print(msg, flush=True)
    LOG.append(msg)


def flow(step, n, note=""):
    FLOW.append({"step": step, "households": int(n), "note": note})
    log(f"  [flow] {step}: {n:,} {note}")


def num(s):
    return pd.to_numeric(s, errors="coerce")


# ------------------------------------------------------------------ resumable steps
RESUME = "--resume" in sys.argv     # re-use per-level results saved by an interrupted run
CACHE = C.INTERIM / "build_cache"


def cached(name):
    """Save each level's result (and its log lines) so a long build can resume after a timeout."""
    def deco(fn):
        def wrapper(*a, **k):
            CACHE.mkdir(parents=True, exist_ok=True)
            path = CACHE / f"{name}.pkl"
            if RESUME and path.exists():
                with open(path, "rb") as f:
                    out, lines, flows, extra = pickle.load(f)
                for ln in lines:
                    log(ln)
                FLOW.extend(flows)
                KEY_EXTRA[:] = extra
                return out
            n0, f0 = len(LOG), len(FLOW)
            out = fn(*a, **k)
            with open(path, "wb") as f:
                pickle.dump((out, LOG[n0:], FLOW[f0:], list(KEY_EXTRA)), f)
            return out
        return wrapper
    return deco


# ------------------------------------------------------------------ household key
KEY_EXTRA = []          # filled with ['state', 'sector'] only if the official key is not unique


def add_key(df):
    cols = KEY_EXTRA + C.HH_KEY
    k = np.zeros(len(df), dtype=np.int64)
    radix = {"state": 100, "sector": 10, "fsu": 10_000_000, "b1q1pt11": 10, "b1q1pt12": 1000}
    for c in cols:
        v = num(df[c]).fillna(0).astype(np.int64).to_numpy()
        if (v >= radix[c]).any() or (v < 0).any():
            raise ValueError(f"key component {c} out of expected range")
        k = k * radix[c] + v
    df = df.copy()
    df["hh_id"] = k
    return df


# ------------------------------------------------------------------ Level 01
@cached("L01")
def load_level01():
    cols = list(dict.fromkeys(C.HH_KEY + C.DESIGN + ["b1q1pt13", C.WEIGHT]))
    l1 = read_level(C.RAW, 1, cols, C.INTERIM)
    for c in cols:
        l1[c] = num(l1[c])
    flow("Households in LEVEL 01", len(l1), f"(dictionary: {C.EXPECTED_ROWS[1]:,})")
    if l1.duplicated(C.HH_KEY).any():
        KEY_EXTRA.extend(["state", "sector"])
        log("  official key (fsu, sss, hh no.) not unique -> state and sector added to key")
    l1 = add_key(l1)
    if l1["hh_id"].duplicated().any():
        raise ValueError("household key not unique in LEVEL 01")
    sec = l1["sector"].map(C.SECTOR_CODES).value_counts()
    log(f"  sector counts: {sec.to_dict()} (published: Rural 155,014; Urban 106,732)")
    return l1


def state_code_map(l1):
    """Match each state code to a State/UT name using published sample counts (Table 1.1)."""
    pub = pd.read_csv(C.REFERENCE / "published_table1_1_sample.csv")
    pub = pub[pub["state_name"] != "All-India"]
    g = l1.groupby(["state", "sector"]).agg(hh=("hh_id", "size"), fsu=("fsu", "nunique")).unstack(fill_value=0)
    g.columns = [f"{a}_{'rural' if b == 1 else 'urban'}" for a, b in g.columns]
    g = g.reset_index()
    rows = []
    for _, r in g.iterrows():
        d = (abs(pub["hh_rural"] - r.get("hh_rural", 0)) + abs(pub["hh_urban"] - r.get("hh_urban", 0))
             + abs(pub["fsu_rural"] - r.get("fsu_rural", 0)) + abs(pub["fsu_urban"] - r.get("fsu_urban", 0)))
        j = d.idxmin()
        rows.append({"state": int(r["state"]), "state_name": pub.loc[j, "state_name"],
                     "hh_rural": int(r.get("hh_rural", 0)), "hh_urban": int(r.get("hh_urban", 0)),
                     "fsu_rural": int(r.get("fsu_rural", 0)), "fsu_urban": int(r.get("fsu_urban", 0)),
                     "count_distance": int(d.min())})
    m = pd.DataFrame(rows)
    labels = level_metadata(C.RAW, 1, C.INTERIM)["value_labels"].get("state", {})
    if labels:
        m["file_label"] = m["state"].map({int(k): v for k, v in labels.items()})
    exact = (m["count_distance"] == 0).sum()
    log(f"  state codes matched to Table 1.1: {exact} exact of {len(m)} "
        f"(non-exact rows listed in state_code_map.csv)")
    if m["state_name"].duplicated().any():
        log("  WARNING: two codes matched the same State/UT - check state_code_map.csv")
    m.to_csv(C.TABLES / "state_code_map.csv", index=False)
    return m


# ------------------------------------------------------------------ Level 15: household sizes
@cached("L15")
def load_level15():
    cols = C.HH_KEY + KEY_EXTRA + [C.L15[k] for k in ("section", "usual_exp", "online_exp", "hh_size")] + [C.WEIGHT]
    l15 = add_key(read_level(C.RAW, 15, list(dict.fromkeys(cols)), C.INTERIM,
                             as_string=[C.L15["section"]]))
    sec = l15[C.L15["section"]]
    if pd.api.types.is_numeric_dtype(sec):
        codes = sorted(sec.dropna().unique().tolist())
        numeric_map = getattr(C, "L15_SECTION_NUMERIC", None)
        if not numeric_map:
            raise SystemExit(f"LEVEL 15 'section' is numeric with codes {codes}; set "
                             "config.L15_SECTION_NUMERIC (see inventory.md) and re-run.")
        q = sec.map(numeric_map)
    else:
        q = sec.astype(str).str.strip().str.upper().map({k.upper(): v for k, v in C.L15_SECTION_MAP.items()})
    if q.isna().any():
        raise SystemExit(f"Unmapped LEVEL 15 section codes: {sorted(sec[q.isna()].astype(str).unique())}")
    l15["q"] = q
    size = l15.pivot_table(index="hh_id", columns="q", values=C.L15["hh_size"], aggfunc="first")
    usual = l15.pivot_table(index="hh_id", columns="q", values=C.L15["usual_exp"], aggfunc="first")
    out = pd.DataFrame(index=size.index)
    out["mult_l15"] = num(l15.groupby("hh_id")[C.WEIGHT].first())
    for qn, p in (("FDQ", "P1"), ("CSQ", "P2"), ("DGQ", "P3")):
        out[p] = num(size.get(qn))
        out[f"usual_exp_{qn.lower()}"] = num(usual.get(qn))
    log(f"  LEVEL 15: {len(l15):,} records, {out.shape[0]:,} households; "
        f"all three sizes present for {out[['P1', 'P2', 'P3']].notna().all(axis=1).sum():,}")
    return out


# ------------------------------------------------------------------ Level 14: MPCE components
@cached("L14")
def load_level14():
    qmap = {k: v[0] for k, v in C.SUMMARY_ITEMS.items()}
    fmap = {k: v[1] for k, v in C.SUMMARY_ITEMS.items()}
    cols = list(dict.fromkeys(C.HH_KEY + KEY_EXTRA + [C.L14["item"], C.L14["value"]]))
    parts, unknown, nrec, n_excluded = [], {}, 0, 0
    for df in iter_level(C.RAW, 14, cols, C.INTERIM, chunksize=400_000):
        nrec += len(df)
        df = add_key(df)
        item = num(df[C.L14["item"]])
        val = num(df[C.L14["value"]]).fillna(0.0)
        q = item.map(qmap)
        excluded = item.isin(list(C.EXCLUDED_FROM_MPCE))
        n_excluded += int(excluded.sum())
        q = q.where(~excluded)
        bad = q.isna() & ~excluded
        if bad.any():
            for k, n in item[bad].value_counts(dropna=False).items():
                unknown[k] = unknown.get(k, 0) + int(n)
        m30 = val * item.map(fmap)
        p = pd.DataFrame({"hh_id": df["hh_id"], "q": q.where(~excluded, "CSQ"), "m30": m30.where(~excluded, 0.0),
                          "dur": np.where(item.isin(C.DURABLE_GROUP), m30, 0.0),
                          "pg629": np.where(item == C.PERSONAL_GOODS_SUBTOTAL, val, 0.0),
                          "rent539": np.where(excluded, val * 1.0, 0.0)})[~bad]
        parts.append(p.groupby(["hh_id", "q"], sort=False)[["m30", "dur", "pg629", "rent539"]].sum())
    agg = pd.concat(parts).groupby(level=[0, 1]).sum()
    E = agg["m30"].unstack(fill_value=0.0)
    out = pd.DataFrame({"E1": E.get("FDQ"), "E2": E.get("CSQ"), "E3": E.get("DGQ")}).fillna(0.0)
    out["E3_durable"] = agg["dur"].groupby(level=0).sum()
    out["pg629_l14"] = agg["pg629"].groupby(level=0).sum()
    out["imputed_rent30"] = agg["rent539"].groupby(level=0).sum()   # recorded, not in official MPCE
    log(f"  LEVEL 14: {nrec:,} records (dictionary {C.EXPECTED_ROWS[14]:,}); "
        f"{out.shape[0]:,} households with summary values")
    log(f"  records of items excluded from official MPCE {sorted(C.EXCLUDED_FROM_MPCE)} "
        f"(imputed rent of owner-occupied dwellings): {n_excluded:,}")
    if unknown:
        log(f"  LEVEL 14 item codes outside the summary list (excluded): {unknown}")
    return out


# ------------------------------------------------------------------ Level 13: device basket
@cached("L13")
def load_level13():
    v = C.L13
    keep = list(C.BASKET) + [C.PERSONAL_GOODS_SUBTOTAL]
    cols = list(dict.fromkeys(C.HH_KEY + KEY_EXTRA + list(v.values())))

    def filt(df):
        it = num(df[v["item"]])
        m = it.isin(keep)
        out = df.loc[m].copy()
        out[v["item"]] = it[m]
        return out

    parts, nrec = [], 0
    for df in iter_level(C.RAW, 13, cols, C.INTERIM, chunksize=400_000):
        nrec += len(df)
        parts.append(filt(df))
    l13 = add_key(pd.concat(parts, ignore_index=True))
    log(f"  LEVEL 13: {nrec:,} records read (dictionary {C.EXPECTED_ROWS[13]:,}); "
        f"{len(l13):,} basket/sub-total rows kept")
    for k in ("fh_n", "fh_val", "repair", "sh_n", "sh_val", "total", "hire"):
        l13[v[k]] = num(l13[v[k]])
    neg = (l13[[v["fh_val"], v["repair"], v["sh_val"], v["total"]]] < 0).any(axis=1).sum()
    log(f"  rows with a negative value: {neg}")
    pg = l13[l13[v["item"]] == C.PERSONAL_GOODS_SUBTOTAL].groupby("hh_id")[v["total"]].sum()
    b = l13[l13[v["item"]].isin(list(C.BASKET))].copy()
    b["cat"] = b[v["item"]].map(C.BASKET)
    b["hire_flag"] = ((b[v["hire"]] == 1) & (b[v["fh_val"]].fillna(0) > 0)).astype(float)
    agg = b.groupby(["hh_id", "cat"]).agg(
        F=(v["fh_val"], "sum"), S=(v["sh_val"], "sum"), R=(v["repair"], "sum"),
        Drec=(v["total"], "sum"), Nnew=(v["fh_n"], "sum"), Nsec=(v["sh_n"], "sum"),
        hire=("hire_flag", "max"), rows=(v["item"], "size"))
    dup = int((agg["rows"] > 1).sum())
    log(f"  household x item combinations with more than one row (summed): {dup}")
    wide = agg.drop(columns="rows").unstack("cat")
    wide.columns = [f"{a}_{c}" for a, c in wide.columns]
    for cat in C.BASKET.values():
        for a in ("F", "S", "R", "Drec", "Nnew", "Nsec", "hire"):
            if f"{a}_{cat}" not in wide:
                wide[f"{a}_{cat}"] = 0.0
    wide = wide.reindex(wide.index.union(pg.index)).fillna(0.0)
    wide["pg629_l13"] = pg
    return wide


# ------------------------------------------------------------------ Level 02: members and head
@cached("L02")
def load_level02():
    v = C.L02
    cols = list(dict.fromkeys(C.HH_KEY + KEY_EXTRA + list(v.values())))
    p = add_key(read_level(C.RAW, 2, cols, C.INTERIM))
    for c in v.values():
        p[c] = num(p[c])
    log(f"  LEVEL 02: {len(p):,} person records (dictionary {C.EXPECTED_ROWS[2]:,})")
    # members present when the FDQ was canvassed (fdq = 1) reproduce the FDQ household size P1
    members = p[p[v["fdq_member"]] == 1]
    age = members[v["age"]]
    g = members.groupby("hh_id")
    out = pd.DataFrame({
        "n_members": g.size(),
        "n_children": (age < 15).groupby(members["hh_id"]).sum(),
        "n_youth": ((age >= 15) & (age <= 29)).groupby(members["hh_id"]).sum(),
        "n_elderly": (age >= 60).groupby(members["hh_id"]).sum(),
        "n_age5plus": (age >= 5).groupby(members["hh_id"]).sum(),
        "n_internet": (members[v["internet"]] == 1).groupby(members["hh_id"]).sum(),
    })
    heads = p[p[v["relation"]] == 1].sort_values(["hh_id", v["fdq_member"], v["person"]],
                                                  ascending=[True, False, True])
    nh = heads.groupby("hh_id").size()
    log(f"  households with exactly one head: {(nh == 1).sum():,}; more than one: {(nh > 1).sum():,}"
        f" (first FDQ-member head used)")
    heads = heads.drop_duplicates("hh_id").set_index("hh_id")
    out["head_age"] = heads[v["age"]]
    out["head_female"] = (heads[v["gender"]] == 2).astype(float).where(heads[v["gender"]].notna())
    out["head_edu_level"] = heads[v["edu_level"]]
    out["head_edu_years"] = heads[v["edu_years"]]
    return out


# ------------------------------------------------------------------ Level 03 and Level 11
@cached("L03")
def load_level03():
    cols = list(dict.fromkeys(C.HH_KEY + KEY_EXTRA + ["sector"] + list(C.L03.values())))
    h = add_key(read_level(C.RAW, 3, cols, C.INTERIM)).set_index("hh_id")
    out = pd.DataFrame(index=h.index)
    for k, c in C.L03.items():
        out[k] = num(h[c])
    sector = num(h["sector"])
    out["hh_type_grp"] = np.where(sector == 1, out["hh_type"].map(C.HH_TYPE_RURAL),
                                  out["hh_type"].map(C.HH_TYPE_URBAN))
    out["social_grp"] = out["social_group"].map(C.SOCIAL_GROUP)
    log(f"  LEVEL 03: {len(h):,} households")
    return out


@cached("L11")
def load_level11():
    cols = list(dict.fromkeys(C.HH_KEY + KEY_EXTRA + list(C.L11.values())))
    h = add_key(read_level(C.RAW, 11, cols, C.INTERIM)).set_index("hh_id")
    out = pd.DataFrame(index=h.index)
    for k, c in C.L11.items():
        out[k] = (num(h[c]) == 1).astype(float)   # checkbox ticked = 1 (confirmed in inventory)
    out["free_device"] = out[["free_laptop", "free_tablet", "free_mobile"]].max(axis=1)
    log(f"  LEVEL 11: {len(h):,} households")
    return out


# ------------------------------------------------------------------ assemble
def main():
    t0 = time.time()
    log("# Cleaning and construction log - HCES 2022-23 digital-device expenditure")
    log(f"Run started {time.strftime('%Y-%m-%d %H:%M')}")
    log("\n## Level 01 - households and survey design")
    l1 = load_level01()
    smap = state_code_map(l1)
    log("\n## Level 15 - household sizes per questionnaire")
    l15 = load_level15()
    log("\n## Level 14 - questionnaire summaries (MPCE components)")
    l14 = load_level14()
    log("\n## Level 13 - durable goods (device basket)")
    l13 = load_level13()
    log("\n## Level 02 - household members")
    l2 = load_level02()
    log("\n## Level 03 / Level 11 - household characteristics and assets")
    l3 = load_level03()
    l11 = load_level11()

    hh = l1.set_index("hh_id")
    hh = hh.join(l15).join(l14).join(l13).join(l2).join(l3).join(l11)
    same_w = np.isclose(hh[C.WEIGHT], hh["mult_l15"], rtol=1e-9, atol=1e-6)
    log(f"  multiplier identical in LEVEL 01 and LEVEL 15 for {same_w.mean():.2%} of households")
    hh["state_name"] = hh["state"].map(dict(zip(smap["state"], smap["state_name"])))
    # special stratum of uninhabited villages (stratum 99): in all-India figures, not in State/UT rows
    hh["special_stratum"] = (hh["stratum"] == 99).astype(float)
    log(f"  special stratum (uninhabited villages) households: {int(hh['special_stratum'].sum())} "
        f"in {hh.loc[hh['special_stratum'] == 1, 'fsu'].nunique()} FSUs - kept in all-India estimates, "
        f"excluded from State/UT estimates as in Report 591")
    hh["urban"] = (hh["sector"] == 2).astype(float)
    hh["sector_name"] = hh["sector"].map(C.SECTOR_CODES)

    log("\n## Derived variables")
    all3 = hh[["P1", "P2", "P3"]].notna().all(axis=1)
    # household sizes: P1 from FDQ (Level 15, else Level 03), P2/P3 fall back to P1
    hh["P1"] = hh["P1"].where(hh["P1"] > 0, hh["hh_size_fdq"])
    for p in ("P2", "P3"):
        miss = ~(hh[p] > 0)
        if miss.any():
            log(f"  {p} missing/zero for {int(miss.sum()):,} households -> P1 used")
        hh[p] = hh[p].where(~miss, hh["P1"])
    for e in ("E1", "E2", "E3", "E3_durable"):
        hh[e] = hh[e].fillna(0.0)
    no_sum = (hh[["E1", "E2", "E3"]].sum(axis=1) == 0).sum()
    log(f"  households with no summary values at all: {no_sum:,}")
    hh["mpce"] = hh["E1"] / hh["P1"] + hh["E2"] / hh["P2"] + hh["E3"] / hh["P3"]
    hh["durable_pc"] = hh["E3_durable"] / hh["P3"]
    hh["imputed_rent_pc"] = hh["imputed_rent30"].fillna(0.0) / hh["P2"]
    hh["w"] = hh[C.WEIGHT]
    hh["w_person"] = hh["w"] * hh["P1"]

    # device basket (annual rupees, last 365 days)
    cats = list(C.BASKET.values())
    basket_cols = [c for c in hh.columns if c.split("_")[0] in ("F", "S", "R", "Drec", "Nnew", "Nsec", "hire")
                   and c.split("_")[-1] in cats]
    hh[basket_cols] = hh[basket_cols].fillna(0.0)
    for cat in cats:
        hh[f"A_{cat}"] = hh[f"F_{cat}"] + hh[f"S_{cat}"]
        hh[f"D_{cat}"] = hh[f"A_{cat}"] + hh[f"R_{cat}"]
        hh[f"Y_{cat}"] = (hh[f"A_{cat}"] > 0).astype(float)
        hh[f"N_{cat}"] = hh[f"Nnew_{cat}"] + hh[f"Nsec_{cat}"]
        gap = (hh[f"Drec_{cat}"] - hh[f"D_{cat}"]).abs() > 1
        log(f"  {cat}: recorded total (col. 9) differs from components (cols. 5+6+8) for "
            f"{int(gap.sum()):,} households")
    for a in ("F", "S", "R", "A", "D", "Drec", "N"):
        hh[a] = hh[[f"{a}_{c}" for c in cats]].sum(axis=1)
    hh["Y"] = (hh["A"] > 0).astype(float)
    hh["any_new"] = (hh["F"] > 0).astype(float)
    hh["any_second"] = (hh["S"] > 0).astype(float)
    hh["any_repair"] = (hh["R"] > 0).astype(float)
    hh["hire_any"] = hh[[f"hire_{c}" for c in cats]].max(axis=1)
    hh["lnA"] = np.log(hh["A"].where(hh["A"] > 0))

    chk = hh[["pg629_l13", "pg629_l14"]].dropna()
    if len(chk):
        agree = (chk["pg629_l13"] - chk["pg629_l14"]).abs() <= 1
        log(f"  personal-goods sub-total: Level 13 vs Level 14 agree for {agree.mean():.2%} "
            f"of {len(chk):,} households")

    # adjusted MPCE: remove the basket's own contribution (recorded total, 30-day, per capita)
    hh["basket_pc30"] = hh["Drec"] * (30 / 365) / hh["P3"]
    hh["mpce_adj"] = hh["mpce"] - hh["basket_pc30"]
    valid = (hh["P1"] > 0) & (hh["mpce_adj"] > 0) & hh["w"].gt(0)
    hh["valid_mpce"] = valid.astype(float)
    hh["ln_mpce_adj"] = np.log(hh["mpce_adj"].where(valid))
    q, cuts = sv.weighted_quantile_groups(hh.loc[valid, "mpce_adj"], hh.loc[valid, "w"], 5)
    hh["quintile"] = np.nan
    hh.loc[valid, "quintile"] = q
    log(f"  national household-weighted quintile cut-points of adjusted MPCE (Rs/month): "
        f"{np.round(cuts, 0).tolist()}")
    hh["quintile_sector"] = np.nan
    for s in (1, 2):
        m = valid & (hh["sector"] == s)
        hh.loc[m, "quintile_sector"] = sv.weighted_quantile_groups(hh.loc[m, "mpce_adj"],
                                                                   hh.loc[m, "w"], 5)[0]

    # covariate groupings
    hh["head_edu_grp"] = hh["head_edu_level"].map(C.EDU_GROUP)
    hh["head_age_grp"] = pd.cut(hh["head_age"], [0, 34, 49, 64, 200],
                                labels=["<35", "35-49", "50-64", "65+"]).astype(str).replace("nan", np.nan)
    hh["size_grp"] = pd.cut(hh["P1"], [0, 1, 2, 4, 6, 100], labels=["1", "2", "3-4", "5-6", "7+"]).astype(str).replace("nan", np.nan)
    hh["any_internet"] = (hh["n_internet"] > 0).astype(float).where(hh["n_internet"].notna())
    hh["share_internet"] = (hh["n_internet"] / hh["n_age5plus"].where(hh["n_age5plus"] > 0))

    # survey design identifiers
    hh["strata_id"] = (hh["state"].astype("Int64").astype(str) + "-" + hh["sector"].astype("Int64").astype(str)
                       + "-" + hh["stratum"].astype("Int64").astype(str) + "-"
                       + hh["sub_stratum"].astype("Int64").astype(str))
    hh["psu_id"] = hh["fsu"].astype("Int64").astype(str)
    log(f"  design: {hh['strata_id'].nunique():,} strata, {hh['psu_id'].nunique():,} PSUs (FSUs)")

    # sample flow
    flow("All three questionnaires (FDQ, CSQ, DGQ) recorded", int(all3.sum()))
    flow("Valid positive MPCE and weight", int(((hh["mpce"] > 0) & (hh["w"] > 0)).sum()))
    flow("Valid adjusted MPCE (analysis sample)", int(valid.sum()))
    flow("Households recording device acquisition (A > 0)", int(hh["Y"].sum()))

    keep = (["hh_id", "fsu", "b1q1pt11", "b1q1pt12", "state", "state_name", "sector", "sector_name",
             "urban", "stratum", "sub_stratum", "special_stratum", "district", "panel", "sub_sample", "strata_id",
             "psu_id", "w", "w_person", "P1", "P2", "P3", "E1", "E2", "E3", "E3_durable", "mpce",
             "durable_pc", "imputed_rent_pc", "basket_pc30", "mpce_adj", "ln_mpce_adj", "valid_mpce", "quintile",
             "quintile_sector", "F", "S", "R", "A", "D", "Drec", "N", "Y", "lnA", "any_new",
             "any_second", "any_repair", "hire_any"]
            + [f"{a}_{c}" for c in cats for a in ("F", "S", "R", "A", "D", "Drec", "Y", "N", "Nnew", "Nsec", "hire")]
            + ["n_members", "n_children", "n_youth", "n_elderly", "n_internet", "any_internet",
               "share_internet", "head_age", "head_age_grp", "head_female", "head_edu_level",
               "head_edu_years", "head_edu_grp", "size_grp", "hh_type", "hh_type_grp",
               "social_group", "social_grp", "religion", "owns_land", "dwelling", "ration_card",
               "has_mobile", "has_laptop", "has_tv", "free_laptop", "free_tablet", "free_mobile",
               "free_device", "online_mobile", "online_personal", "usual_exp_fdq", "usual_exp_csq",
               "usual_exp_dgq", "pg629_l13", "pg629_l14"])
    out = hh.reset_index()[keep]
    path = C.PROCESSED / "hces2022_dde_household.csv.gz"
    out.to_csv(path, index=False, compression="gzip")
    log(f"\nWritten {path.name}: {len(out):,} households x {out.shape[1]} variables "
        f"({time.time() - t0:.0f} s)")
    pd.DataFrame(FLOW).to_csv(C.TABLES / "T01_sample_flow.csv", index=False)
    write_codebook(out.columns)
    (C.LOGS / "cleaning_log.md").write_text("\n".join(LOG) + "\n")


CODEBOOK = {
    "hh_id": ("Household identifier built from FSU serial no., second-stage stratum and sample household no.", "L01"),
    "w": ("Household multiplier (official final weight)", "L01 mult"),
    "w_person": ("Person weight = multiplier x FDQ household size (used for MPCE averages)", "derived"),
    "strata_id": ("Variance stratum: State x sector x stratum x sub-stratum", "L01"),
    "psu_id": ("Primary sampling unit: first-stage unit (village / urban block)", "L01 fsu"),
    "special_stratum": ("1 = special stratum of uninhabited villages (stratum 99); excluded from State/UT estimates", "L01 stratum"),
    "P1": ("Household size when FDQ was canvassed", "L15 section A2 (else L03 b2q2pt1)"),
    "P2": ("Household size when CSQ was canvassed", "L15 section B2"),
    "P3": ("Household size when DGQ was canvassed", "L15 section C2"),
    "E1": ("Food expenditure, 30-day equivalent (Rs)", "L14 section A1"),
    "E2": ("Consumables and services expenditure, 30-day equivalent (Rs)", "L14 section B1"),
    "E3": ("Durables, clothing, footwear and bedding expenditure, 30-day equivalent (Rs)", "L14 section C1"),
    "E3_durable": ("Durable-goods groups only (Section 14), 30-day equivalent (Rs)", "L14 section C1"),
    "mpce": ("Monthly per capita consumption expenditure = E1/P1 + E2/P2 + E3/P3 (Rs)", "Report 591 App. B 3.5"),
    "durable_pc": ("Durable-goods expenditure per capita, 30-day (Rs)", "derived"),
    "imputed_rent_pc": ("Imputed rent of owner-occupied dwelling per capita, 30-day (Rs); recorded but excluded from official MPCE", "L14 item 539"),
    "basket_pc30": ("Device-basket total expenditure per capita, 30-day equivalent (Rs)", "derived"),
    "mpce_adj": ("MPCE excluding the device basket (Rs/month); consumption proxy, not income", "derived"),
    "ln_mpce_adj": ("Natural log of adjusted MPCE", "derived"),
    "quintile": ("National household-weighted quintile of adjusted MPCE (1 = poorest)", "derived"),
    "quintile_sector": ("Sector-specific household-weighted quintile of adjusted MPCE", "derived"),
    "F": ("First-hand purchase value of basket, last 365 days (Rs)", "L13 col. 5"),
    "S": ("Second-hand purchase value of basket, last 365 days (Rs)", "L13 col. 8"),
    "R": ("Repair and maintenance cost of basket, last 365 days (Rs)", "L13 col. 6"),
    "A": ("Acquisition spending = F + S (Rs)", "derived"),
    "D": ("Total device spending = A + R (Rs)", "derived"),
    "Drec": ("Recorded total expenditure on basket items, col. 9 (Rs)", "L13 col. 9"),
    "N": ("Number of devices bought (first-hand + second-hand); counts are recorded for items 623 and 622 only (item 035 has no count)", "L13 cols. 3+7"),
    "Y": ("1 if the household recorded any basket acquisition (A > 0)", "derived"),
    "hire_any": ("1 if any first-hand basket purchase was on hire purchase", "L13 col. 4"),
}


def write_codebook(columns):
    rows = []
    for c in columns:
        desc, src = CODEBOOK.get(c, ("", ""))
        if not desc:
            for cat in C.BASKET.values():
                if c.endswith("_" + cat):
                    base = c[: -len(cat) - 1]
                    d0 = CODEBOOK.get(base, (base, ""))[0]
                    desc, src = f"{d0} - {C.BASKET_LABELS[cat]}", "L13 / derived"
        rows.append({"variable": c, "description": desc, "source": src})
    pd.DataFrame(rows).to_csv(C.PROCESSED / "codebook.csv", index=False)


if __name__ == "__main__":
    main()
