# Material suplementario — Auditoría ética de inteligencia artificial: discriminación en reingresos de pacientes con diabetes

<!-- Generado por paper/build_supplement.py desde paper/supplement.md; no editar a mano. -->

Este material acompaña al artículo y contiene el detalle que no cabe en él. Todas las cifras se generan desde `results/metrics.json` y `results/tables/*.csv` del repositorio https://github.com/AlfredoZC/glucoreadmit-ethical-audit, por lo que coinciden con el artículo. Las figuras están en `results/figures/`.

## S1. Stakeholders

El ecosistema de decisión del curso distingue nueve actores en tres capas: origen (proveedor de datos, científico de datos, desarrollador), integración (proveedor del modelo, fabricante, empresa, institución) y aplicación (profesional y paciente o usuario). A ellos se suman el comité de ética, la familia, las aseguradoras y los reguladores. La Tabla S1 detalla intereses, beneficios, daños, poder y conflictos.

**Tabla S1.** *Mapa completo de stakeholders de GlucoReadmit*

| Actor | Capa | Interés | Beneficio esperado | Daño posible | Poder y voz | Conflicto principal |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Proveedor de datos (hospitales de origen) | Origen | Uso legítimo de sus registros | Valor científico | Reidentificación de sus pacientes | Alto sobre los datos; ninguno sobre el uso | Uso secundario frente a confidencialidad |
| Científico de datos | Origen | Desempeño y equidad medibles | Prestigio técnico | Sesgos no detectados | Alto técnico | Optimizar la media frente al peor subgrupo |
| Desarrollador | Origen | Software estable | Producto funcional | Errores de integración | Alto técnico | Plazos frente a pruebas |
| Proveedor del modelo | Integración | Producto conforme y vendible | Ingresos | Obligaciones del art. 16 del Reglamento de IA | Alto | Reserva comercial frente a transparencia |
| Fabricante o integrador del software clínico | Integración | Encaje en el flujo de alta | Contratos | Fallos de interfaz | Medio | Usabilidad frente a supervisión |
| Empresa comercializadora | Integración | Mercado | Ingresos | Responsabilidad contractual | Alto económico | Venta a aseguradoras |
| Institución que despliega (hospital, SUS o caja de salud) | Integración | Menos reingresos y costos | Ahorro y calidad | Obligaciones del art. 26 del Reglamento de IA | Muy alto | Eficiencia frente a equidad |
| Comité de ética asistencial | Integración | Proteger derechos | Legitimidad | Carga de revisión | Veto si se le asigna | Rapidez frente a deliberación |
| Profesional clínico y enfermería de alta | Aplicación | Apoyo sin perder criterio | Mejor priorización | Más llamadas, sesgo de automatización, pérdida de habilidades | Medio: decide caso a caso | Confiar en la máquina frente a su juicio |
| Paciente | Aplicación | Atención oportuna, privacidad y trato igual | Seguimiento que evita un reingreso | Falso negativo, reidentificación, estigma | Bajo: sin voz en el diseño | Beneficio individual frente a uso de sus datos |
| Familia y cuidadores | Aplicación | Información y apoyo al alta | Menos crisis | Carga del cuidado | Bajo | Llamadas frente a privacidad del paciente |
| Aseguradoras y pagadores | Externo | Reducir costos | Eficiencia | Uso del puntaje para primas o coberturas | Alto económico | Desvío de finalidad |
| Reguladores (autoridades europeas; Ministerio de Salud de Bolivia) | Externo | Cumplimiento y seguridad | Supervisión | Capacidad limitada sin ley de datos en Bolivia | Alto legal | Promover innovación frente a proteger |

*Nota.* Capas del ecosistema de decisión del curso (origen, integración y aplicación) y familia de constructores, implementadores y usuarios. Poder: capacidad de cambiar el diseño o el uso del sistema. Elaboración propia.

Los conflictos centrales son tres:

- **Institución y aseguradoras frente a paciente.** La eficiencia (menos reingresos, menos costos) puede imponerse a la equidad; el paciente soporta el falso negativo y no participa en el diseño.
- **Carga del personal frente a supervisión.** Con el umbral de Youden el modelo marca una fracción 0.413 de las altas; si el personal no puede revisar ese volumen, la supervisión se vuelve una aprobación automática.
- **Transparencia comercial frente a explicabilidad.** El proveedor puede resistirse a publicar la ficha de modelo o las pruebas de fidelidad.

## S2. Matriz de riesgos

La Tabla S2 es el registro de riesgos con probabilidad, impacto, nivel, indicador, mitigación y responsable. Los cuatro riesgos críticos coinciden con los de la Tabla 4 del artículo.

**Tabla S2.** *Registro de riesgos (probabilidad × impacto) con responsable e indicador*

| Riesgo | Probabilidad | Impacto | Nivel | Indicador y disparador | Mitigación | Responsable |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Transferencia a Bolivia sin validar (población, época, categorías) | Alta | Alta | Crítico | AUROC local menor que 0.672 o brechas mayores que las auditadas | Validación local prospectiva antes del piloto | Equipo de datos y comité de ética |
| Discriminación por edad y sexo (FNR desigual) | Alta | Alta | Crítico | ΔTPR por edad mayor que 0.041 o por sexo mayor que 0.072 | Reponderación y monitoreo trimestral por subgrupo | Comité de equidad |
| Supervisión humana inviable o superficial | Alta | Alta | Crítico | Escalados por encima de la fracción 0.10 o tasa de anulación sin variación | Regla de capacidad, formación, auditoría de anulaciones | Jefatura clínica |
| Uso del puntaje por aseguradoras | Media | Muy alta | Crítico | Cualquier solicitud de acceso por pagadores | Prohibición contractual y control de acceso | Dirección jurídica |
| Proxies de raza y pagador | Media | Alta | Alto | Fuga de raza con AUROC mayor que 0.665 tras retirar proxies | Retirar el pagador; auditar con atributos locales | Equipo de datos |
| Reidentificación | Media | Alta | Alto | Pacientes únicos con cuasi-identificadores clínicos (56.81 % en la auditoría) | Seudonimización, generalización y control de acceso | Delegado de protección de datos |
| Descalibración y deriva (drift) | Alta | Media | Alto | Brecha de calibración por grupo mayor que 0.02 | Recalibración trimestral | Equipo de datos |
| Fallo silencioso fuera de distribución | Media | Alta | Alto | Casos marcados por el detector (AUROC de detección 0.727) | Detector previo a la inferencia y derivación a humano | Equipo de datos |
| Sesgo de automatización y pérdida de habilidades | Alta | Media | Alto | Proporción de sugerencias aceptadas sin cambios | Formación y casos de control | Jefatura clínica |
| Vacío de rendición de cuentas | Media | Alta | Alto | Sugerencias sin registro completo | Registro inmutable y responsable designado | Institución y proveedor |
| Envenenamiento o manipulación de datos | Baja | Alta | Medio | Cambios abruptos en la distribución de entradas | Procedencia de datos y validación de esquema | Equipo de seguridad |
| Explicación engañosa (plausible pero no fiel) | Media | Media | Medio | Decisiones que cambian al fijar variables no clínicas (6.48 % con el pagador) | Pruebas de fidelidad en cada versión | Proveedor |

