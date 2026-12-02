# ADR 001: Sistema auditado: GlucoReadmit (hipotético)

Estado: aceptada · Fecha: 2026-12-01

## Contexto
El curso pide auditar un sistema de IA real o hipotético. No hay acceso a modelos comerciales de reingreso ni a sus datos.

## Decisión
Construir GlucoReadmit: un score de riesgo de reingreso a 30 días calculado al alta de pacientes diabéticos, que **solo sugiere** seguimiento al personal clínico (supervisión humana en el ciclo).

## Alternativas descartadas
Auditar un sistema comercial real (sin acceso al modelo ni a los datos; auditoría solo documental).

## Consecuencias
La auditoría es reproducible y cuantitativa; la limitación es que el sistema no está desplegado.
