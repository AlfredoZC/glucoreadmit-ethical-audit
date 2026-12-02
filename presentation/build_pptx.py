"""Build presentation/out/presentacion.pptx (+ numbers manifest + guion.md) from results/.

Every result number shown on a slide or written in the notes goes through `Nums.m` / `Nums.c`,
which format it with the same rules as the article and record it in the manifest
(`presentacion.pptx.numbers.json`) so paper/checks/check_coherence.py can verify the file.

Run: .venv/Scripts/python -X utf8 presentation/build_pptx.py
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pandas as pd
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "paper"))
from checks.manifest import entry_for_csv, entry_for_metric, write_manifest  # noqa: E402
from render import format_metric, resolve_metric  # noqa: E402

OUT = REPO / "presentation" / "out"
FIG = REPO / "results" / "figures"
TAB = REPO / "results" / "tables"
METRICS = json.loads((REPO / "results" / "metrics.json").read_text(encoding="utf-8"))
REPO_URL = "https://github.com/AlfredoZC/glucoreadmit-ethical-audit"

# ---------------------------------------------------------------- design tokens
FONT = "Calibri"
BG, CARD, LINE = "F5F7FA", "FFFFFF", "D5DDE8"
INK, MUTED = "142033", "55657A"
ACCENT, ACCENT_TINT = "1B5EA6", "E1ECF8"
ALERT, ALERT_TINT = "B3341D", "FBE8E3"
W, H = 13.333, 7.5
MX = 0.6  # side margin
CW = W - 2 * MX


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- numbers
class Nums:
    def __init__(self) -> None:
        self.entries: list[dict] = []
        self._csv: dict[str, pd.DataFrame] = {}

    def m(self, key: str, fmt: str | None = "f3") -> str:
        v = resolve_metric(METRICS, key)
        t = format_metric(v, fmt)
        self.entries.append(entry_for_metric(key, fmt, float(v), t))
        return t

    def c(self, file: str, col: str, row: int, fmt: str = "f3") -> str:
        df = self._csv.setdefault(file, pd.read_csv(TAB / file))
        v = float(df[col].iloc[row])
        t = format_metric(v, fmt)
        self.entries.append(entry_for_csv(file, col, fmt, v, t))
        return t

    def sub(self, text: str) -> str:
        """Resolve {{m:key:fmt}} and {{c:file:col:row:fmt}} placeholders inside a string."""
        def rep(mo: re.Match) -> str:
            parts = mo.group(1).split(":")
            if parts[0] == "m":
                return self.m(parts[1], parts[2] if len(parts) > 2 else None)
            return self.c(parts[1], parts[2], int(parts[3]), parts[4])
        return re.sub(r"\{\{([^}]+)\}\}", rep, text)


N = Nums()
m, c = N.m, N.c


# ---------------------------------------------------------------- pptx helpers
def set_bg(slide, color: str) -> None:
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = rgb(color)


def style_run(run, size, color=INK, bold=False, italic=False) -> None:
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)


def text(slide, x, y, w, h, paras, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None, line_spacing=None, space_after=0):
    """paras: str | list of (str | list of (text, {opts}))."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        if line_spacing:
            para.line_spacing = line_spacing
        para.space_after = Pt(space_after)
        runs = [(p, {})] if isinstance(p, str) else p
        for t, o in runs:
            r = para.add_run()
            r.text = t
            style_run(r, o.get("size", size), o.get("color", color), o.get("bold", bold), o.get("italic", False))
    return tb


def box(slide, x, y, w, h, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, name=None,
        line_w=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        s.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.shadow.inherit = False
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
    return s


def label_in(shape, t, size=16, color=INK, bold=False, align=PP_ALIGN.CENTER):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.1)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = t
    style_run(r, size, color, bold)


def arrow(slide, x, y, w, h=0.4, color=MUTED):
    s = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    return s


def picture(slide, path: Path, x, y, w=None, h=None, name=None, alt=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)
    if name:
        pic.name = name
    if alt:
        pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def stat(slide, x, y, w, h, number, label, color=ACCENT, tint=CARD, num_size=40, label_size=16):
    box(slide, x, y, w, h, fill=tint, name="Tarjeta cifra")
    text(slide, x + 0.2, y + 0.12, w - 0.4, num_size / 72 * 1.25, number, size=num_size, bold=True, color=color,
         name="Cifra")
    text(slide, x + 0.2, y + 0.12 + num_size / 72 * 1.25 + 0.04, w - 0.4, h - num_size / 72 * 1.25 - 0.25, label,
         size=label_size, color=MUTED if tint == CARD else INK, name="Etiqueta cifra")


def hbars(slide, x, y, w, items, vmax, bar_h=0.3, gap=0.62, label_size=16, label_h=0.3):
    """items: (label, value, shown_text, color). Label above each bar, value to the right."""
    for i, (lab, val, shown, col) in enumerate(items):
        yy = y + i * gap
        text(slide, x, yy, w, label_h, lab, size=label_size, color=INK)
        track_w = w - 0.9
        box(slide, x, yy + label_h + 0.02, track_w, bar_h, fill="E9EEF5", line=None, shape=MSO_SHAPE.RECTANGLE)
        box(slide, x, yy + label_h + 0.02, max(0.05, track_w * val / vmax), bar_h, fill=col, line=None,
            shape=MSO_SHAPE.RECTANGLE)
        text(slide, x + track_w + 0.1, yy + label_h + 0.02, 0.8, bar_h, shown, size=16, bold=True, color=col,
             anchor=MSO_ANCHOR.MIDDLE)


