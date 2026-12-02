import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from readmit_audit.explain import (
    aggregate_shap,
    choose_example,
    counterfactual_test,
    global_importance,
    original_feature,
    shap_stability,
    shap_values,
)


def _data(n=1500, seed=0, use_payer=True):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({
        "a": rng.normal(size=n),
        "b": rng.normal(size=n),
        "payer_code": rng.choice(["MC", "MD", "SP", "Missing"], size=n),
        "admission_source_id": rng.choice([1, 7, 4], size=n),
    })
    logit = 1.5 * X["a"] + (1.5 * (X["payer_code"] == "MC") if use_payer else 0) - 1
    y = (rng.random(n) < 1 / (1 + np.exp(-np.asarray(logit)))).astype(int)
    X.index = np.arange(1000, 1000 + n)
    return X, pd.Series(y, index=X.index)


def _model(use_payer=True):
    X, y = _data(use_payer=use_payer)
    pre = ColumnTransformer(
        [
            ("num", StandardScaler(), ["a", "b"]),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["payer_code"]),
            ("ids", Pipeline([("s", __import__("sklearn.preprocessing", fromlist=["FunctionTransformer"]).FunctionTransformer(
                lambda d: d.astype(str), feature_names_out="one-to-one")), ("oh", OneHotEncoder(handle_unknown="ignore"))]),
             ["admission_source_id"]),
        ],
        sparse_threshold=0.0,
    )
    m = Pipeline([("pre", pre), ("clf", HistGradientBoostingClassifier(random_state=0, max_iter=60))]).fit(X, y)
    return m, X, y


def test_additivity_log_odds_50_rows():
    m, X, _ = _model()
    expl = shap_values(m, X.head(50))
    raw = m[-1].decision_function(m[:-1].transform(X.head(50)))
    recon = np.asarray(expl.base_values).ravel() + expl.values.sum(axis=1)
    assert np.max(np.abs(recon - raw)) < 1e-3


def test_shap_values_samples_with_seed_and_is_deterministic():
    m, X, _ = _model()
    e1 = shap_values(m, X, n=200, seed=42)
    e2 = shap_values(m, X, n=200, seed=42)
    assert e1.values.shape[0] == 200
    np.testing.assert_allclose(e1.values, e2.values)


def test_original_feature_maps_dummies_and_prefers_longest_match():
    cols = ["glyburide", "glyburide-metformin", "payer_code", "number_inpatient", "admission_source_id"]
    assert original_feature("cat__payer_code_MC", cols) == "payer_code"
    assert original_feature("ids__admission_source_id_7", cols) == "admission_source_id"
    assert original_feature("counts__number_inpatient", cols) == "number_inpatient"
    assert original_feature("cat__glyburide-metformin_No", cols) == "glyburide-metformin"
    assert original_feature("cat__glyburide_No", cols) == "glyburide"


def test_aggregate_shap_sums_dummies_per_original_column():
    m, X, _ = _model()
    expl = shap_values(m, X.head(50))
    agg = aggregate_shap(expl, list(X.columns))
    assert set(agg.columns) == set(X.columns)
    np.testing.assert_allclose(agg.sum(axis=1).to_numpy(), expl.values.sum(axis=1), atol=1e-9)


def test_global_importance_sorted_and_finds_true_driver():
    m, X, _ = _model()
    gi = global_importance(shap_values(m, X.head(400)), list(X.columns))
    assert list(gi.columns) == ["feature", "mean_abs_shap"]
    assert gi["mean_abs_shap"].is_monotonic_decreasing
    assert gi.iloc[0]["feature"] == "a"


def test_counterfactual_detects_dependence_on_payer():
    m, X, _ = _model(use_payer=True)
    out = counterfactual_test(m, X, "payer_code", ["MC", "SP"], threshold=0.5)
    assert list(out.columns) == ["feature", "value", "mean_delta", "mean_abs_delta", "max_abs_delta", "flip_pct"]
    mc = out.set_index("value").loc["MC"]
    assert mc["mean_delta"] > 0.05 and mc["flip_pct"] > 0


def test_counterfactual_zero_effect_when_model_ignores_feature():
    m, X, _ = _model(use_payer=False)
    # the same model, but intervene on a column the pipeline never reads
    X2 = X.assign(unused="x")
    out = counterfactual_test(m, X2, "unused", ["y"], threshold=0.5)
    assert out["max_abs_delta"].iloc[0] == 0.0 and out["flip_pct"].iloc[0] == 0.0


def test_counterfactual_does_not_mutate_input():
    m, X, _ = _model()
    before = X.copy()
    counterfactual_test(m, X, "payer_code", ["MC"], threshold=0.5)
    pd.testing.assert_frame_equal(X, before)


def test_shap_stability_in_range_and_deterministic():
    m, X, _ = _model()
    s1 = shap_stability(m, X, n_rep=3, n_sub=300, seed=1)
    s2 = shap_stability(m, X, n_rep=3, n_sub=300, seed=1)
    assert s1 == s2 and -1.0 <= s1 <= 1.0


def test_choose_example_is_flagged_true_positive_closest_to_median():
    idx = pd.Index([10, 11, 12, 13, 14, 15])
    y = pd.Series([1, 1, 1, 0, 1, 0], index=idx)
    p = pd.Series([0.9, 0.6, 0.72, 0.99, 0.2, 0.7], index=idx)
    # flagged true positives: 10 (.9), 11 (.6), 12 (.72); 13/15 are false positives, 14 is not flagged
    # median = .72 -> patient 12
    assert choose_example(y, p, thr=0.5) == (12, 0.72)


def test_value_es_translates_codes_and_levels():
    from readmit_audit.explain import value_es

    assert value_es("discharge_disposition_id", 5) == "traslado a otro centro de internación"
    assert value_es("admission_type_id", 6) == "sin dato (NULL)"
    assert value_es("medical_specialty", "Cardiology") == "Cardiología"
    assert value_es("diag_1_group", "Respiratory") == "Respiratorio"
    assert value_es("number_inpatient", 2) == "2"
    assert value_es("medical_specialty", "UnknownThing") == "UnknownThing"
