# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de 99 340 encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_117 palabras · ≈ 48 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Al firmarse el alta mostraría al profesional la probabilidad calibrada de reingreso a 30 días, y él confirmaría o anularía la sugerencia, con motivo. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan, con una capacidad supuesta, no medida en un hospital. El Reglamento europeo no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias; no rige en Bolivia y lo uso como referencia. En el marco del curso, el diagnóstico médico es un caso crítico, con supervisión humana y explicabilidad; GlucoReadmit no diagnostica, estima un riesgo, y aplico el marco por analogía.

_114 palabras · ≈ 47 s_

## Diapositiva 3

Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente es quien asume el falso negativo. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Falta el nivel socioeconómico y la etiqueta solo ve reingresos en la misma red: quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses, de 1999 a 2008, y sus categorías raciales no representan a los grupos protegidos en Bolivia.

_111 palabras · ≈ 46 s_

## Diapositiva 4

Cada punto es la tasa de falsos negativos de un grupo con muestra suficiente; la línea punteada es la global, 0.366. Con el umbral auditado, el hallazgo robusto es por sexo: FNR de 0.409 en hombres y 0.332 en mujeres, con una diferencia de 0.077, intervalo de 0.020 a 0.128, remuestreando pacientes completos. Con la capacidad supuesta los hombres siguen con mayor FNR, 0.771 frente a 0.741, pero la diferencia ya no se distingue; supera la global el tramo de ochenta a noventa años, con 0.823. La brecha por edad, Delta TPR de 0.284, viene de un tramo pequeño, de veinte a treinta años, con FNR de 0.151. La racial, 0.121, es frágil. El Teorema de Imposibilidad obliga a elegir: salvo predicción perfecta o tasas base iguales, ningún puntaje cumple a la vez calibración por grupo y balance de las clases.

_141 palabras · ≈ 58 s_

## Diapositiva 5

El sistema nunca recibe la raza: es fairness through unawareness. Pero las entradas la reconstruyen con un AUROC de 0.743. Aun quitando los cinco proxies principales, solo baja a 0.665. Retirar solo el pagador cuesta poca capacidad predictiva, con un AUROC de 0.675 frente a 0.679, pero la fuga solo baja a 0.717, marca a más altas, de 41.26 % a 45.81 %, y la brecha de falsos positivos por raza sube de 0.012 a 0.049: la ceguera no basta, y quitar el pagador tiene costos. A la derecha, el caso de Obermeyer, con datos sintéticos: con el costo como etiqueta, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad, el 25.00 %.

_121 palabras · ≈ 50 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de 0.264 para la primera. Pero plausibilidad no es fidelidad: en la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia. La importancia global de SHAP no muestra cuántas decisiones cambian. En privacidad, con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único en la muestra: eso no mide la probabilidad de reidentificación, pero desidentificar no la impide. La buena noticia: el ataque de inferencia de membresía queda en 0.506, el azar.

_110 palabras · ≈ 46 s_

## Diapositiva 7

A la izquierda, la demo del repositorio: su panel de decisión es de la demo, no una revisión en funcionamiento. Una banda fija de escalamiento enviaría a un humano el 54.70 por ciento de los casos, inviable frente a una capacidad supuesta de llamadas del 10 por ciento. Con entradas numéricas triplicadas, la probabilidad calibrada media pasa de 0.113 a 0.159 y el detector solo señala el 21.80 por ciento: el modelo no avisa de que la entrada es anómala. Y cambiar en una unidad un conteo editable desmarca al 32.85 por ciento de una muestra de 2 000 marcados. Responsibility, del proveedor; Accountability, del profesional y la institución; Liability, según el derecho de daños aplicable.

_116 palabras · ≈ 48 s_

## Diapositiva 8

Por cada mil altas habría 114 reingresos. Con el umbral de Youden el sistema marca a 413, detecta 72 y pierde 42, pero pide 313 llamadas más que la capacidad supuesta de 100. Con esa capacidad, un supuesto del proyecto y no un dato de hospital, detecta solo 28 de 114, pierde 86 y hace 3.57 llamadas por reingreso detectado: pierde la mayoría. A la derecha, la matriz califica cada riesgo por probabilidad e impacto; son críticos cuatro: la transferencia sin validar, la discriminación indirecta, la supervisión inviable y el uso por aseguradoras, que sería redlining digital.

_97 palabras · ≈ 40 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? Comparé técnicas con atributos agrupados; no se comparan con la diapositiva cuatro. Miro dos brechas: ΔTPR, de verdaderos positivos, y ΔFPR, de falsos positivos. La reponderación baja la brecha por edad, de 0.064 a 0.041, sin perder exactitud; en raza la baja, de 0.076 a 0.055, pero marca a más de la mitad de las altas y sube la ΔFPR, de 0.094 a 0.109. Los umbrales por grupo mejoran sexo y edad, pero empeoran raza, de 0.076 a 0.093. CorrelationRemover mejora raza, pero casi duplica su ΔFPR, de 0.094 a 0.181, y en edad no mejora: de 0.064 a 0.066. Ambos usan el atributo sensible: pacientes idénticos reciben trato distinto; los umbrales además deciden con un sorteo. Todos los intervalos se superponen con la línea base: ninguna mitigación es concluyente.

_134 palabras · ≈ 55 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. La alternativa es un piloto en dos fases, siempre como apoyo: una silenciosa, que calcula sin mostrar sugerencias, y una asistida. Hoy no se cumplen cuatro condiciones: equidad, con el intervalo de la FNR de algún grupo por encima de la global; calibración, con un límite de 0.02 por grupo; capacidad, con 413 marcados frente a 100 llamadas supuestas por cada mil altas; y robustez, con 15.12 por ciento de decisiones que cambian con ruido y 32.85 por ciento con evasión. Dos están por verificar, dos son parciales y dos pendientes. Si falla privacidad, trazabilidad, reclamación o finalidad, el piloto se detiene por completo; si falla otra condición, vuelve a la fase silenciosa.

_123 palabras · ≈ 51 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que con el umbral auditado afectan más a los hombres; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. El código y los resultados son públicos, y el material suplementario está enlazado en pantalla. Abajo dejo las referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Clore y colaboradores y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.

_105 palabras · ≈ 43 s_

**Total: 1289 palabras · ≈ 8.9 min**
