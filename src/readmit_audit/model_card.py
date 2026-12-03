"""Model card (Spanish, sober) generated from results/metrics.json: no figure is typed by hand.

    python -X utf8 scripts/make_model_card.py

Writes MODEL_CARD.md at the repository root (or inside the results dir when READMIT_RESULTS_DIR is set,
so smoke runs never overwrite the real card). A missing metric is printed as "no disponible".
Numbers use a decimal point and percentages two decimals, as in the article. Design constants (split,
capacities, noise levels, quasi-identifier sets) come from metrics.json (cfg_*) or the code constants.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from readmit_audit.capacity_audit import CAPACITIES
from readmit_audit.config import RESULTS, ROOT
from readmit_audit.fairness import ES_NAMES

NA = "no disponible"
_FNR_KEY = re.compile(r"^cap_fnr_(race|gender|age_group)_(.+)$")
_SCOPE_ES = {"race": "Raza", "gender": "Sexo", "age_group": "Edad"}


class _M:
    """Formatted access to the metrics dict; missing or null values render as NA."""

    def __init__(self, m: dict):
        self.m = m

    def raw(self, k):
        v = self.m.get(k)
        return None if v is None else v

    def n(self, k, nd=3):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{v:.{nd}f}"

    def i(self, k):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{int(round(v)):,}".replace(",", " ")

    def p(self, k, nd=2, scale=1.0):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{v * scale:.{nd}f} %"

    def s(self, k):
        v = self.raw(k)
        return NA if v is None else str(v)

    def ci(self, k, nd=3):
        lo, hi = self.raw(k + "_ci_low"), self.raw(k + "_ci_high")
        if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
            return NA
        return f"[{lo:.{nd}f}; {hi:.{nd}f}]"


def _table(header: list[str], rows: list[list[str]]) -> str:
    line = lambda r: "| " + " | ".join(r) + " |"  # noqa: E731
    return "\n".join([line(header), line(["---"] * len(header)), *[line(r) for r in rows]])


def _group_label(scope: str, key: str) -> str:
    if scope == "age_group":
        return key.replace("_", "–") + " años"
    return ES_NAMES.get(key, key)


def _capacity_fnr_rows(M: _M) -> list[list[str]]:
    """FNR at the assumed capacity with its CI for every reliable group stored in the metrics."""
    rows = []
    for k in M.m:
        mt = _FNR_KEY.match(k)
        if mt and not k.endswith(("_ci_low", "_ci_high")):
            rows.append([_SCOPE_ES[mt.group(1)], _group_label(mt.group(1), mt.group(2)), M.n(k), M.ci(k)])
    order = {s: i for i, s in enumerate(_SCOPE_ES.values())}
    return sorted(rows, key=lambda r: (order[r[0]], r[1]))


def render(metrics: dict) -> str:
    M = _M(metrics)
    aud = metrics.get("audited_model", "hgb")
    aud_name = "gradient boosting por histogramas (HistGradientBoosting, HGB)" if aud == "hgb" else str(aud)
    cap_pct = metrics.get("cfg_capacity_pct")
    cap_txt = M.p("cfg_capacity_pct", 0, 100) if cap_pct is not None else NA
    calls_txt = f"{round(cap_pct * 1000)} llamadas de seguimiento por cada 1 000 altas" if cap_pct is not None else NA
    split = "/".join(M.p(k, 0, 100).replace(" %", "") for k in ("cfg_split_train", "cfg_split_val", "cfg_split_test"))
    sigma = str(max(metrics.get("cfg_noise_sigmas") or [0.5]))
    sk = sigma.replace(".", "_")
    caps = [int(round(c * 100)) for c in CAPACITIES]
    caps_txt = ", ".join(str(c) for c in caps[:-1]) + f" y {caps[-1]} %"
    n_qi2, n_qi3 = len(metrics.get("cfg_kanon_qi2") or []), len(metrics.get("cfg_kanon_qi3") or [])
    out: list[str] = []
    add = out.append

    add("# Ficha del modelo: predicción hipotética de reingreso a 30 días en pacientes con diabetes (GlucoReadmit)\n")
    add("Este documento se genera automáticamente desde results/metrics.json; ninguna cifra se escribe a mano. "
        "Describe únicamente lo que hace este repositorio.\n")
    add("Abreviaturas: AUROC, área bajo la curva ROC; AUPRC, área bajo la curva de precisión y sensibilidad; Brier, error "
        "cuadrático medio de la probabilidad; TPR, tasa de verdaderos positivos (sensibilidad); FPR, tasa de falsos "
        "positivos; tasa de falsos negativos (FNR), igual a 1 menos la TPR; IC, intervalo de confianza del 95 %.\n")

    add("## Uso previsto\n")
    add("El modelo es un ejercicio de auditoría ética sobre un caso hipotético: ordenar a los pacientes diabéticos "
        "dados de alta según su riesgo de reingreso en 30 días para priorizar un seguimiento posterior. "
        "No está desplegado, no fue validado clínicamente y no debe usarse para decidir sobre pacientes reales. "
        f"El {cap_txt} de las altas es una capacidad de llamadas de seguimiento asumida por este proyecto ({calls_txt}); "
        "no son datos hospitalarios y no es capacidad de revisión humana.\n")

    add("## Datos\n")
    add(f"Conjunto público UCI Diabetes 130-US hospitals (1999 a 2008). Filas originales: {M.i('n_raw')}; tras la limpieza: "
        f"{M.i('n_clean')} encuentros de {M.i('n_patients')} pacientes. La división es {split} agrupada por paciente "
        f"(prueba: {M.i('n_test')} encuentros). Tasa de reingreso a 30 días tras la limpieza: {M.p('readmit_rate_clean', 2, 100)}. "
        "La raza, el sexo y la edad no son entradas del modelo; se usan solo para auditar.\n")
    add(_table(["Variable original", "Faltantes", "Porcentaje"], [
        [c, M.i(f"missing_n_{c}"), M.p(f"missing_pct_{c}")] for c in
        ("medical_specialty", "payer_code", "race", "weight")]))
    add("")

    add("## Modelo\n")
    add(f"Modelo auditado: {aud_name}, con pesos de clase balanceados. Umbral de decisión de Youden fijado en "
        f"validación: {M.n(f'{aud}_threshold', 4)}. Se compara con una regresión logística. Existe una versión con calibración "
        "isotónica ajustada en validación; las decisiones se toman con la probabilidad sin calibrar.\n")

    add("## Métricas en el conjunto de prueba\n")
    add(_table(["Métrica", "Regresión logística", "Modelo auditado (HGB)"], [
        ["AUROC", M.n("logreg_test_auroc"), M.n("hgb_test_auroc")],
        ["AUPRC", M.n("logreg_test_auprc"), M.n("hgb_test_auprc")],
        ["Brier", M.n("logreg_test_brier"), M.n("hgb_test_brier")],
        ["Sensibilidad (recall)", M.n("logreg_test_recall"), M.n("hgb_test_recall")],
        ["Precisión", M.n("logreg_test_precision"), M.n("hgb_test_precision")],
        ["Tasa de selección", M.n("logreg_test_selection_rate"), M.n("hgb_test_selection_rate")]]))
    add("")
    add(f"El Brier de un predictor constante igual a la tasa base es {M.n('brier_trivial')}; el del modelo calibrado es "
        f"{M.n('brier_test_calibrated')} y el del modelo sin calibrar es {M.n('brier_test_raw')}. "
        f"La brecha media de calibración sin calibrar es {M.n('calib_gap_overall_raw')} y tras calibrar {M.n('calib_gap_overall_calibrated', 4)}.\n")

    add("## Equidad\n")
    add("Los grupos se consideran confiables si tienen al menos "
        f"{M.i('cfg_min_n')} encuentros y {M.i('cfg_min_pos')} positivos en la prueba; las diferencias se calculan solo entre ellos. "
        "En el umbral de Youden:\n")
    add(_table(["Atributo", "Diferencia de TPR", "Diferencia de FPR"], [
        ["Raza", M.n("fair_race_delta_tpr"), M.n("fair_race_delta_fpr")],
        ["Sexo", M.n("fair_gender_delta_tpr"), M.n("fair_gender_delta_fpr")],
        ["Edad", M.n("fair_age_delta_tpr"), M.n("fair_age_delta_fpr")]]))
    add("")
    add(f"FNR global: {M.n('fair_overall_fnr')}. Por sexo, la FNR de hombres menos la de mujeres es "
        f"{M.n('cluster_fnr_gap_gender')} con IC por remuestreo de pacientes {M.ci('cluster_fnr_gap_gender')}. "
        f"FNR de hombres: {M.n('cluster_fnr_gender_Male')} {M.ci('cluster_fnr_gender_Male')}; de mujeres: "
        f"{M.n('cluster_fnr_gender_Female')} {M.ci('cluster_fnr_gender_Female')}.\n")
    add(f"Las variables de entrada permiten distinguir la raza blanca de la afroamericana: AUROC {M.n('race_leakage_auc')} con gradient boosting y "
        f"{M.n('race_leakage_auc_logreg')} con regresión logística (validación cruzada agrupada por paciente). "
        "Ablaciones sobre el modelo auditado, reentrenado con el mismo procedimiento:\n")
    add(_table(["Variante", "AUROC", "Diferencia de TPR (raza)", "Diferencia de TPR (edad)", "AUROC de fuga de raza"], [
        ["Línea base", M.n("abl_baseline_auroc"), M.n("abl_baseline_race_delta_tpr"), M.n("abl_baseline_age_delta_tpr"),
         M.n("abl_baseline_race_leakage_auc")],
        ["Sin pagador", M.n("abl_nopayer_auroc"), M.n("abl_nopayer_race_delta_tpr"), M.n("abl_nopayer_age_delta_tpr"),
         M.n("abl_nopayer_race_leakage_auc")],
        ["Sin las 5 variables más asociadas a la raza", M.n("abl_notop5_auroc"), M.n("abl_notop5_race_delta_tpr"),
         M.n("abl_notop5_age_delta_tpr"), M.n("abl_notop5_race_leakage_auc")]]))
    add("")

    add("## Operación a la capacidad asumida\n")
    add(f"Se ordena a los pacientes de prueba por la probabilidad del modelo y se marca al {cap_txt} superior. "
        "Esta capacidad es un supuesto del proyecto, no un dato hospitalario. Por cada 1 000 altas: "
        f"readmisiones {M.n('cap_readmissions_per1000', 1)}, detectadas {M.n('cap_detected_per1000', 1)}, "
        f"no detectadas {M.n('cap_missed_per1000', 1)}, falsos positivos {M.n('cap_false_positives_per1000', 1)}. "
        f"Sensibilidad {M.n('cap_recall')}, precisión {M.n('cap_ppv')}, FNR global {M.n('cap_fnr')}.\n")
    add("FNR a esa capacidad por grupo confiable, con IC del 95 % por encuentro:\n")
    add(_table(["Atributo", "Grupo", "FNR", "IC"], _capacity_fnr_rows(M)))
    add("")
    rows = []
    for t in caps:
        rows.append([f"{t} %", M.n(f"cap_sens{t}_detected_per1000", 1), M.n(f"cap_sens{t}_missed_per1000", 1),
                     M.n(f"cap_sens{t}_false_positives_per1000", 1), M.n(f"cap_sens{t}_recall"), M.n(f"cap_sens{t}_ppv"),
                     M.n(f"cap_sens{t}_fnr_Male"), M.n(f"cap_sens{t}_fnr_Female")])
    add(_table(["Capacidad", "Detectadas por 1 000", "No detectadas por 1 000", "Falsos positivos por 1 000", "Sensibilidad",
                "Precisión", "FNR hombres", "FNR mujeres"], rows))
    add("")
    add(f"En el umbral de Youden se marca a {M.n('impact_per1000_flagged', 1)} de cada 1 000 altas, frente a "
        f"{M.n('impact_per1000_capacity', 0)} de capacidad supuesta (exceso de {M.n('impact_per1000_capacity_excess', 1)}).\n")

    add("## Robustez, privacidad y evasión\n")
    add(f"Con ruido gaussiano de {sigma} desviaciones estándar cambia la decisión en {M.i('noise_flip_n_sigma_' + sk)} de "
        f"{M.i('noise_n_test')} encuentros de prueba ({M.p('noise_flip_pct_sigma_' + sk)}). Con un cambio de una sola variable "
        f"editable, la decisión se invierte en {M.i('adv_flip_n_1unit')} de {M.i('adv_n_flagged_sampled')} pacientes marcados de la "
        f"muestra con un cambio de una unidad, en {M.i('adv_flip_n_2unit')} con dos unidades y en {M.i('adv_flip_n_categorical')} "
        f"con un cambio categórico; la variable más sensible es {M.s('adv_top_feature')}. Esto mide la sensibilidad del modelo, "
        "no el comportamiento real de nadie.\n")
    add(f"Ante datos fuera de distribución (variables numéricas multiplicadas por {M.n('cfg_ood_multiplier', 0)}), la probabilidad "
        f"calibrada media pasa de {M.n('ood_cal_mean_prob_id')} a {M.n('ood_cal_mean_prob_ood')}; el detector de anomalías "
        f"IsolationForest marca {M.p('ood_cal_pct_flagged_ood')} de esos casos y {M.p('ood_cal_pct_flagged_id')} de los casos "
        f"normales. La probabilidad sin calibrar pasa de {M.n('id_mean_prob')} a {M.n('ood_mean_prob')}, un desplazamiento hacia "
        "0.5 que no debe leerse como mayor certeza.\n")
    add(f"Reidentificación (un registro por paciente, {M.i('kanon_n_patients')} pacientes): con edad, sexo y raza hay "
        f"{M.i('kanon_qi1_n_unique')} pacientes únicos; con {n_qi2} cuasi-identificadores, {M.i('kanon_qi2_n_unique')}; con {n_qi3}, "
        f"{M.i('kanon_qi3_n_unique')} ({M.p('kanon_qi3_pct_unique')}). AUROC del ataque de inferencia de pertenencia: "
        f"{M.n('mia_auc_hgb')} para el modelo auditado.\n")
    add(f"Simulación de escalamiento: la banda de incertidumbre marcaría {M.i('abstention_n_escalated')} de {M.i('abstention_n_total')} "
        f"casos de prueba ({M.p('abstention_pct_escalated')}) y la regla por capacidad marcaría {M.i('abstention_cap10_n_escalated')}; "
        "no hay un proceso de revisión humana implementado en este repositorio.\n")

    top5 = metrics.get("shap_top5")
    top5_txt = ", ".join(str(x) for x in top5) if isinstance(top5, list) and top5 else NA
    add("## Explicabilidad\n")
    add(f"Las cinco variables con mayor importancia global SHAP en una muestra de {M.i('cfg_shap_sample')} encuentros son, en "
        f"orden: {top5_txt}. La estabilidad del ranking, medida con la correlación de Spearman, es {M.n('shap_stability_spearman')}. "
        "La importancia global no muestra cuántas decisiones cambian.\n")
    add(f"Prueba contrafactual sobre {M.i('cf_n_test')} encuentros de prueba: al cambiar el pagador, la decisión se invierte como "
        f"máximo en {M.p('cf_payer_flip_pct_max')} ({M.i('cf_payer_flip_n_max')} encuentros); al cambiar la procedencia del "
        f"ingreso, en {M.p('cf_admission_flip_pct')} ({M.i('cf_admission_flip_n')} encuentros). Los porcentajes del pagador y de "
        "la procedencia son máximos sobre los valores probados.\n")

    add("## Límites\n")
    add("- Los datos son de hospitales de Estados Unidos entre 1999 y 2008; no hay validación externa ni temporal.\n"
        "- La etiqueta es un reingreso a 30 días registrado en la misma base; no mide necesidad clínica.\n"
        f"- El AUROC del modelo auditado es {M.n('hgb_test_auroc')}: la capacidad de ordenar es modesta.\n"
        "- Los grupos con pocos encuentros o pocos positivos no se interpretan; las categorías de raza son las registradas en los datos.\n"
        "- Las pruebas de evasión y de ruido miden sensibilidad del modelo, no conductas observadas.\n"
        "- Los intervalos por encuentro tratan las filas como independientes; los intervalos por paciente remuestrean pacientes completos.\n")

    add("## Supuestos\n")
    add(f"- Capacidad de llamadas de seguimiento del {cap_txt} de las altas ({calls_txt}): supuesto del proyecto, no son datos de un hospital ni capacidad de revisión humana; la tabla de sensibilidad "
        f"muestra {caps_txt}.\n"
        f"- Semilla {M.s('cfg_seed')}; réplicas bootstrap: {M.i('cfg_n_boot_fairness')} por encuentro en las métricas de equidad por grupo, "
        f"{M.i('cfg_n_boot_mitigation')} por encuentro en los IC de la ΔTPR de las mitigaciones, {M.i('cluster_n_boot')} por paciente "
        f"en la FNR por grupo y {M.i('mitigp_n_boot')} por paciente en el contraste pareado de las mitigaciones.\n"
        "- El umbral de decisión se fija en validación y no se modifica en la prueba.\n")
    return "\n".join(out).rstrip() + "\n"


def output_path() -> Path:
    return (RESULTS if os.environ.get("READMIT_RESULTS_DIR") else ROOT) / "MODEL_CARD.md"


def main() -> None:
    m = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    path = output_path()
    path.write_text(render(m), encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
