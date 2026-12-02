"""Design-based estimation for the HCES two-stage stratified sample (numpy only).

* Point estimates use the official household multipliers as weights.
* Standard errors use Taylor-series linearisation with first-stage units (FSUs) as
  primary sampling units (PSUs) within strata (State x sector x stratum x sub-stratum),
  the 'ultimate cluster' approximation used by Stata `svy` and R `survey`.
* Generalised linear models are fitted by weighted maximum pseudo-likelihood (IRLS);
  their covariance is the design-based sandwich H^-1 B H^-1.
"""
import math

import numpy as np
import pandas as pd

Z95 = 1.959963984540054


def norm_p(z):
    """Two-sided normal p-value."""
    return math.erfc(abs(z) / math.sqrt(2.0))


class Design:
    def __init__(self, strata, psu, weights, lonely="adjust"):
        self.w = np.asarray(weights, dtype=float)
        self.n = self.w.size
        s = pd.Series(np.asarray(strata)).astype(str).to_numpy()
        p = pd.Series(np.asarray(psu)).astype(str).to_numpy()
        # PSU identifiers are made unique within strata
        self.psu = pd.factorize(pd.Series(s) + "|" + pd.Series(p))[0]
        self.n_psu = int(self.psu.max()) + 1
        psu_stratum = np.empty(self.n_psu, dtype=np.int64)
        strat_codes = pd.factorize(pd.Series(s))[0]
        psu_stratum[self.psu] = strat_codes
        self.psu_stratum = psu_stratum
        self.n_strata = int(strat_codes.max()) + 1
        nh = np.bincount(psu_stratum, minlength=self.n_strata)
        self.nh = nh
        f = np.where(nh > 1, nh / np.maximum(nh - 1, 1), 1.0)
        self.sqrt_f = np.sqrt(f[psu_stratum])
        self.single = nh[psu_stratum] == 1
        self.lonely = lonely

    def psu_totals(self, U):
        U = np.asarray(U, dtype=float)
        if U.ndim == 1:
            U = U[:, None]
        return np.column_stack([np.bincount(self.psu, weights=U[:, j], minlength=self.n_psu)
                                for j in range(U.shape[1])])

    def vcov(self, U):
        """Linearised covariance of totals of the per-household contributions U (n x k)."""
        U = np.asarray(U, dtype=float)
        if U.ndim == 1:
            U = U[:, None]
        T = self.psu_totals(U)
        k = T.shape[1]
        means = np.column_stack([np.bincount(self.psu_stratum, weights=T[:, j],
                                             minlength=self.n_strata) for j in range(k)])
        means = means / np.maximum(self.nh, 1)[:, None]
        dev = T - means[self.psu_stratum]
        if self.lonely == "adjust" and self.single.any():
            dev[self.single] = T[self.single] - T.mean(axis=0)
        D = dev * self.sqrt_f[:, None]
        return D.T @ D


# ------------------------------------------------------------------ descriptive estimators
def ratio(design, y, x=None, domain=None):
    """Weighted ratio sum(w*y)/sum(w*x) within a domain, with linearised SE.

    x=None gives a mean (or a proportion when y is 0/1). Out-of-domain households keep their
    PSU/stratum membership, which is the correct way to estimate domain variances.
    """
    w = design.w
    y = np.asarray(y, dtype=float)
    x = np.ones_like(y) if x is None else np.asarray(x, dtype=float)
    d = np.ones_like(y) if domain is None else np.asarray(domain, dtype=float)
    ok = ~(np.isnan(y) | np.isnan(x))
    d = d * ok
    yv, xv = np.where(ok, y, 0.0), np.where(ok, x, 0.0)
    X = np.sum(w * d * xv)
    if X == 0:
        return {"est": np.nan, "se": np.nan, "lo": np.nan, "hi": np.nan, "n": 0, "u": None}
    R = np.sum(w * d * yv) / X
    u = w * d * (yv - R * xv) / X
    se = float(np.sqrt(design.vcov(u)[0, 0]))
    return {"est": R, "se": se, "lo": R - Z95 * se, "hi": R + Z95 * se,
            "n": int(np.sum(d > 0)), "u": u}


def total(design, y, domain=None):
    w = design.w
    y = np.nan_to_num(np.asarray(y, dtype=float))
    d = np.ones_like(y) if domain is None else np.asarray(domain, dtype=float)
    u = w * d * y
    T = u.sum()
    se = float(np.sqrt(design.vcov(u)[0, 0]))
    return {"est": T, "se": se, "lo": T - Z95 * se, "hi": T + Z95 * se, "n": int(np.sum(d > 0)),
            "u": u}


