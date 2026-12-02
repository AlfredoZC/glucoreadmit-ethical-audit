# ADR 007: Presentación de 10 minutos y demo en Streamlit

Estado: aceptada · Fecha: 2026-12-01

## Contexto
La exposición dura como máximo 10 minutos y el sistema debe verse funcionando.

## Decisión
PowerPoint de 10 u 11 diapositivas con el mismo relato y las mismas figuras del artículo, más una demo de una pantalla en Streamlit: riesgo del paciente, explicación SHAP y botón del médico para aceptar o anular la sugerencia.

## Alternativas descartadas
Solo diapositivas (no muestra la supervisión humana en acción); interfaz web completa (no cabe en el plazo).

## Consecuencias
La demo usa los modelos guardados por el pipeline.
