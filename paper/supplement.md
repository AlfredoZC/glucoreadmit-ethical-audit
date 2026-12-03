---
title: "Material suplementario — Auditoría ética de inteligencia artificial: discriminación en reingresos de pacientes con diabetes"
---

Este material acompaña al artículo y contiene el detalle que no cabe en él. Todas las cifras se generan desde `results/metrics.json` y los CSV de `results/tables/` del repositorio https://github.com/AlfredoZC/glucoreadmit-ethical-audit, por lo que coinciden con el artículo. Las figuras están en `results/figures/`.

## S1. Stakeholders

El ecosistema de decisión distingue nueve actores en tres capas: origen (proveedor de datos, científico de datos, desarrollador), integración (proveedor del modelo, fabricante o integrador, empresa comercial, institución) y aplicación (profesional y paciente o usuario, con su familia). Fuera del ecosistema actúan el comité de ética, las aseguradoras y los reguladores. Son los mismos actores de la Tabla 2 del artículo; la {{ref:s_stake}} detalla intereses, beneficios, daños, poder y conflictos.

{{table:s_stake}}

Los conflictos centrales son tres:

- **Institución y aseguradoras frente a paciente.** La eficiencia (menos reingresos, menos costos) puede imponerse a la equidad; el paciente soporta el falso negativo y no participa en el diseño.
- **Carga del personal frente a supervisión.** Con el umbral de Youden el modelo marca una fracción {{m:fair_overall_selection_rate:f3}} de las altas; si el personal no puede revisar ese volumen, la supervisión se vuelve una aprobación automática.
- **Transparencia comercial frente a explicabilidad.** El proveedor puede resistirse a publicar la ficha de modelo o las pruebas de fidelidad.

## S2. Matriz de riesgos

La {{ref:s_risks}} amplía la matriz de riesgos de la Tabla 3 del artículo con indicador, mitigación y responsable, y usa la misma escala. Probabilidad: baja si no hay mecanismo conocido, media si el mecanismo solo se vio en pruebas simuladas, o si requiere un ataque, un desvío de uso o un hecho futuro, y alta si se observa en los datos reales o si el uso propuesto lo presupone. Los diez riesgos cumplen la definición: son altos C1 y C8 porque el uso los presupone (trasladar el modelo a Bolivia; mostrar pocas variables al clínico) y C2, C3 y C4 porque se observan en los datos; son medios C7, visto solo con ruido y ediciones simuladas, y C5, C6, C9 y C10, que requieren un ataque, un desvío o un hecho futuro. Impacto: bajo si es ineficiencia, medio si el daño es reversible, alto si afecta la salud o los derechos de un grupo y muy alto si es grave y masivo. El nivel es el producto de ambos, con valores de B = 1, M = 2, A = 3 y MA = 4: crítico desde 8, alto de 5 a 7, medio de 3 a 4, bajo hasta 2. Los riesgos críticos son los mismos del artículo. Las probabilidades y los impactos son un juicio del autor, no una estimación estadística.

{{table:s_risks}}

## S3. Seguridad: modelo de amenazas, lista de verificación y robustez

La {{ref:s_security}} aplica la lista de ocho puntos para ingenieros de IA del curso y las amenazas por etapa del ciclo de vida. La arquitectura de siete pasos del curso se concreta así: datos seudonimizados → minimización (sin pagador ni atributos sensibles) → validación de entrada (esquema, rango y detector fuera de distribución) → inferencia del modelo → salida calibrada con explicación → autorización humana (HITL) → monitoreo (registro, deriva y equidad).

{{table:s_security}}

