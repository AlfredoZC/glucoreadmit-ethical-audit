# Material suplementario — Auditoría ética de inteligencia artificial: discriminación en reingresos de pacientes con diabetes

<!-- Generado por paper/build_supplement.py desde paper/supplement.md; no editar a mano. -->

Este material acompaña al artículo y contiene el detalle que no cabe en él. Todas las cifras se generan desde `results/metrics.json` y los CSV de `results/tables/` del repositorio https://github.com/AlfredoZC/glucoreadmit-ethical-audit, por lo que coinciden con el artículo. Las figuras están en `results/figures/`.

## S1. Stakeholders

El ecosistema de decisión distingue nueve actores en tres capas: origen (proveedor de datos, científico de datos, desarrollador), integración (proveedor del modelo, fabricante o integrador, empresa comercial, institución) y aplicación (profesional y paciente o usuario, con su familia). Fuera del ecosistema actúan el comité de ética, las aseguradoras y los reguladores. Son los mismos actores de la Tabla 2 del artículo; la Tabla S1 detalla intereses, beneficios, daños, poder y conflictos.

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
| Comité de ética asistencial | Externo | Proteger derechos | Legitimidad | Carga de revisión | Veto propuesto; hoy no existe | Rapidez frente a deliberación |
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

La Tabla S2 amplía la matriz de riesgos de la Tabla 3 del artículo con indicador, mitigación y responsable, y usa la misma escala. Probabilidad: baja si no hay mecanismo conocido, media si el mecanismo solo se vio en pruebas simuladas, o si requiere un ataque, un desvío de uso o un hecho futuro, y alta si se observa en los datos reales o si el uso propuesto lo presupone. Los diez riesgos cumplen la definición: son altos C1 y C8 porque el uso los presupone (trasladar el modelo a Bolivia; mostrar pocas variables al clínico) y C2, C3 y C4 porque se observan en los datos; son medios C7, visto solo con ruido y ediciones simuladas, y C5, C6, C9 y C10, que requieren un ataque, un desvío o un hecho futuro. Impacto: bajo si es ineficiencia, medio si el daño es reversible, alto si afecta la salud o los derechos de un grupo y muy alto si es grave y masivo. El nivel es el producto de ambos, con valores de B = 1, M = 2, A = 3 y MA = 4: crítico desde 8, alto de 5 a 7, medio de 3 a 4, bajo hasta 2. Los riesgos críticos son los mismos del artículo. Las probabilidades y los impactos son un juicio del autor, no una estimación estadística.

**Tabla S2.** *Registro de riesgos (probabilidad × impacto) con responsable e indicador*

| Riesgo | Probabilidad | Impacto | Nivel | Indicador y disparador | Mitigación | Responsable |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Transferencia a Bolivia sin validar (población, época, categorías) | Alta | Alta | Crítico | HGB sin ventaja sobre la RL o modelo elegido con AUROC local por debajo de 0.70 (en la auditoría, 0.679 y 0.672), o un grupo local con FNR sobre la global | Validación local prospectiva antes del piloto (C1, C2) | Equipo de datos y comité de ética |
| Discriminación indirecta (proxies de raza; FNR de hombres 0.409 frente a 0.366 global) | Alta | Alta | Crítico | Algún grupo fiable con IC 95 % por paciente de la FNR por encima de la global | Reponderación, retiro del pagador, monitoreo trimestral (C2, C3) | Comité de equidad |
| Supervisión humana inviable | Alta | Alta | Crítico | Marcados por encima de la capacidad (413 marcados con el umbral auditado y 105 con el corte fijado en validación frente a 100 llamadas supuestas por cada 1 000 altas) | Corte fijado antes sobre la probabilidad sin calibrar, que es la que ordena las altas en la auditoría (C4) | Jefatura clínica |
| Uso del puntaje por aseguradoras | Media | Muy alta | Crítico | Cualquier solicitud de acceso por pagadores | Prohibición contractual y control de acceso (C10) | Dirección jurídica |
| Sesgo de automatización y pérdida de habilidades | Media | Alta | Alto | Aceptación por encima del 95 % en un mes | Formación, casos de control, auditoría de anulaciones (C5) | Jefatura clínica |
| Reidentificación | Media | Alta | Alto | Pacientes únicos con cuasi-identificadores clínicos (56.81 % en la auditoría) | Seudonimización, generalización, control de acceso y evaluación de impacto (C6) | Delegado de protección de datos |
| Evasión o manipulación de entradas, ruido y deriva | Media | Alta | Alto | Desmarcados por una unidad por encima del 5 % (32.85 % en la auditoría) o decisiones que cambian con ruido σ = 0.5 por encima del 10 % (15.12 %) | Contraste con la historia clínica, validación de esquema, detector fuera de distribución (C7) | Equipo de seguridad |
| Descalibración en grupos pequeños | Alta | Media | Alto | Brecha calibrada por grupo mayor que 0.02 | Recalibración trimestral (C3) | Equipo de datos |
| Explicación incompleta (la importancia global no muestra cuántas decisiones cambian) | Alta | Media | Alto | Decisiones que cambian al fijar variables no clínicas (6.48 % con el pagador) | Pruebas de fidelidad en cada versión y ficha de modelo (C8) | Proveedor |
| Rendición de cuentas difusa | Media | Media | Medio | Sugerencias sin registro completo o reclamos sin respuesta | Registro de solo anexado, responsable designado y canal de reclamo (C8, C9) | Institución y proveedor |

*Nota.* Escala igual a la de la Tabla 3 del artículo (definida en S2). Las cifras de los indicadores provienen de results/metrics.json. Elaboración propia.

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
| Alteración del registro de auditoría | Borrar anulaciones o motivos | Registro de solo anexado y control de acceso por roles (propuesto) |

*Nota.* Los ocho puntos siguen la lista para ingenieros de IA del curso; las amenazas, la matriz por etapa del ciclo de vida. Elaboración propia.

La prueba de evasión (Tabla S21, en S11) toma 2 000 pacientes marcados y cambia una sola entrada editable por vez: el 32.85 % se desmarca al cambiar en una unidad alguno de los seis conteos, con dos unidades el 45.95 % y al sustituir el origen de la admisión o el destino al alta el 33.65 %; la variable más sensible es `number_inpatient` (hospitalizaciones previas). Muchos marcados están cerca del umbral, por lo que un error de registro o una edición interesada basta para cambiar la decisión. La robustez se midió además con ruido gaussiano (Tabla S4) y con entradas fuera de distribución (Tabla S5). Con el ruido más intenso el AUROC del modelo auditado baja a 0.666 y cambia el 15.12 % de las decisiones. Con el corte fijo de la capacidad supuesta (0.643; Tabla S28) cambia el 4.59 % (n = 684), pero ese total se diluye entre los muchos no marcados: salen 285 de los 1 490 marcados (19.13 %), una proporción mayor que con el umbral auditado, y entran 399, de modo que el corte marca más altas que la capacidad. Con ese corte, cambiar en una unidad alguno de los seis conteos desmarca al 45.10 % (n = 672) de los 1 490 marcados, también más que con el umbral auditado (muestra de 2 000). La condición C7 no se cumple en ninguno de los dos puntos. Ante entradas fuera de distribución la probabilidad calibrada media pasa de 0.113 a 0.159 y la proporción de probabilidades extremas (menores de 0.05 o mayores de 0.95) baja del 14.60 % al 4.95 %: no hay más certeza, sino un modelo que no avisa de que la entrada es anómala, el fracaso silencioso del curso. El detector señala el 21.80 % de los casos atípicos y el 4.90 % de los normales. La probabilidad sin calibrar pasa de 0.449 a 0.519, un desplazamiento hacia un medio que no debe leerse como certeza. La prueba es sintética (variables multiplicadas por 3.00) y no sustituye la validación en hospitales bolivianos; como mitigación adicional se propone la exposición a valores atípicos (Outlier Exposure) en el reentrenamiento.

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

**Tabla S5.** *Entradas fuera de distribución y fracaso silencioso*

| Conjunto | n | Probabilidad media sin calibrar | Probabilidad media calibrada | % marcados positivos | % detectados como anómalos | AUROC del detector |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| in\_distribution | 2 000 | 0.449 | 0.113 | 39.95 | 4.90 | 0.727 |
| ood\_x3 | 2 000 | 0.519 | 0.159 | 50.05 | 21.80 | 0.727 |

*Nota.* in\_distribution: muestra del conjunto de prueba; ood\_x3: la misma muestra con las variables numéricas multiplicadas por 3.00. Porcentajes sobre cada muestra.

