"""Step 6 - figures for the paper and the presentation (from the result tables only).

Every figure is drawn from a CSV in outputs/tables, so each plotted value is traceable to
the analysis code. Palette: validated categorical slots (blue, orange, aqua; colour-vision
safe for all pairs); series also differ by marker shape so figures survive grey-scale print.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

import config as C  # noqa: E402

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
REF_GRAY = "#a8a69f"
SECTOR_STYLE = {"Rural": (BLUE, "o"), "Urban": (ORANGE, "s")}
CAT_STYLE = {"mobile": (BLUE, "o", "Mobile handsets"), "computer": (ORANGE, "s", "PC/laptop/tablet"),
             "audio": (AQUA, "D", "Audio devices")}
QSHORT = ["Q1\npoorest", "Q2", "Q3", "Q4", "Q5\nrichest"]
SINGLE, DOUBLE = 3.5, 7.16

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False, "legend.fontsize": 7.5, "savefig.dpi": 300, "figure.dpi": 150,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2,
    "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round"})

rupees = FuncFormatter(lambda v, _: f"{v:,.0f}")
plain = FuncFormatter(lambda v, _: f"{v:g}")
kfmt = FuncFormatter(lambda v, _: f"{v / 1000:g}K" if v >= 1000 else f"{v:,.0f}")
PRETTY = {"ln adjusted MPCE": "Adjusted MPCE (log)", "ln household size": "Household size (log)"}


def log_ticks(ax, axis, lo, hi, candidates, fmt):
    ticks = [v for v in candidates if lo <= v <= hi]
    a = ax.xaxis if axis == "x" else ax.yaxis
    a.set_major_locator(FixedLocator(ticks))
    a.set_minor_locator(NullLocator())
    a.set_major_formatter(fmt)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name):
    fig.savefig(C.FIGURES / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("  figure", name)


def tab(name):
    return pd.read_csv(C.TABLES / name)


def sector_lines(ax, T3, col, scale=1.0):
    """Rural and urban lines over quintiles; returns the end points for end_labels()."""
    x = np.arange(5)
    ends = []
    for sec, (color, mk) in SECTOR_STYLE.items():
        r = T3[T3["group"].str.startswith(sec + " Q")].sort_values("group")
        y, lo, hi = r[col].to_numpy() * scale, r[f"{col}_lo"].to_numpy() * scale, r[f"{col}_hi"].to_numpy() * scale
        ax.fill_between(x, lo, hi, color=color, alpha=0.12, linewidth=0)
        ax.plot(x, y, color=color, marker=mk, markersize=5, markeredgecolor="white",
                markeredgewidth=1.2, label=sec, zorder=3)
        ends.append((x[-1], y[-1]))
    ax.set_xticks(x, QSHORT)
    ax.set_xlim(-0.3, 4.75)
    grid(ax)
    return ends


def end_labels(fig, ax, ends, size=7, min_gap_pt=8.5):
    """Value labels at line ends, pushed apart vertically when they would overlap.
    Call after the axis limits are final."""
    fig.canvas.draw()
    to_pt = 72 / fig.dpi
    yd = [ax.transData.transform((x, y))[1] * to_pt for x, y in ends]
    order = np.argsort(yd)
    shift = np.zeros(len(ends))
    for a, b in zip(order[:-1], order[1:]):          # lower label a, upper label b
        gap = (yd[b] + shift[b]) - (yd[a] + shift[a])
        if gap < min_gap_pt:
            shift[a] -= (min_gap_pt - gap) / 2
            shift[b] += (min_gap_pt - gap) / 2
    for (x, y), s in zip(ends, shift):
        ax.annotate(f"{y:,.0f}" if y >= 100 else f"{y:.1f}", (x, y), xytext=(6, s),
                    textcoords="offset points", va="center", color=INK, fontsize=size)


# Two-letter State/UT abbreviations used to label the typology chart (vehicle-registration style)
STATE_CODES = {
    "Andaman & Nicobar Islands": "AN", "Andhra Pradesh": "AP", "Arunachal Pradesh": "AR", "Assam": "AS",
    "Bihar": "BR", "Chandigarh": "CH", "Chhattisgarh": "CG", "Dadra & Nagar Haveli and Daman & Diu": "DD",
    "Delhi": "DL", "Goa": "GA", "Gujarat": "GJ", "Haryana": "HR", "Himachal Pradesh": "HP",
    "Jammu & Kashmir": "JK", "Jharkhand": "JH", "Karnataka": "KA", "Kerala": "KL", "Ladakh": "LA",
    "Lakshadweep": "LD", "Madhya Pradesh": "MP", "Maharashtra": "MH", "Manipur": "MN", "Meghalaya": "ML",
    "Mizoram": "MZ", "Nagaland": "NL", "Odisha": "OD", "Puducherry": "PY", "Punjab": "PB", "Rajasthan": "RJ",
    "Sikkim": "SK", "Tamil Nadu": "TN", "Telangana": "TG", "Tripura": "TR", "Uttar Pradesh": "UP",
    "Uttarakhand": "UK", "West Bengal": "WB"}


def place_codes(fig, ax, xs, ys, areas_pt2, codes, size=6.5, avoid=()):
    """Label bubbles with short codes placed just outside the bubble edge.

    Labels are placed largest bubble first. For each, candidate positions in eight directions at
    increasing distance are scored, and the best one is kept among those that stay inside the
    axes, overlap no earlier label (or any artist in `avoid`) and do not cover another bubble.
    A label without a leader line must sit clearly nearer to its own bubble than to any other,
    so it cannot be misread; more distant positions get a thin leader line and a score penalty.
    `codes` may contain None for bubbles left unlabelled (they remain obstacles)."""
    fig.canvas.draw()
    rnd = fig.canvas.get_renderer()
    px_per_pt = fig.dpi / 72
    centres = ax.transData.transform(np.column_stack([xs, ys]))
    rad_pt = np.sqrt(np.asarray(areas_pt2, float) / np.pi)
    rad_px = rad_pt * px_per_pt
    axbb = ax.get_window_extent(renderer=rnd)
    dirs = [(1, 0, 0.0), (-1, 0, 0.2), (0, 1, 0.6), (0, -1, 0.6),
            (0.72, 0.72, 1.0), (-0.72, 0.72, 1.0), (0.72, -0.72, 1.0), (-0.72, -0.72, 1.0)]
    taken = [a.get_window_extent(renderer=rnd).expanded(1.05, 1.2) for a in avoid]

    def box_gap(j, bb):                                # bubble j's edge to the nearest point of a box, px
        cx, cy = centres[j]
        nx, ny = min(max(cx, bb.x0), bb.x1), min(max(cy, bb.y0), bb.y1)
        return np.hypot(nx - cx, ny - cy) - rad_px[j]

    def centre_gap(j, bb):                             # bubble j's edge to the box centre, px
        return np.hypot((bb.x0 + bb.x1) / 2 - centres[j][0], (bb.y0 + bb.y1) / 2 - centres[j][1]) - rad_px[j]

    def make(i, dx, dy, d, leader):
        ha = "left" if dx > 0.1 else ("right" if dx < -0.1 else "center")
        va = "bottom" if dy > 0.1 else ("top" if dy < -0.1 else "center")
        extra = {}
        if leader:
            extra["arrowprops"] = dict(arrowstyle="-", lw=0.45, color=INK2, shrinkA=0.5, shrinkB=float(rad_pt[i]))
        return ax.annotate(codes[i], (xs[i], ys[i]), xytext=(dx * d, dy * d), textcoords="offset points",
                           ha=ha, va=va, fontsize=size, color=INK, **extra)

    for i in np.argsort(-rad_pt):
        if not codes[i]:
            continue
        best = None
        for ring, gap in enumerate((1.2, 3.0, 7.0, 11.0, 16.0)):
            leader = ring >= 2
            for dx, dy, pen in dirs:
                t = make(i, dx, dy, rad_pt[i] + gap, leader)
                t.update_positions(rnd)
                bb = matplotlib.text.Text.get_window_extent(t, renderer=rnd)
                t.remove()
                if not (axbb.contains(bb.x0, bb.y0) and axbb.contains(bb.x1, bb.y1)):
                    continue
                if any(bb.overlaps(o) for o in taken):
                    continue
                others = [j for j in range(len(centres)) if j != i]
                if any(box_gap(j, bb) < -0.15 * rad_px[j] - 0.5 for j in others):
                    continue                           # would cover another bubble
                own_c = centre_gap(i, bb)
                margin = min(centre_gap(j, bb) for j in others) - own_c
                crossings = 0
                if leader:
                    # a leader label must not sit against another bubble, and its line should not
                    # pass through other labels (forbidden) or other bubbles (penalised)
                    if min(box_gap(j, bb) for j in others) < 2.5 * px_per_pt or margin < -4 * px_per_pt:
                        continue
                    p0 = np.array([(bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2])
                    p1 = centres[i]
                    pts = p0 + np.linspace(0.15, 1, 24)[:, None] * (p1 - p0)
                    if any(o.contains(px_, py_) for o in taken for px_, py_ in pts):
                        continue
                    seg = p1 - p0
                    for j in others:
                        u = np.clip(np.dot(centres[j] - p0, seg) / max(np.dot(seg, seg), 1e-9), 0, 1)
                        if np.hypot(*(p0 + u * seg - centres[j])) < 0.9 * rad_px[j]:
                            crossings += 1
                elif margin < 1.5 * px_per_pt:
                    continue                           # could be read as another bubble's label
                score = gap + pen + (4.0 if leader else 0.0) + 3.0 * crossings - 0.05 * min(margin, 20.0)
                if best is None or score < best[0]:
                    best = (score, dx, dy, rad_pt[i] + gap, leader, bb)
            if best is not None and not best[4]:
                break                                  # a leader-free position was found
        if best is None:                               # last resort: on its own bubble, clear of other labels
            r = rad_pt[i]
            for ox, oy in ((0, 0), (-0.5 * r, 0), (0.5 * r, 0), (0, 0.5 * r), (0, -0.5 * r),
                           (-0.9 * r, 0), (0.9 * r, 0), (0, 0.9 * r), (0, -0.9 * r)):
                t = ax.annotate(codes[i], (xs[i], ys[i]), xytext=(ox, oy), textcoords="offset points",
                                ha="center", va="center", fontsize=size, color=INK)
                t.update_positions(rnd)
                bb = matplotlib.text.Text.get_window_extent(t, renderer=rnd)
                if not any(bb.overlaps(o) for o in taken):
                    break
                t.remove()
            else:
                t = ax.annotate(codes[i], (xs[i], ys[i]), ha="center", va="center", fontsize=size, color=INK)
                bb = matplotlib.text.Text.get_window_extent(t, renderer=rnd)
            taken.append(bb.expanded(1.05, 1.1))
            continue
        _, dx, dy, d, leader, bb = best
        make(i, dx, dy, d, leader)
        taken.append(bb.expanded(1.08, 1.15))


def main():
    T3 = tab("T03_groups.csv")

    # Fig 1 - participation by quintile and sector
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    ends = sector_lines(ax, T3, "participation_pct")
    ax.set_ylabel("Households buying a device (%)")
    ax.set_xlabel("Adjusted MPCE quintile (national)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left")
    ax.set_title("Purchase participation, last 365 days")
    end_labels(fig, ax, ends)
    save(fig, "fig1_participation_by_quintile")

    # Fig 2 - mean spending among buyers
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    ends = sector_lines(ax, T3, "mean_A_buyers")
    ax.yaxis.set_major_formatter(rupees)
    ax.set_ylabel("Rs per buying household per year")
    ax.set_xlabel("Adjusted MPCE quintile (national)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left")
    ax.set_title("Acquisition spending among buyers")
    end_labels(fig, ax, ends)
    save(fig, "fig2_spending_among_buyers")

    # Fig 3 - composition of device spending (new / second-hand / repair), 100% bars
    seg = T3[T3["group"].str.match(r"^(Rural|Urban) Q")].copy()
    order = [f"{s} {q}" for s in ("Rural", "Urban") for q in C.QUINTILE_LABELS]
    seg = seg.set_index("group").loc[order]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.9))
    ypos = np.arange(len(order))[::-1] + np.array([0.6 if o.startswith("Rural") else 0 for o in order])
    left = np.zeros(len(order))
    for col, color, lab in (("share_new_pct", BLUE, "First-hand"), ("share_second_pct", ORANGE, "Second-hand"),
                            ("share_repair_pct", AQUA, "Repair & maintenance")):
        v = seg[col].to_numpy()
        ax.barh(ypos, v, left=left, height=0.62, color=color, edgecolor="white", linewidth=1.0, label=lab)
        left += v
    ax.set_yticks(ypos, [o.replace(" (poorest)", "").replace(" (richest)", "") for o in order])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of device spending (%)")
    grid(ax, "x")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=3, handlelength=1.0, columnspacing=1)
    ax.set_title("What households spend on: new, used, repair")
    save(fig, "fig3_spending_composition")

    # Fig 4 - category participation by quintile (small multiples, one axis each)
    T4 = tab("T04_categories.csv")
    fig, axes = plt.subplots(1, 3, figsize=(DOUBLE, 2.2))
    for ax, (cat, (color, mk, lab)) in zip(axes, CAT_STYLE.items()):
        r = T4[(T4["category"] == cat) & T4["group"].isin(C.QUINTILE_LABELS)].set_index("group").loc[C.QUINTILE_LABELS]
        x = np.arange(5)
        ax.errorbar(x, r["participation_pct"], yerr=[r["participation_pct"] - r["participation_pct_lo"],
                                                    r["participation_pct_hi"] - r["participation_pct"]],
                    color=color, marker=mk, markersize=5, markeredgecolor="white", capsize=0, elinewidth=1)
        ax.set_xticks(x, QSHORT)
        ax.set_ylim(bottom=0)
        ax.set_title(lab)
        grid(ax)
    axes[0].set_ylabel("Households buying (%)")
    fig.subplots_adjust(wspace=0.3)
    fig.supxlabel("Adjusted MPCE quintile (national)", fontsize=8, color=INK2, y=-0.11)
    save(fig, "fig4_category_participation")

    # Fig 5 - State/UT participation, ranked, with 95% CI
    T5 = tab("T05_states.csv").sort_values("participation_pct")
    nat = T3.iloc[0]
    fig, ax = plt.subplots(figsize=(SINGLE, 6.2))
    y = np.arange(len(T5))
    ax.hlines(y, T5["participation_pct_lo"], T5["participation_pct_hi"], color=BLUE, alpha=0.35, linewidth=2)
    ax.plot(T5["participation_pct"], y, "o", color=BLUE, markersize=4.5, markeredgecolor="white", markeredgewidth=1)
    ax.axvline(nat["participation_pct"], color=INK2, linewidth=0.8)
    ax.annotate(f"India {nat['participation_pct']:.1f}%", (nat["participation_pct"], len(T5) - 0.3),
                xytext=(3, 0), textcoords="offset points", fontsize=7, color=INK2)
    ax.set_yticks(y, T5["group"])
    ax.set_ylim(-0.8, len(T5) - 0.2)
    ax.set_xlabel("Households buying a device (%), 95% CI")
    grid(ax, "x")
    ax.set_title("Purchase participation by State/UT")
    save(fig, "fig5_states_participation")

    # Fig 6 - State/UT market typology (reach vs value)
    # Labelled: every State/UT with at least one million households, plus the two highest values of
    # reach and of value (isolated points). The code key is saved for the figure caption.
    T5 = tab("T05_states.csv").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(SINGLE, 3.1))
    ax.axvline(nat["participation_pct"], color=AXIS, linewidth=0.8)
    ax.axhline(nat["mean_A_buyers"], color=AXIS, linewidth=0.8)
    area = np.clip(T5["est_households_mn"], 0.3, None).to_numpy() * 5
    ax.scatter(T5["participation_pct"], T5["mean_A_buyers"], s=area, color=BLUE, alpha=0.55,
               edgecolor="white", linewidth=0.8, zorder=2)
    ax.set_xlim(T5["participation_pct"].min() - 4, T5["participation_pct"].max() + 4)
    ax.set_ylim(min(1000, T5["mean_A_buyers"].min() * 0.8), T5["mean_A_buyers"].max() * 1.08)
    show = set(T5.loc[T5["est_households_mn"] >= 1, "group"]) | set(T5.nlargest(2, "participation_pct")["group"]) \
        | set(T5.nlargest(2, "mean_A_buyers")["group"])
    codes = [STATE_CODES.get(g, g[:2].upper()) if g in show else None for g in T5["group"]]
    corners = [ax.text(tx, ty, txt, transform=ax.transAxes, ha=ha, va=va, fontsize=6.3, color=MUTED,
                       style="italic")
               for (tx, ty, ha, va, txt) in ((0.02, 0.98, "left", "top", "Lower reach, high value"),
                                             (0.98, 0.98, "right", "top", "High reach, high value"),
                                             (0.02, 0.02, "left", "bottom", "Lower reach, lower value"),
                                             (0.98, 0.02, "right", "bottom", "High reach, lower value"))]
    place_codes(fig, ax, T5["participation_pct"].to_numpy(), T5["mean_A_buyers"].to_numpy(), area, codes,
                avoid=corners)
    key = pd.DataFrame({"code": [c for c in codes if c], "state": [g for g, c in zip(T5["group"], codes) if c]})
    key.sort_values("code").to_csv(C.TABLES / "fig_data_state_codes.csv", index=False)
    ax.yaxis.set_major_formatter(rupees)
    ax.set_xlabel("Reach: households buying a device (%)")
    ax.set_ylabel("Value: Rs per buying household")
    grid(ax, "both")
    ax.set_title("State/UT market typology (bubble = households)")
    save(fig, "fig6_state_typology")

    # Fig 7 - concentration curves
    cv = tab("fig_data_concentration.csv")
    ci = tab("T13_concentration.csv").set_index("outcome")["concentration_index"]
    fig, ax = plt.subplots(figsize=(SINGLE, 3.0))
    ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, label="Equality")
    styles = [("Adjusted MPCE x size (total consumption)", REF_GRAY, "-", "Total consumption"),
              ("Mobile", BLUE, "-", "Mobile handsets"), ("Device acquisition A (all)", AQUA, "-", "All devices"),
              ("Computer", ORANGE, "-", "PC/laptop/tablet")]
    for key, color, ls, lab in styles:
        r = cv[cv["outcome"] == key]
        if len(r):
            ax.plot(r["pop_share"], r["y_share"], color=color, linestyle=ls, linewidth=1.8,
                    label=f"{lab} (C = {ci.get(key, np.nan):.2f})")
    ax.set_xlabel("Cumulative share of households, poorest to richest")
    ax.set_ylabel("Cumulative share of spending")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    grid(ax, "both")
    ax.legend(loc="upper left", fontsize=6.8)
    ax.set_title("Concentration of device spending")
    save(fig, "fig7_concentration_curves")

    # Fig 8 - two-part model predictions over adjusted MPCE (Engel curves)
    E = tab("T09c_engel_curve.csv")
    fig, axes = plt.subplots(1, 3, figsize=(DOUBLE, 2.3))
    for ax, (q, lab) in zip(axes, (("participation_pct", "P(buy) (%)"), ("mean_A_buyers", "Rs per buyer"),
                                   ("expected_A", "Expected Rs per household"))):
        for sec, (color, mk) in SECTOR_STYLE.items():
            r = E[(E["quantity"] == q) & (E["sector"] == sec)]
            ax.fill_between(r["mpce_adj"], r["lo"], r["hi"], color=color, alpha=0.12, linewidth=0)
            ax.plot(r["mpce_adj"], r["est"], color=color, label=sec)
        ax.set_xscale("log")
        log_ticks(ax, "x", E["mpce_adj"].min(), E["mpce_adj"].max(),
                  (500, 1000, 2000, 4000, 8000, 16000, 32000), kfmt)
        ax.set_title(lab)
        ax.set_ylim(bottom=0)
        if q != "participation_pct":
            ax.yaxis.set_major_formatter(rupees)
        grid(ax, "both")
    axes[0].legend(loc="upper left")
    fig.subplots_adjust(wspace=0.38)
    fig.supxlabel("Adjusted MPCE (Rs per person per month, log scale; K = thousand)", fontsize=8, color=INK2, y=-0.06)
    save(fig, "fig8_two_part_predictions")

    # Single-column (stacked) versions of Figs 4 and 8 for the two-column paper
    fig, axes = plt.subplots(3, 1, figsize=(SINGLE, 5.4), sharex=True)
    for ax, (cat, (color, mk, lab)) in zip(axes, CAT_STYLE.items()):
        r = T4[(T4["category"] == cat) & T4["group"].isin(C.QUINTILE_LABELS)].set_index("group").loc[C.QUINTILE_LABELS]
        x = np.arange(5)
        ax.errorbar(x, r["participation_pct"], yerr=[r["participation_pct"] - r["participation_pct_lo"],
                                                    r["participation_pct_hi"] - r["participation_pct"]],
                    color=color, marker=mk, markersize=5, markeredgecolor="white", capsize=0, elinewidth=1)
        ax.set_ylim(bottom=0)
        ax.set_title(lab, fontsize=8.5)
        ax.set_ylabel("% buying")
        grid(ax)
    axes[-1].set_xticks(np.arange(5), QSHORT)
    axes[-1].set_xlabel("Adjusted MPCE quintile (national)")
    fig.subplots_adjust(hspace=0.45)
    save(fig, "fig4_category_participation_column")

    fig, axes = plt.subplots(3, 1, figsize=(SINGLE, 5.6), sharex=True)
    for ax, (q, lab) in zip(axes, (("participation_pct", "Probability of buying (%)"),
                                   ("mean_A_buyers", "Spending per buying household (Rs)"),
                                   ("expected_A", "Expected spending per household (Rs)"))):
        for sec, (color, mk) in SECTOR_STYLE.items():
            r = E[(E["quantity"] == q) & (E["sector"] == sec)]
            ax.fill_between(r["mpce_adj"], r["lo"], r["hi"], color=color, alpha=0.12, linewidth=0)
            ax.plot(r["mpce_adj"], r["est"], color=color, label=sec)
        ax.set_xscale("log")
        log_ticks(ax, "x", E["mpce_adj"].min(), E["mpce_adj"].max(),
                  (500, 1000, 2000, 4000, 8000, 16000, 32000), kfmt)
        ax.set_title(lab, fontsize=8.5)
        ax.set_ylim(bottom=0)
        if q != "participation_pct":
            ax.yaxis.set_major_formatter(rupees)
        grid(ax, "both")
    axes[0].legend(loc="upper left")
    axes[-1].set_xlabel("Adjusted MPCE (Rs/person/month, log scale)")
    fig.subplots_adjust(hspace=0.45)
    save(fig, "fig8_two_part_predictions_column")

    # Fig 9 - calibration of the participation model
    cal = tab("T10b_calibration.csv")
    fig, ax = plt.subplots(figsize=(SINGLE, 2.6))
    m = max(cal["observed_pct"].max(), cal["predicted_pct"].max()) * 1.08
    ax.plot([0, m], [0, m], color=AXIS, linewidth=1)
    ax.plot(cal["predicted_pct"], cal["observed_pct"], "o-", color=BLUE, markersize=5,
            markeredgecolor="white", markeredgewidth=1.2)
    ax.set_xlabel("Mean predicted participation (%) by decile")
    ax.set_ylabel("Observed participation (%)")
    ax.set_xlim(0, m)
    ax.set_ylim(0, m)
    grid(ax, "both")
    ax.set_title("Calibration of the purchase model")
    save(fig, "fig9_calibration")

    # Fig 10 - odds ratios and spending ratios for household characteristics
    L = tab("T07_logit.csv")
    G = tab("T08_gamma.csv")
    L, G = L[L["model"] == "Core"], G[G["model"] == "Core"]
    terms = [t for t in L["term"] if not t.startswith("State: ") and t not in ("Intercept",)]
    fig, axes = plt.subplots(1, 2, figsize=(DOUBLE, 0.24 * len(terms) + 0.9), sharey=True)
    for ax, (D, lab, color) in zip(axes, ((L, "Odds ratio: buying (part 1)", BLUE),
                                          (G, "Spending ratio among buyers (part 2)", ORANGE))):
        D = D.set_index("term").reindex(terms)
        y = np.arange(len(terms))[::-1]
        ax.axvline(1, color=AXIS, linewidth=0.8)
        ax.hlines(y, D["exp_lo"], D["exp_hi"], color=color, alpha=0.45, linewidth=2)
        ax.plot(D["exp_coef"], y, "o", color=color, markersize=4.5, markeredgecolor="white")
        ax.set_xscale("log")
        log_ticks(ax, "x", np.nanmin(D["exp_lo"]), np.nanmax(D["exp_hi"]),
                  (0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8), plain)
        ax.set_title(lab)
        grid(ax, "x")
    pretty = [PRETTY.get(t, t).replace("head_age_grp: ", "Head age ").replace("head_edu_grp: ", "Head education: ")
              .replace("hh_type_grp: ", "Household type: ").replace("social_grp: ", "Social group: ")
              for t in terms]
    axes[0].set_yticks(np.arange(len(terms))[::-1], pretty)
    fig.supxlabel("Ratio (log scale), 95% CI; State/UT effects included but not shown", fontsize=7.5, color=INK2, y=-0.02)
    save(fig, "fig10_odds_and_spending_ratios")


if __name__ == "__main__":
    main()