*Nota.* Probabilidad e impacto: baja, media, alta o muy alta; nivel crítico cuando el daño es grave o irreversible. Las cifras de los indicadores provienen de results/metrics.json. Elaboración propia.

## S3. Seguridad: modelo de amenazas, lista de verificación y robustez

La Tabla S3 aplica la lista de ocho puntos para ingenieros de IA del curso y las amenazas por etapa del ciclo de vida. La arquitectura de siete pasos del curso se concreta así: datos seudonimizados → minimización (sin pagador ni atributos sensibles) → validación de entrada (esquema, rango y detector fuera de distribución) → inferencia del modelo → salida calibrada con explicación → autorización humana (HITL) → monitoreo (registro, deriva y equidad).

**Tabla S3.** *Lista de verificación de ocho puntos del curso y modelo de amenazas aplicados a GlucoReadmit*

| Punto o amenaza | Aplicación a GlucoReadmit | Evidencia o control |
| --- | :---: | :---: |
| Clasificar datos | Datos de salud y origen racial (categorías especiales) | Art. 9 del RGPD; seudonimización |
| Minimizar contexto | Retirar el pagador; no usar raza, sexo ni edad como entradas | Fuga de raza medida con AUROC 0.743 |
| Cifrar y gestionar claves | Cifrado en tránsito y en reposo; claves en gestor de secretos | Control de diseño (piloto) |
| Separar entornos | Desarrollo con datos públicos; producción con datos seudonimizados | Repositorio sin datos crudos |
| Validar entradas | Esquema, rangos y detector fuera de distribución | AUROC de detección 0.727 |
| Filtrar salidas | Solo probabilidad calibrada, nivel y explicación; sin datos de otros pacientes | Brier calibrado 0.096 |
| Limitar acciones | La IA sugiere; el profesional decide y registra el motivo | HITL con regla de capacidad |
| Auditar y borrar | Registro de quién, qué, cuándo y por qué; retención definida | Registro de auditoría de la demo |
| Envenenamiento de datos de reentrenamiento | Registros manipulados alteran el modelo | Procedencia, sumas de verificación, revisión de anomalías |
| Evasión o manipulación de entradas | Codificar el alta para cambiar el puntaje | Ruido máximo: AUROC 0.666 y 15.12 % de decisiones cambiadas |
| Extracción o inversión del modelo | Consultas masivas por la interfaz | Límite de consultas, autenticación, privacidad diferencial opcional |
| Inferencia de membresía | Saber si un paciente estuvo en el entrenamiento | AUC del ataque 0.506 (azar) |
| Alteración del registro de auditoría | Borrar anulaciones o motivos | Registro inmutable y control de acceso por roles |

*Nota.* Los ocho puntos siguen la lista para ingenieros de IA del curso; las amenazas, la matriz por etapa del ciclo de vida. Elaboración propia.

La robustez se midió con ruido gaussiano (Tabla S4) y con entradas fuera de distribución (Tabla S5). Con el ruido más intenso el AUROC del modelo auditado baja a 0.666 y cambia el 15.12 % de las decisiones. Ante entradas fuera de distribución la probabilidad media sube de 0.449 a 0.519: el modelo no dice «no lo sé» (ilusión de certeza). La prueba es sintética (variables multiplicadas por 3.00) y no sustituye la validación en hospitales bolivianos; como mitigación adicional se propone la exposición a valores atípicos (Outlier Exposure) en el reentrenamiento.

**Tabla S4.** *Robustez frente a ruido gaussiano en las variables numéricas*

| Modelo | sigma | AUROC | % de decisiones que cambian |
| --- | :---: | :---: | :---: |
| logreg | 0.10 | 0.671 | 2.62 |
| logreg | 0.25 | 0.668 | 7.02 |
| logreg | 0.50 | 0.660 | 13.31 |
| hgb | 0.10 | 0.678 | 1.22 |
| hgb | 0.25 | 0.678 | 7.31 |
| hgb | 0.50 | 0.666 | 15.12 |

*Nota.* sigma = desviación del ruido en unidades de la desviación de cada variable; % de decisiones que cambian sobre 14 901 altas.

**Tabla S5.** *Entradas fuera de distribución e ilusión de certeza*

| Conjunto | n | Probabilidad media sin calibrar | Probabilidad media calibrada | % marcados positivos | % detectados como anómalos | AUROC del detector |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| in\_distribution | 2 000 | 0.449 | 0.113 | 39.95 | 4.90 | 0.727 |
| ood\_x3 | 2 000 | 0.519 | 0.159 | 50.05 | 21.80 | 0.727 |

*Nota.* in\_distribution: muestra del conjunto de prueba; ood\_x3: la misma muestra con las variables numéricas multiplicadas por 3.00. Porcentajes sobre cada muestra.