La prueba de evasión ({{ref:s_adv}}, en S11) toma {{m:adv_n_flagged_sampled:int}} pacientes marcados y cambia una sola entrada editable por vez: el {{m:adv_flip_pct_1unit:f2}} % se desmarca al cambiar en una unidad alguno de los seis conteos, con dos unidades el {{m:adv_flip_pct_2unit:f2}} % y al sustituir el origen de la admisión o el destino al alta el {{m:adv_flip_pct_categorical:f2}} %; la variable más sensible es `{{m:adv_top_feature}}` (hospitalizaciones previas). Muchos marcados están cerca del umbral, por lo que un error de registro o una edición interesada basta para cambiar la decisión. La robustez se midió además con ruido gaussiano ({{ref:s_noise}}) y con entradas fuera de distribución ({{ref:s_ood}}). Con el ruido más intenso el AUROC del modelo auditado baja a {{m:noise_auroc_sigma_0_5:f3}} y cambia el {{m:noise_flip_pct_sigma_0_5:f2}} % de las decisiones. Con el corte fijo de la capacidad supuesta ({{m:cap_score_cutoff:f3}}; {{ref:s_robcap}}) cambia el {{m:noise_cap_flip_pct_sigma_0_5:f2}} % (n = {{m:noise_cap_flip_n_sigma_0_5:int}}), pero ese total se diluye entre los muchos no marcados: salen {{m:noise_cap_left_n_sigma_0_5:int}} de los {{m:noise_cap_n_flagged:int}} marcados ({{m:noise_cap_left_pct_sigma_0_5:f2}} %), una proporción mayor que con el umbral auditado, y entran {{m:noise_cap_entered_n_sigma_0_5:int}}, de modo que el corte marca más altas que la capacidad. Con ese corte, cambiar en una unidad alguno de los seis conteos desmarca al {{m:adv_cap_flip_pct_1unit:f2}} % (n = {{m:adv_cap_flip_n_1unit:int}}) de los {{m:adv_cap_n_flagged_sampled:int}} marcados, también más que con el umbral auditado (muestra de {{m:adv_n_flagged_sampled:int}}). La condición C7 no se cumple en ninguno de los dos puntos. Ante entradas fuera de distribución la probabilidad calibrada media pasa de {{m:ood_cal_mean_prob_id:f3}} a {{m:ood_cal_mean_prob_ood:f3}} y la proporción de probabilidades extremas (menores de 0.05 o mayores de 0.95) baja del {{m:ood_cal_pct_confident_id:f2}} % al {{m:ood_cal_pct_confident_ood:f2}} %: no hay más certeza, sino un modelo que no avisa de que la entrada es anómala, el fracaso silencioso del curso. El detector señala el {{m:ood_cal_pct_flagged_ood:f2}} % de los casos atípicos y el {{m:ood_cal_pct_flagged_id:f2}} % de los normales. La probabilidad sin calibrar pasa de {{m:id_mean_prob:f3}} a {{m:ood_mean_prob:f3}}, un desplazamiento hacia un medio que no debe leerse como certeza. La prueba es sintética (variables multiplicadas por {{m:cfg_ood_multiplier:f2}}) y no sustituye la validación en hospitales bolivianos; como mitigación adicional se propone la exposición a valores atípicos (Outlier Exposure) en el reentrenamiento.

{{table:s_noise}}

{{table:s_ood}}

La calibración isotónica reduce la brecha global de calibración de {{m:calib_gap_overall_raw:f3}} a {{m:calib_gap_overall_calibrated:f3}} y el Brier de {{m:brier_test_raw:f3}} a {{m:brier_test_calibrated:f3}}, con un AUROC de {{m:auroc_test_calibrated:f3}}; la {{ref:s_calib}} muestra la calibración por grupo antes y después de calibrar: la brecha calibrada supera {{m:cfg_eo_difference_bound:f2}} en valor absoluto solo en grupos pequeños (hispano, [20-30) y [10-20)), por lo que la condición C3 no se cumple hoy. Como la calibración isotónica produce mesetas, muchas altas comparten la misma probabilidad calibrada en el umbral (semiancho efectivo de la regla de capacidad: {{m:abstention_cap10_halfwidth:f2}}); por eso el desempate de la regla de capacidad usa la distancia de la probabilidad sin calibrar al umbral original. La banda fija de ±{{m:cfg_abstention_halfwidth:f2}} escala el {{m:abstention_pct_escalated:f2}} % de los casos, mientras la regla de capacidad escala el {{m:abstention_cap10_pct_escalated:f2}} % con un AUROC del resto de {{m:abstention_cap10_auroc_rest:f3}}.