La calibración isotónica reduce la brecha global de calibración de 0.338 a 0.001 y el Brier de 0.216 a 0.096, con un AUROC de 0.678; la Tabla S6 muestra la calibración por grupo antes y después de calibrar: la brecha calibrada supera 0.02 en valor absoluto solo en grupos pequeños (hispano, [20-30) y [10-20)), por lo que la condición C3 no se cumple hoy. Como la calibración isotónica produce mesetas, muchas altas comparten la misma probabilidad calibrada en el umbral (semiancho efectivo de la regla de capacidad: 0.00); por eso el desempate de la regla de capacidad usa la distancia de la probabilidad sin calibrar al umbral original. La banda fija de ±0.05 escala el 54.70 % de los casos, mientras la regla de capacidad escala el 10.00 % con un AUROC del resto de 0.689.

**Tabla S6.** *Calibración por grupo antes y después de la calibración isotónica*

| Atributo | Grupo | n | Tasa base | Brecha sin calibrar | Brecha calibrada | Brier sin calibrar | Brier calibrado |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 0.114 | 0.338 | 0.001 | 0.216 | 0.096 |
| race | AfricanAmerican | 2 900 | 0.105 | 0.352 | 0.014 | 0.222 | 0.090 |
| race | Asian | 98 | 0.082 | 0.331 | 0.017 | 0.173 | 0.067 |
| race | Caucasian | 11 016 | 0.116 | 0.337 | -0.002 | 0.216 | 0.097 |
| race | Hispanic | 360 | 0.167 | 0.293 | -0.041 | 0.211 | 0.123 |
| race | Other | 223 | 0.094 | 0.318 | 0.002 | 0.192 | 0.081 |
| race | Unknown | 304 | 0.086 | 0.319 | 0.007 | 0.177 | 0.073 |
| gender | Female | 8 093 | 0.117 | 0.342 | 0.001 | 0.220 | 0.097 |
| gender | Male | 6 808 | 0.110 | 0.333 | 0.000 | 0.211 | 0.094 |
| age\_group | \[0-10) | 35 | 0.029 | 0.185 | 0.007 | 0.077 | 0.030 |
| age\_group | \[10-20) | 116 | 0.052 | 0.295 | 0.027 | 0.151 | 0.049 |
| age\_group | \[20-30) | 258 | 0.205 | 0.270 | -0.052 | 0.196 | 0.129 |
| age\_group | \[30-40) | 562 | 0.107 | 0.309 | -0.002 | 0.195 | 0.091 |
| age\_group | \[40-50) | 1 455 | 0.102 | 0.325 | 0.007 | 0.197 | 0.084 |
| age\_group | \[50-60) | 2 595 | 0.092 | 0.343 | 0.016 | 0.203 | 0.079 |
| age\_group | \[60-70) | 3 235 | 0.117 | 0.330 | -0.005 | 0.213 | 0.099 |
| age\_group | \[70-80) | 3 782 | 0.120 | 0.345 | -0.002 | 0.224 | 0.100 |
| age\_group | \[80-90) | 2 473 | 0.126 | 0.354 | -0.003 | 0.239 | 0.108 |
| age\_group | \[90-100) | 390 | 0.118 | 0.356 | 0.001 | 0.234 | 0.102 |

*Nota.* Brecha = probabilidad media predicha menos tasa observada, antes y después de la calibración isotónica (global calibrada: 0.001). overall: todos; race: raza; gender: sexo; age\_group: edad.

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
| Reglamento (UE) 2024/1689 | Art. 16, obligaciones de los proveedores; art. 26, obligaciones de los responsables del despliegue | Reparto de Responsibility y Accountability como referencia; la Liability se rige por el derecho de daños |
| Reglamento (UE) 2024/1689 | Art. 27, evaluación de impacto en derechos fundamentales (solo organismos públicos o prestadores de servicios públicos); arts. 72 y 73, vigilancia poscomercialización e incidentes graves | Condiciones del piloto (Tabla S17) |
| Reglamento (UE) 2024/1689 | Art. 86, derecho a explicación de decisiones individuales; Anexo III, apartado 5, letra a | Solo si el sistema figura en el Anexo III; alto riesgo por el Anexo III solo si decide el acceso a prestaciones públicas |
| Reglamento (UE) 2026/1744 | Aplaza las obligaciones de alto riesgo (Anexo III a diciembre de 2027; Anexo I a agosto de 2028) e introduce el art. 4 bis del Reglamento (UE) 2024/1689, que permite de forma excepcional tratar categorías especiales para corregir sesgos con estricta necesidad, seudonimización, control de acceso, sin cesión a terceros y con eliminación posterior | Calendario de cumplimiento; base para auditar con atributos sensibles |
| Reglamento (UE) 2016/679 (RGPD) | Art. 6.1.e, interés público; art. 9.2.h, asistencia sanitaria; art. 22, decisiones automatizadas; art. 35, evaluación de impacto relativa a la protección de datos | Estándar de referencia en Bolivia, no norma vigente para un hospital público; revisión humana significativa |
| Directrices del Grupo del Artículo 29 (WP251rev.01) | Intervención humana significativa, no aprobación automática | Diseño de la revisión |
| Constitución Política del Estado (Bolivia) | Art. 21, intimidad; art. 113, reparación a las víctimas y acción de repetición; art. 130, Acción de Protección de Privacidad | Vías de reclamo y reparación del paciente boliviano |
| Ley 045 (Bolivia) | Contra el racismo y toda forma de discriminación | Grupos protegidos locales en la validación |
| Ley 3131 (Bolivia) | Art. 4, acto médico; art. 12, deber de informar los riesgos; arts. 15 y 16, auditoría médica; art. 18, conciliación y arbitraje | Deber de informar el uso de la herramienta; vía de conciliación; sin régimen propio de responsabilidad |
| Código Civil (Bolivia) | Art. 984, resarcimiento por hecho ilícito; art. 992, responsabilidad por dependientes | Reparación del daño por un falso negativo culposo; responde la institución |
| Ley 164 (Bolivia) | Protección de datos personales en telecomunicaciones y validez de documentos digitales | Protección parcial; no es una ley integral |
| Ley 1152 (Bolivia) | Sistema Único de Salud, universal y gratuito | Contexto de despliegue y equidad de acceso |
| ISO/IEC 42001 y NIST AI RMF | Sistema de gestión de IA; funciones Gobernar, Mapear, Medir y Gestionar | Gobernanza y auditoría periódica |

*Nota.* Títulos de artículos según el texto en español del Diario Oficial de la Unión Europea. En Bolivia no existe una ley integral de protección de datos personales. Elaboración propia.

Sobre la clasificación de riesgo: el Anexo III, apartado 5, letra a, del Reglamento (UE) 2024/1689 cubre los sistemas usados por autoridades públicas, o en su nombre, para evaluar el derecho a prestaciones y servicios públicos esenciales, incluidos los servicios de asistencia sanitaria. Un predictor de reingreso no figura literalmente; sería de alto riesgo por esa vía solo si condiciona el acceso a prestaciones públicas, y por el Anexo I si se certifica como software de un producto sanitario. Según la modificación de 2026 (Reglamento (UE) 2026/1744), las obligaciones del capítulo III se aplican desde el 02-12-2027 (Anexo III) y el 02-08-2028 (Anexo I). En Bolivia no existe una ley integral de protección de datos personales (DLA Piper, 2026; Fundación InternetBolivia.org, 2024); la protección se apoya en la Constitución (Constitución Política, 2009), cuya Acción de Protección de Privacidad analiza Bohórquez Cruz (2024), y en normas sectoriales como la Ley N.º 164 (2011). La responsabilidad por daños se rige por el art. 984 del Código Civil (1975) (resarcimiento del daño causado con dolo o culpa) y su art. 992 (responsabilidad de patronos y comitentes por sus dependientes); el art. 113 de la Constitución reconoce a las víctimas de vulneración de derechos la indemnización, reparación y resarcimiento, y obliga al Estado condenado a interponer la acción de repetición contra la autoridad o servidor público responsable; la Ley N.º 3131 (2005) regula el acto médico (art. 4), el deber de informar los riesgos (art. 12), la auditoría médica (arts. 15 y 16) y la conciliación y el arbitraje (art. 18), pero no contiene un régimen de responsabilidad propio. Regula a médicos: el respaldo legal de la confirmación por enfermería no se revisó y sería necesario antes del piloto.