La calibración isotónica reduce la brecha global de calibración de 0.338 a 0.001 y el Brier de 0.216 a 0.096, con un AUROC de 0.678; la Tabla S6 muestra la calibración por grupo. Como la calibración isotónica produce mesetas, muchas altas comparten la misma probabilidad calibrada en el umbral (semiancho efectivo de la regla de capacidad: 0.00); por eso el desempate de la regla de capacidad usa la distancia de la probabilidad sin calibrar al umbral original. La banda fija de ±0.05 escala el 54.70 % de los casos, mientras la regla de capacidad escala el 10.00 % con un AUROC del resto de 0.689.

**Tabla S6.** *Calibración por grupo antes y después de la calibración isotónica*

| Atributo | Grupo | n | Tasa base | Brecha sin calibrar | Brier sin calibrar | Brier calibrado |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 0.114 | 0.338 | 0.216 | 0.096 |
| race | AfricanAmerican | 2 900 | 0.105 | 0.352 | 0.222 | 0.090 |
| race | Asian | 98 | 0.082 | 0.331 | 0.173 | 0.067 |
| race | Caucasian | 11 016 | 0.116 | 0.337 | 0.216 | 0.097 |
| race | Hispanic | 360 | 0.167 | 0.293 | 0.211 | 0.123 |
| race | Other | 223 | 0.094 | 0.318 | 0.192 | 0.081 |
| race | Unknown | 304 | 0.086 | 0.319 | 0.177 | 0.073 |
| gender | Female | 8 093 | 0.117 | 0.342 | 0.220 | 0.097 |
| gender | Male | 6 808 | 0.110 | 0.333 | 0.211 | 0.094 |
| age\_group | \[0-10) | 35 | 0.029 | 0.185 | 0.077 | 0.030 |
| age\_group | \[10-20) | 116 | 0.052 | 0.295 | 0.151 | 0.049 |
| age\_group | \[20-30) | 258 | 0.205 | 0.270 | 0.196 | 0.129 |
| age\_group | \[30-40) | 562 | 0.107 | 0.309 | 0.195 | 0.091 |
| age\_group | \[40-50) | 1 455 | 0.102 | 0.325 | 0.197 | 0.084 |
| age\_group | \[50-60) | 2 595 | 0.092 | 0.343 | 0.203 | 0.079 |
| age\_group | \[60-70) | 3 235 | 0.117 | 0.330 | 0.213 | 0.099 |
| age\_group | \[70-80) | 3 782 | 0.120 | 0.345 | 0.224 | 0.100 |
| age\_group | \[80-90) | 2 473 | 0.126 | 0.354 | 0.239 | 0.108 |
| age\_group | \[90-100) | 390 | 0.118 | 0.356 | 0.234 | 0.102 |

*Nota.* Brecha = probabilidad media predicha menos tasa observada antes de calibrar; después de calibrar la brecha global es 0.001 y las brechas por grupo están en results/tables/calibration\_before\_after.csv. overall: todos; race: raza; gender: sexo; age\_group: edad.

El Blueprint del ingeniero de IA ético del curso se aplica así:

- **Métricas de equidad en el peor subgrupo:** la FNR interseccional máxima es 0.518 (celda Caucasian | Male | [50-60)), frente a 0.366 global.
- **Calibración de certeza:** detector fuera de distribución con AUROC 0.727 antes de emitir la predicción.
- **Inmunización de datos:** procedencia y validación de los datos de reentrenamiento; exposición a valores atípicos.
- **Auditoría de memorización:** brecha entre entrenamiento y prueba de 0.053 (HGB) y 0.002 (RL); ataque de membresía en el azar (0.506).

## S4. Marco normativo

**Tabla S7.** *Marco normativo aplicado a GlucoReadmit*

| Norma | Disposición | Aplicación a GlucoReadmit |
| --- | :---: | :---: |
| Reglamento (UE) 2024/1689 | Art. 9, sistema de gestión de riesgos; art. 10, datos y gobernanza de datos | Registro de riesgos (Tabla S2) y auditoría de sesgos |
| Reglamento (UE) 2024/1689 | Art. 13, transparencia; art. 14, supervisión humana | Ficha de modelo; HITL con anulación |
| Reglamento (UE) 2024/1689 | Art. 16, obligaciones de los proveedores; art. 26, obligaciones de los responsables del despliegue | Reparto de Responsibility, Accountability y Liability |
| Reglamento (UE) 2024/1689 | Art. 27, evaluación de impacto en derechos fundamentales; arts. 72 y 73, vigilancia poscomercialización e incidentes graves | Condiciones del piloto (Tabla S17) |
| Reglamento (UE) 2024/1689 | Art. 86, derecho a explicación de decisiones individuales; Anexo III, apartado 5, letra a | Explicación local; alto riesgo solo si decide el acceso a prestaciones públicas |
| Reglamento (UE) 2026/1744 | Aplaza las obligaciones de alto riesgo (Anexo III a diciembre de 2027; Anexo I a agosto de 2028) y regula el tratamiento de categorías especiales para detectar sesgos | Calendario de cumplimiento; base para auditar con atributos sensibles |
| Reglamento (UE) 2016/679 (RGPD) | Art. 9.2.h, asistencia sanitaria; art. 22, decisiones automatizadas; art. 22.3, derecho a impugnar | Base legal; revisión humana significativa |
| Directrices del Grupo del Artículo 29 (WP251rev.01) | Intervención humana significativa, no aprobación automática | Diseño de la revisión |
| Constitución Política del Estado (Bolivia) | Art. 21, intimidad; art. 130, Acción de Protección de Privacidad | Vía de reclamo del paciente boliviano |
| Ley 045 (Bolivia) | Contra el racismo y toda forma de discriminación | Grupos protegidos locales en la validación |
| Ley 164 (Bolivia) | Protección de datos personales en telecomunicaciones y validez de documentos digitales | Protección parcial; no es una ley integral |
| Ley 1152 (Bolivia) | Sistema Único de Salud, universal y gratuito | Contexto de despliegue y equidad de acceso |
| ISO/IEC 42001 y NIST AI RMF | Sistema de gestión de IA; funciones Gobernar, Mapear, Medir y Gestionar | Gobernanza y auditoría periódica |

