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
