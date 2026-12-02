# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de 99 340 encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_117 palabras · ≈ 48 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Recibe datos del alta, como diagnósticos, medicación y destino, y devuelve una probabilidad de reingreso. Con eso, el profesional clínico acepta o anula la sugerencia. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan. Pero el nivel de riesgo es previsiblemente alto. Según el Reglamento europeo de inteligencia artificial, un software médico o que condiciona el acceso a servicios de salud sería de alto riesgo. Y en el marco de decisión basado en riesgo que vimos en clase, una diagnosis médica es una decisión crítica. Eso significa dos cosas obligatorias: supervisión humana, es decir HITL, y explicabilidad, es decir XAI. Con esa vara vamos a medirlo.

_116 palabras · ≈ 48 s_

## Diapositiva 3

Intervienen nueve actores: los hospitales que aportan los datos, el equipo de ciencia de datos, el desarrollador, el proveedor del modelo, el integrador, la empresa, la institución que despliega, el profesional clínico y el paciente. Fíjense en el último: es quien carga con las consecuencias y no participa en el diseño. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, una categoría sensible según el artículo 9 del RGPD. Y hay un vacío importante: no incluyen nivel socioeconómico, justo lo que más condiciona el acceso a la atención. Además son de Estados Unidos, entre 1999 y 2008, lejos de la realidad boliviana.

_116 palabras · ≈ 48 s_

## Diapositiva 4

Aquí está el hallazgo central de fairness. Cada punto es la tasa de falsos negativos de un grupo: pacientes que sí reingresaron y el modelo no marcó. Si el modelo fuera parejo, todos estarían sobre la línea punteada. No lo están. La mayor brecha de sensibilidad es por edad: Delta TPR de 0.284. Por sexo es 0.077, y los hombres quedan peor. Por raza es 0.121, con intervalos amplios en los grupos pequeños. Elegí priorizar este error y no otro porque el falso negativo es el paciente que no recibe el seguimiento que necesitaba. Elegir qué error minimizar es una declaración de valores morales. Y el teorema de imposibilidad nos impide cumplir todas las métricas a la vez.

_118 palabras · ≈ 49 s_

## Diapositiva 5

El sistema nunca recibe la raza. Es fairness through unawareness. Pero la raza no está en X, y aun así la probabilidad de la raza dado X es alta: un clasificador que usa solo las entradas del modelo la reconstruye con un AUROC de 0.743. Los proxies principales son la especialidad, el pagador, el tipo y el origen de la admisión y el número de diagnósticos. Aun quitando esos cinco, el AUROC solo baja a 0.665. Es la falacia de la ceguera: suprimir variables no basta. A la derecha, el caso de Obermeyer: cuando la etiqueta es el costo, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad como etiqueta llegan al 25.00 %. La etiqueta también discrimina.

_126 palabras · ≈ 52 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de 0.264 para la primera. Pero la importancia global promedia y esconde lo individual: plausibilidad no es fidelidad. En la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia. El seguro, un proxy socioeconómico, mueve sugerencias que la explicación global no deja ver. En privacidad, con tres atributos casi nadie es único, pero con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único: seudonimizar no es anonimizar. La buena noticia: el ataque de inferencia de membresía queda en 0.506, casi azar.

_119 palabras · ≈ 49 s_

## Diapositiva 7

Un humano en el circuito solo funciona si puede hacer su trabajo. Primero, calibración: el Brier baja de 0.216 a 0.096 al calibrar, así que la probabilidad se puede leer como riesgo. Segundo, ilusión de certeza: ante datos fuera de distribución, el modelo no dice no lo sé; su probabilidad media sube de 0.449 a 0.519. Tercero, la abstención: una banda fija de más o menos cinco centésimas alrededor del umbral escalaría el 54.70 por ciento de los casos, algo inviable frente a una capacidad humana del 10 por ciento. Y la responsabilidad se reparte: Responsibility en el proveedor y el equipo de datos, Accountability en el profesional y el comité, y Liability en la institución. A la izquierda, la demo con la decisión registrada.

_125 palabras · ≈ 52 s_

## Diapositiva 8

Este es el mapa de riesgos, con probabilidad por impacto: es un juicio del autor, no un cálculo. Cuanto más oscura la celda, mayor el riesgo. Los críticos son: la discriminación por edad y sexo, la revisión superficial, donde el profesional solo firma lo que dice la máquina, y el uso por aseguradoras. Este último es redlining digital: un puntaje que reconstruye la raza podría servir para fijar primas. Los altos son: la reidentificación, la deriva de datos al cambiar de hospital y la influencia opaca del pagador. Para Bolivia el riesgo crece. Según NCD-RisC, cerca de una de cada seis personas adultas vive con diabetes, y hasta donde alcanza esta revisión no existe una ley integral de datos comparable al RGPD. Además, los datos de entrenamiento son de otro país y otra época.

_134 palabras · ≈ 55 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? Comparé técnicas antes, durante y después del entrenamiento, con atributos agrupados; por eso estas cifras no se comparan con las brechas de la diapositiva cuatro. Para la edad, la reponderación baja Delta TPR de 0.064 a 0.041 y la exactitud balanceada sube de 0.625 a 0.630. CorrelationRemover y los umbrales por grupo logran brechas menores en algún atributo, pero usan el atributo sensible al decidir: dos pacientes idénticos reciben trato distinto por su grupo. La reponderación no lo hace, y por eso es la preferida. Pero cuidado: los intervalos al noventa y cinco por ciento se solapan con la línea base, de 0.021 a 0.156. La mejora no es estadísticamente distinguible.

_115 palabras · ≈ 48 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. Podría desplegarse de forma condicionada, solo como apoyo a la decisión y nunca como decisión automática. Las condiciones son siete y todas verificables. Primero, supervisión humana con capacidad acotada y autoridad real de anulación. Segundo, reponderación sin usar el atributo sensible, con umbral documentado. Tercero, calibración verificada. Cuarto, validación local prospectiva en población boliviana. Quinto, auditoría periódica de equidad y de deriva, con detector fuera de distribución. Sexto, trazabilidad de cada sugerencia. Y séptimo, prohibición contractual de que una aseguradora use el puntaje para fijar primas. Si alguna falla, no se despliega.

_102 palabras · ≈ 42 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir desigualmente los falsos negativos, y que una explicación plausible puede esconder una variable socioeconómica. Todo lo que mostré es reproducible: el código, los datos y cada cifra de estas diapositivas salen del repositorio abierto que ven en pantalla, y el artículo usa las mismas cifras. Abajo dejo las cinco referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Clore y colaboradores y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.

_97 palabras · ≈ 40 s_

**Total: 1285 palabras · ≈ 8.9 min**