Sobre el art. 22 del RGPD: si la revisión humana es real, competente y capaz de cambiar la decisión, la sugerencia no es una decisión «basada únicamente» en el tratamiento automatizado y el art. 22 no se activa (Article 29 Data Protection Working Party, 2018). Si el profesional solo firma la sugerencia, la decisión se vuelve automatizada y el paciente tiene derecho a intervención humana, a expresar su punto de vista y a impugnar (art. 22.3). El art. 86 del Reglamento de IA da derecho a una explicación clara del papel del sistema solo cuando la decisión se basa en un sistema de alto riesgo del Anexo III; si GlucoReadmit fuera de alto riesgo únicamente por el Anexo I, ese artículo no se aplicaría. La evaluación de impacto en derechos fundamentales del art. 27 obliga solo a responsables del despliegue que sean organismos públicos o entidades privadas que prestan servicios públicos, mientras que la evaluación de impacto relativa a la protección de datos del art. 35 del RGPD sí se exige por tratar datos de salud a gran escala.

## S5. Equidad ampliada

Las tablas siguientes (Tabla S8 a Tabla S11) muestran todas las métricas por grupo con sus intervalos. La brecha racial del artículo (ΔTPR 0.121) compara el grupo blanco con el hispano, que tiene pocos positivos y un intervalo amplio; asiáticos, otra y desconocida no alcanzan muestra suficiente. La brecha por edad (0.284) se debe al tramo [20-30), con pocos positivos y una FNR baja; [90-100) tiene la FNR más alta, pero su intervalo incluye la global, y [70-80) y [80-90) quedan por debajo de ella. El único grupo fiable por raza, sexo o edad cuyo intervalo de FNR excluye por encima la FNR global (0.366) es el de los hombres (0.409); los de las mujeres y [20-30) la excluyen por debajo. Estos intervalos remuestrean encuentros; con remuestreo de pacientes (Tabla S24, en S11) el de [20-30) se ensancha e incluye la global, y el de los hombres la sigue excluyendo. Las brechas «máximo menos mínimo» crecen con el número de grupos, por lo que la edad, con más tramos, tiende a mostrar brechas mayores. Las diferencias de selección (paridad demográfica) son 0.035 por raza, 0.067 por sexo y 0.212 por edad; las de PPV, 0.121, 0.003 y 0.280.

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

El sesgo por usar el gasto como etiqueta, descrito por Obermeyer et al. (2019a) y clasificado en el curso como sesgo de medición, se ilustró con sus datos sintéticos públicos (Obermeyer et al., 2019b) (deciles en results/tables/obermeyer_label_bias.csv): con el mismo tamaño de selección (1 464 pacientes), la proporción de pacientes negros es 0.171 al ordenar por costo y 0.250 al ordenar por necesidad. El Teorema de Imposibilidad tiene excepciones: salvo predicción perfecta o tasas base iguales, ningún puntaje cumple a la vez calibración por grupo y balance de las clases positiva y negativa (Kleinberg et al., 2017), y con prevalencias distintas un clasificador con igual PPV no puede igualar FPR y FNR (Chouldechova, 2017). La fuga de raza se midió solo entre las categorías blanca y afroamericana (92 992 encuentros); los cinco proxies principales por V de Cramér son `medical_specialty`, `payer_code`, `admission_type_id`, `admission_source_id` y `number_diagnoses`.
![Figura S2. Variables de entrada más asociadas con la raza](results/figures/proxies_top10.png)

**Figura S2.** V de Cramér entre cada variable de entrada y la raza (blanca o afroamericana).

La Tabla S12 muestra todas las técnicas para raza, edad y sexo, con ΔFPR y tasa de selección: preprocesamiento (reponderación y CorrelationRemover), durante el entrenamiento (gradiente exponenciado) y posprocesamiento (umbrales por grupo). Todas se evaluaron con el umbral de Youden o su propia regla, no con la capacidad supuesta. Para tener muestra suficiente, la mitigación agrupa la raza en blanca, afroamericana y otra (que reúne hispana, asiática, otra y desconocida) y la edad en menores de 40, de 40 a 69 y de 70 o más años; por eso su línea base (ΔTPR racial 0.076) difiere de la brecha entre todos los grupos fiables de la Tabla 1 del artículo (0.121). La reponderación usa el atributo en el entrenamiento y eleva la selección por encima de la mitad de las altas en raza y cerca de la mitad en sexo, lejos de la capacidad de enfermería; los umbrales por grupo logran la menor brecha en edad y sexo y CorrelationRemover en raza, pero ambos usan el atributo al decidir; en raza la ΔFPR sube con la reponderación (diferencia no demostrada en el contraste pareado) y con los umbrales y casi se duplica con CorrelationRemover, y los umbrales suben la ΔTPR de 0.076 a 0.093 y el gradiente exponenciado, a 0.113, con una sensibilidad de 0.365; el gradiente exponenciado (Agarwal et al., 2018), implementado con Fairlearn (Weerts et al., 2023), reduce la brecha por sexo pero baja la sensibilidad.

La Tabla S27 (en S11) contiene el contraste pareado: se remuestrearon pacientes (10 476; 1 000 réplicas) sobre las mismas predicciones y se calculó la brecha de cada técnica menos la de la línea base. Son 24 comparaciones sin corrección por multiplicidad. En la ΔTPR, los doce intervalos incluyen el cero: no se demuestra una reducción, lo que no prueba ausencia de efecto. En la ΔFPR, 10 de doce excluyen el cero: ocho la reducen (gradiente exponenciado en los tres atributos, CorrelationRemover y umbrales en edad y sexo, y reponderación en edad) y dos la aumentan (en raza, CorrelationRemover, 0.087, y umbrales, 0.033); la reponderación en raza y en sexo no se distingue de cero. Límites: los modelos ajustados y los sorteos quedan fijos, y la brecha es un máximo menos un mínimo, cuyo bootstrap es sesgado (compárese la media bootstrap con la diferencia observada).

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

En el ejemplo de diabetes del curso, anonimizar conserva el valor estadístico pero impide volver a la persona; GlucoReadmit necesita lo contrario en producción (seguimiento, auditoría de decisiones individuales, derechos de acceso y rectificación), por lo que se seudonimiza y se anonimiza solo para publicar o investigar. La gobernanza del dato sigue el ciclo del curso: minimizar → cifrar → aislar → autorizar → validar → monitorear → eliminar, con retención limitada al periodo del piloto y registro de accesos. Como propuesta (C9), el paciente recibiría un aviso del uso del sistema y podría no recibir el seguimiento sin perder la atención habitual, como pide la UNESCO (2021) (párr. 123). Con el RGPD como estándar de referencia, la base sería el interés público (art. 6.1.e) junto con la asistencia sanitaria (art. 9.2.h), que no ampara por sí sola el entrenamiento, y no el consentimiento, porque retirar un dato de un modelo entrenado no siempre es posible. Los registros se conservan al menos seis meses (art. 26.6 del Reglamento de IA) y se eliminan al cerrar la auditoría del piloto. La privacidad diferencial y los límites de consulta son mitigaciones frente a la inversión del modelo que esta auditoría no probó; el ataque de membresía por umbral de pérdida es el único que se probó, de modo que su resultado en el azar no descarta que otro ataque logre más.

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

**Figura S4.** Explicación local para el paciente de prueba número 12 432, con probabilidad sin calibrar 0.611 y calibrada 0.178 (la que ve el clínico); la Figura 2 del artículo muestra las seis variables principales con sus códigos traducidos. Lo marca el umbral auditado, pero su puntaje sin calibrar no alcanza el corte de la capacidad supuesta (0.643), de modo que con ella no recibiría llamada. Como sus factores principales (destino al alta, que es el traslado a otro centro de internación, y hospitalizaciones previas) no son accionables, si quedara marcado recibiría el motivo principal en lenguaje llano y un seguimiento coordinado con ese centro, no un contrafactual sobre esas variables.

**Tabla S16.** *Prueba contrafactual de fidelidad: fijar pagador u origen de la admisión*

| Variable fijada | Valor | Cambio medio absoluto | Cambio máximo absoluto | % de decisiones que cambian |
| --- | :---: | :---: | :---: | :---: |
| payer\_code | MC | 0.014 | 0.190 | 4.52 |
| payer\_code | MD | 0.018 | 0.216 | 6.48 |
| payer\_code | SP | 0.017 | 0.229 | 5.60 |
| payer\_code | Missing | 0.016 | 0.224 | 4.66 |
| admission\_source\_id | 1 | 0.006 | 0.200 | 1.71 |
| admission\_source\_id | 7 | 0.004 | 0.179 | 1.18 |

*Nota.* Se fija el mismo valor para las 14 901 altas de prueba y se compara con la predicción original. payer\_code: pagador; admission\_source\_id: origen de la admisión; Missing: sin dato. Cambio medio absoluto de la probabilidad y porcentaje de decisiones que cambian.

