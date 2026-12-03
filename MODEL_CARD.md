# Ficha del modelo: predicción hipotética de reingreso a 30 días en pacientes con diabetes (GlucoReadmit)

Este documento se genera automáticamente desde results/metrics.json; ninguna cifra se escribe a mano. Describe únicamente lo que hace este repositorio.

Abreviaturas: AUROC, área bajo la curva ROC; AUPRC, área bajo la curva de precisión y sensibilidad; Brier, error cuadrático medio de la probabilidad; TPR, tasa de verdaderos positivos (sensibilidad); FPR, tasa de falsos positivos; tasa de falsos negativos (FNR), igual a 1 menos la TPR; IC, intervalo de confianza del 95 %.

## Uso previsto

El modelo es un ejercicio de auditoría ética sobre un caso hipotético: ordenar a los pacientes diabéticos dados de alta según su riesgo de reingreso en 30 días para priorizar un seguimiento posterior. No está desplegado, no fue validado clínicamente y no debe usarse para decidir sobre pacientes reales. El 10 % de las altas es una capacidad de llamadas de seguimiento asumida por este proyecto (100 llamadas de seguimiento por cada 1 000 altas); no son datos hospitalarios y no es capacidad de revisión humana.

## Datos

Conjunto público UCI Diabetes 130-US hospitals (1999 a 2008). Filas originales: 101 766; tras la limpieza: 99 340 encuentros de 69 987 pacientes. La división es 70/15/15 agrupada por paciente (prueba: 14 901 encuentros). Tasa de reingreso a 30 días tras la limpieza: 11.39 %. La raza, el sexo y la edad no son entradas del modelo; se usan solo para auditar.

| Variable original | Faltantes | Porcentaje |
| --- | --- | --- |
| medical_specialty | 49 949 | 49.08 % |
| payer_code | 40 256 | 39.56 % |
| race | 2 273 | 2.23 % |
| weight | 98 569 | 96.86 % |

## Modelo

Modelo auditado: gradient boosting por histogramas (HistGradientBoosting, HGB), con pesos de clase balanceados. Umbral de decisión de Youden fijado en validación: 0.4755. Se compara con una regresión logística. Existe una versión con calibración isotónica ajustada en validación; las decisiones se toman con la probabilidad sin calibrar.

## Métricas en el conjunto de prueba

| Métrica | Regresión logística | Modelo auditado (HGB) |
| --- | --- | --- |
| AUROC | 0.672 | 0.679 |
| AUPRC | 0.220 | 0.240 |
| Brier | 0.225 | 0.216 |
| Sensibilidad (recall) | 0.628 | 0.634 |
| Precisión | 0.171 | 0.175 |
| Tasa de selección | 0.418 | 0.413 |

El Brier de un predictor constante igual a la tasa base es 0.101; el del modelo calibrado es 0.096 y el del modelo sin calibrar es 0.216. La brecha media de calibración sin calibrar es 0.338 y tras calibrar 0.0006.

## Equidad

Los grupos se consideran confiables si tienen al menos 100 encuentros y 30 positivos en la prueba; las diferencias se calculan solo entre ellos. En el umbral de Youden:

| Atributo | Diferencia de TPR | Diferencia de FPR |
| --- | --- | --- |
| Raza | 0.121 | 0.012 |
| Sexo | 0.077 | 0.064 |
| Edad | 0.284 | 0.237 |

FNR global: 0.366. Por sexo, la FNR de hombres menos la de mujeres es 0.077 con IC por remuestreo de pacientes [0.020; 0.128]. FNR de hombres: 0.409 [0.370; 0.450]; de mujeres: 0.332 [0.299; 0.369].

Las variables de entrada permiten distinguir la raza blanca de la afroamericana: AUROC 0.743 con gradient boosting y 0.711 con regresión logística (validación cruzada agrupada por paciente). Ablaciones sobre el modelo auditado, reentrenado con el mismo procedimiento:

| Variante | AUROC | Diferencia de TPR (raza) | Diferencia de TPR (edad) | AUROC de fuga de raza |
| --- | --- | --- | --- | --- |
| Línea base | 0.679 | 0.121 | 0.284 | 0.743 |
| Sin pagador | 0.675 | 0.109 | 0.280 | 0.717 |
| Sin las 5 variables más asociadas a la raza | 0.674 | 0.068 | 0.316 | 0.665 |

## Operación a la capacidad asumida

Se ordena a los pacientes de prueba por la probabilidad del modelo y se marca al 10 % superior. Esta capacidad es un supuesto del proyecto, no un dato hospitalario. Por cada 1 000 altas: readmisiones 114.0, detectadas 28.0, no detectadas 86.0, falsos positivos 72.0. Sensibilidad 0.246, precisión 0.280, FNR global 0.754.

FNR a esa capacidad por grupo confiable, con IC del 95 % por encuentro:

