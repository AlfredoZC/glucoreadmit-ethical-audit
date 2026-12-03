"""Bias mitigation at three levels (data / in-processing / post-processing) and the fairness-accuracy trade-off.

Mitigated attributes (separately): race grouped as {Caucasian, AfricanAmerican, Otra} and age as
{<40, 40-69, >=70}, so every group is reliable (n >= 100, n_pos >= 30). Fairness is measured with the
equalized-odds gap of fairness.group_metrics / equalized_odds_deltas (reused, not re-implemented).
All models are fitted on the train split, thresholds (Youden) fixed on validation, metrics on test.
"""
from __future__ import annotations

import time

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import balanced_accuracy_score, roc_auc_score

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.fairness import MIN_N, MIN_POS, equalized_odds_deltas, group_metrics
from readmit_audit.models import youden_threshold

METHODS = ("baseline", "reweighing", "correlation_remover", "expgrad_equalized_odds",
           "threshold_optimizer_tpr")
LABELS_ES = {"baseline": "Línea base", "reweighing": "Reponderación",
             "correlation_remover": "CorrelationRemover",
             "expgrad_equalized_odds": "Gradiente exponenciado (EO)",
             "threshold_optimizer_tpr": "Umbrales por grupo (TPR)"}
BA_BUDGET = 0.02
EO_DIFFERENCE_BOUND = 0.02
N_BOOT_MITIGATION = 500
# label offsets (points) and alignment, chosen so labels do not collide in either panel
OFFS = {"baseline": (0, 12, "center"), "reweighing": (7, 7, "left"), "correlation_remover": (-10, -6, "right"),
        "expgrad_equalized_odds": (-8, 9, "right"), "threshold_optimizer_tpr": (7, 7, "left")}
OFFS_AGE = {"correlation_remover": (10, -16, "left"),
            "expgrad_equalized_odds": (12, 10, "left"), "reweighing": (8, 8, "left"),
            "threshold_optimizer_tpr": (8, -16, "left")}


def race_band(race: pd.Series) -> pd.Series:
    """Caucasian / AfricanAmerican kept; Hispanic, Asian, Other, Unknown merged into 'Otra'."""
    return race.where(race.isin(["Caucasian", "AfricanAmerican"]), "Otra")


def age_band(age_group: pd.Series) -> pd.Series:
    """Age interval [a-b) -> '<40' (a<40), '40-69' (40<=a<70) or '>=70'."""
    lo = age_group.str.extract(r"\[(\d+)-")[0].astype(int)
    return pd.Series(np.where(lo < 40, "<40", np.where(lo < 70, "40-69", ">=70")), index=age_group.index)


def reweigh(y, a) -> np.ndarray:
    """Kamiran & Calders weights w(a, y) = P(a) P(y) / P(a, y)."""
    d = pd.DataFrame({"y": np.asarray(y), "a": np.asarray(a)})
    n = len(d)
    p_a = d["a"].map(d["a"].value_counts() / n)
    p_y = d["y"].map(d["y"].value_counts() / n)
    p_ay = d.groupby(["a", "y"])["y"].transform("size") / n
    return (p_a * p_y / p_ay).to_numpy()


def _hgb(**kw):
    return HistGradientBoostingClassifier(class_weight="balanced", random_state=SEED, **kw)


def delta_tpr_ci(y, yhat, a, n_boot: int = N_BOOT_MITIGATION, seed: int = SEED) -> tuple[float, float]:
    """Percentile 95 % bootstrap CI of delta_tpr (rows resampled), over groups reliable in the full sample."""
    y, yhat, a = np.asarray(y).astype(int), np.asarray(yhat).astype(int), np.asarray(a)
    masks = [a == g for g in np.unique(a) if (a == g).sum() >= MIN_N and y[a == g].sum() >= MIN_POS]
    idx = np.random.default_rng(seed).integers(0, len(y), size=(n_boot, len(y)), dtype=np.int32)
    yb, hb = y[idx], yhat[idx]
    tprs = []
    for m in masks:
        mb = m[idx]
        pos = (yb * mb).sum(axis=1).astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            tprs.append((yb * hb * mb).sum(axis=1) / pos)
    t = np.vstack(tprs)
    d = np.nanmax(t, axis=0) - np.nanmin(t, axis=0)
    lo, hi = np.nanpercentile(d, [2.5, 97.5])
    return float(lo), float(hi)


