# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Lo audité con datos públicos de 99 340 encuentros hospitalarios, en los quince contenidos de una auditoría ética. Veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo, y al final mi veredicto. Soy José Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, con mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_100 palabras · ≈ 41 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Al firmarse el alta mostraría al profesional la probabilidad calibrada de reingreso a 30 días, y él confirmaría o anularía la sugerencia, con motivo. Su objetivo es de beneficencia: con una capacidad supuesta de 100 llamadas por cada mil altas, no medida en un hospital, priorizar a quienes tienen mayor riesgo estimado de reingreso, que no equivale a mayor necesidad. El Reglamento europeo no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones; no rige en Bolivia y lo uso como referencia. En el marco del curso, el diagnóstico médico es un caso crítico, con supervisión humana y explicabilidad; GlucoReadmit no diagnostica, estima un riesgo, y aplico el marco por analogía.

_125 palabras · ≈ 52 s_

## Diapositiva 3

Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente es quien asume el falso negativo. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Falta el nivel socioeconómico, y quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses de 1999 a 2008; sus categorías raciales no representan a los grupos protegidos en Bolivia.

_101 palabras · ≈ 42 s_

## Diapositiva 4

Cada punto es la tasa de falsos negativos de un grupo con muestra suficiente; la línea punteada es la global, 0.366. Con el umbral auditado, la diferencia más clara es por sexo, aunque con una sola partición y sin corrección por comparaciones múltiples: FNR de 0.409 en hombres y 0.332 en mujeres, con diferencia de 0.077, intervalo de 0.020 a 0.128. Con la capacidad supuesta los hombres siguen peor, 0.771 frente a 0.741, pero ya no se distingue; supera la global el tramo de ochenta a noventa años, con 0.823. La brecha por edad, Delta TPR de 0.284, viene de un tramo pequeño, de veinte a treinta años, con FNR de 0.151. La racial, 0.121, es frágil. El Teorema de Imposibilidad obliga a elegir: ningún puntaje cumple a la vez calibración por grupo y balance de las clases.

_138 palabras · ≈ 57 s_

## Diapositiva 5

El sistema nunca recibe la raza: es fairness through unawareness. Pero las entradas la reconstruyen con un AUROC de 0.743. Aun quitando los cinco proxies principales, solo baja a 0.665. Retirar solo el pagador deja el AUROC en 0.675 frente a 0.679, pero la fuga solo baja a 0.717, marca a más altas, de 41.26 % a 45.81 %, y la brecha de falsos positivos por raza sube de 0.012 a 0.049: la ceguera no basta. Es una vía de discriminación indirecta, sin perjuicio racial demostrado: la FNR es 0.368 en afroamericanos y 0.371 en blancos. A la derecha, el caso de Obermeyer, un sesgo de medición, con datos sintéticos: con el costo como etiqueta, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad, el 25.00 %.

_135 palabras · ≈ 56 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de 0.264 para la primera. Pero plausibilidad no es fidelidad: en la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia. En privacidad, con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único en la muestra: no mide la reidentificación, pero desidentificar no la impide. El ataque de inferencia de membresía queda en 0.506, el azar.

_94 palabras · ≈ 39 s_

## Diapositiva 7

A la izquierda, la demo; su panel de decisión no es una revisión en funcionamiento. Una banda fija de escalamiento enviaría a un humano el 54.70 por ciento de los casos, inviable frente a una capacidad del 10 por ciento. Con entradas numéricas triplicadas, la probabilidad media pasa de 0.113 a 0.159 y el detector solo señala el 21.80 por ciento: un fracaso silencioso, el modelo no avisa. La evasión consiste en cambiar en una unidad alguno de seis conteos editables: desmarca al 32.85 por ciento de una muestra de 2 000 marcados. Responsibility, del proveedor; Accountability, del profesional y la institución. Liability: en Bolivia, derecho de daños, artículos 984 y 992 del Código Civil y, para el Estado, el artículo 113 de la Constitución.

_125 palabras · ≈ 52 s_

## Diapositiva 8

Por cada mil altas habría 114 reingresos. Con el umbral de Youden el sistema marca a 413, detecta 72 y pierde 42, pero pide 313 llamadas más que la capacidad supuesta de 100. Con esa capacidad, un supuesto del proyecto y no un dato de hospital, detecta solo 28 de 114, pierde 86 y hace 3.57 llamadas por reingreso detectado: pierde la mayoría. A la derecha, la matriz califica cada riesgo por probabilidad e impacto; son críticos cuatro: la transferencia sin validar, la discriminación indirecta, la supervisión inviable y el uso por aseguradoras. Este último, el redlining digital, es el de mayor impacto potencial, no el más grave por puntaje.

_110 palabras · ≈ 46 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? Las técnicas no se comparan con la diapositiva cuatro. Miro ΔTPR y ΔFPR, las brechas de verdaderos y falsos positivos. La reponderación baja la brecha por edad, de 0.064 a 0.041, sin perder exactitud; en raza la baja, de 0.076 a 0.055, pero marca a más de la mitad de las altas y sube la ΔFPR, de 0.094 a 0.109. Los umbrales por grupo mejoran sexo y edad, pero empeoran raza, de 0.076 a 0.093. CorrelationRemover mejora raza, pero casi duplica su ΔFPR, de 0.094 a 0.181, y en edad no mejora: de 0.064 a 0.066. Ambos usan el atributo sensible y tratan distinto a pacientes idénticos. Todos los intervalos se superponen con la línea base: ninguna mitigación es concluyente.

_124 palabras · ≈ 51 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. La alternativa es un piloto en dos fases, como apoyo: una silenciosa, que calcula sin sugerir, y una asistida. Hoy no se cumplen cuatro condiciones: equidad, con el intervalo por paciente de la FNR de algún grupo por encima de la global; calibración, con límite de 0.02; capacidad, con 413 marcados frente a 100 llamadas supuestas por cada mil altas; y robustez, con 15.12 por ciento de decisiones que cambian con ruido y 32.85 por ciento con evasión. Dos están por verificar, dos son parciales y dos pendientes. Como propuesta, la jefatura clínica detendría el piloto, también a petición del comité de ética, y la fase silenciosa mediría los marcados sin medio de contacto. Si falla privacidad, trazabilidad, reclamación o finalidad, el piloto se detiene por completo; si falla otra condición, vuelve a la fase silenciosa.

_146 palabras · ≈ 60 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que con el umbral auditado afectan más a los hombres; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. El código y los resultados son públicos, y el material suplementario está enlazado en pantalla. Abajo dejo las referencias clave. Muchas gracias; con gusto respondo sus preguntas.

_84 palabras · ≈ 35 s_

**Total: 1282 palabras · ≈ 8.8 min**