def add_slide_number(slide, n_total: int) -> None:
    """Footer: deck name on the left, slide-number field (cached text empty) on the right."""
    text(slide, MX, 7.03, 8, 0.25, "Auditoría ética de GlucoReadmit · Zambrana Cruz", size=11, color=MUTED,
         name="Pie")
    tb = text(slide, W - MX - 1.0, 7.03, 1.0, 0.25, "", size=11, color=MUTED, align=PP_ALIGN.RIGHT,
              name="Número de diapositiva")
    p = tb.text_frame.paragraphs[0]._p
    ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    for r in p.findall(f"{{{ns}}}r"):
        p.remove(r)
    fld = etree.SubElement(p, f"{{{ns}}}fld", id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum")
    rpr = etree.SubElement(fld, f"{{{ns}}}rPr", lang="es-BO", sz="1100")
    fill = etree.SubElement(rpr, f"{{{ns}}}solidFill")
    etree.SubElement(fill, f"{{{ns}}}srgbClr", val=MUTED)
    etree.SubElement(rpr, f"{{{ns}}}latin", typeface=FONT)
    t = etree.SubElement(fld, f"{{{ns}}}t")
    t.text = ""
    end = p.find(f"{{{ns}}}endParaRPr")
    if end is not None:
        p.remove(end)
        p.append(end)


def new_slide(prs, title: str | None, notes: str):
    s = prs.slides.add_slide(prs.slide_layouts[5])  # "Title Only"
    set_bg(s, BG)
    t = s.shapes.title
    if title is None:
        t._element.getparent().remove(t._element)
    else:
        t.left, t.top, t.width, t.height = Inches(MX), Inches(0.4), Inches(CW), Inches(0.85)
        tf = t.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = title
        style_run(r, 34, INK, True)
    s.notes_slide.notes_text_frame.text = N.sub(notes)
    return s


# ---------------------------------------------------------------- slides
def s01(prs):
    s = new_slide(prs, None, NOTES[1])
    text(s, MX, 1.0, 6.6, 0.4, "AUDITORÍA ÉTICA DE UN SISTEMA DE IA", size=16, bold=True, color=ACCENT)
    text(s, MX, 1.55, 6.6, 2.4, "¿Desplegaríamos GlucoReadmit?", size=54, bold=True, color=INK,
         line_spacing=0.95, name="Título")
    text(s, MX, 4.1, 6.4, 1.0,
         "Predicción del reingreso a 30 días de pacientes con diabetes: qué falla, a quién y qué hacer.",
         size=20, color=MUTED)
    text(s, MX, 5.5, 6.6, 1.2, [
        [("Jose Alfredo Zambrana Cruz", {"bold": True, "size": 18})],
        "Ingeniería en Inteligencia Artificial · UCB Santa Cruz",
        "Aspectos éticos y sociales de la IA · 03-12-2026"], size=16, color=INK, space_after=2)
    # dot-grid motif: one dot per hundred encounters-like unit, ~ readmission base rate in alert color
    gx, gy, gw, gh = 7.9, 0.9, 4.85, 5.7
    box(s, gx, gy, gw, gh, fill=CARD, name="Panel puntos")
    n, d, gap = 10, 0.28, 0.1
    x0 = gx + (gw - (n * d + (n - 1) * gap)) / 2
    y0 = gy + 0.45
    for i in range(100):
        r_, c_ = divmod(i, n)
        hot = i in {3, 17, 22, 38, 41, 56, 64, 70, 79, 85, 93}
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x0 + c_ * (d + gap)), Inches(y0 + r_ * (d + gap)),
                                 Inches(d), Inches(d))
        dot.shadow.inherit = False
        dot.fill.solid()
        dot.fill.fore_color.rgb = rgb(ALERT if hot else "C9D6E6")
        dot.line.fill.background()
        dot.name = "Punto"
    text(s, gx + 0.35, gy + 4.35, gw - 0.7, 1.2, [
        [("Tasa base de reingreso: ", {}), (m("readmit_rate_clean", "pct2"), {"bold": True, "color": ALERT})],
        [("Cada punto, un encuentro; en rojo, los que reingresan.", {"size": 14, "color": MUTED})]],
        size=18, name="Pie del panel")
    return s


def s02(prs):
    s = new_slide(prs, "Un sistema que sugiere; el profesional decide", NOTES[2])
    y, h = 1.55, 1.7
    bw, gap = 3.55, 0.725
    steps = [("Datos al alta", "diagnósticos, medicación, destino", CARD, INK),
             ("GlucoReadmit", "probabilidad de reingreso a 30 días", ACCENT, "FFFFFF"),
             ("Profesional clínico", "acepta o anula la sugerencia", CARD, INK)]
    for i, (a, b, fill, fg) in enumerate(steps):
        x = MX + i * (bw + gap)
        sh = box(s, x, y, bw, h, fill=fill, line=LINE if fill == CARD else None, name=f"Paso {a}")
        text(s, x + 0.25, y + 0.3, bw - 0.5, 0.45, a, size=24, bold=True, color=fg)
        text(s, x + 0.25, y + 0.9, bw - 0.5, 0.7, b, size=17, color=fg if fill == ACCENT else MUTED)
        if i < 2:
            arrow(s, x + bw + 0.12, y + h / 2 - 0.2, gap - 0.24)
    text(s, MX, 3.6, CW, 0.4, "Objetivo: concentrar el seguimiento en quienes más lo necesitan.", size=20,
         color=INK, bold=True)
    cw = (CW - 0.3) / 2
    cards = [("Riesgo según el EU AI Act", "Alto riesgo: software médico y acceso a servicios de salud.", ALERT),
             ("Marco de decisión del curso", "Diagnosis médica = crítico, así que supervisión humana (HITL) y explicabilidad (XAI).",
              ALERT)]
    for i, (a, b, col) in enumerate(cards):
        x = MX + i * (cw + 0.3)
        box(s, x, 4.3, cw, 2.2, fill=ALERT_TINT, line=None, name="Tarjeta riesgo")
        text(s, x + 0.3, 4.55, cw - 0.6, 0.4, a, size=18, bold=True, color=col)
        text(s, x + 0.3, 5.1, cw - 0.6, 1.2, b, size=20, color=INK)
    return s