*Nota.* Títulos de artículos según el texto en español del Diario Oficial de la Unión Europea. En Bolivia no existe una ley integral de protección de datos personales. Elaboración propia.

Sobre la clasificación de riesgo: el Anexo III, apartado 5, letra a, del Reglamento (UE) 2024/1689 cubre los sistemas usados por autoridades públicas, o en su nombre, para evaluar el derecho a prestaciones y servicios públicos esenciales, incluidos los servicios de asistencia sanitaria. Un predictor de reingreso no figura literalmente; sería de alto riesgo por esa vía solo si condiciona el acceso a prestaciones públicas, y por el Anexo I si se certifica como software de un producto sanitario. Según la modificación de 2026 (Reglamento (UE) 2026/1744), las obligaciones del capítulo III se aplican desde el 02-12-2027 (Anexo III) y el 02-08-2028 (Anexo I). En Bolivia no existe una ley integral de protección de datos personales (DLA Piper, 2026); la protección se apoya en la Constitución (Constitución Política, 2009), cuya Acción de Protección de Privacidad analiza Bohórquez Cruz (2024), y en normas sectoriales como la Ley N.º 164 (2011).

Sobre el art. 22 del RGPD: si la revisión humana es real, competente y capaz de cambiar la decisión, la sugerencia no es una decisión «basada únicamente» en el tratamiento automatizado y el art. 22 no se activa (Article 29 Data Protection Working Party, 2018). Si el profesional solo firma la sugerencia, la decisión se vuelve automatizada y el paciente tiene derecho a intervención humana, a expresar su punto de vista y a impugnar (art. 22.3). El art. 86 del Reglamento de IA añade el derecho a una explicación clara del papel del sistema en la decisión.

## S5. Equidad ampliada

Las Tablas Tabla S8 a Tabla S11 muestran todas las métricas por grupo con sus intervalos. La brecha racial del artículo (ΔTPR 0.121) compara el grupo blanco con el hispano, que tiene pocos positivos y un intervalo amplio; asiáticos, otra y desconocida no alcanzan muestra suficiente. Las brechas «máximo menos mínimo» crecen con el número de grupos, por lo que la edad, con más tramos, tiende a mostrar brechas mayores. Las diferencias de selección (paridad demográfica) son 0.035 por raza, 0.067 por sexo y 0.212 por edad; las de PPV, 0.121, 0.003 y 0.280.

![Figura S1. Tasa de falsos negativos por raza, sexo y edad con intervalos bootstrap](results/figures/fnr_by_group.png)

**Figura S1.** Tasa de falsos negativos por grupo en el conjunto de prueba (puntos huecos: muestra insuficiente).

**Tabla S8.** *Equidad por raza en el conjunto de prueba (modelo auditado)*

| Grupo | n | Positivos | Fiable | Tasa base | Selección | TPR | FPR | FNR | FNR IC inf. | FNR IC sup. | PPV |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| AfricanAmerican | 2 900 | 304 | True | 0.105 | 0.423 | 0.632 | 0.399 | 0.368 | 0.312 | 0.426 | 0.156 |
| Asian | 98 | 8 | False | 0.082 | 0.286 | 0.875 | 0.233 | 0.125 | 0.000 | 0.429 | 0.250 |
| Caucasian | 11 016 | 1 279 | True | 0.116 | 0.415 | 0.629 | 0.387 | 0.371 | 0.347 | 0.398 | 0.176 |
| Hispanic | 360 | 60 | True | 0.167 | 0.450 | 0.750 | 0.390 | 0.250 | 0.145 | 0.373 | 0.278 |
| Other | 223 | 21 | False | 0.094 | 0.296 | 0.524 | 0.272 | 0.476 | 0.250 | 0.684 | 0.167 |
| Unknown | 304 | 26 | False | 0.086 | 0.296 | 0.692 | 0.259 | 0.308 | 0.130 | 0.483 | 0.200 |

*Nota.* reliable = grupo con al menos 100 encuentros y 30 positivos. Caucasian: blanca; AfricanAmerican: afroamericana; Hispanic: hispana; Asian: asiática; Other: otra; Unknown: desconocida. IC bootstrap del 95 % de la FNR.

**Tabla S9.** *Equidad por sexo en el conjunto de prueba (modelo auditado)*

| Grupo | n | Positivos | Tasa base | Selección | TPR | FPR | FNR | FNR IC inf. | FNR IC sup. | PPV |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Female | 8 093 | 947 | 0.117 | 0.443 | 0.668 | 0.413 | 0.332 | 0.302 | 0.361 | 0.176 |
| Male | 6 808 | 751 | 0.110 | 0.376 | 0.591 | 0.350 | 0.409 | 0.371 | 0.445 | 0.173 |

*Nota.* Female: mujeres; Male: hombres. IC bootstrap del 95 % de la FNR.

**Tabla S10.** *Equidad por tramo de edad en el conjunto de prueba (modelo auditado)*

| Tramo | n | Positivos | Fiable | Tasa base | Selección | TPR | FPR | FNR | FNR IC inf. | FNR IC sup. | PPV |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| \[0-10) | 35 | 1 | False | 0.029 | 0.029 | 0.000 | 0.029 | 1.000 | 1.000 | 1.000 | 0.000 |
| \[10-20) | 116 | 6 | False | 0.052 | 0.198 | 0.333 | 0.191 | 0.667 | 0.125 | 1.000 | 0.087 |
| \[20-30) | 258 | 53 | True | 0.205 | 0.426 | 0.849 | 0.317 | 0.151 | 0.064 | 0.259 | 0.409 |
| \[30-40) | 562 | 60 | True | 0.107 | 0.306 | 0.567 | 0.275 | 0.433 | 0.311 | 0.565 | 0.198 |
| \[40-50) | 1 455 | 149 | True | 0.102 | 0.334 | 0.638 | 0.299 | 0.362 | 0.286 | 0.442 | 0.195 |
| \[50-60) | 2 595 | 238 | True | 0.092 | 0.357 | 0.609 | 0.331 | 0.391 | 0.329 | 0.451 | 0.157 |
| \[60-70) | 3 235 | 380 | True | 0.117 | 0.385 | 0.603 | 0.356 | 0.397 | 0.348 | 0.448 | 0.184 |
| \[70-80) | 3 782 | 454 | True | 0.120 | 0.449 | 0.648 | 0.422 | 0.352 | 0.312 | 0.402 | 0.173 |
| \[80-90) | 2 473 | 311 | True | 0.126 | 0.518 | 0.666 | 0.497 | 0.334 | 0.282 | 0.386 | 0.161 |
| \[90-100) | 390 | 46 | True | 0.118 | 0.518 | 0.565 | 0.512 | 0.435 | 0.290 | 0.569 | 0.129 |

