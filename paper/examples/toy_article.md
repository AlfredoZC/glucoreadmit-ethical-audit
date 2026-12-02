---
title_es: "Auditoría de equidad de un modelo de reingreso hospitalario en diabetes"
title_en: "Fairness audit of a hospital readmission model in diabetes"
title_pt: "Auditoria de equidade de um modelo de readmissão hospitalar em diabetes"
received: "03-12-2026"
author:
  name: "Autor de Prueba"
  career: "Ingeniería de Sistemas"
  faculty: "Facultad de Ingeniería"
  university: "Universidad Católica Boliviana San Pablo"
  city: "La Paz, Bolivia"
  orcid: "https://orcid.org/0000-0000-0000-0000"
  email: "autor@example.org"
abstract_es: "El objetivo fue realizar una auditoría de equidad de un modelo de reingreso hospitalario en diabetes. Se utilizó una base pública de encuentros clínicos y un modelo de aprendizaje automático evaluado por grupos. Los resultados indican diferencias en la tasa de falsos negativos entre grupos, que persisten tras la calibración. En conclusión, el modelo no debería desplegarse sin supervisión humana."
abstract_en: "The objective was to carry out a fairness audit of a hospital readmission model in diabetes. A public database of clinical encounters and a machine learning model evaluated by groups were used. The results indicate differences in the false negative rate between groups, which persist after calibration. In conclusion, the model should not be deployed without human oversight."
abstract_pt: "O objetivo foi realizar uma auditoria de equidade de um modelo de readmissão hospitalar em diabetes. Utilizou-se uma base pública de encontros clínicos e um modelo de aprendizado de máquina avaliado por grupos. Os resultados indicam diferenças na taxa de falsos negativos entre grupos, que persistem após a calibração. Em conclusão, o modelo não deve ser implantado sem supervisão humana."
keywords_es: [equidad, reingreso hospitalario, diabetes]
keywords_en: [fairness, hospital readmission, diabetes]
keywords_pt: [equidade, readmissão hospitalar, diabetes]
about_author: "Estudiante de la carrera de Ingeniería de Sistemas de la Universidad Católica Boliviana San Pablo, con formación en ciencia de datos y ética de la inteligencia artificial. Este texto de prueba sirve para validar el constructor del manuscrito y sus verificadores automáticos."
funding: "Con recursos propios."
interests: "Declara no tener ningún conflicto de intereses."
consent: "El estudio utilizó datos públicos desidentificados."
rights: "Copyright 2026 por Autor de Prueba. Este artículo se distribuye bajo la licencia Creative Commons Atribución 4.0 Internacional (CC BY 4.0)."
---

# Introducción

La diabetes es un problema de salud pública de alcance mundial [@ncdrisc2024]. El caso de @obermeyer2019 mostró que un algoritmo puede reproducir desigualdades, y otros trabajos lo confirman [@kleinberg2017; @chouldechova2017]. Este trabajo de curso de licenciatura audita un modelo de reingreso a 30 días con {{m:n_raw:int}} encuentros del conjunto de @clore2014.

# Metodología

Se entrenó un modelo de gradiente con {{m:n_train:int}} registros de entrenamiento y {{m:n_test:int}} de prueba, y se evaluó por grupos con {{m:counts_race.Asian:int}} casos asiáticos. La métrica de calibración se define en {{ref:brier}}.

{{eq:brier}}

# Resultados y discusión

## Desempeño global

La tasa de reingreso fue {{m:readmit_rate_clean:pct2}} y el AUROC en prueba fue {{m:hgb_test_auroc:f3}}, como muestra la {{ref:tab_perf}}. El umbral fue {{m:logreg_threshold:f2}}.

{{table:tab_perf}}

## Calibración

La {{ref:fig_cal}} muestra la calibración por decil, y la {{ref:tab_race}} resume los casos por grupo [@weerts2023; @lundberg2017; @chouldechova2017].

{{figure:fig_cal}}

{{table:tab_race}}

### Lectura de la tabla

Estos datos indican que el tamaño de muestra difiere mucho entre grupos.

# Conclusiones

El modelo discrimina de forma modesta y requiere supervisión humana [@obermeyer2019].