def s03(prs):
    s = new_slide(prs, "Datos amplios, pero sin nivel socioeconómico", NOTES[3])
    text(s, MX, 1.5, 7.0, 0.4, "Nueve actores; el paciente no participa en el diseño", size=18, bold=True, color=MUTED)
    actors = ["Hospitales proveedores", "Equipo de datos", "Desarrollador", "Proveedor del modelo", "Integrador",
              "Empresa", "Institución que despliega", "Profesional clínico", "Paciente"]
    cw, ch, g = 2.2, 1.35, 0.2
    for i, a in enumerate(actors):
        r_, c_ = divmod(i, 3)
        pat = a == "Paciente"
        sh = box(s, MX + c_ * (cw + g), 2.05 + r_ * (ch + g), cw, ch, fill=ALERT_TINT if pat else CARD,
                 line=ALERT if pat else LINE, name=f"Actor {a}", line_w=1.5 if pat else 1.0)
        label_in(sh, a, size=17, color=ALERT if pat else INK, bold=pat)
    x2 = 8.05
    sw = W - MX - x2
    stat(s, x2, 1.5, sw, 1.2, m("n_clean", "int"), "encuentros hospitalarios", num_size=36)
    stat(s, x2, 2.85, sw, 1.2, m("n_patients", "int"), "pacientes distintos", num_size=36)
    stat(s, x2, 4.2, sw, 1.2, m("readmit_rate_clean", "pct2"), "reingresa a 30 días (tasa base)", num_size=36)
    box(s, x2, 5.55, sw, 1.2, fill=ALERT_TINT, line=None, name="Alerta datos")
    text(s, x2 + 0.2, 5.65, sw - 0.4, 1.0, [
        [("Falta el nivel socioeconómico.", {"bold": True, "color": ALERT})],
        "Datos de salud: categoría sensible (art. 9 RGPD)."], size=16, anchor=MSO_ANCHOR.MIDDLE)
    return s


def s04(prs):
    s = new_slide(prs, "El error no se reparte por igual", NOTES[4])
    box(s, MX, 1.4, CW, 4.0, name="Panel figura")
    picture(s, FIG / "fnr_by_group.png", MX + 0.1, 1.5, w=CW - 0.2, name="Figura FNR por grupo",
            alt="Tasa de falsos negativos por raza, sexo y edad con intervalos de confianza")
    cw, g = 2.9, 0.17
    items = [("Edad", m("fair_age_delta_tpr"), m("fair_age_delta_fpr"), ALERT),
             ("Sexo", m("fair_gender_delta_tpr"), m("fair_gender_delta_fpr"), ACCENT),
             ("Raza", m("fair_race_delta_tpr"), m("fair_race_delta_fpr"), ACCENT)]
    for i, (a, tpr, fpr, col) in enumerate(items):
        x = MX + i * (cw + g)
        box(s, x, 5.55, cw, 1.3, name=f"Brecha {a}")
        text(s, x + 0.2, 5.65, cw - 0.4, 0.35, a, size=16, bold=True, color=MUTED)
        text(s, x + 0.2, 6.02, cw - 0.4, 0.45, [[("ΔTPR " + tpr, {"bold": True, "color": col, "size": 22})]])
        text(s, x + 0.2, 6.48, cw - 0.4, 0.3, "ΔFPR " + fpr, size=16, color=MUTED)
    x = MX + 3 * (cw + g)
    box(s, x, 5.55, cw, 1.3, fill=ALERT_TINT, line=None, name="Asimetría")
    text(s, x + 0.2, 5.65, cw - 0.4, 1.1, [
        [("El falso negativo", {"bold": True, "color": ALERT})],
        "es el paciente sin seguimiento."], size=17, anchor=MSO_ANCHOR.MIDDLE)
    return s


