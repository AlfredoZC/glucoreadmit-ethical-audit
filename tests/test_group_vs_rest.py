import numpy as np
import pandas as pd
import pytest

from readmit_audit import capacity_audit as ca
from readmit_audit import group_vs_rest as gr


def _data(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    A = pd.DataFrame({"race": rng.choice(["W", "B", "tiny"], size=n, p=[.6, .38, .02]),
                      "gender": rng.choice(["Female", "Male"], size=n)})
    y = (rng.random(n) < .3).astype(int)
    # group B misses many more positives than the rest; gender is balanced
    yhat = np.where(A["race"] == "B", y * (rng.random(n) < .3), y * (rng.random(n) < .8)).astype(int)
    patient = rng.integers(0, n // 2, n)
    return y, yhat, patient, A


ATTRS = {"race": "race", "gender": "gender"}


def test_holm_matches_hand_computation():
    got = gr.holm([0.01, 0.04, 0.03])
    assert np.allclose(got, [0.03, 0.06, 0.06])
    assert np.allclose(gr.holm([0.5, 0.9]), [1.0, 1.0])  # capped at 1
    assert gr.holm([]).size == 0


def test_bootstrap_p_is_twice_the_smaller_tail_share():
    assert gr.bootstrap_p(np.array([0.1, 0.2, 0.3])) == 0.0
    assert gr.bootstrap_p(np.array([-1.0, 1.0, 2.0, 3.0])) == pytest.approx(0.5)
    assert gr.bootstrap_p(np.array([0.0, 0.0])) == 1.0  # capped at 1
    assert gr.bootstrap_p(np.array([np.nan, 1.0, 2.0])) == 0.0  # undefined replicates ignored


def test_group_vs_rest_point_difference_and_rest_definition():
    y, yhat, patient, A = _data()
    t = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=200, seed=1).set_index(["atributo", "grupo"])
    a = A["race"].to_numpy()
    fnr = lambda m: 1 - ((y == 1) & (yhat == 1) & m).sum() / ((y == 1) & m).sum()  # noqa: E731
    r = t.loc[("race", "B")]
    assert r["fnr_grupo"] == pytest.approx(fnr(a == "B"), abs=1e-12)
    assert r["fnr_resto"] == pytest.approx(fnr(a != "B"), abs=1e-12)  # rest includes the unreliable 'tiny'
    assert r["diferencia"] == pytest.approx(r["fnr_grupo"] - r["fnr_resto"], abs=1e-12)
    assert r["ic_inf"] > 0 and r["p_bootstrap"] == 0.0 and r["p_holm"] == 0.0
    g = t.loc[("gender", "Male")]
    assert g["ic_inf"] < 0 < g["ic_sup"] and g["p_bootstrap"] > 0.05
    assert ("race", "tiny") not in t.index  # unreliable groups are not tested
    assert (t["n_grupos_holm"] == len(t)).all() and len(t) == 4
    assert (t["n_replicas"] == 200).all()


def test_holm_column_is_holm_over_the_distinct_hypotheses():
    y, yhat, patient, A = _data(seed=3)
    t = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=200, seed=1).set_index(["atributo", "grupo"])
    race = [("race", "B"), ("race", "W")]
    raw = [t.loc[k, "p_bootstrap"] for k in race] + [t.loc[("gender", "Female"), "p_bootstrap"]]
    want = gr.holm(raw)
    assert np.allclose([t.loc[k, "p_holm"] for k in race], want[:2])
    assert t.loc[("gender", "Female"), "p_holm"] == pytest.approx(want[2])
    assert t.loc[("gender", "Male"), "p_holm"] == t.loc[("gender", "Female"), "p_holm"]


def test_a_two_group_attribute_contributes_one_hypothesis():
    y, yhat, patient, A = _data(seed=4)
    t = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=100, seed=1)
    # race has an unreliable third group, so W-vs-rest and B-vs-rest are different hypotheses; gender is one
    assert (t["n_hipotesis_holm"] == 3).all() and (t["n_grupos_holm"] == 4).all()
    g = t[t["atributo"] == "gender"]
    assert g["p_bootstrap"].nunique() == 1 and g["hipotesis"].nunique() == 1
    assert t[t["atributo"] == "race"]["hipotesis"].nunique() == 2
    two = A.assign(race=np.where(A["race"] == "tiny", "W", A["race"]))  # race now a binary partition too
    t2 = gr.group_vs_rest(y, yhat, patient, two, attrs=ATTRS, n_boot=100, seed=1)
    assert (t2["n_hipotesis_holm"] == 2).all()


def test_monte_carlo_standard_error_of_the_raw_p():
    y, yhat, patient, A = _data(seed=3)
    t = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=200, seed=1)
    p = t["p_bootstrap"].to_numpy()
    assert np.allclose(t["ee_mc_p"], np.sqrt(p * (1 - p) / 200))


def test_group_ci_uses_the_same_patient_replicates_as_cluster_bootstrap():
    y, yhat, patient, A = _data(seed=5)
    t = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=150, seed=7).set_index(["atributo", "grupo"])
    cb, _ = ca.cluster_bootstrap(y, yhat, patient, A, n_boot=150, seed=7, attrs=ATTRS)
    cb = cb.set_index(["scope", "group"])
    for key in t.index:
        assert t.loc[key, "fnr_grupo_ic_inf"] == pytest.approx(cb.loc[key, "ci_low_fnr"], abs=1e-12)
        assert t.loc[key, "fnr_grupo_ic_sup"] == pytest.approx(cb.loc[key, "ci_high_fnr"], abs=1e-12)


def test_resampling_is_by_patient_not_by_encounter():
    y, yhat, patient, A = _data(seed=2)
    by_pat = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=100, seed=1)
    by_enc = gr.group_vs_rest(y, yhat, np.arange(len(y)), A, attrs=ATTRS, n_boot=100, seed=1)
    assert by_pat["n_pacientes"].iloc[0] == len(np.unique(patient))
    assert not np.allclose(by_pat["ic_inf"], by_enc["ic_inf"])


def test_group_vs_rest_is_deterministic():
    y, yhat, patient, A = _data()
    a = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=100, seed=1)
    b = gr.group_vs_rest(y, yhat, patient, A, attrs=ATTRS, n_boot=100, seed=1)
    pd.testing.assert_frame_equal(a, b)


def test_keys_follow_the_requested_names():
    y, yhat, patient, A = _data()
    t = gr.group_vs_rest(y, yhat, patient, A.assign(race=A["race"].replace("B", "[80-90)")), attrs=ATTRS,
                         n_boot=50, seed=1)
    k = gr.gvr_keys(t, "cap")
    for s in ("diff", "ci_low", "ci_high", "p", "p_holm"):
        assert f"gvr_cap_race_80_90_{s}" in k and f"gvr_cap_gender_Male_{s}" in k
    assert k["gvr_cap_n_groups"] == 4 and k["gvr_cap_n_boot"] == 50
    assert k["gvr_cap_n_holm_lt_005"] == int((t["p_holm"] < 0.05).sum())
    assert k["gvr_cap_n_hypotheses"] == 3
    assert k["gvr_cap_race_80_90_p_mcse"] == pytest.approx(float(t.loc[t["grupo"] == "[80-90)", "ee_mc_p"].iloc[0]))
