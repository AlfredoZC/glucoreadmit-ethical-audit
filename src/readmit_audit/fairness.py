"""Per-group error rates (the course professor's equalized-odds procedure) with bootstrap CIs.

delta_TPR = max_g TPR_g - min_g TPR_g, delta_FPR likewise (two groups: |A - B|), over groups
with n >= MIN_N and n_pos >= MIN_POS (column `reliable`). Point metrics via fairlearn MetricFrame; CIs by own percentile bootstrap.
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, count, false_positive_rate, selection_rate, true_positive_rate
from sklearn.metrics import roc_auc_score

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED

MIN_N = 100  # minimum group size
MIN_POS = 30  # minimum positives for a stable TPR/FNR
N_BOOT_FAIRNESS = 1000  # bootstrap replicates for per-group CIs

ES_NAMES = {
    "Caucasian": "Blanca", "AfricanAmerican": "Afroamericana", "Hispanic": "Hispana",
    "Asian": "Asiática", "Other": "Otra", "Unknown": "Desconocida",
    "Female": "Mujer", "Male": "Hombre",
}


def _ppv(y_true, y_pred) -> float:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    k = y_pred.sum()
    return float((y_true * y_pred).sum() / k) if k else np.nan


def _boot_tpr(y: np.ndarray, yhat: np.ndarray, n_boot: int, rng) -> np.ndarray:
    """Bootstrap TPR replicates (rows resampled with replacement), vectorized."""
    n = len(y)
    idx = rng.integers(0, n, size=(n_boot, n), dtype=np.int32)
    yb = y[idx]
    pos = yb.sum(axis=1).astype(float)
    tp = (yb * yhat[idx]).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(pos > 0, tp / pos, np.nan)


def group_metrics(y, yhat, groups: pd.Series, n_boot: int = 1000, seed: int = SEED, p=None) -> pd.DataFrame:
    """One row per group (index = group): n, n_pos, base_rate, selection_rate, tpr, fpr, fnr, ppv,
    ci_low/ci_high (= FNR CI), ci_low_fnr/ci_high_fnr, ci_low_tpr/ci_high_tpr and, when
    probabilities p are given, auroc and calibration_gap (= mean(p) - observed base rate).
    """
    y = np.asarray(y).astype(int)
    yhat = np.asarray(yhat).astype(int)
    g = np.asarray(groups)
    mf = MetricFrame(
        metrics={"n": count, "selection_rate": selection_rate, "tpr": true_positive_rate,
                 "fpr": false_positive_rate, "ppv": _ppv},
        y_true=y, y_pred=yhat, sensitive_features=g,
    )
    out = mf.by_group.copy()
    out.index.name = "group"
    out["n"] = out["n"].astype(int)
    out["fnr"] = 1.0 - out["tpr"]
    rng = np.random.default_rng(seed)
    rows = {}
    for grp in out.index:  # deterministic order -> reproducible
        m = g == grp
        yg, hg = y[m], yhat[m]
        t = _boot_tpr(yg, hg, n_boot, rng)
        lo, hi = np.nanpercentile(t, [2.5, 97.5]) if np.isfinite(t).any() else (np.nan, np.nan)
        r = {"base_rate": yg.mean(), "n_pos": int(yg.sum()),
             "ci_low_tpr": lo, "ci_high_tpr": hi, "ci_low_fnr": 1 - hi, "ci_high_fnr": 1 - lo}
        if p is not None:
            pg = np.asarray(p)[m]
            r["auroc"] = roc_auc_score(yg, pg) if 0 < yg.sum() < len(yg) else np.nan
            r["calibration_gap"] = pg.mean() - yg.mean()
        rows[grp] = r
    out = out.join(pd.DataFrame.from_dict(rows, orient="index"))
    out["ci_low"], out["ci_high"] = out["ci_low_fnr"], out["ci_high_fnr"]
    out["reliable"] = (out["n"] >= MIN_N) & (out["n_pos"] >= MIN_POS)
    cols = ["n", "n_pos", "reliable", "base_rate", "selection_rate", "tpr", "fpr", "fnr", "ppv",
            "ci_low", "ci_high", "ci_low_fnr", "ci_high_fnr", "ci_low_tpr", "ci_high_tpr"]
    cols += [c for c in ("auroc", "calibration_gap") if c in out.columns]
    return out[cols]


def equalized_odds_deltas(frame: pd.DataFrame) -> dict:
    """delta_tpr / delta_fpr = max - min across reliable groups (n >= MIN_N, n_pos >= MIN_POS)."""
    f = frame[frame["reliable"]]
    return {
        "delta_tpr": float(f["tpr"].max() - f["tpr"].min()),
        "delta_fpr": float(f["fpr"].max() - f["fpr"].min()),
    }


def intersectional(y, yhat, A: pd.DataFrame, n_boot: int = 1000, seed: int = SEED, p=None,
                   min_n: int = MIN_N) -> pd.DataFrame:
    """race x gender x age_group cells, keeping only cells with n >= min_n."""
    cell = A["race"].astype(str) + " | " + A["gender"].astype(str) + " | " + A["age_group"].astype(str)
    fr = group_metrics(y, yhat, cell, n_boot=n_boot, seed=seed, p=p)
    return fr[fr["n"] >= min_n]


def parity_metrics(frame: pd.DataFrame, prefix: str) -> dict:
    """Demographic-parity difference (max - min selection rate) and PPV gap (max - min PPV) over reliable groups.

    The reliable filter uses n and n_pos only: the PPV gap may be noisy for groups with few predicted positives.
    """
    f = frame[frame["reliable"]]
    out = {}
    for col, key in (("selection_rate", "selection_rate"), ("ppv", "ppv")):
        g = f[f[col].notna()]
        if g.empty:
            out.update({f"{prefix}_{key}_max": float("nan"), f"{prefix}_{key}_min": float("nan"),
                        f"{prefix}_{key}_max_group": "", f"{prefix}_{key}_min_group": ""})
            continue
        hi, lo = g[col].idxmax(), g[col].idxmin()
        out.update({f"{prefix}_{key}_max": float(g.loc[hi, col]), f"{prefix}_{key}_min": float(g.loc[lo, col]),
                    f"{prefix}_{key}_max_group": str(hi), f"{prefix}_{key}_min_group": str(lo)})
    out[f"{prefix}_dp_diff"] = float(out[f"{prefix}_selection_rate_max"] - out[f"{prefix}_selection_rate_min"])
    out[f"{prefix}_ppv_gap"] = float(out[f"{prefix}_ppv_max"] - out[f"{prefix}_ppv_min"])
    return out


def _extremes(frame: pd.DataFrame, prefix: str) -> dict:
    f = frame[frame["reliable"] & frame["fnr"].notna()]
    if f.empty:  # tiny samples (smoke test): no reliable group
        nan = float("nan")
        return {f"{prefix}_fnr_max": nan, f"{prefix}_fnr_min": nan,
                f"{prefix}_fnr_max_group": "", f"{prefix}_fnr_min_group": ""}
    hi, lo = f["fnr"].idxmax(), f["fnr"].idxmin()
    return {f"{prefix}_fnr_max": float(f.loc[hi, "fnr"]), f"{prefix}_fnr_min": float(f.loc[lo, "fnr"]),
            f"{prefix}_fnr_max_group": str(hi), f"{prefix}_fnr_min_group": str(lo)}


def _test_data():
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import clean, split_xya

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    idx = joblib.load(RESULTS / "cache" / "split_idx.joblib")["test"]
    return X.loc[idx], y.loc[idx], A.loc[idx]


def _plot(frames: dict[str, pd.DataFrame], overall_fnr: float, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    titles = {"race": "Raza", "gender": "Sexo", "age_group": "Edad"}
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), gridspec_kw={"width_ratios": [6, 2.6, 10]}, sharey=True)
    color, ref = "#0072B2", "#D55E00"  # Okabe-Ito blue / vermillion
    for ax, (attr, fr) in zip(axes, frames.items()):
        x = np.arange(len(fr))
        err = np.vstack([fr["fnr"] - fr["ci_low_fnr"], fr["ci_high_fnr"] - fr["fnr"]])
        rel = fr["reliable"].to_numpy()
        ax.errorbar(x, fr["fnr"], yerr=err, fmt="none", ecolor=color, capsize=3, alpha=1.0)
        ax.plot(x[rel], fr["fnr"].to_numpy()[rel], "o", color=color, ms=6)
        ax.plot(x[~rel], fr["fnr"].to_numpy()[~rel], "o", mfc="white", mec=color, mew=1.3, ms=6, alpha=0.8)
        if attr == "race":
            ax.plot([], [], "o", color=color, ms=6, label="muestra suficiente")
            ax.plot([], [], "o", mfc="white", mec=color, mew=1.3, ms=6, label="n positivos < 30 (muestra insuficiente)")
        ax.axhline(overall_fnr, color=ref, ls="--", lw=1.2, label=f"FNR global ({overall_fnr:.2f})")
        labels = [f"{ES_NAMES.get(i, i)}\nn={n:,}".replace(",", " ") for i, n in zip(fr.index, fr["n"])]
        old = attr == "age_group"
        ax.set_xticks(x, labels, fontsize=8, rotation=45 if old else 0, ha="right" if old else "center")
        ax.set_title(titles[attr], fontsize=11, loc="left", fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(-0.6, len(fr) - 0.4)
    axes[0].set_ylabel("Tasa de falsos negativos (FNR)")
    axes[0].set_ylim(0, 1)
    h, lb = axes[0].get_legend_handles_labels()
    fig.legend(h, lb, frameon=False, fontsize=8, loc="upper right", ncol=3)
    fig.suptitle("FNR por grupo en el conjunto de prueba (IC 95 % bootstrap)", fontsize=12, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main(n_boot: int = N_BOOT_FAIRNESS, seed: int = SEED) -> dict:
    from readmit_audit.results import update_metrics

    X, y, A = _test_data()
    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    audited = metrics["audited_model"]
    tables = RESULTS / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    out, frames = {}, {}
    keys = {"race": "race", "gender": "gender", "age_group": "age"}
    for name in ("logreg", "hgb"):
        pipe = joblib.load(RESULTS / "cache" / f"{name}.joblib")
        p = pipe.predict_proba(X)[:, 1]
        yhat = (p >= metrics[f"{name}_threshold"]).astype(int)
        for attr, short in keys.items():
            fr = group_metrics(y, yhat, A[attr], n_boot=n_boot, seed=seed, p=p)
            d = equalized_odds_deltas(fr)
            if name == audited:
                if attr == "age_group":
                    fr = fr.sort_index()
                fr.to_csv(tables / f"fairness_{short}.csv")
                frames[attr] = fr
                out.update({f"fair_{short}_delta_tpr": d["delta_tpr"], f"fair_{short}_delta_fpr": d["delta_fpr"],
                            **_extremes(fr, f"fair_{short}"),
                            **parity_metrics(fr, f"fair_{short}")})
            else:
                out.update({f"fair_{name}_{short}_delta_tpr": d["delta_tpr"],
                            f"fair_{name}_{short}_delta_fpr": d["delta_fpr"]})
        if name == audited:
            inter = intersectional(y, yhat, A, n_boot=n_boot, seed=seed, p=p)
            inter.to_csv(tables / "fairness_intersectional.csv")
            out.update(_extremes(inter, "fair_intersectional"))
            yv = y.values
            out["fair_overall_selection_rate"] = float(yhat.mean())
            out["fair_overall_ppv"] = float(_ppv(yv, yhat))
            out["fair_overall_fnr"] = 1 - float(((yv == 1) & (yhat == 1)).sum() / (yv == 1).sum())
    _plot(frames, out["fair_overall_fnr"], RESULTS / "figures" / "fnr_by_group.png")
    from readmit_audit.design_constants import write_design_constants

    update_metrics(out)
    write_design_constants()
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
