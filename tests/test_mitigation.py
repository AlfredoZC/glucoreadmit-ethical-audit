import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler

from readmit_audit.mitigation import (METHODS, age_band, race_band, delta_tpr_ci, recommend, reweigh,
                                      run_mitigations)


def test_reweigh_equalizes_weighted_positive_rate():
    rng = np.random.default_rng(0)
    a = rng.choice(["g1", "g2", "g3"], size=5000, p=[.6, .3, .1])
    y = (rng.random(5000) < np.where(a == "g1", .05, np.where(a == "g2", .2, .4))).astype(int)
    w = reweigh(y, a)
    rates = [np.average(y[a == g], weights=w[a == g]) for g in np.unique(a)]
    assert np.ptp(rates) < 1e-9
    assert rates[0] == pytest.approx(y.mean())


def test_groupings():
    assert list(race_band(pd.Series(["Caucasian", "AfricanAmerican", "Hispanic", "Asian", "Other", "Unknown"]))) == \
        ["Caucasian", "AfricanAmerican", "Otra", "Otra", "Otra", "Otra"]
    assert list(age_band(pd.Series(["[0-10)", "[30-40)", "[40-50)", "[60-70)", "[70-80)", "[90-100)"]))) == \
        ["<40", "<40", "40-69", "40-69", ">=70", ">=70"]


def _synthetic(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    a = pd.Series(rng.choice(["g1", "g2", "g3"], size=n, p=[.5, .3, .2]))
    x1 = rng.normal(size=n) + (a == "g2") * 0.5
    x2 = rng.normal(size=n)
    p = 1 / (1 + np.exp(-(x1 + x2 - 2.0)))
    y = pd.Series((rng.random(n) < p).astype(int))
    X = pd.DataFrame({"x1": x1, "x2": x2})
    return X, y, a


@pytest.fixture(scope="module")
def table():
    X, y, a = _synthetic()
    pre = ColumnTransformer([("n", StandardScaler(), ["x1", "x2"])])
    s = slice(0, 1000), slice(1000, 2000), slice(2000, 3000)
    parts = [(X.iloc[i], y.iloc[i], a.iloc[i]) for i in s]
    return run_mitigations(*parts[0], *parts[1], *parts[2], pre, attribute="race",
                           groups="g1/g2/g3", fast=True)


def test_rows_and_columns(table):
    assert list(table["method"]) == list(METHODS)
    for c in ("attribute", "uses_sensitive_at_decision", "auroc", "balanced_accuracy", "recall",
              "precision", "selection_rate", "delta_tpr", "delta_tpr_ci_low", "delta_tpr_ci_high",
              "delta_fpr", "fnr_max_gap", "note"):
        assert c in table.columns
    assert table.set_index("method")["uses_sensitive_at_decision"].to_dict() == {
        m: m in ("correlation_remover", "threshold_optimizer_tpr") for m in METHODS}
    assert (table["groups"] == "g1/g2/g3").all()
    assert "randomized predict" in table.set_index("method").loc["expgrad_equalized_odds", "note"]


def test_selection_rate_in_open_unit_interval(table):
    assert ((table["selection_rate"] > 0) & (table["selection_rate"] < 1)).all()


def test_recommend_respects_balanced_accuracy_budget():
    t = pd.DataFrame({"method": ["baseline", "m1", "m2", "m3"],
                      "delta_tpr": [0.3, 0.05, 0.1, 0.4],
                      "balanced_accuracy": [0.65, 0.60, 0.64, 0.66]})
    assert recommend(t) == "m2"  # m1 loses 0.05 > 0.02; m3 does not reduce delta
    t.loc[2, "balanced_accuracy"] = 0.60
    assert recommend(t) == "baseline"


def test_recommend_no_sensitive_excludes_sensitive_methods():
    t = pd.DataFrame({"method": ["baseline", "m1", "m2"],
                      "delta_tpr": [0.3, 0.05, 0.2],
                      "balanced_accuracy": [0.65, 0.65, 0.65],
                      "uses_sensitive_at_decision": [False, True, False]})
    assert recommend(t) == "m1"
    assert recommend(t, no_sensitive=True) == "m2"
    t.loc[2, "uses_sensitive_at_decision"] = True
    assert recommend(t, no_sensitive=True) == "baseline"


def test_delta_tpr_ci_zero_for_perfect_predictions_and_ordered():
    rng = np.random.default_rng(1)
    a = rng.choice(["x", "y"], size=2000)
    y = (rng.random(2000) < 0.3).astype(int)
    assert delta_tpr_ci(y, y, a, n_boot=50, seed=0) == (0.0, 0.0)
    yhat = np.where(a == "x", y, (rng.random(2000) < 0.5) & (y == 1)).astype(int)
    lo, hi = delta_tpr_ci(y, yhat, a, n_boot=200, seed=0)
    assert 0 <= lo < hi <= 1
    assert delta_tpr_ci(y, yhat, a, n_boot=200, seed=0) == (lo, hi)  # seeded


def test_table_has_ordered_delta_ci(table):
    assert (table["delta_tpr_ci_low"] <= table["delta_tpr_ci_high"]).all()
    assert "AUROC n/a" in table.set_index("method").loc["threshold_optimizer_tpr", "note"]


def test_mitigation_covers_gender_with_same_methods():
    from readmit_audit import mitigation as m
    assert list(m.GROUPS) == ["race", "age", "gender"]
    assert m.GROUPS["gender"] == "Female/Male"
    assert m.N_BOOT_MITIGATION == 500 and m.EO_DIFFERENCE_BOUND == 0.02 and m.BA_BUDGET == 0.02
    A = pd.DataFrame({"race": ["Caucasian"], "age_group": ["[0-10)"], "gender": ["Female"]})
    assert list(m.attribute_groups(A)) == ["race", "age", "gender"]
    assert list(m.attribute_groups(A)["gender"]) == ["Female"]
