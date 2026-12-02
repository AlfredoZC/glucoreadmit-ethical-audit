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
abstract_es: "Se realizó una auditoría ética de GlucoReadmit, sistema hipotético de inteligencia artificial que estima al alta el riesgo de reingreso a 30 días en pacientes con diabetes. Con un enfoque mixto, se combinó una auditoría algorítmica de {{m:n_clean:int}} encuentros del conjunto UCI Diabetes 130-US con un análisis normativo europeo y boliviano de los 15 contenidos de una auditoría ética. El modelo discrimina de forma modesta (AUROC de {{m:hgb_test_auroc:f3}}) y, aunque no recibe raza, sexo ni edad, sus entradas distinguen la raza blanca de la afroamericana (AUROC de {{m:race_leakage_auc:f3}}); la brecha de sensibilidad entre edades llega a {{m:fair_age_delta_tpr:f3}}. La ceguera ante atributos protegidos no evita la discriminación indirecta. Se concluye que el sistema no debería desplegarse en su forma actual y solo sería aceptable como apoyo a la decisión, con supervisión humana significativa y condiciones medibles."
abstract_en: "An ethics audit was carried out on GlucoReadmit, a hypothetical artificial intelligence system that estimates, at discharge, the risk of 30-day readmission in patients with diabetes. With a mixed approach, an algorithmic audit of {{m:n_clean:int}} encounters from the UCI Diabetes 130-US dataset was combined with a European and Bolivian normative analysis of the 15 contents of an ethics audit. The model discriminates modestly (AUROC of {{m:hgb_test_auroc:f3}}) and, although it does not receive race, sex or age, its inputs distinguish White from African American race (AUROC of {{m:race_leakage_auc:f3}}); the sensitivity gap between age bands reaches {{m:fair_age_delta_tpr:f3}}. Blindness to protected attributes does not prevent indirect discrimination. It is concluded that the system should not be deployed in its current form and would only be acceptable as decision support, with meaningful human oversight and measurable conditions."
abstract_pt: "Realizou-se uma auditoria ética do GlucoReadmit, sistema hipotético de inteligência artificial que estima na alta o risco de readmissão em 30 dias em pacientes com diabetes. Com uma abordagem mista, combinou-se uma auditoria algorítmica de {{m:n_clean:int}} internações do conjunto UCI Diabetes 130-US com uma análise normativa europeia e boliviana dos 15 conteúdos de uma auditoria ética. O modelo discrimina de forma modesta (AUROC de {{m:hgb_test_auroc:f3}}) e, embora não receba raça, sexo nem idade, suas entradas distinguem a raça branca da afro-americana (AUROC de {{m:race_leakage_auc:f3}}); a diferença de sensibilidade entre faixas etárias chega a {{m:fair_age_delta_tpr:f3}}. A cegueira diante de atributos protegidos não evita a discriminação indireta. Conclui-se que o sistema não deveria ser implantado em sua forma atual e só seria aceitável como apoio à decisão, com supervisão humana significativa e condições mensuráveis."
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

La diabetes es una carga creciente en Bolivia, donde la prevalencia estandarizada en personas adultas se estimó en 2022 en 17.3 de cada 100, con un intervalo de incertidumbre de 7.9 a 29.7 [@ncdrisc2024]. Sus reingresos tempranos son costosos y en parte evitables, y los modelos que los predicen discriminan de forma modesta [@huang2021]. Lo técnicamente correcto puede no ser éticamente aceptable: @obermeyer2019 mostraron que un algoritmo que usaba el gasto como etiqueta asignaba menos riesgo a pacientes negros igual de enfermos.

Los estudios sobre el conjunto de reingresos diabéticos más usado describen su construcción [@strack2014] o miden disparidades [@alzanbouri2024], pero no integran privacidad, supervisión, responsabilidad ni una decisión de despliegue, y Bolivia carece de una ley integral de protección de datos [@bolivia_datos_dlapiper2026]. Este artículo es el trabajo final del curso Aspectos éticos y sociales de la inteligencia artificial, de la licenciatura en Ingeniería en Inteligencia Artificial. Su objetivo es auditar éticamente GlucoReadmit, sistema hipotético de predicción del reingreso a 30 días en pacientes con diabetes, en los 15 contenidos de una auditoría ética, y decidir con condiciones medibles si debería desplegarse.

# Metodología

## Diseño, sistema y datos

