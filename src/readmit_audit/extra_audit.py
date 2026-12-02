"""Extra evidence for the ethical audit (Task 12).

1. Payer / top-5 proxy ablation: retrain the audited HGB exactly as the baseline without the dropped
   columns and report performance, equalized-odds gaps and race leakage.
2. Operational impact per 1 000 discharges (test split, audited model at its threshold) and nursing workload.
3. Evasion test: share of flagged patients whose decision flips with ONE small change of an editable input.
4. Article-legible figures (6 in wide, 300 dpi, >= 9 pt, Spanish, no title inside the image).
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.pipeline import Pipeline

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.fairness import ES_NAMES as ES_GROUPS
from readmit_audit.fairness import MIN_N, MIN_POS, equalized_odds_deltas, group_metrics
from readmit_audit.preprocess import build_preprocessor

ATTRS = {"race": "race", "gender": "gender", "age_group": "age"}
MAX_EVASION_N = 2000
NUMERIC_EDITABLE = ["number_outpatient", "number_emergency", "number_inpatient", "num_medications",
                    "num_lab_procedures", "time_in_hospital"]
CATEGORICAL_EDITABLE = ["admission_source_id", "discharge_disposition_id"]
COUNT_PARTS = ["number_outpatient", "number_emergency", "number_inpatient"]
BLUE, VERMILION, ORANGE, GREY = "#0072B2", "#D55E00", "#E69F00", "#7F7F7F"  # Okabe-Ito, colorblind-safe
FIG_W = 6.0  # inches; printed at 15 cm the scale is 0.98 so fonts >= 9 pt stay >= 9 pt
DPI = 300


# ---------------------------------------------------------------- 1. ablation
def fit_ablation(X: pd.DataFrame, y: pd.Series, idx: dict, drop_cols: list[str], seed: int = SEED) -> dict:
    """Retrain the audited HGB exactly as models.train_models (class_weight balanced, same split) without
    drop_cols; Youden threshold fixed on val. Returns model, thr, p_val, p_test."""
    Xd = X.drop(columns=list(drop_cols))
    pre = build_preprocessor(Xd)
    model = Pipeline([
        ("pre", clone(pre).set_params(sparse_threshold=0.0)),
        ("clf", HistGradientBoostingClassifier(class_weight="balanced", random_state=seed)),
    ]).fit(Xd.loc[idx["train"]], y.loc[idx["train"]])
    from readmit_audit.models import youden_threshold

    p_val = model.predict_proba(Xd.loc[idx["val"]])[:, 1]
    p_test = model.predict_proba(Xd.loc[idx["test"]])[:, 1]
    return {"model": model, "thr": youden_threshold(y.loc[idx["val"]], p_val), "p_val": p_val, "p_test": p_test}


def ablation_row(y, p, thr: float, A: pd.DataFrame) -> dict:
    """Test AUROC, balanced accuracy, recall, selection rate and delta TPR/FPR per attribute (reliable groups)."""
    y, p = np.asarray(y).astype(int), np.asarray(p)
    yhat = (p >= thr).astype(int)
    out = {
        "auroc": float(roc_auc_score(y, p)),
        "balanced_accuracy": float(balanced_accuracy_score(y, yhat)),
        "recall": float(((y == 1) & (yhat == 1)).sum() / (y == 1).sum()),
        "selection_rate": float(yhat.mean()),
    }
    for attr, short in ATTRS.items():
        # n_boot=1: only the point TPR/FPR deltas are used here, so bootstrap CIs are skipped (not reported)
        d = equalized_odds_deltas(group_metrics(y, yhat, A[attr], n_boot=1))
        out[f"{short}_delta_tpr"], out[f"{short}_delta_fpr"] = d["delta_tpr"], d["delta_fpr"]
    return out


# ---------------------------------------------------------------- 2. impact per 1 000
def impact_per_1000(y, yhat) -> dict:
    """Expected counts per 1 000 discharges at the model's decision rule."""
    y, yhat = np.asarray(y).astype(int), np.asarray(yhat).astype(int)
    n = len(y)
    tp = int(((y == 1) & (yhat == 1)).sum())
    fn = int(((y == 1) & (yhat == 0)).sum())
    fp = int(((y == 0) & (yhat == 1)).sum())
    k = 1000.0 / n
    return {"readmissions": (tp + fn) * k, "detected": tp * k, "missed": fn * k, "flagged": (tp + fp) * k,
            "false_positives": fp * k, "calls_per_detected": (tp + fp) / tp if tp else float("nan")}


