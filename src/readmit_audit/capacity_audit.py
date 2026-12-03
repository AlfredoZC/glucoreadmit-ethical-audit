"""Disclosure and operating-point evidence for the ethical audit (Task 13).

1. Operating point at the ASSUMED review capacity (rank test patients by the audited model's score and
   flag the top share) with a sensitivity table (5, 10, 20, 30, 40 %).
   The 10 % capacity (cfg_capacity_pct) is an ASSUMPTION of this project, not hospital data.
2. Disclosure metrics: trivial Brier, missing-data shares in the raw data, race leakage of the logistic regression.
3. Absolute counts next to the percentages used for people (k-anonymity, counterfactual, noise, evasion, abstention).
4. Patient-level (cluster) bootstrap of the FNR (resampling patient_nbr), at the audited Youden threshold and at the
   assumed capacity; encounter-level CIs elsewhere stay as they are.
4b. Cutoff FIXED on the validation split (score quantile that flags 10 % there) applied to the test split, and the
   per-group impact per 1 000 at the assumed capacity.
5. Out-of-distribution evidence with CALIBRATED probabilities.
"""
from __future__ import annotations

import json
import re

import joblib
import numpy as np
import pandas as pd

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.extra_audit import ATTRS, impact_per_1000, impact_table
from readmit_audit.fairness import MIN_N, MIN_POS, N_BOOT_FAIRNESS, equalized_odds_deltas, group_metrics

CAPACITIES = (0.05, 0.10, 0.20, 0.30, 0.40)
ASSUMPTION = ("supuesto del proyecto: la capacidad de llamadas es un porcentaje asumido, "
              "no son datos hospitalarios")
MISSING_COLS = ["medical_specialty", "payer_code", "race", "weight"]
N_BOOT_CLUSTER = 1000


# ---------------------------------------------------------------- 1. operating point at capacity
def capacity_flags(p, capacity_pct: float) -> np.ndarray:
    """Flag the top round(capacity_pct * n) scores; ties broken by position (deterministic)."""
    p = np.asarray(p, dtype=float)
    k = int(round(capacity_pct * len(p)))
    order = np.lexsort((np.arange(len(p)), -p))
    flag = np.zeros(len(p), bool)
    flag[order[:k]] = True
    return flag


def _group_rows(y, flag, A: pd.DataFrame, cap: float, n_boot: int, seed: int):
    rows, deltas = [], {}
    frames = {"overall": group_metrics(y, flag, pd.Series(["all"] * len(y)), n_boot=n_boot, seed=seed)}
    for attr in ATTRS:
        fr = group_metrics(y, flag, A[attr], n_boot=n_boot, seed=seed)
        frames[attr] = fr.sort_index() if attr == "age_group" else fr
        d = equalized_odds_deltas(fr)
        deltas[f"delta_tpr_{ATTRS[attr]}"], deltas[f"delta_fpr_{ATTRS[attr]}"] = d["delta_tpr"], d["delta_fpr"]
    for scope, fr in frames.items():
        for g, r in fr.iterrows():
            rows.append({"capacity_pct": cap, "assumption": ASSUMPTION, "scope": scope, "group": g,
                         "n": int(r["n"]), "n_pos": int(r["n_pos"]), "reliable": bool(r["reliable"]),
                         "selection_rate": r["selection_rate"], "tpr": r["tpr"], "fnr": r["fnr"],
                         "ci_low_fnr": r["ci_low_fnr"], "ci_high_fnr": r["ci_high_fnr"],
                         "fpr": r["fpr"], "ppv": r["ppv"]})
    return pd.DataFrame(rows), deltas, frames