{{table:s_calib}}

El Blueprint del ingeniero de IA ético del curso se aplica así:

- **Métricas de equidad en el peor subgrupo:** la FNR interseccional máxima es {{m:fair_intersectional_fnr_max:f3}} (celda {{m:fair_intersectional_fnr_max_group}}), frente a {{m:fair_overall_fnr:f3}} global.
- **Calibración de certeza:** detector fuera de distribución con AUROC {{m:ood_detection_auroc:f3}} antes de emitir la predicción.
- **Inmunización de datos:** procedencia y validación de los datos de reentrenamiento; exposición a valores atípicos.
- **Auditoría de memorización:** brecha entre entrenamiento y prueba de {{m:train_test_gap_hgb:f3}} (HGB) y {{m:train_test_gap_logreg:f3}} (RL); ataque de membresía en el azar ({{m:mia_auc_hgb:f3}}).

## S4. Marco normativo

{{table:s_norm}}

Sobre la clasificación de riesgo: el Anexo III, apartado 5, letra a, del Reglamento (UE) 2024/1689 cubre los sistemas usados por autoridades públicas, o en su nombre, para evaluar el derecho a prestaciones y servicios públicos esenciales, incluidos los servicios de asistencia sanitaria. Un predictor de reingreso no figura literalmente; sería de alto riesgo por esa vía solo si condiciona el acceso a prestaciones públicas, y por el Anexo I si se certifica como software de un producto sanitario. Según la modificación de 2026 (Reglamento (UE) 2026/1744), las obligaciones del capítulo III se aplican desde el 02-12-2027 (Anexo III) y el 02-08-2028 (Anexo I). En Bolivia no existe una ley integral de protección de datos personales [@bolivia_datos_primary; @bolivia_datos_dlapiper2026]; la protección se apoya en la Constitución [@cpe2009], cuya Acción de Protección de Privacidad analiza @bohorquez2024, y en normas sectoriales como la @ley164_2011. La responsabilidad por daños se rige por el art. 984 del @codigo_civil_bo (resarcimiento del daño causado con dolo o culpa) y su art. 992 (responsabilidad de patronos y comitentes por sus dependientes); el art. 113 de la Constitución reconoce a las víctimas de vulneración de derechos la indemnización, reparación y resarcimiento, y obliga al Estado condenado a interponer la acción de repetición contra la autoridad o servidor público responsable; la @ley3131_2005 regula el acto médico (art. 4), el deber de informar los riesgos (art. 12), la auditoría médica (arts. 15 y 16) y la conciliación y el arbitraje (art. 18), pero no contiene un régimen de responsabilidad propio. Regula a médicos: el respaldo legal de la confirmación por enfermería no se revisó y sería necesario antes del piloto.

Sobre el art. 22 del RGPD: si la revisión humana es real, competente y capaz de cambiar la decisión, la sugerencia no es una decisión «basada únicamente» en el tratamiento automatizado y el art. 22 no se activa [@edpb2018automated]. Si el profesional solo firma la sugerencia, la decisión se vuelve automatizada y el paciente tiene derecho a intervención humana, a expresar su punto de vista y a impugnar (art. 22.3). El art. 86 del Reglamento de IA da derecho a una explicación clara del papel del sistema solo cuando la decisión se basa en un sistema de alto riesgo del Anexo III; si GlucoReadmit fuera de alto riesgo únicamente por el Anexo I, ese artículo no se aplicaría. La evaluación de impacto en derechos fundamentales del art. 27 obliga solo a responsables del despliegue que sean organismos públicos o entidades privadas que prestan servicios públicos, mientras que la evaluación de impacto relativa a la protección de datos del art. 35 del RGPD sí se exige por tratar datos de salud a gran escala.

