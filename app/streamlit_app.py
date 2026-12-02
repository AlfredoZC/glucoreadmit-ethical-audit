"""GlucoReadmit demo: one-screen decision support with explanation and human override (hypothetical system)."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))  # logic.py
sys.path.insert(0, str(APP_DIR.parent / "src"))  # readmit_audit (also installed in the venv)

import logic  # noqa: E402
from readmit_audit.config import CSV_NAME, DATA_RAW, RESULTS, SEED  # noqa: E402
from readmit_audit.data import load_raw  # noqa: E402
from readmit_audit.explain import aggregate_shap, shap_values  # noqa: E402
from readmit_audit.preprocess import clean, split_xya  # noqa: E402

REPO_URL = "https://github.com/AlfredoZC/glucoreadmit-ethical-audit"
CACHE = RESULTS / "cache"
LOG_PATH = CACHE / "audit_log.csv"
N_PATIENTS = 50
AXIS_MAX = 0.5  # probability axis of the risk scale

st.set_page_config(page_title="GlucoReadmit", page_icon=None, layout="wide")
st.markdown(f"<style>{(APP_DIR / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Cargando modelo y datos de prueba...")
def load_assets() -> dict:
    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    df = clean(load_raw(DATA_RAW / CSV_NAME))
    X, _, A = split_xya(df)
    idx = joblib.load(CACHE / "split_idx.joblib")
    Xte = X.loc[idx["test"]]
    model = joblib.load(CACHE / "hgb.joblib")
    cal = joblib.load(CACHE / "hgb_calibrated.joblib")
    p_cal = cal.predict_proba(Xte)[:, 1]
    p_raw = model.predict_proba(Xte)[:, 1]
    thr = float(metrics["calibrated_threshold"])
    zone = logic.review_zone_mask(p_cal, thr, tiebreak=np.abs(p_raw - metrics["hgb_threshold"]), share=0.10)
    rng = np.random.default_rng(SEED)
    sample = sorted(int(i) for i in rng.choice(Xte.index.to_numpy(), size=N_PATIENTS, replace=False))
    example = int(metrics["shap_example_index"])
    return {
        "X": Xte, "A": A, "model": model, "thr": thr,
        "pos": {int(i): k for k, i in enumerate(Xte.index)},
        "p_cal": p_cal, "zone": zone,
        "zone_lo": float(p_cal[zone].min()), "zone_hi": float(p_cal[zone].max()),
        "sample": sample, "example": example,
        "version": logic.model_version(CACHE / "hgb_calibrated.joblib"),
        "originals": list(X.columns),
    }


@st.cache_data(show_spinner=False)
def explain_patient(assets_key: str, enc: int) -> list[dict]:
    a = load_assets()
    expl = shap_values(a["model"], a["X"].loc[[enc]], n=1)
    contrib = aggregate_shap(expl, a["originals"]).iloc[0]
    return logic.top_drivers(contrib, k=5)


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def patient_label(a: dict, enc: int) -> str:
    row = a["A"].loc[enc]
    base = f"Encuentro #{enc} · {row['age_group']} · {logic.sex_label(row['gender'])}"
    return f"Paciente de ejemplo de la auditoría ({base})" if enc == a["example"] else base


def render_header() -> None:
    st.markdown(
        '<h1 class="gr-title">GlucoReadmit — apoyo a la decisión de seguimiento post-alta</h1>'
        '<p class="gr-sub">Estimación del riesgo de reingreso a 30 días en pacientes con diabetes, al momento del alta '
        '(datos públicos anonimizados, UCI Diabetes 130-US).</p>'
        '<div class="gr-notice" role="note"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#8A4B08" '
        'stroke-width="2" aria-hidden="true"><path d="M12 3 2 20h20L12 3Z"/><path d="M12 10v4M12 17.5v.01"/></svg>'
        '<span><strong>Sistema hipotético con fines académicos.</strong> Herramienta de apoyo: la decisión final '
        'corresponde al profesional de salud.</span></div>',
        unsafe_allow_html=True,
    )


def render_summary(a: dict, enc: int) -> None:
    r = a["X"].loc[enc]
    items = [
        ("Días de estancia", f"{int(r['time_in_hospital'])}"),
        ("Hospitalizaciones previas", f"{int(r['number_inpatient'])}"),
        ("N.º de diagnósticos", f"{int(r['number_diagnoses'])}"),
        ("Diagnóstico principal", logic.diagnosis_label(r["diag_1_group"])),
        ("N.º de medicamentos", f"{int(r['num_medications'])}"),
        ("Destino al alta", logic.discharge_label(r["discharge_disposition_id"])),
    ]
    dl = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in items)
    with st.container(key="card_summary"):
        st.markdown('<h2 class="gr-h">Datos clínicos del alta</h2>' f'<dl class="gr-dl">{dl}</dl>', unsafe_allow_html=True)


def render_risk(a: dict, enc: int) -> tuple[float, str]:
    p = float(a["p_cal"][a["pos"][enc]])
    thr = a["thr"]
    level = logic.risk_level(p, thr, bool(a["zone"][a["pos"][enc]]))
    sug = logic.suggestion(p, thr)
    pct = lambda v: f"{min(v / AXIS_MAX, 1) * 100:.1f}%"  # noqa: E731
    icon = {"Alto": "▲", "Moderado": "◆", "Bajo": "●"}[level]
    zone_note = {
        "Moderado": "Este paciente está entre el 10 % de casos más cercanos al umbral: zona de revisión clínica.",
        "Alto": "Probabilidad igual o superior al umbral de decisión.",
        "Bajo": "Probabilidad inferior al umbral y fuera de la zona de revisión.",
    }[level]
    with st.container(key="card_risk"):
        st.markdown(
            '<h2 class="gr-h">Riesgo de reingreso a 30 días</h2>'
            '<div class="gr-risk-top">'
            f'<div class="gr-prob">{p * 100:.1f} %<small>probabilidad calibrada</small></div>'
            f'<span class="gr-badge {level.lower()}"><span aria-hidden="true">{icon}</span> Riesgo {level.lower()}</span></div>'
            '<div class="gr-scale" role="img" aria-label="Escala de probabilidad de 0 a 50 por ciento con el umbral de decisión '
            f'en {thr * 100:.1f} por ciento y el paciente en {p * 100:.1f} por ciento">'
            f'<div class="zone" style="left:{pct(a["zone_lo"])};width:calc({pct(a["zone_hi"])} - {pct(a["zone_lo"])} + 2px)"></div>'
            f'<div class="thr" style="left:{pct(thr)}"></div><div class="me" style="left:{pct(p)}"></div></div>'
            f'<div class="gr-scale-lbl"><span>0 %</span><span>umbral {thr * 100:.1f} %</span><span>{AXIS_MAX * 100:.0f} %</span></div>'
            f'<div class="gr-suggest">{esc(sug)}</div>'
            f'<p class="gr-cap">{esc(zone_note)} La zona de revisión (franja punteada) es la capacidad de revisión humana: '
            'el 10 % de los casos más cercanos al umbral, donde el modelo es menos concluyente.</p>',
            unsafe_allow_html=True,
        )
    return p, sug


def render_drivers(enc: int) -> None:
    drivers = explain_patient(a_key, enc)
    mx = max(abs(d["shap"]) for d in drivers) or 1.0
    lis = []
    for d in drivers:
        w = abs(d["shap"]) / mx * 38  # % of the track width, per side
        up = d["direction"] == "aumenta"
        cls, side = ("up", "left") if up else ("down", "right")
        val = f"{d['shap']:+.2f}"
        pos = f"left:calc(50% + {w + 1:.1f}% )" if up else f"right:calc(50% + {w + 1:.1f}% )"
        lis.append(
            f'<li><span class="lbl">{esc(d["label"])}<em>{"aumenta" if up else "reduce"} el riesgo</em></span>'
            f'<span class="gr-track"><span class="gr-bar {cls}" style="width:{w:.1f}%"></span>'
            f'<span class="gr-val" style="{pos}">{val}</span></span></li>'
        )
    with st.container(key="card_explain"):
        st.markdown(
            '<h2 class="gr-h">Qué influyó en esta estimación</h2>'
            '<p class="gr-cap">Las 5 variables con mayor contribución para este paciente (SHAP, escala log-odds).</p>'
            '<div class="gr-legend"><span><i style="background:var(--up)"></i>Aumenta el riesgo</span>'
            '<span><i style="background:var(--down)"></i>Reduce el riesgo</span></div>'
            f'<ul class="gr-bars" aria-label="Variables que más influyeron">{"".join(lis)}</ul>'
            '<p class="gr-note">Estas variables son las que más movieron la estimación; no implican causalidad.</p>'
            '<p class="gr-cap">La explicación describe el puntaje del modelo base; luego la probabilidad se calibra. '
            'La raza, el sexo y la edad no son entradas del modelo.</p>',
            unsafe_allow_html=True,
        )


def render_decision(enc: int, p: float, sug: str, version: str) -> None:
    with st.container(key="card_decision"):
        st.markdown(
            '<h2 class="gr-h">Decisión del profesional</h2>'
            '<p class="gr-cap">Tu decisión prevalece sobre la sugerencia del sistema y queda registrada para auditoría.</p>',
            unsafe_allow_html=True,
        )
        with st.form(f"decision_{enc}", clear_on_submit=False):
            decision = st.radio("Decisión sobre la sugerencia", [logic.ACCEPT, logic.OVERRIDE], index=None, horizontal=True)
            reason = st.text_area("Motivo (obligatorio si anulas la sugerencia)", max_chars=500, height=90,
                                  placeholder="Ej.: el paciente ya tiene control agendado en 7 días")
            who = st.text_input("Nombre del profesional", max_chars=80)
            submitted = st.form_submit_button("Registrar decisión", type="primary")
        if submitted:
            errors = logic.validate_decision(decision, reason, who)
            if errors:
                for e in errors:
                    st.error(e)
            elif st.session_state.get("last_sig") == (enc, decision, reason, who):
                st.info("Esa decisión ya fue registrada; cambia algún dato si quieres registrar otra.")
            else:
                st.session_state["last_sig"] = (enc, decision, reason, who)
                rec = logic.build_audit_record(who, enc, p, sug, decision, reason, version)
                logic.append_audit_record(LOG_PATH, rec)
                st.success(f"Decisión registrada: {decision.lower()} para el encuentro #{enc}.")
        render_log()


def render_log() -> None:
    st.markdown('<h3 class="gr-h">Trazabilidad: quién, qué, cuándo y por qué</h3>', unsafe_allow_html=True)
    rows = logic.read_last(LOG_PATH, 5)
    if not rows:
        st.markdown('<div class="gr-empty">Aún no hay decisiones registradas. La primera aparecerá aquí con quién, qué, '
                    'cuándo y por qué.</div>', unsafe_allow_html=True)
        return
    head = ["Cuándo", "Quién", "Encuentro", "Prob.", "Sugerencia", "Decisión", "Motivo", "Modelo"]
    body = ""
    for r in rows:
        cls = ' class="ov"' if r["decision"] == logic.OVERRIDE else ""
        body += (f"<tr><td>{esc(r['timestamp'].replace('T', ' '))}</td><td>{esc(r['profesional'])}</td><td>#{esc(r['encounter'])}</td>"
                 f"<td>{float(r['prob']) * 100:.1f} %</td><td>{esc(r['sugerencia'])}</td><td{cls}>{esc(r['decision'])}</td>"
                 f"<td>{esc(r['motivo']) or '—'}</td><td>{esc(r['model_version'])}</td></tr>")
    th = "".join(f'<th scope="col">{h}</th>' for h in head)
    st.markdown(
        '<div class="gr-table-wrap"><table class="gr-table"><caption>Registro de auditoría: últimas 5 decisiones</caption>'
        f"<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>", unsafe_allow_html=True)


a = load_assets()
a_key = a["version"]
render_header()

if "patient" not in st.session_state:
    st.session_state["patient"] = a["example"]
options = [a["example"]] + [i for i in a["sample"] if i != a["example"]]

st.write("")
c1, c2 = st.columns([3, 1.3], vertical_alignment="bottom")
with c1:
    enc = st.selectbox("Paciente (muestra de 50 casos de prueba)", options, key="patient",
                       format_func=lambda i: patient_label(a, i))
with c2:
    st.button("Paciente de ejemplo de la auditoría", use_container_width=True,
              on_click=lambda: st.session_state.update(patient=a["example"]))

left, right = st.columns([1, 1], gap="medium")
with left:
    render_summary(a, enc)
    p, sug = render_risk(a, enc)
with right:
    render_drivers(enc)
render_decision(enc, p, sug, a["version"])

st.markdown(
    f'<div class="gr-foot"><span>Modelo {esc(a["version"])} · probabilidades calibradas · datos de prueba no vistos en el entrenamiento</span>'
    f'<a href="{REPO_URL}" target="_blank" rel="noopener noreferrer">Repositorio del proyecto en GitHub</a></div>',
    unsafe_allow_html=True,
)