*Nota.* Tramos de edad del conjunto UCI. Fiable = grupo con muestra suficiente para entrar en las brechas. IC bootstrap del 95 % de la FNR.

**Tabla S11.** *Equidad interseccional (raza × sexo × edad) en el conjunto de prueba*

| Celda | n | Positivos | Fiable | Selección | TPR | FNR | FNR IC inf. | FNR IC sup. | PPV |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| AfricanAmerican \| Female \| \[30-40) | 126 | 14 | False | 0.357 | 0.714 | 0.286 | 0.059 | 0.556 | 0.222 |
| AfricanAmerican \| Female \| \[40-50) | 252 | 29 | False | 0.429 | 0.724 | 0.276 | 0.125 | 0.464 | 0.194 |
| AfricanAmerican \| Female \| \[50-60) | 424 | 37 | True | 0.422 | 0.676 | 0.324 | 0.176 | 0.471 | 0.140 |
| AfricanAmerican \| Female \| \[60-70) | 357 | 33 | True | 0.471 | 0.576 | 0.424 | 0.259 | 0.611 | 0.113 |
| AfricanAmerican \| Female \| \[70-80) | 316 | 33 | True | 0.478 | 0.636 | 0.364 | 0.214 | 0.524 | 0.139 |
| AfricanAmerican \| Female \| \[80-90) | 188 | 19 | False | 0.543 | 0.737 | 0.263 | 0.077 | 0.467 | 0.137 |
| AfricanAmerican \| Male \| \[40-50) | 191 | 26 | False | 0.309 | 0.615 | 0.385 | 0.192 | 0.565 | 0.271 |
| AfricanAmerican \| Male \| \[50-60) | 281 | 27 | False | 0.359 | 0.630 | 0.370 | 0.185 | 0.571 | 0.168 |
| AfricanAmerican \| Male \| \[60-70) | 249 | 34 | True | 0.398 | 0.618 | 0.382 | 0.226 | 0.543 | 0.212 |
| AfricanAmerican \| Male \| \[70-80) | 196 | 14 | False | 0.423 | 0.643 | 0.357 | 0.091 | 0.636 | 0.108 |
| Caucasian \| Female \| \[20-30) | 105 | 39 | True | 0.638 | 0.949 | 0.051 | 0.000 | 0.132 | 0.552 |
| Caucasian \| Female \| \[30-40) | 180 | 23 | False | 0.250 | 0.391 | 0.609 | 0.412 | 0.800 | 0.200 |
| Caucasian \| Female \| \[40-50) | 413 | 42 | True | 0.349 | 0.643 | 0.357 | 0.212 | 0.513 | 0.188 |
| Caucasian \| Female \| \[50-60) | 803 | 74 | True | 0.369 | 0.703 | 0.297 | 0.190 | 0.413 | 0.176 |
| Caucasian \| Female \| \[60-70) | 1 135 | 134 | True | 0.396 | 0.627 | 0.373 | 0.294 | 0.456 | 0.187 |
| Caucasian \| Female \| \[70-80) | 1 562 | 200 | True | 0.478 | 0.685 | 0.315 | 0.254 | 0.384 | 0.184 |
| Caucasian \| Female \| \[80-90) | 1 259 | 159 | True | 0.550 | 0.692 | 0.308 | 0.237 | 0.379 | 0.159 |
| Caucasian \| Female \| \[90-100) | 239 | 29 | False | 0.531 | 0.586 | 0.414 | 0.241 | 0.586 | 0.134 |
| Caucasian \| Male \| \[30-40) | 129 | 9 | False | 0.349 | 0.556 | 0.444 | 0.125 | 0.800 | 0.111 |
| Caucasian \| Male \| \[40-50) | 474 | 36 | True | 0.283 | 0.528 | 0.472 | 0.317 | 0.632 | 0.142 |
| Caucasian \| Male \| \[50-60) | 905 | 85 | True | 0.326 | 0.482 | 0.518 | 0.416 | 0.619 | 0.139 |
| Caucasian \| Male \| \[60-70) | 1 280 | 153 | True | 0.352 | 0.582 | 0.418 | 0.340 | 0.500 | 0.198 |
| Caucasian \| Male \| \[70-80) | 1 483 | 178 | True | 0.418 | 0.596 | 0.404 | 0.333 | 0.479 | 0.171 |
| Caucasian \| Male \| \[80-90) | 831 | 101 | True | 0.484 | 0.614 | 0.386 | 0.293 | 0.475 | 0.154 |

*Nota.* Solo celdas con al menos 100 encuentros. IC bootstrap del 95 % de la FNR.

El sesgo de etiqueta se replicó con los datos sintéticos públicos de Obermeyer et al. (2019) (deciles en results/tables/obermeyer_label_bias.csv): con el mismo tamaño de selección (1 464 pacientes), la proporción de pacientes negros es 0.171 al ordenar por costo y 0.250 al ordenar por necesidad. La fuga de raza se midió solo entre las categorías blanca y afroamericana (92 992 encuentros); los cinco proxies principales por V de Cramér son `medical_specialty`, `payer_code`, `admission_type_id`, `admission_source_id` y `number_diagnoses`.
![Figura S2. Variables de entrada más asociadas con la raza](results/figures/proxies_top10.png)

**Figura S2.** V de Cramér entre cada variable de entrada y la raza (blanca o afroamericana).