El enfoque es mixto: auditoría algorítmica cuantitativa y análisis normativo-documental de la normativa europea y boliviana. GlucoReadmit es hipotético: al firmarse el alta muestra a la enfermería de gestión de altas y al médico la probabilidad calibrada con su explicación y sugiere una llamada temprana o una cita de control, que el profesional confirma o anula con motivo; quien no es seleccionado recibe la atención habitual. Los datos se buscaron en Google Dataset Search, data.who.int y data.gov, y la literatura con Perplexity, Consensus y Litmaps. Se usó el conjunto UCI Diabetes 130-US hospitals (1999–2008, CC BY 4.0), cuya etiqueta es el reingreso antes de 30 días frente a uno posterior o ninguno.

Tras excluir fallecimientos, cuidados paliativos y sexo inválido quedan {{m:n_clean:int}} de {{m:n_raw:int}} encuentros, de {{m:n_patients:int}} pacientes, con una tasa base de {{m:readmit_rate_clean:f3}}. Se eliminó el peso, casi siempre ausente, y los faltantes de pagador, especialidad y raza se codificaron como categoría propia. Entrenamiento ({{m:n_train:int}}), validación ({{m:n_val:int}}) y prueba ({{m:n_test:int}}) se separaron por paciente, sin fuga; raza, sexo y edad no son entradas y se usan solo para auditar. Se comparó un HistGradientBoosting (HGB, caja negra auditada) con una regresión logística (RL, caja de cristal), con umbral de Youden y calibración isotónica ajustados en validación.

## Protocolo de auditoría

Por grupo se calcularon selección, TPR, FPR, FNR y PPV con intervalos bootstrap del 95 % y las brechas de {{ref:eq_eo}} entre grupos con al menos {{m:cfg_min_n:int}} encuentros y {{m:cfg_min_pos:int}} positivos. La fuga se midió prediciendo la raza blanca frente a la afroamericana desde las entradas, antes y después de retirar los cinco proxies con mayor V de Cramér; el sesgo de etiqueta se replicó con datos sintéticos públicos.

{{eq:eq_eo}}

Se evaluaron SHAP, cuya aditividad expresa {{ref:eq_shap}}, y una prueba contrafactual que fija el pagador o el origen de la admisión; k-anonimato e inferencia de membresía; calibración, ruido gaussiano y datos fuera de distribución; y dos reglas de escalamiento humano, una banda fija de ±{{m:cfg_abstention_halfwidth:f2}} y una regla de capacidad que deriva la fracción {{m:cfg_capacity_pct:f2}} más dudosa. Se compararon reponderación, CorrelationRemover, gradiente exponenciado, que operacionaliza {{ref:eq_penalty}}, y umbrales por grupo. Los riesgos se calificaron por probabilidad e impacto, y las medidas, como condiciones medibles.

Código y resultados: https://github.com/AlfredoZC/glucoreadmit-ethical-audit. Material suplementario: https://github.com/AlfredoZC/glucoreadmit-ethical-audit/blob/main/MATERIAL_SUPLEMENTARIO.md.

{{eq:eq_shap}}

{{eq:eq_penalty}}

# Resultados y discusión

## Descripción del sistema y objetivo

GlucoReadmit es un sistema sociotécnico: codifica valores al elegir qué error minimizar, escala esa elección a miles de altas y reparte un recurso escaso, el seguimiento. Su objetivo es de beneficencia, reducir reingresos evitables, y solo es verificable como detectar la mayoría de los reingresos sin superar la capacidad del servicio. La {{ref:tab_model}} muestra que la caja negra apenas supera a la de cristal, en línea con la literatura [@huang2021]; según el compromiso entre precisión e interpretabilidad del curso, esa ganancia no justifica la opacidad, que las explicaciones posteriores no compensan [@ghassemi2021], y por eso se exige usar la RL si el HGB no la supera localmente.

Con el umbral de Youden, el sistema marca una fracción {{m:fair_overall_selection_rate:f3}} de las {{m:n_test:int}} altas de prueba, acierta en {{m:fair_overall_ppv:f3}} de los seleccionados y deja sin detectar una fracción {{m:fair_overall_fnr:f3}} de los reingresos: solo es viable para una intervención barata, como una llamada. En el marco de riesgo del curso, el diagnóstico médico es crítico; GlucoReadmit no diagnostica, pero asigna atención. El @ue2024_1689 no lo lista literalmente: sería de alto riesgo por el Anexo III, apartado 5, letra a, si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias, o por el Anexo I como software de un producto sanitario, con obligaciones aplazadas a diciembre de 2027 o agosto de 2028 por el @ue2026_1744. La auditoría lo trata como de alto riesgo.

