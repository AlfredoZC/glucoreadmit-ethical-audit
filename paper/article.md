---
title_es: "Auditoría ética de inteligencia artificial: discriminación en reingresos hospitalarios diabéticos"
title_en: "Artificial intelligence ethics audit: discrimination in diabetic hospital readmissions"
title_pt: "Auditoria ética de inteligência artificial: discriminação em readmissões hospitalares diabéticas"
received: "03-12-2026"
author:
  name: "Jose Alfredo Zambrana Cruz"
  career: "Ingeniería en Inteligencia Artificial"
  faculty: "Facultad de Ingeniería"
  university: "Universidad Católica Boliviana \"San Pablo\""
  city: "Santa Cruz de la Sierra, Bolivia"
  orcid: "https://orcid.org/0009-0003-2423-3001"
  email: "josealfredo.zambranacruz.az@gmail.com"
abstract_es: "El objetivo fue auditar éticamente GlucoReadmit, un sistema hipotético de inteligencia artificial que estima al alta el riesgo de reingreso hospitalario a treinta días en pacientes con diabetes, mediante una auditoría algorítmica de {{m:n_clean:int}} encuentros y un análisis normativo. El modelo alcanza un AUROC de {{m:hgb_test_auroc:f3}}; aunque no recibe raza, sexo ni edad, sus entradas reconstruyen la raza con un AUROC de {{m:race_leakage_auc:f3}}, y la brecha de sensibilidad entre edades llega a {{m:fair_age_delta_tpr:f3}}. La ceguera ante atributos protegidos no evita la discriminación indirecta. Se concluye que el sistema no debería desplegarse en su forma actual y solo sería aceptable como apoyo a la decisión con supervisión humana significativa, validación local y auditoría periódica."
abstract_en: "The objective was to ethically audit GlucoReadmit, a hypothetical artificial intelligence system that estimates, at discharge, the risk of thirty-day hospital readmission in patients with diabetes, through an algorithmic audit of {{m:n_clean:int}} encounters and a normative ethics analysis. The model reaches an AUROC of {{m:hgb_test_auroc:f3}}; although it does not receive race, sex or age, its inputs reconstruct race with an AUROC of {{m:race_leakage_auc:f3}}, and the sensitivity gap between age groups reaches {{m:fair_age_delta_tpr:f3}}. Blindness to protected attributes does not prevent indirect discrimination. It is concluded that the system should not be deployed in its current form and would only be acceptable as decision support with meaningful human oversight, local validation and periodic auditing."
abstract_pt: "O objetivo foi auditar eticamente o GlucoReadmit, um sistema hipotético de inteligência artificial que estima na alta o risco de readmissão hospitalar em trinta dias em pacientes com diabetes, por meio de uma auditoria algorítmica de {{m:n_clean:int}} internações e de uma análise normativa. O modelo alcança uma AUROC de {{m:hgb_test_auroc:f3}}; embora não receba raça, sexo nem idade, suas entradas reconstroem a raça com uma AUROC de {{m:race_leakage_auc:f3}}, e a diferença de sensibilidade entre faixas etárias chega a {{m:fair_age_delta_tpr:f3}}. A cegueira diante de atributos protegidos não evita a discriminação indireta. Conclui-se que o sistema não deveria ser implantado em sua forma atual e só seria aceitável como apoio à decisão com supervisão humana significativa, validação local e auditoria periódica."
keywords_es: [inteligencia artificial, ética, discriminación]
keywords_en: [artificial intelligence, ethics, discrimination]
keywords_pt: [inteligência artificial, ética, discriminação]
about_author: "Jose Alfredo Zambrana Cruz es estudiante de Ingeniería en Inteligencia Artificial en la Universidad Católica Boliviana \"San Pablo\", sede Santa Cruz de la Sierra. Le interesan el aprendizaje automático en salud, la equidad algorítmica y la gobernanza de la inteligencia artificial."
funding: "La investigación se realizó con recursos propios del autor."
interests: "El autor declara no tener ningún conflicto de intereses."
consent: "No participaron personas; se usaron solo datos públicos desidentificados, sin requerir consentimiento informado."
rights: "Copyright © 2026 Jose Alfredo Zambrana Cruz. Licencia Creative Commons Atribución 4.0 Internacional (CC BY 4.0)."
---

