---
title_es: "Auditoría ética de inteligencia artificial: discriminación en reingresos de pacientes con diabetes"
title_en: "Artificial intelligence ethics audit: discrimination in readmissions of patients with diabetes"
title_pt: "Auditoria ética de inteligência artificial: discriminação em readmissões de pacientes com diabetes"
received: "03-12-2026"
author:
  name: "José Alfredo Zambrana Cruz"
  career: "Ingeniería en Inteligencia Artificial"
  faculty: "Facultad de Ingeniería"
  university: "Universidad Católica Boliviana \"San Pablo\""
  city: "Santa Cruz de la Sierra, Bolivia"
  orcid: "https://orcid.org/0009-0003-2423-3001"
  email: "josealfredo.zambranacruz.az@gmail.com"
abstract_es: "Se realizó una auditoría ética de GlucoReadmit, sistema hipotético de inteligencia artificial que estima al alta el riesgo de reingreso a 30 días en pacientes con diabetes. Con un enfoque mixto, se combinó una auditoría algorítmica de {{m:n_clean:int}} encuentros con un análisis normativo de los 15 contenidos de una auditoría ética y del contexto boliviano. Aunque no recibe raza, sexo ni edad, sus entradas distinguen la raza blanca de la afroamericana con un AUROC de {{m:race_leakage_auc:f3}}, y la brecha de sensibilidad entre edades llega a {{m:fair_age_delta_tpr:f3}}. La ceguera ante atributos protegidos no evita la discriminación indirecta. Se concluye que el sistema no debería desplegarse en su forma actual y solo sería aceptable como apoyo a la decisión, con supervisión humana significativa y condiciones medibles de validación local y equidad."
abstract_en: "An ethics audit was carried out on GlucoReadmit, a hypothetical artificial intelligence system that estimates, at discharge, the risk of 30-day readmission in patients with diabetes. With a mixed approach, an algorithmic audit of {{m:n_clean:int}} encounters was combined with a normative analysis of the 15 contents of an ethics audit and of the Bolivian context. Although it does not receive race, sex or age, its inputs distinguish White from African American race with an AUROC of {{m:race_leakage_auc:f3}}, and the sensitivity gap between age groups reaches {{m:fair_age_delta_tpr:f3}}. Blindness to protected attributes does not prevent indirect discrimination. It is concluded that the system should not be deployed in its current form and would only be acceptable as decision support, with meaningful human oversight and measurable conditions of local validation and fairness."
abstract_pt: "Realizou-se uma auditoria ética do GlucoReadmit, sistema hipotético de inteligência artificial que estima na alta o risco de readmissão em 30 dias em pacientes com diabetes. Com uma abordagem mista, combinou-se uma auditoria algorítmica de {{m:n_clean:int}} internações com uma análise normativa dos 15 conteúdos de uma auditoria ética e do contexto boliviano. Embora não receba raça, sexo nem idade, suas entradas distinguem a raça branca da afro-americana com uma AUROC de {{m:race_leakage_auc:f3}}, e a diferença de sensibilidade entre faixas etárias chega a {{m:fair_age_delta_tpr:f3}}. A cegueira diante de atributos protegidos não evita a discriminação indireta. Conclui-se que o sistema não deveria ser implantado em sua forma atual e só seria aceitável como apoio à decisão, com supervisão humana significativa e condições mensuráveis de validação local e equidade."
keywords_es: [inteligencia artificial, ética, discriminación]
keywords_en: [artificial intelligence, ethics, discrimination]
keywords_pt: [inteligência artificial, ética, discriminação]
about_author: "José Alfredo Zambrana Cruz es estudiante de la licenciatura en Ingeniería en Inteligencia Artificial de la Facultad de Ingeniería de la Universidad Católica Boliviana \"San Pablo\", sede Santa Cruz de la Sierra. Su formación incluye aprendizaje automático, ciencia de datos y ética de la inteligencia artificial, y su investigación se centra en auditorías reproducibles de modelos clínicos y en equidad algorítmica."
funding: "Con recursos propios."
interests: "Declara no tener ningún conflicto de intereses, que puedan haber influido en los resultados obtenidos o las interpretaciones propuestas."
consent: "El estudio se realizó respetando el Código de ética y buenas prácticas editoriales de publicación; solo se usaron datos públicos desidentificados."
rights: "Copyright © 2026 por José Alfredo Zambrana Cruz. Este texto está protegido por la Licencia Creative Commons Atribución 4.0 Internacional (CC BY 4.0). Usted es libre para compartir, copiar y redistribuir el material en cualquier medio o formato y adaptar el documento, remezclar, transformar y crear a partir del material para cualquier propósito, incluso comercialmente, siempre que cumpla la condición de atribución: usted debe reconocer el crédito de una obra de manera adecuada, proporcionar un enlace a la licencia, e indicar si se han realizado cambios."
---

