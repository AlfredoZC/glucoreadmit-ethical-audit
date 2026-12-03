# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Lo audité con datos públicos de 99 340 encuentros hospitalarios, en los quince contenidos de una auditoría ética. Soy José Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, con mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_78 palabras · ≈ 32 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Al firmarse el alta mostraría al profesional la probabilidad calibrada de reingreso a 30 días, y él confirmaría o anularía la sugerencia, con motivo. Su objetivo es de beneficencia: con una capacidad supuesta de 100 llamadas por cada mil altas, priorizar a quienes tienen mayor riesgo estimado de reingreso, que no equivale a mayor necesidad, sin que ningún grupo fiable tenga un intervalo por paciente de la tasa de falsos negativos sobre la global. Con la capacidad supuesta, no se cumple, por el tramo de ochenta a noventa; queda al borde de la significación tras Holm, p de 0.048 con 12 hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05: indicio fuerte, no demostración. El Reglamento europeo no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones; no rige en Bolivia y lo uso como referencia. Del marco del curso, supervisión humana y explicabilidad, lo aplico por analogía.

_164 palabras · ≈ 68 s_

## Diapositiva 3

Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente es quien asume el falso negativo. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Falta el nivel socioeconómico, y quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses de 1999 a 2008, sin representar a los grupos protegidos en Bolivia.

_98 palabras · ≈ 41 s_

## Diapositiva 4

Con el umbral auditado, por sexo hay un indicio: 0.409 en hombres y 0.332 en mujeres, diferencia de 0.077, intervalo de 0.020 a 0.128, que no sobrevive a Holm, 0.120. Con la capacidad supuesta la diferencia es 0.030, con intervalo de -0.037 a 0.090: incluye el cero. Por edad, el tramo de ochenta a noventa años tiene 0.823, intervalo de 0.779 a 0.868: es el único con todo el intervalo sobre la global, 0.754. Frente al resto, la diferencia es 0.084; queda al borde de la significación tras Holm, p de 0.048 con 12 hipótesis distintas; el bootstrap no permite separarlo de 0.05: indicio fuerte, no demostración. El Teorema de Imposibilidad obliga a elegir: salvo predicción perfecta o tasas base iguales, ningún puntaje cumple a la vez calibración por grupo y balance de las clases.

_135 palabras · ≈ 56 s_

## Diapositiva 5

El sistema nunca recibe la raza: es fairness through unawareness. Pero sus entradas distinguen la raza blanca de la afroamericana con un AUROC de 0.743. Sin los cinco proxies principales, solo baja a 0.665. Sin solo el pagador, la fuga baja a 0.717: la ceguera no basta. Es una vía de discriminación indirecta, sin perjuicio racial demostrado: la FNR es 0.368 en afroamericanos y 0.371 en blancos. A la derecha, el caso de Obermeyer, con datos sintéticos: con el costo como etiqueta, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad, el 25.00 %.

_102 palabras · ≈ 42 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal. Pero plausibilidad no es fidelidad: en la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia. En privacidad, con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único en la muestra: no mide la reidentificación, pero desidentificar no la impide. El ataque de inferencia de membresía queda en 0.506, el azar.

_86 palabras · ≈ 36 s_

## Diapositiva 7

A la izquierda, la demo. Una banda fija enviaría a revisión del médico el 54.70 por ciento de los casos. Esa capacidad de revisión no se midió, y no se compara con la de llamadas. El paciente 12 432 tiene probabilidad 0.611, sobre el umbral de Youden, 0.475, pero queda bajo el corte de la capacidad supuesta, 0.643: no recibiría llamada. Con entradas triplicadas, el detector solo señala el 21.80 por ciento: un fracaso silencioso. La evasión, cambiar en una unidad un conteo, desmarca al 32.85 por ciento de una muestra de marcados y, con la capacidad supuesta, al 45.10 por ciento. Responsibility, del proveedor; Accountability, del profesional y la institución; Liability, en Bolivia, derecho de daños: Código Civil, artículos 984 y 992, y Constitución, artículo 113.

_127 palabras · ≈ 53 s_

## Diapositiva 8

Por cada mil altas habría 114 reingresos. Con Youden el sistema marca a 413, detecta 72 y pierde 42, pero pide 313 llamadas más que la capacidad supuesta de 100. Con esa capacidad detecta solo 28 de 114 y pierde 86. Por edad, las pérdidas son 72, 80 y 95 en menores de 40, de 40 a 69 y de 70 o más, con 84, 72 y 70 falsos positivos. Con el corte fijado en validación, la prueba marca 105, detecta 29 y pierde 85. A la derecha, la matriz de riesgos: son críticos cuatro, y el de mayor impacto potencial es el uso por aseguradoras, el redlining digital.

_109 palabras · ≈ 45 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? La reponderación baja la brecha por edad, de 0.064 a 0.041, sin perder exactitud; en raza la baja, de 0.076 a 0.055, pero marca a más de la mitad de las altas; su ΔFPR, de 0.094 a 0.109, no es una diferencia demostrada: el intervalo pareado incluye el cero. Los umbrales por grupo mejoran sexo y edad, pero empeoran raza, de 0.076 a 0.093. CorrelationRemover mejora raza, pero casi duplica su ΔFPR, de 0.094 a 0.181, y en edad no mejora: de 0.064 a 0.066. Ambos usan el atributo sensible y tratan distinto a pacientes idénticos. Remuestreé pacientes sobre las mismas predicciones, con 24 comparaciones sin corrección. En ΔTPR, ninguno de doce intervalos excluye el cero: no se demuestra reducción. En ΔFPR, 10 de doce lo excluyen: ocho la reducen y dos la aumentan, en raza CorrelationRemover y los umbrales por grupo.

_146 palabras · ≈ 60 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. La alternativa es un piloto de apoyo en dos fases, una silenciosa que calcula sin sugerir y otra asistida. Hoy fallan equidad, calibración, capacidad, con 413 marcados con el umbral auditado y 105 con el corte fijado en validación, frente a 100 llamadas supuestas, y robustez. En C1, la caja negra solo se usa si su AUROC local supera al de la regresión logística, con el intervalo de la diferencia sobre cero; si no, la regresión, y en ambos casos AUROC local de al menos 0.70, criterio del autor. En C2 propongo contrastar cada grupo con el resto, con Holm. En C4, medir con un grupo de comparación si las llamadas reducen reingresos; en C9, aviso y opción de rechazar el seguimiento. La jefatura clínica podría detener el piloto y el comité de ética vetarlo. Si falla privacidad, trazabilidad, reclamación o finalidad, se detiene por completo; si falla otra, vuelve a la fase silenciosa.

_164 palabras · ≈ 68 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide distinguir la raza blanca de la afroamericana, sin perjuicio racial demostrado; que hay indicios, no hechos, de que los falsos negativos recaen más en hombres con el umbral auditado y en el tramo de ochenta a noventa años con la capacidad supuesta; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. Código y suplemento, en pantalla. Abajo dejo las referencias clave. Muchas gracias; con gusto respondo sus preguntas.

_95 palabras · ≈ 39 s_

**Total: 1304 palabras · ≈ 9.0 min**
