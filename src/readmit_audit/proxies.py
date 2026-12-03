"""Race proxies: how well can the model's own inputs reconstruct the sensitive attribute?

"Fairness through unawareness" fails when A is not in X but P(A | X) is high. Two measures:
  * leakage AUC: out-of-fold AUROC of a gradient-boosting classifier predicting race from X
    (5-fold StratifiedGroupKFold grouped by patient_nbr, so no patient is in train and test);
  * proxy ranking: association of each (discretized) feature with race via bias-corrected
    Cramer's V and mutual information.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import mutual_info_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED
from readmit_audit.preprocess import NOMINAL_IDS, build_preprocessor, clean, split_xya

RACE_PAIR = ["AfricanAmerican", "Caucasian"]
N_BINS = 5
TOP_K = 5

ES_FEATURES = {
    "number_inpatient": "Visitas hospitalarias previas",
    "number_outpatient": "Visitas ambulatorias previas",
    "number_emergency": "Visitas de urgencias previas",
    "total_visits": "Visitas totales previas",
    "time_in_hospital": "Días de hospitalización",
    "num_lab_procedures": "N.º de pruebas de laboratorio",
    "num_procedures": "N.º de procedimientos",
    "num_medications": "N.º de medicamentos",
    "number_diagnoses": "N.º de diagnósticos",
    "n_med_changes": "N.º de cambios de medicación",
    "payer_code": "Seguro / pagador",
    "medical_specialty": "Especialidad médica",
    "admission_type_id": "Tipo de admisión",
    "admission_source_id": "Origen de admisión",
    "discharge_disposition_id": "Destino al alta",
    "diag_1_group": "Diagnóstico principal",
    "diag_2_group": "Diagnóstico secundario",
    "diag_3_group": "Diagnóstico terciario",
    "A1Cresult": "Resultado de HbA1c",
    "max_glu_serum": "Glucosa sérica máxima",
    "change": "Cambio de medicación",
    "diabetesMed": "Medicación para diabetes",
    "insulin": "Insulina",
    "metformin": "Metformina",
}


def es_name(feature: str) -> str:
    """Readable Spanish label for a feature (falls back to the raw name)."""
    return ES_FEATURES.get(feature, feature.replace("_", " "))


def cramers_v(x, y) -> float:
    """Bias-corrected Cramer's V (Bergsma 2013) between two categorical vectors, in [0, 1].

    phi2 = chi2/n; phi2c = max(0, phi2 - (r-1)(k-1)/(n-1));
    r' = r - (r-1)^2/(n-1); k' = k - (k-1)^2/(n-1); V = sqrt(phi2c / min(r'-1, k'-1)).
    The correction removes the upward bias of plain V on high-cardinality columns.
    """
    from scipy.stats import chi2_contingency

    x, y = pd.Series(np.asarray(x)).astype(str), pd.Series(np.asarray(y)).astype(str)
    tab = pd.crosstab(x, y).to_numpy()
    n = tab.sum()
    r, k = tab.shape
    if n < 2 or r < 2 or k < 2:
        return 0.0
    chi2 = chi2_contingency(tab, correction=False)[0]
    phi2c = max(0.0, chi2 / n - (r - 1) * (k - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    denom = min(rc - 1, kc - 1)
    return float(np.sqrt(phi2c / denom)) if denom > 0 else 0.0


def bin_features(X: pd.DataFrame, q: int = N_BINS) -> pd.DataFrame:
    """Nominal columns as strings; numeric columns in quantile bins (q, duplicates dropped).

    The id columns (admission/discharge codes) are numeric in dtype but nominal in meaning.
    """
    out = {}
    for c in X.columns:
        s = X[c]
        if pd.api.types.is_numeric_dtype(s) and c not in NOMINAL_IDS:
            out[c] = pd.qcut(s, q=q, duplicates="drop").astype(str)
        else:
            out[c] = s.astype(str)
    return pd.DataFrame(out, index=X.index)


def proxy_ranking(X_raw: pd.DataFrame, race: pd.Series) -> pd.DataFrame:
    """Rank features by association with race: columns feature, cramers_v, mutual_info (nats).

    Sorted by cramers_v descending. Expects X before one-hot; numerics are binned here.
    """
    B = bin_features(X_raw)
    y = np.asarray(race).astype(str)
    rows = [(c, cramers_v(B[c], y), float(mutual_info_score(B[c], y))) for c in B.columns]
    return (pd.DataFrame(rows, columns=["feature", "cramers_v", "mutual_info"])
            .sort_values("cramers_v", ascending=False, kind="stable").reset_index(drop=True))


def _leakage(X, target, pre, seed, groups=None, n_splits=5, estimator=None):
    """Out-of-fold AUROC (mean, std over folds) of HGB predicting a binary target from X."""
    t = pd.Series(np.asarray(target)).astype(str)
    classes = sorted(t.unique())
    assert len(classes) == 2, f"binary target expected, got {classes}"
    # orientation: the alphabetically later class is the positive one (AUC is symmetric in this
    # choice only up to 1-AUC, so it is fixed deterministically).
    yb = (t == classes[1]).astype(int).to_numpy()
    X = X.reset_index(drop=True)
    dense = clone(pre).set_params(sparse_threshold=0.0)
    clf = HistGradientBoostingClassifier(random_state=seed) if estimator is None else clone(estimator)
    pipe = Pipeline([("pre", dense), ("clf", clf)])
    if groups is not None:
        cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        splits = cv.split(X, yb, np.asarray(groups))
    else:
        splits = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed).split(X, yb)
    aucs = []
    for tr, te in splits:
        m = clone(pipe).fit(X.iloc[tr], yb[tr])
        aucs.append(roc_auc_score(yb[te], m.predict_proba(X.iloc[te])[:, 1]))
    return float(np.mean(aucs)), float(np.std(aucs))


def race_leakage_auc(X, race, pre, seed=SEED, groups=None, return_std=False, estimator=None):
    """Mean out-of-fold AUROC for predicting race (two classes) from X; (mean, std) if return_std.

    estimator: any sklearn classifier (default HistGradientBoosting); same grouped 5-fold CV."""
    m, s = _leakage(X, race, pre, seed, groups, estimator=estimator)
    return (m, s) if return_std else m


def gender_leakage_auc(X, gender, pre, seed=SEED, groups=None, return_std=False):
    """Same routine for gender (Female vs Male)."""
    m, s = _leakage(X, gender, pre, seed, groups)
    return (m, s) if return_std else m


def plot_top10(rk: pd.DataFrame, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    top = rk.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.barh([es_name(f) for f in top["feature"]], top["cramers_v"], color="#2a6f97")
    for i, v in enumerate(top["cramers_v"]):
        ax.text(v, i, f" {v:.3f}", va="center", fontsize=9)
    ax.set_xlabel("V de Cramér con la raza")
    ax.set_title("Variables que más información de raza contienen")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, top["cramers_v"].max() * 1.15)
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main(seed: int = SEED) -> dict:
    from readmit_audit.data import load_raw
    from readmit_audit.results import update_metrics

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, _, A = split_xya(df)
    groups = df["patient_nbr"]
    m = A["race"].isin(RACE_PAIR)
    Xr, race, gr = X[m], A.loc[m, "race"], groups[m]

    auc, std = race_leakage_auc(Xr, race, build_preprocessor(Xr), seed, gr, return_std=True)
    gauc, gstd = gender_leakage_auc(X, A["gender"], build_preprocessor(X), seed, groups, return_std=True)
    rk = proxy_ranking(Xr, race)
    top5 = rk["feature"].head(TOP_K).tolist()
    Xa = Xr.drop(columns=top5)
    auc_wo = race_leakage_auc(Xa, race, build_preprocessor(Xa), seed, gr)

    tables = RESULTS / "tables"
    figs = RESULTS / "figures"
    tables.mkdir(parents=True, exist_ok=True)
    figs.mkdir(parents=True, exist_ok=True)
    rk.to_csv(tables / "proxies.csv", index=False)
    plot_top10(rk, figs / "proxies_top10.png")
    out = {
        "race_leakage_auc": auc, "race_leakage_auc_std": std, "race_leakage_n": int(m.sum()),
        "gender_leakage_auc": gauc, "gender_leakage_auc_std": gstd,
        "race_leakage_auc_without_top5": auc_wo, "proxy_top5": top5,
    }
    update_metrics(out)
    return out


if __name__ == "__main__":
    print(main())