# Introducción

La diabetes afecta en Bolivia a cerca de una de cada seis personas adultas (prevalencia estandarizada de 2022) [@ncdrisc2024], y los modelos de riesgo de reingreso que orientan el seguimiento al alta discriminan de forma modesta [@huang2021]. Un modelo técnicamente correcto puede no ser éticamente aceptable: @obermeyer2019 mostraron que usar el gasto como etiqueta asignaba menos riesgo a pacientes negros igual de enfermos, y el sesgo entra por los datos, las etiquetas y el despliegue [@chen2023], con escasa evidencia en Iberoamérica [@barcenas2025].

La UNESCO [@unesco2021] y el Reglamento europeo de inteligencia artificial [@ue2024_1689] exigen supervisión, transparencia y gestión del riesgo, que la auditoría algorítmica convierte en evidencia [@mokander2021]. Los estudios sobre el mismo conjunto de datos miden o mitigan disparidades [@alzanbouri2024; @mateedulsatit2026], sin integrar privacidad, explicabilidad, supervisión y decisión de despliegue. Este trabajo final del curso Aspectos éticos y sociales de la inteligencia artificial (licenciatura en Ingeniería en Inteligencia Artificial) tiene como objetivo auditar éticamente GlucoReadmit, sistema hipotético de predicción de reingreso a treinta días en pacientes diabéticos, y decidir si debería desplegarse.

# Metodología

## Diseño, sistema y datos

El enfoque es mixto: auditoría algorítmica cuantitativa y análisis normativo-documental (Reglamento europeo de inteligencia artificial y su modificación de 2026, Reglamento General de Protección de Datos o RGPD, ISO/IEC 42001, NIST AI RMF y contexto boliviano). Los datos (UCI Diabetes 130-US hospitals, 1999–2008) se hallaron con Google Dataset Search; data.who.int, data.gov, Perplexity, Consensus y Litmaps apoyaron la búsqueda. De {{m:n_raw:int}} encuentros se excluyeron fallecimientos, cuidados paliativos y sexo inválido: quedan {{m:n_clean:int}} encuentros de {{m:n_patients:int}} pacientes.

## Procedimiento de auditoría

Entrenamiento ({{m:n_train:int}}), validación ({{m:n_val:int}}) y prueba ({{m:n_test:int}}) se separaron por paciente; raza, sexo y edad no son entradas. Se auditó un HistGradientBoosting (HGB, mayor AUROC en validación) frente a una regresión logística (RL, caja de cristal), con umbral de Youden y calibración isotónica fijados en validación. Por grupo se calcularon TPR, FPR y FNR con intervalos bootstrap del noventa y cinco por ciento y las brechas {{ref:eq_eo}} entre grupos con al menos cien encuentros y treinta positivos. Se midieron además la fuga de raza, SHAP con contrafactuales, k-anonimato, inferencia de membresía, entradas fuera de distribución y escalamiento humano. La mitigación comparó reponderación, CorrelationRemover, gradiente exponenciado, que operacionaliza {{ref:eq_penalty}}, y umbrales por grupo, con atributos agrupados. Código: https://github.com/AlfredoZC/glucoreadmit-ethical-audit.

{{eq:eq_eo}}

{{eq:eq_penalty}}

# Resultados y discusión

## Descripción del sistema y objetivo

GlucoReadmit recibe diagnósticos, hospitalizaciones previas, medicación, destino al alta, especialidad y pagador, y sugiere seguimiento; su objetivo es de beneficencia: concentrar el seguimiento en quienes más lo necesitan. La {{ref:tab_model}} muestra una discriminación modesta (AUROC de {{m:hgb_test_auroc:f3}} frente a {{m:logreg_test_auroc:f3}} de la RL); la ganancia mínima de la caja negra inclina el trade-off precisión-interpretabilidad hacia la caja de cristal [@ghassemi2021]. En el marco basado en riesgo del curso, el uso clínico es crítico (supervisión humana obligatoria y explicabilidad); en el Reglamento europeo podría ser de alto riesgo (Anexo I o Anexo III) [@ue2024_1689], con obligaciones aplazadas, según la modificación de 2026, a diciembre de 2027 y agosto de 2028 [@ue2026_1744].

{{table:tab_model}}

## Stakeholders y datos utilizados

