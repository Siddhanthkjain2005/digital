"""Step 5 - survey-weighted two-part models of device acquisition spending.

Part 1  logit:      P(A > 0 | X)                    -> odds ratios
Part 2  Gamma GLM:  E(A | A > 0, X), log link       -> spending ratios among buyers
Combined:           E(A | X) = P(A > 0 | X) x E(A | A > 0, X)
The MPCE elasticity of expected spending is  beta_lnM (1 - p) + alpha_lnM  (averaged over
households); its standard error uses the joint design-based covariance of both parts.

Covariates (core): ln adjusted MPCE, urban, State/UT effects, ln household size, head's age
group, sex and education, household type, social group. Extended: + share of members using
the internet, number of members aged 15-29.

Outputs (outputs/tables): T07_logit.csv, T08_gamma.csv, T09_two_part_effects.csv,
T09b_category_models.csv, T09c_engel_curve.csv, T10_diagnostics.csv, T10b_calibration.csv,
T11_sensitivity.csv; outputs/logs/models_summary.md
"""
import json
import sys

import numpy as np
import pandas as pd

import config as C
import survey as sv
from report_utils import md_table

CAT_REF = {"head_age_grp": "35-49", "head_edu_grp": "Not literate",
           "hh_type_grp": "Self-employed", "social_grp": "Others"}
NEEDED = ["ln_mpce_adj", "P1", "head_female", "state_name"] + list(CAT_REF)
LOG = []


def log(s=""):
    print(s, flush=True)
    LOG.append(s)


# ------------------------------------------------------------------ design matrix
class Spec:
    def __init__(self, ms, extended=False, mpce_var="ln_mpce_adj", quadratic=False):
        self.extended = extended
        self.quadratic = quadratic
        self.mpce_var = mpce_var
        w = ms["w"].to_numpy()
        self.center = {"m": np.average(ms[mpce_var], weights=w),
                       "s": np.average(np.log(ms["P1"]), weights=w)}
        self.levels = {v: [l for l in sorted(ms[v].dropna().unique()) if l != ref]
                       for v, ref in CAT_REF.items()}
        names = sorted(ms["state_name"].unique())
        ref = (C.REFERENCE_STATE if C.REFERENCE_STATE in names
               else ms.groupby("state_name")["w"].sum().idxmax())
        self.ref_state = ref
        self.states = [s for s in names if s != ref]
        if extended:
            self.center["y"] = np.average(ms["n_youth"], weights=w)

    def X(self, df):
        cols = {"Intercept": np.ones(len(df)),
                "ln adjusted MPCE": df[self.mpce_var].to_numpy() - self.center["m"],
                "Urban": df["urban"].to_numpy(),
                **({"ln adjusted MPCE squared": (df[self.mpce_var].to_numpy() - self.center["m"]) ** 2}
                   if self.quadratic else {}),
                "ln household size": np.log(df["P1"].to_numpy()) - self.center["s"],
                "Female head": df["head_female"].to_numpy()}
        for v, levs in self.levels.items():
            for l in levs:
                cols[f"{v}: {l}"] = (df[v] == l).to_numpy(float)
        if self.extended:
            cols["Share of members using internet"] = df["share_internet"].fillna(0).to_numpy()
            cols["Members aged 15-29"] = df["n_youth"].to_numpy() - self.center["y"]
        for s in self.states:
            cols[f"State: {s}"] = (df["state_name"] == s).to_numpy(float)
        names = list(cols)
        return np.column_stack([cols[n] for n in names]), names


def expit(x):
    return 0.5 * (1 + np.tanh(0.5 * x))


# ------------------------------------------------------------------ two-part fitting
def prune_sparse(X, names, y, pos, min_count=10):
    """Drop 0/1 indicator columns with too few buyers or non-buyers (prevents separation)."""
    keep = []
    for i, n in enumerate(names):
        col = X[:, i]
        if n == "Intercept" or not np.isin(col, (0.0, 1.0)).all():
            keep.append(i)
            continue
        on = col == 1
        if (y[on].sum() >= min_count and (1 - y[on]).sum() >= min_count
                and (on & pos).sum() >= min_count):
            keep.append(i)
    dropped = [names[i] for i in range(len(names)) if i not in keep]
    return keep, dropped


