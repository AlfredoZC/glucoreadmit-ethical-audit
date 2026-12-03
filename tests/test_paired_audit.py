import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler

from readmit_audit import mitigation as mi
from readmit_audit import paired_audit as pa
from readmit_audit import robustness as ro
from readmit_audit.fairness import equalized_odds_deltas, group_metrics


class _FakeModel:
    def __init__(self, fn):
        self.fn = fn

    def predict_proba(self, X):
        p = np.asarray(self.fn(X), dtype=float)
        return np.column_stack([1 - p, p])


def _data(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    a = rng.choice(["g1", "g2", "g3", "tiny"], size=n, p=[.5, .28, .2, .02])
    y = (rng.random(n) < .3).astype(int)
    patient = rng.integers(0, n // 2, n)
    # baseline misses half of g2's positives; the mitigated arm treats every group alike
    base = np.where(a == "g2", y * (rng.random(n) < .4), y * (rng.random(n) < .8)).astype(int)
    fixed = (y * (rng.random(n) < .8)).astype(int)
    return y, a, patient, base, fixed


# ------------------------------------------------------------------ predictions of mitigation.py
def test_run_mitigations_exposes_the_predictions_behind_its_table():
    rng = np.random.default_rng(0)
    n = 3000
    X = pd.DataFrame({"x1": rng.normal(size=n), "x2": rng.normal(size=n)})
    a = pd.Series(rng.choice(["g1", "g2"], size=n))
    y = pd.Series((rng.random(n) < 1 / (1 + np.exp(2 - X.x1 - X.x2))).astype(int))
    parts = [(X.iloc[s], y.iloc[s], a.iloc[s]) for s in (slice(0, 1000), slice(1000, 2000), slice(2000, n))]
    pre = ColumnTransformer([("n", StandardScaler(), ["x1", "x2"])])
    preds = {}
    t = mi.run_mitigations(*parts[0], *parts[1], *parts[2], pre, fast=True, preds=preds).set_index("method")
    assert list(preds) == list(mi.METHODS)
    for m, yhat in preds.items():
        d = equalized_odds_deltas(group_metrics(parts[2][1], yhat, parts[2][2], n_boot=2))
        assert d["delta_tpr"] == t.loc[m, "delta_tpr"] and d["delta_fpr"] == t.loc[m, "delta_fpr"]


# ------------------------------------------------------------------ paired contrast
def test_paired_point_estimates_match_published_definition_and_ignore_unreliable_group():
    y, a, pat, base, fixed = _data()
    r = pa.paired_contrast(y, {"baseline": base, "m": fixed}, a, pat, n_boot=50, seed=1).iloc[0]
    db, dm = (equalized_odds_deltas(group_metrics(y, h, pd.Series(a), n_boot=2)) for h in (base, fixed))
    assert r["delta_tpr_baseline"] == pytest.approx(db["delta_tpr"], abs=1e-12)
    assert r["delta_tpr_method"] == pytest.approx(dm["delta_tpr"], abs=1e-12)
    assert r["ddtpr"] == pytest.approx(dm["delta_tpr"] - db["delta_tpr"], abs=1e-12)
    assert r["ddfpr"] == pytest.approx(dm["delta_fpr"] - db["delta_fpr"], abs=1e-12)
    assert r["reliable_groups"] == "g1/g2/g3"


def test_paired_interval_is_zero_for_identical_arms_and_detects_direction():
    y, a, pat, base, fixed = _data()
    t = pa.paired_contrast(y, {"baseline": base, "same": base, "better": fixed}, a, pat, n_boot=200, seed=1)
    t = t.set_index("method")
    assert (t.loc["same", ["ddtpr", "ddtpr_ci_low", "ddtpr_ci_high"]] == 0).all()
    assert t.loc["same", "ddtpr_result"] == "includes_zero"
    assert t.loc["better", "ddtpr_ci_high"] < 0 and t.loc["better", "ddtpr_result"] == "smaller_gap"
    back = pa.paired_contrast(y, {"baseline": fixed, "worse": base}, a, pat, n_boot=200, seed=1).iloc[0]
    assert back["ddtpr_ci_low"] > 0 and back["ddtpr_result"] == "larger_gap"
    assert back["ddtpr_ci_low"] == pytest.approx(-t.loc["better", "ddtpr_ci_high"], abs=1e-12)  # same replicates


def test_paired_bootstrap_matches_explicit_patient_resampling():
    y, a, pat, base, fixed = _data(n=1200, seed=3)
    got = pa.paired_contrast(y, {"baseline": base, "m": fixed}, a, pat, n_boot=20, seed=5).iloc[0]
    codes, uniq = pd.factorize(pat)
    rows_of = [np.flatnonzero(codes == i) for i in range(len(uniq))]
    rel = [g for g in np.unique(a) if (a == g).sum() >= 100 and y[a == g].sum() >= 30]
    rng = np.random.default_rng(5)
    d = []
    for _ in range(20):
        ix = np.concatenate([rows_of[i] for i in rng.integers(0, len(uniq), len(uniq))])
        gap = [np.ptp([h[ix][(a[ix] == g) & (y[ix] == 1)].mean() for g in rel]) for h in (base, fixed)]
        d.append(gap[1] - gap[0])
    lo, hi = np.percentile(d, [2.5, 97.5])
    assert got["ddtpr_ci_low"] == pytest.approx(lo, abs=1e-12)
    assert got["ddtpr_ci_high"] == pytest.approx(hi, abs=1e-12)


def test_reproduction_check_raises_when_published_value_differs():
    paired = pd.DataFrame({"attribute": ["race"], "method": ["m"], "delta_tpr_baseline": [.2], "delta_fpr_baseline": [.1],
                           "delta_tpr_method": [.1], "delta_fpr_method": [.3]})
    pub = pd.DataFrame({"attribute": ["race"] * 2, "method": ["baseline", "m"], "delta_tpr": [.2, .1], "delta_fpr": [.1, .3]})
    assert pa.check_reproduction(paired, pub) == 0
    pub.loc[0, "delta_tpr"] += 1e-6
    with pytest.raises(ValueError, match="mitigation.csv"):
        pa.check_reproduction(paired, pub)


def test_paired_keys_report_every_comparison_and_their_number():
    y, a, pat, base, fixed = _data()
    t = pa.paired_contrast(y, {"baseline": base, "same": base, "m": fixed}, a, pat, n_boot=100, seed=1)
    t.insert(0, "attribute", "race")
    k = pa.paired_keys(t)
    assert k["mitigp_n_comparisons"] == 4  # 2 methods x 2 gaps
    assert k["mitigp_race_m_ddtpr"] == t.set_index("method").loc["m", "ddtpr"]
    assert {f"mitigp_race_{m}_{g}{s}" for m in ("same", "m") for g in ("ddtpr", "ddfpr")
            for s in ("", "_ci_low", "_ci_high")} <= set(k)
    assert k["mitigp_n_ci_excludes_zero"] == int((t[["ddtpr_result", "ddfpr_result"]] != "includes_zero").sum().sum())


# ------------------------------------------------------------------ noise / evasion at a fixed cutoff
def test_noise_at_cutoff_splits_flips_and_agrees_with_published_noise_test():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"v": rng.normal(5, 1, 1000)})
    model = _FakeModel(lambda d: 1 / (1 + np.exp(-(d["v"] - 5))))
    y = (rng.random(1000) < model.predict_proba(X)[:, 1]).astype(int)
    t = pa.noise_at_cutoff(model, X, [0.25, 0.5], 0.75)
    ref = ro.noise_robustness(model, X, y, [0.1, 0.25, 0.5], 0.75).set_index("sigma")
    for _, r in t.iterrows():
        assert r["n_left"] + r["n_entered"] == r["n_flip"]
        assert 100 * r["n_flip"] / r["n"] == pytest.approx(ref.loc[r["sigma"], "flip_pct"], abs=1e-9)
        assert r["n_flagged"] == (model.predict_proba(X)[:, 1] >= 0.75).sum()