Intervienen los nueve actores del curso, del proveedor de datos al paciente, más aseguradoras y reguladores; el paciente soporta las consecuencias sin voz en el diseño. La muestra es mayoritariamente blanca ({{m:counts_race.Caucasian:int}} encuentros) y afroamericana ({{m:counts_race.AfricanAmerican:int}}), con grupos hispano ({{m:counts_race.Hispanic:int}}) y asiático ({{m:counts_race.Asian:int}}) pequeños, y el reingreso varía sobre todo por edad. Son categorías especiales del art. 9 del RGPD [@rgpd2016], seudonimizadas y sin variables socioeconómicas; la pregunta de minimización (si el dato mejora el objetivo o solo aumenta la exposición) descarta el pagador, y el origen estadounidense implica sesgo de selección para Bolivia.

## Sesgos y análisis de fairness

Hay sesgo de medición y de etiqueta (el reingreso es un proxy de la necesidad que depende del acceso), histórico, de representación y algorítmico [@chen2023]. La réplica de @obermeyer2019 ({{ref:tab_privrob}}) lo ilustra: la proporción de pacientes negros es {{m:obermeyer_black_share_top3_cost:f3}} en el tres por ciento de mayor puntaje según costo, frente a {{m:obermeyer_black_share_top3_need:f3}} en el tres por ciento según número de enfermedades crónicas activas, con el mismo tamaño de selección. GlucoReadmit aplica fairness through unawareness, pero sus entradas reconstruyen la raza con un AUROC de {{m:race_leakage_auc:f3}}: A ∉ X pero P(A|X) es alta. Sin los cinco proxies principales (especialidad, pagador, admisión, diagnósticos) el AUROC solo baja a {{m:race_leakage_auc_without_top5:f3}}: la falacia de la ceguera se verifica.

{{figure:fig_fnr}}

En equalized odds ({{ref:tab_model}}, {{ref:fig_fnr}}), la brecha mayor es por edad (ΔTPR {{m:fair_age_delta_tpr:f3}}): la FNR va de {{m:fair_age_fnr_min:f3}} entre los veinte y treinta años a {{m:fair_age_fnr_max:f3}} entre los noventa y cien. La FNR de los hombres ({{m:fair_gender_fnr_max:f3}}) supera a la de las mujeres ({{m:fair_gender_fnr_min:f3}}), y el peor subgrupo interseccional llega a {{m:fair_intersectional_fnr_max:f3}}. Se prioriza la FNR, la igualdad de oportunidades [@hardt2016], porque el falso negativo es el paciente que no recibe el seguimiento que necesitaba: elegir qué error minimizar es una declaración de valores morales, y con tasas base distintas el Teorema de Imposibilidad impide cumplir a la vez paridad demográfica, equalized odds y paridad de valor predictivo [@kleinberg2017]. Como en @alzanbouri2024, la equità matemática falla por edad y sexo; la giustizia sistémica por raza queda latente en los proxies.

{{table:tab_privrob}}

## Privacidad y explicabilidad

Según la {{ref:tab_privrob}}, añadir a edad, sexo y raza unas pocas variables clínicas vuelve únicos a la mayoría de los pacientes seudonimizados [@rocher2019]. La inferencia de membresía queda en el azar (AUC de {{m:mia_auc_hgb:f3}}), aunque el HGB generaliza peor que la RL: regularizar es un requisito ético. SHAP prioriza hospitalizaciones previas y destino al alta con orden estable (Spearman de {{m:shap_stability_spearman:f3}}) [@lundberg2020], pero plausibilidad no es fidelidad: fijar el pagador cambia la decisión de hasta {{m:cf_payer_flip_pct_max:f2}} de cada cien pacientes, influencia invisible en la explicación global [@ghassemi2021]; la explicación legítima y el derecho a explicación del art. 22 del RGPD [@rgpd2016] exigen fidelidad, por lo que conviene retirar el pagador.

## Supervisión humana, seguridad y responsabilidad