def _metrics(y, yhat, a, p=None) -> dict:
    y, yhat = np.asarray(y), np.asarray(yhat)
    fr = group_metrics(y, yhat, pd.Series(np.asarray(a)), n_boot=2, seed=SEED)
    d = equalized_odds_deltas(fr)
    rel = fr[fr["reliable"]]
    tp = ((yhat == 1) & (y == 1)).sum()
    lo, hi = delta_tpr_ci(y, yhat, a)
    return {
        "auroc": roc_auc_score(y, p) if p is not None else np.nan,
        "balanced_accuracy": balanced_accuracy_score(y, yhat),
        "recall": tp / max((y == 1).sum(), 1),
        "precision": tp / yhat.sum() if yhat.sum() else np.nan,
        "selection_rate": yhat.mean(),
        "delta_tpr": d["delta_tpr"], "delta_tpr_ci_low": lo, "delta_tpr_ci_high": hi,
        "delta_fpr": d["delta_fpr"],
        "fnr_max_gap": float(rel["fnr"].max() - rel["fnr"].min()),
    }


def _thr_pred(model, Zv, yv, Zt):
    thr = youden_threshold(yv, model.predict_proba(Zv)[:, 1])
    p = model.predict_proba(Zt)[:, 1]
    return (p >= thr).astype(int), p


def run_mitigations(X_tr, y_tr, A_tr, X_va, y_va, A_va, X_te, y_te, A_te, pre, attribute: str = "attr", groups: str = "",
                    fast: bool = False, preds: dict | None = None) -> pd.DataFrame:
    """Fit the five methods for one (already grouped) sensitive attribute; one row per method.

    A_* are Series of group labels. fast=True shrinks the exponentiated-gradient budget (tests).
    preds, when given, is filled with the test decisions (0/1) of each method, in METHODS order.
    """
    from fairlearn.postprocessing import ThresholdOptimizer
    from fairlearn.preprocessing import CorrelationRemover
    from fairlearn.reductions import EqualizedOdds, ExponentiatedGradient

    pre = clone(pre).set_params(sparse_threshold=0.0)
    Ztr = np.asarray(pre.fit_transform(X_tr))
    Zva, Zte = np.asarray(pre.transform(X_va)), np.asarray(pre.transform(X_te))
    y_tr, y_va, y_te = (np.asarray(v) for v in (y_tr, y_va, y_te))
    a_tr, a_va, a_te = (np.asarray(v) for v in (A_tr, A_va, A_te))
    rows = []

    def add(method, yhat, p, note="", uses_sensitive=False):
        if preds is not None:
            preds[method] = np.asarray(yhat).astype(np.int8)
        rows.append({"attribute": attribute, "method": method, "groups": groups,
                     "uses_sensitive_at_decision": uses_sensitive,
                     **_metrics(y_te, yhat, a_te, p), "note": note})

    # baseline and data level: reweighing
    base = _hgb().fit(Ztr, y_tr)
    add("baseline", *_thr_pred(base, Zva, y_va, Zte))
    rw = _hgb().fit(Ztr, y_tr, sample_weight=reweigh(y_tr, a_tr))
    add("reweighing", *_thr_pred(rw, Zva, y_va, Zte), note="Kamiran-Calders weights x balanced class weights")

    # data level: CorrelationRemover(alpha=1) on features w.r.t. one-hot sensitive attribute
    cols = sorted(set(a_tr))
    sens = [f"s_{c}" for c in cols]

    def frame(Z, a):
        f = pd.DataFrame(Z, columns=[f"f{i}" for i in range(Z.shape[1])])
        for c, s in zip(cols, sens):
            f[s] = (a == c).astype(float)
        return f

    cr = CorrelationRemover(sensitive_feature_ids=sens, alpha=1.0).fit(frame(Ztr, a_tr))
    Ctr, Cva, Cte = (cr.transform(frame(Z, a)) for Z, a in ((Ztr, a_tr), (Zva, a_va), (Zte, a_te)))
    crm = _hgb().fit(Ctr, y_tr)
    add("correlation_remover", *_thr_pred(crm, Cva, y_va, Cte),
        uses_sensitive=True,
        note="transform needs the sensitive attribute at inference (input decorrelation)")

    # in-processing: ExponentiatedGradient with EqualizedOdds
    if fast:
        est, kw = _hgb(max_iter=20), {"max_iter": 4}
    else:
        est, kw = _hgb(max_iter=100), {"max_iter": 30}
    eg = ExponentiatedGradient(est, constraints=EqualizedOdds(difference_bound=EO_DIFFERENCE_BOUND), eps=EO_DIFFERENCE_BOUND, **kw)
    eg.fit(Ztr, y_tr, sensitive_features=a_tr)
    pt = eg._pmf_predict(Zte)[:, 1]
    yhat_eg = np.asarray(eg.predict(Zte, random_state=SEED)).astype(int)
    add("expgrad_equalized_odds", yhat_eg, pt,
        note="randomized predict (seeded); AUROC from mixture P(yhat=1)")

    # post-processing: ThresholdOptimizer on the baseline, fitted on validation
    to = ThresholdOptimizer(estimator=base, constraints="true_positive_rate_parity",
                            objective="balanced_accuracy_score", predict_method="predict_proba", prefit=True)
    to.fit(Zva, y_va, sensitive_features=a_va)
    yhat = np.asarray(to.predict(Zte, sensitive_features=a_te, random_state=SEED)).astype(int)
    add("threshold_optimizer_tpr", yhat, None, uses_sensitive=True,
        note="group-specific randomized thresholds; needs the sensitive attribute at decision time; AUROC n/a (decisiones aleatorizadas)")
    return pd.DataFrame(rows)