El pagador es noveno de 43 variables en la importancia global (Tabla S15), pero fijarlo cambia hasta el 6.48 % de las decisiones, más que el origen de la admisión (1.71 %): el orden de importancia de ambas variables coincide con el de la prueba, pero la importancia global no muestra cuántas decisiones cambian; por eso se exige una prueba de fidelidad en cada versión y se propone retirar el pagador. La ablación (Tabla S19, en S11) muestra que el modelo sin pagador conserva un AUROC de 0.675 y reduce la fuga de raza a 0.717, aunque marca más altas (selección 0.458). La estabilidad del orden SHAP entre submuestras es alta (Spearman 0.998) (Lundberg et al., 2020). La pirámide del curso se cubre así: explicabilidad (SHAP local), interpretabilidad (RL como caja de cristal), transparencia (ficha de modelo), auditabilidad (este material y el código) y trazabilidad (registro de cada sugerencia).

## S8. Condiciones de despliegue medibles

La Tabla S17 amplía la Tabla 3 del artículo, que reúne la matriz de riesgos y las condiciones C1 a C10, con el detalle de cada umbral, su fundamento y su cumplimiento actual. Los umbrales numéricos son criterio del autor, sin fuente empírica, y deben fijarse con el hospital; su lógica es la igualdad de oportunidades (C2), la suficiencia de la calibración (C3), el corte de 0.70 sobre el que Huang et al. (2021) resumen los estudios de reingreso (C1; en los datos auditados no lo alcanzan ni el HGB, 0.679, ni la RL, 0.672), la capacidad medida (C4), la detección del sesgo de automatización (C5) y el error de registro tolerable (C7). El piloto tiene dos fases: la silenciosa (E1) exige C6, C8, C9 y C10 y mide C1, C2 y C3 sin mostrar sugerencias, junto con un indicador social propuesto: la proporción de marcados sin medio de contacto, por área rural e idioma; la asistida (E2) exige además C1, C2, C3, C4 (marcados frente a llamadas) y C7, y mide en el uso (P) C5 y la parte de C4 que necesita llamadas reales, su plazo. Si falla una condición de la fase silenciosa (C6, C8, C9 o C10), el piloto se detiene por completo; si falla otra, vuelve a la fase silenciosa. Como propuesta, la jefatura clínica lo detendría y el comité de ética podría vetarlo; ante un incidente se volvería al alta habitual, se conservaría el registro, se avisaría al paciente y al proveedor, y se corregiría la causa antes de reanudar.

**Tabla S17.** *Condiciones medibles para un piloto de GlucoReadmit (ampliación de la Tabla 3 del artículo)*

| Condición | Riesgo controlado (P / I, nivel) | Métrica y umbral | Fundamento del umbral | Responsable y frecuencia | Hoy |
| --- | :---: | :---: | :---: | :---: | :---: |
| C1. Validación local prospectiva (E2) | Transferencia sin validar (A / A, crítico) | HGB solo si su AUROC local supera al de la RL (IC 95 % de la diferencia sobre cero); si no, RL. En ambos casos, AUROC local de al menos 0.70 | Interpretabilidad: la caja negra solo se justifica si gana | Equipo de datos; antes del piloto y cada semestre | Por verificar (sin datos bolivianos); en los datos auditados ninguno llega al mínimo (HGB, 0.679; RL, 0.672) |
| C2. Equidad con atributos locales (E2) | Discriminación indirecta (A / A, crítico) | Ningún grupo fiable, también por pueblo indígena originario campesino, área rural e idioma (Ley 045), con IC 95 % por paciente de la FNR por encima de la FNR global; en la fase silenciosa se propone además un contraste de cada grupo frente al resto con corrección de Holm | Igualdad de oportunidades: ningún grupo con menos detección que el promedio | Comité de equidad; trimestral | No se cumple: hombres, FNR 0.409, IC por paciente sobre la global (Tabla S24); con la capacidad supuesta, \[80-90), FNR 0.823 (Tabla S25) |
| C3. Calibración por grupo (E2) | Descalibración (A / M, alto) | Brecha calibrada por grupo de hasta 0.02 en valor absoluto (Tabla S6) | Suficiencia: menos de la quinta parte de la tasa base (0.114) | Equipo de datos; trimestral | No se cumple en grupos pequeños |
| C4. Capacidad y punto de operación (E2 y P) | Supervisión inviable (A / A, crítico) | E2: marcados por mes no mayores que las llamadas que el hospital mida. P: al menos el 90 % de las llamadas sugeridas hechas en plazo, y medir con un grupo de comparación si la llamada reduce reingresos (propuesta); solo con llamadas reales | Capacidad real del servicio | Jefatura clínica; mensual | No se cumple en ninguno de los dos puntos: 413 marcados con el umbral auditado y 105 con el corte fijado en validación frente a 100 llamadas supuestas por cada 1 000 altas |
| C5. Supervisión significativa (P) | Sesgo de automatización (M / A, alto) | Toda anulación con motivo; auditoría con casos de control si la aceptación supera el 95 % en un mes; formación previa | Una aceptación casi total indica aprobación automática | Jefatura clínica; mensual | Por verificar en el piloto |
| C6. Minimización y privacidad (E1) | Reidentificación (M / A, alto) | Pagador retirado; seudonimización; k de al menos cinco en lo que se publique (propuesta); acceso por roles; evaluación de impacto (art. 35 del RGPD y, si aplica, art. 27 del Reglamento de IA); registros por al menos seis meses | Minimización, k-anonimato (Tabla S13) y art. 26.6 del Reglamento de IA | Delegado de protección de datos; antes del piloto y cada año | Parcial: ablación sin pagador hecha |
| C7. Robustez y seguridad (E2) | Evasión y deriva (M / A, alto) | Decisiones que cambian con ruido σ = 0.5 como máximo el 10 %; marcados que se desmarcan al cambiar algún conteo en una unidad como máximo el 5 %; detector fuera de distribución y validación de esquema | Error de registro tolerable | Equipo de seguridad; cada versión | No se cumple: ruido, 15.12 % y evasión, 32.85 % con el umbral auditado; 4.59 % y 45.10 % con la capacidad supuesta, donde el ruido saca al 19.13 % de los marcados (Tabla S28) |
| C8. Trazabilidad (E1) | Explicación incompleta (A / M, alto) | Registro de solo anexado de quién, qué, cuándo, por qué y resultado; ficha de modelo con prueba de fidelidad | Rendición de cuentas y fidelidad | Proveedor e institución; continua | Parcial: la demo registra cada decisión |
| C9. Gobernanza y reclamación (E1) | Rendición difusa (M / M, medio) | Comité de ética con pacientes y veto; aviso al paciente y opción de no recibir el seguimiento (propuesta); respaldo legal de la confirmación por enfermería; canal de reclamo con respuesta registrada; conciliación (Ley 3131); registro de incidentes graves (art. 73 del Reglamento de IA, como referencia) | Participación y reparación | Institución; continua | Pendiente |
| C10. Finalidad (E1) | Uso por aseguradoras (M / MA, crítico) | Prohibición contractual del uso del puntaje para primas o coberturas | Desvío de finalidad de alto impacto | Dirección jurídica; cada contrato | Pendiente |

*Nota.* Los códigos C1 a C10, la escala de riesgo y el estado actual coinciden con la Tabla 3 del artículo. E1: entrada a la fase silenciosa; E2: entrada a la asistida; P: permanencia. Los umbrales son criterio del autor, a fijar con el hospital. Si falla C6, C8, C9 o C10, el piloto se detiene por completo; si falla otra, vuelve a la fase silenciosa. Elaboración propia.

## S9. Trazabilidad de conceptos del curso

**Tabla S18.** *Trazabilidad de los conceptos del curso en el artículo y en este material*