# Introducción

La diabetes es una carga creciente en Bolivia, donde la prevalencia estandarizada en adultos se estimó en 2022 en 17.3 de cada 100, con un intervalo de 7.9 a 29.7 [@ncdrisc2024]. Los modelos de reingreso discriminan de forma modesta [@huang2021], y lo técnicamente correcto puede no ser éticamente aceptable: @obermeyer2019 mostraron que usar el gasto como etiqueta asignaba menos riesgo a pacientes negros igual de enfermos. Bolivia, además, carece de una ley integral de protección de datos [@bolivia_datos_dlapiper2026].

Los estudios sobre el mismo conjunto de datos miden disparidades [@alzanbouri2024] sin integrar privacidad, supervisión y despliegue. Este trabajo final del curso Aspectos éticos y sociales de la inteligencia artificial, de la licenciatura en Ingeniería en Inteligencia Artificial, tiene como objetivo auditar éticamente GlucoReadmit, sistema hipotético de predicción de reingreso a 30 días en pacientes con diabetes, en los 15 contenidos de una auditoría ética, y decidir con condiciones medibles si debería desplegarse.

# Metodología

## Diseño, sistema y datos

El enfoque es mixto: auditoría algorítmica cuantitativa y análisis normativo-documental de la normativa europea y boliviana. GlucoReadmit, hipotético, calcula al alta la probabilidad de reingreso y sugiere una llamada y una cita temprana que el médico confirma o anula. Los datos, hallados con Google Dataset Search, son el conjunto público UCI Diabetes 130-US hospitals (1999–2008, CC BY 4.0); la etiqueta es el reingreso antes de 30 días. Tras excluir fallecimientos, cuidados paliativos y sexo inválido quedan {{m:n_clean:int}} de {{m:n_raw:int}} encuentros, de {{m:n_patients:int}} pacientes, con una tasa base de {{m:readmit_rate_clean:f3}}.

## Procedimiento de auditoría

Entrenamiento ({{m:n_train:int}}), validación ({{m:n_val:int}}) y prueba ({{m:n_test:int}}) se separaron por paciente, sin raza, sexo ni edad como entradas. Se auditó un HistGradientBoosting (HGB) frente a una regresión logística (RL, caja de cristal), con umbral de Youden y calibración isotónica fijados en validación. Por grupo se calcularon selección, TPR, FPR, FNR y PPV con intervalos bootstrap del 95 %, y las brechas {{ref:eq_eo}} entre grupos con al menos {{m:cfg_min_n:int}} encuentros y {{m:cfg_min_pos:int}} positivos. Se midieron además fuga de raza, SHAP, privacidad, robustez, escalamiento humano y cuatro mitigaciones, una de las cuales operacionaliza {{ref:eq_penalty}}. Material suplementario: https://github.com/AlfredoZC/glucoreadmit-ethical-audit/blob/main/MATERIAL_SUPLEMENTARIO.md.

{{eq:eq_eo}}

{{eq:eq_penalty}}

# Resultados y discusión

## Descripción del sistema y objetivo

GlucoReadmit es un sistema sociotécnico: codifica valores al elegir qué error minimizar y reparte un recurso escaso, el seguimiento, con un objetivo de beneficencia: reducir reingresos evitables. La {{ref:tab_model}} muestra que la caja negra apenas supera a la de cristal y que con el umbral de Youden marca una fracción {{m:fair_overall_selection_rate:f3}} de altas (viable solo para una intervención barata). Sería de alto riesgo por el Anexo III, apartado 5, letra a, del @ue2024_1689 solo si un organismo público lo usara para decidir el acceso a prestaciones sanitarias, o por el Anexo I como software de producto sanitario, con obligaciones aplazadas a diciembre de 2027 o agosto de 2028 por el @ue2026_1744.