def operating_point(y, p, capacity_pct: float, A: pd.DataFrame, n_boot: int = N_BOOT_FAIRNESS, seed: int = SEED):
    """Rank by score, flag the top capacity_pct, report per 1 000 discharges and FNR (bootstrap CI) by group.

    capacity_pct is an assumption of the project, not hospital data. Returns (summary dict, group DataFrame).
    """
    y = np.asarray(y).astype(int)
    p = np.asarray(p, dtype=float)
    flag = capacity_flags(p, capacity_pct)
    imp = impact_per_1000(y, flag)
    tp = int(((y == 1) & flag).sum())
    npos = int(y.sum())
    groups, deltas, frames = _group_rows(y, flag, A, capacity_pct, n_boot, seed)
    s = {"capacity_pct": capacity_pct, "n_test": int(len(y)), "n_flagged": int(flag.sum()), "n_detected": tp,
         "readmissions_per1000": imp["readmissions"], "detected_per1000": imp["detected"],
         "missed_per1000": imp["missed"], "flagged_per1000": imp["flagged"],
         "false_positives_per1000": imp["false_positives"], "calls_per_detected": imp["calls_per_detected"],
         "recall": tp / npos if npos else float("nan"), "ppv": tp / int(flag.sum()) if flag.any() else float("nan"),
         "fnr": 1 - tp / npos if npos else float("nan"), "score_cutoff": float(p[flag].min()) if flag.any() else float("nan"),
         **deltas}
    for g in ("Male", "Female"):
        fr = frames["gender"]
        s[f"fnr_{g}"] = float(fr.loc[g, "fnr"]) if g in fr.index else float("nan")
    return s, groups


def sensitivity(y, p, A: pd.DataFrame, capacities=CAPACITIES, n_boot: int = N_BOOT_FAIRNESS, seed: int = SEED):
    """operating_point for several capacities; returns (one row per capacity, all group rows)."""
    rows, groups = [], []
    for c in capacities:
        s, g = operating_point(y, p, c, A, n_boot=n_boot, seed=seed)
        s["assumption"] = ASSUMPTION
        rows.append(s)
        groups.append(g)
    return pd.DataFrame(rows), pd.concat(groups, ignore_index=True)


def fnr_ci_keys(groups: pd.DataFrame, prefix: str) -> dict:
    """metrics keys {prefix}_fnr_{scope}_{group}[_ci_low|_ci_high] for RELIABLE groups (overall excluded)."""
    out = {}
    for _, r in groups[(groups.scope != "overall") & groups.reliable].iterrows():
        k = f"{prefix}_fnr_{r['scope']}_{_safe(r['group'])}"
        out[k], out[k + "_ci_low"], out[k + "_ci_high"] = float(r["fnr"]), float(r["ci_low_fnr"]), float(r["ci_high_fnr"])
    return out


# ---------------------------------------------------------------- 2. disclosure helpers
def brier_trivial(y) -> float:
    """Brier score of the constant predictor (the base rate of y)."""
    y = np.asarray(y, dtype=float)
    return float(np.mean((y - y.mean()) ** 2))


def missing_counts(raw: pd.DataFrame, cols=MISSING_COLS) -> dict:
    """Missing count and % per column in the RAW data ('?' or NaN)."""
    out = {"missing_n_raw": int(len(raw))}
    for c in cols:
        miss = raw[c].isna() | (raw[c].astype(str) == "?")
        out[f"missing_n_{c}"] = int(miss.sum())
        out[f"missing_pct_{c}"] = float(miss.mean() * 100)
    return out


# ---------------------------------------------------------------- 3. absolute counts
def kanon_counts(df: pd.DataFrame, quasi_ids: list[str]) -> dict:
    """Same grouping as privacy.k_anonymity, but counts: n rows, n with k == 1, n with k < 5."""
    k = df.groupby(quasi_ids, dropna=False, observed=True)[quasi_ids[0]].transform("size")
    return {"n": int(len(df)), "n_unique": int((k == 1).sum()), "n_k_lt_5": int((k < 5).sum())}


def count_from_pct(pct: float, n: int, tol: float = 0.01) -> int:
    """Absolute count behind a percentage of n; raises if pct*n/100 is not (close to) an integer."""
    x = pct * n / 100.0
    r = round(x)
    if abs(x - r) > tol:
        raise ValueError(f"{pct}% of {n} = {x} is not a whole count")
    return int(r)