| Concepto del curso | Dónde se aplica |
| --- | :---: |
| Provocación central; técnicamente correcto no equivale a éticamente aceptable | Artículo: Introducción |
| Paradigma sociotécnico; beneficencia y no maleficencia | Artículo: Descripción del sistema; Supervisión |
| Enfoque basado en el riesgo del Reglamento de IA | Artículo: Descripción (alto riesgo); Tabla S7 |
| Nueve actores; capas de origen, integración y aplicación | Artículo: Tabla 2; Tabla S1 |
| Taxonomía del sesgo; fairness through unawareness; A ∉ X pero P(A\|X) alta; discriminación directa e indirecta | Artículo: Sesgos; Tabla S8 a Tabla S11 |
| Equalized odds; Teorema de Imposibilidad; injusticia compuesta | Artículo: Tabla 1, Figura 1; Sesgos |
| Paridad demográfica y paridad de valor predictivo por grupo | S5: selección y PPV en Tabla S8 a Tabla S11 |
| Asimetría del error (costo del falso negativo y del falso positivo); Giustizia frente a Equità | Artículo: Sesgos |
| Minimización; anonimización frente a seudonimización; inferencia de membresía; regularización | Artículo: Privacidad; Tabla S13 y Tabla S14 |
| SHAP; plausibilidad frente a fidelidad; prueba contrafactual; paradoja de la explicación | Artículo: Explicabilidad, Figura 2; Tabla S15 y Tabla S16 |
| HITL, HOTL y HOOTL; IA propone no equivale a IA autorizada; sesgo de automatización; pérdida de habilidades | Artículo: Supervisión; Tabla 3 (C4, C5) |
| Fracaso silencioso; modelo de amenazas; evasión | Artículo: Seguridad; Tabla S3, Tabla S4, Tabla S5 y Tabla S21 |
| Lista de ocho puntos; arquitectura de siete pasos; amenazas por etapa | Tabla S3 |
| Responsibility, Accountability y Liability; falso negativo médico; NIST AI RMF (Gobernar, Mapear, Medir, Gestionar) | Artículo: Responsabilidad; Tabla S7 |
| Impacto laboral (hipótesis por comprobar); redlining digital | Artículo: Impacto social; Tabla S20 |
| Pérdida penalizada; mitigación del sesgo | Artículo: Metodología; Mitigación, Tabla 4; Tabla S12, Tabla S19 y Tabla S27 |
| Preprocesamiento, durante el entrenamiento y posprocesamiento | S5 y Tabla S12 |
| Gobernanza como ingeniería del compromiso ético | S8 y Tabla S17 |

*Nota.* Elaboración propia.

## S10. Reproducibilidad

- Código, resultados y este material: https://github.com/AlfredoZC/glucoreadmit-ethical-audit
- Datos: conjunto público UCI Diabetes 130-US hospitals (Clore et al., 2014); los datos sintéticos de Obermeyer se descargan de su repositorio público (Obermeyer et al., 2019b) y no se redistribuyen.
- Semilla aleatoria: 42; réplicas bootstrap: 1 000 (equidad) y 500 (mitigación).
- Versiones de Python y de las librerías (scikit-learn, Fairlearn, SHAP, pandas, NumPy): clave `versions` de `results/metrics.json` y `pyproject.toml`.
- Ejecución completa: `python scripts/run_all.py` (escribe `results/metrics.json`, tablas y figuras); artículo: `python paper/build_docx.py`; este material: `python paper/build_supplement.py`.

## S11. Ablación del pagador, impacto, prueba de evasión y punto de operación por capacidad

La Tabla S19 compara el modelo auditado con el mismo HGB reentrenado sin el pagador y sin los cinco proxies principales, cada uno con su umbral de Youden. La Tabla S20 expresa el resultado del umbral de Youden por cada 1 000 altas de cada grupo: las pérdidas de reingresos son parecidas entre tramos de edad, pero el tramo de mayor edad recibe más llamadas y más falsos positivos. La Tabla S21 detalla la prueba de evasión por variable editable.

**Tabla S19.** *Ablación: modelo auditado frente al HGB reentrenado sin pagador o sin los cinco proxies principales*

| Modelo | AUROC | Exactitud balanceada | TPR | Selección | ΔTPR raza | ΔTPR sexo | ΔTPR edad | Fuga de raza |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| baseline | 0.679 | 0.625 | 0.634 | 0.413 | 0.121 | 0.077 | 0.284 | 0.743 |
| sin\_pagador | 0.675 | 0.620 | 0.671 | 0.458 | 0.109 | 0.053 | 0.280 | 0.717 |
| sin\_top5\_proxies | 0.674 | 0.619 | 0.602 | 0.390 | 0.068 | 0.062 | 0.316 | 0.665 |

*Nota.* baseline: modelo auditado; sin\_pagador: sin payer\_code; sin\_top5\_proxies: sin especialidad, pagador, tipo y origen de la admisión y número de diagnósticos. ΔTPR entre grupos fiables (raza, sexo, edad); fuga: AUROC al predecir la raza blanca frente a la afroamericana. 14 901 altas de prueba.

**Tabla S20.** *Impacto del umbral de Youden por cada 1 000 altas de cada grupo*

| Ámbito | Grupo | n | Positivos | Reingresos | Detectados | Perdidos | Marcados | Falsos positivos | Llamadas por detectado |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 1 698 | 113.95 | 72.28 | 41.68 | 412.59 | 340.31 | 5.71 |
| age\_band | \<40 | 971 | 120 | 123.58 | 83.42 | 40.16 | 315.14 | 231.72 | 3.78 |
| age\_band | 40-69 | 7 285 | 767 | 105.28 | 64.38 | 40.91 | 364.86 | 300.48 | 5.67 |
| age\_band | \>=70 | 6 645 | 811 | 122.05 | 79.31 | 42.74 | 479.16 | 399.85 | 6.04 |
| race | AfricanAmerican | 2 900 | 304 | 104.83 | 66.21 | 38.62 | 423.45 | 357.24 | 6.40 |
| race | Caucasian | 11 016 | 1 279 | 116.10 | 72.98 | 43.12 | 415.21 | 342.23 | 5.69 |
| race | Hispanic | 360 | 60 | 166.67 | 125.00 | 41.67 | 450.00 | 325.00 | 3.60 |

*Nota.* overall: todas las altas de prueba; age\_band: tramo de edad; race: raza con muestra suficiente (AfricanAmerican: afroamericana; Caucasian: blanca; Hispanic: hispana). n: altas del grupo; positivos: reingresos observados. Las columnas de impacto se expresan por cada 1 000 altas del propio grupo; llamadas por detectado = marcados / detectados.

**Tabla S21.** *Prueba de evasión: porcentaje de pacientes marcados que dejan de estarlo con una sola edición*

| Variable | Tipo | % con una unidad | % con dos unidades | % al sustituir |
| --- | :---: | :---: | :---: | :---: |
| number\_outpatient | numeric | 3.80 | 6.00 |  |
| number\_emergency | numeric | 3.85 | 5.40 |  |
| number\_inpatient | numeric | 25.50 | 34.75 |  |
| num\_medications | numeric | 2.15 | 3.95 |  |
| num\_lab\_procedures | numeric | 0.70 | 1.25 |  |
| time\_in\_hospital | numeric | 4.40 | 9.10 |  |
| admission\_source\_id | categorical |  |  | 2.90 |
| discharge\_disposition\_id | categorical |  |  | 32.00 |

*Nota.* 2 000 pacientes marcados del conjunto de prueba. Cada fila es una variable; el 32.85 % del artículo cuenta a los desmarcados por alguno de los seis conteos en una unidad. numeric: conteo editado en una o dos unidades (sin bajar de cero); categorical: sustitución por el valor más frecuente. number\_inpatient: hospitalizaciones previas; number\_emergency: urgencias; number\_outpatient: consultas ambulatorias; num\_medications: medicamentos; num\_lab\_procedures: pruebas de laboratorio; time\_in\_hospital: días de estancia; admission\_source\_id: origen de la admisión; discharge\_disposition\_id: destino al alta.

La Tabla S22 muestra el punto de operación que marca a las altas de mayor puntaje hasta una capacidad del 5 al 40 % (supuesta, sin datos de un hospital) y la Tabla S23, la FNR por grupo con la capacidad supuesta del artículo, con intervalos por encuentro. Con esa capacidad los intervalos de hombres y mujeres incluyen la FNR global y el del tramo [80-90) la excluye por encima. La Tabla S25 repite esa FNR con remuestreo de pacientes: [80-90), con 0.823 [0.779–0.868], es el único grupo fiable cuyo intervalo queda por encima de la global (0.754), de modo que el objetivo de equidad no se cumple, y la diferencia entre hombres y mujeres es 0.030, con un intervalo de -0.037 a 0.090 que incluye el cero. Las marcas quedan fijas en cada réplica, por lo que estos intervalos no incluyen la incertidumbre del corte. La Tabla S24 repite la FNR del umbral de Youden con remuestreo de pacientes: el intervalo de los hombres excluye la FNR global (0.366), la diferencia entre hombres y mujeres, con remuestreo conjunto de pacientes, es 0.077 [0.020–0.128] y el de [20-30) se ensancha hasta incluir la global, a diferencia del intervalo por encuentro de S5.

