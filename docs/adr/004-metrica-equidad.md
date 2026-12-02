# ADR 004: Métrica de equidad prioritaria: tasa de falsos negativos (igualdad de oportunidades)

Estado: aceptada · Fecha: 2026-12-01

## Contexto
Por el teorema de imposibilidad no se pueden satisfacer a la vez paridad demográfica, igualdad de oportunidades y paridad de valor predictivo cuando las tasas base difieren.

## Decisión
Priorizar la paridad de la tasa de falsos negativos entre grupos: un falso negativo es un paciente que necesitaba seguimiento y no lo recibe. Se reportan además las tres métricas del curso, ΔTPR y ΔFPR (equalized odds) e intervalos de confianza por bootstrap.

## Alternativas descartadas
Paridad demográfica como principal (las tasas base de reingreso difieren realmente entre grupos de edad); paridad de valor predictivo (protege al decisor, no al paciente).

## Consecuencias
Puede aumentar los falsos positivos en algunos grupos; se reporta el costo.