def s05(prs):
    s = new_slide(prs, "Ser ciego a la raza no evita la discriminación", NOTES[5])
    lw = 6.0
    box(s, MX, 1.5, lw, 5.3, name="Panel proxies")
    text(s, MX + 0.3, 1.7, lw - 0.6, 0.7, "Sin recibir la raza, las entradas la reconstruyen (AUROC)", size=18,
         bold=True, color=MUTED)
    text(s, MX + 0.3, 2.45, lw - 0.6, 1.0, m("race_leakage_auc"), size=60, bold=True, color=ALERT)
    text(s, MX + 0.3, 3.65, lw - 0.6, 0.8, [
        [("Sin los cinco proxies sigue en ", {}), (m("race_leakage_auc_without_top5"), {"bold": True})]], size=20)
    proxies = ["Especialidad médica", "Pagador (seguro)", "Tipo de admisión", "Origen de admisión",
               "Cantidad de diagnósticos"]
    cx, cy = MX + 0.3, 4.55
    pos = [(0, 0, 2.6), (2.75, 0, 2.35), (0, 0.62, 2.3), (2.45, 0.62, 2.65), (0, 1.24, 3.2)]
    for (dx, dy, wd), p in zip(pos, proxies):
        sh = box(s, cx + dx, cy + dy, wd, 0.5, fill=ACCENT_TINT, line=None, radius=0.5, name="Proxy")
        label_in(sh, p, size=16, color=ACCENT, bold=True)
    x2 = MX + lw + 0.25
    rw = W - MX - x2
    box(s, x2, 1.5, rw, 5.3, name="Panel Obermeyer")
    text(s, x2 + 0.3, 1.7, rw - 0.6, 1.0,
         "Obermeyer: pacientes negros en el tres por ciento de mayor riesgo", size=18, bold=True, color=MUTED)
    hbars(s, x2 + 0.3, 2.95, rw - 0.6, [
        ("Si la etiqueta es el costo", resolve_metric(METRICS, "obermeyer_black_share_top3_cost"),
         m("obermeyer_black_share_top3_cost", "pct2").replace(" %", "%"), ALERT),
        ("Si la etiqueta es la necesidad", resolve_metric(METRICS, "obermeyer_black_share_top3_need"),
         m("obermeyer_black_share_top3_need", "pct2").replace(" %", "%"), ACCENT)],
        vmax=0.3, bar_h=0.42, gap=1.15, label_size=17)
    text(s, x2 + 0.3, 5.55, rw - 0.6, 1.0, "El costo como etiqueta lo subestima: el proxy hereda la desigualdad.",
         size=18, color=INK)
    return s


def s06(prs):
    s = new_slide(prs, "Explicable, pero no fiel; privado, pero reidentificable", NOTES[6])
    cw, g = (CW - 0.5) / 3, 0.25
    xs = [MX + i * (cw + g) for i in range(3)]
    # column 1: SHAP bars
    box(s, xs[0], 1.5, cw, 5.3, name="Panel SHAP")
    text(s, xs[0] + 0.25, 1.7, cw - 0.5, 0.7, "SHAP: las cinco variables que más pesan", size=18, bold=True,
         color=MUTED)
    names = ["Hospitalizaciones previas", "Destino al alta", "Diagnóstico principal", "Cantidad de diagnósticos",
             "Especialidad médica"]
    df = pd.read_csv(TAB / "shap_global_importance.csv")
    items = [(names[i], float(df["mean_abs_shap"].iloc[i]), c("shap_global_importance.csv", "mean_abs_shap", i),
              ACCENT) for i in range(5)]
    hbars(s, xs[0] + 0.25, 2.5, cw - 0.5, items, vmax=0.3, bar_h=0.24, gap=0.84, label_size=16)
    # column 2: counterfactual
    box(s, xs[1], 1.5, cw, 5.3, fill=ALERT_TINT, line=None, name="Panel contrafactual")
    text(s, xs[1] + 0.25, 1.7, cw - 0.5, 0.7, "Prueba contrafactual", size=18, bold=True, color=ALERT)
    text(s, xs[1] + 0.25, 2.5, cw - 0.5, 1.0, m("cf_payer_flip_pct_max", "f2") + " %", size=54, bold=True,
         color=ALERT)
    text(s, xs[1] + 0.25, 3.7, cw - 0.5, 2.8,
         "de las decisiones cambia al cambiar solo el seguro del paciente. Plausible no es fiel.", size=20)
    # column 3: privacy
    box(s, xs[2], 1.5, cw, 5.3, name="Panel privacidad")
    text(s, xs[2] + 0.25, 1.7, cw - 0.5, 0.7, "Privacidad", size=18, bold=True, color=MUTED)
    text(s, xs[2] + 0.25, 2.3, cw - 0.5, 0.9, m("kanon_qi3_pct_unique", "f2") + " %", size=44, bold=True,
         color=ALERT)
    text(s, xs[2] + 0.25, 3.2, cw - 0.5, 1.0, "de pacientes únicos con nueve cuasi-identificadores (QI3).", size=17)
    text(s, xs[2] + 0.25, 4.45, cw - 0.5, 0.9, m("mia_auc_hgb"), size=44, bold=True, color=ACCENT)
    text(s, xs[2] + 0.25, 5.35, cw - 0.5, 1.2, "AUC del ataque de membresía: casi azar.", size=17)
    return s