{{table:tab_model}}

## Stakeholders y datos utilizados

La {{ref:tab_stake}} mapea los nueve actores del ecosistema de decisión del curso en sus capas de origen, integración y aplicación, más comité de ética, familia, aseguradoras y reguladores. Revela una asimetría de poder: la institución y las aseguradoras ganan eficiencia y el paciente, con menos voz, asume el falso negativo, un conflicto que @char2018 anticipan al advertir que los algoritmos clínicos pueden servir intereses financieros antes que el cuidado.

{{table:tab_stake}}

Los datos provienen de hospitales estadounidenses [@clore2014]: {{m:counts_race.Caucasian:int}} encuentros de raza blanca, {{m:counts_race.AfricanAmerican:int}} afroamericana, {{m:counts_race.Hispanic:int}} hispana, {{m:counts_race.Asian:int}} asiática y {{m:counts_race.Unknown:int}} desconocida; {{m:counts_gender.Female:int}} de mujeres y {{m:counts_gender.Male:int}} de hombres. @strack2014 documentan que el peso casi no se registró y que pagador y especialidad faltan a menudo; no hay nivel socioeconómico. Diagnósticos y raza son categorías especiales del art. 9 del @rgpd2016, con identificadores seudónimos, y la minimización del curso lleva a retirar el pagador, proxy socioeconómico. Además, las categorías raciales estadounidenses no representan a los grupos protegidos en Bolivia, vinculados a los pueblos indígena originario campesinos, la condición afroboliviana, el área rural y el idioma [@ley045_2010; @cpe2009]: sin validación local no es equitativo allí.

## Sesgos y análisis de fairness

Según la taxonomía del curso hay sesgo histórico y de medición (el reingreso depende del acceso), de representación (grupos pequeños), de selección (un país y un periodo) y algorítmico (el promedio favorece a la mayoría). El sesgo de etiqueta se ilustró con los datos sintéticos de @obermeyer_data2019: entre las {{m:obermeyer_n_top3_cost:int}} personas del 3 % de mayor puntaje, la proporción de pacientes negros es {{m:obermeyer_black_share_top3_cost:f3}} al ordenar por costo y {{m:obermeyer_black_share_top3_need:f3}} por necesidad.

GlucoReadmit aplica *fairness through unawareness* (equidad por omisión), pero sus entradas distinguen la raza blanca de la afroamericana con un AUROC de {{m:race_leakage_auc:f3}} ({{m:race_leakage_n:int}} encuentros), que sin los cinco proxies (especialidad, código de pagador, tipo y origen de la admisión, número de diagnósticos) solo baja a {{m:race_leakage_auc_without_top5:f3}}, y el sexo se infiere con un AUROC de {{m:gender_leakage_auc:f3}}. Es la falacia de la ceguera del curso, A ∉ X pero P(A|X) alta: el atributo excluido sigue codificado en las demás variables y la omisión no evita la discriminación indirecta.

La {{ref:tab_model}} y la Figura S1 del Material suplementario muestran que la mayor brecha de *equalized odds* es por edad, con una FNR de {{m:fair_age_fnr_min:f3}} en {{m:fair_age_fnr_min_group}} y {{m:fair_age_fnr_max:f3}} en {{m:fair_age_fnr_max_group}}. Los hombres tienen una FNR de {{m:fair_gender_fnr_max:f3}} y las mujeres de {{m:fair_gender_fnr_min:f3}}, con intervalos que no se superponen; la brecha racial depende del grupo hispano, pequeño, y es frágil. La celda interseccional más afectada ({{m:fair_intersectional_fnr_max_group}}) llega a {{m:fair_intersectional_fnr_max:f3}}.

Las tres métricas del curso no pueden cumplirse a la vez: @kleinberg2017 demostraron que la calibración por grupo y el balance de las clases positiva y negativa son incompatibles salvo con tasas base iguales o predicción perfecta, y @chouldechova2017 que, con prevalencias distintas, un PPV igual implica FPR o FNR desiguales. Aquí las tasas base difieren por edad ({{m:readmit_rate_age_group.[20-30):f3}} en el tramo [20-30) y {{m:readmit_rate_age_group.[50-60):f3}} en [50-60)) y la paridad demográfica y el PPV también se separan. Se prioriza la FNR, como la igualdad de oportunidades de @hardt2016, porque el falso negativo pierde un seguimiento necesario y el falso positivo cuesta una llamada y cierta ansiedad, un daño menor y reversible: una declaración de valores morales, en palabras del curso.

