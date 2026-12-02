# ADR 003: Modelos: regresión logística frente a gradient boosting

Estado: aceptada · Fecha: 2026-12-01

## Contexto
El material del curso plantea el trade-off precisión frente a interpretabilidad y recomienda modelos intrínsecos en decisiones críticas.

## Decisión
Entrenar regresión logística (caja de cristal) y HistGradientBoosting (caja negra), ambos con class_weight='balanced'; auditar el de mayor AUROC en validación y comparar ambos.

## Alternativas descartadas
Un solo modelo (no permite discutir el trade-off); redes neuronales (sin ganancia en datos tabulares, menos explicables); SMOTE (distorsiona grupos minoritarios).

## Consecuencias
El umbral se fija con el índice de Youden en validación.
