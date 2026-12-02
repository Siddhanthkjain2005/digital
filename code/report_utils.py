"""Small helpers for writing tables and logs (no extra dependencies)."""
import numpy as np
import pandas as pd


def md_table(df, digits=3):
    """Render a DataFrame as a Markdown table without needing the 'tabulate' package."""
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            if not np.isfinite(v):
                return ""
            return f"{v:,.{digits}f}"
        if isinstance(v, (int, np.integer)):
            return f"{v:,}"
        return "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(fmt(v) for v in r.to_list()) + " |")
    return "\n".join(out)


def est_cols(prefix, e, scale=1.0):
    """Flatten an estimate dict into prefix_est / prefix_lo / prefix_hi / prefix_se."""
    return {f"{prefix}": e["est"] * scale, f"{prefix}_lo": e["lo"] * scale,
            f"{prefix}_hi": e["hi"] * scale, f"{prefix}_se": e["se"] * scale}