def s07(prs):
    s = new_slide(prs, "La supervisión humana debe ser viable", NOTES[7])
    shot = REPO / "app" / "screenshots" / "desktop.png"
    im = Image.open(shot)
    crops = [(150, 255, 1290, 830), (150, 840, 1290, 1240)]
    paths = []
    for i, box_ in enumerate(crops):
        p = OUT / f"demo_crop{i}.png"
        im.crop(box_).save(p)
        paths.append((p, box_))
    pw = 5.2
    y = 1.5
    for p, b in paths:
        hh = pw * (b[3] - b[1]) / (b[2] - b[0])
        box(s, MX - 0.05, y - 0.05, pw + 0.1, hh + 0.1, line=LINE, name="Marco demo")
        picture(s, p, MX, y, w=pw, name="Captura de la demo",
                alt="Demo en Streamlit: riesgo calibrado, explicación SHAP y decisión del profesional")
        y += hh + 0.22
    text(s, MX, y - 0.05, pw, 0.3, "Demo: la decisión del profesional queda registrada", size=12, color=MUTED)
    x2 = MX + pw + 0.45
    rw = W - MX - x2
    rows = [
        ("Calibración (Brier)", f"{m('brier_test_raw')} → {m('brier_test_calibrated')}", ACCENT,
         "Probabilidades confiables tras calibrar."),
        ("Ilusión de certeza", f"{m('id_mean_prob')} → {m('ood_mean_prob')}", ALERT,
         "Fuera de distribución, el riesgo medio sube."),
        ("Abstención de banda fija", m("abstention_pct_escalated", "f2") + " % escalado", ALERT,
         f"Inviable: la capacidad humana es {m('abstention_cap10_pct_escalated', 'int')} %."),
    ]
    yy = 1.5
    for a, big, col, small in rows:
        box(s, x2, yy, rw, 1.3, name="Fila cifra")
        text(s, x2 + 0.25, yy + 0.1, rw - 0.5, 0.3, a, size=16, bold=True, color=MUTED)
        text(s, x2 + 0.25, yy + 0.4, rw - 0.5, 0.5, big, size=28, bold=True, color=col)
        text(s, x2 + 0.25, yy + 0.9, rw - 0.5, 0.35, small, size=16, color=INK)
        yy += 1.45
    cw3, g3 = (rw - 0.3) / 3, 0.15
    for i, (a, b) in enumerate([("Responsibility", "proveedor y equipo de datos"),
                                ("Accountability", "profesional y comité"),
                                ("Liability", "institución y proveedor")]):
        x = x2 + i * (cw3 + g3)
        box(s, x, yy + 0.05, cw3, 1.05, fill=ACCENT_TINT, line=None, name=a)
        text(s, x + 0.12, yy + 0.12, cw3 - 0.24, 0.9, [[(a, {"bold": True, "color": ACCENT, "size": 14})],
                                                     [(b, {"size": 14})]], size=14, anchor=MSO_ANCHOR.MIDDLE)
    return s


def s08(prs):
    s = new_slide(prs, "Riesgos: dónde duele más", NOTES[8])
    cell_w, cell_h = 1.75, 1.25
    gx, gy = MX + 1.45, 1.55
    probs = ["Alta", "Media", "Baja"]
    imps = ["Moderado", "Alto", "Crítico"]
    # severity = row score (0 high prob) + col score
    palette = {0: "EDEFF3", 1: "F6E4DE", 2: "F1C8BC", 3: "E9A998", 4: "DE8570"}
    for r_ in range(3):
        for c_ in range(3):
            score = (2 - r_) + c_
            cell = box(s, gx + c_ * cell_w, gy + r_ * cell_h, cell_w - 0.06, cell_h - 0.06, fill=palette[score],
                       line=None, shape=MSO_SHAPE.RECTANGLE, name="Celda matriz")
    for r_, p in enumerate(probs):
        text(s, MX, gy + r_ * cell_h, 1.3, cell_h - 0.06, p, size=16, color=MUTED, bold=True,
             align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
    for c_, i_ in enumerate(imps):
        text(s, gx + c_ * cell_w, gy + 3 * cell_h + 0.05, cell_w - 0.06, 0.3, i_, size=16, color=MUTED, bold=True,
             align=PP_ALIGN.CENTER)
    text(s, MX, gy + 3 * cell_h + 0.45, 1.3 + 3 * cell_w, 0.3, "Probabilidad (filas) × impacto (columnas); juicio del autor",
         size=12, color=MUTED, align=PP_ALIGN.CENTER)
    # markers: (letter, row, col, slot)
    risks = [("A", "Discriminación por edad y sexo", 0, 2, 0, True), ("C", "Revisión superficial", 0, 2, 1, True),
             ("B", "Uso por aseguradoras (redlining)", 1, 2, 0, True),
             ("E", "Deriva de datos (drift)", 0, 1, 0, False), ("F", "Influencia opaca del pagador", 0, 1, 1, False),
             ("D", "Reidentificación", 1, 1, 0, False)]
    d = 0.42
    for letter, _, r_, c_, slot, crit in risks:
        cx = gx + c_ * cell_w + 0.28 + slot * 0.7
        cy = gy + r_ * cell_h + (cell_h - 0.06 - d) / 2
        mk = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx), Inches(cy), Inches(d), Inches(d))
        mk.shadow.inherit = False
        mk.fill.solid()
        mk.fill.fore_color.rgb = rgb(ALERT if crit else INK)
        mk.line.color.rgb = rgb("FFFFFF")
        mk.name = f"Riesgo {letter}"
        label_in(mk, letter, size=16, color="FFFFFF", bold=True)
        mk.text_frame.margin_left = mk.text_frame.margin_right = 0
    # legend
    lx = gx + 3 * cell_w + 0.5
    lw = W - MX - lx
    ly = 1.55
    for letter, name, _, _, _, crit in sorted(risks):
        mk = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(lx), Inches(ly + 0.03), Inches(0.38), Inches(0.38))
        mk.shadow.inherit = False
        mk.fill.solid()
        mk.fill.fore_color.rgb = rgb(ALERT if crit else INK)
        mk.line.fill.background()
        label_in(mk, letter, size=14, color="FFFFFF", bold=True)
        mk.text_frame.margin_left = mk.text_frame.margin_right = 0
        text(s, lx + 0.55, ly, lw - 0.55, 0.45, name, size=17, anchor=MSO_ANCHOR.MIDDLE)
        ly += 0.52
    text(s, lx, ly + 0.02, lw, 0.3, [[("●", {"color": ALERT}), (" crítico   ", {}), ("●", {"color": INK}),
                                      (" alto", {})]], size=14, color=MUTED)
    box(s, lx, 5.35, lw, 1.45, fill=ACCENT_TINT, line=None, name="Bolivia")
    text(s, lx + 0.25, 5.45, lw - 0.5, 1.3, [
        [("Bolivia: ", {"bold": True, "color": ACCENT}),
         ("una de cada seis personas adultas vive con diabetes (NCD-RisC, 2024) y no hay una ley de datos "
          "comparable al RGPD.", {})]], size=16, anchor=MSO_ANCHOR.MIDDLE)
    return s