En la matriz de calibración de autonomía, alterar la atención de una persona enferma exige HITL estricto: la IA sugiere y el profesional confirma o anula (art. 14 del Reglamento europeo [@ue2024_1689] y art. 22 del RGPD); HOTL y HOOTL no son aceptables. La revisión debe ser significativa, con autoridad, competencia y tiempo, no rubber-stamping [@edpb2018automated], porque el sesgo de automatización y la dependencia excesiva son frecuentes en clínica [@goddard2012]. La banda fija de abstención escalaría más de la mitad de los casos; la regla de capacidad deriva el décimo más dudoso y deja un AUROC de {{m:abstention_cap10_auroc_rest:f3}} en el resto; el deskilling se vigila auditando anulaciones.

En seguridad, la calibración isotónica reduce la brecha global de calibración de {{m:calib_gap_overall_raw:f3}} a {{m:calib_gap_overall_calibrated:f3}}. Ante entradas fuera de distribución el modelo no dice «no lo sé»: su probabilidad media sube de {{m:id_mean_prob:f3}} a {{m:ood_mean_prob:f3}}, ilusión de certeza que anticipa el distribution shift del Hospital A al B en Bolivia; un detector previo los separa con un AUROC de {{m:ood_detection_auroc:f3}}. Ante un falso negativo médico, la Responsibility es del proveedor y del equipo de datos, la Accountability del profesional y del comité que aprueba el uso, y la Liability de la institución y del proveedor. Cada sugerencia debe registrar quién decidió, con qué datos y versión, cuándo y por qué, en un sistema de gestión ISO/IEC 42001 [@iso42001] con las funciones Gobernar, Mapear, Medir y Gestionar del NIST AI RMF [@nist2023airmf].

## Impacto social y riesgos

Sin cambios, el sistema repartiría el seguimiento de forma desigual por edad y sexo y reproduciría, vía pagador y especialidad, desigualdades socioeconómicas: la inequidad a escala que la UNESCO pide evitar [@unesco2021]. El riesgo más grave es el desvío de finalidad: una aseguradora podría usar el puntaje como redlining digital. En Bolivia el riesgo crece por la alta carga de diabetes [@ncdrisc2024], por la ausencia, hasta donde alcanza esta revisión, de una ley integral de protección de datos comparable al RGPD y por el cambio de población. La {{ref:tab_matrix}} califica como críticos la discriminación por edad y sexo, ese uso y la revisión superficial.

## Medidas de mitigación y conclusión final

En la {{ref:tab_mitig}} y la {{ref:fig_pareto}} (atributos agrupados, no comparables con la {{ref:tab_model}}), la reponderación de @kamiran2012 baja el ΔTPR por edad de {{m:mitig_age_baseline_delta_tpr:f3}} a {{m:mitig_age_reweighing_delta_tpr:f3}} y sube la exactitud balanceada. CorrelationRemover y los umbrales por grupo usan el atributo sensible al decidir, tratando distinto a pacientes idénticos, lo que es ética y jurídicamente discutible; la reponderación no lo hace. El gradiente exponenciado es un resultado negativo (ΔTPR racial de {{m:mitig_race_expgrad_equalized_odds_delta_tpr:f3}}), como anticipan @pfohl2021 y @mateedulsatit2026. Sus intervalos se superponen con la línea base: hay que validar localmente.

{{figure:fig_pareto}}

{{table:tab_mitig}}

La {{ref:tab_matrix}} integra los quince contenidos. GlucoReadmit no debería desplegarse en su forma actual; podría desplegarse solo como apoyo a la decisión bajo las siguientes condiciones: HITL con capacidad acotada y autoridad de anulación; reponderación sin usar el atributo sensible al decidir y umbral calibrado documentado; calibración isotónica verificada; validación local prospectiva en población boliviana; auditoría periódica de equidad y de drift con detector fuera de distribución; registro de trazabilidad de cada sugerencia; y prohibición contractual de su uso por aseguradoras para fijar primas.

{{table:tab_matrix}}

# Limitaciones del estudio

En primer término, el sistema es hipotético y su efecto sobre el personal se infiere de la literatura. En segundo término, los datos son estadounidenses de 1999–2008, sin variables socioeconómicas, y varios grupos tienen intervalos amplios.

# Conclusiones

En lo teórico, la auditoría evidencia la falacia de la ceguera: excluir atributos protegidos no impide reconstruirlos ni repartir desigualmente los falsos negativos. En lo práctico, ofrece un protocolo reproducible y sostiene que GlucoReadmit no debería desplegarse en su forma actual, sino solo como apoyo a la decisión bajo siete condiciones.