La brecha por edad es en parte clínica, porque tasas base y perfiles difieren y los tramos jóvenes son pequeños, pero la FNR alta en personas mayores vulnera la no maleficencia en el grupo más frágil. La *equità* (equidad matemática) falla por edad y sexo, y la *giustizia* (justicia sistémica) queda comprometida por raza a través de los proxies. @alzanbouri2024, con el mismo conjunto, hallaron disparidades por edad y raza pero equilibrio por sexo, por lo que la brecha por sexo debe confirmarse con datos locales.

## Privacidad y explicabilidad

La {{ref:tab_evid}} muestra que con edad, sexo y raza casi nadie es único, pero con variables clínicas más de la mitad de los pacientes lo es; la inferencia de membresía queda en el azar y la brecha entre entrenamiento y prueba es mayor en el HGB: regularizar es un requisito ético. En producción se seudonimiza, porque hay que volver al paciente, auditar decisiones y atender derechos de acceso y rectificación, y solo se anonimiza lo que se publica, como en el ejemplo de diabetes del curso.

La base legal es la asistencia sanitaria (art. 9.2.h del RGPD) y no el consentimiento, porque retirar un dato de un modelo entrenado no siempre es posible; la gobernanza sigue el ciclo minimizar, cifrar, aislar, autorizar, validar, monitorear y eliminar, con privacidad diferencial opcional frente a la inversión del modelo. En Bolivia protegen la intimidad los arts. 21 y 130 de la @cpe2009, insuficientes sin reglas institucionales.

{{table:tab_evid}}

La explicabilidad se diseña por audiencia, según la pirámide del curso: el clínico ve una explicación local SHAP, como la del paciente {{m:shap_example_index:int}} (probabilidad {{m:shap_example_prob:f3}}), cuyo riesgo elevan el destino al alta y las hospitalizaciones previas (Figura S4 del Material suplementario); el paciente, un contrafactual accionable; y el auditor, una ficha de modelo. El orden global es estable (Spearman de {{m:shap_stability_spearman:f3}}), pero plausibilidad no es fidelidad: el pagador es intermedio en SHAP y fijarlo cambia casi cuatro veces más decisiones que fijar el origen de la admisión [@ghassemi2021]. Con revisión humana significativa el art. 22 del RGPD no se activa; sin ella sí, con derecho a impugnar [@edpb2018automated], y el art. 86 del Reglamento de IA añade el derecho a explicación.

## Supervisión humana, seguridad y responsabilidad

La matriz de calibración de autonomía del curso exige supervisión humana estricta (HITL): la IA sugiere y el profesional confirma o anula con motivo, como exige el art. 14 del @ue2024_1689, y HOTL y HOOTL no son aceptables. Pero la supervisión crea cuellos de botella: la banda fija escala más de la mitad de los casos, y la regla de capacidad deriva solo la fracción {{m:cfg_capacity_pct:f2}} más dudosa y deja al resto un AUROC de {{m:abstention_cap10_auroc_rest:f3}} frente a {{m:auroc_test_calibrated:f3}} ({{ref:tab_evid}}), mejora marginal cuyo valor es acotar la carga.

El sesgo de automatización es frecuente en el apoyo clínico [@goddard2012], y la revisión debe ser real, competente y capaz de cambiar la decisión, no una aprobación automática [@edpb2018automated]: el profesional ve probabilidad, explicación y avisos de datos atípicos, recibe formación, y se audita la tasa de aceptación para vigilar la dependencia excesiva y el *deskilling* (pérdida de habilidades).

Un modelo exacto no siempre es seguro. La calibración reduce el Brier de {{m:brier_test_raw:f3}} a {{m:brier_test_calibrated:f3}}, aunque en grupos pequeños la brecha calibrada supera el límite de la condición C3 (Tabla S6). Con ruido el AUROC baja a {{m:noise_auroc_sigma_0_5:f3}}, y ante datos fuera de distribución el modelo no dice «no lo sé»; un detector con AUROC de {{m:ood_detection_auroc:f3}} deriva esos casos a un humano, aunque la prueba sintética no sustituye validar el paso del Hospital A al B, aquí de Estados Unidos a Bolivia. Frente al envenenamiento de datos, la manipulación de entradas, la extracción del modelo y la alteración del registro se exigen procedencia, validación de esquema, límite de consultas, mínimo privilegio y registro inmutable.