def s09(prs):
    s = new_slide(prs, "Mitigación: cuánto cuesta la equidad", NOTES[9])
    fw = 8.35
    fh = fw * 1560 / 3750
    box(s, MX, 1.45, fw + 0.2, fh + 0.2, name="Panel Pareto")
    picture(s, FIG / "pareto_tradeoff.png", MX + 0.1, 1.55, w=fw, name="Figura Pareto",
            alt="Compromiso entre brecha de TPR y exactitud balanceada para cada mitigación")
    yb = 1.45 + fh + 0.2 + 0.2
    box(s, MX, yb, fw + 0.2, 6.8 - yb, fill=ALERT_TINT, line=None, name="Intervalos")
    text(s, MX + 0.25, yb + 0.1, fw - 0.3, 6.8 - yb - 0.2, [
        [("Intervalos de confianza de ΔTPR por edad: ", {"bold": True, "color": ALERT}),
         (f"línea base de {m('mitig_age_baseline_delta_tpr_ci_low')} a {m('mitig_age_baseline_delta_tpr_ci_high')}"
          f", reponderación de {m('mitig_age_reweighing_delta_tpr_ci_low')} a "
          f"{m('mitig_age_reweighing_delta_tpr_ci_high')}. Se solapan: la mejora no es estadísticamente distinguible.", {})]],
         size=16, anchor=MSO_ANCHOR.MIDDLE)
    x2 = MX + fw + 0.2 + 0.3
    rw = W - MX - x2
    box(s, x2, 1.45, rw, 2.5, name="Reponderación")
    text(s, x2 + 0.22, 1.55, rw - 0.44, 0.35, "Reponderación (edad)", size=16, bold=True, color=ACCENT)
    text(s, x2 + 0.22, 1.95, rw - 0.44, 0.5, f"ΔTPR {m('mitig_age_baseline_delta_tpr')} → {m('mitig_age_reweighing_delta_tpr')}",
         size=24, bold=True, color=ACCENT)
    text(s, x2 + 0.22, 2.7, rw - 0.44, 1.2, "Preferida: no usa el atributo sensible al decidir.", size=17)
    box(s, x2, 4.1, rw, 2.7, fill=CARD, name="Atributo sensible")
    text(s, x2 + 0.22, 4.2, rw - 0.44, 0.35, "Con atributo sensible", size=16, bold=True, color=ALERT)
    text(s, x2 + 0.22, 4.65, rw - 0.44, 2.1,
         "CorrelationRemover y umbrales por grupo lo usan al decidir: dos pacientes iguales, trato distinto.",
         size=17)
    return s


def s10(prs):
    s = new_slide(prs, "Veredicto: no desplegar en su forma actual", NOTES[10])
    box(s, MX, 1.45, CW, 1.0, fill=ALERT_TINT, line=None, name="Veredicto")
    text(s, MX + 0.3, 1.45, CW - 0.6, 1.0, [[("Despliegue condicionado, solo como apoyo a la decisión. ", {"bold": True, "color": ALERT}),
                                            ("Condiciones verificables:", {})]], size=22, anchor=MSO_ANCHOR.MIDDLE)
    conds = [("Supervisión humana", "capacidad acotada y autoridad real de anulación"),
             ("Reponderación", "sin usar el atributo sensible; umbral documentado"),
             ("Calibración", "verificada antes de cada versión"),
             ("Validación local", "prospectiva, en población boliviana"),
             ("Auditoría periódica", "equidad, deriva y detector fuera de distribución"),
             ("Trazabilidad", "quién, qué, cuándo y por qué de cada sugerencia"),
             ("Uso prohibido", "ninguna aseguradora puede fijar primas con el puntaje")]
    cw, ch, g = (CW - 0.25) / 2, 0.88, 0.14
    for i, (a, b) in enumerate(conds):
        col, r_ = (i % 2), i // 2
        x = MX + col * (cw + 0.25) if i < 6 else MX
        w_ = cw if i < 6 else CW
        y = 2.7 + r_ * (ch + g)
        box(s, x, y, w_, ch, name=f"Condición {a}")
        ck = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.22), Inches(y + ch / 2 - 0.19), Inches(0.38), Inches(0.38))
        ck.shadow.inherit = False
        ck.fill.solid()
        ck.fill.fore_color.rgb = rgb(ACCENT)
        ck.line.fill.background()
        ck.name = "Marca"
        label_in(ck, "✓", size=14, color="FFFFFF", bold=True)
        ck.text_frame.margin_left = ck.text_frame.margin_right = 0
        text(s, x + 0.8, y + 0.1, w_ - 1.0, ch - 0.2, [[(a + ": ", {"bold": True, "color": ACCENT}), (b, {})]],
             size=17, anchor=MSO_ANCHOR.MIDDLE)
    return s