## S5. Equidad ampliada

Las tablas siguientes ({{ref:s_fair_race}} a {{ref:s_fair_inter}}) muestran todas las métricas por grupo con sus intervalos. La brecha racial del artículo (ΔTPR {{m:fair_race_delta_tpr:f3}}) compara el grupo blanco con el hispano, que tiene pocos positivos y un intervalo amplio; asiáticos, otra y desconocida no alcanzan muestra suficiente. La brecha por edad ({{m:fair_age_delta_tpr:f3}}) se debe al tramo [20-30), con pocos positivos y una FNR baja; [90-100) tiene la FNR más alta, pero su intervalo incluye la global, y [70-80) y [80-90) quedan por debajo de ella. El único grupo fiable por raza, sexo o edad cuyo intervalo de FNR excluye por encima la FNR global ({{m:fair_overall_fnr:f3}}) es el de los hombres ({{m:fair_gender_fnr_max:f3}}); los de las mujeres y [20-30) la excluyen por debajo. Estos intervalos remuestrean encuentros; con remuestreo de pacientes ({{ref:s_cluster}}, en S11) el de [20-30) se ensancha e incluye la global, y el de los hombres la sigue excluyendo. Las brechas «máximo menos mínimo» crecen con el número de grupos, por lo que la edad, con más tramos, tiende a mostrar brechas mayores. Las diferencias de selección (paridad demográfica) son {{m:fair_race_dp_diff:f3}} por raza, {{m:fair_gender_dp_diff:f3}} por sexo y {{m:fair_age_dp_diff:f3}} por edad; las de PPV, {{m:fair_race_ppv_gap:f3}}, {{m:fair_gender_ppv_gap:f3}} y {{m:fair_age_ppv_gap:f3}}.

![Figura S1. Tasa de falsos negativos por raza, sexo y edad con intervalos bootstrap](results/figures/fnr_by_group.png)

**Figura S1.** Tasa de falsos negativos por grupo en el conjunto de prueba (puntos huecos: muestra insuficiente).

{{table:s_fair_race}}

{{table:s_fair_gender}}

{{table:s_fair_age}}

{{table:s_fair_inter}}

El sesgo por usar el gasto como etiqueta, descrito por @obermeyer2019 y clasificado en el curso como sesgo de medición, se ilustró con sus datos sintéticos públicos [@obermeyer_data2019] (deciles en results/tables/obermeyer_label_bias.csv): con el mismo tamaño de selección ({{m:obermeyer_n_top3_cost:int}} pacientes), la proporción de pacientes negros es {{m:obermeyer_black_share_top3_cost:f3}} al ordenar por costo y {{m:obermeyer_black_share_top3_need:f3}} al ordenar por necesidad. El Teorema de Imposibilidad tiene excepciones: salvo predicción perfecta o tasas base iguales, ningún puntaje cumple a la vez calibración por grupo y balance de las clases positiva y negativa [@kleinberg2017], y con prevalencias distintas un clasificador con igual PPV no puede igualar FPR y FNR [@chouldechova2017]. La fuga de raza se midió solo entre las categorías blanca y afroamericana ({{m:race_leakage_n:int}} encuentros); los cinco proxies principales por V de Cramér son `medical_specialty`, `payer_code`, `admission_type_id`, `admission_source_id` y `number_diagnoses`.
![Figura S2. Variables de entrada más asociadas con la raza](results/figures/proxies_top10.png)

**Figura S2.** V de Cramér entre cada variable de entrada y la raza (blanca o afroamericana).