La responsabilidad sigue el caso del falso negativo médico del curso. La *Responsibility* (ejecución técnica) es del proveedor (art. 16); la *Accountability* (rendición de cuentas), del profesional y del hospital como responsable del despliegue (art. 26); y la *Liability* (responsabilidad legal), de la institución y, por defectos, del proveedor, con vigilancia poscomercialización (art. 72), notificación de incidentes (art. 73) y multas (art. 99). Un sistema de gestión ISO/IEC 42001 [@iso42001] y las funciones del NIST AI RMF [@nist2023airmf] lo estructuran. En Bolivia, sin ley de IA, la reparación depende de la responsabilidad profesional y contractual, de un canal de reclamación y de la Acción de Protección de Privacidad.

## Impacto social y riesgos

Si el seguimiento funciona, el sistema llega a la mayoría de quienes reingresarán, pero añade llamadas a la enfermería y debe permitir al paciente rechazar el seguimiento, en coherencia con la dignidad y la inclusión de la UNESCO [@unesco2021]. En Bolivia, el Sistema Único de Salud amplía la atención gratuita [@ley1152_2019], pero con registros fragmentados y una brecha urbano-rural un modelo basado en llamadas podría omitir a poblaciones rurales, indígenas o sin teléfono, una inequidad a escala contraria a la @ley045_2010. El riesgo más grave es el desvío de finalidad, el *redlining* digital de aseguradoras que usaran el puntaje para primas, que el Reglamento europeo considera de alto riesgo en seguros de salud.

La {{ref:tab_matrix}} integra los 15 contenidos en una matriz de auditoría y de riesgos; son críticos la transferencia a Bolivia sin validar, la discriminación por edad y sexo, la supervisión inviable y el uso por aseguradoras. Los riesgos interactúan: retirar el pagador mejora privacidad y equidad pero puede restar desempeño, y la supervisión reduce el sesgo algorítmico pero introduce el humano.

{{table:tab_matrix}}

## Medidas de mitigación y conclusión final

En la {{ref:tab_mitig}}, la reponderación de @kamiran2012 reduce la brecha por edad sin perder exactitud, pero en raza eleva la selección y ΔFPR (más llamadas) y en sexo apenas cambia. Los umbrales por grupo logran las menores brechas, pero usan el atributo al decidir y tratan distinto a pacientes clínicamente idénticos, algo discutible ante la @ley045_2010. El gradiente exponenciado [@agarwal2018], implementado con Fairlearn [@weerts2023], mejora el sexo pero empeora raza y edad, como anticipan @pfohl2021. Todos los intervalos se superponen con la línea base: ninguna mitigación es concluyente.

Como pide la gobernanza entendida como ingeniería del compromiso ético, el compromiso elegido se documenta: más falsos positivos a cambio de menos falsos negativos, reponderación, pagador retirado y RL si el HGB no la supera; el atributo sensible solo se usa para medir sesgos, como permite el art. 4 bis del @ue2026_1744. GlucoReadmit no debería desplegarse en su forma actual: podría desplegarse solo como apoyo a la decisión, en un piloto local que cumpla las condiciones C1 a C10 de la {{ref:tab_conditions}}, y detenerse si una falla: su ganancia es marginal, la ceguera no evita la discriminación indirecta y la población de destino no se ha evaluado.

{{table:tab_mitig}}

{{table:tab_conditions}}

# Limitaciones del estudio

En primer término, el sistema es hipotético y sus efectos sobre el personal y los pacientes se infieren de la literatura. En segundo término, los datos son estadounidenses de 1999 a 2008, carecen de nivel socioeconómico y su etiqueta mezcla necesidad y acceso; el sesgo de etiqueta propio se ilustró con datos sintéticos, no se midió. En tercer término, varios grupos tienen pocos positivos, las brechas se midieron en el punto de Youden y no en un umbral ajustado a la capacidad, y las pruebas de ruido, de datos atípicos y de membresía son simuladas.

# Conclusiones

La auditoría muestra con evidencia propia que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que una explicación plausible puede subestimar una variable socioeconómica, que la supervisión humana solo es significativa si se diseña con capacidad y que ninguna mitigación es concluyente sin validación local. Su aporte es un protocolo que traduce los 15 contenidos de una auditoría ética en pruebas reproducibles y condiciones verificables. En la práctica, GlucoReadmit solo es aceptable como apoyo a la decisión en un piloto local con condiciones medibles, precedido en Bolivia de reglas de protección de datos y de una validación con los grupos protegidos del país.
