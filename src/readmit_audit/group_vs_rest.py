"""Group versus rest: FNR(group) - FNR(rest of the test split) for every reliable group (runs after capacity_audit).

Two operating points of the audited model: the ASSUMED capacity (top cfg_capacity_pct of the test scores, the flags of
capacity_audit.cluster_bootstrap_capacity, cutoff cap_score_cutoff) and the audited Youden threshold. The bootstrap
resamples PATIENTS (all their encounters together) with the same replicates as capacity_audit.cluster_bootstrap; the
flags stay fixed in every replicate (the cutoff uncertainty is not included). p-value: 2 * min(share <= 0, share >= 0)
of the replicate differences, capped at 1, with its Monte Carlo standard error sqrt(p(1-p)/B). Holm correction over
the DISTINCT hypotheses of one operating point: when an attribute has exactly two values and both are reliable (sex),
group-vs-rest is the same hypothesis for both rows, so it counts once and both rows share its Holm p-value.
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd

from readmit_audit.capacity_audit import ASSUMPTION, N_BOOT_CLUSTER, _safe, capacity_flags
from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.extra_audit import ATTRS
from readmit_audit.fairness import MIN_N, MIN_POS

OPERATING_POINTS = {"cap": "capacidad supuesta", "youden": "umbral auditado (Youden)"}
REPRO_TOL = 1e-12


def holm(p) -> np.ndarray:
    """Holm step-down adjusted p-values (same order as p), capped at 1."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    adj = np.minimum(1.0, np.maximum.accumulate((m - np.arange(m)) * p[order]))
    out = np.empty(m)
    out[order] = adj
    return out


def bootstrap_p(d) -> float:
    """Two-sided bootstrap p-value 2 * min(share <= 0, share >= 0) over finite replicates, capped at 1."""
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    if d.size == 0:
        return float("nan")
    return float(min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean())))


def group_vs_rest(y, yhat, patient, A: pd.DataFrame, attrs=ATTRS, n_boot: int = N_BOOT_CLUSTER,
                  seed: int = SEED) -> pd.DataFrame:
    """One row per reliable group (n >= MIN_N, n_pos >= MIN_POS): FNR of the group, of the rest, their difference
    with a patient-level percentile 95 % CI, the bootstrap p-value and its Holm adjustment over all rows."""
    y, yhat = np.asarray(y).astype(int), np.asarray(yhat).astype(int)
    pid, uniq = pd.factorize(np.asarray(patient))
    P = len(uniq)
    pos, tp = y == 1, (y == 1) & (yhat == 1)
    keys, meta, cols, hyp = [], [], [], []
    for attr in attrs:
        a = np.asarray(A[attr])
        values = sorted(pd.unique(a))
        rel = [g for g in values if (a == g).sum() >= MIN_N and ((a == g) & pos).sum() >= MIN_POS]
        binary = len(values) == 2 and len(rel) == 2  # the two rows test one hypothesis
        for g in rel:
            m = a == g
            keys.append((attr, g))
            hyp.append(str(attr) if binary else f"{attr}={g}")
            meta.append((int(m.sum()), int((m & pos).sum()), int(len(np.unique(pid[m])))))
            cols += [np.bincount(pid[s], minlength=P) for s in (m & pos, m & tp, ~m & pos, ~m & tp)]
    rows = []
    if keys:
        C = np.column_stack(cols).astype(float)  # patients x (4 * groups)
        rng = np.random.default_rng(seed)  # same draws as capacity_audit.cluster_bootstrap
        Cb = np.empty((n_boot, C.shape[1]))
        for b in range(n_boot):
            Cb[b] = np.bincount(rng.integers(0, P, P), minlength=P).astype(float) @ C

        def fnr(c, j, k):
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(c[..., 4 * j + k] > 0, 1 - c[..., 4 * j + k + 1] / c[..., 4 * j + k], np.nan)

        pt = C.sum(axis=0)
        for j, ((attr, g), (n, npos, npat)) in enumerate(zip(keys, meta)):
            fg, fr = fnr(Cb, j, 0), fnr(Cb, j, 2)
            d = fg - fr
            lo, hi = np.nanpercentile(d, [2.5, 97.5])
            glo, ghi = np.nanpercentile(fg, [2.5, 97.5])
            pg, pr = float(fnr(pt, j, 0)), float(fnr(pt, j, 2))
            rows.append({"atributo": attr, "grupo": g, "n": n, "n_pos": npos, "n_pacientes_grupo": npat,
                         "n_pacientes": int(P), "fnr_grupo": pg, "fnr_grupo_ic_inf": float(glo),
                         "fnr_grupo_ic_sup": float(ghi), "fnr_resto": pr, "diferencia": pg - pr,
                         "ic_inf": float(lo), "ic_sup": float(hi), "p_bootstrap": bootstrap_p(d), "hipotesis": hyp[j]})
    t = pd.DataFrame(rows, columns=["atributo", "grupo", "n", "n_pos", "n_pacientes_grupo", "n_pacientes", "fnr_grupo",
                                    "fnr_grupo_ic_inf", "fnr_grupo_ic_sup", "fnr_resto", "diferencia", "ic_inf",
                                    "ic_sup", "p_bootstrap", "hipotesis"])
    p = t["p_bootstrap"].to_numpy(dtype=float)
    t.insert(t.columns.get_loc("p_bootstrap") + 1, "ee_mc_p", np.sqrt(p * (1 - p) / n_boot))
    first = t.drop_duplicates("hipotesis")  # binary partitions: both rows carry the same p
    t["p_holm"] = t["hipotesis"].map(dict(zip(first["hipotesis"], holm(first["p_bootstrap"].to_numpy()))))
    t["n_grupos_holm"] = len(t)
    t["n_hipotesis_holm"] = len(first)
    t["n_replicas"] = n_boot
    return t