La Tabla S12 muestra todas las técnicas para raza, edad y sexo, con ΔFPR y tasa de selección. La reponderación eleva la selección y ΔFPR en raza; los umbrales por grupo y CorrelationRemover usan el atributo al decidir; el gradiente exponenciado (Agarwal et al., 2018), implementado con Fairlearn (Weerts et al., 2023), es negativo para raza y edad y positivo para sexo. Todos los intervalos se superponen con la línea base.

**Tabla S12.** *Mitigación completa con atributos agrupados (raza, edad y sexo)*

| Atributo | Técnica | Usa atributo | Exactitud balanceada | Sensibilidad | Selección | ΔTPR | ΔTPR IC inf. | ΔTPR IC sup. | ΔFPR |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| race | baseline | False | 0.625 | 0.634 | 0.413 | 0.076 | 0.017 | 0.175 | 0.094 |
| race | reweighing | False | 0.614 | 0.717 | 0.515 | 0.055 | 0.010 | 0.149 | 0.109 |
| race | correlation\_remover | True | 0.618 | 0.675 | 0.467 | 0.041 | 0.018 | 0.146 | 0.181 |
| race | expgrad\_equalized\_odds | False | 0.607 | 0.365 | 0.175 | 0.113 | 0.038 | 0.207 | 0.051 |
| race | threshold\_optimizer\_tpr | True | 0.622 | 0.643 | 0.426 | 0.093 | 0.028 | 0.176 | 0.127 |
| age | baseline | False | 0.625 | 0.634 | 0.413 | 0.064 | 0.021 | 0.156 | 0.191 |
| age | reweighing | False | 0.630 | 0.642 | 0.412 | 0.041 | 0.009 | 0.138 | 0.154 |
| age | correlation\_remover | True | 0.625 | 0.578 | 0.356 | 0.066 | 0.030 | 0.160 | 0.146 |
| age | expgrad\_equalized\_odds | False | 0.600 | 0.510 | 0.332 | 0.073 | 0.016 | 0.157 | 0.017 |
| age | threshold\_optimizer\_tpr | True | 0.622 | 0.641 | 0.424 | 0.021 | 0.008 | 0.115 | 0.181 |
| gender | baseline | False | 0.625 | 0.634 | 0.413 | 0.077 | 0.032 | 0.126 | 0.064 |
| gender | reweighing | False | 0.624 | 0.718 | 0.497 | 0.072 | 0.030 | 0.109 | 0.061 |
| gender | correlation\_remover | True | 0.620 | 0.688 | 0.474 | 0.061 | 0.017 | 0.100 | 0.051 |
| gender | expgrad\_equalized\_odds | False | 0.625 | 0.548 | 0.327 | 0.034 | 0.001 | 0.083 | 0.042 |
| gender | threshold\_optimizer\_tpr | True | 0.623 | 0.648 | 0.430 | 0.021 | 0.002 | 0.066 | 0.001 |

*Nota.* baseline: línea base; reweighing: reponderación; correlation\_remover: CorrelationRemover; expgrad\_equalized\_odds: gradiente exponenciado con equalized odds; threshold\_optimizer\_tpr: umbrales por grupo con paridad de TPR. Usa atributo = necesita el atributo sensible en el momento de decidir. IC bootstrap del 95 % de ΔTPR.

![Figura S3. Compromiso entre equidad y exactitud de las mitigaciones](results/figures/pareto_tradeoff.png)

**Figura S3.** Exactitud balanceada frente a ΔTPR para cada mitigación (raza y edad agrupadas).

## S6. Privacidad

**Tabla S13.** *k-anonimato por conjunto de cuasi-identificadores*

| Conjunto | Cuasi-identificadores | Pacientes | % únicos | % con k menor que cinco |
| --- | :---: | :---: | :---: | :---: |
| qi1 | age\_group+gender+race | 69 987 | 0.01 | 0.04 |
| qi2 | age\_group+gender+race+payer\_code+admission\_source\_id | 69 987 | 1.24 | 4.20 |
| qi3 | age\_group+gender+race+payer\_code+admission\_source\_id+medical\_specialty+discharge\_disposition\_id+time\_in\_hospital+diag\_1\_group | 69 987 | 56.81 | 82.99 |

*Nota.* Un registro por paciente (primer encuentro). Porcentajes sobre 69 987 pacientes.

**Tabla S14.** *Inferencia de membresía y brecha entre entrenamiento y prueba*

| Modelo | AUC del ataque | Brecha de AUROC |
| --- | :---: | :---: |
| logreg | 0.498 | 0.002 |
| hgb | 0.506 | 0.053 |

*Nota.* Ataque por umbral de pérdida con 5 000 miembros y 5 000 no miembros; un AUC cercano a la mitad equivale al azar. logreg: regresión logística; hgb: modelo auditado.

En el ejemplo de diabetes del curso, anonimizar conserva el valor estadístico pero impide volver a la persona; GlucoReadmit necesita lo contrario en producción (seguimiento, auditoría de decisiones individuales, derechos de acceso y rectificación), por lo que se seudonimiza y se anonimiza solo para publicar o investigar. La gobernanza del dato sigue el ciclo del curso: minimizar → cifrar → aislar → autorizar → validar → monitorear → eliminar, con retención limitada al periodo del piloto y registro de accesos. La base legal es la asistencia sanitaria (art. 9.2.h del RGPD) y no el consentimiento, porque retirar un dato de un modelo entrenado no siempre es posible. La privacidad diferencial y los límites de consulta son mitigaciones opcionales frente a la inversión del modelo.

## S7. Explicabilidad

**Tabla S15.** *Importancia global SHAP por variable original (modelo auditado)*

