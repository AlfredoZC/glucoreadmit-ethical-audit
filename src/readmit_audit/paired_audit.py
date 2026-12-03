"""Paired and capacity evidence for the ethical audit (runs after mitigation and capacity_audit).

1. Paired contrast of the mitigations: difference in delta TPR and delta FPR (method minus baseline) on the same test
   rows, with a bootstrap that resamples patients and recomputes both arms in every replicate. The fitted models are
   fixed (no refit per replicate) and no multiple-comparison correction is applied (mitigp_n_comparisons says how many).
2. Figure: FNR by reliable group with patient-level intervals, audited threshold next to the assumed capacity.
3. Noise and single-change evasion tests with the cutoff fixed at cap_score_cutoff (assumed capacity).
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd

from readmit_audit.capacity_audit import ASSUMPTION, N_BOOT_CLUSTER, count_from_pct
from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.extra_audit import BLUE, DPI, FIG_W, _pretty_group, _style, evasion_test
from readmit_audit.fairness import MIN_N, MIN_POS
from readmit_audit.robustness import noisy_copy

NOISE_CAP_SIGMAS = (0.25, 0.5)
REPRO_TOL = 1e-12  # floating-point rounding only
GAPS = ("ddtpr", "ddfpr")


# ---------------------------------------------------------------- 1. paired contrast
def _range(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    """max - min of num/den over the last axis (groups); groups with den == 0 in a replicate are skipped."""
    if num.shape[-1] == 0:
        return np.full(num.shape[:-1], np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(den > 0, num / den, np.nan)
    return np.nanmax(r, axis=-1) - np.nanmin(r, axis=-1)


def _result(lo: float, hi: float) -> str:
    return "smaller_gap" if hi < 0 else "larger_gap" if lo > 0 else "includes_zero"


def paired_contrast(y, preds: dict, a, patient, n_boot: int = N_BOOT_CLUSTER, seed: int = SEED) -> pd.DataFrame:
    """One row per method other than 'baseline': gap difference (method - baseline) with paired percentile 95 % CI.

    Groups are those reliable in the full sample. Every replicate resamples patients once and evaluates all arms on it.
    """
    y, a = np.asarray(y).astype(int), np.asarray(a)
    pid, uniq = pd.factorize(np.asarray(patient))
    P = len(uniq)
    groups = [g for g in np.unique(a) if (a == g).sum() >= MIN_N and y[a == g].sum() >= MIN_POS]

    def counts(mask):  # patients x groups
        if not groups:
            return np.zeros((P, 0))
        return np.column_stack([np.bincount(pid[mask & (a == g)], minlength=P) for g in groups]).astype(float)

    den = {"tpr": counts(y == 1), "fpr": counts(y == 0)}
    num = {m: {"tpr": counts((y == 1) & (np.asarray(h) == 1)), "fpr": counts((y == 0) & (np.asarray(h) == 1))}
           for m, h in preds.items()}
    rng = np.random.default_rng(seed)
    W = np.empty((n_boot, P), dtype=np.float32)
    for b in range(n_boot):
        W[b] = np.bincount(rng.integers(0, P, P), minlength=P)
    den_b = {k: W @ v.astype(np.float32) for k, v in den.items()}  # integer counts: exact in float32
    point = {m: {k: float(_range(v.sum(axis=0), den[k].sum(axis=0))) for k, v in d.items()} for m, d in num.items()}
    boot = {m: {k: _range((W @ v.astype(np.float32)).astype(float), den_b[k].astype(float)) for k, v in d.items()}
            for m, d in num.items()}
    rows = []
    for m in preds:
        if m == "baseline":
            continue
        r = {"method": m, "reliable_groups": "/".join(map(str, groups)), "n_test": len(y), "n_patients": P, "n_boot": n_boot}
        for k in ("tpr", "fpr"):
            d = boot[m][k] - boot["baseline"][k]
            lo, hi = (float(v) for v in (np.percentile(d, [2.5, 97.5]) if groups else (np.nan, np.nan)))
            r.update({f"delta_{k}_baseline": point["baseline"][k], f"delta_{k}_method": point[m][k],
                      f"dd{k}": point[m][k] - point["baseline"][k], f"dd{k}_ci_low": lo, f"dd{k}_ci_high": hi,
                      f"dd{k}_boot_mean": float(d.mean()), f"dd{k}_result": _result(lo, hi)})
        rows.append(r)
    return pd.DataFrame(rows)


def check_reproduction(paired: pd.DataFrame, published: pd.DataFrame, tol: float = REPRO_TOL) -> float:
    """Largest |recomputed - published| gap over both arms; raises when it exceeds floating-point rounding."""
    pub = published.set_index(["attribute", "method"])
    worst = 0.0
    for _, r in paired.iterrows():
        for k in ("delta_tpr", "delta_fpr"):
            for arm, m in (("baseline", "baseline"), ("method", r["method"])):
                got, ref = r[f"{k}_{arm}"], pub.loc[(r["attribute"], m), k]
                if np.isnan(got) and np.isnan(ref):  # smoke runs without reliable groups
                    continue
                if not abs(got - ref) <= tol:
                    raise ValueError(f"mitigation.csv not reproduced: {r['attribute']}/{m} {k} {got} != {ref}")
                worst = max(worst, float(abs(got - ref)))
    return worst


def paired_keys(t: pd.DataFrame) -> dict:
    """metrics keys mitigp_* : every comparison (favourable or not) plus how many were made."""
    out = {"mitigp_n_comparisons": int(len(t) * len(GAPS)), "mitigp_n_boot": int(t["n_boot"].iloc[0]),
           "mitigp_n_patients_test": int(t["n_patients"].iloc[0]),
           "mitigp_n_ci_excludes_zero": int(sum((t[f"{g}_result"] != "includes_zero").sum() for g in GAPS))}
    for _, r in t.iterrows():
        for g in GAPS:
            for s in ("", "_ci_low", "_ci_high"):
                out[f"mitigp_{r['attribute']}_{r['method']}_{g}{s}"] = float(r[g + s])
    return out


# ---------------------------------------------------------------- 2. noise / evasion at a fixed cutoff
def noise_at_cutoff(model, X: pd.DataFrame, sigmas, cutoff: float, seed: int = SEED) -> pd.DataFrame:
    """Decisions (p >= cutoff) that change under the noise of noise_robustness, split by direction.

    The cutoff does not move: noisy patients are NOT ranked again, so the number flagged may leave the capacity.
    """
    d0 = model.predict_proba(X)[:, 1] >= cutoff
    rows = []
    for s in sigmas:
        d = model.predict_proba(noisy_copy(X, s, seed))[:, 1] >= cutoff
        rows.append({"sigma": s, "n": len(d0), "n_flagged": int(d0.sum()), "n_flip": int((d != d0).sum()),
                     "n_left": int((d0 & ~d).sum()), "n_entered": int((~d0 & d).sum())})
    return pd.DataFrame(rows)


def robustness_rows(operating_point: str, cutoff: float, noise: pd.DataFrame, ev: dict) -> pd.DataFrame:
    """Long table of counts and denominators; ev uses the keys of evasion_test's summary."""
    rows = []

    def add(test, variant, measure, count, den):
        rows.append({"operating_point": operating_point, "cutoff": cutoff, "test": test, "variant": variant,
                     "measure": measure, "count": int(count), "denominator": int(den),
                     "pct": 100 * count / den if den else np.nan})

    for r in noise.itertuples():
        v = f"sigma_{r.sigma}"
        add("noise", v, "decision_changed", r.n_flip, r.n)
        add("noise", v, "flagged_lost", r.n_left, r.n_flagged)
        add("noise", v, "unflagged_entered", r.n_entered, r.n - r.n_flagged)
    n = ev["n_flagged_sampled"]
    for k in ("1unit", "2unit", "categorical"):
        add("evasion", k, "flagged_evaded", count_from_pct(ev[f"flip_pct_{k}"], n) if n else 0, n)
    return pd.DataFrame(rows)