def difference(design, est_a, est_b):
    """Design-based test of est_a - est_b using their linearised contributions."""
    du = est_a["u"] - est_b["u"]
    se = float(np.sqrt(design.vcov(du)[0, 0]))
    diff = est_a["est"] - est_b["est"]
    z = diff / se if se > 0 else np.nan
    return {"diff": diff, "se": se, "lo": diff - Z95 * se, "hi": diff + Z95 * se, "z": z,
            "p": norm_p(z) if np.isfinite(z) else np.nan}


def weighted_quantiles(values, weights, probs):
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    o = np.argsort(v, kind="mergesort")
    cw = np.cumsum(w[o]) / w.sum()
    return np.array([v[o][np.searchsorted(cw, p, side="left")] for p in probs])


def weighted_quantile_groups(values, weights, k=5):
    cuts = weighted_quantiles(values, weights, [i / k for i in range(1, k)])
    return np.searchsorted(cuts, np.asarray(values, float), side="right") + 1, cuts


def fractional_rank(values, weights):
    """Weighted fractional rank in (0,1), ties broken by sort order."""
    v = np.asarray(values, float)
    w = np.asarray(weights, float)
    o = np.argsort(v, kind="mergesort")
    cw = np.cumsum(w[o])
    r = np.empty_like(v)
    r[o] = (cw - 0.5 * w[o]) / w.sum()
    return r


def concentration(design, y, rank_var):
    """Concentration index of y over the distribution of rank_var, with linearised SE.

    C = 2 cov_w(y, r) / mean_w(y) (Kakwani et al.). C > 0: y concentrated among the better-off.
    """
    w = design.w
    y = np.asarray(y, float)
    r = fractional_rank(rank_var, w)
    W = w.sum()
    T2 = np.sum(w * y)
    Ry = np.sum(w * y * r) / T2          # spending-weighted mean rank
    rbar = np.sum(w * r) / W             # population mean rank (about 0.5)
    C = 2 * (Ry - rbar)                  # identical to 2 cov_w(y, r) / mean_w(y)
    # linearisation of C = 2(T1/T2 - T3/W), treating ranks as fixed
    u = 2 * w * (y * (r - Ry) / T2 - (r - rbar) / W)
    se = float(np.sqrt(design.vcov(u)[0, 0]))
    o = np.argsort(r)
    curve = pd.DataFrame({"pop_share": np.cumsum(w[o]) / W,
                          "y_share": np.cumsum((w * y)[o]) / np.sum(w * y)})
    return {"est": C, "se": se, "lo": C - Z95 * se, "hi": C + Z95 * se, "curve": curve}


# ------------------------------------------------------------------ GLMs
def _expit(x):
    return 0.5 * (1.0 + np.tanh(0.5 * x))


def fit_glm(X, y, w, family, design=None, maxit=100, tol=1e-9, names=None):
    """Weighted IRLS for 'logit' (binary) or 'gamma' (log link) models.

    Returns coefficients, design-based covariance (if design given), fitted values,
    score contributions and the bread matrix so that models can be combined.
    """
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    k = X.shape[1]
    if family == "logit":
        beta = np.zeros(k)
        p0 = np.clip(np.sum(w * y) / w.sum(), 1e-6, 1 - 1e-6)
        beta[0] = math.log(p0 / (1 - p0))
    elif family == "gamma":
        Wl = w
        beta = np.linalg.solve((X * Wl[:, None]).T @ X, (X * Wl[:, None]).T @ np.log(y))
    else:
        raise ValueError(family)
    def objective(b):
        eta_ = np.clip(X @ b, -50, 50)
        if family == "logit":                       # negative weighted log-likelihood
            return float(np.sum(w * (np.logaddexp(0, eta_) - y * eta_)))
        return float(np.sum(w * (y * np.exp(-eta_) + eta_)))   # Gamma quasi-likelihood

    converged = False
    obj = objective(beta)
    for it in range(maxit):
        eta = X @ beta
        if family == "logit":
            mu = _expit(eta)
            v = np.clip(mu * (1 - mu), 1e-12, None)
            Wt = w * v
            z = eta + (y - mu) / v
        else:
            mu = np.exp(eta)
            Wt = w
            z = eta + (y - mu) / mu
        XtW = (X * Wt[:, None]).T
        A_ = XtW @ X
        try:
            new = np.linalg.solve(A_, XtW @ z)
        except np.linalg.LinAlgError:              # near-singular: tiny ridge keeps IRLS moving
            new = np.linalg.solve(A_ + np.eye(k) * 1e-8 * np.trace(A_) / k, XtW @ z)
        # step-halving: never accept an update that worsens the objective (rare outcomes)
        for _ in range(30):
            new_obj = objective(new)
            if np.isfinite(new_obj) and new_obj <= obj + 1e-10 * abs(obj):
                break
            new = beta + 0.5 * (new - beta)
        step = np.max(np.abs(new - beta))
        beta, obj = new, objective(new)
        if step < tol:
            converged = True
            break
    eta = X @ beta
    if family == "logit":
        mu = _expit(eta)
        S = (w * (y - mu))[:, None] * X
        H = (X * (w * mu * (1 - mu))[:, None]).T @ X
        ll = np.sum(w * (y * np.log(np.clip(mu, 1e-300, None))
                         + (1 - y) * np.log(np.clip(1 - mu, 1e-300, None))))
    else:
        mu = np.exp(eta)
        S = (w * (y - mu) / mu)[:, None] * X
        H = (X * w[:, None]).T @ X
        ll = np.nan
    Hinv = np.linalg.inv(H)
    out = {"family": family, "beta": beta, "mu": mu, "eta": eta, "S": S, "Hinv": Hinv,
           "converged": converged, "iterations": it + 1, "names": names, "n": int(len(y)),
           "loglik_w": ll}
    if design is not None:
        Z = S @ Hinv                      # influence contributions
        out["Z"] = Z
        out["V"] = design.vcov(Z)
        out["se"] = np.sqrt(np.diag(out["V"]))
        del out["S"]                      # not needed once Z exists (saves memory)
    return out


