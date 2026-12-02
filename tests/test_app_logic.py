"""Pure logic of the demo app (no Streamlit): risk level, SHAP drivers, override audit log."""
import csv
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import logic  # noqa: E402

THR = 0.12


def test_risk_level_alto_when_prob_reaches_calibrated_threshold():
    assert logic.risk_level(THR, THR, in_review_zone=False) == "Alto"
    assert logic.risk_level(0.40, THR, in_review_zone=True) == "Alto"


def test_risk_level_moderado_only_inside_review_zone_below_threshold():
    assert logic.risk_level(0.11, THR, in_review_zone=True) == "Moderado"
    assert logic.risk_level(0.02, THR, in_review_zone=False) == "Bajo"


def test_suggestion_follows_threshold_not_review_zone():
    assert logic.suggestion(0.30, THR) == "Sugerir seguimiento post-alta"
    assert logic.suggestion(0.11, THR) == "Sin seguimiento adicional sugerido"


def test_top_drivers_sorted_by_abs_shap_with_spanish_label_and_direction():
    contrib = pd.Series({"number_inpatient": 0.3, "time_in_hospital": -0.1, "payer_code": 0.02,
                         "diag_1_group": 0.15, "num_medications": -0.05, "insulin": 0.01})
    d = logic.top_drivers(contrib, k=5)
    assert [x["feature"] for x in d] == ["number_inpatient", "diag_1_group", "time_in_hospital",
                                         "num_medications", "payer_code"]
    assert d[0]["label"] == "Hospitalizaciones previas"
    assert d[0]["direction"] == "aumenta"
    assert d[2]["direction"] == "reduce"
    assert d[2]["shap"] == -0.1


def test_top_drivers_never_exposes_sensitive_attributes():
    contrib = pd.Series({"race": 9.0, "gender": 8.0, "age_group": 7.0, "number_inpatient": 0.1})
    assert [x["feature"] for x in logic.top_drivers(contrib, k=5)] == ["number_inpatient"]


def test_validate_decision_requires_reason_only_when_overriding():
    assert logic.validate_decision("Aceptar sugerencia", "", "Dra. Pérez") == []
    errs = logic.validate_decision("Anular sugerencia", "   ", "Dra. Pérez")
    assert errs and "motivo" in errs[0].lower()
    assert logic.validate_decision("Anular sugerencia", "Paciente ya tiene control agendado", "Dra. Pérez") == []


def test_validate_decision_requires_professional_name():
    errs = logic.validate_decision("Aceptar sugerencia", "", " ")
    assert errs and "profesional" in errs[0].lower()


def test_validate_decision_rejects_unknown_option():
    assert logic.validate_decision("Otra", "x", "Dr. X")


def test_build_record_has_who_what_when_why_and_result():
    now = datetime(2026, 12, 2, 10, 30, 0)
    r = logic.build_audit_record(professional=" Dra. Pérez ", encounter=12432, prob=0.17785, suggestion="Sugerir seguimiento post-alta",
                                 decision="Anular sugerencia", reason=" ya tiene cita ", model_version="abc123", now=now)
    assert list(r) == logic.AUDIT_COLUMNS
    assert r["timestamp"] == "2026-12-02T10:30:00"
    assert r["profesional"] == "Dra. Pérez"
    assert r["motivo"] == "ya tiene cita"
    assert r["prob"] == "0.1779"


def test_append_and_read_last_roundtrip_and_header_written_once(tmp_path):
    path = tmp_path / "audit_log.csv"
    for i in range(7):
        rec = logic.build_audit_record("Dr. X", i, 0.1, "Sin seguimiento adicional sugerido", "Aceptar sugerencia", "", "v1")
        logic.append_audit_record(path, rec)
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert len(rows) == 8 and rows[0] == logic.AUDIT_COLUMNS
    last = logic.read_last(path, 5)
    assert [r["encounter"] for r in last] == ["6", "5", "4", "3", "2"]  # newest first


def test_read_last_missing_file_returns_empty(tmp_path):
    assert logic.read_last(tmp_path / "nope.csv", 5) == []


def test_reason_is_neutralised_against_csv_formula_injection(tmp_path):
    rec = logic.build_audit_record("Dr. X", 1, 0.1, "s", "Anular sugerencia", "=HYPERLINK(\"http://x\")", "v1")
    assert not rec["motivo"].startswith("=")


def test_model_version_is_stable_hash_of_file(tmp_path):
    f = tmp_path / "m.joblib"
    f.write_bytes(b"abc")
    assert logic.model_version(f) == logic.model_version(f)
    f2 = tmp_path / "m2.joblib"
    f2.write_bytes(b"abd")
    assert logic.model_version(f) != logic.model_version(f2)
    assert len(logic.model_version(f)) == 12


def test_review_zone_marks_exact_share_closest_to_threshold_breaking_ties_with_raw_score():
    import numpy as np
    p = np.array([0.12, 0.12, 0.12, 0.12, 0.30, 0.02, 0.02, 0.02, 0.02, 0.02])  # step-wise (isotonic-like)
    raw = np.array([0.50, 0.49, 0.10, 0.30, 0.9, 0.0, 0.1, 0.2, 0.3, 0.4])
    mask = logic.review_zone_mask(p, 0.12, tiebreak=np.abs(raw - 0.47), share=0.2)
    assert mask.sum() == 2
    assert mask[0] and mask[1]  # tied at |p-thr|=0, closest raw scores win


def test_discharge_and_diagnosis_labels_in_spanish_with_fallback():
    assert logic.discharge_label(1) == "Domicilio"
    assert "99" in logic.discharge_label(99)
    assert logic.diagnosis_label("Circulatory") == "Circulatorio"
    assert logic.diagnosis_label("Zzz") == "Zzz"
    assert logic.sex_label("Female") == "Mujer"