def test_robustness_rows_have_counts_and_denominators():
    noise = pd.DataFrame([{"sigma": .5, "n": 100, "n_flagged": 10, "n_flip": 6, "n_left": 2, "n_entered": 4}])
    ev = {"n_flagged_sampled": 10, "flip_pct_1unit": 30.0, "flip_pct_2unit": 40.0, "flip_pct_categorical": 10.0}
    t = pa.robustness_rows("assumed_capacity", .64, noise, ev).set_index(["test", "variant", "measure"])
    assert list(t.loc[("noise", "sigma_0.5", "decision_changed"), ["count", "denominator"]]) == [6, 100]
    assert list(t.loc[("noise", "sigma_0.5", "flagged_lost"), ["count", "denominator"]]) == [2, 10]
    assert list(t.loc[("noise", "sigma_0.5", "unflagged_entered"), ["count", "denominator"]]) == [4, 90]
    assert list(t.loc[("evasion", "1unit", "flagged_evaded"), ["count", "denominator"]]) == [3, 10]
    assert np.allclose(t["pct"], 100 * t["count"] / t["denominator"])
    k = pa.robustness_cap_keys(t.reset_index())
    assert k["noise_cap_flip_n_sigma_0_5"] == 6 and k["noise_cap_flip_pct_sigma_0_5"] == 6.0
    assert k["noise_cap_n_test"] == 100 and k["noise_cap_n_flagged"] == 10
    assert k["noise_cap_left_n_sigma_0_5"] == 2 and k["noise_cap_entered_n_sigma_0_5"] == 4
    assert k["adv_cap_flip_n_1unit"] == 3 and k["adv_cap_flip_pct_1unit"] == 30.0
    assert k["adv_cap_n_flagged_sampled"] == 10


# ------------------------------------------------------------------ figure
def test_capacity_figure_is_6in_300dpi_with_reliable_groups_only(tmp_path):
    from matplotlib.text import Text
    from PIL import Image

    rows = [("race", "Caucasian", True), ("race", "Asian", False), ("gender", "Female", True), ("gender", "Male", True),
            ("age_group", "[50-60)", True)]
    t = pd.DataFrame([{"scope": s, "group": g, "n": 1500, "reliable": r, "fnr": .4, "ci_low_fnr": .3, "ci_high_fnr": .5}
                      for s, g, r in rows])
    path = tmp_path / "f.png"
    fig = pa.plot_fnr_capacity(t, .37, t.assign(fnr=.45), .75, 0.10, path)
    im = Image.open(path)
    assert im.size[0] == 1800 and round(im.info["dpi"][0]) == 300
    texts = [x for x in fig.findobj(Text) if x.get_text().strip()]
    labels = " ".join(x.get_text() for x in texts)
    assert "Blanca" in labels and "Asiática" not in labels
    assert "0.37" in labels and "0.75" in labels
    assert min(x.get_fontsize() for x in texts) >= 9
    assert all(x.get_color() == "black" for x in texts)
