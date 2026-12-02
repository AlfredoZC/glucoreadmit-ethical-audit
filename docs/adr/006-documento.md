# ADR 006: Artículo en Word generado por código con citas Zotero

Estado: aceptada · Fecha: 2026-12-01

## Contexto
La plantilla de la revista exige Word, APA 7 y citas con Zotero; el autor no tiene Word activado. Un agente evaluador revisa enlaces y coherencia de cifras.

## Decisión
Generar el .docx con python-docx sobre la estructura de la plantilla: tablas editables, ecuaciones OMML y citas como campos Zotero (ADDIN ZOTERO_ITEM con los datos embebidos). Todas las cifras se leen de results/metrics.json y de las tablas CSV, y un verificador comprueba enlaces y coherencia.

## Alternativas descartadas
LaTeX (no cumple 'Word de referencia'); escribir el Word a mano (riesgo de cifras inconsistentes).

## Consecuencias
Quien abra el documento con Zotero puede actualizar las citas; sin Zotero se ven como texto APA normal.
