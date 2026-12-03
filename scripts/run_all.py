"""End-to-end GlucoReadmit audit: preprocess -> models -> fairness -> proxies -> explain ->
privacy -> robustness -> mitigation -> obermeyer -> extra_audit -> capacity_audit ->
paired_audit -> group_vs_rest -> model_card.

    python -X utf8 scripts/run_all.py                       # full run, writes results/
    python -X utf8 scripts/run_all.py --sample-frac 0.05 --results-dir <tmp>   # smoke run
"""
from __future__ import annotations

import argparse
import importlib
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

STAGES = ["preprocess", "models", "fairness", "proxies", "explain", "privacy", "robustness",
          "mitigation", "obermeyer", "extra_audit", "capacity_audit", "paired_audit", "group_vs_rest",
          "model_card"]
OPTIONAL = {"obermeyer"}  # external, unlicensed data: failure to fetch must not abort the audit


def sample_by_patient(df: pd.DataFrame, frac: float, seed: int = 42) -> pd.DataFrame:
    """Keep whole patients (all their encounters) so the grouped split stays valid."""
    if frac >= 1.0:
        return df
    pats = df["patient_nbr"].drop_duplicates().sample(frac=frac, random_state=seed)
    return df[df["patient_nbr"].isin(pats)]


def version_info() -> dict:
    import fairlearn
    import numpy
    import shap
    import sklearn

    return {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "fairlearn": fairlearn.__version__,
        "shap": shap.__version__,
        "pandas": pd.__version__,
        "numpy": numpy.__version__,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample-frac", type=float, default=1.0, help="fraction of patients (smoke test)")
    ap.add_argument("--results-dir", default=None, help="override results dir (default: results/)")
    args = ap.parse_args(argv)
    if not 0 < args.sample_frac <= 1:
        ap.error("--sample-frac must be in (0, 1]")

    # Overrides must be in the environment before readmit_audit.config is imported.
    if args.results_dir:
        os.environ["READMIT_RESULTS_DIR"] = str(Path(args.results_dir).resolve())
    if args.sample_frac < 1.0:
        if not args.results_dir:
            ap.error("--sample-frac < 1 requires --results-dir (never overwrite the real results)")
        from readmit_audit.config import CSV_NAME  # picks up the results override only
        from readmit_audit.data import load_raw

        real = Path(os.environ.get("READMIT_DATA_RAW") or ROOT / "data" / "raw") / CSV_NAME
        sub = Path(os.environ["READMIT_RESULTS_DIR"]) / "_sample_raw"
        sub.mkdir(parents=True, exist_ok=True)
        sample_by_patient(load_raw(real), args.sample_frac).to_csv(sub / CSV_NAME, index=False)
        os.environ["READMIT_DATA_RAW"] = str(sub)
        # config may already be imported above: reload so DATA_RAW picks up the override
        import readmit_audit.config as cfg
        importlib.reload(cfg)

    from readmit_audit.design_constants import write_design_constants
    from readmit_audit.results import update_metrics

    timings: list[tuple[str, float, str]] = []
    failed = False
    for name in STAGES:
        mod = importlib.import_module(f"readmit_audit.{name}")
        print(f"\n=== {name} ===", flush=True)
        t0 = time.perf_counter()
        status = "ok"
        try:
            mod.main()
        except Exception as exc:  # noqa: BLE001
            status = f"FAILED: {type(exc).__name__}: {exc}"
            print(status, file=sys.stderr)
            if name in OPTIONAL:
                status = "skipped (optional) " + status
            else:
                failed = True
        timings.append((name, time.perf_counter() - t0, status))
        if failed:
            break

    write_design_constants()
    update_metrics({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versions": version_info(),
        "sample_frac": args.sample_frac,
        "pipeline_complete": not failed and all(not st.startswith("skipped") for _, _, st in timings),
    })
    print("\n{:<12} {:>9}  {}".format("stage", "seconds", "status"))
    for n, s, st in timings:
        print(f"{n:<12} {s:>9.1f}  {st}")
    print(f"{'total':<12} {sum(s for _, s, _ in timings):>9.1f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