| Variable | Media del SHAP absoluto |
| --- | :---: |
| number\_inpatient | 0.264 |
| discharge\_disposition\_id | 0.198 |
| diag\_1\_group | 0.076 |
| number\_diagnoses | 0.071 |
| medical\_specialty | 0.052 |
| total\_visits | 0.050 |
| num\_medications | 0.045 |
| diabetesMed | 0.041 |
| payer\_code | 0.038 |
| metformin | 0.035 |
| num\_lab\_procedures | 0.034 |
| diag\_2\_group | 0.034 |
| time\_in\_hospital | 0.032 |
| number\_emergency | 0.029 |
| n\_med\_changes | 0.023 |
| A1Cresult | 0.021 |
| admission\_type\_id | 0.021 |
| insulin | 0.017 |
| diag\_3\_group | 0.015 |
| admission\_source\_id | 0.014 |
| num\_procedures | 0.014 |
| glimepiride | 0.009 |
| glyburide | 0.006 |
| number\_outpatient | 0.006 |
| glipizide | 0.005 |
| pioglitazone | 0.003 |
| rosiglitazone | 0.002 |
| max\_glu\_serum | 0.002 |
| acarbose | 0.001 |
| change | 0.001 |
| repaglinide | 0.001 |
| nateglinide | 0.001 |
| glyburide-metformin | 0.000 |
| chlorpropamide | 0.000 |
| acetohexamide | 0.000 |
| glimepiride-pioglitazone | 0.000 |
| glipizide-metformin | 0.000 |
| metformin-pioglitazone | 0.000 |
| metformin-rosiglitazone | 0.000 |
| miglitol | 0.000 |
| tolazamide | 0.000 |
| tolbutamide | 0.000 |
| troglitazone | 0.000 |

*Nota.* Media del valor SHAP absoluto en log-odds sobre 2 000 altas de prueba; las categorías se suman por variable original.

![Figura S4. Explicación local SHAP de un paciente de ejemplo](results/figures/shap_local_example.png)

**Figura S4.** Explicación local para el paciente de prueba número 12 432, con probabilidad sin calibrar 0.611: las barras muestran qué variables elevan o reducen su riesgo. Esta es la vista para el clínico; el paciente recibe una explicación contrafactual accionable y el auditor la importancia global con las pruebas de fidelidad.

**Tabla S16.** *Prueba contrafactual de fidelidad: fijar pagador u origen de la admisión*

| Variable fijada | Cambio medio absoluto de probabilidad | Decisiones que cambian |
| --- | :---: | :---: |
| Pagador (payer\_code) | 0.018 | 6.48 % |
| Origen de la admisión (admission\_source\_id) | — | 1.71 % |

*Nota.* Se fija un mismo valor para todos los pacientes de prueba (14 901 altas) y se compara con la predicción original; se muestra el valor más influyente de cada variable. Detalle por valor en results/tables/counterfactual\_payer\_admission.csv.

El pagador ocupa un lugar intermedio en la importancia global (Tabla S15), pero fijarlo cambia hasta el 6.48 % de las decisiones, más que el origen de la admisión (1.71 %): la explicación global es plausible pero subestima su influencia, por lo que se exige fidelidad y se retira el pagador. La estabilidad del orden SHAP entre submuestras es alta (Spearman 0.998) (Lundberg et al., 2020). La pirámide del curso se cubre así: explicabilidad (SHAP local), interpretabilidad (RL como caja de cristal), transparencia (ficha de modelo), auditabilidad (este material y el código) y trazabilidad (registro de cada sugerencia).

## S8. Condiciones de despliegue medibles

La Tabla S17 amplía la Tabla 6 del artículo con la misma codificación (C1 a C10) que usa la matriz de auditoría (Tabla 4 del artículo).

**Tabla S17.** *Condiciones medibles para un piloto de GlucoReadmit (ampliación de la Tabla 6 del artículo)*

| Condición | Métrica y umbral | Frecuencia | Responsable |
| --- | :---: | :---: | :---: |
| C1. Validación local prospectiva | AUROC local no menor que 0.672 (RL); si el HGB no supera a la RL en la validación local, se despliega la RL | Antes del piloto y cada semestre | Equipo de datos |
| C2. Equidad con atributos locales | ΔTPR no mayor que con reponderación en esta auditoría (edad 0.041; sexo 0.072; raza 0.055), con IC bootstrap, medida también por pueblo indígena originario campesino, área urbana o rural e idioma (Ley 045) | Trimestral | Comité de equidad |
| C3. Calibración por grupo | Brecha de calibración por grupo no mayor que 0.02 (Tabla S6); si se supera, recalibrar | Trimestral | Equipo de datos |
| C4. Capacidad y punto de operación | Seguimiento telefónico disponible para la fracción seleccionada (0.413) y revisión experta de la fracción 0.10 más dudosa | Mensual | Jefatura clínica |
| C5. Supervisión significativa | Toda anulación con motivo registrado; auditoría de la tasa de aceptación con casos de control; formación previa del personal | Mensual | Jefatura clínica |
| C6. Minimización y privacidad | Pagador retirado de las entradas; seudonimización en producción; acceso por roles; evaluación de impacto en protección de datos y en derechos fundamentales (art. 27 del Reglamento de IA) | Antes del piloto y cada año | Delegado de protección de datos y proveedor |
| C7. Robustez y seguridad | Detector fuera de distribución activo; validación de esquema; decisiones que cambian con ruido no mayores que 15.12 % | Cada versión | Equipo de datos y de seguridad |
| C8. Trazabilidad | Registro inmutable de quién, qué, cuándo y por qué; ficha de modelo publicada; vigilancia poscomercialización e incidentes graves (arts. 72 y 73) | Continua | Proveedor e institución |
| C9. Gobernanza y reclamación | Comité de ética con representación de pacientes; canal de reclamo del paciente; vía de la Acción de Protección de Privacidad | Continua | Institución |
| C10. Finalidad | Prohibición contractual del uso del puntaje por aseguradoras para primas o coberturas | Cada contrato | Dirección jurídica |

*Nota.* Los códigos C1 a C10 coinciden con la Tabla 6 y la Tabla 4 del artículo. Umbrales tomados de la auditoría (results/metrics.json) o de las constantes de diseño; si una condición no se cumple, el piloto se detiene hasta corregirla. Elaboración propia.

## S9. Trazabilidad de conceptos del curso

**Tabla S18.** *Trazabilidad de los conceptos del curso en el artículo y en este material*