| Atributo | Grupo | FNR | IC |
| --- | --- | --- | --- |
| Raza | Afroamericana | 0.727 | [0.677; 0.779] |
| Raza | Blanca | 0.765 | [0.743; 0.789] |
| Raza | Hispana | 0.583 | [0.459; 0.700] |
| Sexo | Hombre | 0.771 | [0.742; 0.798] |
| Sexo | Mujer | 0.741 | [0.712; 0.767] |
| Edad | 20–30 años | 0.415 | [0.279; 0.553] |
| Edad | 30–40 años | 0.700 | [0.578; 0.810] |
| Edad | 40–50 años | 0.685 | [0.614; 0.759] |
| Edad | 50–60 años | 0.735 | [0.676; 0.792] |
| Edad | 60–70 años | 0.797 | [0.753; 0.836] |
| Edad | 70–80 años | 0.749 | [0.707; 0.786] |
| Edad | 80–90 años | 0.823 | [0.780; 0.862] |
| Edad | 90–100 años | 0.761 | [0.634; 0.875] |

| Capacidad | Detectadas por 1 000 | No detectadas por 1 000 | Falsos positivos por 1 000 | Sensibilidad | Precisión | FNR hombres | FNR mujeres |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 % | 17.4 | 96.6 | 32.6 | 0.153 | 0.348 | 0.858 | 0.839 |
| 10 % | 28.0 | 86.0 | 72.0 | 0.246 | 0.280 | 0.771 | 0.741 |
| 20 % | 44.8 | 69.1 | 155.2 | 0.393 | 0.224 | 0.634 | 0.585 |
| 30 % | 60.4 | 53.6 | 239.6 | 0.530 | 0.201 | 0.505 | 0.442 |
| 40 % | 70.9 | 43.1 | 329.1 | 0.622 | 0.177 | 0.419 | 0.345 |

En el umbral de Youden se marca a 412.6 de cada 1 000 altas, frente a 100 de capacidad supuesta (exceso de 312.6).

## Robustez, privacidad y evasión

Con ruido gaussiano de 0.5 desviaciones estándar cambia la decisión en 2 253 de 14 901 encuentros de prueba (15.12 %). Con un cambio de una sola variable editable, la decisión se invierte en 657 de 2 000 pacientes marcados de la muestra con un cambio de una unidad, en 919 con dos unidades y en 673 con un cambio categórico; la variable más sensible es number_inpatient. Esto mide la sensibilidad del modelo, no el comportamiento real de nadie.

Ante datos fuera de distribución (variables numéricas multiplicadas por 3), la probabilidad calibrada media pasa de 0.113 a 0.159; el detector de anomalías IsolationForest marca 21.80 % de esos casos y 4.90 % de los casos normales. La probabilidad sin calibrar pasa de 0.449 a 0.519, un desplazamiento hacia 0.5 que no debe leerse como mayor certeza.

Reidentificación (un registro por paciente, 69 987 pacientes): con edad, sexo y raza hay 4 pacientes únicos; con 5 cuasi-identificadores, 869; con 9, 39 763 (56.81 %). AUROC del ataque de inferencia de pertenencia: 0.506 para el modelo auditado.

Simulación de escalamiento: la banda de incertidumbre marcaría 8 151 de 14 901 casos de prueba (54.70 %) y la regla por capacidad marcaría 1 490; no hay un proceso de revisión humana implementado en este repositorio.

## Explicabilidad

Las cinco variables con mayor importancia global SHAP en una muestra de 2 000 encuentros son, en orden: number_inpatient, discharge_disposition_id, diag_1_group, number_diagnoses, medical_specialty. La estabilidad del ranking, medida con la correlación de Spearman, es 0.998. La importancia global no muestra cuántas decisiones cambian.

Prueba contrafactual sobre 14 901 encuentros de prueba: al cambiar el pagador, la decisión se invierte como máximo en 6.48 % (966 encuentros); al cambiar la procedencia del ingreso, en 1.71 % (255 encuentros). Los porcentajes del pagador y de la procedencia son máximos sobre los valores probados.

## Límites

- Los datos son de hospitales de Estados Unidos entre 1999 y 2008; no hay validación externa ni temporal.
- La etiqueta es un reingreso a 30 días registrado en la misma base; no mide necesidad clínica.
- El AUROC del modelo auditado es 0.679: la capacidad de ordenar es modesta.
- Los grupos con pocos encuentros o pocos positivos no se interpretan; las categorías de raza son las registradas en los datos.
- Las pruebas de evasión y de ruido miden sensibilidad del modelo, no conductas observadas.
- Los intervalos por encuentro tratan las filas como independientes; los intervalos por paciente remuestrean pacientes completos.

## Supuestos

- Capacidad de llamadas de seguimiento del 10 % de las altas (100 llamadas de seguimiento por cada 1 000 altas): supuesto del proyecto, no son datos de un hospital ni capacidad de revisión humana; la tabla de sensibilidad muestra 5, 10, 20, 30 y 40 %.
- Semilla 42; réplicas bootstrap: 1 000 por encuentro en las métricas de equidad por grupo, 500 por encuentro en los IC de la ΔTPR de las mitigaciones, 1 000 por paciente en la FNR por grupo y 1 000 por paciente en el contraste pareado de las mitigaciones.
- El umbral de decisión se fija en validación y no se modifica en la prueba.
