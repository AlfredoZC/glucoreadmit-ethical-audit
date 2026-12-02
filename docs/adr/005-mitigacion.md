# ADR 005: Mitigación en tres niveles

Estado: aceptada · Fecha: 2026-12-01

## Contexto
El curso presenta la mitigación a nivel de datos, de modelo y de post-procesamiento.

## Decisión
Pre-procesamiento (reweighing de Kamiran y Calders, CorrelationRemover), en el entrenamiento (ExponentiatedGradient con EqualizedOdds) y post-procesamiento (ThresholdOptimizer con paridad de TPR y objetivo balanced_accuracy). Se comparan en un frente de Pareto exactitud–equidad.

## Alternativas descartadas
Una sola técnica (no muestra el trade-off); AIF360 como librería principal (poco mantenida; solo se replica el reweighing).

## Consecuencias
El post-procesamiento usa la raza en la decisión: se discute su legitimidad ética y legal.
