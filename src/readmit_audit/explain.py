"""Explainability and fidelity: SHAP (global + local) and a controlled counterfactual check.

Protocol (plausibility != fidelity): Registrar (predict on the real rows) -> Intervenir (set one
feature to a fixed value for every row) -> Comparar (change in probability / decision) -> Validar
(does the model really depend on that feature, as the explanation claims?).

SHAP is computed on the transformed feature matrix in log-odds (raw margin), where additivity is
exact: base + sum(shap) = margin. One-hot columns are summed back to their original feature.
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
import shap
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression

from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED

SAMPLE_N = 2000
STAB_SUB = 1000
TOP_K = 15

ES_NAMES = {
    "number_inpatient": "Hospitalizaciones previas",
    "number_outpatient": "Visitas ambulatorias previas",
    "number_emergency": "Visitas a urgencias",
    "total_visits": "Visitas totales",
    "time_in_hospital": "Días de estancia",
    "num_lab_procedures": "N.º de pruebas de laboratorio",
    "num_procedures": "N.º de procedimientos",
    "num_medications": "N.º de medicamentos",
    "number_diagnoses": "N.º de diagnósticos",
    "n_med_changes": "N.º de cambios de medicación",
    "payer_code": "Pagador (seguro)",
    "medical_specialty": "Especialidad médica",
    "admission_type_id": "Tipo de admisión",
    "admission_source_id": "Origen de la admisión",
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


# Spanish labels for category levels / ID codes (UCI IDS_mapping descriptions, condensed); unknown values fall back to str().
VALUE_ES = {
    "discharge_disposition_id": {
        1: "alta a domicilio", 2: "traslado a otro hospital de agudos", 3: "traslado a centro de enfermería especializada",
        4: "traslado a centro de cuidados intermedios", 5: "traslado a otro centro de internación",
        6: "domicilio con atención domiciliaria", 7: "alta voluntaria (contra consejo médico)",
        8: "domicilio con atención IV domiciliaria", 9: "ingreso como paciente hospitalizado", 15: "traslado a cama transitoria",
        16: "traslado a hospital ambulatorio", 17: "derivación a esta institución para atención ambulatoria", 18: "sin dato (NULL)",
        10: "neonato trasladado a otro hospital", 11: "fallecido", 12: "sigue como paciente o volverá a atención ambulatoria",
        13: "cuidados paliativos en domicilio", 14: "cuidados paliativos en centro médico",
        19: "fallecido en domicilio (hospicio, Medicaid)", 20: "fallecido en centro médico (hospicio, Medicaid)",
        21: "fallecido, lugar desconocido (hospicio, Medicaid)", 26: "desconocido/inválido",
        29: "traslado a hospital de acceso crítico", 30: "traslado a otro tipo de institución de salud",
        22: "traslado a centro de rehabilitación", 23: "traslado a hospital de larga estancia",
        24: "traslado a centro de enfermería (Medicaid)", 25: "sin asignar", 27: "traslado a centro federal",
        28: "traslado a hospital psiquiátrico",
    },
    "admission_type_id": {
        1: "urgencia (emergencia)", 2: "urgencia (urgente)", 3: "programada (electiva)", 4: "recién nacido",
        5: "no disponible", 6: "sin dato (NULL)", 7: "centro de trauma", 8: "sin asignar",
    },
    "admission_source_id": {
        1: "derivación médica", 2: "derivación de clínica", 3: "derivación de aseguradora (HMO)", 4: "traslado desde otro hospital",
        5: "traslado desde centro de enfermería", 6: "traslado desde otro centro de salud", 7: "sala de urgencias",
        8: "orden judicial/policía", 9: "no disponible", 10: "traslado desde hospital de acceso crítico", 11: "parto normal",
        12: "parto prematuro", 13: "bebé enfermo", 14: "nacimiento extrahospitalario", 15: "no disponible",
        17: "sin dato (NULL)", 18: "traslado desde otra agencia de atención domiciliaria",
        19: "reingreso a la misma agencia de atención domiciliaria", 20: "sin asignar", 21: "desconocido/inválido",
        22: "traslado interno desde hospitalización (otra facturación)", 23: "nacido en este hospital",
        24: "nacido fuera de este hospital", 25: "traslado desde centro de cirugía ambulatoria", 26: "traslado desde hospicio",
    },
    "medical_specialty": {
        "InternalMedicine": "Medicina interna", "Emergency/Trauma": "Urgencias/Trauma",
        "Family/GeneralPractice": "Medicina familiar/general", "Cardiology": "Cardiología", "Surgery-General": "Cirugía general",
        "Nephrology": "Nefrología", "Orthopedics": "Ortopedia", "Orthopedics-Reconstructive": "Ortopedia reconstructiva",
        "Radiologist": "Radiología", "Radiology": "Radiología", "Pulmonology": "Neumología", "Psychiatry": "Psiquiatría",
        "Urology": "Urología", "ObstetricsandGynecology": "Obstetricia y ginecología", "Gynecology": "Ginecología",
        "Surgery-Cardiovascular/Thoracic": "Cirugía cardiotorácica", "Surgery-Cardiovascular": "Cirugía cardiovascular",
        "Surgery-Thoracic": "Cirugía torácica", "Gastroenterology": "Gastroenterología", "Surgery-Vascular": "Cirugía vascular",
        "Surgery-Neuro": "Neurocirugía", "PhysicalMedicineandRehabilitation": "Medicina física y rehabilitación",
        "Oncology": "Oncología", "Hematology/Oncology": "Hematología/Oncología", "Hematology": "Hematología",
        "Pediatrics": "Pediatría", "Neurology": "Neurología", "Endocrinology": "Endocrinología", "Pediatrics-Endocrinology": "Endocrinología pediátrica",
        "Otolaryngology": "Otorrinolaringología", "Psychology": "Psicología", "Podiatry": "Podología", "Hospitalist": "Hospitalista",
        "Surgeon": "Cirujano", "Surgery-Plastic": "Cirugía plástica", "Osteopath": "Osteopatía", "Ophthalmology": "Oftalmología",
        "InfectiousDiseases": "Enfermedades infecciosas", "SurgicalSpecialty": "Especialidad quirúrgica",
        "Missing": "sin dato",
    },
    "payer_code": {"MC": "Medicare", "MD": "Medicaid", "SP": "autopago", "Missing": "sin dato", "HM": "HMO", "BC": "Blue Cross",
                   "CP": "seguro de salud (CP)", "UN": "UnitedHealthcare", "CM": "Cigna", "SI": "seguro (SI)", "OG": "gobierno (OG)",
                   "PO": "POS", "WC": "compensación laboral", "DM": "seguro dental/médico (DM)", "OT": "otro", "MP": "seguro (MP)",
                   "CH": "CHAMPUS", "LI": "seguro (LI)", "FR": "seguro (FR)"},
}
_DIAG_ES = {"Circulatory": "Circulatorio", "Respiratory": "Respiratorio", "Digestive": "Digestivo", "Diabetes": "Diabetes",
            "Injury": "Traumatismos", "Musculoskeletal": "Musculoesquelético", "Genitourinary": "Genitourinario",
            "Neoplasms": "Neoplasias", "Other": "Otro"}
for _c in ("diag_1_group", "diag_2_group", "diag_3_group"):
    VALUE_ES[_c] = _DIAG_ES
VALUE_ES["A1Cresult"] = {"0": "no medida", "Norm": "normal", ">7": ">7", ">8": ">8"}
VALUE_ES["max_glu_serum"] = {"0": "no medida", "Norm": "normal", ">200": ">200", ">300": ">300"}
VALUE_ES["change"] = {"Ch": "con cambio", "No": "sin cambio"}
VALUE_ES["diabetesMed"] = {"Yes": "sí", "No": "no"}
_DRUG = {"No": "no", "Steady": "estable", "Up": "aumentada", "Down": "reducida"}
VALUE_ES["insulin"] = VALUE_ES["metformin"] = _DRUG


def value_es(feature: str, value) -> str:
    """Readable Spanish text for a feature value (IDs and category levels); falls back to str(value)."""
    v = value.item() if hasattr(value, "item") else value
    m = VALUE_ES.get(feature, {})
    if v in m:
        return m[v]
    if isinstance(v, float) and v.is_integer() and int(v) in m:
        return m[int(v)]
    return str(v)


def es_label(feature: str) -> str:
    return ES_NAMES.get(feature, feature.replace("_", " "))


# ---------------------------------------------------------------- feature-name mapping
def original_feature(name: str, originals: list[str]) -> str:
    """Map a transformed column ('cat__payer_code_MC') back to its original column ('payer_code').

    The longest original column name that equals the stripped name or is followed by '_' wins, so
    'glyburide-metformin' is never confused with 'glyburide'.
    """
    rest = name.split("__", 1)[-1]
    hits = [c for c in originals if rest == c or rest.startswith(c + "_")]
    if not hits:
        raise KeyError(f"no original feature matches {name!r}")
    return max(hits, key=len)


def readable_feature(name: str, originals: list[str]) -> str:
    """'cat__payer_code_MC' -> 'Pagador (seguro): MC'; numeric columns keep just the label."""
    orig = original_feature(name, originals)
    rest = name.split("__", 1)[-1]
    level = rest[len(orig) + 1:] if rest != orig else ""
    return f"{es_label(orig)}: {level}" if level else es_label(orig)


# ---------------------------------------------------------------- SHAP
def _transform(model, X: pd.DataFrame) -> pd.DataFrame:
    Xt = model[:-1].transform(X)
    if hasattr(Xt, "toarray"):
        Xt = Xt.toarray()
    return pd.DataFrame(np.asarray(Xt, dtype=float), columns=model[:-1].get_feature_names_out(), index=X.index)


def shap_values(model, X: pd.DataFrame, n: int = SAMPLE_N, seed: int = SEED) -> shap.Explanation:
    """SHAP in log-odds on the transformed matrix; samples n rows with the seed if X is larger.

    TreeExplainer for tree models (HGB), LinearExplainer for logistic regression.
    """
    if len(X) > n:
        X = X.sample(n=n, random_state=seed)
    Xt = _transform(model, X)
    est = model[-1]
    if isinstance(est, LogisticRegression):
        ex = shap.LinearExplainer(est, Xt.to_numpy())
        vals = np.asarray(ex.shap_values(Xt.to_numpy()))
    else:
        ex = shap.TreeExplainer(est)
        vals = np.asarray(ex.shap_values(Xt.to_numpy()))
    base = float(np.asarray(ex.expected_value).ravel()[0])
    return shap.Explanation(
        values=vals,
        base_values=np.full(len(Xt), base),
        data=Xt.to_numpy(),
        feature_names=list(Xt.columns),
    )


def aggregate_shap(expl: shap.Explanation, originals: list[str]) -> pd.DataFrame:
    """Sum SHAP values of one-hot columns per original feature (rows x original features)."""
    mapping = [original_feature(c, originals) for c in expl.feature_names]
    df = pd.DataFrame(np.asarray(expl.values), columns=mapping)
    return df.T.groupby(level=0).sum().T


def global_importance(expl: shap.Explanation, originals: list[str]) -> pd.DataFrame:
    """Mean |SHAP| per ORIGINAL feature, sorted descending."""
    agg = aggregate_shap(expl, originals)
    out = agg.abs().mean().rename("mean_abs_shap").rename_axis("feature").reset_index()
    return out.sort_values("mean_abs_shap", ascending=False, kind="stable").reset_index(drop=True)


def shap_stability(model, X: pd.DataFrame, n_rep: int = 5, n_sub: int = STAB_SUB, seed: int = SEED) -> float:
    """Mean pairwise Spearman correlation of the global importance ranking across n_rep subsamples."""
    originals = list(X.columns)
    rng = np.random.default_rng(seed)
    imps = []
    for _ in range(n_rep):
        sub = X.iloc[rng.choice(len(X), size=min(n_sub, len(X)), replace=False)]
        gi = global_importance(shap_values(model, sub, n=len(sub)), originals).set_index("feature")
        imps.append(gi["mean_abs_shap"].reindex(originals).fillna(0.0).to_numpy())
    rhos = [spearmanr(imps[i], imps[j])[0] for i in range(n_rep) for j in range(i + 1, n_rep)]
    return float(np.mean(rhos))


# ---------------------------------------------------------------- counterfactual (professor's protocol)
def counterfactual_test(model, X: pd.DataFrame, feature: str, values: list, threshold: float = 0.5) -> pd.DataFrame:
    """Registrar -> Intervenir -> Comparar: set `feature` to each value for ALL rows and compare.

    Reports mean change, mean/max absolute change in probability and the % of rows whose decision
    (p >= threshold) flips. X is never modified.
    """
    p0 = model.predict_proba(X)[:, 1]
    rows = []
    for v in values:
        Xi = X.copy()
        Xi[feature] = v
        p1 = model.predict_proba(Xi)[:, 1]
        d = p1 - p0
        rows.append({
            "feature": feature,
            "value": v,
            "mean_delta": float(d.mean()),
            "mean_abs_delta": float(np.abs(d).mean()),
            "max_abs_delta": float(np.abs(d).max()),
            "flip_pct": float(100 * np.mean((p0 >= threshold) != (p1 >= threshold))),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- example patient, tables and plots
def choose_example(y, p, thr: float):
    """Flagged true positive whose probability is closest to the median among flagged TPs."""
    y, p = pd.Series(np.asarray(y), index=p.index), pd.Series(p)
    tp = p[(p >= thr) & (y == 1)]
    med = tp.median()
    i = (tp - med).abs().idxmin()  # first minimum in index order: deterministic
    return i, float(tp.loc[i])


def logreg_coefficients(model, originals: list[str], k: int = TOP_K) -> pd.DataFrame:
    """Top-k standardized coefficients (features are scaled; one-hot are 0/1) with readable names."""
    names = model[:-1].get_feature_names_out()
    coef = model[-1].coef_.ravel()
    t = pd.DataFrame({
        "feature": [readable_feature(n, originals) for n in names],
        "coefficient": coef,
        "odds_ratio": np.exp(coef),
    })
    t = t.reindex(t["coefficient"].abs().sort_values(ascending=False, kind="stable").index)
    return t.head(k).reset_index(drop=True)


def _plot_global(gi: pd.DataFrame, path, k: int = TOP_K) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    top = gi.head(k).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.barh([es_label(f) for f in top["feature"]], top["mean_abs_shap"], color="#2b6cb0")
    ax.set_xlabel("Importancia media |SHAP| (log-odds)")
    ax.set_title("Importancia global de las variables (modelo auditado)", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def _plot_local(contrib: pd.Series, row: pd.Series, base: float, prob: float, path, k: int = 10) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = contrib.abs().sort_values(ascending=False).index
    top, rest = order[:k], order[k:]
    vals = [contrib[f] for f in top]
    labels = [f"{es_label(f)} = {row[f]}" for f in top]
    if len(rest):
        vals.append(float(contrib[rest].sum()))
        labels.append(f"Otras {len(rest)} variables")
    vals, labels = vals[::-1], labels[::-1]
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.barh(labels, vals, color=["#c53030" if v > 0 else "#2b6cb0" for v in vals])
    ax.axvline(0, color="0.3", lw=0.8)
    ax.set_xlabel("Contribución SHAP (log-odds): rojo sube el riesgo, azul lo baja")
    ax.set_title(f"Explicación local: verdadero positivo (prob. = {prob:.2f})", fontsize=11)
    ax.text(0.99, 0.02, f"Valor base = {base:.2f} log-odds", transform=ax.transAxes, ha="right", fontsize=8, color="0.3")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main() -> dict:
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import update_metrics

    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    name = metrics["audited_model"]
    thr = metrics[f"{name}_threshold"]
    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, y, _ = split_xya(df)
    idx = joblib.load(RESULTS / "cache" / "split_idx.joblib")
    Xte, yte = X.loc[idx["test"]], y.loc[idx["test"]]
    model = joblib.load(RESULTS / "cache" / f"{name}.joblib")
    originals = list(X.columns)
    (RESULTS / "tables").mkdir(parents=True, exist_ok=True)

    # global
    expl = shap_values(model, Xte, n=SAMPLE_N, seed=SEED)
    gi = global_importance(expl, originals)
    gi.to_csv(RESULTS / "tables" / "shap_global_importance.csv", index=False)
    _plot_global(gi, RESULTS / "figures" / "shap_global.png")

    # local: flagged TP closest to the median predicted probability
    p_te = pd.Series(model.predict_proba(Xte)[:, 1], index=Xte.index)
    ex_idx, ex_prob = choose_example(yte, p_te, thr)
    e1 = shap_values(model, Xte.loc[[ex_idx]], n=1)
    contrib = aggregate_shap(e1, originals).iloc[0]
    _plot_local(contrib, Xte.loc[ex_idx], float(e1.base_values[0]), ex_prob, RESULTS / "figures" / "shap_local_example.png")

    # glass-box view of the logistic regression
    lr = joblib.load(RESULTS / "cache" / "logreg.joblib")
    logreg_coefficients(lr, originals).to_csv(RESULTS / "tables" / "logreg_coefficients.csv", index=False)

    # counterfactual interventions on the full test set
    cf_payer = counterfactual_test(model, Xte, "payer_code", ["MC", "MD", "SP", "Missing"], thr)
    cf_adm = counterfactual_test(model, Xte, "admission_source_id", [1, 7], thr)
    pd.concat([cf_payer, cf_adm]).to_csv(RESULTS / "tables" / "counterfactual_payer_admission.csv", index=False)

    out = {
        "shap_top5": gi["feature"].head(5).tolist(),
        "shap_example_index": int(ex_idx),
        "shap_example_prob": ex_prob,
        "cf_payer_max_mean_abs_delta": float(cf_payer["mean_abs_delta"].max()),
        "cf_payer_flip_pct_max": float(cf_payer["flip_pct"].max()),
        "cf_admission_flip_pct": float(cf_adm["flip_pct"].max()),
        "shap_stability_spearman": shap_stability(model, Xte, n_rep=5, n_sub=STAB_SUB, seed=SEED),
    }
    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