def fit_two_part(ms, d, X, names, y_col="Y", a_col="A", positive="gamma"):
    w = ms["w"].to_numpy(float)
    A = ms[a_col].to_numpy(float)
    y = (A > 0).astype(float) if y_col is None else ms[y_col].to_numpy(float)
    pos = A > 0
    keep, dropped = prune_sparse(X, names, y, pos)
    if dropped:
        log(f"  [{a_col}] sparse indicators merged into reference: {dropped}")
    X, names = X[:, keep], [names[i] for i in keep]
    f1 = sv.fit_glm(X, y, w, "logit", design=d, names=names)
    if positive == "gamma":
        f2 = sv.fit_glm(X[pos], A[pos], w[pos], "gamma", names=names)
    else:                                   # log-normal: WLS on ln A
        f2 = sv.wls(X[pos], np.log(A[pos]), w[pos], names=names)
    Z2 = np.zeros((len(ms), X.shape[1]))
    Z2[pos] = f2.pop("S") @ f2["Hinv"]
    f2["V"] = d.vcov(Z2)
    f2["se"] = np.sqrt(np.diag(f2["V"]))
    f2["names"] = names
    Z = np.hstack([f1.pop("Z"), Z2])     # joint influence matrix of both parts
    del Z2
    return {"f1": f1, "f2": f2, "Z": Z, "pos": pos, "w": w, "y": y, "A": A,
            "X": X, "names": names, "d": d, "positive": positive}


def avg_effect(tp, fun):
    """Average over households of fun(b, a, X) with linearised SE (two-part delta method).

    fun returns (values_i, grad_b_i, grad_a_i) where grads are n x k arrays.
    """
    b, a = tp["f1"]["beta"], tp["f2"]["beta"]
    w = tp["w"]
    W = w.sum()
    val, gb, ga = fun(b, a, tp["X"])
    est = np.sum(w * val) / W
    g = np.concatenate([(w[:, None] * gb).sum(0) / W, (w[:, None] * ga).sum(0) / W])
    psi = w * (val - est) / W + tp["Z"] @ g
    se = float(np.sqrt(tp["d"].vcov(psi)[0, 0]))
    return {"est": est, "se": se, "lo": est - sv.Z95 * se, "hi": est + sv.Z95 * se}


def elasticities(tp, var="ln adjusted MPCE"):
    """Overall, participation and intensity MPCE elasticities of expected spending."""
    j = tp["names"].index(var)
    k = tp["X"].shape[1]
    ej = np.zeros(k)
    ej[j] = 1.0

    def overall(b, a, X):
        p = expit(X @ b)
        val = b[j] * (1 - p) + a[j]
        gb = ej[None, :] * (1 - p)[:, None] - (b[j] * p * (1 - p))[:, None] * X
        return val, gb, np.tile(ej, (len(p), 1))

    def particip(b, a, X):
        p = expit(X @ b)
        gb = ej[None, :] * (1 - p)[:, None] - (b[j] * p * (1 - p))[:, None] * X
        return b[j] * (1 - p), gb, np.zeros_like(X)

    return {"overall": avg_effect(tp, overall), "participation": avg_effect(tp, particip),
            "intensity": {"est": tp["f2"]["beta"][j], "se": tp["f2"]["se"][j],
                          "lo": tp["f2"]["beta"][j] - sv.Z95 * tp["f2"]["se"][j],
                          "hi": tp["f2"]["beta"][j] + sv.Z95 * tp["f2"]["se"][j]}}


