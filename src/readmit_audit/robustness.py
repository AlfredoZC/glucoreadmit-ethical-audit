"""Robustness: noise, calibration (isotonic), out-of-distribution detection and human-escalation band."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import brier_score_loss, roc_auc_score

from readmit_audit.config import DATA_RAW, RESULTS, SEED

NOISE_SIGMAS = [0.1, 0.25, 0.5]
OOD_FACTOR = 3.0
OOD_N = 2000
ABSTAIN_WIDTH = 0.05
CAPACITY_PCT = 0.10  # share of cases a human can review


def numeric_raw_cols(X: pd.DataFrame) -> list[str]:
    """Numeric raw columns of X, excluding the id columns that are really categorical codes."""
    from readmit_audit.preprocess import NOMINAL_IDS

    return [c for c in X.select_dtypes("number").columns if c not in NOMINAL_IDS]


def noisy_copy(X: pd.DataFrame, sigma: float, seed: int = SEED) -> pd.DataFrame:
    """X with Gaussian noise (sigma x column std) on the numeric raw columns, clipped at the column minimum."""
    rng = np.random.default_rng(seed)  # same draws per sigma => monotone comparison
    Xn = X.copy()
    for c in numeric_raw_cols(X):
        v = X[c].to_numpy(dtype=float)
        Xn[c] = np.maximum(v + rng.normal(0.0, sigma * v.std(), len(v)), v.min())
    return Xn


def noise_robustness(model, X, y, sigmas, thr: float, seed: int = SEED) -> pd.DataFrame:
    """Gaussian noise (sigma x column std) on numeric raw columns, clipped at the column minimum.

    Reports AUROC and the % of decisions (p >= thr) that flip relative to the clean data.
    """
    p0 = model.predict_proba(X)[:, 1]
    d0 = p0 >= thr
    rows = []
    for s in sigmas:
        p = model.predict_proba(noisy_copy(X, s, seed))[:, 1]
        rows.append({"sigma": s, "auroc": float(roc_auc_score(y, p)),
                     "flip_pct": float(((p >= thr) != d0).mean() * 100)})
    return pd.DataFrame(rows)


def ood_scores(Z_tr, *Zs, seed: int = SEED, n_jobs: int = -1):
    """IsolationForest fit on Z_tr; returns (anomaly scores per Z in Zs, 95th pct of train scores)."""
    f = IsolationForest(n_estimators=200, random_state=seed, n_jobs=n_jobs).fit(Z_tr)
    return [-f.score_samples(Z) for Z in Zs], float(np.percentile(-f.score_samples(Z_tr), 95))


def ood_detection(Z_tr, Z_id, Z_ood, seed: int = SEED) -> float:
    """AUROC for telling OOD rows (positive) from in-distribution rows using -score_samples."""
    (s_id, s_ood), _ = ood_scores(Z_tr, Z_id, Z_ood, seed=seed)
    return float(roc_auc_score(np.r_[np.zeros(len(s_id)), np.ones(len(s_ood))], np.r_[s_id, s_ood]))


def abstention_band(p, thr: float, width: float = ABSTAIN_WIDTH, y=None) -> dict:
    """Escalate to human review when |p - thr| < width. Reports % escalated and AUROC of the rest."""
    p = np.asarray(p)
    esc = np.abs(p - thr) < width
    out = {"pct_escalated": float(esc.mean() * 100)}
    if y is not None:
        y = np.asarray(y)
        out["auroc_all"] = float(roc_auc_score(y, p))
        out["auroc_rest"] = float(roc_auc_score(y[~esc], p[~esc]))
    return out


def abstention_capped(p, thr: float, target_pct: float = CAPACITY_PCT, y=None, tiebreak=None) -> dict:
    """Capacity-based escalation: the target_pct share of cases closest to thr go to a human.

    Isotonic probabilities are step-wise, so many cases tie at |p - thr|; `tiebreak` (a score to
    rank ties by, e.g. |raw_p - raw_thr|) makes the share exact. Returns the implied band
    half-width (in p units), % escalated and (with y) AUROC of the rest.
    """
    p = np.asarray(p)
    dist = np.abs(p - thr)
    tb = np.zeros(len(p)) if tiebreak is None else np.asarray(tiebreak)
    k = int(round(target_pct * len(p)))
    esc = np.zeros(len(p), bool)
    esc[np.lexsort((tb, dist))[:k]] = True
    out = {"halfwidth": float(dist[esc].max()) if k else 0.0, "pct_escalated": float(esc.mean() * 100)}
    if y is not None:
        y = np.asarray(y)
        out["auroc_rest"] = float(roc_auc_score(y[~esc], p[~esc]))
    return out


def calibrated_threshold(p_raw, p_cal, thr: float) -> tuple[float, float]:
    """Threshold on calibrated p that best reproduces the decisions (p_raw >= thr); returns (t, agreement)."""
    target = np.asarray(p_raw) >= thr
    cands = np.unique(p_cal)
    agree = np.array([((p_cal >= t) == target).mean() for t in cands])
    j = int(np.argmax(agree))
    return float(cands[j]), float(agree[j])


def _fit_calibrator(model, X_val, y_val):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.frozen import FrozenEstimator

    return CalibratedClassifierCV(FrozenEstimator(model), method="isotonic").fit(X_val, y_val)


def quantile_calibration(y, p, bins: int = 10) -> pd.DataFrame:
    """Reliability table over equal-frequency bins (stable when probabilities are concentrated)."""
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    d["bin"] = pd.qcut(d["p"].rank(method="first"), bins, labels=False)
    g = d.groupby("bin").agg(mean_predicted=("p", "mean"), observed_rate=("y", "mean"), n=("y", "size"))
    return g.reset_index()


def _plot_reliability(tab_raw, tab_cal, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], ls="--", color="0.6", lw=1, label="Calibración perfecta")
    ax.plot(tab_raw["mean_predicted"], tab_raw["observed_rate"], marker="o", lw=1.6, label="Sin calibrar")
    ax.plot(tab_cal["mean_predicted"], tab_cal["observed_rate"], marker="s", lw=1.6,
            label="Calibrado (isotónica)")
    ax.set_xlabel("Probabilidad predicha")
    ax.set_ylabel("Frecuencia observada")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def calibration_before_after(y, A, p_raw, p_cal) -> pd.DataFrame:
    """Brier and signed calibration gap (mean p - observed rate), overall and per sensitive group."""
    y = np.asarray(y)

    def row(attr, grp, m):
        return {"attribute": attr, "group": grp, "n": int(m.sum()), "base_rate": float(y[m].mean()),
                "gap_raw": float(p_raw[m].mean() - y[m].mean()),
                "gap_calibrated": float(p_cal[m].mean() - y[m].mean()),
                "brier_raw": float(brier_score_loss(y[m], p_raw[m])),
                "brier_calibrated": float(brier_score_loss(y[m], p_cal[m]))}

    rows = [row("overall", "all", np.ones(len(y), bool))]
    for attr in A.columns:
        for g, m in A.groupby(attr).groups.items():
            mask = np.zeros(len(y), bool)
            mask[A.index.get_indexer(m)] = True
            rows.append(row(attr, str(g), mask))
    return pd.DataFrame(rows)


def ood_sample_size(n_test: int) -> int:
    """OOD_N on full data; smaller only when the test set is smaller (smoke runs)."""
    return min(OOD_N, n_test)


def main() -> None:
    from readmit_audit.config import CSV_NAME
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import METRICS_PATH, update_metrics
    import json

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    idx = joblib.load(RESULTS / "cache" / "split_idx.joblib")
    cur = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    aud = cur["audited_model"]
    thr = cur[f"{aud}_threshold"]
    model = joblib.load(RESULTS / "cache" / f"{aud}.joblib")
    X_tr, X_va, X_te = X.loc[idx["train"]], X.loc[idx["val"]], X.loc[idx["test"]]
    y_va, y_te, A_te = y.loc[idx["val"]], y.loc[idx["test"]], A.loc[idx["test"]]
    tables = RESULTS / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    m: dict = {}

    # 1. noise robustness (both models; metrics for the audited one)
    nz = []
    for name in ("logreg", "hgb"):
        mod = joblib.load(RESULTS / "cache" / f"{name}.joblib")
        t = noise_robustness(mod, X_te, y_te, NOISE_SIGMAS, cur[f"{name}_threshold"])
        t.insert(0, "model", name)
        nz.append(t)
        if name == aud:
            last = t[t["sigma"] == 0.5].iloc[0]
            m["noise_auroc_sigma_0_5"], m["noise_flip_pct_sigma_0_5"] = float(last["auroc"]), float(last["flip_pct"])
    pd.concat(nz).to_csv(tables / "robustness_noise.csv", index=False)

    # 2. calibration (Ruling 8): isotonic fitted on validation, evaluated on test
    cal = _fit_calibrator(model, X_va, y_va)
    joblib.dump(cal, RESULTS / "cache" / f"{aud}_calibrated.joblib")
    p_raw = model.predict_proba(X_te)[:, 1]
    p_cal = cal.predict_proba(X_te)[:, 1]
    cb = calibration_before_after(y_te, A_te, p_raw, p_cal)
    cb.to_csv(tables / "calibration_before_after.csv", index=False)
    ov = cb.iloc[0]
    m.update(brier_test_raw=float(ov.brier_raw), brier_test_calibrated=float(ov.brier_calibrated),
             calib_gap_overall_raw=float(ov.gap_raw), calib_gap_overall_calibrated=float(ov.gap_calibrated))
    pv_raw = model.predict_proba(X_va)[:, 1]
    cthr, agree = calibrated_threshold(pv_raw, cal.predict_proba(X_va)[:, 1], thr)
    m.update(calibrated_threshold=cthr, calibrated_threshold_agreement=agree,
             auroc_test_raw=float(roc_auc_score(y_te, p_raw)),
             auroc_test_calibrated=float(roc_auc_score(y_te, p_cal)))
    _plot_reliability(quantile_calibration(y_te, p_raw), quantile_calibration(y_te, p_cal),
                      RESULTS / "figures" / "calibration_before_after.png")

    # 3. OOD / illusion of certainty
    pre = model.named_steps["pre"]
    rng = np.random.default_rng(SEED)
    n_ood = ood_sample_size(len(X_te))
    sel = rng.choice(len(X_te), n_ood, replace=False)
    X_id = X_te.iloc[sel]
    X_ood = X_id.copy()
    for c in numeric_raw_cols(X):
        X_ood[c] = X_ood[c] * OOD_FACTOR
    (s_id, s_ood), s_thr = ood_scores(pre.transform(X_tr), pre.transform(X_id), pre.transform(X_ood))
    auc = float(roc_auc_score(np.r_[np.zeros(n_ood), np.ones(n_ood)], np.r_[s_id, s_ood]))
    pc_id, pc_ood = cal.predict_proba(X_id)[:, 1], cal.predict_proba(X_ood)[:, 1]
    pr_id, pr_ood = model.predict_proba(X_id)[:, 1], model.predict_proba(X_ood)[:, 1]
    rows = []
    for label, s, pr, pc in (("in_distribution", s_id, pr_id, pc_id), ("ood_x3", s_ood, pr_ood, pc_ood)):
        rows.append({"set": label, "n": n_ood, "mean_prob_raw": float(pr.mean()), "mean_prob_calibrated": float(pc.mean()),
                     "pct_predicted_positive": float((pr >= thr).mean() * 100),
                     "pct_flagged_ood": float((s > s_thr).mean() * 100),
                     "pct_in_abstention_band": float((np.abs(pc - cthr) < ABSTAIN_WIDTH).mean() * 100),
                     "pct_confident": float(((pr < 0.05) | (pr > 0.95)).mean() * 100)})
    ro = pd.DataFrame(rows)
    ro["ood_detection_auroc"] = auc
    ro.to_csv(tables / "robustness_ood.csv", index=False)
    m.update(ood_detection_auroc=auc, ood_mean_prob=float(pr_ood.mean()), id_mean_prob=float(pr_id.mean()))

    # 4. human-escalation band on calibrated probabilities
    ab = abstention_band(p_cal, cthr, ABSTAIN_WIDTH, y=y_te)
    m.update(abstention_pct_escalated=ab["pct_escalated"], abstention_auroc_rest=ab["auroc_rest"],
             abstention_auroc_all=ab["auroc_all"])
    cap = abstention_capped(p_cal, cthr, CAPACITY_PCT, y=y_te, tiebreak=np.abs(p_raw - thr))
    m.update(abstention_cap10_halfwidth=cap["halfwidth"], abstention_cap10_pct_escalated=cap["pct_escalated"],
             abstention_cap10_auroc_rest=cap["auroc_rest"])
    update_metrics(m)
    print(pd.concat(nz).to_string(index=False))
    print(cb.to_string(index=False))
    print(ro.to_string(index=False))
    print({k: round(v, 4) for k, v in m.items()})


if __name__ == "__main__":
    main()