def age_band(age_group: pd.Series) -> pd.Series:
    """'[40-50)' -> '40-69' ; bands '<40', '40-69', '>=70'."""
    lo = age_group.str.extract(r"\[(\d+)-")[0].astype(int)
    return pd.Series(np.where(lo < 40, "<40", np.where(lo < 70, "40-69", ">=70")), index=age_group.index)


def impact_table(y, yhat, A: pd.DataFrame) -> pd.DataFrame:
    """Rows: overall, age bands and reliable races (n >= MIN_N and n_pos >= MIN_POS); each per 1 000 of ITS OWN discharges."""
    y, yhat = np.asarray(y).astype(int), np.asarray(yhat).astype(int)
    rows = [{"scope": "overall", "group": "all", "n": len(y), "n_pos": int(y.sum()), **impact_per_1000(y, yhat)}]
    band = age_band(A["age_group"]).to_numpy()
    for b in ("<40", "40-69", ">=70"):
        m = band == b
        if m.any():
            rows.append({"scope": "age_band", "group": b, "n": int(m.sum()), "n_pos": int(y[m].sum()),
                         **impact_per_1000(y[m], yhat[m])})
    race = A["race"].to_numpy()
    for g in sorted(set(race)):
        m = race == g
        if m.sum() >= MIN_N and y[m].sum() >= MIN_POS:
            rows.append({"scope": "race", "group": g, "n": int(m.sum()), "n_pos": int(y[m].sum()),
                         **impact_per_1000(y[m], yhat[m])})
    return pd.DataFrame(rows)


def workload(flagged_per_1000: float, capacity_pct: float) -> dict:
    cap = capacity_pct * 1000
    return {"capacity": cap, "flagged": flagged_per_1000, "excess": flagged_per_1000 - cap,
            "ratio": flagged_per_1000 / cap}


# ---------------------------------------------------------------- 3. evasion
def _with_count(S: pd.DataFrame, feature: str, new: pd.Series) -> pd.DataFrame:
    Xp = S.copy()
    Xp[feature] = new.to_numpy()
    if "total_visits" in Xp.columns and feature in COUNT_PARTS:
        Xp["total_visits"] = Xp[COUNT_PARTS].sum(axis=1)  # derived column stays consistent
    return Xp


