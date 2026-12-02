"""Step 1 - inventory of the downloaded HCES 2022-23 files (raw data are never modified).

Records file names, sizes and SHA-256 checksums (evidence of data collection), checks the
record counts against the official data dictionary, and lists the codes used by key
variables so that every mapping in config.py can be confirmed before processing.

Output: outputs/logs/inventory.md, outputs/logs/raw_checksums.sha256
"""
import hashlib
import sys
from datetime import datetime

import numpy as np
import pandas as pd

import config as C
from hces_io import iter_level, level_metadata, level_of, list_data_files

NEEDED = [1, 2, 3, 11, 13, 14, 15]
PEEK = {  # variables whose code lists we want to see
    1: ["sector", "state", "b1q1pt13", "questionaire_no", "level"],
    2: [C.L02[k] for k in ("relation", "gender", "edu_level", "internet", "status", "fdq_member")],
    3: [C.L03[k] for k in ("hh_type", "social_group", "religion", "dwelling")],
    11: list(C.L11.values()),
    13: [C.L13["item"], C.L13["hire"], "questionaire_no"],
    14: [C.L14["section"], C.L14["item"], "questionaire_no"],
    15: [C.L15["section"], "questionaire_no"],
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    files = list_data_files(C.RAW)
    if not files:
        sys.exit(f"No data files found in {C.RAW}. Download the HCES 2022-23 levels first.")
    lines = [f"# Inventory of raw HCES 2022-23 files", "",
             f"Run: {datetime.now():%Y-%m-%d %H:%M}  |  folder: data/raw", "",
             "| file | inside zip | level | size (MB) | SHA-256 |", "|---|---|---|---|---|"]
    seen = set()
    sums = []
    for p, member in files:
        if p in seen:
            continue
        seen.add(p)
        digest = sha256(p)
        sums.append(f"{digest}  {p.relative_to(C.RAW)}")
        for pp, m in files:
            if pp == p:
                lines.append(f"| {p.name} | {m or ''} | {level_of(m or p.name) or ''} | "
                             f"{p.stat().st_size / 1e6:.1f} | `{digest[:16]}…` |")
    (C.LOGS / "raw_checksums.sha256").write_text("\n".join(sums) + "\n")

    for lev in NEEDED:
        lines += ["", f"## LEVEL {lev:02d}"]
        try:
            meta = level_metadata(C.RAW, lev, C.INTERIM)
        except FileNotFoundError as e:
            lines.append(f"**MISSING** - {e}")
            continue
        exp = C.EXPECTED_ROWS.get(lev)
        nc = meta["ncases"]
        if nc is None:
            status, nc_txt = "count not in header", "unknown"
        else:
            nc_txt = f"{nc:,}"
            status = "matches dictionary" if nc == exp else f"**differs from dictionary ({exp:,})**"
        lines.append(f"File `{meta['file']}` | format {meta['format']} | records {nc_txt} ({status})")
        v = meta["variables"]
        lines.append("")
        lines.append("Variables: " + ", ".join(f"`{n}`" for n in v["name"]))
        cols = [c for c in PEEK[lev] if c in set(v["name"])]
        missing = [c for c in PEEK[lev] if c not in set(v["name"])]
        if missing:
            lines.append(f"\n**Variables expected by config.py but not found:** {missing}")
        first = next(iter_level(C.RAW, lev, cols, C.INTERIM, chunksize=300_000)) if cols else None
        for c in cols:
            s = first[c]
            vc = s.value_counts(dropna=False).sort_index()
            shown = ", ".join(f"{k}: {n:,}" for k, n in list(vc.items())[:40])
            more = " …" if len(vc) > 40 else ""
            lab = meta["value_labels"].get(c, {})
            labtxt = ("; labels: " + ", ".join(f"{k:g}={t}" if isinstance(k, float) else f"{k}={t}"
                                                 for k, t in list(lab.items())[:15])) if lab else ""
            lines.append(f"- `{c}` (dtype {s.dtype}, first {len(s):,} records): {shown}{more}{labtxt}")
    out = C.LOGS / "inventory.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nWritten {out}")


if __name__ == "__main__":
    main()