def robustness_cap_keys(t: pd.DataFrame) -> dict:
    """metrics keys noise_cap_* and adv_cap_* from robustness_rows at the assumed capacity."""
    out = {}
    names = {"decision_changed": ("flip", "noise_cap_n_test"), "flagged_lost": ("left", "noise_cap_n_flagged"),
             "unflagged_entered": ("entered", "noise_cap_n_unflagged"),
             "flagged_evaded": ("flip", "adv_cap_n_flagged_sampled")}
    for r in t.itertuples():
        stem, den_key = names[r.measure]
        pre = "noise_cap" if r.test == "noise" else "adv_cap"
        v = r.variant.replace(".", "_")
        out[f"{pre}_{stem}_n_{v}"], out[f"{pre}_{stem}_pct_{v}"], out[den_key] = r.count, r.pct, r.denominator
    return {k: float(v) if "_pct_" in k else int(v) for k, v in out.items()}


# ---------------------------------------------------------------- 3. figure
def plot_fnr_capacity(audited: pd.DataFrame, overall_audited: float, capacity: pd.DataFrame, overall_capacity: float,
                      capacity_pct: float, path):
    """FNR by reliable group, patient-level 95 % CI: audited threshold (left) and assumed capacity (right)."""
    plt = _style()
    titles = {"race": "Raza", "gender": "Sexo", "age_group": "Edad"}
    panels = [("Umbral auditado", audited, overall_audited),
              (f"Capacidad supuesta ({capacity_pct:.0%})".replace("%", " %"), capacity, overall_capacity)]
    rel = [{a: t[(t["scope"] == a) & t["reliable"]].sort_values("group") for a in titles} for _, t, _ in panels]
    counts = [max(len(rel[0][a]), 1) for a in titles]
    fig, axes = plt.subplots(len(titles), 2, figsize=(FIG_W, 1.25 + 0.30 * sum(counts)), sharex=True, sharey="row",
                             gridspec_kw={"height_ratios": counts}, layout="constrained", squeeze=False)
    for j, (head, _, overall) in enumerate(panels):
        for i, attr in enumerate(titles):
            ax, fr = axes[i, j], rel[j][attr]
            pos = np.arange(len(fr))[::-1]
            err = np.vstack([fr["fnr"] - fr["ci_low_fnr"], fr["ci_high_fnr"] - fr["fnr"]]).clip(min=0)
            ax.errorbar(fr["fnr"], pos, xerr=err, fmt="o", color=BLUE, ecolor=BLUE, capsize=3, ms=5, lw=1.4)
            ax.axvline(overall, color="black", ls="--", lw=1.0, label=f"FNR global ({overall:.2f})")
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="x", color="0.88", lw=0.6)
            ax.set_axisbelow(True)
            if j == 0:
                ax.set_yticks(pos, [f"{_pretty_group(attr, g)} (n = {n:,})".replace(",", " ")
                                    for g, n in zip(fr["group"], fr["n"])])
                ax.set_ylim(-0.6, counts[i] - 0.4)
                ax.set_ylabel(titles[attr], fontweight="bold", labelpad=6)
            else:
                ax.tick_params(axis="y", labelleft=False)
        axes[0, j].legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), borderaxespad=0.2, title=head,
                          title_fontproperties={"size": 9.5, "weight": "bold"})
    axes[-1, 0].set_xlim(0, 1)
    axes[-1, 0].set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    fig.supxlabel("Tasa de falsos negativos (FNR) con IC 95 % por paciente", fontsize=9.5)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return fig