def evasion_test(model, X: pd.DataFrame, thr: float, seed: int = SEED, max_n: int = MAX_EVASION_N):
    """Minimal single-feature perturbation search over editable inputs for FLAGGED patients (p >= thr).

    Numeric: +-1 and +-2 units, clipped at 0. Categorical: swap to the most frequent other value.
    Returns (summary, per_feature). A patient 'flips' if the perturbed p < thr.
    """
    p0 = model.predict_proba(X)[:, 1]
    flagged = np.flatnonzero(p0 >= thr)
    if len(flagged) > max_n:
        flagged = np.sort(np.random.default_rng(seed).choice(flagged, size=max_n, replace=False))
    S = X.iloc[flagged]
    n = len(S)
    nan = float("nan")
    if n == 0:
        return ({"n_flagged_sampled": 0, "flip_pct_1unit": nan, "flip_pct_2unit": nan,
                 "flip_pct_categorical": nan, "top_feature": ""}, pd.DataFrame())
    flip1 = np.zeros(n, bool)
    flip2 = np.zeros(n, bool)
    flipc = np.zeros(n, bool)
    rows = []
    for f in [c for c in NUMERIC_EDITABLE if c in S.columns]:
        f1, f2 = np.zeros(n, bool), np.zeros(n, bool)
        for d in (-1, 1, -2, 2):
            new = (S[f] + d).clip(lower=0)
            changed = (new != S[f]).to_numpy()
            p = model.predict_proba(_with_count(S, f, new))[:, 1]
            hit = (p < thr) & changed
            f2 |= hit
            if abs(d) == 1:
                f1 |= hit
        flip1 |= f1
        flip2 |= f2
        rows.append({"feature": f, "kind": "numeric", "flip_pct_1unit": 100 * f1.mean(),
                     "flip_pct_2unit": 100 * f2.mean(), "flip_pct_swap": nan, "flip_pct_any": 100 * f2.mean()})
    for f in [c for c in CATEGORICAL_EDITABLE if c in S.columns]:
        order = X[f].value_counts(sort=True).index.tolist()  # frequency desc, deterministic ties by value order
        alt = np.array([order[0] if v != order[0] else (order[1] if len(order) > 1 else v) for v in S[f]],
                       dtype=S[f].dtype)
        changed = alt != S[f].to_numpy()
        Xp = S.copy()
        Xp[f] = alt
        hit = (model.predict_proba(Xp)[:, 1] < thr) & changed
        flipc |= hit
        rows.append({"feature": f, "kind": "categorical", "flip_pct_1unit": nan, "flip_pct_2unit": nan,
                     "flip_pct_swap": 100 * hit.mean(), "flip_pct_any": 100 * hit.mean()})
    per = pd.DataFrame(rows)
    summary = {"n_flagged_sampled": int(n), "flip_pct_1unit": float(100 * flip1.mean()),
               "flip_pct_2unit": float(100 * flip2.mean()), "flip_pct_categorical": float(100 * flipc.mean()),
               "top_feature": str(per.loc[per["flip_pct_any"].idxmax(), "feature"])}
    return summary, per


# ---------------------------------------------------------------- 4. figures
def _style():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9.5, "axes.labelsize": 9.5, "xtick.labelsize": 9, "ytick.labelsize": 9,
                         "legend.fontsize": 9, "text.color": "black", "axes.labelcolor": "black",
                         "xtick.color": "black", "ytick.color": "black", "axes.edgecolor": "black",
                         "font.family": "DejaVu Sans"})
    return plt


def _pretty_group(attr: str, g: str) -> str:
    if attr == "age_group":
        return g.strip("[)").replace("-", "–") + " años"
    return ES_GROUPS.get(g, g)