def s11(prs):
    s = new_slide(prs, "Gracias: ¿preguntas?", NOTES[11])
    lw = 5.2
    box(s, MX, 1.5, lw, 5.3, fill=ACCENT, line=None, name="Panel repositorio")
    text(s, MX + 0.35, 1.75, lw - 0.7, 0.4, "CÓDIGO, DATOS Y RESULTADOS", size=14, bold=True, color="CFE0F5")
    text(s, MX + 0.35, 2.3, lw - 0.7, 1.9, "Todo es reproducible y abierto", size=30, bold=True, color="FFFFFF",
         line_spacing=0.95)
    box(s, MX + 0.35, 4.4, lw - 0.7, 1.1, fill="FFFFFF", line=None, name="Caja enlace")
    tb = text(s, MX + 0.5, 4.4, lw - 1.0, 1.1, REPO_URL, size=16, bold=True, color=ACCENT,
              anchor=MSO_ANCHOR.MIDDLE, name="Enlace repositorio")
    for r in tb.text_frame.paragraphs[0].runs:
        r.hyperlink.address = REPO_URL
    text(s, MX + 0.35, 5.8, lw - 0.7, 0.8, "Jose Alfredo Zambrana Cruz", size=16, color="CFE0F5")
    x2 = MX + lw + 0.4
    rw = W - MX - x2
    text(s, x2, 1.5, rw, 0.4, "Referencias clave", size=20, bold=True, color=MUTED)
    refs = [
        ("Obermeyer, Z., Powers, B., Vogeli, C., & Mullainathan, S. (2019).",
         " Dissecting racial bias in an algorithm used to manage the health of populations. Science."),
        ("Kleinberg, J., Mullainathan, S., & Raghavan, M. (2017).",
         " Inherent trade-offs in the fair determination of risk scores. ITCS."),
        ("Ghassemi, M., Oakden-Rayner, L., & Beam, A. L. (2021).",
         " The false hope of current approaches to explainable AI in health care. The Lancet Digital Health."),
        ("Strack, B., et al. (2014).",
         " Impact of HbA1c measurement on hospital readmission rates. BioMed Research International."),
        ("Unión Europea. (2024).", " Reglamento (UE) 2024/1689 (Ley de IA)."),
    ]
    text(s, x2, 2.05, rw, 4.8, [[(a, {"bold": True}), (b, {})] for a, b in refs], size=16, space_after=9)
    return s