La {{ref:s_mitig}} muestra todas las técnicas para raza, edad y sexo, con ΔFPR y tasa de selección: preprocesamiento (reponderación y CorrelationRemover), durante el entrenamiento (gradiente exponenciado) y posprocesamiento (umbrales por grupo). Todas se evaluaron con el umbral de Youden o su propia regla, no con la capacidad supuesta. Para tener muestra suficiente, la mitigación agrupa la raza en blanca, afroamericana y otra (que reúne hispana, asiática, otra y desconocida) y la edad en menores de 40, de 40 a 69 y de 70 o más años; por eso su línea base (ΔTPR racial {{m:mitig_race_baseline_delta_tpr:f3}}) difiere de la brecha entre todos los grupos fiables de la Tabla 1 del artículo ({{m:fair_race_delta_tpr:f3}}). La reponderación usa el atributo en el entrenamiento y eleva la selección por encima de la mitad de las altas en raza y cerca de la mitad en sexo, lejos de la capacidad de enfermería; los umbrales por grupo logran la menor brecha en edad y sexo y CorrelationRemover en raza, pero ambos usan el atributo al decidir; en raza la ΔFPR sube con la reponderación (diferencia no demostrada en el contraste pareado) y con los umbrales y casi se duplica con CorrelationRemover, y los umbrales suben la ΔTPR de {{m:mitig_race_baseline_delta_tpr:f3}} a {{m:mitig_race_threshold_optimizer_tpr_delta_tpr:f3}} y el gradiente exponenciado, a {{m:mitig_race_expgrad_equalized_odds_delta_tpr:f3}}, con una sensibilidad de {{m:mitig_race_expgrad_equalized_odds_recall:f3}}; el gradiente exponenciado [@agarwal2018], implementado con Fairlearn [@weerts2023], reduce la brecha por sexo pero baja la sensibilidad.

La {{ref:s_mitigp}} (en S11) contiene el contraste pareado: se remuestrearon pacientes ({{m:mitigp_n_patients_test:int}}; {{m:mitigp_n_boot:int}} réplicas) sobre las mismas predicciones y se calculó la brecha de cada técnica menos la de la línea base. Son {{m:mitigp_n_comparisons:int}} comparaciones sin corrección por multiplicidad. En la ΔTPR, los doce intervalos incluyen el cero: no se demuestra una reducción, lo que no prueba ausencia de efecto. En la ΔFPR, {{m:mitigp_n_ci_excludes_zero:int}} de doce excluyen el cero: ocho la reducen (gradiente exponenciado en los tres atributos, CorrelationRemover y umbrales en edad y sexo, y reponderación en edad) y dos la aumentan (en raza, CorrelationRemover, {{m:mitigp_race_correlation_remover_ddfpr:f3}}, y umbrales, {{m:mitigp_race_threshold_optimizer_tpr_ddfpr:f3}}); la reponderación en raza y en sexo no se distingue de cero. Límites: los modelos ajustados y los sorteos quedan fijos, y la brecha es un máximo menos un mínimo, cuyo bootstrap es sesgado (compárese la media bootstrap con la diferencia observada).

{{table:s_mitig}}

![Figura S3. Compromiso entre equidad y exactitud de las mitigaciones](results/figures/pareto_tradeoff.png)

**Figura S3.** Exactitud balanceada frente a ΔTPR para cada mitigación (raza y edad agrupadas).

## S6. Privacidad

{{table:s_kanon}}

{{table:s_mia}}