Marcar la fracción de mayor puntaje de la prueba exige conocer todas las altas, y en el hospital el corte debe fijarse antes. El puntaje que ordena es la probabilidad sin calibrar. Con el corte que marca la fracción 0.10 en validación (0.639; en la prueba, 0.643), la prueba marca una fracción 0.105: por cada 1 000 altas, 105 marcados, 29 reingresos detectados, 85 perdidos y 76 falsos positivos. La Tabla S26 da el impacto por grupo con la capacidad supuesta: a diferencia de Youden (Tabla S20), las pérdidas crecen con la edad y los falsos positivos disminuyen; por raza, los afroamericanos tienen menos pérdidas y más falsos positivos que los blancos.

**Tabla S22.** *Punto de operación por capacidad supuesta, de mayor a menor puntaje*

| Capacidad (fracción) | Detectados | Perdidos | Falsos positivos | Llamadas por detectado | Sensibilidad | PPV | FNR hombres | FNR mujeres |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 0.05 | 17.38 | 96.57 | 32.62 | 2.88 | 0.153 | 0.348 | 0.858 | 0.839 |
| 0.10 | 27.98 | 85.97 | 72.01 | 3.57 | 0.246 | 0.280 | 0.771 | 0.741 |
| 0.20 | 44.83 | 69.12 | 155.16 | 4.46 | 0.393 | 0.224 | 0.634 | 0.585 |
| 0.30 | 60.40 | 53.55 | 239.58 | 4.97 | 0.530 | 0.201 | 0.505 | 0.442 |
| 0.40 | 70.87 | 43.08 | 329.11 | 5.64 | 0.622 | 0.177 | 0.419 | 0.345 |

*Nota.* capacity\_pct: fracción de altas marcadas; supuesto del proyecto, sin datos de un hospital. Por cada 1 000 altas; 113.95 reingresos observados. 14 901 altas de prueba.

**Tabla S23.** *FNR por grupo fiable con la capacidad supuesta del artículo*

| Ámbito | Grupo | n | Positivos | Selección | FNR | FNR IC inf. | FNR IC sup. | PPV |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 1 698 | 0.100 | 0.754 | 0.734 | 0.773 | 0.280 |
| race | AfricanAmerican | 2 900 | 304 | 0.124 | 0.727 | 0.677 | 0.779 | 0.231 |
| race | Caucasian | 11 016 | 1 279 | 0.094 | 0.765 | 0.743 | 0.789 | 0.288 |
| race | Hispanic | 360 | 60 | 0.158 | 0.583 | 0.459 | 0.700 | 0.439 |
| gender | Female | 8 093 | 947 | 0.106 | 0.741 | 0.712 | 0.767 | 0.286 |
| gender | Male | 6 808 | 751 | 0.093 | 0.771 | 0.742 | 0.798 | 0.271 |
| age\_group | \[20-30) | 258 | 53 | 0.233 | 0.415 | 0.279 | 0.553 | 0.517 |
| age\_group | \[30-40) | 562 | 60 | 0.114 | 0.700 | 0.578 | 0.810 | 0.281 |
| age\_group | \[40-50) | 1 455 | 149 | 0.114 | 0.685 | 0.614 | 0.759 | 0.283 |
| age\_group | \[50-60) | 2 595 | 238 | 0.092 | 0.735 | 0.676 | 0.792 | 0.264 |
| age\_group | \[60-70) | 3 235 | 380 | 0.096 | 0.797 | 0.753 | 0.836 | 0.248 |
| age\_group | \[70-80) | 3 782 | 454 | 0.099 | 0.749 | 0.707 | 0.786 | 0.304 |
| age\_group | \[80-90) | 2 473 | 311 | 0.097 | 0.823 | 0.780 | 0.862 | 0.230 |
| age\_group | \[90-100) | 390 | 46 | 0.074 | 0.761 | 0.634 | 0.875 | 0.379 |

*Nota.* FNR global 0.754. IC bootstrap del 95 % por encuentro. scope: raza (race), sexo (gender) o edad (age\_group); overall: todas las altas.

**Tabla S24.** *FNR por grupo con el umbral de Youden y remuestreo de pacientes*

| Ámbito | Grupo | n | Positivos | Pacientes | FNR | FNR IC inf. | FNR IC sup. |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| race | AfricanAmerican | 2 900 | 304 | 1 946 | 0.368 | 0.309 | 0.432 |
| race | Caucasian | 11 016 | 1 279 | 7 786 | 0.371 | 0.340 | 0.404 |
| race | Hispanic | 360 | 60 | 238 | 0.250 | 0.136 | 0.390 |
| gender | Female | 8 093 | 947 | 5 584 | 0.332 | 0.299 | 0.369 |
| gender | Male | 6 808 | 751 | 4 892 | 0.409 | 0.370 | 0.450 |
| age\_group | \[20-30) | 258 | 53 | 157 | 0.151 | 0.056 | 0.464 |
| age\_group | \[30-40) | 562 | 60 | 411 | 0.433 | 0.309 | 0.578 |
| age\_group | \[40-50) | 1 455 | 149 | 1 029 | 0.362 | 0.275 | 0.478 |
| age\_group | \[50-60) | 2 595 | 238 | 1 927 | 0.391 | 0.325 | 0.459 |
| age\_group | \[60-70) | 3 235 | 380 | 2 379 | 0.397 | 0.346 | 0.459 |
| age\_group | \[70-80) | 3 782 | 454 | 2 689 | 0.352 | 0.303 | 0.400 |
| age\_group | \[80-90) | 2 473 | 311 | 1 729 | 0.334 | 0.281 | 0.393 |
| age\_group | \[90-100) | 390 | 46 | 281 | 0.435 | 0.293 | 0.590 |

*Nota.* Bootstrap que remuestrea pacientes completos (10 476 pacientes de prueba). Diferencia hombres menos mujeres, con remuestreo conjunto de pacientes, 0.077 \[0.020–0.128\]. scope: raza, sexo o edad.

**Tabla S25.** *FNR por grupo con la capacidad supuesta y remuestreo de pacientes*

| Ámbito | Grupo | n | Positivos | Pacientes | FNR | FNR IC inf. | FNR IC sup. |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 1 698 | 10 476 | 0.754 | 0.727 | 0.785 |
| race | AfricanAmerican | 2 900 | 304 | 1 946 | 0.727 | 0.649 | 0.799 |
| race | Caucasian | 11 016 | 1 279 | 7 786 | 0.765 | 0.732 | 0.799 |
| race | Hispanic | 360 | 60 | 238 | 0.583 | 0.418 | 0.764 |
| gender | Female | 8 093 | 947 | 5 584 | 0.741 | 0.701 | 0.785 |
| gender | Male | 6 808 | 751 | 4 892 | 0.771 | 0.727 | 0.814 |
| age\_group | \[20-30) | 258 | 53 | 157 | 0.415 | 0.247 | 0.895 |
| age\_group | \[30-40) | 562 | 60 | 411 | 0.700 | 0.553 | 0.855 |
| age\_group | \[40-50) | 1 455 | 149 | 1 029 | 0.685 | 0.550 | 0.836 |
| age\_group | \[50-60) | 2 595 | 238 | 1 927 | 0.735 | 0.680 | 0.793 |
| age\_group | \[60-70) | 3 235 | 380 | 2 379 | 0.797 | 0.746 | 0.847 |
| age\_group | \[70-80) | 3 782 | 454 | 2 689 | 0.749 | 0.692 | 0.801 |
| age\_group | \[80-90) | 2 473 | 311 | 1 729 | 0.823 | 0.779 | 0.868 |
| age\_group | \[90-100) | 390 | 46 | 281 | 0.761 | 0.611 | 0.898 |

*Nota.* Bootstrap que remuestrea pacientes completos (10 476 pacientes de prueba), con las marcas fijas. FNR global 0.754. scope: todas las altas (overall), raza, sexo o edad.

**Tabla S26.** *Impacto con la capacidad supuesta por cada 1 000 altas de cada grupo*

| Ámbito | Grupo | n | Positivos | Reingresos | Detectados | Perdidos | Marcados | Falsos positivos | Llamadas por detectado |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| overall | all | 14 901 | 1 698 | 113.95 | 27.98 | 85.97 | 99.99 | 72.01 | 3.57 |
| age\_band | \<40 | 971 | 120 | 123.58 | 51.49 | 72.09 | 135.94 | 84.45 | 2.64 |
| age\_band | 40-69 | 7 285 | 767 | 105.28 | 25.67 | 79.62 | 98.15 | 72.48 | 3.82 |
| age\_band | \>=70 | 6 645 | 811 | 122.05 | 27.09 | 94.96 | 96.76 | 69.68 | 3.57 |
| race | AfricanAmerican | 2 900 | 304 | 104.83 | 28.62 | 76.21 | 123.79 | 95.17 | 4.33 |
| race | Caucasian | 11 016 | 1 279 | 116.10 | 27.23 | 88.87 | 94.41 | 67.18 | 3.47 |
| race | Hispanic | 360 | 60 | 166.67 | 69.44 | 97.22 | 158.33 | 88.89 | 2.28 |

