import numpy as np
import pandas as pd
import pytest

from readmit_audit.preprocess import build_preprocessor
from readmit_audit.proxies import (
    bin_features,
    cramers_v,
    gender_leakage_auc,
    proxy_ranking,
    race_leakage_auc,
)


def _race(n=2000, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.choice(["AfricanAmerican", "Caucasian"], size=n), name="race")


def test_cramers_v_copy_is_one():
    r = _race()
    assert cramers_v(r.copy(), r) == pytest.approx(1.0, abs=0.01)


def test_cramers_v_random_is_small():
    r = _race()
    x = pd.Series(np.random.default_rng(1).choice(list("abcde"), size=len(r)))
    assert cramers_v(x, r) < 0.05


def test_cramers_v_bias_correction_removes_cardinality_bias():
    from scipy.stats import chi2_contingency

    rng = np.random.default_rng(0)
    x = pd.Series(rng.integers(0, 20, 500)).astype(str)
    y = pd.Series(rng.choice(["a", "b"], 500))
    tab = pd.crosstab(x, y).to_numpy()
    plain = np.sqrt(chi2_contingency(tab, correction=False)[0] / tab.sum() / (min(tab.shape) - 1))
    assert plain > 0.1  # independent variables, yet plain V is inflated by 20 levels
    assert cramers_v(x, y) < 0.05


def test_cramers_v_bias_correction_in_range_on_tiny_sample():
    r = pd.Series(["a", "b", "a", "b", "a", "b"])
    x = pd.Series(["x", "y", "y", "x", "z", "z"])
    assert 0.0 <= cramers_v(x, r) <= 1.0


def test_bin_features_discretizes_numeric_and_keeps_ids_nominal():
    X = pd.DataFrame({"num": np.arange(100.0), "admission_type_id": [1, 2] * 50, "c": ["a", "b"] * 50})
    B = bin_features(X)
    assert B["num"].nunique() == 5
    assert B["admission_type_id"].nunique() == 2
    assert list(B.columns) == list(X.columns)


def test_proxy_ranking_orders_and_finds_planted_proxy():
    r = _race()
    rng = np.random.default_rng(2)
    X = pd.DataFrame({
        "noise": rng.choice(list("abc"), size=len(r)),
        "proxy": np.where(rng.random(len(r)) < 0.9, r.to_numpy(), "Caucasian"),
        "num_noise": rng.normal(size=len(r)),
    })
    rk = proxy_ranking(X, r)
    assert list(rk.columns) == ["feature", "cramers_v", "mutual_info"]
    assert rk.iloc[0]["feature"] == "proxy"
    assert rk["cramers_v"].is_monotonic_decreasing
    assert (rk["mutual_info"] >= 0).all()


def _toy(n=1500, signal=True, seed=3):
    rng = np.random.default_rng(seed)
    race = pd.Series(rng.choice(["AfricanAmerican", "Caucasian"], size=n))
    if signal:
        a = np.where(race == "AfricanAmerican", rng.normal(1.5, 1, n), rng.normal(0, 1, n))
    else:
        a = rng.normal(size=n)
    X = pd.DataFrame({"a": a, "c": rng.choice(list("xyz"), size=n),
                      "A1Cresult": rng.choice(["0", "Norm", ">7", ">8"], size=n),
                      "max_glu_serum": rng.choice(["0", "Norm", ">200", ">300"], size=n)})
    groups = pd.Series(np.arange(n) // 2)  # two encounters per patient
    return X, race, groups


def test_leakage_auc_detects_signal_and_chance():
    X, race, g = _toy(signal=True)
    mean, std = race_leakage_auc(X, race, build_preprocessor(X), seed=42, groups=g, return_std=True)
    assert mean > 0.8 and std >= 0
    X0, race0, g0 = _toy(signal=False)
    assert abs(race_leakage_auc(X0, race0, build_preprocessor(X0), seed=42, groups=g0) - 0.5) < 0.07


def test_leakage_auc_deterministic():
    X, race, g = _toy()
    a = race_leakage_auc(X, race, build_preprocessor(X), seed=42, groups=g)
    b = race_leakage_auc(X, race, build_preprocessor(X), seed=42, groups=g)
    assert a == b


def test_gender_leakage_auc_runs():
    X, race, g = _toy()
    gender = race.map({"AfricanAmerican": "Female", "Caucasian": "Male"})
    assert gender_leakage_auc(X, gender, build_preprocessor(X), seed=42, groups=g) > 0.8


def _patient_toy(n_pat=500, rows=4, seed=5):
    """Label constant per patient; a per-patient random id-like value is repeated on its rows."""
    rng = np.random.default_rng(seed)
    lab = rng.choice(["AfricanAmerican", "Caucasian"], size=n_pat)
    pid = rng.normal(size=n_pat)
    g = np.repeat(np.arange(n_pat), rows)
    X = pd.DataFrame({"a": pid[g], "c": rng.choice(list("xyz"), size=n_pat * rows),
                      "A1Cresult": "0", "max_glu_serum": "0"})
    return X, pd.Series(lab[g]), pd.Series(g)


def test_grouping_is_exercised_and_patients_are_disjoint(monkeypatch):
    import readmit_audit.proxies as px

    X, race, g = _patient_toy()
    pre = build_preprocessor(X)
    ungrouped = race_leakage_auc(X, race, pre, seed=42)
    seen = []
    orig = px.StratifiedGroupKFold.split

    def spy(self, Xs, ys, groups):
        for tr, te in orig(self, Xs, ys, groups):
            seen.append((set(np.asarray(groups)[tr]), set(np.asarray(groups)[te])))
            yield tr, te

    monkeypatch.setattr(px.StratifiedGroupKFold, "split", spy)
    grouped = race_leakage_auc(X, race, pre, seed=42, groups=g)
    assert ungrouped > 0.7  # per-patient id memorised when patients leak across folds
    assert grouped < 0.6
    assert len(seen) == 5 and all(not (tr & te) for tr, te in seen)


def test_preprocessor_is_fitted_inside_each_fold(monkeypatch):
    from sklearn.compose import ColumnTransformer

    X, race, g = _toy()
    sizes = []
    orig = ColumnTransformer.fit_transform

    def spy(self, Xs, y=None, **kw):
        sizes.append(len(Xs))
        return orig(self, Xs, y, **kw)

    monkeypatch.setattr(ColumnTransformer, "fit_transform", spy)
    race_leakage_auc(X, race, build_preprocessor(X), seed=42, groups=g)
    assert len(sizes) == 5 and max(sizes) < len(X)
