---
title: "Material suplementario — Auditoría ética de inteligencia artificial: discriminación en reingresos de pacientes con diabetes"
---

Este material acompaña al artículo y contiene el detalle que no cabe en él. Todas las cifras se generan desde `results/metrics.json` y `results/tables/*.csv` del repositorio https://github.com/AlfredoZC/glucoreadmit-ethical-audit, por lo que coinciden con el artículo. Las figuras están en `results/figures/`.

## S1. Stakeholders

El ecosistema de decisión del curso distingue nueve actores en tres capas: origen (proveedor de datos, científico de datos, desarrollador), integración (proveedor del modelo, fabricante, empresa, institución) y aplicación (profesional y paciente o usuario). A ellos se suman el comité de ética, la familia, las aseguradoras y los reguladores. La {{ref:s_stake}} detalla intereses, beneficios, daños, poder y conflictos.

{{table:s_stake}}

Los conflictos centrales son tres:

- **Institución y aseguradoras frente a paciente.** La eficiencia (menos reingresos, menos costos) puede imponerse a la equidad; el paciente soporta el falso negativo y no participa en el diseño.
- **Carga del personal frente a supervisión.** Con el umbral de Youden el modelo marca una fracción {{m:fair_overall_selection_rate:f3}} de las altas; si el personal no puede revisar ese volumen, la supervisión se vuelve una aprobación automática.
- **Transparencia comercial frente a explicabilidad.** El proveedor puede resistirse a publicar la ficha de modelo o las pruebas de fidelidad.

## S2. Matriz de riesgos

La {{ref:s_risks}} es el registro de riesgos con probabilidad, impacto, nivel, indicador, mitigación y responsable. Los cuatro riesgos críticos coinciden con los de la Tabla 4 del artículo.

{{table:s_risks}}

## S3. Seguridad: modelo de amenazas, lista de verificación y robustez

La {{ref:s_security}} aplica la lista de ocho puntos para ingenieros de IA del curso y las amenazas por etapa del ciclo de vida. La arquitectura de siete pasos del curso se concreta así: datos seudonimizados → minimización (sin pagador ni atributos sensibles) → validación de entrada (esquema, rango y detector fuera de distribución) → inferencia del modelo → salida calibrada con explicación → autorización humana (HITL) → monitoreo (registro, deriva y equidad).

{{table:s_security}}

La robustez se midió con ruido gaussiano ({{ref:s_noise}}) y con entradas fuera de distribución ({{ref:s_ood}}). Con el ruido más intenso el AUROC del modelo auditado baja a {{m:noise_auroc_sigma_0_5:f3}} y cambia el {{m:noise_flip_pct_sigma_0_5:f2}} % de las decisiones. Ante entradas fuera de distribución la probabilidad media sube de {{m:id_mean_prob:f3}} a {{m:ood_mean_prob:f3}}: el modelo no dice «no lo sé» (ilusión de certeza). La prueba es sintética (variables multiplicadas por {{m:cfg_ood_multiplier:f2}}) y no sustituye la validación en hospitales bolivianos; como mitigación adicional se propone la exposición a valores atípicos (Outlier Exposure) en el reentrenamiento.

{{table:s_noise}}

{{table:s_ood}}

La calibración isotónica reduce la brecha global de calibración de {{m:calib_gap_overall_raw:f3}} a {{m:calib_gap_overall_calibrated:f3}} y el Brier de {{m:brier_test_raw:f3}} a {{m:brier_test_calibrated:f3}}, con un AUROC de {{m:auroc_test_calibrated:f3}}; la {{ref:s_calib}} muestra la calibración por grupo. Como la calibración isotónica produce mesetas, muchas altas comparten la misma probabilidad calibrada en el umbral (semiancho efectivo de la regla de capacidad: {{m:abstention_cap10_halfwidth:f2}}); por eso el desempate de la regla de capacidad usa la distancia de la probabilidad sin calibrar al umbral original. La banda fija de ±{{m:cfg_abstention_halfwidth:f2}} escala el {{m:abstention_pct_escalated:f2}} % de los casos, mientras la regla de capacidad escala el {{m:abstention_cap10_pct_escalated:f2}} % con un AUROC del resto de {{m:abstention_cap10_auroc_rest:f3}}.

{{table:s_calib}}

El Blueprint del ingeniero de IA ético del curso se aplica así:

