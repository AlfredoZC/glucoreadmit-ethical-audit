import numpy as np
import pandas as pd
import pytest

from readmit_audit import extra_audit as ea


class _FakeModel:
    """predict_proba from a user function of the raw frame (no sklearn needed)."""

    def __init__(self, fn):
        self.fn = fn

    def predict_proba(self, X):
        p = np.asarray(self.fn(X), dtype=float)
        return np.column_stack([1 - p, p])


# ------------------------------------------------------------------ impact per 1000
def test_impact_per_1000_counts():
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    yhat = np.array([1, 1, 0, 0, 1, 1, 1, 0, 0, 0])
    r = ea.impact_per_1000(y, yhat)
    assert r["readmissions"] == pytest.approx(400)
    assert r["detected"] == pytest.approx(200)
    assert r["missed"] == pytest.approx(200)
    assert r["flagged"] == pytest.approx(500)
    assert r["false_positives"] == pytest.approx(300)
    assert r["calls_per_detected"] == pytest.approx(2.5)


def test_impact_per_1000_no_detection_is_nan():
    r = ea.impact_per_1000(np.array([1, 0]), np.array([0, 1]))
    assert np.isnan(r["calls_per_detected"])


def test_age_band():
    s = pd.Series(["[0-10)", "[30-40)", "[40-50)", "[60-70)", "[70-80)", "[90-100)"])
    assert ea.age_band(s).tolist() == ["<40", "<40", "40-69", "40-69", ">=70", ">=70"]


def test_impact_table_scopes_and_reliable_races():
    rng = np.random.default_rng(0)
    n = 2000
    A = pd.DataFrame({
        "race": rng.choice(["Caucasian", "Asian"], size=n, p=[0.97, 0.03]),
        "gender": "Male",
        "age_group": rng.choice(["[20-30)", "[50-60)", "[80-90)"], size=n),
    })
    y = (rng.random(n) < 0.3).astype(int)
    yhat = (rng.random(n) < 0.4).astype(int)
    t = ea.impact_table(y, yhat, A)
    assert set(t["scope"]) == {"overall", "age_band", "race"}
    assert set(t.loc[t.scope == "age_band", "group"]) == {"<40", "40-69", ">=70"}
    # Asian has ~60 rows (< 100): not reliable, must not appear
    assert "Asian" not in set(t.loc[t.scope == "race", "group"])
    ov = t[t.scope == "overall"].iloc[0]
    assert ov["detected"] + ov["missed"] == pytest.approx(ov["readmissions"])


def test_workload_excess():
    w = ea.workload(412.0, 0.10)
    assert w["capacity"] == pytest.approx(100.0)
    assert w["excess"] == pytest.approx(312.0)
    assert w["ratio"] == pytest.approx(4.12)


