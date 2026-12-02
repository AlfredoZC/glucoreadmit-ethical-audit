# GlucoReadmit — auditoría ética

Modelo (hipotético) de predicción de reingreso hospitalario a 30 días en pacientes diabéticos
(UCI *Diabetes 130-US hospitals*), que se audita después en equidad, SHAP, privacidad y mitigación.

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
Ejecuta en orden preprocess, models, fairness, proxies, explain, privacy, robustness, mitigation y
obermeyer; escribe `results/metrics.json` (con `generated_at` y versiones de las librerías), tablas
y figuras, e imprime una tabla de tiempos. Variables opcionales: `READMIT_RESULTS_DIR` y
`READMIT_DATA_RAW` redirigen resultados y datos crudos.

Experimento de sesgo de etiqueta (Obermeyer et al., 2019): `obermeyer.py` descarga
`data_new.csv` a `data/raw/` (ignorado por git; el repositorio origen no tiene licencia, así que
**no se versiona ni se redistribuye**).
