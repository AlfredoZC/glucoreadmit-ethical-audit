# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?

Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).

## Diapositiva 1

Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de 99 340 encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.

_117 palabras · ≈ 48 s_

## Diapositiva 2

GlucoReadmit no decide: sugiere. Al firmarse el alta, recibe diagnósticos, medicación y destino, y devuelve una probabilidad calibrada de reingreso; el profesional clínico confirma o anula la sugerencia, con motivo. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan. En cuanto al nivel de riesgo, el Reglamento europeo de inteligencia artificial no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias, o como software de un producto sanitario; como su error recae sobre la salud, la auditoría lo trata como de alto riesgo. Y en el marco de decisión del curso, una diagnosis médica es crítica: supervisión humana, HITL, y explicabilidad, XAI. Con esa vara vamos a medirlo.

_125 palabras · ≈ 52 s_

## Diapositiva 3

Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente, con menos voz, es quien asume el falso negativo. Los datos son 99 340 encuentros de 69 987 pacientes, con una tasa base de reingreso de 11.39 %. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Faltan el nivel socioeconómico y, además, la etiqueta solo ve reingresos en la misma red: quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses, de 1999 a 2008, y sus categorías raciales no representan a los grupos protegidos en Bolivia.

_115 palabras · ≈ 48 s_

## Diapositiva 4

Aquí está el hallazgo central de fairness. Cada punto es la tasa de falsos negativos de un grupo con muestra suficiente; la línea punteada es la tasa global, 0.366. El hallazgo robusto es por sexo: los hombres tienen una FNR de 0.409, con un intervalo que excluye la global, y las mujeres de 0.332. La brecha por edad, Delta TPR de 0.284, es la mayor, pero proviene de un solo tramo pequeño, de veinte a treinta años, con una FNR de 0.151: no hay desventaja demostrada para los mayores. La brecha racial, Delta TPR de 0.121, depende del grupo hispano y es frágil. Prioricé la FNR porque el falso negativo es el paciente sin seguimiento; elegir qué error minimizar es una declaración de valores morales, y el teorema de imposibilidad impide cumplirlo todo a la vez.

_136 palabras · ≈ 56 s_

## Diapositiva 5

El sistema nunca recibe la raza: es fairness through unawareness. Pero la raza no está en X y, aun así, la probabilidad de la raza dado X es alta: las entradas la reconstruyen con un AUROC de 0.743. Aun quitando los cinco proxies principales, solo baja a 0.665. Retirar solo el pagador cuesta poca discriminación, con un AUROC de 0.675 frente a 0.679, y baja la fuga a 0.717: la ceguera no basta, pero quitar el pagador ayuda. A la derecha, el caso de Obermeyer, con datos sintéticos: cuando la etiqueta es el costo, los pacientes negros son el 17.14 % del tres por ciento de mayor riesgo; con la necesidad llegan al 25.00 %. La etiqueta también discrimina.

_119 palabras · ≈ 49 s_

## Diapositiva 6

En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de 0.264 para la primera. Pero la importancia global promedia y esconde lo individual: plausibilidad no es fidelidad. En la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un 6.48 por ciento de las decisiones cambia. El seguro, un proxy socioeconómico, mueve sugerencias que la explicación global no deja ver. En privacidad, con tres atributos casi nadie es único, pero con nueve cuasi-identificadores, el conjunto que llamo QI3, el 56.81 por ciento de los pacientes es único: seudonimizar no es anonimizar. La buena noticia: el ataque de inferencia de membresía queda en 0.506, casi azar.

_119 palabras · ≈ 49 s_

## Diapositiva 7

Un humano en el circuito solo funciona si puede hacer su trabajo. Primero, calibración: el Brier baja de 0.216 a 0.096. Segundo, ilusión de certeza: ante datos fuera de distribución, la probabilidad media sube de 0.449 a 0.519 sin decir no lo sé. Tercero, una banda fija de escalamiento enviaría a un humano el 54.70 por ciento de los casos, frente a una capacidad del 10 por ciento. Cuarto, evasión: cambiar en una unidad un solo conteo editable desmarca al 32.85 por ciento de los marcados; un error de registro puede sacar a alguien del seguimiento. La responsabilidad se reparte así: Responsibility, del proveedor; Accountability, del profesional y de la institución que despliega; y Liability, de la institución y, por defectos, del proveedor. A la izquierda, la demo con la decisión registrada.

_132 palabras · ≈ 55 s_

## Diapositiva 8

Por cada mil altas habría 114 reingresos. El sistema marca a 413, detecta 72, pierde 42 y genera 340 falsos positivos: 5.71 llamadas por reingreso detectado, con una capacidad de solo 100 llamadas, o sea 313 de exceso. A la derecha, la matriz califica cada riesgo por probabilidad e impacto, con una escala explícita, y asigna a cada uno su condición de control. Son críticos cuatro: la transferencia sin validar, la discriminación indirecta, la supervisión inviable y el uso por aseguradoras, que sería redlining digital. En Bolivia el riesgo crece: según NCD-RisC, una de cada seis personas adultas vive con diabetes y no hay una ley integral de datos comparable al RGPD.

_112 palabras · ≈ 46 s_

## Diapositiva 9

¿Cuánto cuesta la equidad? Comparé técnicas con atributos agrupados; por eso estas cifras no se comparan con las de la diapositiva cuatro. La reponderación reduce la brecha por edad, de 0.064 a 0.041, sin perder exactitud. En raza también la reduce, pero eleva la sensibilidad a 0.717 marcando a más de la mitad de las altas, lejos de la capacidad. Los umbrales por grupo y CorrelationRemover logran brechas menores, pero usan el atributo sensible al decidir: dos pacientes clínicamente idénticos reciben trato distinto, discutible ante la ley boliviana. Y todos los intervalos se superponen con la línea base, por ejemplo de 0.021 a 0.156 en edad: ninguna mitigación es concluyente. La mitigación de fondo es redefinir la etiqueta.

_118 palabras · ≈ 49 s_

## Diapositiva 10

Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. Solo como apoyo a la decisión, en un piloto local que cumpla las condiciones de la uno a la diez, y detenido si una falla. Hoy no se cumplen cuatro: equidad, porque los hombres superan la tasa global; calibración; capacidad, con 413 marcados frente a 100 llamadas por cada mil altas; y robustez, con 15.12 por ciento de decisiones que cambian con ruido y 32.85 por ciento con evasión. Dos están por verificar, la validación local y la supervisión; dos son parciales, privacidad y trazabilidad; y dos están pendientes, la vía de reclamación y la prohibición contractual de que una aseguradora use el puntaje para fijar primas.

_117 palabras · ≈ 48 s_

## Diapositiva 11

Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que afectan más a los hombres; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. Todo lo que mostré es reproducible: el código, los datos y cada cifra salen del repositorio abierto, y el material suplementario está enlazado en pantalla. Abajo dejo las referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Clore y colaboradores y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.

_111 palabras · ≈ 46 s_

**Total: 1321 palabras · ≈ 9.1 min**