En el ejemplo de diabetes del curso, anonimizar conserva el valor estadístico pero impide volver a la persona; GlucoReadmit necesita lo contrario en producción (seguimiento, auditoría de decisiones individuales, derechos de acceso y rectificación), por lo que se seudonimiza y se anonimiza solo para publicar o investigar. La gobernanza del dato sigue el ciclo del curso: minimizar → cifrar → aislar → autorizar → validar → monitorear → eliminar, con retención limitada al periodo del piloto y registro de accesos. Como propuesta (C9), el paciente recibiría un aviso del uso del sistema y podría no recibir el seguimiento sin perder la atención habitual, como pide la @unesco2021 (párr. 123). Con el RGPD como estándar de referencia, la base sería el interés público (art. 6.1.e) junto con la asistencia sanitaria (art. 9.2.h), que no ampara por sí sola el entrenamiento, y no el consentimiento, porque retirar un dato de un modelo entrenado no siempre es posible. Los registros se conservan al menos seis meses (art. 26.6 del Reglamento de IA) y se eliminan al cerrar la auditoría del piloto. La privacidad diferencial y los límites de consulta son mitigaciones frente a la inversión del modelo que esta auditoría no probó; el ataque de membresía por umbral de pérdida es el único que se probó, de modo que su resultado en el azar no descarta que otro ataque logre más.

## S7. Explicabilidad

{{table:s_shap}}

![Figura S4. Explicación local SHAP de un paciente de ejemplo](results/figures/shap_local_example.png)

**Figura S4.** Explicación local para el paciente de prueba número {{m:shap_example_index:int}}, con probabilidad sin calibrar {{m:shap_example_prob_raw:f3}} y calibrada {{m:shap_example_prob_calibrated:f3}} (la que ve el clínico); la Figura 2 del artículo muestra las seis variables principales con sus códigos traducidos. Lo marca el umbral auditado, pero su puntaje sin calibrar no alcanza el corte de la capacidad supuesta ({{m:cap_score_cutoff:f3}}), de modo que con ella no recibiría llamada. Como sus factores principales (destino al alta, que es el traslado a otro centro de internación, y hospitalizaciones previas) no son accionables, si quedara marcado recibiría el motivo principal en lenguaje llano y un seguimiento coordinado con ese centro, no un contrafactual sobre esas variables.

{{table:s_cf}}

El pagador es noveno de 43 variables en la importancia global ({{ref:s_shap}}), pero fijarlo cambia hasta el {{m:cf_payer_flip_pct_max:f2}} % de las decisiones, más que el origen de la admisión ({{m:cf_admission_flip_pct:f2}} %): el orden de importancia de ambas variables coincide con el de la prueba, pero la importancia global no muestra cuántas decisiones cambian; por eso se exige una prueba de fidelidad en cada versión y se propone retirar el pagador. La ablación ({{ref:s_ablation}}, en S11) muestra que el modelo sin pagador conserva un AUROC de {{m:abl_nopayer_auroc:f3}} y reduce la fuga de raza a {{m:abl_nopayer_race_leakage_auc:f3}}, aunque marca más altas (selección {{m:abl_nopayer_selection_rate:f3}}). La estabilidad del orden SHAP entre submuestras es alta (Spearman {{m:shap_stability_spearman:f3}}) [@lundberg2020]. La pirámide del curso se cubre así: explicabilidad (SHAP local), interpretabilidad (RL como caja de cristal), transparencia (ficha de modelo), auditabilidad (este material y el código) y trazabilidad (registro de cada sugerencia).

## S8. Condiciones de despliegue medibles