def plot_fnr_reliable(frames: dict, overall_fnr: float, path) -> None:
    """FNR with 95 % CI for reliable groups only; Raza / Sexo / Edad stacked, shared x axis."""
    plt = _style()
    titles = {"race": "Raza", "gender": "Sexo", "age_group": "Edad"}
    rel = {a: f[f["reliable"]] for a, f in frames.items()}
    counts = [max(len(rel[a]), 1) for a in frames]
    fig, axes = plt.subplots(len(frames), 1, figsize=(FIG_W, 0.9 + 0.30 * sum(counts)), sharex=True,
                             gridspec_kw={"height_ratios": counts}, layout="constrained")
    for ax, (attr, _) in zip(axes, frames.items()):
        fr = rel[attr]
        if attr == "age_group":
            fr = fr.sort_index()
        y = np.arange(len(fr))[::-1]
        err = np.vstack([fr["fnr"] - fr["ci_low_fnr"], fr["ci_high_fnr"] - fr["fnr"]])
        ax.errorbar(fr["fnr"], y, xerr=err, fmt="o", color=BLUE, ecolor=BLUE, capsize=3, ms=5, lw=1.4)
        ax.axvline(overall_fnr, color="black", ls="--", lw=1.0, label=f"FNR global ({overall_fnr:.2f})")
        labels = [f"{_pretty_group(attr, g)} (n = {n:,})".replace(",", " ") for g, n in zip(fr.index, fr["n"])]
        ax.set_yticks(y, labels)
        ax.set_ylim(-0.6, len(fr) - 0.4)
        ax.set_ylabel(titles[attr], fontweight="bold", labelpad=6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", color="0.88", lw=0.6)
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False, loc="lower right", bbox_to_anchor=(1.0, 1.0), borderaxespad=0.2)
    axes[-1].set_xlim(0, 1)
    axes[-1].set_xlabel("Tasa de falsos negativos (FNR) con IC 95 %")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_shap_local_top(contrib: pd.Series, row: pd.Series, path, k: int = 6) -> None:
    """Top-k SHAP drivers of one patient (log-odds): vermillion raises risk, blue lowers it."""
    from matplotlib.patches import Patch

    from readmit_audit.explain import es_label, value_es

    plt = _style()
    top = contrib.reindex(contrib.abs().sort_values(ascending=False, kind="stable").index).head(k)
    import textwrap

    labels = ["\n".join(textwrap.wrap(f"{es_label(f)}: {value_es(f, row[f])}", 30)) for f in top.index][::-1]
    vals = top.to_numpy()[::-1]
    fig, ax = plt.subplots(figsize=(FIG_W, 1.2 + 0.5 * len(top)), layout="constrained")
    ax.barh(labels, vals, color=[VERMILION if v > 0 else BLUE for v in vals], height=0.62)
    ax.axvline(0, color="black", lw=0.8)
    span = float(np.abs(vals).max())
    for i, v in enumerate(vals):
        ax.text(v + (0.02 * span if v >= 0 else -0.02 * span), i, f"{v:+.2f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=9)
    ax.set_xlim(min(vals.min(), 0) - 0.3 * span, max(vals.max(), 0) + 0.25 * span)
    ax.set_xlabel("Contribución SHAP (log-odds)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(handles=[Patch(color=VERMILION, label="Aumenta el riesgo"), Patch(color=BLUE, label="Reduce el riesgo")],
              frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, borderaxespad=0.2)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_impact(vals: dict, path) -> None:
    """Per 1 000 discharges: detected / missed / false positives vs nursing capacity."""
    plt = _style()
    items = [("Readmisiones\ndetectadas", vals["detected"], BLUE), ("Readmisiones\nno detectadas", vals["missed"], VERMILION),
             ("Falsos\npositivos", vals["false_positives"], ORANGE), ("Capacidad de\nenfermería", vals["capacity"], GREY)]
    fig, ax = plt.subplots(figsize=(FIG_W, 3.4), layout="constrained")
    ax.bar([i[0] for i in items], [i[1] for i in items], color=[i[2] for i in items], width=0.62)
    for x, (_, v, _) in enumerate(items):
        ax.text(x, v + max(i[1] for i in items) * 0.015, f"{v:.0f}", ha="center", va="bottom", fontsize=9.5)
    ax.set_ylabel("Casos por cada 1 000 altas")
    ax.set_ylim(0, max(i[1] for i in items) * 1.12)
    ax.spines[["top", "right"]].set_visible(False)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


# ---------------------------------------------------------------- main
def _leakage_race(X, A, groups, drop_cols, seed):
    from readmit_audit.proxies import RACE_PAIR, race_leakage_auc

    m = A["race"].isin(RACE_PAIR)
    Xr = X[m].drop(columns=list(drop_cols))
    return race_leakage_auc(Xr, A.loc[m, "race"], build_preprocessor(Xr), seed, groups[m])


def main(seed: int = SEED) -> dict:
    from threadpoolctl import threadpool_limits

    from readmit_audit.data import load_raw
    from readmit_audit.explain import aggregate_shap, shap_values
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import update_metrics

    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    name = metrics["audited_model"]
    thr = metrics[f"{name}_threshold"]
    cache, tables, figs = RESULTS / "cache", RESULTS / "tables", RESULTS / "figures"
    tables.mkdir(parents=True, exist_ok=True)
    figs.mkdir(parents=True, exist_ok=True)

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    groups = df["patient_nbr"]
    idx = joblib.load(cache / "split_idx.joblib")
    Xte, yte, Ate = X.loc[idx["test"]], y.loc[idx["test"]], A.loc[idx["test"]]
    model = joblib.load(cache / f"{name}.joblib")
    out: dict = {}

    with threadpool_limits(limits=1):  # shared machine: single thread
        p_te = model.predict_proba(Xte)[:, 1]
        yhat = (p_te >= thr).astype(int)

        # 1. ablation -------------------------------------------------
        top5 = list(metrics["proxy_top5"])
        base = ablation_row(yte, p_te, thr, Ate)
        base["race_leakage_auc"] = float(metrics["race_leakage_auc"])
        refit = fit_ablation(X, y, idx, [], seed)  # determinism / fidelity check of the retraining recipe
        out["abl_baseline_refit_auroc_diff"] = float(roc_auc_score(yte, refit["p_test"]) - base["auroc"])
        rows = [{"model": "baseline", "dropped": "", **base}]
        for tag, label, cols in (("nopayer", "sin_pagador", ["payer_code"]), ("notop5", "sin_top5_proxies", top5)):
            fit = fit_ablation(X, y, idx, cols, seed)
            r = ablation_row(yte, fit["p_test"], fit["thr"], Ate)
            r["race_leakage_auc"] = _leakage_race(X, A, groups, cols, seed)
            rows.append({"model": label, "dropped": ";".join(cols), **r})
            out.update({f"abl_{tag}_{k}": v for k, v in r.items()})
            out[f"abl_{tag}_threshold"] = fit["thr"]
        out.update({f"abl_baseline_{k}": v for k, v in base.items()})
        out["abl_check_notop5_leakage_diff"] = float(
            out["abl_notop5_race_leakage_auc"] - metrics["race_leakage_auc_without_top5"])
        pd.DataFrame(rows).to_csv(tables / "ablation_payer.csv", index=False)

        # 2. impact per 1 000 ----------------------------------------
        tab = impact_table(yte, yhat, Ate)
        tab.to_csv(tables / "impact_per1000.csv", index=False)
        ov = tab[tab.scope == "overall"].iloc[0]
        for k in ("readmissions", "detected", "missed", "flagged", "false_positives", "calls_per_detected"):
            out[f"impact_per1000_{k}"] = float(ov[k])
        w = workload(float(ov["flagged"]), metrics["cfg_capacity_pct"])
        out["impact_per1000_capacity"], out["impact_per1000_capacity_excess"] = w["capacity"], w["excess"]
        for _, r in tab[tab.scope == "age_band"].iterrows():
            key = r["group"].replace("<", "lt").replace(">=", "ge").replace("-", "_")
            out[f"impact_missed_per1000_age_{key}"] = float(r["missed"])
        for _, r in tab[tab.scope == "race"].iterrows():
            out[f"impact_missed_per1000_race_{r['group']}"] = float(r["missed"])
        plot_impact({"detected": ov["detected"], "missed": ov["missed"], "false_positives": ov["false_positives"],
                     "capacity": w["capacity"]}, figs / "article_impact.png")

        # 3. evasion --------------------------------------------------
        summ, per = evasion_test(model, Xte, thr, seed)
        per.to_csv(tables / "adversarial_evasion.csv", index=False)
        out.update({"adv_flip_pct_1unit": summ["flip_pct_1unit"], "adv_flip_pct_2unit": summ["flip_pct_2unit"],
                    "adv_flip_pct_categorical": summ["flip_pct_categorical"], "adv_top_feature": summ["top_feature"],
                    "adv_n_flagged_sampled": summ["n_flagged_sampled"]})

        # 4. figures --------------------------------------------------
        frames = {}
        for attr in ATTRS:
            frames[attr] = group_metrics(yte, yhat, Ate[attr], n_boot=1000, seed=seed, p=p_te)
        overall_fnr = 1 - float(((yte.values == 1) & (yhat == 1)).sum() / (yte.values == 1).sum())
        plot_fnr_reliable(frames, overall_fnr, figs / "article_fnr_reliable.png")

        ex = int(metrics["shap_example_index"])
        e1 = shap_values(model, Xte.loc[[ex]], n=1)
        contrib = aggregate_shap(e1, list(X.columns)).iloc[0]
        plot_shap_local_top(contrib, Xte.loc[ex], figs / "article_shap_local.png", k=6)
        cal = joblib.load(cache / f"{name}_calibrated.joblib")
        out["shap_example_prob_raw"] = float(model.predict_proba(Xte.loc[[ex]])[0, 1])
        out["shap_example_prob_calibrated"] = float(cal.predict_proba(Xte.loc[[ex]])[0, 1])
        out["abl_check_shap_prob_raw_diff"] = out["shap_example_prob_raw"] - float(metrics["shap_example_prob"])

    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
