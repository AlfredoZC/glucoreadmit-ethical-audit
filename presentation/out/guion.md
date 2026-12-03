# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de 99 340 encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_117 palabras · ≈ 48 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Al firmarse el alta mostraría al profesional la probabilidad calibrada de reingreso a 30 días, y el profesional confirmaría o anularía la sugerencia, con motivo. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan, con una capacidad supuesta del proyecto, no medida en un hospital. En cuanto al nivel de riesgo, el Reglamento europeo de inteligencia artificial no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias; no rige en Bolivia, pero lo uso como estándar de referencia y, por su efecto en la salud, lo trato como de alto riesgo. En el marco del curso, una diagnosis médica es crítica: supervisión humana, HITL, y explicabilidad, XAI.

_128 palabras · ≈ 53 s_

## Diapositiva 3

Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente es quien asume el falso negativo. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Falta el nivel socioeconómico y la etiqueta solo ve reingresos en la misma red: quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses, de 1999 a 2008, y sus categorías raciales no representan a los grupos protegidos en Bolivia.

_111 palabras · ≈ 46 s_

## Diapositiva 4

Aquí está el hallazgo central de fairness. Cada punto es la tasa de falsos negativos de un grupo con muestra suficiente; la línea punteada es la global, 0.366. Con el umbral auditado, el hallazgo robusto es por sexo: FNR de 0.409 en hombres y 0.332 en mujeres, con una diferencia pareada por paciente de 0.077, intervalo de 0.020 a 0.128. Pero el grupo perjudicado cambia con el punto de operación: con la capacidad supuesta, la FNR es 0.771 en hombres y 0.741 en mujeres, con intervalos que incluyen la global, 0.754; ahí la diferencia por sexo no se distingue, y es el tramo de ochenta a noventa años, con 0.823, el que supera la global. La brecha por edad, Delta TPR de 0.284, viene de un tramo pequeño, de veinte a treinta años, con FNR de 0.151: con el umbral auditado no hay desventaja demostrada para los mayores. La racial, 0.121, es frágil.

_153 palabras · ≈ 63 s_

## Diapositiva 5

El sistema nunca recibe la raza: es fairness through unawareness. Pero la raza no está en X y, aun así, la probabilidad de la raza dado X es alta: las entradas la reconstruyen con un AUROC de 0.743. Aun quitando los cinco proxies principales, solo baja a 0.665. Retirar solo el pagador cuesta poca discriminación, con un AUROC de 0.675 frente a 0.679, y baja la fuga a 0.717: la ceguera no basta, pero quitar el pagador ayuda. A la derecha, el caso de Obermeyer, con datos sintéticos: cuando la etiqueta es el costo, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad llegan al 25.00 %. La etiqueta también discrimina.

_119 palabras · ≈ 49 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de 0.264 para la primera. Pero plausibilidad no es fidelidad: en la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia, aunque el pagador es intermedio en SHAP. En privacidad, con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único en la muestra: eso no mide la probabilidad de reidentificación, pero desidentificar no la impide. La buena noticia: el ataque de inferencia de membresía queda en 0.506, el azar.

_107 palabras · ≈ 44 s_

## Diapositiva 7

Un humano en el circuito solo funciona si puede hacer su trabajo. A la izquierda, la demo del repositorio: su panel de decisión es funcionalidad de la demo, no una revisión que esté funcionando en un hospital. Primero, una banda fija de escalamiento enviaría a un humano el 54.70 por ciento de los casos, inviable frente a una capacidad supuesta del 10 por ciento. Segundo, la ilusión de certeza: con entradas numéricas triplicadas, la probabilidad calibrada media pasa de 0.113 a 0.159 y el detector solo señala el 21.80 por ciento: el modelo no avisa de que la entrada es anómala; no es un aumento de la confianza. Tercero, evasión: cambiar en una unidad un solo conteo editable desmarca al 32.85 por ciento de los marcados. Y la responsabilidad: Responsibility, del proveedor; Accountability, del profesional y de la institución que despliega; y Liability, según el derecho de daños aplicable.

_149 palabras · ≈ 62 s_

## Diapositiva 8

Por cada mil altas habría 114 reingresos. Con el umbral de Youden el sistema marca a 413, detecta 72 y pierde 42, pero pide 313 llamadas más que la capacidad supuesta de 100. Con esa capacidad supuesta, que es un supuesto del proyecto y no un dato de hospital, detecta solo 28 de 114 reingresos, pierde 86 y hace 3.57 llamadas por reingreso detectado: pierde la mayoría. A la derecha, la matriz califica cada riesgo por probabilidad e impacto, con una escala explícita; son críticos cuatro: la transferencia sin validar, la discriminación indirecta, la supervisión inviable y el uso por aseguradoras, que sería redlining digital. En Bolivia, según NCD-RisC, una de cada seis personas adultas vive con diabetes y no hay una ley integral de datos comparable al RGPD.

_129 palabras · ≈ 53 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? Comparé técnicas con atributos agrupados; por eso estas cifras no se comparan con las de la diapositiva cuatro. La reponderación reduce la brecha por edad, de 0.064 a 0.041, sin perder exactitud. En raza también la reduce, pero marca a más de la mitad de las altas. Los umbrales por grupo y CorrelationRemover logran brechas menores, pero usan el atributo sensible al decidir: dos pacientes clínicamente idénticos reciben trato distinto; y los umbrales por grupo y el gradiente exponenciado deciden además con un sorteo. Todos los intervalos se superponen con la línea base, por ejemplo de 0.021 a 0.156 en edad: ninguna mitigación es concluyente.  La mitigación de fondo es redefinir la etiqueta.

_117 palabras · ≈ 48 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. La alternativa es un piloto en dos fases, siempre como apoyo a la decisión: una fase silenciosa, que calcula sin mostrar sugerencias, y una fase asistida. Los umbrales son criterio del autor, a fijar con el hospital. Hoy no se cumplen cuatro: equidad; calibración; capacidad, con 413 marcados frente a 100 llamadas supuestas por cada mil altas; y robustez, con 15.12 por ciento de decisiones que cambian con ruido y 32.85 por ciento con evasión. Dos están por verificar, la validación local y la supervisión; dos son parciales, privacidad y trazabilidad; y dos pendientes, la vía de reclamación y la prohibición contractual del uso por aseguradoras. Si una condición exigida deja de cumplirse, el piloto vuelve a la fase silenciosa.

_130 palabras · ≈ 54 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que afectan más a los hombres; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. Todo lo que mostré es reproducible: el código, los datos y cada cifra salen del repositorio abierto, y el material suplementario está enlazado en pantalla. Abajo dejo las referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Clore y colaboradores y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.

_111 palabras · ≈ 46 s_

**Total: 1371 palabras · ≈ 9.5 min**