*Nota.* Mismas columnas que la Tabla S20, con las marcas de la capacidad supuesta; sin intervalos.

La Tabla S29 compara la FNR de cada grupo fiable con la del resto de las altas, con remuestreo de pacientes (1 000 réplicas) y corrección de Holm sobre las 12 hipótesis distintas de cada punto de operación: con dos grupos fiables, hombres frente al resto y mujeres frente al resto son la misma prueba, de modo que los 13 grupos dan 12 hipótesis. Con la capacidad supuesta, [80-90) difiere en 0.084 [0.029–0.145], con p de 0.004 sin corregir (error Monte Carlo 0.002): es el único intervalo que excluye el cero y queda al borde de la significación tras Holm (p = 0.048 con 12 hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05): indicio fuerte, no demostración. Con el umbral de Youden, la diferencia de los hombres frente a las mujeres, 0.077, tiene p de 0.010 y 0.120 con Holm sobre 12 hipótesis: sigue siendo un indicio, y ningún grupo resiste la corrección con ese umbral. El objetivo y C2, tal como están definidos (IC del grupo sobre la FNR global, tomada como fija), siguen sin cumplirse por [80-90). Las mitigaciones no se evaluaron con la capacidad supuesta: las predicciones guardadas son decisiones sin puntaje y habría que reajustar los modelos.

**Tabla S27.** *Contraste pareado de las mitigaciones: brecha de la técnica menos brecha de la línea base*

| Atributo | Técnica | Dif. ΔTPR | IC inf. ΔTPR | IC sup. ΔTPR | Media bootstrap ΔTPR | Resultado ΔTPR | Dif. ΔFPR | IC inf. ΔFPR | IC sup. ΔFPR | Media bootstrap ΔFPR | Resultado ΔFPR |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| race | reweighing | -0.021 | -0.072 | 0.042 | -0.019 | includes\_zero | 0.015 | -0.005 | 0.041 | 0.018 | includes\_zero |
| race | correlation\_remover | -0.034 | -0.123 | 0.111 | -0.018 | includes\_zero | 0.087 | 0.064 | 0.114 | 0.088 | larger\_gap |
| race | expgrad\_equalized\_odds | 0.037 | -0.057 | 0.116 | 0.029 | includes\_zero | -0.044 | -0.078 | -0.014 | -0.045 | smaller\_gap |
| race | threshold\_optimizer\_tpr | 0.017 | -0.042 | 0.048 | 0.008 | includes\_zero | 0.033 | 0.014 | 0.050 | 0.032 | larger\_gap |
| age | reweighing | -0.022 | -0.053 | 0.027 | -0.015 | includes\_zero | -0.037 | -0.054 | -0.018 | -0.037 | smaller\_gap |
| age | correlation\_remover | 0.002 | -0.037 | 0.098 | 0.021 | includes\_zero | -0.045 | -0.065 | -0.018 | -0.042 | smaller\_gap |
| age | expgrad\_equalized\_odds | 0.009 | -0.064 | 0.076 | 0.003 | includes\_zero | -0.174 | -0.196 | -0.121 | -0.166 | smaller\_gap |
| age | threshold\_optimizer\_tpr | -0.043 | -0.097 | 0.085 | -0.012 | includes\_zero | -0.010 | -0.017 | -0.003 | -0.010 | smaller\_gap |
| gender | reweighing | -0.005 | -0.032 | 0.024 | -0.005 | includes\_zero | -0.003 | -0.013 | 0.008 | -0.003 | includes\_zero |
| gender | correlation\_remover | -0.016 | -0.043 | 0.012 | -0.016 | includes\_zero | -0.012 | -0.023 | -0.002 | -0.012 | smaller\_gap |
| gender | expgrad\_equalized\_odds | -0.043 | -0.073 | 0.005 | -0.039 | includes\_zero | -0.022 | -0.034 | -0.011 | -0.022 | smaller\_gap |
| gender | threshold\_optimizer\_tpr | -0.056 | -0.071 | 0.012 | -0.049 | includes\_zero | -0.063 | -0.070 | -0.024 | -0.056 | smaller\_gap |

*Nota.* Bootstrap de 1 000 réplicas que remuestrea pacientes (10 476) sobre las mismas predicciones de prueba; modelos y sorteos fijos; 24 comparaciones sin corrección por multiplicidad. Un valor negativo es una brecha menor que la de la línea base. includes\_zero: el IC del 95 % incluye el cero; smaller\_gap: brecha menor; larger\_gap: brecha mayor. Nombres de las técnicas, como en la Tabla S12; race: raza; age: edad; gender: sexo.

**Tabla S28.** *Ruido y evasión con el umbral auditado y con la capacidad supuesta*

| Punto de operación | Prueba | Variante | Medida | n | Total | % |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| assumed\_capacity | noise | sigma\_0.25 | decision\_changed | 313 | 14 901 | 2.10 |
| assumed\_capacity | noise | sigma\_0.25 | flagged\_lost | 138 | 1 490 | 9.26 |
| assumed\_capacity | noise | sigma\_0.25 | unflagged\_entered | 175 | 13 411 | 1.30 |
| assumed\_capacity | noise | sigma\_0.5 | decision\_changed | 684 | 14 901 | 4.59 |
| assumed\_capacity | noise | sigma\_0.5 | flagged\_lost | 285 | 1 490 | 19.13 |
| assumed\_capacity | noise | sigma\_0.5 | unflagged\_entered | 399 | 13 411 | 2.98 |
| assumed\_capacity | evasion | 1unit | flagged\_evaded | 672 | 1 490 | 45.10 |
| assumed\_capacity | evasion | 2unit | flagged\_evaded | 952 | 1 490 | 63.89 |
| assumed\_capacity | evasion | categorical | flagged\_evaded | 448 | 1 490 | 30.07 |
| audited\_threshold | noise | sigma\_0.25 | decision\_changed | 1 089 | 14 901 | 7.31 |
| audited\_threshold | noise | sigma\_0.25 | flagged\_lost | 329 | 6 148 | 5.35 |
| audited\_threshold | noise | sigma\_0.25 | unflagged\_entered | 760 | 8 753 | 8.68 |
| audited\_threshold | noise | sigma\_0.5 | decision\_changed | 2 253 | 14 901 | 15.12 |
| audited\_threshold | noise | sigma\_0.5 | flagged\_lost | 704 | 6 148 | 11.45 |
| audited\_threshold | noise | sigma\_0.5 | unflagged\_entered | 1 549 | 8 753 | 17.70 |
| audited\_threshold | evasion | 1unit | flagged\_evaded | 657 | 2 000 | 32.85 |
| audited\_threshold | evasion | 2unit | flagged\_evaded | 919 | 2 000 | 45.95 |
| audited\_threshold | evasion | categorical | flagged\_evaded | 673 | 2 000 | 33.65 |

*Nota.* Corte fijo en cada punto de operación. decision\_changed: decisiones que cambian; flagged\_lost: marcados que dejan de estarlo; unflagged\_entered: no marcados que pasan a estarlo; flagged\_evaded: marcados que se desmarcan con una sola edición de una unidad, de dos o al sustituir una categoría. La evasión con el umbral auditado usa una muestra de 2 000 marcados; con la capacidad supuesta, todos. assumed\_capacity: capacidad supuesta; audited\_threshold: umbral auditado; noise: ruido (sigma\_0.25 y sigma\_0.5: σ = 0.25 y σ = 0.5); evasion: evasión (1unit y 2unit: una y dos unidades; categorical: sustitución de una categoría).

**Tabla S29.** *Diferencia de FNR de cada grupo fiable frente al resto de las altas, con corrección de Holm*