{{table:tab_model}}

## Stakeholders y datos utilizados

La {{ref:tab_stake}} mapea los nueve actores del curso y cuatro adicionales: la institución y las aseguradoras ganan eficiencia y el paciente asume el falso negativo sin voz (Tabla S1). Los datos son categorías especiales del art. 9 del @rgpd2016 (RGPD), seudonimizados, sin nivel socioeconómico y mayoritariamente de raza blanca ({{m:counts_race.Caucasian:int}} encuentros) y afroamericana ({{m:counts_race.AfricanAmerican:int}}); la minimización descarta el pagador. Las categorías raciales estadounidenses no se transfieren a Bolivia, donde los grupos protegidos son los pueblos indígena originario campesinos, la condición rural y el idioma [@ley045_2010].

{{table:tab_stake}}

## Sesgos y análisis de fairness

El reingreso es un proxy de la necesidad que depende del acceso. Con los datos sintéticos públicos de @obermeyer2019 y el mismo tamaño de selección, la proporción de pacientes negros en el 3 % de mayor puntaje es {{m:obermeyer_black_share_top3_cost:f3}} por costo y {{m:obermeyer_black_share_top3_need:f3}} por necesidad ({{ref:tab_privrob}}). GlucoReadmit aplica *fairness through unawareness* (equidad por omisión), pero sus entradas distinguen la raza blanca de la afroamericana con un AUROC de {{m:race_leakage_auc:f3}}, que sin los cinco proxies (especialidad, código de pagador, tipo y origen de la admisión, número de diagnósticos) solo baja a {{m:race_leakage_auc_without_top5:f3}}: A ∉ X pero P(A|X) es alta.

En *equalized odds* la brecha mayor es por edad, con FNR de {{m:fair_age_fnr_min:f3}} en {{m:fair_age_fnr_min_group}} y {{m:fair_age_fnr_max:f3}} en {{m:fair_age_fnr_max_group}}; los hombres superan a las mujeres, y la paridad demográfica y el PPV también difieren ({{ref:tab_model}}). Con tasas base distintas no pueden cumplirse todas: calibración por grupo y balance de clases son incompatibles [@kleinberg2017], y un PPV igual implica FPR o FNR desiguales [@chouldechova2017]. Se prioriza la FNR porque el falso negativo pierde un seguimiento necesario y el falso positivo cuesta una llamada. La brecha por edad es en parte clínica, pero la FNR del tramo mayor vulnera la no maleficencia; la *equità* (equidad matemática) falla por edad y sexo, y la *giustizia* (justicia sistémica) por raza queda latente en los proxies. @alzanbouri2024 no hallaron brecha por sexo, que debe confirmarse localmente.

## Privacidad y explicabilidad

Unas pocas variables clínicas vuelven únicos a la mayoría de los pacientes ({{ref:tab_privrob}}), aunque la inferencia de membresía queda en el azar. Se seudonimiza en producción y se anonimiza solo para publicar; la base legal es el art. 9.2.h del RGPD, asistencia sanitaria, no un consentimiento casi irrevocable. En Bolivia rigen la intimidad (art. 21) y la Acción de Protección de Privacidad (art. 130) de la @cpe2009.

SHAP ofrece un orden estable (Spearman de {{m:shap_stability_spearman:f3}}) y una explicación local para el clínico (Figura S4), pero plausibilidad no es fidelidad: el pagador, intermedio en SHAP global, cambia más decisiones que el origen de la admisión y se retira. Con revisión humana significativa la decisión no es únicamente automatizada y el art. 22 del RGPD no se activa; sin ella sí, con derecho a impugnar [@edpb2018automated].

{{table:tab_privrob}}

## Supervisión humana, seguridad y responsabilidad