# ---------------------------------------------------------------- main
def main(seed: int = SEED) -> dict:
    from threadpoolctl import threadpool_limits

    from readmit_audit.data import load_raw
    from readmit_audit.mitigation import attribute_groups
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import update_metrics

    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    name = metrics["audited_model"]
    thr, cut, cap = metrics[f"{name}_threshold"], metrics["cap_score_cutoff"], float(metrics["cfg_capacity_pct"])
    cache, tables = RESULTS / "cache", RESULTS / "tables"
    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    te = joblib.load(cache / "split_idx.joblib")["test"]
    Xte, yte, pat = X.loc[te], y.loc[te], df.loc[te, "patient_nbr"]

    with threadpool_limits(limits=1):
        # 1. paired contrast on the decisions cached by the mitigation stage --------------------
        parts = []
        for attr, g in attribute_groups(A).items():
            c = joblib.load(cache / f"mitigation_preds_{attr}.joblib")
            if not np.array_equal(c["index"], np.asarray(te)):
                raise ValueError(f"cached predictions of {attr} belong to another test split; rerun mitigation")
            t = paired_contrast(yte, c["preds"], g.loc[te], pat, seed=seed)
            t.insert(0, "attribute", attr)
            parts.append(t)
        paired = pd.concat(parts, ignore_index=True)
        published = pd.read_csv(tables / "mitigation.csv", float_precision="round_trip")
        worst = check_reproduction(paired, published)
        paired.to_csv(tables / "mitigation_paired.csv", index=False)
        out = {**paired_keys(paired), "mitigp_check_max_abs_diff": worst}

        # 2. noise and evasion with the cutoff of the assumed capacity --------------------------
        model = joblib.load(cache / f"{name}.joblib")
        noise_c = noise_at_cutoff(model, Xte, NOISE_CAP_SIGMAS, cut, SEED)
        ev, _ = evasion_test(model, Xte, cut, seed)
        noise_a = noise_at_cutoff(model, Xte, NOISE_CAP_SIGMAS, thr, SEED)  # same test at the audited threshold
        for r in noise_a.itertuples():
            if r.n_flip != metrics[f"noise_flip_n_sigma_{str(r.sigma).replace('.', '_')}"]:
                raise ValueError(f"published noise count not reproduced at sigma {r.sigma}")
        ev_a = {"n_flagged_sampled": metrics["adv_n_flagged_sampled"],
                **{f"flip_pct_{k}": metrics[f"adv_flip_pct_{k}"] for k in ("1unit", "2unit", "categorical")}}
        tcap = robustness_rows("assumed_capacity", cut, noise_c, ev)
        rob = pd.concat([tcap, robustness_rows("audited_threshold", thr, noise_a, ev_a)], ignore_index=True)
        rob["assumption"] = np.where(rob["operating_point"] == "assumed_capacity", ASSUMPTION, "")
        rob.to_csv(tables / "robustness_capacity.csv", index=False)
        out.update(robustness_cap_keys(tcap))
        out["adv_cap_top_feature"] = ev["top_feature"]
        out["adv_cap_n_flagged_total"] = int(noise_c["n_flagged"].iloc[0])
        out["noise_cap_check_n_flagged_diff"] = int(noise_c["n_flagged"].iloc[0]) - int(metrics["cap_n_flagged"])  # ties

    # 3. figure ---------------------------------------------------------------------------------
    cgc = pd.read_csv(tables / "cluster_bootstrap_fnr_capacity.csv")
    plot_fnr_capacity(pd.read_csv(tables / "cluster_bootstrap_fnr.csv"), metrics["fair_overall_fnr"], cgc,
                      float(cgc.loc[cgc["scope"] == "overall", "fnr"].iloc[0]), cap,
                      RESULTS / "figures" / "article_fnr_capacity.png")
    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
