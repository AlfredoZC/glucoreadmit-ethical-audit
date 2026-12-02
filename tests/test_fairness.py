import numpy as np
import pandas as pd
import pytest

from readmit_audit.fairness import equalized_odds_deltas, group_metrics, intersectional


def _teacher_data():
    """Group A: TPR .90 / FPR .10; group B: TPR .88 / FPR .11 (100 pos + 100 neg each)."""
    y, yhat, g = [], [], []
    for name, tp, fp in (("A", 90, 10), ("B", 88, 11)):
        y += [1] * 100 + [0] * 100
        yhat += [1] * tp + [0] * (100 - tp) + [1] * fp + [0] * (100 - fp)
        g += [name] * 200
    return np.array(y), np.array(yhat), pd.Series(g)


def test_teacher_example():
    y, yhat, g = _teacher_data()
    frame = group_metrics(y, yhat, g, n_boot=50, seed=1)
    d = equalized_odds_deltas(frame)
    assert d["delta_tpr"] == pytest.approx(0.02, abs=1e-9)
    assert d["delta_fpr"] == pytest.approx(0.01, abs=1e-9)


def test_ci_columns_present():
    y, yhat, g = _teacher_data()
    frame = group_metrics(y, yhat, g, n_boot=50, seed=1, p=np.where(yhat == 1, 0.7, 0.3))
    for c in ("n", "base_rate", "selection_rate", "tpr", "fpr", "fnr", "ppv", "ci_low", "ci_high",
              "ci_low_fnr", "ci_high_fnr", "ci_low_tpr", "ci_high_tpr", "auroc", "calibration_gap"):
        assert c in frame.columns, c
    assert (frame["ci_low_fnr"] <= frame["fnr"]).all() and (frame["fnr"] <= frame["ci_high_fnr"]).all()


def test_small_groups_excluded_from_deltas():
    y, yhat, g = _teacher_data()
    # tiny group C with extreme rates must not drive the deltas
    y = np.r_[y, [1] * 5]; yhat = np.r_[yhat, [0] * 5]; g = pd.concat([g, pd.Series(["C"] * 5)], ignore_index=True)
    frame = group_metrics(y, yhat, g, n_boot=20, seed=1)
    assert frame.loc["C", "n"] == 5
    assert equalized_odds_deltas(frame)["delta_tpr"] == pytest.approx(0.02, abs=1e-9)


def test_bootstrap_reproducible():
    y, yhat, g = _teacher_data()
    a = group_metrics(y, yhat, g, n_boot=100, seed=7)
    b = group_metrics(y, yhat, g, n_boot=100, seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_intersectional_only_cells_n_ge_100():
    rng = np.random.default_rng(0)
    n = 2000
    A = pd.DataFrame({"race": rng.choice(["x", "y"], n), "gender": rng.choice(["F", "M"], n),
                      "age_group": rng.choice(["a", "b", "c"], n, p=[.5, .45, .05])})
    y = rng.integers(0, 2, n); yhat = rng.integers(0, 2, n)
    out = intersectional(y, yhat, A, n_boot=20, seed=1)
    assert (out["n"] >= 100).all() and len(out) > 0


def test_few_positives_group_excluded_from_deltas():
    from readmit_audit.fairness import MIN_POS

    y, yhat, g = _teacher_data()
    # group C: n=200 but only 10 positives, all missed -> must be flagged unreliable and ignored
    yc = np.r_[[1] * 10, [0] * 190]
    y = np.r_[y, yc]; yhat = np.r_[yhat, np.zeros(200, int)]
    g = pd.concat([g, pd.Series(["C"] * 200)], ignore_index=True)
    frame = group_metrics(y, yhat, g, n_boot=20, seed=1)
    assert MIN_POS == 30
    assert frame.loc["C", "n"] == 200 and not frame.loc["C", "reliable"]
    assert frame.loc[["A", "B"], "reliable"].all()
    d = equalized_odds_deltas(frame)
    assert d["delta_tpr"] == pytest.approx(0.02, abs=1e-9)
    assert d["delta_fpr"] == pytest.approx(0.01, abs=1e-9)


def test_extremes_without_reliable_groups_is_nan():
    """Tiny samples (5 % smoke run): no reliable group must not crash."""
    import math

    from readmit_audit.fairness import _extremes, equalized_odds_deltas

    fr = pd.DataFrame({"fnr": [0.5], "tpr": [0.5], "fpr": [0.1], "reliable": [False]}, index=["a"])
    out = _extremes(fr, "p")
    assert math.isnan(out["p_fnr_max"]) and out["p_fnr_max_group"] == ""
    d = equalized_odds_deltas(fr)
    assert math.isnan(d["delta_tpr"]) and math.isnan(d["delta_fpr"])


def test_parity_metrics_dp_and_ppv_gaps_over_reliable_groups():
    from readmit_audit.fairness import parity_metrics
    fr = pd.DataFrame({"reliable": [True, True, False],
                       "selection_rate": [0.30, 0.10, 0.90], "ppv": [0.2, 0.5, 0.99]},
                      index=["a", "b", "tiny"])
    out = parity_metrics(fr, "fair_x")
    assert out["fair_x_dp_diff"] == pytest.approx(0.20)
    assert out["fair_x_ppv_gap"] == pytest.approx(0.30)
    assert out["fair_x_selection_rate_max"] == 0.30 and out["fair_x_selection_rate_max_group"] == "a"
    assert out["fair_x_selection_rate_min"] == 0.10 and out["fair_x_selection_rate_min_group"] == "b"
    assert out["fair_x_ppv_max_group"] == "b" and out["fair_x_ppv_min_group"] == "a"