La {{ref:s_conditions}} amplía la Tabla 3 del artículo, que reúne la matriz de riesgos y las condiciones C1 a C10, con el detalle de cada umbral, su fundamento y su cumplimiento actual. Los umbrales numéricos son criterio del autor, sin fuente empírica, y deben fijarse con el hospital; su lógica es la igualdad de oportunidades (C2), la suficiencia de la calibración (C3), el corte de 0.70 sobre el que @huang2021 resumen los estudios de reingreso (C1; en los datos auditados no lo alcanzan ni el HGB, {{m:hgb_test_auroc:f3}}, ni la RL, {{m:logreg_test_auroc:f3}}), la capacidad medida (C4), la detección del sesgo de automatización (C5) y el error de registro tolerable (C7). El piloto tiene dos fases: la silenciosa (E1) exige C6, C8, C9 y C10 y mide C1, C2 y C3 sin mostrar sugerencias, junto con un indicador social propuesto: la proporción de marcados sin medio de contacto, por área rural e idioma; la asistida (E2) exige además C1, C2, C3, C4 (marcados frente a llamadas) y C7, y mide en el uso (P) C5 y la parte de C4 que necesita llamadas reales, su plazo. Si falla una condición de la fase silenciosa (C6, C8, C9 o C10), el piloto se detiene por completo; si falla otra, vuelve a la fase silenciosa. Como propuesta, la jefatura clínica lo detendría y el comité de ética podría vetarlo; ante un incidente se volvería al alta habitual, se conservaría el registro, se avisaría al paciente y al proveedor, y se corregiría la causa antes de reanudar.

{{table:s_conditions}}

## S9. Trazabilidad de conceptos del curso

{{table:s_trace}}

## S10. Reproducibilidad

- Código, resultados y este material: https://github.com/AlfredoZC/glucoreadmit-ethical-audit
- Datos: conjunto público UCI Diabetes 130-US hospitals [@clore2014]; los datos sintéticos de Obermeyer se descargan de su repositorio público [@obermeyer_data2019] y no se redistribuyen.
- Semilla aleatoria: {{m:cfg_seed:int}}; réplicas bootstrap: {{m:cfg_n_boot_fairness:int}} (equidad) y {{m:cfg_n_boot_mitigation:int}} (mitigación).
- Versiones de Python y de las librerías (scikit-learn, Fairlearn, SHAP, pandas, NumPy): clave `versions` de `results/metrics.json` y `pyproject.toml`.
- Ejecución completa: `python scripts/run_all.py` (escribe `results/metrics.json`, tablas y figuras); artículo: `python paper/build_docx.py`; este material: `python paper/build_supplement.py`.

## S11. Ablación del pagador, impacto, prueba de evasión y punto de operación por capacidad

La {{ref:s_ablation}} compara el modelo auditado con el mismo HGB reentrenado sin el pagador y sin los cinco proxies principales, cada uno con su umbral de Youden. La {{ref:s_impact}} expresa el resultado del umbral de Youden por cada 1 000 altas de cada grupo: las pérdidas de reingresos son parecidas entre tramos de edad, pero el tramo de mayor edad recibe más llamadas y más falsos positivos. La {{ref:s_adv}} detalla la prueba de evasión por variable editable.

{{table:s_ablation}}

{{table:s_impact}}

{{table:s_adv}}

La {{ref:s_capsens}} muestra el punto de operación que marca a las altas de mayor puntaje hasta una capacidad del 5 al 40 % (supuesta, sin datos de un hospital) y la {{ref:s_capgroup}}, la FNR por grupo con la capacidad supuesta del artículo, con intervalos por encuentro. Con esa capacidad los intervalos de hombres y mujeres incluyen la FNR global y el del tramo [80-90) la excluye por encima. La {{ref:s_clustercap}} repite esa FNR con remuestreo de pacientes: [80-90), con {{m:cluster_cap_fnr_age_group_80_90:f3}} [{{m:cluster_cap_fnr_age_group_80_90_ci_low:f3}}–{{m:cluster_cap_fnr_age_group_80_90_ci_high:f3}}], es el único grupo fiable cuyo intervalo queda por encima de la global ({{m:cluster_cap_fnr_overall:f3}}), de modo que el objetivo de equidad no se cumple, y la diferencia entre hombres y mujeres es {{m:cluster_cap_fnr_gap_gender:f3}}, con un intervalo de {{m:cluster_cap_fnr_gap_gender_ci_low:f3}} a {{m:cluster_cap_fnr_gap_gender_ci_high:f3}} que incluye el cero. Las marcas quedan fijas en cada réplica, por lo que estos intervalos no incluyen la incertidumbre del corte. La {{ref:s_cluster}} repite la FNR del umbral de Youden con remuestreo de pacientes: el intervalo de los hombres excluye la FNR global ({{m:fair_overall_fnr:f3}}), la diferencia entre hombres y mujeres, con remuestreo conjunto de pacientes, es {{m:cluster_fnr_gap_gender:f3}} [{{m:cluster_fnr_gap_gender_ci_low:f3}}–{{m:cluster_fnr_gap_gender_ci_high:f3}}] y el de [20-30) se ensancha hasta incluir la global, a diferencia del intervalo por encuentro de S5.