# ------------------------------------------------------------------ ablation
def _toy(n=1500, seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({
        "number_inpatient": rng.poisson(1, n),
        "time_in_hospital": rng.integers(1, 14, n),
        "payer_code": rng.choice(["MC", "MD", "Missing"], n),
        "admission_source_id": rng.choice([1, 7], n),
        "A1Cresult": rng.choice(["0", "Norm", ">7", ">8"], n),
        "max_glu_serum": rng.choice(["0", "Norm", ">200", ">300"], n),
    })
    logit = 0.8 * X["number_inpatient"] + 2.0 * (X["payer_code"] == "MC") - 2
    y = pd.Series((rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int))
    return X, y


def test_fit_ablation_drops_columns_and_returns_threshold():
    from sklearn.metrics import roc_auc_score

    X, y = _toy()
    idx = {"train": X.index[:900], "val": X.index[900:1200], "test": X.index[1200:]}
    out = ea.fit_ablation(X, y, idx, drop_cols=["payer_code"])
    names = out["model"][:-1].get_feature_names_out()
    assert not any("payer_code" in n for n in names)
    assert len(out["p_test"]) == 300 and 0 < out["thr"] < 1
    full = ea.fit_ablation(X, y, idx, drop_cols=[])
    assert any("payer_code" in n for n in full["model"][:-1].get_feature_names_out())
    # the payer carries signal in this toy: dropping it must hurt AUROC
    yt = y.loc[idx["test"]]
    assert roc_auc_score(yt, full["p_test"]) > roc_auc_score(yt, out["p_test"])


def test_ablation_row_keys():
    rng = np.random.default_rng(1)
    n = 3000
    A = pd.DataFrame({"race": rng.choice(["Caucasian", "AfricanAmerican"], n),
                      "gender": rng.choice(["Male", "Female"], n),
                      "age_group": rng.choice(["[50-60)", "[70-80)"], n)})
    y = (rng.random(n) < 0.3).astype(int)
    p = np.clip(0.3 * y + rng.random(n) * 0.7, 0, 1)
    r = ea.ablation_row(y, p, 0.5, A)
    for k in ("auroc", "balanced_accuracy", "recall", "selection_rate", "race_delta_tpr", "gender_delta_tpr",
              "age_delta_tpr", "race_delta_fpr", "gender_delta_fpr", "age_delta_fpr"):
        assert k in r and np.isfinite(r[k])


# ------------------------------------------------------------------ adversarial evasion
def test_evasion_unit_thresholds():
    n = 400
    X = pd.DataFrame({"number_inpatient": np.repeat([3, 4, 8, 1], n // 4),
                      "number_outpatient": 0, "number_emergency": 0, "num_medications": 10,
                      "num_lab_procedures": 10, "time_in_hospital": 3,
                      "admission_source_id": 1, "discharge_disposition_id": 1})
    model = _FakeModel(lambda d: np.where(d["number_inpatient"] >= 3, 0.9, 0.1))
    s, per = ea.evasion_test(model, X, thr=0.5, seed=0)
    # flagged: x in {3,4,8} -> 1/3 flip with 1 unit (x=3), 2/3 with 2 units (3 and 4)
    assert s["flip_pct_1unit"] == pytest.approx(100 / 3, abs=0.01)
    assert s["flip_pct_2unit"] == pytest.approx(200 / 3, abs=0.01)
    assert s["flip_pct_categorical"] == 0.0
    assert s["top_feature"] == "number_inpatient"
    assert s["n_flagged_sampled"] == 300


def test_evasion_categorical_and_total_visits_consistency():
    n = 100
    X = pd.DataFrame({"number_inpatient": 0, "number_outpatient": 0, "number_emergency": 0,
                      "total_visits": 0, "num_medications": 5, "num_lab_procedures": 5,
                      "time_in_hospital": 2,
                      "admission_source_id": [7] * 30 + [1] * 70,
                      "discharge_disposition_id": 1})
    seen = []

    def fn(d):
        seen.append(d[["number_inpatient", "number_outpatient", "number_emergency", "total_visits"]].copy())
        return np.where(d["admission_source_id"] == 7, 0.9, 0.1)

    s, _ = ea.evasion_test(_FakeModel(fn), X, thr=0.5, seed=0)
    assert s["flip_pct_categorical"] == 100.0  # most frequent alternative is 1
    assert s["top_feature"] == "admission_source_id"
    for d in seen[1:]:  # perturbed frames keep total_visits = sum of the three counts
        assert (d["total_visits"] == d[["number_inpatient", "number_outpatient", "number_emergency"]].sum(axis=1)).all()


def test_evasion_sampling_cap_and_determinism():
    n = 5000
    X = pd.DataFrame({"number_inpatient": 3, "number_outpatient": 0, "number_emergency": 0,
                      "num_medications": 1, "num_lab_procedures": 1, "time_in_hospital": 1,
                      "admission_source_id": 1, "discharge_disposition_id": 1}, index=range(n))
    m = _FakeModel(lambda d: np.where(d["number_inpatient"] >= 3, 0.9, 0.1))
    s1, _ = ea.evasion_test(m, X, 0.5, seed=7, max_n=2000)
    s2, _ = ea.evasion_test(m, X, 0.5, seed=7, max_n=2000)
    assert s1["n_flagged_sampled"] == 2000 and s1 == s2


# ------------------------------------------------------------------ figures
def test_figures_written_at_300dpi(tmp_path):
    from PIL import Image

    fr = pd.DataFrame({"n": [9000, 3000, 80], "n_pos": [1000, 400, 5], "reliable": [True, True, False],
                       "fnr": [0.35, 0.40, 0.2], "ci_low_fnr": [0.3, 0.33, 0.0], "ci_high_fnr": [0.4, 0.47, 0.6]},
                      index=["Caucasian", "AfricanAmerican", "Asian"])
    frames = {"race": fr, "gender": fr.iloc[:2].rename(index={"Caucasian": "Female", "AfricanAmerican": "Male"}),
              "age_group": fr.iloc[:2].rename(index={"Caucasian": "[50-60)", "AfricanAmerican": "[70-80)"})}
    p = tmp_path / "a.png"
    ea.plot_fnr_reliable(frames, 0.37, p)
    im = Image.open(p)
    assert im.size[0] == 1800 and im.info.get("dpi", (0,))[0] == pytest.approx(300, abs=1)

    contrib = pd.Series({"number_inpatient": 0.8, "payer_code": -0.2, "time_in_hospital": 0.1, "insulin": 0.05,
                         "change": -0.04, "diag_1_group": 0.3, "num_procedures": 0.01})
    row = pd.Series({"number_inpatient": 2, "payer_code": "MC", "time_in_hospital": 5, "insulin": "Steady",
                     "change": "Ch", "diag_1_group": "Circulatory", "num_procedures": 1})
    p2 = tmp_path / "b.png"
    ea.plot_shap_local_top(contrib, row, p2, k=6)
    assert Image.open(p2).size[0] == 1800

    p3 = tmp_path / "c.png"
    ea.plot_impact({"detected": 260, "missed": 150, "false_positives": 330, "capacity": 100}, p3)
    assert Image.open(p3).size[0] == 1800


def test_stored_refit_auroc_diff_is_zero_when_present():
    import json

    from readmit_audit.results import METRICS_PATH

    if not METRICS_PATH.exists():
        pytest.skip("no metrics.json")
    m = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    if "abl_baseline_refit_auroc_diff" not in m:
        pytest.skip("extra_audit not run yet")
    assert abs(m["abl_baseline_refit_auroc_diff"]) < 1e-9


def test_value_es_covers_all_official_uci_codes():
    from readmit_audit.explain import VALUE_ES

    for c in [*range(1, 19), *range(19, 31)]:
        assert c in VALUE_ES["discharge_disposition_id"], c
    assert VALUE_ES["discharge_disposition_id"][17] == "derivación a esta institución para atención ambulatoria"
    for c in [*range(1, 16), 17, 18, 19, 20, 21, 22, 23, 24, 25, 26]:
        assert c in VALUE_ES["admission_source_id"], c