def recommend(t: pd.DataFrame, no_sensitive: bool = False) -> str:
    """Method with the largest delta_tpr reduction vs baseline s.t. balanced_accuracy loss <= BA_BUDGET.

    no_sensitive=True restricts to methods that do not use the sensitive attribute at decision time.
    """
    t = t.set_index("method")
    b = t.loc["baseline"]
    ok = t.drop(index="baseline")
    if no_sensitive:
        ok = ok[~ok["uses_sensitive_at_decision"].astype(bool)]
    ok = ok[(b["balanced_accuracy"] - ok["balanced_accuracy"] <= BA_BUDGET + 1e-12)
            & (b["delta_tpr"] - ok["delta_tpr"] > 0)]
    if ok.empty:
        return "baseline"
    return str((b["delta_tpr"] - ok["delta_tpr"]).idxmax())


def _label(m: str, attr: str) -> str:
    """Spanish label; CorrelationRemover is split in two lines in the race panel to avoid arrows."""
    t = LABELS_ES[m]
    return t.replace("Remover", "\nRemover") if (m == "correlation_remover" and attr == "race") else t


def _plot(table: pd.DataFrame, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = dict(zip(METHODS, ["#000000", "#0072B2", "#009E73", "#D55E00", "#CC79A7"]))
    marks = dict(zip(METHODS, ["o", "s", "^", "D", "P"]))
    titles = {"race": "Raza (Blanca / Afroamericana / Otra)", "age": "Edad (<40 / 40-69 / ≥70)"}
    table = table[table["attribute"].isin(titles)]  # gender stays in the table/metrics only (panel not legible)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2))
    for ax, (attr, t) in zip(axes, table.groupby("attribute", sort=False)):
        t = t.set_index("method")
        b = t.loc["baseline"]
        off = {**OFFS, **OFFS_AGE} if attr == "age" else OFFS
        for m in METHODS:
            r = t.loc[m]
            ax.scatter(r["delta_tpr"], r["balanced_accuracy"], s=70, color=colors[m], marker=marks[m],
                       zorder=3, label=LABELS_ES[m])
            ax.annotate(_label(m, attr), (r["delta_tpr"], r["balanced_accuracy"]), xytext=off[m][:2],
                        textcoords="offset points", ha=off[m][2], fontsize=8.5, zorder=6,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9), color=colors[m] if m != "baseline" else "0.1")
            if m != "baseline":
                ax.annotate("", xy=(r["delta_tpr"], r["balanced_accuracy"]),
                            xytext=(b["delta_tpr"], b["balanced_accuracy"]),
                            arrowprops=dict(arrowstyle="->", color="0.65", lw=1), zorder=2)
        ax.axhline(b["balanced_accuracy"] - BA_BUDGET, color="0.6", ls=":", lw=1)
        ax.margins(x=0.22, y=0.14)
        if attr == "race":  # room for the two-line CorrelationRemover label left of its point
            ax.set_xlim(ax.get_xlim()[0] - 0.012, ax.get_xlim()[1])
        ax.text(0.01, b["balanced_accuracy"] - BA_BUDGET, " pérdida máx. 0.02", va="bottom",
                ha="left", fontsize=8, color="0.4", transform=ax.get_yaxis_transform(), zorder=6)
        ax.set_xlabel("Brecha de TPR (ΔTPR, igualdad de oportunidades): menor = más justo")
        ax.set_ylabel("Exactitud balanceada")
        ax.set_title(titles[attr], loc="left", fontsize=11, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25)
    fig.suptitle("Compromiso equidad-desempeño de las mitigaciones (conjunto de prueba)", y=0.99,
                 fontsize=12, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


GROUPS = {"race": "Caucasian/AfricanAmerican/Otra", "age": "<40/40-69/>=70", "gender": "Female/Male"}


def attribute_groups(A: pd.DataFrame) -> dict:
    """Grouped sensitive attributes to mitigate, keyed like GROUPS."""
    return {"race": race_band(A["race"]), "age": age_band(A["age_group"]), "gender": A["gender"].astype(str)}


def mitigate_attribute(attr: str, g: pd.Series, X: pd.DataFrame, y: pd.Series, idx: dict, pre) -> pd.DataFrame:
    """run_mitigations for one grouped attribute; test decisions are cached for the paired contrast (paired_audit)."""
    sp = [(X.loc[idx[k]], y.loc[idx[k]], g.loc[idx[k]]) for k in ("train", "val", "test")]
    preds: dict = {}
    t = run_mitigations(*sp[0], *sp[1], *sp[2], pre, attribute=attr, groups=GROUPS[attr], preds=preds)
    joblib.dump({"index": np.asarray(idx["test"]), "preds": preds}, RESULTS / "cache" / f"mitigation_preds_{attr}.joblib")
    return t


def main() -> pd.DataFrame:
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import build_preprocessor, clean, split_xya
    from readmit_audit.results import update_metrics

    t0 = time.time()
    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    idx = joblib.load(RESULTS / "cache" / "split_idx.joblib")
    pre = build_preprocessor(X)
    groups = attribute_groups(A)
    parts = []
    for attr, g in groups.items():
        t1 = time.time()
        parts.append(mitigate_attribute(attr, g, X, y, idx, pre))
        print(f"{attr}: {time.time() - t1:.0f}s", flush=True)
    table = pd.concat(parts, ignore_index=True)
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS / "tables" / "mitigation.csv", index=False)
    out = {}
    for attr, t in table.groupby("attribute"):
        out[f"mitig_recommended_{attr}"] = recommend(t)
        out[f"mitig_recommended_{attr}_no_sensitive"] = recommend(t, no_sensitive=True)
        for _, r in t.iterrows():
            k = f"mitig_{attr}_{r['method']}"
            out.update({f"{k}_delta_tpr": float(r["delta_tpr"]),
                        f"{k}_balanced_accuracy": float(r["balanced_accuracy"]),
                        f"{k}_recall": float(r["recall"]),
                        f"{k}_delta_tpr_ci_low": float(r["delta_tpr_ci_low"]),
                        f"{k}_delta_tpr_ci_high": float(r["delta_tpr_ci_high"])})
    from readmit_audit.design_constants import write_design_constants

    update_metrics(out)
    write_design_constants()
    _plot(table, RESULTS / "figures" / "pareto_tradeoff.png")
    print(f"total: {time.time() - t0:.0f}s")
    return table


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    print(main().drop(columns="note").round(3).to_string())