| Concepto del curso | Dónde se aplica |
| --- | :---: |
| Provocación central; técnicamente correcto no equivale a éticamente aceptable | Artículo: Introducción |
| Paradigma sociotécnico; beneficencia y no maleficencia | Artículo: Descripción del sistema; Sesgos |
| Marco de decisión basado en riesgo; niveles del Reglamento de IA | Artículo: Descripción; Tabla S7 |
| Nueve actores; capas de origen, integración y aplicación | Artículo: Tabla 2; Tabla S1 |
| Taxonomía del sesgo; fairness through unawareness; A ∉ X pero P(A\|X) alta | Artículo: Sesgos; Tabla S8 a Tabla S11 |
| Paridad demográfica, equalized odds, paridad de valor predictivo; Teorema de Imposibilidad | Artículo: Tabla 1; Sesgos |
| Asimetría del error; Giustizia frente a Equità | Artículo: Sesgos |
| Minimización; anonimización frente a seudonimización; inferencia de membresía; regularización | Artículo: Privacidad, Tabla 3; Tabla S13 y Tabla S14 |
| SHAP; plausibilidad frente a fidelidad; prueba contrafactual; explicación legítima | Artículo: Explicabilidad; Tabla S15 y Tabla S16 |
| HITL, HOTL y HOOTL; matriz de calibración de autonomía; sesgo de automatización; pérdida de habilidades | Artículo: Supervisión, Tabla 3 |
| Ilusión de certeza; desplazamiento de distribución entre hospitales | Artículo: Seguridad; Tabla S4 y Tabla S5 |
| Lista de ocho puntos; arquitectura de siete pasos; amenazas por etapa | Tabla S3 |
| Responsibility, Accountability y Liability; falso negativo médico | Artículo: Responsabilidad; Tabla S7 |
| Pre, in y posprocesamiento; pérdida penalizada | Artículo: Mitigación, Tabla 5; Tabla S12 |
| Gobernanza como ingeniería del compromiso ético | Artículo: Tabla 4 y Tabla 6; Tabla S17 |

*Nota.* Elaboración propia.

## S10. Reproducibilidad

- Código, resultados y este material: https://github.com/AlfredoZC/glucoreadmit-ethical-audit
- Datos: conjunto público UCI Diabetes 130-US hospitals (Clore et al., 2014); los datos sintéticos de Obermeyer se descargan de su repositorio público (Obermeyer et al., 2019) y no se redistribuyen.
- Semilla aleatoria: 42; réplicas bootstrap: 1 000 (equidad) y 500 (mitigación).
- Versiones de Python y de las librerías (scikit-learn, Fairlearn, SHAP, pandas, NumPy): clave `versions` de `results/metrics.json` y `pyproject.toml`.
- Ejecución completa: `python scripts/run_all.py` (escribe `results/metrics.json`, tablas y figuras); artículo: `python paper/build_docx.py`; este material: `python paper/build_supplement.py`.

## Referencias

Agarwal, A., Beygelzimer, A., Dudík, M., Langford, J. y Wallach, H. (2018). A reductions approach to fair classification. *Proceedings of the 35th International Conference on Machine Learning*, *80*, 60–69. [https://proceedings.mlr.press/v80/agarwal18a.html](https://proceedings.mlr.press/v80/agarwal18a.html)

Article 29 Data Protection Working Party. (2018). *Guidelines on automated individual decision-making and profiling for the purposes of Regulation 2016/679 (WP251rev.01)*. [https://ec.europa.eu/newsroom/article29/items/612053](https://ec.europa.eu/newsroom/article29/items/612053)

Bohórquez Cruz, L. C. (2024). Aplicabilidad de la Acción de Protección de Privacidad en el actual contexto tecnológico. *Omnia. Derecho y sociedad*, *7*(1), 73–90. [https://revistas.ucasal.edu.ar/index.php/RO/article/view/564](https://revistas.ucasal.edu.ar/index.php/RO/article/view/564)

Clore, J., Cios, K., DeShazo, J. y Strack, B. (2014). *Diabetes 130-US hospitals for years 1999–2008* \[Conjunto de datos\]. UCI Machine Learning Repository. [https://doi.org/10.24432/C5230J](https://doi.org/10.24432/C5230J)

Constitución Política del Estado Plurinacional de Bolivia, Gaceta Oficial del Estado Plurinacional de Bolivia (2009). [https://www.bcb.gob.bo/webdocs/NUEVA_CONSTITUCION_POLITICA_DEL_ESTADO.pdf](https://www.bcb.gob.bo/webdocs/NUEVA_CONSTITUCION_POLITICA_DEL_ESTADO.pdf)

DLA Piper. (2026). *Data protection laws of the world: Bolivia*. DLA Piper Intelligence. Recuperado el 2 de diciembre de 2026, de [https://www.dlapiperdataprotection.com/?c=BO&t=law](https://www.dlapiperdataprotection.com/?c=BO&t=law)

Ley N.º 164, de 8 de agosto de 2011, General de Telecomunicaciones, Tecnologías de Información y Comunicación, Gaceta Oficial del Estado Plurinacional de Bolivia, Edición 287NEC (2011). [https://gacetaoficialdebolivia.gob.bo/normas/verGratis_gob/139394](https://gacetaoficialdebolivia.gob.bo/normas/verGratis_gob/139394)

Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N. y Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, *2*(1), 56–67. [https://doi.org/10.1038/s42256-019-0138-9](https://doi.org/10.1038/s42256-019-0138-9)

Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019). *Dissecting racial bias in an algorithm used to manage the health of populations: Public release synthetic data and code* \[Data set\]. GitLab. [https://gitlab.com/labsysmed/dissecting-bias](https://gitlab.com/labsysmed/dissecting-bias)

Weerts, H., Dudík, M., Edgar, R., Jalali, A., Lutz, R. y Madaio, M. (2023). Fairlearn: Assessing and improving fairness of AI systems. *Journal of Machine Learning Research*, *24*(257), 1–8. [https://jmlr.org/papers/v24/23-0389.html](https://jmlr.org/papers/v24/23-0389.html)