# ---------------------------------------------------------------- 4. cluster (patient-level) bootstrap
def _safe(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", str(s)).strip("_")


def cluster_bootstrap(y, yhat, patient, A: pd.DataFrame, n_boot: int = N_BOOT_CLUSTER, seed: int = SEED,
                      attrs=ATTRS):
    """FNR by group with a percentile bootstrap that resamples PATIENTS (all their encounters together).

    Also returns the paired FNR gap Male - Female (same replicate for both groups).
    Returns (group DataFrame, gap dict). Point estimates are the usual encounter-level FNR.
    """
    y, yhat = np.asarray(y).astype(int), np.asarray(yhat).astype(int)
    pid, uniq = pd.factorize(np.asarray(patient))
    P = len(uniq)
    pos, tp = y == 1, (y == 1) & (yhat == 1)
    keys, pos_cols, tp_cols, meta = [], [], [], []
    for attr in attrs:
        a = np.asarray(A[attr])
        for g in sorted(pd.unique(a)):
            m = a == g
            keys.append((attr, g))
            pos_cols.append(np.bincount(pid[m & pos], minlength=P))
            tp_cols.append(np.bincount(pid[m & tp], minlength=P))
            meta.append((int(m.sum()), int((m & pos).sum()), int(len(np.unique(pid[m])))))
    PM, TM = np.column_stack(pos_cols).astype(float), np.column_stack(tp_cols).astype(float)
    rng = np.random.default_rng(seed)
    fnr_b = np.empty((n_boot, len(keys)))
    for b in range(n_boot):
        w = np.bincount(rng.integers(0, P, P), minlength=P).astype(float)
        pos_b, tp_b = w @ PM, w @ TM
        with np.errstate(invalid="ignore", divide="ignore"):
            fnr_b[b] = np.where(pos_b > 0, 1 - tp_b / pos_b, np.nan)
    pt = 1 - TM.sum(axis=0) / PM.sum(axis=0)
    rows = []
    for j, ((attr, g), (n, npos, npat)) in enumerate(zip(keys, meta)):
        lo, hi = np.nanpercentile(fnr_b[:, j], [2.5, 97.5]) if np.isfinite(fnr_b[:, j]).any() else (np.nan, np.nan)
        rows.append({"scope": attr, "group": g, "n": n, "n_pos": npos, "n_patients": npat,
                     "reliable": bool(n >= MIN_N and npos >= MIN_POS), "fnr": float(pt[j]),
                     "ci_low_fnr": float(lo), "ci_high_fnr": float(hi)})
    gap = {"n_patients": int(P), "n_boot": int(n_boot), "gap": float("nan"), "ci_low": float("nan"),
           "ci_high": float("nan")}
    if ("gender", "Male") in keys and ("gender", "Female") in keys:
        i, k = keys.index(("gender", "Male")), keys.index(("gender", "Female"))
        d = fnr_b[:, i] - fnr_b[:, k]
        lo, hi = np.nanpercentile(d, [2.5, 97.5])
        gap.update(gap=float(pt[i] - pt[k]), ci_low=float(lo), ci_high=float(hi))
    return pd.DataFrame(rows), gap


def cluster_bootstrap_capacity(y, p, patient, A: pd.DataFrame, capacity_pct: float, n_boot: int = N_BOOT_CLUSTER,
                               seed: int = SEED):
    """Same patient-level bootstrap as cluster_bootstrap, on the flags at the ASSUMED capacity.

    The flags stay FIXED at the cutoff observed in the test split (top capacity_pct of the test scores); each
    replicate resamples patients but does NOT re-rank the scores, so the cutoff uncertainty is not included.
    Adds an 'overall' row. Returns (group DataFrame, Male - Female gap dict).
    """
    flag = capacity_flags(p, capacity_pct).astype(int)
    A2 = A.assign(_overall="all")
    groups, gap = cluster_bootstrap(y, flag, patient, A2, n_boot=n_boot, seed=seed, attrs={**ATTRS, "_overall": "overall"})
    groups["scope"] = groups["scope"].replace("_overall", "overall")
    groups = pd.concat([groups[groups.scope == "overall"], groups[groups.scope != "overall"]], ignore_index=True)
    return groups, gap


def cluster_cap_keys(groups: pd.DataFrame, gap: dict) -> dict:
    """metrics keys cluster_cap_* : overall + reliable groups with CI, the gender gap and its CI."""
    out = {"cluster_cap_n_patients_test": gap["n_patients"], "cluster_cap_n_boot": gap["n_boot"],
           "cluster_cap_fnr_gap_gender": gap["gap"], "cluster_cap_fnr_gap_gender_ci_low": gap["ci_low"],
           "cluster_cap_fnr_gap_gender_ci_high": gap["ci_high"]}
    for _, r in groups[(groups.scope == "overall") | groups.reliable].iterrows():
        k = "cluster_cap_fnr_overall" if r["scope"] == "overall" else f"cluster_cap_fnr_{r['scope']}_{_safe(r['group'])}"
        out[k], out[k + "_ci_low"], out[k + "_ci_high"] = float(r["fnr"]), float(r["ci_low_fnr"]), float(r["ci_high_fnr"])
    return out


# ---------------------------------------------------------------- 4b. cutoff fixed on validation, group impact
def fixed_cutoff_summary(p_val, y_te, p_te, share: float = 0.10) -> dict:
    """Cutoff chosen ONLY on validation scores (the share-th top quantile there), applied to the test split.

    Tells what share of future discharges a rule fixed in advance would flag, without ranking future patients.
    """
    p_val, p_te, y_te = np.asarray(p_val, float), np.asarray(p_te, float), np.asarray(y_te).astype(int)
    k = max(1, int(round(share * len(p_val))))
    cut = float(np.sort(p_val)[::-1][k - 1])
    flag = p_te >= cut
    imp = impact_per_1000(y_te, flag)
    return {"capval_share_val": float(share), "capval_n_val": int(len(p_val)), "capval_cutoff": cut,
            "capval_flagged_share_val": float((p_val >= cut).mean()), "capval_flagged_share_test": float(flag.mean()),
            "capval_n_flagged_test": int(flag.sum()), "capval_detected_per1000": imp["detected"],
            "capval_missed_per1000": imp["missed"], "capval_false_positives_per1000": imp["false_positives"],
            "capval_flagged_per1000": imp["flagged"]}


def impact_capacity_groups(y, p, A: pd.DataFrame, capacity_pct: float) -> pd.DataFrame:
    """extra_audit.impact_table with the flags at the assumed capacity (per 1 000 of EACH group's own discharges)."""
    tab = impact_table(y, capacity_flags(p, capacity_pct).astype(int), A)
    tab.insert(0, "capacity_pct", capacity_pct)
    tab["assumption"] = ASSUMPTION
    return tab


def impact_cap_keys(tab: pd.DataFrame) -> dict:
    """metrics keys impact_cap_{missed,false_positives}_per1000_{overall|age_<band>|race_<group>}."""
    out = {}
    for _, r in tab.iterrows():
        if r["scope"] == "overall":
            suf = "overall"
        elif r["scope"] == "age_band":
            suf = "age_" + r["group"].replace("<", "lt").replace(">=", "ge").replace("-", "_")
        else:
            suf = f"race_{_safe(r['group'])}"
        for m in ("missed", "false_positives"):
            out[f"impact_cap_{m}_per1000_{suf}"] = float(r[m])
    return out


# ---------------------------------------------------------------- 5. OOD with calibrated probabilities
def ood_calibrated_summary(pc_id, pc_ood, s_id, s_ood, s_thr: float) -> dict:
    """Mean calibrated probability, % flagged by the IsolationForest (score > train 95th pct) and % confident.

    'Detected' = share of OOD rows flagged by the IsolationForest (same quantity as pct_flagged_ood).
    """
    pc_id, pc_ood = np.asarray(pc_id), np.asarray(pc_ood)
    s_id, s_ood = np.asarray(s_id), np.asarray(s_ood)
    conf = lambda p: float(((p < 0.05) | (p > 0.95)).mean() * 100)  # noqa: E731
    f_id, f_ood = float((s_id > s_thr).mean() * 100), float((s_ood > s_thr).mean() * 100)
    return {"ood_cal_n": int(len(pc_id)), "ood_cal_mean_prob_id": float(pc_id.mean()),
            "ood_cal_mean_prob_ood": float(pc_ood.mean()), "ood_cal_pct_flagged_id": f_id,
            "ood_cal_pct_flagged_ood": f_ood, "ood_cal_pct_detected_ood": f_ood,
            "ood_cal_n_flagged_id": int((s_id > s_thr).sum()), "ood_cal_n_flagged_ood": int((s_ood > s_thr).sum()),
            "ood_cal_pct_confident_id": conf(pc_id), "ood_cal_pct_confident_ood": conf(pc_ood)}


# ---------------------------------------------------------------- main
def main(seed: int = SEED) -> dict:
    from threadpoolctl import threadpool_limits

    from readmit_audit.data import load_raw
    from readmit_audit.explain import counterfactual_test
    from readmit_audit.preprocess import build_preprocessor, clean, split_xya
    from readmit_audit.privacy import QI_SETS
    from readmit_audit.proxies import RACE_PAIR, race_leakage_auc
    from readmit_audit.results import update_metrics
    from readmit_audit.robustness import NOISE_SIGMAS, noise_robustness, numeric_raw_cols, ood_sample_size, ood_scores

    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    name = metrics["audited_model"]
    thr = metrics[f"{name}_threshold"]
    cap = float(metrics["cfg_capacity_pct"])
    cache, tables = RESULTS / "cache", RESULTS / "tables"
    tables.mkdir(parents=True, exist_ok=True)

    raw = load_raw(DATA_RAW / CSV_NAME)
    df = clean(raw)
    X, y, A = split_xya(df)
    idx = joblib.load(cache / "split_idx.joblib")
    Xtr, Xva, Xte = X.loc[idx["train"]], X.loc[idx["val"]], X.loc[idx["test"]]
    yte, Ate = y.loc[idx["test"]], A.loc[idx["test"]]
    pat_te = df.loc[idx["test"], "patient_nbr"]
    model = joblib.load(cache / f"{name}.joblib")
    out: dict = {"cap_assumption": ASSUMPTION}
    checks: list[float] = []

    with threadpool_limits(limits=1):
        p_te = model.predict_proba(Xte)[:, 1]
        yhat = (p_te >= thr).astype(int)
        n_te = len(yte)

        # 1. capacity operating point + sensitivity -------------------------------------------
        s, groups = operating_point(yte, p_te, cap, Ate, n_boot=N_BOOT_FAIRNESS, seed=seed)
        sens, sens_groups = sensitivity(yte, p_te, Ate, CAPACITIES, n_boot=N_BOOT_FAIRNESS, seed=seed)
        sens_groups.to_csv(tables / "capacity_operating_point.csv", index=False)
        sens.to_csv(tables / "capacity_sensitivity.csv", index=False)
        for k, v in s.items():
            if k != "capacity_pct":
                out[f"cap_{k}"] = v
        out["cap_capacity_pct"] = cap
        out.update(fnr_ci_keys(groups, "cap"))
        for _, r in sens.iterrows():
            t = int(round(r["capacity_pct"] * 100))
            for k in ("detected_per1000", "missed_per1000", "false_positives_per1000", "recall", "ppv", "fnr",
                      "fnr_Male", "fnr_Female", "delta_tpr_race", "delta_tpr_gender", "delta_tpr_age"):
                out[f"cap_sens{t}_{k}"] = float(r[k])

        # 2. disclosure metrics ---------------------------------------------------------------
        out["brier_trivial"] = brier_trivial(yte)
        out["brier_trivial_train_rate"] = float(np.mean((yte.to_numpy() - y.loc[idx["train"]].mean()) ** 2))
        out.update(missing_counts(raw))
        from sklearn.linear_model import LogisticRegression

        m = A["race"].isin(RACE_PAIR)
        Xr = X[m]
        out["race_leakage_auc_logreg"] = race_leakage_auc(
            Xr, A.loc[m, "race"], build_preprocessor(Xr), seed, df.loc[m, "patient_nbr"],
            estimator=LogisticRegression(max_iter=2000))

        # 3. absolute counts ------------------------------------------------------------------
        one = df.drop_duplicates("patient_nbr", keep="first")
        for qn, qi in QI_SETS.items():
            c = kanon_counts(one, qi)
            out[f"kanon_{qn}_n_unique"], out[f"kanon_{qn}_n_k_lt_5"], out["kanon_n_patients"] = (
                c["n_unique"], c["n_k_lt_5"], c["n"])
            checks += [abs(c["n_unique"] / c["n"] * 100 - metrics[f"kanon_{qn}_pct_unique"]),
                       abs(c["n_k_lt_5"] / c["n"] * 100 - metrics[f"kanon_{qn}_pct_k_lt_5"])]
        cf_p = counterfactual_test(model, Xte, "payer_code", ["MC", "MD", "SP", "Missing"], thr)
        cf_a = counterfactual_test(model, Xte, "admission_source_id", [1, 7], thr)
        out["cf_n_test"] = n_te
        out["cf_payer_flip_n_max"] = count_from_pct(float(cf_p["flip_pct"].max()), n_te)
        out["cf_admission_flip_n"] = count_from_pct(float(cf_a["flip_pct"].max()), n_te)
        checks += [abs(cf_p["flip_pct"].max() - metrics["cf_payer_flip_pct_max"]),
                   abs(cf_a["flip_pct"].max() - metrics["cf_admission_flip_pct"])]
        nz = noise_robustness(model, Xte, yte, NOISE_SIGMAS, thr)
        out["noise_n_test"] = n_te
        for _, r in nz.iterrows():
            out[f"noise_flip_n_sigma_{str(r['sigma']).replace('.', '_')}"] = count_from_pct(float(r["flip_pct"]), n_te)
        checks.append(abs(float(nz[nz.sigma == 0.5].iloc[0]["flip_pct"]) - metrics["noise_flip_pct_sigma_0_5"]))
        n_fl = int(yhat.sum())
        out["adv_n_flagged_total"] = n_fl
        for k in ("1unit", "2unit", "categorical"):
            out[f"adv_flip_n_{k}"] = count_from_pct(metrics[f"adv_flip_pct_{k}"], metrics["adv_n_flagged_sampled"])
        out["abstention_n_total"] = n_te
        out["abstention_n_escalated"] = count_from_pct(metrics["abstention_pct_escalated"], n_te)
        out["abstention_cap10_n_escalated"] = count_from_pct(metrics["abstention_cap10_pct_escalated"], n_te)

        # 4. patient-level bootstrap at the audited threshold ---------------------------------
        cg, gap = cluster_bootstrap(yte, yhat, pat_te, Ate, n_boot=N_BOOT_CLUSTER, seed=seed)
        cg.to_csv(tables / "cluster_bootstrap_fnr.csv", index=False)
        _, gap_enc = cluster_bootstrap(yte, yhat, np.arange(n_te), Ate, n_boot=N_BOOT_CLUSTER, seed=seed)
        out.update({"cluster_n_patients_test": gap["n_patients"], "cluster_n_boot": gap["n_boot"],
                    "cluster_fnr_gap_gender": gap["gap"], "cluster_fnr_gap_gender_ci_low": gap["ci_low"],
                    "cluster_fnr_gap_gender_ci_high": gap["ci_high"], "cluster_enc_fnr_gap_gender_ci_low": gap_enc["ci_low"],
                    "cluster_enc_fnr_gap_gender_ci_high": gap_enc["ci_high"]})
        for _, r in cg[cg.reliable].iterrows():
            k = f"cluster_fnr_{r['scope']}_{_safe(r['group'])}"
            out[k], out[k + "_ci_low"], out[k + "_ci_high"] = r["fnr"], r["ci_low_fnr"], r["ci_high_fnr"]
        checks.append(abs(gap["gap"] - metrics["fair_gender_delta_tpr"]))

        # 4b. same bootstrap on the flags at the assumed capacity; cutoff fixed on validation; group impact ----
        cgc, gapc = cluster_bootstrap_capacity(yte, p_te, pat_te, Ate, cap, n_boot=N_BOOT_CLUSTER, seed=seed)
        cgc.to_csv(tables / "cluster_bootstrap_fnr_capacity.csv", index=False)
        out.update(cluster_cap_keys(cgc, gapc))
        out.update(fixed_cutoff_summary(model.predict_proba(Xva)[:, 1], yte, p_te, cap))
        itab = impact_capacity_groups(yte, p_te, Ate, cap)
        itab.to_csv(tables / "impact_capacity_groups.csv", index=False)
        out.update(impact_cap_keys(itab))

        # 5. OOD with calibrated probabilities (same draw as robustness stage) ----------------
        cal = joblib.load(cache / f"{name}_calibrated.joblib")
        pre = model.named_steps["pre"]
        rng = np.random.default_rng(SEED)
        n_ood = ood_sample_size(n_te)
        sel = rng.choice(n_te, n_ood, replace=False)
        X_id = Xte.iloc[sel]
        X_ood = X_id.copy()
        from readmit_audit.robustness import OOD_FACTOR

        for c in numeric_raw_cols(X):
            X_ood[c] = X_ood[c] * OOD_FACTOR
        (s_id, s_ood), s_thr = ood_scores(pre.transform(Xtr), pre.transform(X_id), pre.transform(X_ood), n_jobs=1)
        pc_id, pc_ood = cal.predict_proba(X_id)[:, 1], cal.predict_proba(X_ood)[:, 1]
        out.update(ood_calibrated_summary(pc_id, pc_ood, s_id, s_ood, s_thr))
        out["ood_cal_check_raw_mean_diff"] = float(
            model.predict_proba(X_ood)[:, 1].mean() - metrics["ood_mean_prob"])
        checks.append(abs(out["ood_cal_check_raw_mean_diff"]))

    out["counts_check_max_abs_diff"] = float(max(checks))
    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