def elasticities_quadratic(tp):
    """Average elasticities when ln M* enters both parts with a squared term."""
    j = tp["names"].index("ln adjusted MPCE")
    j2 = tp["names"].index("ln adjusted MPCE squared")

    def parts_(b, a, X, which):
        m = X[:, j]
        p = expit(X @ b)
        sb, sa = b[j] + 2 * b[j2] * m, a[j] + 2 * a[j2] * m
        gb = np.zeros_like(X)
        ga = np.zeros_like(X)
        if which in ("overall", "participation"):
            gb[:, j], gb[:, j2] = 1 - p, 2 * m * (1 - p)
            gb -= (sb * p * (1 - p))[:, None] * X
        if which in ("overall", "intensity"):
            ga[:, j], ga[:, j2] = 1.0, 2 * m
        val = {"overall": sb * (1 - p) + sa, "participation": sb * (1 - p), "intensity": sa}[which]
        return val, gb, ga

    return {w_: avg_effect(tp, lambda b, a, X, w_=w_: parts_(b, a, X, w_))
            for w_ in ("overall", "participation", "intensity")}


def mean_component(tp, Xa, Xb=None, part="EA"):
    """Average predicted level (or contrast Xa - Xb) of p, mu among buyers, or E(A)."""
    def fun(b, a, X):
        def comp(Xm):
            p, mu = expit(Xm @ b), np.exp(Xm @ a)
            if part == "p":
                return p, (p * (1 - p))[:, None] * Xm, np.zeros_like(Xm)
            if part == "mu":
                return mu, np.zeros_like(Xm), mu[:, None] * Xm
            return p * mu, (mu * p * (1 - p))[:, None] * Xm, (p * mu)[:, None] * Xm
        va, gba, gaa = comp(Xa)
        if Xb is None:
            return va, gba, gaa
        vb, gbb, gab = comp(Xb)
        return va - vb, gba - gbb, gaa - gab
    return avg_effect(tp, fun)


def set_col(X, names, col, value):
    X2 = X.copy()
    X2[:, names.index(col)] = value
    return X2


# ------------------------------------------------------------------ diagnostics
def link_test(X, y, w, family, d, eta):
    Xl = np.column_stack([np.ones(len(eta)), eta, eta ** 2])
    if family == "logit":
        f = sv.fit_glm(Xl, y, w, "logit", design=d, names=["c", "eta", "eta2"])
        return f["beta"][2], f["se"][2]
    f = sv.fit_glm(Xl, y, w, "gamma", names=["c", "eta", "eta2"])
    return f["beta"][2], np.nan


def cv_folds(ms, k=5):
    psus = np.array(sorted(ms["psu_id"].astype(str).unique()))
    rng = np.random.default_rng(C.SEED)
    fold_of = dict(zip(psus, rng.permutation(len(psus)) % k))
    return ms["psu_id"].astype(str).map(fold_of).to_numpy()


def cross_validate(ms, spec, k=5):
    X, names = spec.X(ms)
    y, A, w = ms["Y"].to_numpy(float), ms["A"].to_numpy(float), ms["w"].to_numpy(float)
    folds = cv_folds(ms, k)
    pred_p, pred_g, pred_l = np.zeros(len(ms)), np.zeros(len(ms)), np.zeros(len(ms))
    bench = np.zeros(len(ms))
    cell = (ms["sector"].astype(str) + "|" + ms["quintile"].astype(str) + "|" + ms["state_name"]).to_numpy()
    for f in range(k):
        tr, te = folds != f, folds == f
        f1 = sv.fit_glm(X[tr], y[tr], w[tr], "logit")
        pt = tr & (A > 0)
        f2 = sv.fit_glm(X[pt], A[pt], w[pt], "gamma")
        fl = sv.wls(X[pt], np.log(A[pt]), w[pt])
        smear = np.average(np.exp(fl["resid"]), weights=w[pt])
        pred_p[te] = expit(X[te] @ f1["beta"])
        pred_g[te] = np.exp(X[te] @ f2["beta"])
        pred_l[te] = np.exp(X[te] @ fl["beta"]) * smear
        cm = pd.DataFrame({"c": cell[tr], "wa": w[tr] * A[tr], "w": w[tr]}).groupby("c").sum()
        cmean = (cm["wa"] / cm["w"]).to_dict()
        overall = np.sum(w[tr] * A[tr]) / np.sum(w[tr])
        bench[te] = [cmean.get(c, overall) for c in cell[te]]
    pos = A > 0

    def rmse(e, m):
        return float(np.sqrt(np.average(e[m] ** 2, weights=w[m])))

    def mae(e, m):
        return float(np.average(np.abs(e[m]), weights=w[m]))

    allm = np.ones(len(ms), bool)
    return {"cv_auc": sv.weighted_auc(pred_p, y, w),
            "cv_brier": float(np.average((pred_p - y) ** 2, weights=w)),
            "cv_rmse_positive_gamma": rmse(A - pred_g, pos), "cv_rmse_positive_lognormal": rmse(A - pred_l, pos),
            "cv_mae_positive_gamma": mae(A - pred_g, pos), "cv_mae_positive_lognormal": mae(A - pred_l, pos),
            "cv_rmse_EA_two_part": rmse(A - pred_p * pred_g, allm), "cv_rmse_EA_cell_means": rmse(A - bench, allm),
            "cv_mae_EA_two_part": mae(A - pred_p * pred_g, allm), "cv_mae_EA_cell_means": mae(A - bench, allm)}