def gvr_keys(t: pd.DataFrame, op: str) -> dict:
    """metrics keys gvr_{op}_{attr}_{group}_{diff,ci_low,ci_high,p,p_holm} plus counts for the operating point."""
    out = {f"gvr_{op}_n_groups": int(len(t)), f"gvr_{op}_n_boot": int(t["n_replicas"].iloc[0]) if len(t) else 0,
           f"gvr_{op}_n_hypotheses": int(t["hipotesis"].nunique()),
           f"gvr_{op}_n_holm_lt_005": int((t["p_holm"] < 0.05).sum()),
           f"gvr_{op}_n_ci_excludes_zero": int(((t["ic_inf"] > 0) | (t["ic_sup"] < 0)).sum())}
    names = {"diff": "diferencia", "ci_low": "ic_inf", "ci_high": "ic_sup", "p": "p_bootstrap", "p_mcse": "ee_mc_p",
             "p_holm": "p_holm"}
    for _, r in t.iterrows():
        for s, c in names.items():
            out[f"gvr_{op}_{r['atributo']}_{_safe(r['grupo'])}_{s}"] = float(r[c])
    return out


def check_against(t: pd.DataFrame, metrics: dict, prefix: str, tol: float = REPRO_TOL) -> float:
    """Largest |group FNR and CI - published {prefix}_fnr_* (patient-level)|; raises above tol."""
    worst = 0.0
    for _, r in t.iterrows():
        k = f"{prefix}_fnr_{r['atributo']}_{_safe(r['grupo'])}"
        for suf, c in (("", "fnr_grupo"), ("_ci_low", "fnr_grupo_ic_inf"), ("_ci_high", "fnr_grupo_ic_sup")):
            diff = abs(float(r[c]) - float(metrics[k + suf]))
            if not diff <= tol:
                raise ValueError(f"{k + suf} not reproduced: {r[c]} != {metrics[k + suf]}")
            worst = max(worst, diff)
    return worst


def main(seed: int = SEED) -> dict:
    from threadpoolctl import threadpool_limits

    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import update_metrics

    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    name = metrics["audited_model"]
    thr, cap = metrics[f"{name}_threshold"], float(metrics["cfg_capacity_pct"])
    cache, tables = RESULTS / "cache", RESULTS / "tables"
    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, A = split_xya(df)
    te = joblib.load(cache / "split_idx.joblib")["test"]
    Xte, yte, Ate, pat = X.loc[te], y.loc[te], A.loc[te], df.loc[te, "patient_nbr"]
    model = joblib.load(cache / f"{name}.joblib")
    out: dict = {}
    with threadpool_limits(limits=1):
        p = model.predict_proba(Xte)[:, 1]
        flag = capacity_flags(p, cap)
        out["gvr_check_cap_cutoff_diff"] = float(p[flag].min() - metrics["cap_score_cutoff"])
        decisions = {"cap": flag.astype(int), "youden": (p >= thr).astype(int)}
        parts, worst = [], []
        for op, yhat in decisions.items():
            t = group_vs_rest(yte, yhat, pat, Ate, n_boot=N_BOOT_CLUSTER, seed=seed)
            worst.append(check_against(t, metrics, "cluster_cap" if op == "cap" else "cluster"))
            out.update(gvr_keys(t, op))
            t.insert(0, "punto_operacion", OPERATING_POINTS[op])
            t["supuesto"] = ASSUMPTION if op == "cap" else ""
            parts.append(t)
    out["gvr_check_max_abs_diff"] = float(max(worst))
    tables.mkdir(parents=True, exist_ok=True)
    pd.concat(parts, ignore_index=True).to_csv(tables / "group_vs_rest.csv", index=False)
    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
