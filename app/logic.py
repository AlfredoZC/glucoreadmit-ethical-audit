"""Pure logic for the GlucoReadmit demo (no Streamlit): risk level, SHAP drivers, audit log."""
from __future__ import annotations

import csv
import hashlib
from datetime import datetime
from pathlib import Path

import numpy as np

from readmit_audit.config import SENSITIVE
from readmit_audit.explain import es_label

ACCEPT = "Aceptar sugerencia"
OVERRIDE = "Anular sugerencia"
SUGGEST = "Sugerir seguimiento post-alta"
NO_SUGGEST = "Sin seguimiento adicional sugerido"

AUDIT_COLUMNS = ["timestamp", "profesional", "encounter", "prob", "sugerencia", "decision", "motivo", "model_version"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_SENSITIVE = set(SENSITIVE) | {"age_mid"}


def risk_level(prob: float, threshold: float, in_review_zone: bool) -> str:
    if prob >= threshold:
        return "Alto"
    return "Moderado" if in_review_zone else "Bajo"


def suggestion(prob: float, threshold: float) -> str:
    return SUGGEST if prob >= threshold else NO_SUGGEST


def top_drivers(contrib, k: int = 5) -> list[dict]:
    """Top-k original features by |SHAP| (log-odds), Spanish label and direction. Sensitive attributes excluded."""
    items = [(f, float(v)) for f, v in contrib.items() if f not in _SENSITIVE]
    items.sort(key=lambda t: abs(t[1]), reverse=True)
    return [{"feature": f, "label": es_label(f), "shap": v, "direction": "aumenta" if v > 0 else "reduce"}
            for f, v in items[:k]]


def validate_decision(decision: str, reason: str, professional: str) -> list[str]:
    errors = []
    if not (professional or "").strip():
        errors.append("Ingresa el nombre del profesional.")
    if decision not in (ACCEPT, OVERRIDE):
        errors.append("Elige una decisión: aceptar o anular la sugerencia.")
    elif decision == OVERRIDE and not (reason or "").strip():
        errors.append("Al anular la sugerencia el motivo es obligatorio.")
    return errors


def _safe_cell(text: str) -> str:
    text = (text or "").strip()
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


def build_audit_record(professional: str, encounter, prob: float, suggestion: str, decision: str,
                       reason: str, model_version: str, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    return {
        "timestamp": now.replace(microsecond=0).isoformat(),
        "profesional": _safe_cell(professional),
        "encounter": str(encounter),
        "prob": f"{prob:.4f}",
        "sugerencia": suggestion,
        "decision": decision,
        "motivo": _safe_cell(reason),
        "model_version": model_version,
    }


def append_audit_record(path: Path, record: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=AUDIT_COLUMNS)
        if new:
            w.writeheader()
        w.writerow(record)


def read_last(path: Path, n: int = 5) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows[::-1][:n]


def model_version(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def review_zone_mask(p, threshold: float, tiebreak=None, share: float = 0.10) -> np.ndarray:
    """Capacity-limited review zone: the `share` of cases closest to the threshold (same rule as
    readmit_audit.robustness.abstention_capped; isotonic ties are broken with `tiebreak`)."""
    p = np.asarray(p)
    dist = np.abs(p - threshold)
    tb = np.zeros(len(p)) if tiebreak is None else np.asarray(tiebreak)
    k = int(round(share * len(p)))
    mask = np.zeros(len(p), bool)
    mask[np.lexsort((tb, dist))[:k]] = True
    return mask


_DISCHARGE = {
    1: "Domicilio",
    2: "Otro hospital de agudos",
    3: "Centro de enfermería especializada",
    4: "Centro de cuidados intermedios",
    5: "Otro centro de cuidados",
    6: "Domicilio con atención domiciliaria",
    7: "Alta contra consejo médico",
    18: "Destino no informado",
    22: "Centro de rehabilitación",
    23: "Hospital de cuidados prolongados",
    25: "Destino no informado",
    28: "Hospital psiquiátrico",
}
_DIAGNOSIS = {
    "Circulatory": "Circulatorio", "Respiratory": "Respiratorio", "Digestive": "Digestivo",
    "Diabetes": "Diabetes", "Injury": "Traumatismos", "Musculoskeletal": "Musculoesquelético",
    "Genitourinary": "Genitourinario", "Neoplasms": "Neoplasias", "Other": "Otro",
}


def discharge_label(code) -> str:
    return _DISCHARGE.get(int(code), f"Otro destino (código {int(code)})")


def diagnosis_label(group: str) -> str:
    return _DIAGNOSIS.get(group, group)


def sex_label(gender: str) -> str:
    return {"Female": "Mujer", "Male": "Hombre"}.get(gender, "No informado")