| Grupo | Capacidad: diferencia \[IC 95 %\] | Capacidad: p | Capacidad: p de Holm | Youden: diferencia \[IC 95 %\] | Youden: p | Youden: p de Holm |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Afroamericana | -0.033 \[-0.121; 0.044\] | 0.424 | 1.000 | 0.003 \[-0.063; 0.071\] | 0.904 | 1.000 |
| Blanca | 0.045 \[-0.026; 0.120\] | 0.234 | 1.000 | 0.023 \[-0.035; 0.082\] | 0.416 | 1.000 |
| Hispana | -0.177 \[-0.351; 0.004\] | 0.056 | 0.616 | -0.120 \[-0.236; 0.027\] | 0.088 | 0.968 |
| Mujeres | -0.030 \[-0.090; 0.037\] | 0.390 | 1.000 | -0.077 \[-0.128; -0.020\] | 0.010 | 0.120 |
| Hombres | 0.030 \[-0.037; 0.090\] | 0.390 | 1.000 | 0.077 \[0.020; 0.128\] | 0.010 | 0.120 |
| \[20-30) | -0.350 \[-0.518; 0.138\] | 0.210 | 1.000 | -0.222 \[-0.317; 0.085\] | 0.136 | 1.000 |
| \[30-40) | -0.056 \[-0.212; 0.103\] | 0.466 | 1.000 | 0.070 \[-0.056; 0.222\] | 0.352 | 1.000 |
| \[40-50) | -0.077 \[-0.219; 0.074\] | 0.362 | 1.000 | -0.004 \[-0.095; 0.112\] | 0.936 | 1.000 |
| \[50-60) | -0.022 \[-0.086; 0.045\] | 0.504 | 1.000 | 0.029 \[-0.039; 0.104\] | 0.426 | 1.000 |
| \[60-70) | 0.055 \[-0.008; 0.119\] | 0.094 | 0.940 | 0.041 \[-0.021; 0.103\] | 0.208 | 1.000 |
| \[70-80) | -0.008 \[-0.077; 0.053\] | 0.804 | 1.000 | -0.018 \[-0.076; 0.039\] | 0.520 | 1.000 |
| \[80-90) | 0.084 \[0.029; 0.145\] | 0.004 | 0.048 | -0.038 \[-0.099; 0.025\] | 0.250 | 1.000 |
| \[90-100) | 0.007 \[-0.147; 0.146\] | 0.924 | 1.000 | 0.071 \[-0.072; 0.227\] | 0.390 | 1.000 |

*Nota.* Diferencia = FNR del grupo menos FNR del resto; IC del 95 % y p bootstrap con 1 000 réplicas que remuestrean pacientes; Holm sobre las 12 hipótesis distintas de cada punto de operación (los dos grupos de sexo son una misma prueba). Capacidad supuesta: corte fijo de la fracción 0.10 de mayor puntaje. Con la capacidad supuesta, \[80-90) queda al borde de la significación tras Holm; la precisión del bootstrap no permite separarlo de 0.05: indicio fuerte, no demostración. Con Youden, ningún grupo resiste Holm. Elaboración propia con results/tables/group\_vs\_rest.csv.

## Referencias

Agarwal, A., Beygelzimer, A., Dudík, M., Langford, J. y Wallach, H. (2018). A reductions approach to fair classification. *Proceedings of the 35th International Conference on Machine Learning*, *80*, 60–69. [https://proceedings.mlr.press/v80/agarwal18a.html](https://proceedings.mlr.press/v80/agarwal18a.html)

Article 29 Data Protection Working Party. (2018). *Guidelines on automated individual decision-making and profiling for the purposes of Regulation 2016/679 (WP251rev.01)*. [https://ec.europa.eu/newsroom/article29/items/612053](https://ec.europa.eu/newsroom/article29/items/612053)

Bohórquez Cruz, L. C. (2024). Aplicabilidad de la Acción de Protección de Privacidad en el actual contexto tecnológico. *Omnia. Derecho y sociedad*, *7*(1), 73–91. [https://doi.org/10.53794/ro.v7i1.564](https://doi.org/10.53794/ro.v7i1.564)

Chouldechova, A. (2017). Fair prediction with disparate impact: A study of bias in recidivism prediction instruments. *Big Data*, *5*(2), 153–163. [https://doi.org/10.1089/big.2016.0047](https://doi.org/10.1089/big.2016.0047)

Clore, J., Cios, K., DeShazo, J. y Strack, B. (2014). *Diabetes 130-US hospitals for years 1999–2008* \[Conjunto de datos\]. UCI Machine Learning Repository. [https://doi.org/10.24432/C5230J](https://doi.org/10.24432/C5230J)

Código Civil, Decreto Ley N.º 12760, de 6 de agosto de 1975, Gaceta Oficial de Bolivia, Decreto Ley 12760 (1975). [https://servdmzw.asfi.gob.bo/circular/leyes/CCIV.pdf](https://servdmzw.asfi.gob.bo/circular/leyes/CCIV.pdf)

Constitución Política del Estado Plurinacional de Bolivia, Gaceta Oficial del Estado Plurinacional de Bolivia (2009). [https://www.bcb.gob.bo/webdocs/NUEVA_CONSTITUCION_POLITICA_DEL_ESTADO.pdf](https://www.bcb.gob.bo/webdocs/NUEVA_CONSTITUCION_POLITICA_DEL_ESTADO.pdf)

DLA Piper. (2026). *Data protection laws of the world: Bolivia*. DLA Piper Intelligence. Recuperado el 2 de diciembre de 2026, de [https://www.dlapiperdataprotection.com/?c=BO&t=law](https://www.dlapiperdataprotection.com/?c=BO&t=law)

Fundación InternetBolivia.org. (2024). *Documento de análisis: privacidad y protección de datos, propuestas pre-electorales 2024-2025 (Proyecto Caminos posibles para los derechos digitales en Bolivia)*. Fundación InternetBolivia.org. [https://internetbolivia.org/file/2024/11/fdd_03.pdf](https://internetbolivia.org/file/2024/11/fdd_03.pdf)

Huang, Y., Talwar, A., Chatterjee, S. y Aparasu, R. R. (2021). Application of machine learning in predicting hospital readmissions: A scoping review of the literature. *BMC Medical Research Methodology*, *21*, 96. [https://doi.org/10.1186/s12874-021-01284-z](https://doi.org/10.1186/s12874-021-01284-z)

Kleinberg, J., Mullainathan, S. y Raghavan, M. (2017). Inherent trade-offs in the fair determination of risk scores. En C. H. Papadimitriou (ed.), *8th Innovations in Theoretical Computer Science Conference (ITCS 2017)* (Vol. 67, pp. 43:1–43:23). Schloss Dagstuhl – Leibniz-Zentrum für Informatik. [https://doi.org/10.4230/LIPIcs.ITCS.2017.43](https://doi.org/10.4230/LIPIcs.ITCS.2017.43)

Ley N.º 164, de 8 de agosto de 2011, General de Telecomunicaciones, Tecnologías de Información y Comunicación, Gaceta Oficial del Estado Plurinacional de Bolivia, Edición 287NEC (2011). [https://gacetaoficialdebolivia.gob.bo/normas/verGratis_gob/139394](https://gacetaoficialdebolivia.gob.bo/normas/verGratis_gob/139394)

Ley N.º 3131, de 8 de agosto de 2005, del Ejercicio Profesional Médico, Gaceta Oficial del Estado Plurinacional de Bolivia (2005). [https://www.minsalud.gob.bo/images/Documentacion/normativa/Ley%203131%20Ejercicio%20Mdico.pdf](https://www.minsalud.gob.bo/images/Documentacion/normativa/Ley%203131%20Ejercicio%20Mdico.pdf)

Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N. y Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, *2*(1), 56–67. [https://doi.org/10.1038/s42256-019-0138-9](https://doi.org/10.1038/s42256-019-0138-9)

Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019a). Dissecting racial bias in an algorithm used to manage the health of populations. *Science*, *366*(6464), 447–453. [https://doi.org/10.1126/science.aax2342](https://doi.org/10.1126/science.aax2342)

Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019b). *Dissecting racial bias in an algorithm used to manage the health of populations: Public release synthetic data and code* \[Conjunto de datos\]. GitLab. [https://gitlab.com/labsysmed/dissecting-bias](https://gitlab.com/labsysmed/dissecting-bias)

UNESCO. (2021). *Recomendación sobre la ética de la inteligencia artificial*. UNESCO. [https://unesdoc.unesco.org/ark:/48223/pf0000381137_spa](https://unesdoc.unesco.org/ark:/48223/pf0000381137_spa)

Weerts, H., Dudík, M., Edgar, R., Jalali, A., Lutz, R. y Madaio, M. (2023). Fairlearn: Assessing and improving fairness of AI systems. *Journal of Machine Learning Research*, *24*(257), 1–8. [https://jmlr.org/papers/v24/23-0389.html](https://jmlr.org/papers/v24/23-0389.html)