# ---------------------------------------------------------------- notes (Spanish speaker script)
NOTES = {
1: "Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de {{m:n_clean:int}} encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.",
2: "GlucoReadmit no decide: sugiere. Recibe datos del alta, como diagnósticos, medicación y destino, y devuelve una probabilidad de reingreso. Con eso, el profesional clínico acepta o anula la sugerencia. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan. Pero el nivel de riesgo es alto. Bajo el EU AI Act, un software médico o que condiciona el acceso a servicios de salud es de alto riesgo. Y en el marco de decisión basado en riesgo que vimos en clase, una diagnosis médica es una decisión crítica. Eso significa dos cosas obligatorias: supervisión humana, es decir HITL, y explicabilidad, es decir XAI. Con esa vara vamos a medirlo.",
3: "Intervienen nueve actores: los hospitales que aportan los datos, el equipo de ciencia de datos, el desarrollador, el proveedor del modelo, el integrador, la empresa, la institución que despliega, el profesional clínico y el paciente. Fíjense en el último: es quien carga con las consecuencias y no participa en el diseño. Los datos son {{m:n_clean:int}} encuentros de {{m:n_patients:int}} pacientes, con una tasa base de reingreso de {{m:readmit_rate_clean:pct2}}. Son datos de salud, una categoría sensible según el artículo 9 del RGPD. Y hay un vacío importante: no incluyen nivel socioeconómico, justo lo que más condiciona el acceso a la atención. Además son de Estados Unidos, entre 1999 y 2008, lejos de la realidad boliviana.",
4: "Aquí está el hallazgo central de fairness. Cada punto es la tasa de falsos negativos de un grupo: pacientes que sí reingresaron y el modelo no marcó. Si el modelo fuera parejo, todos estarían sobre la línea punteada. No lo están. La mayor brecha de sensibilidad es por edad: Delta TPR de {{m:fair_age_delta_tpr:f3}}. Por sexo es {{m:fair_gender_delta_tpr:f3}}, y los hombres quedan peor. Por raza es {{m:fair_race_delta_tpr:f3}}, con intervalos amplios en los grupos pequeños. Elegí priorizar este error y no otro porque el falso negativo es el paciente que no recibe el seguimiento que necesitaba. Elegir qué error minimizar es una declaración de valores morales. Y el teorema de imposibilidad nos impide cumplir todas las métricas a la vez.",
5: "El sistema nunca recibe la raza. Es fairness through unawareness. Pero la raza no está en X, y aun así la probabilidad de la raza dado X es alta: un clasificador que usa solo las entradas del modelo la reconstruye con un AUROC de {{m:race_leakage_auc:f3}}. Los proxies principales son la especialidad, el pagador, el tipo y el origen de la admisión y el número de diagnósticos. Aun quitando esos cinco, el AUROC solo baja a {{m:race_leakage_auc_without_top5:f3}}. Es la falacia de la ceguera: suprimir variables no basta. A la derecha, el caso de Obermeyer: cuando la etiqueta es el costo, los pacientes negros son el {{m:obermeyer_black_share_top3_cost:pct2}} del tres por ciento de mayor riesgo; con la necesidad como etiqueta llegan al {{m:obermeyer_black_share_top3_need:pct2}}. La etiqueta también discrimina.",
6: "En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de {{c:shap_global_importance.csv:mean_abs_shap:0:f3}} para la primera. Pero plausible no es fiel. En la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un {{m:cf_payer_flip_pct_max:f2}} por ciento de las decisiones cambia. El seguro, un proxy socioeconómico, mueve sugerencias que la explicación global no deja ver. En privacidad, con tres atributos casi nadie es único, pero con nueve cuasi-identificadores, el conjunto que llamo QI3, el {{m:kanon_qi3_pct_unique:f2}} por ciento de los pacientes es único: seudonimizar no es anonimizar. La buena noticia: el ataque de inferencia de membresía queda en {{m:mia_auc_hgb:f3}}, casi azar.",
7: "Un humano en el circuito solo funciona si puede hacer su trabajo. Primero, calibración: el Brier baja de {{m:brier_test_raw:f3}} a {{m:brier_test_calibrated:f3}} al calibrar, así que la probabilidad se puede leer como riesgo. Segundo, ilusión de certeza: ante datos fuera de distribución, el modelo no dice no lo sé; su probabilidad media sube de {{m:id_mean_prob:f3}} a {{m:ood_mean_prob:f3}}. Tercero, la abstención: una banda fija de más o menos cinco centésimas alrededor del umbral escalaría el {{m:abstention_pct_escalated:f2}} por ciento de los casos, algo inviable frente a una capacidad humana del {{m:abstention_cap10_pct_escalated:int}} por ciento. Y la responsabilidad se reparte: Responsibility en el proveedor y el equipo de datos, Accountability en el profesional y el comité, y Liability en la institución. A la izquierda, la demo con la decisión registrada.",
8: "Este es el mapa de riesgos, con probabilidad por impacto: es un juicio del autor, no un cálculo. En rojo están los críticos: la discriminación por edad y sexo, la revisión superficial, donde el profesional solo firma lo que dice la máquina, y el uso por aseguradoras. Este último es redlining digital: un puntaje que reconstruye la raza podría servir para fijar primas. En gris oscuro están los altos: la reidentificación, la deriva de datos al cambiar de hospital y la influencia opaca del pagador. Para Bolivia el riesgo crece. Según NCD-RisC, cerca de una de cada seis personas adultas vive con diabetes, y hasta donde alcanza esta revisión no existe una ley integral de datos comparable al RGPD. Además, los datos de entrenamiento son de otro país y otra época.",
9: "¿Cuánto cuesta la equidad? Comparé técnicas antes, durante y después del entrenamiento, con atributos agrupados; por eso estas cifras no se comparan con las brechas de la diapositiva cuatro. Para la edad, la reponderación baja Delta TPR de {{m:mitig_age_baseline_delta_tpr:f3}} a {{m:mitig_age_reweighing_delta_tpr:f3}} y la exactitud balanceada sube de {{m:mitig_age_baseline_balanced_accuracy:f3}} a {{m:mitig_age_reweighing_balanced_accuracy:f3}}. CorrelationRemover y los umbrales por grupo logran brechas menores en algún atributo, pero usan el atributo sensible al decidir: dos pacientes idénticos reciben trato distinto por su grupo. La reponderación no lo hace, y por eso es la preferida. Pero cuidado: los intervalos al noventa y cinco por ciento se solapan con la línea base, de {{m:mitig_age_baseline_delta_tpr_ci_low:f3}} a {{m:mitig_age_baseline_delta_tpr_ci_high:f3}}. La mejora no es estadísticamente distinguible.",
10: "Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. Podría desplegarse de forma condicionada, solo como apoyo a la decisión y nunca como decisión automática. Las condiciones son siete y todas verificables. Primero, supervisión humana con capacidad acotada y autoridad real de anulación. Segundo, reponderación sin usar el atributo sensible, con umbral documentado. Tercero, calibración verificada. Cuarto, validación local prospectiva en población boliviana. Quinto, auditoría periódica de equidad y de deriva, con detector fuera de distribución. Sexto, trazabilidad de cada sugerencia. Y séptimo, prohibición contractual de que una aseguradora use el puntaje para fijar primas. Si alguna falla, no se despliega.",
11: "Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir desigualmente los falsos negativos, y que una explicación plausible puede esconder una variable socioeconómica. Todo lo que mostré es reproducible: el código, los datos y cada cifra de estas diapositivas salen del repositorio abierto que ven en pantalla, y el artículo usa las mismas cifras. Abajo dejo las cinco referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Strack y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    builders = [s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11]
    for b in builders:
        sl = b(prs)
        add_slide_number(sl, len(builders))
    for sl in prs.slides:
        for er in sl._element.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef"):
            er.set("idx", "0")
    prs.core_properties.title = "Auditoría ética de GlucoReadmit"
    prs.core_properties.author = "Jose Alfredo Zambrana Cruz"
    prs.core_properties.language = "es-BO"
    out = OUT / "presentacion.pptx"
    prs.save(out)
    write_manifest(out, N.entries)

    # script + durations (about 145 words per minute for read speech)
    lines = ["# Guion de la presentación: ¿Desplegaríamos GlucoReadmit?", "",
             "Duración estimada a 145 palabras por minuto. Las cifras salen de results/ (mismo manifiesto que el pptx).", ""]
    total = 0
    for i, note in NOTES.items():
        txt = N_text_for_guion(note)
        words = len(txt.split())
        secs = words / 145 * 60
        total += secs
        lines += [f"## Diapositiva {i}", "", txt, "", f"_{words} palabras · ≈ {secs:.0f} s_", ""]
    lines += [f"**Total: {sum(len(N_text_for_guion(n).split()) for n in NOTES.values())} palabras · "
              f"≈ {total / 60:.1f} min**", ""]
    (OUT / "guion.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"saved {out}; {len(N.entries)} manifest entries; ≈ {total / 60:.2f} min")


def N_text_for_guion(note: str) -> str:
    """Resolve placeholders without touching the manifest (numbers already recorded when slides were built)."""
    saved = len(N.entries)
    t = N.sub(note)
    del N.entries[saved:]
    return t


if __name__ == "__main__":
    main()