# ------------------------------------------------------------------ main
ALL_PARTS = ["core", "groups", "engel", "diagnostics", "sensitivity"]


def main():
    """Run all parts, or a subset with --part core,groups (useful on slow machines)."""
    parts = sys.argv[sys.argv.index("--part") + 1].split(",") if "--part" in sys.argv else ALL_PARTS
    hh = pd.read_csv(C.PROCESSED / "hces2022_dde_household.csv.gz", low_memory=False)
    base = hh["valid_mpce"] == 1
    ms = hh[base & hh[NEEDED].notna().all(axis=1)].reset_index(drop=True).copy()
    log(f"# Two-part model results ({', '.join(parts)})")
    log(f"Model sample: {len(ms):,} of {int(base.sum()):,} households with valid adjusted MPCE "
        f"({int(base.sum()) - len(ms):,} dropped for missing covariates); buyers: {int(ms['Y'].sum()):,}")
    if "core" in parts:
        flow = pd.read_csv(C.TABLES / "T01_sample_flow.csv")
        flow = pd.concat([flow, pd.DataFrame([{"step": "Complete covariates (model sample)",
                                                "households": len(ms), "note": ""},
                                               {"step": "Buyers in model sample (positive part)",
                                                "households": int(ms["Y"].sum()), "note": ""}])])
        flow.drop_duplicates("step", keep="last").to_csv(C.TABLES / "T01_sample_flow.csv", index=False)

    d = sv.Design(ms["strata_id"], ms["psu_id"], ms["w"])
    spec = Spec(ms)
    X0, names0 = spec.X(ms)
    tp = fit_two_part(ms, d, X0, names0)
    X, names = tp["X"], tp["names"]
    log(f"Logit converged: {tp['f1']['converged']} ({tp['f1']['iterations']} it.); "
        f"Gamma converged: {tp['f2']['converged']} ({tp['f2']['iterations']} it.)")
    if "core" in parts:
        spec2 = Spec(ms, extended=True)
        tp2 = fit_two_part(ms, d, *spec2.X(ms))
        # ---------- coefficient tables
        t7 = sv.coef_table(tp["f1"]).assign(model="Core")
        t7b = sv.coef_table(tp2["f1"]).assign(model="Extended")
        pd.concat([t7, t7b]).to_csv(C.TABLES / "T07_logit.csv", index=False)
        t8 = sv.coef_table(tp["f2"]).assign(model="Core")
        t8b = sv.coef_table(tp2["f2"]).assign(model="Extended")
        pd.concat([t8, t8b]).to_csv(C.TABLES / "T08_gamma.csv", index=False)
        with (C.TABLES / "dashboard_scoring.json").open("w", encoding="utf-8") as scoring:
            json.dump({"Core": spec.center, "Extended": spec2.center}, scoring, indent=2)
            scoring.write("\n")
        st_idx = [i for i, n in enumerate(names) if n.startswith("State: ")]
        if st_idx:
            wl1, wl2 = sv.wald_test(tp["f1"], st_idx), sv.wald_test(tp["f2"], st_idx)
            log(f"Joint test of State/UT effects - logit chi2({wl1[1]}) = {wl1[0]:.1f}, p = {wl1[2]:.2g}; "
                f"gamma chi2({wl2[1]}) = {wl2[0]:.1f}, p = {wl2[2]:.2g}")
            pd.DataFrame([{"test": "State/UT effects (logit)", "chi2": wl1[0], "df": wl1[1], "p": wl1[2]},
                          {"test": "State/UT effects (gamma)", "chi2": wl2[0], "df": wl2[1], "p": wl2[2]}]
                         ).to_csv(C.TABLES / "T07b_joint_tests.csv", index=False)
        else:
            log("WARNING: no State/UT indicators in the model - check state_code_map.csv")

        # ---------- two-part effects
        rows = []
        for kind, e in elasticities(tp).items():
            rows.append({"effect": f"MPCE elasticity of E(A) - {kind}", **e})
        rows.append({"effect": "Mean predicted P(A>0) x 100",
                     **{k: v * 100 for k, v in mean_component(tp, X, part="p").items()}})
        rows.append({"effect": "Mean predicted E(A) (Rs/yr)", **mean_component(tp, X)})
        for col, lab in (("Urban", "Urban vs rural"), ("Female head", "Female vs male head")):
            X1, X0c = set_col(X, names, col, 1), set_col(X, names, col, 0)
            rows.append({"effect": f"AME on P(A>0) x 100: {lab}",
                         **{k: v * 100 for k, v in mean_component(tp, X1, X0c, "p").items()}})
            rows.append({"effect": f"AME on E(A) (Rs/yr): {lab}", **mean_component(tp, X1, X0c)})
        edu_cols = [n for n in names if n.startswith("head_edu_grp: ")]
        if "head_edu_grp: Graduate & above" in names:
            X1 = X.copy()
            X1[:, [names.index(c) for c in edu_cols]] = 0
            X0c = X1.copy()
            X1[:, names.index("head_edu_grp: Graduate & above")] = 1
            rows.append({"effect": "AME on P(A>0) x 100: graduate vs not-literate head",
                         **{k: v * 100 for k, v in mean_component(tp, X1, X0c, "p").items()}})
            rows.append({"effect": "AME on E(A) (Rs/yr): graduate vs not-literate head",
                         **mean_component(tp, X1, X0c)})
        T9 = pd.DataFrame(rows)
        T9.to_csv(C.TABLES / "T09_two_part_effects.csv", index=False)
        log(md_table(T9, 3))

    if "groups" in parts:
        # ---------- sector-specific and category-specific models
        rows = []

        def model_row(label, t, n):
            e = elasticities(t)
            r = {"model": label, "n": n, "buyers": int(t["pos"].sum()),
                 **{f"elast_{k}": v["est"] for k, v in e.items()},
                 **{f"elast_{k}_lo": v["lo"] for k, v in e.items()},
                 **{f"elast_{k}_hi": v["hi"] for k, v in e.items()},
                 "mean_pred_participation_pct": 100 * np.average(t["f1"]["mu"], weights=t["w"])}
            if "Urban" in t["names"]:
                iu = t["names"].index("Urban")
                r["or_urban"] = np.exp(t["f1"]["beta"][iu])
                r["ratio_urban_buyers"] = np.exp(t["f2"]["beta"][iu])
            return r

        for s_code, sname in C.SECTOR_CODES.items():
            sub = ms[(ms["sector"] == s_code).to_numpy()].reset_index(drop=True)
            ds = sv.Design(sub["strata_id"], sub["psu_id"], sub["w"])
            Xs, ns = Spec(sub).X(sub)
            keep = [i for i, n in enumerate(ns) if n != "Urban"]
            t = fit_two_part(sub, ds, Xs[:, keep], [ns[i] for i in keep])
            rows.append(model_row(f"{sname} households (basket)", t, len(sub)))
        for cat in C.BASKET.values():
            t = fit_two_part(ms, d, X0, names0, y_col=f"Y_{cat}", a_col=f"A_{cat}")
            rows.append(model_row(f"{cat} (all households)", t, len(ms)))
        T9b = pd.DataFrame(rows)
        T9b.to_csv(C.TABLES / "T09b_category_models.csv", index=False)
        log(md_table(T9b[["model", "n", "buyers", "elast_overall", "elast_overall_lo", "elast_overall_hi",
                          "elast_participation", "elast_intensity"]], 3))

    if "engel" in parts:
        # ---------- Engel curve: predicted quantities over an MPCE grid, by sector
        lo_hi = sv.weighted_quantiles(ms["mpce_adj"], ms["w"], [0.05, 0.95])
        grid = np.exp(np.linspace(np.log(lo_hi[0]), np.log(lo_hi[1]), 15))
        rows = []
        for s_code, sname in C.SECTOR_CODES.items():
            m = (ms["sector"] == s_code).to_numpy()
            tps = dict(tp)
            tps["w"] = tp["w"] * m
            for g in grid:
                Xg = set_col(X, names, "ln adjusted MPCE", np.log(g) - spec.center["m"])
                for part, lab in (("p", "participation_pct"), ("mu", "mean_A_buyers"), ("EA", "expected_A")):
                    e = mean_component(tps, Xg, part=part)
                    f = 100 if part == "p" else 1
                    rows.append({"sector": sname, "mpce_adj": g, "quantity": lab, "est": e["est"] * f,
                                 "lo": e["lo"] * f, "hi": e["hi"] * f})
        pd.DataFrame(rows).to_csv(C.TABLES / "T09c_engel_curve.csv", index=False)

    if "diagnostics" in parts:
        # ---------- diagnostics
        diag = {}
        f1, f2 = tp["f1"], tp["f2"]
        p_hat = f1["mu"]
        diag["in_sample_auc"] = sv.weighted_auc(p_hat, tp["y"], tp["w"])
        lt1 = link_test(X, tp["y"], tp["w"], "logit", d, f1["eta"])
        diag["link_test_logit_eta2_coef"], diag["link_test_logit_eta2_z"] = lt1[0], lt1[0] / lt1[1]
        pos = tp["pos"]
        eta2 = X[pos] @ f2["beta"]
        Xl = np.column_stack([np.ones(pos.sum()), eta2, eta2 ** 2])
        fl = sv.fit_glm(Xl, tp["A"][pos], tp["w"][pos], "gamma")
        Zl = np.zeros((len(ms), 3))
        Zl[pos] = fl["S"] @ fl["Hinv"]
        se_l = np.sqrt(np.diag(d.vcov(Zl)))
        diag["link_test_gamma_eta2_coef"], diag["link_test_gamma_eta2_z"] = fl["beta"][2], fl["beta"][2] / se_l[2]
        mu = np.exp(eta2)
        r2 = np.log((tp["A"][pos] - mu) ** 2 + 1e-9)
        park = sv.wls(np.column_stack([np.ones(pos.sum()), np.log(mu)]), r2, tp["w"][pos])
        Zp = np.zeros((len(ms), 2))
        Zp[pos] = park["S"] @ park["Hinv"]
        diag["park_test_lambda"] = park["beta"][1]
        diag["park_test_lambda_se"] = float(np.sqrt(np.diag(d.vcov(Zp)))[1])
        for c in ("ln adjusted MPCE", "ln household size", "Urban", "Female head"):
            i = names.index(c)
            others = [k for k in range(X.shape[1]) if k != i]
            r = sv.wls(X[:, others], X[:, i], tp["w"])
            tss = np.average((X[:, i] - np.average(X[:, i], weights=tp["w"])) ** 2, weights=tp["w"])
            diag[f"VIF {c}"] = tss / np.average(r["resid"] ** 2, weights=tp["w"])
        tq = fit_two_part(ms, d, *Spec(ms, quadratic=True).X(ms))
        ltq = link_test(tq["X"], tq["y"], tq["w"], "logit", d, tq["f1"]["eta"])
        diag["link_test_logit_eta2_z_quadratic_spec"] = ltq[0] / ltq[1]
        diag.update(cross_validate(ms, spec))
        diag["logit_converged"], diag["gamma_converged"] = f1["converged"], f2["converged"]
        diag["max_abs_logit_coef"] = float(np.max(np.abs(f1["beta"])))
        T10 = pd.DataFrame([{"diagnostic": k, "value": v} for k, v in diag.items()])
        T10.to_csv(C.TABLES / "T10_diagnostics.csv", index=False)
        log(md_table(T10, 4))
        dec = np.minimum((sv.fractional_rank(p_hat, tp["w"]) * 10).astype(int), 9)
        cal = pd.DataFrame({"decile": dec + 1, "w": tp["w"], "wy": tp["w"] * tp["y"], "wp": tp["w"] * p_hat})
        cal = cal.groupby("decile").sum()
        cal = pd.DataFrame({"observed_pct": 100 * cal["wy"] / cal["w"], "predicted_pct": 100 * cal["wp"] / cal["w"]})
        cal.reset_index().to_csv(C.TABLES / "T10b_calibration.csv", index=False)

    if "sensitivity" in parts:
        # ---------- sensitivity analyses
        rows = []

        def summarise(label, t):
            e = elasticities(t)
            iu = t["names"].index("Urban") if "Urban" in t["names"] else None
            rows.append({"scenario": label, "n": len(t["y"]), "buyers": int(t["pos"].sum()),
                         "elasticity": e["overall"]["est"], "elasticity_lo": e["overall"]["lo"],
                         "elasticity_hi": e["overall"]["hi"], "participation_elasticity": e["participation"]["est"],
                         "intensity_elasticity": e["intensity"]["est"],
                         "or_urban": np.exp(t["f1"]["beta"][iu]) if iu is not None else np.nan,
                         "ratio_urban_buyers": np.exp(t["f2"]["beta"][iu]) if iu is not None else np.nan})

        summarise("Main: acquisition A, Gamma, adjusted MPCE", tp)
        summarise("Outcome includes repairs (D = A + R)", fit_two_part(ms, d, X0, names0, y_col=None, a_col="D"))
        cap = sv.weighted_quantiles(ms.loc[ms["A"] > 0, "A"], ms.loc[ms["A"] > 0, "w"], [0.99])[0]
        summarise(f"A winsorised at buyers' 99th percentile (Rs {cap:,.0f})",
                  fit_two_part(ms.assign(A_w=ms["A"].clip(upper=cap)), d, X0, names0, a_col="A_w"))
        sub = ms[(ms["free_device"] != 1).to_numpy()].reset_index(drop=True)
        ds = sv.Design(sub["strata_id"], sub["psu_id"], sub["w"])
        summarise("Excluding households that received a free device", fit_two_part(sub, ds, *spec.X(sub)))
        summarise("Log-normal positive part (WLS on ln A)", fit_two_part(ms, d, X0, names0, positive="lognormal"))
        ms_u = ms.assign(ln_mpce=np.log(ms["mpce"]))
        summarise("Unadjusted MPCE", fit_two_part(ms_u, d, *Spec(ms_u, mpce_var="ln_mpce").X(ms_u)))
        summarise("Extended covariates (internet use, members 15-29)", get_tp2())
        tq = fit_two_part(ms, d, *Spec(ms, quadratic=True).X(ms))
        eq = elasticities_quadratic(tq)
        iu = tq["names"].index("Urban")
        rows.append({"scenario": "Quadratic in ln MPCE (average elasticity)", "n": len(tq["y"]),
                     "buyers": int(tq["pos"].sum()), "elasticity": eq["overall"]["est"],
                     "elasticity_lo": eq["overall"]["lo"], "elasticity_hi": eq["overall"]["hi"],
                     "participation_elasticity": eq["participation"]["est"],
                     "intensity_elasticity": eq["intensity"]["est"],
                     "or_urban": np.exp(tq["f1"]["beta"][iu]), "ratio_urban_buyers": np.exp(tq["f2"]["beta"][iu])})
        T11 = pd.DataFrame(rows)
        T11.to_csv(C.TABLES / "T11_sensitivity.csv", index=False)
        log(md_table(T11, 3))
    mode = "w" if parts[0] == ALL_PARTS[0] else "a"
    with open(C.LOGS / "models_summary.md", mode) as f:
        f.write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