def coef_table(fit, exponentiate=True):
    b, se = fit["beta"], fit["se"]
    z = b / se
    df = pd.DataFrame({"term": fit["names"], "coef": b, "se": se, "z": z,
                       "p": [norm_p(v) for v in z]})
    if exponentiate:
        df["exp_coef"] = np.exp(b)
        df["exp_lo"] = np.exp(b - Z95 * se)
        df["exp_hi"] = np.exp(b + Z95 * se)
    return df


def wald_test(fit, idx):
    """Joint Wald chi-square test that the coefficients in idx are all zero."""
    b = fit["beta"][idx]
    V = fit["V"][np.ix_(idx, idx)]
    stat = float(b @ np.linalg.solve(V, b))
    dfree = len(idx)
    # chi-square upper tail via regularised gamma (series/continued fraction)
    return stat, dfree, chi2_sf(stat, dfree)


def chi2_sf(x, k):
    """Upper-tail probability of a chi-square(k) variable (no scipy dependency)."""
    a, xx = k / 2.0, x / 2.0
    if xx <= 0:
        return 1.0
    if xx < a + 1:                      # series for the lower incomplete gamma
        term = s = 1.0 / a
        n = a
        for _ in range(10_000):
            n += 1
            term *= xx / n
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return max(0.0, 1.0 - s * math.exp(-xx + a * math.log(xx) - math.lgamma(a)))
    b = xx + 1 - a                      # continued fraction for the upper incomplete gamma
    c, d = 1e300, 1.0 / b
    h = d
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return h * math.exp(-xx + a * math.log(xx) - math.lgamma(a))


def weighted_auc(score, y, w):
    """Area under the ROC curve with survey weights (ties counted as one half)."""
    s = np.asarray(score, float)
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    df = pd.DataFrame({"s": s, "pos": w * (y == 1), "neg": w * (y == 0)})
    g = df.groupby("s", sort=True)[["pos", "neg"]].sum()
    neg_below = np.cumsum(g["neg"].to_numpy()) - g["neg"].to_numpy()
    num = np.sum(g["pos"].to_numpy() * (neg_below + 0.5 * g["neg"].to_numpy()))
    return float(num / (g["pos"].sum() * g["neg"].sum()))


def wls(X, y, w, design=None, names=None):
    """Weighted least squares with design-based sandwich covariance."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    w = np.asarray(w, float)
    XtW = (X * w[:, None]).T
    Hinv = np.linalg.inv(XtW @ X)
    beta = Hinv @ (XtW @ y)
    resid = y - X @ beta
    out = {"beta": beta, "resid": resid, "fitted": X @ beta, "names": names, "Hinv": Hinv,
           "S": (w * resid)[:, None] * X}
    if design is not None:
        out["Z"] = out["S"] @ Hinv
        out["V"] = design.vcov(out["Z"])
        out["se"] = np.sqrt(np.diag(out["V"]))
    return out