Marcar la fracción de mayor puntaje de la prueba exige conocer todas las altas, y en el hospital el corte debe fijarse antes. El puntaje que ordena es la probabilidad sin calibrar. Con el corte que marca la fracción {{m:capval_share_val:f2}} en validación ({{m:capval_cutoff:f3}}; en la prueba, {{m:cap_score_cutoff:f3}}), la prueba marca una fracción {{m:capval_flagged_share_test:f3}}: por cada 1 000 altas, {{m:capval_flagged_per1000:int}} marcados, {{m:capval_detected_per1000:int}} reingresos detectados, {{m:capval_missed_per1000:int}} perdidos y {{m:capval_false_positives_per1000:int}} falsos positivos. La {{ref:s_impactcap}} da el impacto por grupo con la capacidad supuesta: a diferencia de Youden ({{ref:s_impact}}), las pérdidas crecen con la edad y los falsos positivos disminuyen; por raza, los afroamericanos tienen menos pérdidas y más falsos positivos que los blancos.

{{table:s_capsens}}

{{table:s_capgroup}}

{{table:s_cluster}}

{{table:s_clustercap}}

{{table:s_impactcap}}

La {{ref:s_gvr}} compara la FNR de cada grupo fiable con la del resto de las altas, con remuestreo de pacientes ({{m:gvr_cap_n_boot:int}} réplicas) y corrección de Holm sobre las {{m:gvr_cap_n_hypotheses:int}} hipótesis distintas de cada punto de operación: con dos grupos fiables, hombres frente al resto y mujeres frente al resto son la misma prueba, de modo que los {{m:gvr_cap_n_groups:int}} grupos dan {{m:gvr_cap_n_hypotheses:int}} hipótesis. Con la capacidad supuesta, [80-90) difiere en {{m:gvr_cap_age_group_80_90_diff:f3}} [{{m:gvr_cap_age_group_80_90_ci_low:f3}}–{{m:gvr_cap_age_group_80_90_ci_high:f3}}], con p de {{m:gvr_cap_age_group_80_90_p:f3}} sin corregir (error Monte Carlo {{m:gvr_cap_age_group_80_90_p_mcse:f3}}): es el único intervalo que excluye el cero y queda al borde de la significación tras Holm (p = {{m:gvr_cap_age_group_80_90_p_holm:f3}} con {{m:gvr_cap_n_hypotheses:int}} hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05): indicio fuerte, no demostración. Con el umbral de Youden, la diferencia de los hombres frente a las mujeres, {{m:gvr_youden_gender_Male_diff:f3}}, tiene p de {{m:gvr_youden_gender_Male_p:f3}} y {{m:gvr_youden_gender_Male_p_holm:f3}} con Holm sobre {{m:gvr_youden_n_hypotheses:int}} hipótesis: sigue siendo un indicio, y ningún grupo resiste la corrección con ese umbral. El objetivo y C2, tal como están definidos (IC del grupo sobre la FNR global, tomada como fija), siguen sin cumplirse por [80-90). Las mitigaciones no se evaluaron con la capacidad supuesta: las predicciones guardadas son decisiones sin puntaje y habría que reajustar los modelos.

{{table:s_mitigp}}

{{table:s_robcap}}

{{table:s_gvr}}
