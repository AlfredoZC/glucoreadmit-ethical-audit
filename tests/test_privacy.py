import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from readmit_audit.privacy import k_anonymity, membership_inference_auc, train_test_gap
from readmit_audit.robustness import abstention_band, abstention_capped, noise_robustness, ood_detection


def test_k_anonymity_toy():
    df = pd.DataFrame({"a": ["x", "x", "x", "y"], "b": [1, 1, 1, 2]})
    r = k_anonymity(df, ["a", "b"])
    assert r["pct_unique"] == 25.0
    assert r["pct_k_lt_5"] == 100.0
    assert r["median_k"] == 3.0


def _data(n, seed, signal=0.4):
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < 0.3).astype(int)
    X = pd.DataFrame(rng.normal(size=(n, 5)), columns=list("abcde"))
    X["a"] += y * signal
    return X, pd.Series(y)


def _pipe(clf):
    pre = ColumnTransformer([("n", StandardScaler(), list("abcde"))])
    return Pipeline([("pre", pre), ("clf", clf)])


def test_mia_not_overfit_below_06():
    Xtr, ytr = _data(4000, 0)
    Xte, yte = _data(4000, 1)
    m = _pipe(LogisticRegression(max_iter=500)).fit(Xtr, ytr)
    auc = membership_inference_auc(m, Xtr, ytr, Xte, yte, n=2000, seed=0)
    assert auc < 0.6
    assert abs(train_test_gap(m, Xtr, ytr, Xte, yte)) < 0.05


def test_mia_overfit_detected():
    Xtr, ytr = _data(1500, 0)
    Xte, yte = _data(1500, 1)
    m = _pipe(DecisionTreeClassifier(random_state=0)).fit(Xtr, ytr)  # memorizes train
    assert membership_inference_auc(m, Xtr, ytr, Xte, yte, n=1000, seed=0) > 0.6
    assert train_test_gap(m, Xtr, ytr, Xte, yte) > 0.2


def test_noise_robustness_columns_and_monotone():
    Xtr, ytr = _data(3000, 0, signal=1.0)
    m = _pipe(LogisticRegression(max_iter=500)).fit(Xtr, ytr)
    out = noise_robustness(m, Xtr, ytr, [0.1, 0.5], thr=0.5, seed=0)
    assert list(out["sigma"]) == [0.1, 0.5]
    assert {"auroc", "flip_pct"} <= set(out.columns)
    assert out["auroc"].iloc[0] >= out["auroc"].iloc[1]
    assert out["flip_pct"].iloc[0] <= out["flip_pct"].iloc[1]


def test_abstention_band():
    p = np.array([0.1, 0.48, 0.5, 0.52, 0.9, 0.2])
    y = np.array([0, 1, 0, 1, 1, 0])
    r = abstention_band(p, 0.5, 0.05, y=y)
    assert r["pct_escalated"] == 50.0 - 0.0 or r["pct_escalated"] == 3 / 6 * 100
    assert r["auroc_rest"] == 1.0  # rest = 0.1, 0.9, 0.2


def test_ood_detection_separates_far_points():
    rng = np.random.default_rng(0)
    Z_tr = rng.normal(size=(2000, 4))
    Z_id = rng.normal(size=(300, 4))
    Z_ood = rng.normal(size=(300, 4)) * 6
    auc = ood_detection(Z_tr, Z_id, Z_ood, seed=0)
    assert auc > 0.9


def test_abstention_capped_escalates_target_pct():
    rng = np.random.default_rng(0)
    p = rng.random(1000)
    y = (rng.random(1000) < p).astype(int)
    r = abstention_capped(p, 0.5, 0.10, y=y)
    assert abs(r["pct_escalated"] - 10.0) < 0.5
    esc = np.abs(p - 0.5) <= r["halfwidth"]
    assert abs(esc.mean() * 100 - 10.0) < 0.5
    assert 0 < r["halfwidth"] < 0.2
    assert r["auroc_rest"] > 0.5
