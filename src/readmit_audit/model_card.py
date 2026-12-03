"""Model card (Spanish, sober) generated from results/metrics.json: no figure is typed by hand.

    python -X utf8 scripts/make_model_card.py

Writes MODEL_CARD.md at the repository root (or inside the results dir when READMIT_RESULTS_DIR is set,
so smoke runs never overwrite the real card). A missing metric is printed as "no disponible".
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from readmit_audit.config import RESULTS, ROOT

NA = "no disponible"
RACE_ES = {"Caucasian": "blanca", "AfricanAmerican": "afroamericana", "Hispanic": "hispana"}


class _M:
    """Formatted access to the metrics dict; missing or null values render as NA."""

    def __init__(self, m: dict):
        self.m = m

    def raw(self, k):
        v = self.m.get(k)
        return None if v is None else v

    def n(self, k, nd=3):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{v:.{nd}f}".replace(".", ",")

    def i(self, k):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{int(round(v)):,}".replace(",", " ")

    def p(self, k, nd=1, scale=1.0):
        v = self.raw(k)
        return NA if not isinstance(v, (int, float)) else f"{v * scale:.{nd}f}".replace(".", ",") + " %"

    def s(self, k):
        v = self.raw(k)
        return NA if v is None else str(v)

    def ci(self, k, nd=3):
        lo, hi = self.raw(k + "_ci_low"), self.raw(k + "_ci_high")
        if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
            return NA
        return f"[{lo:.{nd}f}; {hi:.{nd}f}]".replace(".", ",")


def _table(header: list[str], rows: list[list[str]]) -> str:
    line = lambda r: "| " + " | ".join(r) + " |"  # noqa: E731
    return "\n".join([line(header), line(["---"] * len(header)), *[line(r) for r in rows]])


def render(metrics: dict) -> str:
    M = _M(metrics)
    aud = metrics.get("audited_model", "hgb")
    cap_pct = metrics.get("cfg_capacity_pct")
    cap_txt = M.p("cfg_capacity_pct", 0, 100) if cap_pct is not None else NA
    out: list[str] = []
    add = out.append

    add("# Ficha del modelo: predicción hipotética de reingreso a 30 días en pacientes con diabetes (GlucoReadmit)\n")
    add("Este documento se genera automáticamente desde results/metrics.json; ninguna cifra se escribe a mano. "
        "Describe únicamente lo que hace este repositorio.\n")

    add("## Uso previsto\n")
    add("El modelo es un ejercicio de auditoría ética sobre un caso hipotético: ordenar a los pacientes diabéticos "
        "dados de alta según su riesgo de reingreso en 30 días para priorizar un seguimiento posterior. "
        "No está desplegado, no fue validado clínicamente y no debe usarse para decidir sobre pacientes reales. "
        f"La capacidad de revisión del {cap_txt} de las altas es un supuesto de este proyecto; no son datos hospitalarios.\n")

    add("## Datos\n")
    add(f"Conjunto público UCI Diabetes 130-US hospitals (1999 a 2008). Filas originales: {M.i('n_raw')}; tras la limpieza: "
        f"{M.i('n_clean')} encuentros de {M.i('n_patients')} pacientes. La división es 70/15/15 agrupada por paciente "
        f"(prueba: {M.i('n_test')} encuentros). Tasa de reingreso a 30 días tras la limpieza: {M.p('readmit_rate_clean', 1, 100)}. "
        "La raza, el sexo y la edad no son entradas del modelo; se usan solo para auditar.\n")
    add(_table(["Variable original", "Faltantes", "Porcentaje"], [
        [c, M.i(f"missing_n_{c}"), M.p(f"missing_pct_{c}", 1)] for c in
        ("medical_specialty", "payer_code", "race", "weight")]))
    add("")

    add("## Modelo\n")
    add(f"Modelo auditado: {aud} (gradient boosting con pesos de clase balanceados). Umbral de decisión de Youden fijado en "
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
    add(f"Tasa de falsos negativos global: {M.n('fair_overall_fnr')}. Por sexo, la FNR de hombres menos la de mujeres es "
        f"{M.n('cluster_fnr_gap_gender')} con intervalo del 95 % por remuestreo de pacientes {M.ci('cluster_fnr_gap_gender')}. "
        f"FNR de hombres: {M.n('cluster_fnr_gender_Male')} {M.ci('cluster_fnr_gender_Male')}; de mujeres: "
        f"{M.n('cluster_fnr_gender_Female')} {M.ci('cluster_fnr_gender_Female')}.\n")
    add(f"Las variables de entrada permiten reconstruir la raza: AUROC {M.n('race_leakage_auc')} con gradient boosting y "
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
        f"Sensibilidad {M.n('cap_recall')}, precisión {M.n('cap_ppv')}, FNR global {M.n('cap_fnr')}; "
        f"FNR de hombres {M.n('cap_fnr_Male')} y de mujeres {M.n('cap_fnr_Female')}.\n")
    rows = []
    for t in (5, 10, 20, 30, 40):
        rows.append([f"{t} %", M.n(f"cap_sens{t}_detected_per1000", 1), M.n(f"cap_sens{t}_missed_per1000", 1),
                     M.n(f"cap_sens{t}_false_positives_per1000", 1), M.n(f"cap_sens{t}_recall"), M.n(f"cap_sens{t}_ppv"),
                     M.n(f"cap_sens{t}_fnr_Male"), M.n(f"cap_sens{t}_fnr_Female")])
    add(_table(["Capacidad", "Detectadas por 1 000", "No detectadas por 1 000", "Falsos positivos por 1 000", "Sensibilidad",
                "Precisión", "FNR hombres", "FNR mujeres"], rows))
    add("")
    add(f"En el umbral de Youden se marca a {M.n('impact_per1000_flagged', 1)} de cada 1 000 altas, frente a "
        f"{M.n('impact_per1000_capacity', 0)} que se pueden revisar según el supuesto (exceso de {M.n('impact_per1000_capacity_excess', 1)}).\n")

    add("## Robustez, privacidad y evasión\n")
    add(f"Con ruido gaussiano de 0,5 desviaciones estándar cambia la decisión en {M.i('noise_flip_n_sigma_0_5')} de {M.i('noise_n_test')} "
        f"encuentros de prueba ({M.p('noise_flip_pct_sigma_0_5', 1)}). Con un cambio de una sola variable editable, la decisión se invierte en "
        f"{M.i('adv_flip_n_1unit')} de {M.i('adv_n_flagged_sampled')} pacientes marcados de la muestra con un cambio de una unidad, en "
        f"{M.i('adv_flip_n_2unit')} con dos unidades y en {M.i('adv_flip_n_categorical')} con un cambio categórico; la variable más sensible es "
        f"{M.s('adv_top_feature')}. Esto mide la sensibilidad del modelo, no el comportamiento real de nadie.\n")
    add(f"Ante datos fuera de distribución (variables numéricas multiplicadas por {M.n('cfg_ood_multiplier', 0)}), la probabilidad calibrada media pasa de "
        f"{M.n('ood_cal_mean_prob_id')} a {M.n('ood_cal_mean_prob_ood')}; el IsolationForest marca {M.p('ood_cal_pct_flagged_ood', 1)} de esos casos "
        f"y {M.p('ood_cal_pct_flagged_id', 1)} de los casos normales. La probabilidad sin calibrar pasa de {M.n('id_mean_prob')} a {M.n('ood_mean_prob')}, "
        "un desplazamiento hacia 0,5 que no debe leerse como mayor certeza.\n")
    add(f"Reidentificación (un registro por paciente, {M.i('kanon_n_patients')} pacientes): con edad, sexo y raza hay {M.i('kanon_qi1_n_unique')} "
        f"pacientes únicos; con cinco cuasi-identificadores, {M.i('kanon_qi2_n_unique')}; con nueve, {M.i('kanon_qi3_n_unique')} "
        f"({M.p('kanon_qi3_pct_unique', 1)}). AUROC del ataque de inferencia de pertenencia: {M.n('mia_auc_hgb')} para el modelo auditado.\n")
    add(f"Escalamiento a revisión humana: la banda de incertidumbre escala {M.i('abstention_n_escalated')} de {M.i('abstention_n_total')} "
        f"casos de prueba ({M.p('abstention_pct_escalated', 1)}); la regla por capacidad escala {M.i('abstention_cap10_n_escalated')}.\n")

    add("## Límites\n")
    add("- Los datos son de hospitales de Estados Unidos entre 1999 y 2008; no hay validación externa ni temporal.\n"
        "- La etiqueta es un reingreso a 30 días registrado en la misma base; no mide necesidad clínica.\n"
        f"- El AUROC del modelo auditado es {M.n('hgb_test_auroc')}: la capacidad de ordenar es modesta.\n"
        "- Los grupos con pocos encuentros o pocos positivos no se interpretan; las categorías de raza son las registradas en los datos.\n"
        "- Las pruebas de evasión y de ruido miden sensibilidad del modelo, no conductas observadas.\n"
        "- Los intervalos por encuentro tratan las filas como independientes; los intervalos por paciente remuestrean pacientes completos.\n")

    add("## Supuestos\n")
    add(f"- Capacidad de revisión del {cap_txt} de las altas: supuesto del proyecto, no son datos de un hospital; la tabla de sensibilidad "
        "muestra 5, 10, 20, 30 y 40 %.\n"
        f"- Semilla {M.s('cfg_seed')}; réplicas bootstrap: {M.i('cfg_n_boot_fairness')} por encuentro y {M.i('cluster_n_boot')} por paciente.\n"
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