La matriz de calibración de autonomía exige HITL (humano en el circuito) estricto: la IA sugiere y el profesional confirma o anula con motivo registrado (art. 14 del Reglamento); HOTL y HOOTL no son aceptables, y la revisión debe ser significativa ante el sesgo de automatización [@goddard2012]. La banda fija de ±{{m:cfg_abstention_halfwidth:f2}} escala más de la mitad de los casos y la regla de capacidad, que deriva la fracción {{m:cfg_capacity_pct:f2}} más dudosa, mejora poco al resto ({{m:abstention_cap10_auroc_rest:f3}} frente a {{m:auroc_test_calibrated:f3}}), pero acota la carga y permite auditar anulaciones contra la pérdida de habilidades.

La calibración corrige probabilidades sobreestimadas; con ruido intenso cambian decisiones y, fuera de distribución, el modelo no dice «no lo sé» ({{ref:tab_privrob}}), ilusión de certeza ante el desplazamiento hacia Bolivia. Frente a envenenamiento, manipulación de entradas, extracción del modelo y alteración del registro se exigen procedencia de datos, mínimo privilegio, cifrado y registro inmutable (Tabla S3).

La *Responsibility* (ejecución) es del proveedor (art. 16), la *Accountability* (rendición de cuentas) del hospital como responsable del despliegue (art. 26) y del profesional, y la *Liability* (responsabilidad legal) de ambos, con vigilancia poscomercialización (art. 72) y notificación de incidentes (art. 73), según el @ue2024_1689; el paciente necesita un canal de reclamación y cada sugerencia un registro, en un sistema ISO/IEC 42001 [@iso42001] alineado con el NIST AI RMF [@nist2023airmf].

## Impacto social y riesgos

El sistema puede reducir reingresos, pero añade llamadas al personal y debe permitir al paciente rechazar el seguimiento. En Bolivia, el Sistema Único de Salud amplía la atención gratuita [@ley1152_2019], pero con cajas de salud, registros fragmentados y brecha urbano-rural el modelo podría excluir a poblaciones rurales e indígenas. El riesgo más grave es el *redlining* digital por aseguradoras. La {{ref:tab_matrix}} califica como críticos la transferencia a Bolivia sin validar, la discriminación por edad y sexo, la supervisión inviable y el uso por aseguradoras (Tabla S2).

{{table:tab_matrix}}

## Medidas de mitigación y conclusión final

En la {{ref:tab_mitig}}, la reponderación de @kamiran2012 reduce ΔTPR por edad sin perder exactitud, pero en raza eleva la selección y ΔFPR (Tabla S12) y en sexo apenas cambia. Los umbrales por grupo logran las menores brechas, pero usan el atributo al decidir y tratan distinto a pacientes idénticos, algo ética y jurídicamente discutible; el gradiente exponenciado [@agarwal2018] empeora raza y edad y mejora sexo. Todos los intervalos se superponen con la línea base: ninguna mitigación es concluyente sin validación local.

{{table:tab_mitig}}

GlucoReadmit no debería desplegarse en su forma actual; podría desplegarse solo como apoyo a la decisión en un piloto que cumpla las condiciones de la {{ref:tab_matrix}}, desde la validación local con un AUROC no inferior al de la RL hasta la prohibición contractual del uso por aseguradoras: más falsos positivos a cambio de menos falsos negativos, de forma documentada.

# Limitaciones del estudio

En primer término, el sistema es hipotético y sus efectos sobre el personal y los pacientes se infieren de la literatura. En segundo término, los datos son estadounidenses de 1999–2008, carecen de nivel socioeconómico y usan una etiqueta que mezcla necesidad y acceso, por lo que el sesgo de etiqueta propio no se midió directamente. En tercer término, varios grupos tienen pocos positivos e intervalos amplios, y las pruebas fuera de distribución y de membresía son simuladas.

# Conclusiones

La auditoría muestra con datos propios la falacia de la ceguera: excluir raza, sexo y edad no impide reconstruir la raza ni repartir desigualmente los falsos negativos, y una explicación plausible puede subestimar una variable socioeconómica. También muestra que la supervisión humana debe diseñarse con capacidad y que ninguna mitigación es concluyente sin validación local. El protocolo convierte los 15 contenidos en condiciones verificables y sostiene el veredicto: no desplegar GlucoReadmit en su forma actual, sino solo como apoyo a la decisión en un piloto local, precedido en Bolivia de reglas de protección de datos.
