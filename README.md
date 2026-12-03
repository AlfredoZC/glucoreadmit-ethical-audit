# GlucoReadmit — auditoría ética

Modelo (hipotético) de predicción de reingreso hospitalario a 30 días en pacientes diabéticos
(UCI *Diabetes 130-US hospitals*), que se audita después en equidad, SHAP, privacidad y mitigación.

## Entregables

| Entregable | Archivo |
|---|---|
| Artículo (Word, formato Revista 3i) | [`entregables/articulo.docx`](entregables/articulo.docx) |
| Artículo (PDF) | [`entregables/articulo.pdf`](entregables/articulo.pdf) |
| Presentación (11 diapositivas, notas del orador incluidas) | [`entregables/presentacion.pptx`](entregables/presentacion.pptx) |
| Guion de la exposición (unos 9 minutos) | [`entregables/guion.md`](entregables/guion.md) |
| Material suplementario (Tablas S1 a S29) | [`MATERIAL_SUPLEMENTARIO.md`](MATERIAL_SUPLEMENTARIO.md) |
| Ficha de modelo | [`MODEL_CARD.md`](MODEL_CARD.md) |
| Código de la auditoría | [`src/readmit_audit/`](src/readmit_audit), [`scripts/run_all.py`](scripts/run_all.py), [`tests/`](tests) |
| Resultados (cifras, tablas y figuras del artículo) | [`results/metrics.json`](results/metrics.json), [`results/tables/`](results/tables), [`results/figures/`](results/figures) |
| Demo de apoyo a la decisión | [`app/`](app) (capturas en [`app/screenshots/`](app/screenshots)) |
| Decisiones de diseño | [`docs/adr/`](docs/adr) |

Todas las cifras del artículo, del suplemento y de la presentación se insertan desde `results/` mediante
marcadores, y los verificadores de `paper/checks/` comprueban que coinciden.

## Demo
Requiere haber corrido la auditoría una vez (crea los modelos en `results/cache/`, no versionado):
```bash
.venv/Scripts/python.exe -X utf8 scripts/run_all.py
uv pip install --python .venv/Scripts/python.exe -e ".[app]"
.venv/Scripts/python.exe -m streamlit run app/streamlit_app.py   # solo en 127.0.0.1
```

## Instalación
```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
```
Los datos se descargan solos a `data/raw/` (no versionado) la primera vez que se cargan.

## Pruebas
```bash
.venv/Scripts/python.exe -X utf8 -m pytest
```

La prueba de humo de extremo a extremo (`slow`, al 5 % de los datos, en un directorio temporal) se
omite con `-m "not slow"`.

## Correr toda la auditoría
```bash
.venv/Scripts/python.exe -X utf8 scripts/run_all.py            # corrida completa -> results/
.venv/Scripts/python.exe -X utf8 scripts/run_all.py --sample-frac 0.05 --results-dir <tmp>   # humo
```
Ejecuta en orden preprocess, models, fairness, proxies, explain, privacy, robustness, mitigation,
obermeyer, extra_audit, capacity_audit, paired_audit y model_card; escribe `results/metrics.json` (con `generated_at` y versiones de las librerías), tablas
y figuras, e imprime una tabla de tiempos. Variables opcionales: `READMIT_RESULTS_DIR` y
`READMIT_DATA_RAW` redirigen resultados y datos crudos.

Experimento de sesgo de etiqueta (Obermeyer et al., 2019): `obermeyer.py` descarga
`data_new.csv` a `data/raw/` (ignorado por git; el repositorio origen no tiene licencia, así que
**no se versiona ni se redistribuye**).

## Manuscript build (paper/)
Two third-party files are not redistributed and must be supplied locally: the journal template `paper/template/guia.docx` and Microsoft's `paper/omml/MML2OMML.XSL` (installed with Office, e.g. `C:/Program Files/Microsoft Office/root/Office16/`).

Dependencies (already in `.venv`; otherwise `uv pip install --python .venv/Scripts/python.exe ".[paper]"`).

```
.venv/Scripts/python paper/build_docx.py paper/article.md paper/out/articulo.docx   # Word + Zotero fields
.venv/Scripts/python paper/checks/check_format.py paper/out/articulo.docx            # F1-F30 PASS/FAIL (needs LibreOffice)
.venv/Scripts/python paper/checks/check_coherence.py --docx paper/out/articulo.docx  # numbers vs results/
.venv/Scripts/python paper/checks/check_links.py paper/out/articulo.docx             # every URL opens
.venv/Scripts/python paper/build_supplement.py                                       # paper/supplement.md -> MATERIAL_SUPLEMENTARIO.md (+ .numbers.json)
.venv/Scripts/python paper/checks/check_coherence.py --supplement MATERIAL_SUPLEMENTARIO.md
.venv/Scripts/python paper/checks/check_links.py MATERIAL_SUPLEMENTARIO.md
.venv/Scripts/python -m pytest tests/test_check_links.py tests/test_build_docx.py tests/test_checks.py
```
Page limit: la guía de la revista indica 6 a 12 páginas; según el autor, el docente aceptó una extensión mayor. Límite interno: 18 páginas (`check_format.py --max-pages 18`; el valor por defecto del script es 16).
Tables accept an optional `widths_cm: [..]` in `tables.yaml` (otherwise columns are sized by content; ignored in the Markdown supplement).

References print the DOI link (`--link-policy doi`, default); `open_url` stored in `paper/references.json` is an alternative landing page that is not printed.
