import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from readmit_audit.models import calibration_table, evaluate, train_models, youden_threshold

EVAL_KEYS = {"auroc", "auprc", "brier", "recall", "precision", "specificity", "selection_rate"}


@pytest.fixture(scope="module")
def synth():
    rng = np.random.default_rng(0)
    n = 1500
    y = pd.Series((rng.random(n) < 0.2).astype(int))
    X = pd.DataFrame({"a": rng.normal(y * 2.5, 1.0), "b": rng.normal(y * 1.5, 1.0), "c": rng.normal(size=n)})
    return X, y


def _pre():
    return ColumnTransformer([("num", StandardScaler(), ["a", "b", "c"])])


def test_train_models_separable_auroc(synth):
    X, y = synth
    models = train_models(X.iloc[:1000], y.iloc[:1000], _pre())
    assert set(models) == {"logreg", "hgb"}
    for m in models.values():
        p = m.predict_proba(X.iloc[1000:])[:, 1]
        assert roc_auc_score(y.iloc[1000:], p) > 0.9


def test_youden_threshold_in_unit_interval(synth):
    X, y = synth
    p = train_models(X, y, _pre())["logreg"].predict_proba(X)[:, 1]
    assert 0 < youden_threshold(y, p) < 1


def test_evaluate_exact_keys_and_values():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.6, 0.4, 0.9])
    r = evaluate(y, p, 0.5)
    assert set(r) == EVAL_KEYS
    assert r["recall"] == 0.5 and r["precision"] == 0.5
    assert r["specificity"] == 0.5 and r["selection_rate"] == 0.5


def test_calibration_table_bins():
    rng = np.random.default_rng(1)
    p = rng.random(2000)
    y = (rng.random(2000) < p).astype(int)
    t = calibration_table(y, p, bins=10)
    assert {"mean_predicted", "observed_rate", "n"} <= set(t.columns)
    assert t["n"].sum() == 2000 and len(t) <= 10
    assert (t["mean_predicted"] - t["observed_rate"]).abs().max() < 0.15


def test_train_models_accepts_onehot_preprocessor(synth):
    """Regression: one-hot (sparse) preprocessors must work with HistGradientBoosting."""
    from sklearn.preprocessing import OneHotEncoder

    X, y = synth
    X = X.assign(d=np.where(X["c"] > 0, "u", "v"))
    pre = ColumnTransformer([("num", StandardScaler(), ["a", "b"]), ("cat", OneHotEncoder(), ["d"])])
    models = train_models(X, y, pre)
    assert models["hgb"].predict_proba(X)[:, 1].shape == (len(X),)
