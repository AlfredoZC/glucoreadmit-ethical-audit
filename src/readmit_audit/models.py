"""Glass-box (logistic regression) vs black-box (HistGradientBoosting) models, threshold, performance."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.pipeline import Pipeline

from readmit_audit.config import DATA_RAW, RESULTS, SEED

MODEL_NAMES = ("logreg", "hgb")


def train_models(X_tr, y_tr, pre) -> dict[str, Pipeline]:
    """Fit both models on top of (a clone of) the preprocessor; class_weight='balanced', no SMOTE.

    The clone is forced to dense output (sparse_threshold=0) because HistGradientBoosting rejects sparse input.
    """
    estimators = {
        "logreg": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "hgb": HistGradientBoostingClassifier(class_weight="balanced", random_state=SEED),
    }
    return {
        name: Pipeline([("pre", clone(pre).set_params(sparse_threshold=0.0)), ("clf", est)]).fit(X_tr, y_tr)
        for name, est in estimators.items()
    }


def youden_threshold(y, p) -> float:
    """Threshold maximizing TPR - FPR (first maximum, deterministic)."""
    fpr, tpr, thr = roc_curve(y, p)
    j = tpr - fpr
    j[~np.isfinite(thr)] = -np.inf  # skip the artificial +inf point
    return float(thr[int(np.argmax(j))])


def evaluate(y, p, thr: float) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    pred = p >= thr
    tp = int(np.sum(pred & (y == 1)))
    fp = int(np.sum(pred & (y == 0)))
    fn = int(np.sum(~pred & (y == 1)))
    tn = int(np.sum(~pred & (y == 0)))
    return {
        "auroc": float(roc_auc_score(y, p)),
        "auprc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "recall": tp / (tp + fn) if tp + fn else float("nan"),
        "precision": tp / (tp + fp) if tp + fp else float("nan"),
        "specificity": tn / (tn + fp) if tn + fp else float("nan"),
        "selection_rate": float(pred.mean()),
    }


def calibration_table(y, p, bins: int = 10) -> pd.DataFrame:
    """Reliability table over equal-width probability bins (empty bins dropped)."""
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    d["bin"] = np.minimum((d["p"] * bins).astype(int), bins - 1)
    g = d.groupby("bin").agg(mean_predicted=("p", "mean"), observed_rate=("y", "mean"), n=("y", "size"))
    return g.reset_index()


def _plot_calibration(tables: dict[str, pd.DataFrame], path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = {"logreg": "Regresión logística", "hgb": "Gradient boosting"}
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], ls="--", color="0.6", lw=1, label="Calibración perfecta")
    for name, t in tables.items():
        ax.plot(t["mean_predicted"], t["observed_rate"], marker="o", lw=1.6, label=labels[name])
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


def fit_and_save(seed: int = SEED) -> dict:
    """load -> clean -> split -> fit -> evaluate -> write tables, figure, cache and metrics.json."""
    from readmit_audit.config import CSV_NAME
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import build_preprocessor, clean, split_by_patient, split_xya
    from readmit_audit.results import update_metrics

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, _ = split_xya(df)
    idx = dict(zip(("train", "val", "test"), split_by_patient(df, seed)))
    models = train_models(X.loc[idx["train"]], y.loc[idx["train"]], build_preprocessor(X))

    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    (RESULTS / "cache").mkdir(parents=True, exist_ok=True)
    rows, metrics, cal = [], {}, {}
    for name, m in models.items():
        p = {s: m.predict_proba(X.loc[idx[s]])[:, 1] for s in ("val", "test")}
        thr = youden_threshold(y.loc[idx["val"]], p["val"])  # fixed on val, unchanged on test
        for s in ("val", "test"):
            rows.append({"model": name, "split": s, **evaluate(y.loc[idx[s]], p[s], thr), "threshold": thr})
        r = {s: next(x for x in rows if x["model"] == name and x["split"] == s) for s in ("val", "test")}
        metrics.update({
            f"{name}_val_auroc": r["val"]["auroc"],
            f"{name}_test_auroc": r["test"]["auroc"],
            f"{name}_test_auprc": r["test"]["auprc"],
            f"{name}_test_brier": r["test"]["brier"],
            f"{name}_threshold": thr,
            f"{name}_test_recall": r["test"]["recall"],
            f"{name}_test_precision": r["test"]["precision"],
            f"{name}_test_selection_rate": r["test"]["selection_rate"],
        })
        cal[name] = calibration_table(y.loc[idx["test"]], p["test"], 10)
        cal[name].to_csv(RESULTS / "tables" / f"calibration_{name}.csv", index=False)
        joblib.dump(m, RESULTS / "cache" / f"{name}.joblib")

    pd.DataFrame(rows).to_csv(RESULTS / "tables" / "model_performance.csv", index=False)
    joblib.dump(idx, RESULTS / "cache" / "split_idx.joblib")
    _plot_calibration(cal, RESULTS / "figures" / "calibration.png")
    metrics["audited_model"] = max(MODEL_NAMES, key=lambda n: metrics[f"{n}_val_auroc"])
    update_metrics(metrics)
    return metrics


def main() -> None:
    m = fit_and_save(SEED)
    for k, v in m.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