- **Métricas de equidad en el peor subgrupo:** la FNR interseccional máxima es {{m:fair_intersectional_fnr_max:f3}} (celda {{m:fair_intersectional_fnr_max_group}}), frente a {{m:fair_overall_fnr:f3}} global.
- **Calibración de certeza:** detector fuera de distribución con AUROC {{m:ood_detection_auroc:f3}} antes de emitir la predicción.
- **Inmunización de datos:** procedencia y validación de los datos de reentrenamiento; exposición a valores atípicos.
- **Auditoría de memorización:** brecha entre entrenamiento y prueba de {{m:train_test_gap_hgb:f3}} (HGB) y {{m:train_test_gap_logreg:f3}} (RL); ataque de membresía en el azar ({{m:mia_auc_hgb:f3}}).

## S4. Marco normativo

{{table:s_norm}}

Sobre la clasificación de riesgo: el Anexo III, apartado 5, letra a, del Reglamento (UE) 2024/1689 cubre los sistemas usados por autoridades públicas, o en su nombre, para evaluar el derecho a prestaciones y servicios públicos esenciales, incluidos los servicios de asistencia sanitaria. Un predictor de reingreso no figura literalmente; sería de alto riesgo por esa vía solo si condiciona el acceso a prestaciones públicas, y por el Anexo I si se certifica como software de un producto sanitario. Según la modificación de 2026 (Reglamento (UE) 2026/1744), las obligaciones del capítulo III se aplican desde el 02-12-2027 (Anexo III) y el 02-08-2028 (Anexo I). En Bolivia no existe una ley integral de protección de datos personales [@bolivia_datos_dlapiper2026]; la protección se apoya en la Constitución [@cpe2009], cuya Acción de Protección de Privacidad analiza @bohorquez2024, y en normas sectoriales como la @ley164_2011.

Sobre el art. 22 del RGPD: si la revisión humana es real, competente y capaz de cambiar la decisión, la sugerencia no es una decisión «basada únicamente» en el tratamiento automatizado y el art. 22 no se activa [@edpb2018automated]. Si el profesional solo firma la sugerencia, la decisión se vuelve automatizada y el paciente tiene derecho a intervención humana, a expresar su punto de vista y a impugnar (art. 22.3). El art. 86 del Reglamento de IA añade el derecho a una explicación clara del papel del sistema en la decisión.

## S5. Equidad ampliada

Las Tablas {{ref:s_fair_race}} a {{ref:s_fair_inter}} muestran todas las métricas por grupo con sus intervalos. La brecha racial del artículo (ΔTPR {{m:fair_race_delta_tpr:f3}}) compara el grupo blanco con el hispano, que tiene pocos positivos y un intervalo amplio; asiáticos, otra y desconocida no alcanzan muestra suficiente. Las brechas «máximo menos mínimo» crecen con el número de grupos, por lo que la edad, con más tramos, tiende a mostrar brechas mayores. Las diferencias de selección (paridad demográfica) son {{m:fair_race_dp_diff:f3}} por raza, {{m:fair_gender_dp_diff:f3}} por sexo y {{m:fair_age_dp_diff:f3}} por edad; las de PPV, {{m:fair_race_ppv_gap:f3}}, {{m:fair_gender_ppv_gap:f3}} y {{m:fair_age_ppv_gap:f3}}.

![Figura S1. Tasa de falsos negativos por raza, sexo y edad con intervalos bootstrap](results/figures/fnr_by_group.png)

**Figura S1.** Tasa de falsos negativos por grupo en el conjunto de prueba (puntos huecos: muestra insuficiente).

{{table:s_fair_race}}

{{table:s_fair_gender}}

{{table:s_fair_age}}

{{table:s_fair_inter}}

El sesgo de etiqueta se replicó con los datos sintéticos públicos de @obermeyer_data2019 (deciles en results/tables/obermeyer_label_bias.csv): con el mismo tamaño de selección ({{m:obermeyer_n_top3_cost:int}} pacientes), la proporción de pacientes negros es {{m:obermeyer_black_share_top3_cost:f3}} al ordenar por costo y {{m:obermeyer_black_share_top3_need:f3}} al ordenar por necesidad. La fuga de raza se midió solo entre las categorías blanca y afroamericana ({{m:race_leakage_n:int}} encuentros); los cinco proxies principales por V de Cramér son `medical_specialty`, `payer_code`, `admission_type_id`, `admission_source_id` y `number_diagnoses`.
![Figura S2. Variables de entrada más asociadas con la raza](results/figures/proxies_top10.png)

