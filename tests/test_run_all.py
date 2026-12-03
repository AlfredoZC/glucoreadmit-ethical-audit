import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_all.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("run_all", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_config_env_overrides(tmp_path):
    env = {**os.environ, "READMIT_RESULTS_DIR": str(tmp_path / "r"), "READMIT_DATA_RAW": str(tmp_path / "d")}
    code = "from readmit_audit import config as c; print(c.RESULTS); print(c.DATA_RAW)"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True,
                         cwd=ROOT).stdout.split("\n")
    assert Path(out[0]) == tmp_path / "r" and Path(out[1]) == tmp_path / "d"
    env.pop("READMIT_RESULTS_DIR"); env.pop("READMIT_DATA_RAW")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True,
                         cwd=ROOT).stdout.split("\n")
    assert Path(out[0]) == ROOT / "results" and Path(out[1]) == ROOT / "data" / "raw"


def test_sample_by_patient_keeps_patients_whole():
    mod = _load_script()
    df = pd.DataFrame({"patient_nbr": [1, 1, 2, 2, 3, 3, 4, 4] * 50, "x": range(400)})
    s = mod.sample_by_patient(df, 0.5, seed=1)
    assert 0 < len(s) < len(df)
    for p, g in s.groupby("patient_nbr"):
        assert len(g) == (df.patient_nbr == p).sum()
    assert mod.sample_by_patient(df, 1.0).equals(df)


def test_extra_capacity_paired_audits_and_card_are_the_last_required_stages():
    mod = _load_script()
    assert mod.STAGES[-4:] == ["extra_audit", "capacity_audit", "paired_audit", "model_card"]
    assert not {"extra_audit", "capacity_audit", "paired_audit", "model_card"} & mod.OPTIONAL


def test_version_info_has_libs():
    v = _load_script().version_info()
    assert {"python", "scikit_learn", "fairlearn", "shap", "pandas", "numpy"} <= set(v)


EXPECTED_TABLES = ["model_performance.csv", "mitigation.csv", "shap_global_importance.csv"]
EXPECTED_FIGS = ["calibration.png", "fnr_by_group.png", "shap_global.png", "pareto_tradeoff.png"]


@pytest.mark.slow
def test_smoke_pipeline_5pct(tmp_path):
    res = tmp_path / "results"
    r = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--sample-frac", "0.05",
                        "--results-dir", str(res)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-3000:]
    m = json.loads((res / "metrics.json").read_text(encoding="utf-8"))
    assert "generated_at" in m and "versions" in m
    for t in EXPECTED_TABLES:
        assert (res / "tables" / t).exists(), t
    for f in EXPECTED_FIGS:
        assert (res / "figures" / f).exists(), f
    assert (res / "cache" / "split_idx.joblib").exists()


def test_update_metrics_writes_null_not_nan(tmp_path, monkeypatch):
    import readmit_audit.results as res

    monkeypatch.setattr(res, "METRICS_PATH", tmp_path / "m.json")
    res.update_metrics({"a": float("nan"), "b": {"c": float("inf"), "d": 1.5}, "e": [float("nan"), 2]})
    txt = (tmp_path / "m.json").read_text(encoding="utf-8")
    assert "NaN" not in txt and "Infinity" not in txt
    assert json.loads(txt) == {"a": None, "b": {"c": None, "d": 1.5}, "e": [None, 2]}
