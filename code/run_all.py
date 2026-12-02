"""Run the whole Phase II pipeline in order and record a run log.

    python run_all.py            # inventory -> build -> validate -> descriptives -> models -> figures -> dashboard
    python run_all.py --from 4   # restart from a later step (uses existing processed data)
"""
import importlib
import platform
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

import config as C

STEPS = [("01_inventory", "Inventory and checksums of raw files"),
         ("02_build_dataset", "Build cleaned household dataset"),
         ("03_validate", "Validate against published estimates"),
         ("04_descriptive", "Survey-weighted descriptive analysis"),
         ("05_models", "Two-part models, diagnostics, sensitivity"),
         ("06_figures", "Figures"),
         ("07_dashboard", "Interactive dashboard (EDA tables + page)")]


def main():
    start = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 1
    lines = [f"Run started {datetime.now():%Y-%m-%d %H:%M:%S}",
             f"Python {platform.python_version()} | numpy {np.__version__} | pandas {pd.__version__}"
             f" | {platform.platform()}"]
    for i, (mod, desc) in enumerate(STEPS, start=1):
        if i < start:
            continue
        t = time.time()
        print(f"\n=== Step {i}: {desc} ===", flush=True)
        importlib.import_module(mod).main()
        lines.append(f"Step {i} {mod}: {desc} - {time.time() - t:.1f} s")
    lines.append(f"Run finished {datetime.now():%Y-%m-%d %H:%M:%S}")
    with open(C.LOGS / "run_log.txt", "a") as f:
        f.write("\n".join(lines) + "\n\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