**Figura S2.** V de Cramér entre cada variable de entrada y la raza (blanca o afroamericana).

La {{ref:s_mitig}} muestra todas las técnicas para raza, edad y sexo, con ΔFPR y tasa de selección. La reponderación eleva la selección y ΔFPR en raza; los umbrales por grupo y CorrelationRemover usan el atributo al decidir; el gradiente exponenciado [@agarwal2018], implementado con Fairlearn [@weerts2023], es negativo para raza y edad y positivo para sexo. Todos los intervalos se superponen con la línea base.

{{table:s_mitig}}

![Figura S3. Compromiso entre equidad y exactitud de las mitigaciones](results/figures/pareto_tradeoff.png)

**Figura S3.** Exactitud balanceada frente a ΔTPR para cada mitigación (raza y edad agrupadas).

## S6. Privacidad

{{table:s_kanon}}

{{table:s_mia}}

En el ejemplo de diabetes del curso, anonimizar conserva el valor estadístico pero impide volver a la persona; GlucoReadmit necesita lo contrario en producción (seguimiento, auditoría de decisiones individuales, derechos de acceso y rectificación), por lo que se seudonimiza y se anonimiza solo para publicar o investigar. La gobernanza del dato sigue el ciclo del curso: minimizar → cifrar → aislar → autorizar → validar → monitorear → eliminar, con retención limitada al periodo del piloto y registro de accesos. La base legal es la asistencia sanitaria (art. 9.2.h del RGPD) y no el consentimiento, porque retirar un dato de un modelo entrenado no siempre es posible. La privacidad diferencial y los límites de consulta son mitigaciones opcionales frente a la inversión del modelo.

## S7. Explicabilidad

{{table:s_shap}}

![Figura S4. Explicación local SHAP de un paciente de ejemplo](results/figures/shap_local_example.png)

**Figura S4.** Explicación local para el paciente de prueba número {{m:shap_example_index:int}}, con probabilidad sin calibrar {{m:shap_example_prob:f3}}: las barras muestran qué variables elevan o reducen su riesgo. Esta es la vista para el clínico; el paciente recibe una explicación contrafactual accionable y el auditor la importancia global con las pruebas de fidelidad.

{{table:s_cf}}

El pagador ocupa un lugar intermedio en la importancia global ({{ref:s_shap}}), pero fijarlo cambia hasta el {{m:cf_payer_flip_pct_max:f2}} % de las decisiones, más que el origen de la admisión ({{m:cf_admission_flip_pct:f2}} %): la explicación global es plausible pero subestima su influencia, por lo que se exige fidelidad y se retira el pagador. La estabilidad del orden SHAP entre submuestras es alta (Spearman {{m:shap_stability_spearman:f3}}) [@lundberg2020]. La pirámide del curso se cubre así: explicabilidad (SHAP local), interpretabilidad (RL como caja de cristal), transparencia (ficha de modelo), auditabilidad (este material y el código) y trazabilidad (registro de cada sugerencia).

## S8. Condiciones de despliegue medibles

La {{ref:s_conditions}} amplía la Tabla 6 del artículo con la misma codificación (C1 a C10) que usa la matriz de auditoría (Tabla 4 del artículo).

{{table:s_conditions}}

## S9. Trazabilidad de conceptos del curso

{{table:s_trace}}

## S10. Reproducibilidad

- Código, resultados y este material: https://github.com/AlfredoZC/glucoreadmit-ethical-audit
- Datos: conjunto público UCI Diabetes 130-US hospitals [@clore2014]; los datos sintéticos de Obermeyer se descargan de su repositorio público [@obermeyer_data2019] y no se redistribuyen.
- Semilla aleatoria: {{m:cfg_seed:int}}; réplicas bootstrap: {{m:cfg_n_boot_fairness:int}} (equidad) y {{m:cfg_n_boot_mitigation:int}} (mitigación).
- Versiones de Python y de las librerías (scikit-learn, Fairlearn, SHAP, pandas, NumPy): clave `versions` de `results/metrics.json` y `pyproject.toml`.
- Ejecución completa: `python scripts/run_all.py` (escribe `results/metrics.json`, tablas y figuras); artículo: `python paper/build_docx.py`; este material: `python paper/build_supplement.py`.
