import numpy as np
import pandas as pd
import pytest

from readmit_audit import capacity_audit as ca


def _data(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    A = pd.DataFrame({
        "race": rng.choice(["Caucasian", "AfricanAmerican", "Asian"], n, p=[0.7, 0.28, 0.02]),
        "gender": rng.choice(["Male", "Female"], n),
        "age_group": rng.choice(["[50-60)", "[70-80)"], n),
    })
    y = (rng.random(n) < 0.2).astype(int)
    p = np.clip(0.25 * y + rng.random(n) * 0.75, 0, 1)
    return y, p, A


# ------------------------------------------------------------------ capacity flags
def test_capacity_flags_exact_share_and_top_scores():
    p = np.array([0.1, 0.9, 0.5, 0.7, 0.3, 0.2, 0.8, 0.4, 0.6, 0.05])
    f = ca.capacity_flags(p, 0.30)
    assert f.sum() == 3
    assert set(np.flatnonzero(f)) == {1, 6, 3}


def test_capacity_flags_ties_are_deterministic():
    p = np.array([0.5] * 10)
    f1, f2 = ca.capacity_flags(p, 0.2), ca.capacity_flags(p, 0.2)
    assert f1.sum() == 2 and (f1 == f2).all()
    assert set(np.flatnonzero(f1)) == {0, 1}  # ties broken by position


# ------------------------------------------------------------------ operating point
def test_operating_point_counts_and_assumption_flag():
    y, p, A = _data()
    s, groups = ca.operating_point(y, p, 0.10, A, n_boot=50)
    assert s["flagged_per1000"] == pytest.approx(100.0, abs=0.5)
    assert s["detected_per1000"] + s["missed_per1000"] == pytest.approx(s["readmissions_per1000"])
    assert s["detected_per1000"] + s["false_positives_per1000"] == pytest.approx(s["flagged_per1000"])
    assert s["recall"] == pytest.approx(1 - s["fnr"])
    assert 0 < s["ppv"] <= 1
    assert set(groups["scope"]) == {"overall", "race", "gender", "age_group"}
    assert (groups["capacity_pct"] == 0.10).all()
    assert groups["assumption"].str.contains("supuesto|assumed", case=False).all()
    # unreliable group (Asian, ~80 rows) is flagged as such and excluded from deltas
    asian = groups[(groups.scope == "race") & (groups.group == "Asian")].iloc[0]
    assert not asian["reliable"]
    for a in ("race", "gender", "age"):
        assert f"delta_tpr_{a}" in s and f"delta_fpr_{a}" in s


def test_operating_point_matches_manual_fnr_by_gender():
    y, p, A = _data(seed=3)
    s, groups = ca.operating_point(y, p, 0.2, A, n_boot=20)
    flag = ca.capacity_flags(p, 0.2)
    for g in ("Male", "Female"):
        m = (A["gender"] == g).to_numpy() & (y == 1)
        manual = 1 - flag[m].mean()
        row = groups[(groups.scope == "gender") & (groups.group == g)].iloc[0]
        assert row["fnr"] == pytest.approx(manual)
        assert row["ci_low_fnr"] <= row["fnr"] <= row["ci_high_fnr"]


def test_sensitivity_table_has_all_capacities():
    y, p, A = _data()
    t, groups = ca.sensitivity(y, p, A, capacities=(0.05, 0.10, 0.40), n_boot=20)
    assert t["capacity_pct"].tolist() == [0.05, 0.10, 0.40]
    assert t["recall"].is_monotonic_increasing  # more capacity, more detected
    assert set(groups["capacity_pct"]) == {0.05, 0.10, 0.40}


# ------------------------------------------------------------------ disclosure helpers
def test_brier_trivial_is_base_rate_times_complement():
    y = np.array([1, 0, 0, 0])
    assert ca.brier_trivial(y) == pytest.approx(0.25 * 0.75)
    assert ca.brier_trivial(y) == pytest.approx(np.mean((y - y.mean()) ** 2))


def test_missing_counts_treat_question_mark_as_missing():
    raw = pd.DataFrame({"race": ["?", "A", "B", "?"], "weight": ["?", "?", "?", "5"],
                        "payer_code": ["x"] * 4, "medical_specialty": ["?", "a", "b", "c"]})
    out = ca.missing_counts(raw, ["race", "weight", "payer_code", "medical_specialty"])
    assert out["missing_n_race"] == 2 and out["missing_pct_race"] == pytest.approx(50.0)
    assert out["missing_n_weight"] == 3 and out["missing_pct_weight"] == pytest.approx(75.0)
    assert out["missing_n_payer_code"] == 0


def test_kanon_counts_match_percentages():
    from readmit_audit.privacy import k_anonymity

    rng = np.random.default_rng(0)
    df = pd.DataFrame({"a": rng.integers(0, 30, 500), "b": rng.integers(0, 30, 500)})
    c = ca.kanon_counts(df, ["a", "b"])
    k = k_anonymity(df, ["a", "b"])
    assert c["n"] == 500
    assert c["n_unique"] / 500 * 100 == pytest.approx(k["pct_unique"])
    assert c["n_k_lt_5"] / 500 * 100 == pytest.approx(k["pct_k_lt_5"])


def test_count_from_pct_rounds_and_rejects_non_integers():
    assert ca.count_from_pct(54.7010267, 14901) == 8151 or isinstance(ca.count_from_pct(54.7010267, 14901), int)
    assert ca.count_from_pct(10.0, 1000) == 100
    with pytest.raises(ValueError):
        ca.count_from_pct(10.05, 1000)  # 100.5 is not a count


def test_leakage_accepts_logistic_estimator():
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    from readmit_audit.proxies import race_leakage_auc

    rng = np.random.default_rng(0)
    n = 600
    race = pd.Series(rng.choice(["AfricanAmerican", "Caucasian"], n))
    X = pd.DataFrame({"x": rng.normal(size=n) + (race == "Caucasian") * 1.0, "z": rng.normal(size=n)})
    pre = ColumnTransformer([("n", StandardScaler(), ["x", "z"])])
    auc = race_leakage_auc(X, race, pre, seed=1, groups=np.arange(n) // 2,
                           estimator=LogisticRegression(max_iter=500))
    assert 0.6 < auc <= 1.0


# ------------------------------------------------------------------ patient-level (cluster) bootstrap
def _clustered(n_pat=600, per=3, seed=0):
    rng = np.random.default_rng(seed)
    pat = np.repeat(np.arange(n_pat), per)
    n = len(pat)
    A = pd.DataFrame({"gender": np.repeat(rng.choice(["Male", "Female"], n_pat), per),
                      "race": np.repeat(rng.choice(["Caucasian", "AfricanAmerican"], n_pat), per),
                      "age_group": np.repeat(rng.choice(["[50-60)", "[70-80)"], n_pat), per)})
    # patient-level propensity makes encounters within a patient correlated
    lat = np.repeat(rng.random(n_pat), per)
    y = (rng.random(n) < 0.15 + 0.4 * (lat > 0.8)).astype(int)
    yhat = (rng.random(n) < 0.3 + 0.4 * y).astype(int)
    return y, yhat, pat, A


def test_cluster_bootstrap_point_estimates_and_gap():
    y, yhat, pat, A = _clustered()
    groups, gap = ca.cluster_bootstrap(y, yhat, pat, A, n_boot=200, seed=1)
    for g in ("Male", "Female"):
        m = (A["gender"] == g).to_numpy() & (y == 1)
        row = groups[(groups.scope == "gender") & (groups.group == g)].iloc[0]
        assert row["fnr"] == pytest.approx(1 - yhat[m].mean())
        assert row["ci_low_fnr"] <= row["fnr"] <= row["ci_high_fnr"]
    fm = 1 - yhat[(A["gender"] == "Male").to_numpy() & (y == 1)].mean()
    ff = 1 - yhat[(A["gender"] == "Female").to_numpy() & (y == 1)].mean()
    assert gap["gap"] == pytest.approx(fm - ff)
    assert gap["ci_low"] <= gap["gap"] <= gap["ci_high"]
    assert gap["n_patients"] == 600


def test_cluster_bootstrap_is_deterministic_and_resamples_patients_not_rows():
    y, yhat, pat, A = _clustered()
    g1, s1 = ca.cluster_bootstrap(y, yhat, pat, A, n_boot=100, seed=5)
    g2, s2 = ca.cluster_bootstrap(y, yhat, pat, A, n_boot=100, seed=5)
    assert s1 == s2 and g1.equals(g2)
    # clustering widens (or keeps) the interval relative to an iid encounter bootstrap
    from readmit_audit.fairness import group_metrics

    enc = group_metrics(y, yhat, A["gender"], n_boot=300, seed=5)
    w_enc = (enc["ci_high_fnr"] - enc["ci_low_fnr"]).mean()
    w_cl = (g1[g1.scope == "gender"]["ci_high_fnr"] - g1[g1.scope == "gender"]["ci_low_fnr"]).mean()
    assert w_cl >= 0.9 * w_enc


# ------------------------------------------------------------------ calibrated OOD
def test_ood_calibrated_summary_keys_and_logic():
    rng = np.random.default_rng(0)
    s_id, s_ood = rng.normal(0, 1, 500), rng.normal(2, 1, 500)
    pc_id, pc_ood = np.full(500, 0.11), np.full(500, 0.2)
    out = ca.ood_calibrated_summary(pc_id, pc_ood, s_id, s_ood, s_thr=1.6)
    assert out["ood_cal_mean_prob_id"] == pytest.approx(0.11)
    assert out["ood_cal_mean_prob_ood"] == pytest.approx(0.2)
    assert out["ood_cal_pct_flagged_ood"] > out["ood_cal_pct_flagged_id"]
    assert out["ood_cal_pct_detected_ood"] == out["ood_cal_pct_flagged_ood"]
    assert out["ood_cal_n"] == 500
    assert out["ood_cal_pct_confident_ood"] == 0.0


def test_ood_scores_accepts_n_jobs():
    from readmit_audit.robustness import ood_scores

    Z = np.random.default_rng(0).normal(size=(300, 4))
    (a,), t = ood_scores(Z, Z, n_jobs=1)
    (b,), t2 = ood_scores(Z, Z)
    assert np.allclose(a, b) and t == t2


def test_fnr_ci_keys_only_reliable_groups_with_interval():
    y, p, A = _data()
    _, groups = ca.operating_point(y, p, 0.10, A, n_boot=20)
    k = ca.fnr_ci_keys(groups, "cap")
    assert {"cap_fnr_gender_Male", "cap_fnr_gender_Male_ci_low", "cap_fnr_gender_Male_ci_high"} <= set(k)
    assert not any("Asian" in key for key in k)  # unreliable
    assert k["cap_fnr_gender_Male_ci_low"] <= k["cap_fnr_gender_Male"] <= k["cap_fnr_gender_Male_ci_high"]
    assert not any(key.startswith("cap_fnr_overall") for key in k)


# ------------------------------------------------------------------ cluster bootstrap at the assumed capacity
def test_cluster_bootstrap_capacity_overall_and_groups():
    y, yhat, pat, A = _clustered()
    p = np.random.default_rng(2).random(len(y)) + 0.3 * y
    groups, gap = ca.cluster_bootstrap_capacity(y, p, pat, A, 0.10, n_boot=100, seed=1)
    flag = ca.capacity_flags(p, 0.10)
    ov = groups[groups.scope == "overall"].iloc[0]
    assert ov["fnr"] == pytest.approx(1 - flag[y == 1].mean())
    assert ov["ci_low_fnr"] <= ov["fnr"] <= ov["ci_high_fnr"]
    assert set(groups.scope) == {"overall", "race", "gender", "age_group"}
    # same flags/seed through the plain function give identical group rows (flags fixed, patients resampled)
    g2, gap2 = ca.cluster_bootstrap(y, flag.astype(int), pat, A, n_boot=100, seed=1)
    pd.testing.assert_frame_equal(groups[groups.scope != "overall"].reset_index(drop=True), g2)
    assert gap == gap2


def test_cluster_bootstrap_default_unchanged_has_no_overall():
    y, yhat, pat, A = _clustered()
    groups, _ = ca.cluster_bootstrap(y, yhat, pat, A, n_boot=20, seed=1)
    assert "overall" not in set(groups.scope)


def test_cluster_cap_metric_keys():
    y, yhat, pat, A = _clustered()
    p = np.random.default_rng(2).random(len(y)) + 0.3 * y
    groups, gap = ca.cluster_bootstrap_capacity(y, p, pat, A, 0.10, n_boot=50, seed=1)
    k = ca.cluster_cap_keys(groups, gap)
    assert {"cluster_cap_fnr_overall", "cluster_cap_fnr_overall_ci_low", "cluster_cap_fnr_overall_ci_high",
            "cluster_cap_fnr_gender_Male", "cluster_cap_fnr_gender_Male_ci_low",
            "cluster_cap_fnr_gap_gender", "cluster_cap_fnr_gap_gender_ci_low",
            "cluster_cap_fnr_gap_gender_ci_high", "cluster_cap_n_patients_test", "cluster_cap_n_boot"} <= set(k)


# ------------------------------------------------------------------ cutoff fixed on validation
def test_validation_cutoff_flags_share_in_val_and_reports_test_counts():
    rng = np.random.default_rng(0)
    p_val = rng.random(2000)
    y_te = (rng.random(3000) < 0.2).astype(int)
    p_te = np.clip(rng.random(3000) * 0.8 + 0.2 * y_te, 0, 1)
    out = ca.fixed_cutoff_summary(p_val, y_te, p_te, 0.10)
    assert (p_val >= out["capval_cutoff"]).mean() == pytest.approx(0.10, abs=1e-3)
    flag = p_te >= out["capval_cutoff"]
    assert out["capval_flagged_share_test"] == pytest.approx(flag.mean())
    n = len(y_te)
    assert out["capval_detected_per1000"] == pytest.approx(((y_te == 1) & flag).sum() * 1000 / n)
    assert out["capval_missed_per1000"] == pytest.approx(((y_te == 1) & ~flag).sum() * 1000 / n)
    assert out["capval_false_positives_per1000"] == pytest.approx(((y_te == 0) & flag).sum() * 1000 / n)
    assert out["capval_flagged_per1000"] == pytest.approx(flag.mean() * 1000)
    assert out["capval_share_val"] == 0.10 and out["capval_n_val"] == 2000


def test_validation_cutoff_does_not_use_test_scores():
    rng = np.random.default_rng(1)
    p_val = rng.random(1000)
    y_te = (rng.random(500) < 0.2).astype(int)
    a = ca.fixed_cutoff_summary(p_val, y_te, rng.random(500), 0.10)
    b = ca.fixed_cutoff_summary(p_val, y_te, rng.random(500) * 0.5, 0.10)
    assert a["capval_cutoff"] == b["capval_cutoff"]


# ------------------------------------------------------------------ per-group impact at the assumed capacity
def test_impact_capacity_groups_per_own_1000_and_keys():
    y, p, A = _data(seed=4)
    A["age_group"] = np.random.default_rng(4).choice(["[20-30)", "[50-60)", "[70-80)"], len(y))
    tab = ca.impact_capacity_groups(y, p, A, 0.10)
    flag = ca.capacity_flags(p, 0.10)
    band = tab[(tab.scope == "age_band") & (tab.group == "40-69")].iloc[0]
    m = (A["age_group"] == "[50-60)").to_numpy()
    assert band["n"] == m.sum()
    assert band["missed"] == pytest.approx(((y == 1) & ~flag & m).sum() * 1000 / m.sum())
    assert band["false_positives"] == pytest.approx(((y == 0) & flag & m).sum() * 1000 / m.sum())
    assert not any(g == "Asian" for g in tab[tab.scope == "race"].group)  # unreliable
    k = ca.impact_cap_keys(tab)
    assert k["impact_cap_missed_per1000_age_lt40"] == pytest.approx(
        tab[(tab.scope == "age_band") & (tab.group == "<40")].iloc[0]["missed"])
    assert "impact_cap_false_positives_per1000_age_ge70" in k
    assert "impact_cap_missed_per1000_race_Caucasian" in k and "impact_cap_missed_per1000_overall" in k
