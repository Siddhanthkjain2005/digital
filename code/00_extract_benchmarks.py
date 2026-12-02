"""Extract published HCES 2022-23 benchmark figures from NSS Report No. 591.

These official numbers are used only to VALIDATE our own processing of the
unit-level data (sample counts, MPCE, durable-goods spending, standard errors).
They are never used as analysis inputs.

Source PDF : output/sources/HCES Report 591.pdf
Tables used: Table 1.1 (p. 11), Statement 1 (p. S1), Statements 3R/3U rows 30 and 32
             (pp. S4-S15), Table C1 (p. C1).
Requires   : the `pdftotext` command (poppler). Run once; outputs go to code/reference/.

Usage: python 00_extract_benchmarks.py
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parent
PHASE2 = CODE.parent
PDF = PHASE2 / "data" / "sources" / "HCES Report 591.pdf"   # published report used for validation
REF = CODE / "reference"
REF.mkdir(exist_ok=True)

NUM = r"-?[\d,]+(?:\.\d+)?"

# Order of States/UTs used in Statement 1, Statements 3R/3U and Table C1
STATE_ORDER = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
    "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
    "Uttarakhand", "West Bengal", "Andaman & Nicobar Islands", "Chandigarh",
    "Dadra & Nagar Haveli and Daman & Diu", "Jammu & Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry",
]


def to_num(s):
    return float(s.replace(",", ""))


def canon(name):
    """Map the slightly different spellings used across tables to STATE_ORDER names."""
    n = re.sub(r"\s+", " ", name).strip().rstrip("*").strip()
    aliases = {"Andaman & N. Island": "Andaman & Nicobar Islands", "All – India": "All-India",
               "All-India": "All-India", "All – India*": "All-India"}
    return aliases.get(n, n)


def page_text():
    out = subprocess.run(["pdftotext", "-layout", str(PDF), "-"], capture_output=True,
                         text=True, check=True).stdout
    return out.splitlines()


def block(lines, start_pat, n_lines):
    for i, ln in enumerate(lines):
        if re.search(start_pat, ln):
            return lines[i:i + n_lines]
    raise RuntimeError(f"pattern not found: {start_pat}")


KNOWN = set(STATE_ORDER) | {"All-India"}


def parse_rows(chunk, n_numbers):
    """Rows of the form '<state name> n1 n2 ...'.

    Handles names wrapped over two lines (e.g. 'Dadra & Nagar Haveli and' / 'Daman & Diu'),
    whether the numbers sit on the first line, the second line or a line of their own.
    """
    rows, pending = [], ""
    for ln in chunk:
        m = re.match(rf"^\s*(.*?)\s*((?:{NUM}\s+){{{n_numbers - 1}}}{NUM})\s*$", ln)
        if m and not re.match(r"^\s*\(", ln):
            own = m.group(1).strip()
            nums = [to_num(x) for x in m.group(2).split()]
            candidates = [canon(own), canon((pending + " " + own).strip())]
            name = next((c for c in candidates if c in KNOWN), canon(own) or canon(pending))
            rows.append([name, *nums])
            pending = ""
        else:
            frag = ln.strip()
            if not frag:
                continue
            if rows and rows[-1][0] not in KNOWN and canon(rows[-1][0] + " " + frag) in KNOWN:
                rows[-1][0] = canon(rows[-1][0] + " " + frag)
            else:
                pending = frag
    return rows


def main():
    if not PDF.exists():
        sys.exit(f"Report PDF not found: {PDF}")
    L = page_text()

    # ---- Table 1.1: FSUs and sample households by State/UT and sector (p. 11)
    t11 = parse_rows(block(L, r"Table 1\.1: Number of FSUs and number of households", 50), 5)
    t11 = [r for r in t11 if r[0] in STATE_ORDER or r[0].startswith("All")]
    with open(REF / "published_table1_1_sample.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["state_name", "fsu_rural", "fsu_urban", "hh_rural", "hh_urban", "hh_total"])
        w.writerows(t11)

    # ---- Statement 1: average MPCE by State/UT and sector (p. S1)
    s1 = parse_rows(block(L, r"Statement 1: Average monthly per capita consumption expenditure", 48), 4)
    s1 = [r for r in s1 if r[0] in STATE_ORDER or r[0] == "All-India"]
    with open(REF / "published_statement1_mpce.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["state_name", "mpce_rural", "mpce_urban", "mpce_imp_rural", "mpce_imp_urban"])
        w.writerows(s1)

    # ---- Table C1: RSE and 95% CI of average MPCE (p. C1)
    c1 = parse_rows(block(L, r"Table C1: Relative Standard Errors", 52), 6)
    c1 = [r for r in c1 if r[0] in STATE_ORDER or r[0] == "All-India"]
    with open(REF / "published_tableC1_rse_ci.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["state_name", "rse_rural_pct", "rse_urban_pct", "ci_rural_lo", "ci_rural_hi",
                    "ci_urban_lo", "ci_urban_hi"])
        w.writerows(c1)

    # ---- Statements 3R/3U: rows 30 (durable goods) and 32 (total) for every State/UT
    out = {}
    for sector, tag in (("rural", "3R"), ("urban", "3U")):
        for row_no, key in (("30.", "durable"), ("32.", "total")):
            vals = []
            for i, ln in enumerate(L):
                if re.match(rf"^\s*Statement {tag}: Break-up of monthly per capita consumption", ln):
                    for ln2 in L[i:i + 60]:
                        m = re.match(rf"^\s*{re.escape(row_no)}\s+(.*?)\s+((?:{NUM}\s+)*{NUM})\s*$",
                                     ln2)
                        if m:
                            vals += [to_num(x) for x in m.group(2).split()]
                            break
            out[(sector, key)] = vals
    names = STATE_ORDER + ["All-India"]
    rows = []
    for j, nm in enumerate(names):
        rows.append([nm] + [out[(s, k)][j] if j < len(out[(s, k)]) else None
                            for s in ("rural", "urban") for k in ("durable", "total")])
    with open(REF / "published_statement3_durable.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["state_name", "durable_rural", "total_rural", "durable_urban", "total_urban"])
        w.writerows(rows)

    # ---- self-checks: Statement 3 totals must reproduce Statement 1 MPCE
    s1map = {r[0]: r for r in s1}
    bad = []
    for r in rows:
        if r[0] in s1map:
            for k, (tot, pub) in enumerate(((r[2], s1map[r[0]][1]), (r[4], s1map[r[0]][2]))):
                if tot is None or abs(tot - pub) > 1.0:
                    bad.append((r[0], k, tot, pub))
    summary = {
        "n_rows": {"table1_1": len(t11), "statement1": len(s1), "tableC1": len(c1),
                   "statement3": len(rows)},
        "statement3_vs_statement1_mismatches": bad,
        "all_india": {
            "households_surveyed": {"rural": 155014, "urban": 106732, "total": 261746},
            "fsus_surveyed": {"rural": 8723, "urban": 6115},
            "mpce": {"rural": next(r[2] for r in rows if r[0] == "All-India"),
                     "urban": next(r[4] for r in rows if r[0] == "All-India")},
            "durable_goods_pc_30d": {"rural": next(r[1] for r in rows if r[0] == "All-India"),
                                     "urban": next(r[3] for r in rows if r[0] == "All-India")},
            "rse_mpce_pct": {"rural": next(r[1] for r in c1 if r[0] == "All-India"),
                             "urban": next(r[2] for r in c1 if r[0] == "All-India")},
        },
        "source": "NSS Report No. 591, HCES 2022-23 (MoSPI, 2024): Table 1.1, Statement 1, "
                  "Statements 3R/3U, Table C1",
    }
    (REF / "published_allindia.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    if bad or len(s1) != 37 or len(c1) != 37 or len(t11) != 37:
        sys.exit("WARNING: extraction incomplete - inspect reference CSVs before use")


if __name__ == "__main__":
    main()
