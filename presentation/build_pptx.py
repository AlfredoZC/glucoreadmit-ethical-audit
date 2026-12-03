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
SUPP_URL = REPO_URL + "/blob/main/MATERIAL_SUPLEMENTARIO.md"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

# ---------------------------------------------------------------- design tokens
FONT = "Calibri"
# "Documentos sin aspecto de IA": white background, black text, thin grey borders, colour only encodes data.
BG, CARD, LINE = "FFFFFF", "FFFFFF", "A6A6A6"
INK, MUTED = "111111", "333333"
HEAD_GREY = "F2F2F2"  # only table header fill
BAR_DARK, BAR_MID, BAR_TRACK = "262626", "8C8C8C", "EDEDED"
DOT_HOT, DOT_COLD = "B3341D", "D0D0D0"  # data colours (title-slide dot grid)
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


def box(slide, x, y, w, h, fill=None, line=LINE, shape=MSO_SHAPE.RECTANGLE, radius=0.06, name=None,
        line_w=0.75):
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


def stat(slide, x, y, w, h, number, label, color=INK, tint=CARD, num_size=40, label_size=16):
    box(slide, x, y, w, h, fill=None, name="Tarjeta cifra", radius=0.0, shape=MSO_SHAPE.RECTANGLE)
    text(slide, x + 0.2, y + 0.12, w - 0.4, num_size / 72 * 1.25, number, size=num_size, bold=True, color=color,
         name="Cifra")
    text(slide, x + 0.2, y + 0.12 + num_size / 72 * 1.25 + 0.04, w - 0.4, h - num_size / 72 * 1.25 - 0.25, label,
         size=label_size, color=MUTED, name="Etiqueta cifra")


def hbars(slide, x, y, w, items, vmax, bar_h=0.3, gap=0.62, label_size=16, label_h=0.3):
    """items: (label, value, shown_text, color). Label above each bar, value to the right."""
    for i, (lab, val, shown, col) in enumerate(items):
        yy = y + i * gap
        text(slide, x, yy, w, label_h, lab, size=label_size, color=INK)
        track_w = w - 0.9
        box(slide, x, yy + label_h + 0.02, track_w, bar_h, fill=BAR_TRACK, line=None, shape=MSO_SHAPE.RECTANGLE)
        box(slide, x, yy + label_h + 0.02, max(0.05, track_w * val / vmax), bar_h, fill=col, line=None,
            shape=MSO_SHAPE.RECTANGLE)
        text(slide, x + track_w + 0.1, yy + label_h + 0.02, 0.8, bar_h, shown, size=16, bold=True, color=INK,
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
def table(slide, x, y, col_w, rows, row_h, size=14, name="Tabla", bold_first_col=False):
    """Sober table: thin grey borders, bold header on very light grey, no zebra, no colour."""
    nr, nc = len(rows), len(col_w)
    gs = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(sum(col_w)), Inches(sum(row_h)))
    gs.name = name
    tbl = gs.table
    tblPr = tbl._tbl.tblPr
    for a in ("firstRow", "bandRow"):
        if a in tblPr.attrib:
            del tblPr.attrib[a]
    sid = tblPr.find(f"{{{A_NS}}}tableStyleId")
    if sid is None:
        sid = etree.SubElement(tblPr, f"{{{A_NS}}}tableStyleId")
    sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid
    for j, wd in enumerate(col_w):
        tbl.columns[j].width = Inches(wd)
    for i, h_ in enumerate(row_h):
        tbl.rows[i].height = Inches(h_)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.12)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            r = tf.paragraphs[0].add_run()
            r.text = val
            style_run(r, size, INK, bold=(i == 0 or (bold_first_col and j == 0)))
            if i == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(HEAD_GREY)
            else:
                cell.fill.background()
            tcPr = cell._tc.get_or_add_tcPr()
            for k, tag in enumerate(("lnL", "lnR", "lnT", "lnB")):
                ln = etree.Element(f"{{{A_NS}}}{tag}", w="9525", cap="flat", cmpd="sng", algn="ctr")
                sf = etree.SubElement(ln, f"{{{A_NS}}}solidFill")
                etree.SubElement(sf, f"{{{A_NS}}}srgbClr", val=LINE)
                etree.SubElement(ln, f"{{{A_NS}}}prstDash", val="solid")
                tcPr.insert(k, ln)
    return gs


def s01(prs):
    s = new_slide(prs, None, NOTES[1])
    text(s, MX, 1.0, 6.6, 0.4, "AUDITORÍA ÉTICA DE UN SISTEMA DE IA", size=16, bold=True, color=INK)
    text(s, MX, 1.55, 6.6, 2.4, "¿Desplegaríamos GlucoReadmit?", size=54, bold=True, color=INK,
         line_spacing=0.95, name="Título")
    text(s, MX, 4.1, 6.4, 1.0,
         "Predicción del reingreso a 30 días de pacientes con diabetes: qué falla, a quién y qué hacer.",
         size=20, color=INK)
    text(s, MX, 5.5, 6.6, 1.2, [
        [("José Alfredo Zambrana Cruz", {"bold": True, "size": 18})],
        "Ingeniería en Inteligencia Artificial · UCB Santa Cruz",
        "Aspectos éticos y sociales de la IA · 03-12-2026"], size=16, color=INK, space_after=2)
    # dot grid: 11 of 100 dots highlighted = the readmission base rate (11.39 %) rounded to whole dots
    gx, gy, gw = 7.9, 0.9, 4.85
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
        dot.fill.fore_color.rgb = rgb(DOT_HOT if hot else DOT_COLD)
        dot.line.fill.background()
        dot.name = "Punto"
    text(s, gx + 0.35, gy + 4.35, gw - 0.7, 1.2, [
        [("Tasa base de reingreso: ", {}), (m("readmit_rate_clean", "pct2"), {"bold": True})],
        [("Cada punto, un encuentro de cada cien; en rojo, los que reingresan.", {"size": 14, "color": MUTED})]],
        size=18, name="Pie del panel")
    return s


def s02(prs):
    s = new_slide(prs, "Un sistema que sugiere; el profesional decide", NOTES[2])
    y, h = 1.55, 1.7
    bw, gap = 3.55, 0.725
    steps = [("Datos al alta", "diagnósticos, medicación, destino"),
             ("GlucoReadmit", "probabilidad de reingreso a 30 días"),
             ("Profesional clínico", "acepta o anula la sugerencia")]
    for i, (a, b) in enumerate(steps):
        x = MX + i * (bw + gap)
        box(s, x, y, bw, h, line=INK if i == 1 else LINE, line_w=1.5 if i == 1 else 0.75, name=f"Paso {a}")
        text(s, x + 0.25, y + 0.3, bw - 0.5, 0.45, a, size=24, bold=True, color=INK)
        text(s, x + 0.25, y + 0.9, bw - 0.5, 0.7, b, size=17, color=MUTED)
        if i < 2:
            arrow(s, x + bw + 0.12, y + h / 2 - 0.2, gap - 0.24, color=BAR_MID)
    text(s, MX, 3.4, CW, 1.0, [
        f"Objetivo: con {m('impact_per1000_capacity', 'int')} llamadas supuestas por cada 1 000 altas, priorizar a quienes tienen mayor riesgo estimado de reingreso, que no equivale a mayor necesidad, sin que ningún grupo fiable tenga un IC 95 % por paciente de la FNR por encima de la global.",
        "No se cumple con la capacidad supuesta, tal como está definido: lo impide el tramo [80-90), al borde de la significación tras Holm (p = " + m('gvr_cap_age_group_80_90_p_holm') + " con " + m('gvr_cap_n_hypotheses', 'int') + " hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05): indicio fuerte, no demostración."],
         size=16, color=INK, bold=True, name="Objetivo", space_after=2)
    cw = (CW - 0.3) / 2
    cards = [("Clasificación de riesgo",
              "Sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias (Reglamento (UE) 2024/1689). No lo lista ni rige en Bolivia: es el estándar de referencia."),
             ("Marco de decisión del curso",
              "El diagnóstico médico es un caso crítico: supervisión humana (HITL) y explicabilidad (XAI). GlucoReadmit no diagnostica; se aplica por analogía.")]
    for i, (a, b) in enumerate(cards):
        x = MX + i * (cw + 0.3)
        box(s, x, 4.85, cw, 1.9, name="Tarjeta riesgo")
        text(s, x + 0.3, 5.0, cw - 0.6, 0.4, a, size=18, bold=True, color=INK)
        text(s, x + 0.3, 5.42, cw - 0.6, 1.25, b, size=16, color=INK)
    return s


def s03(prs):
    s = new_slide(prs, "Datos amplios, pero sin nivel socioeconómico", NOTES[3])
    text(s, MX, 1.4, 7.0, 0.65, "Nueve actores, más comité, aseguradoras y reguladores; el paciente asume el falso negativo",
         size=16, bold=True, color=INK)
    actors = ["Hospitales proveedores", "Equipo de datos", "Desarrollador", "Proveedor del modelo", "Integrador",
              "Empresa", "Institución que despliega", "Profesional clínico", "Paciente"]
    cw, ch, g = 2.2, 1.3, 0.2
    for i, a in enumerate(actors):
        r_, c_ = divmod(i, 3)
        pat = a == "Paciente"
        sh = box(s, MX + c_ * (cw + g), 2.15 + r_ * (ch + g), cw, ch,
                 line=INK if pat else LINE, name=f"Actor {a}", line_w=1.75 if pat else 0.75)
        label_in(sh, a, size=17, color=INK, bold=pat)
    x2 = 8.05
    sw = W - MX - x2
    stat(s, x2, 1.4, sw, 1.15, m("n_clean", "int"), "encuentros hospitalarios", num_size=34)
    stat(s, x2, 2.65, sw, 1.15, m("n_patients", "int"), "pacientes distintos", num_size=34)
    stat(s, x2, 3.9, sw, 1.15, m("readmit_rate_clean", "pct2"), "reingresa a 30 días (tasa base)", num_size=34)
    box(s, x2, 5.15, sw, 1.65, name="Alerta datos")
    text(s, x2 + 0.2, 5.2, sw - 0.4, 1.55, [
        [("Falta el nivel socioeconómico.", {"bold": True})],
        "La etiqueta solo ve reingresos en la misma red.",
        "Datos de salud: categoría especial (art. 9 RGPD)."], size=15, anchor=MSO_ANCHOR.MIDDLE, space_after=3)
    return s


def s04(prs):
    s = new_slide(prs, "El error no se reparte por igual", NOTES[4])
    fh = 5.3
    fw = fh * 1800 / 1545
    box(s, MX, 1.4, fw + 0.1, fh + 0.1, name="Panel figura")
    picture(s, FIG / "article_fnr_capacity.png", MX + 0.05, 1.45, h=fh, name="Figura FNR por grupo fiable",
            alt="Tasa de falsos negativos por raza, sexo y edad con intervalos por paciente, con el umbral auditado y con la capacidad supuesta, solo grupos fiables")
    x2 = MX + fw + 0.1 + 0.3
    rw = W - MX - x2
    chs, g = [1.15, 0.9, 2.05, 1.0], 0.1
    cards = [
        ("Sexo con el umbral auditado",
         f"FNR de {m('fair_gender_fnr_max')} en hombres y {m('fair_gender_fnr_min')} en mujeres; diferencia {m('cluster_fnr_gap_gender')} [{m('cluster_fnr_gap_gender_ci_low')}–{m('cluster_fnr_gap_gender_ci_high')}]. Frente al resto no sobrevive a Holm ({m('gvr_youden_gender_Male_p_holm')})."),
        ("Sexo con la capacidad supuesta",
         f"La diferencia es {m('cluster_cap_fnr_gap_gender')}, con intervalo de {m('cluster_cap_fnr_gap_gender_ci_low')} a {m('cluster_cap_fnr_gap_gender_ci_high')}: incluye el cero."),
        ("Edad con la capacidad supuesta",
         f"[80-90): FNR {m('cluster_cap_fnr_age_group_80_90')} [{m('cluster_cap_fnr_age_group_80_90_ci_low')}–{m('cluster_cap_fnr_age_group_80_90_ci_high')}], el único con todo el intervalo sobre la global ({m('cluster_cap_fnr_overall')}). Frente al resto: {m('gvr_cap_age_group_80_90_diff')} [{m('gvr_cap_age_group_80_90_ci_low')}–{m('gvr_cap_age_group_80_90_ci_high')}]; al borde de la significación tras Holm (p = {m('gvr_cap_age_group_80_90_p_holm')} con {m('gvr_cap_n_hypotheses', 'int')} hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05): indicio fuerte, no demostración."),
        ("Edad y raza con el umbral auditado",
         f"La brecha por edad (ΔTPR {m('fair_age_delta_tpr')}) viene del tramo [20-30), pequeño. La racial ({m('fair_race_delta_tpr')}) es frágil y depende del grupo hispano."),
    ]
    for i, (a, b) in enumerate(cards):
        ch = chs[i]
        y = 1.4 + sum(chs[:i]) + i * g
        box(s, x2, y, rw, ch, name=f"Hallazgo {a}")
        text(s, x2 + 0.2, y + 0.06, rw - 0.4, ch - 0.12, [[(a, {"bold": True, "size": 15})], [(b, {"size": 14})]],
             size=14, anchor=MSO_ANCHOR.MIDDLE, space_after=2)
    return s


def s05(prs):
    s = new_slide(prs, "Ceguera a la raza: vía de discriminación indirecta", NOTES[5])
    lw = 6.0
    box(s, MX, 1.5, lw, 5.3, name="Panel proxies")
    text(s, MX + 0.3, 1.65, lw - 0.6, 0.7, "Sin recibir la raza, las entradas la distinguen (AUROC)", size=18,
         bold=True, color=INK)
    text(s, MX + 0.3, 2.2, lw - 0.6, 1.0, m("race_leakage_auc"), size=60, bold=True, color=INK)
    text(s, MX + 0.3, 3.3, lw - 0.6, 1.2, [
        [("Sin los cinco proxies sigue en ", {}), (m("race_leakage_auc_without_top5"), {"bold": True})],
        [("Sin solo el pagador: fuga ", {}), (m("abl_nopayer_race_leakage_auc"), {"bold": True}),
         (", AUROC del modelo ", {}), (m("abl_nopayer_auroc"), {"bold": True})],
        [("Sin perjuicio racial demostrado: FNR ", {"size": 16}), (m("cluster_fnr_race_AfricanAmerican"), {"bold": True, "size": 16}),
         (" en afroamericanos y ", {"size": 16}), (m("cluster_fnr_race_Caucasian"), {"bold": True, "size": 16}),
         (" en blancos.", {"size": 16})]], size=18, space_after=4)
    proxies = ["Especialidad médica", "Pagador (seguro)", "Tipo de admisión", "Origen de admisión",
               "Cantidad de diagnósticos"]
    cx, cy = MX + 0.3, 5.15
    pos = [(0, 0, 2.6), (2.75, 0, 2.35), (0, 0.5, 2.3), (2.45, 0.5, 2.65), (0, 1.0, 3.2)]
    for (dx, dy, wd), p in zip(pos, proxies):
        sh = box(s, cx + dx, cy + dy, wd, 0.42, name="Proxy")
        label_in(sh, p, size=16, color=INK, bold=False)
    x2 = MX + lw + 0.25
    rw = W - MX - x2
    box(s, x2, 1.5, rw, 5.3, name="Panel Obermeyer")
    text(s, x2 + 0.3, 1.7, rw - 0.6, 1.0,
         "Obermeyer (datos sintéticos): pacientes negros en el tres por ciento de mayor riesgo", size=18, bold=True,
         color=INK)
    hbars(s, x2 + 0.3, 3.0, rw - 0.6, [
        ("Si la etiqueta es el costo", resolve_metric(METRICS, "obermeyer_black_share_top3_cost"),
         m("obermeyer_black_share_top3_cost", "pct2").replace(" %", "%"), BAR_MID),
        ("Si la etiqueta es la necesidad", resolve_metric(METRICS, "obermeyer_black_share_top3_need"),
         m("obermeyer_black_share_top3_need", "pct2").replace(" %", "%"), BAR_DARK)],
        vmax=0.3, bar_h=0.42, gap=1.15, label_size=17)
    text(s, x2 + 0.3, 5.55, rw - 0.6, 1.0, "El costo como etiqueta subestima la necesidad (sesgo de medición): el proxy hereda la desigualdad.",
         size=18, color=INK)
    return s


def s06(prs):
    s = new_slide(prs, "Explicable en promedio, sensible en el individuo", NOTES[6])
    cw, g = (CW - 0.5) / 3, 0.25
    xs = [MX + i * (cw + g) for i in range(3)]
    box(s, xs[0], 1.5, cw, 5.3, name="Panel SHAP")
    text(s, xs[0] + 0.25, 1.7, cw - 0.5, 0.7, "SHAP: las cinco variables que más pesan", size=18, bold=True,
         color=INK)
    names = ["Hospitalizaciones previas", "Destino al alta", "Diagnóstico principal", "Cantidad de diagnósticos",
             "Especialidad médica"]
    df = pd.read_csv(TAB / "shap_global_importance.csv")
    items = [(names[i], float(df["mean_abs_shap"].iloc[i]), c("shap_global_importance.csv", "mean_abs_shap", i),
              BAR_DARK) for i in range(5)]
    hbars(s, xs[0] + 0.25, 2.5, cw - 0.5, items, vmax=0.3, bar_h=0.24, gap=0.84, label_size=16)
    box(s, xs[1], 1.5, cw, 5.3, name="Panel contrafactual")
    text(s, xs[1] + 0.25, 1.7, cw - 0.5, 0.7, "Plausibilidad ≠ fidelidad", size=18, bold=True, color=INK)
    text(s, xs[1] + 0.25, 2.5, cw - 0.5, 1.0, "hasta " + m("cf_payer_flip_pct_max", "f2") + " %", size=44, bold=True,
         color=INK)
    text(s, xs[1] + 0.25, 3.7, cw - 0.5, 2.8,
         "de las decisiones cambia al cambiar solo el seguro del paciente: la importancia global no muestra cuántas decisiones cambian.", size=20)
    box(s, xs[2], 1.5, cw, 5.3, name="Panel privacidad")
    text(s, xs[2] + 0.25, 1.7, cw - 0.5, 0.7, "Privacidad", size=18, bold=True, color=INK)
    text(s, xs[2] + 0.25, 2.3, cw - 0.5, 0.9, m("kanon_qi3_pct_unique", "f2") + " %", size=44, bold=True,
         color=INK)
    text(s, xs[2] + 0.25, 3.2, cw - 0.5, 1.0, "de pacientes únicos con nueve cuasi-identificadores (QI3).", size=17)
    text(s, xs[2] + 0.25, 4.45, cw - 0.5, 0.9, m("mia_auc_hgb"), size=44, bold=True, color=INK)
    text(s, xs[2] + 0.25, 5.35, cw - 0.5, 1.2, "AUC del ataque de membresía: casi azar.", size=17)
    return s


def s07(prs):
    s = new_slide(prs, "La supervisión humana debe ser viable", NOTES[7])
    im = Image.open(REPO / "app" / "screenshots" / "desktop.png")
    b = (150, 525, 1290, 1240)
    crop = OUT / "demo_crop.png"
    cr = im.convert('RGB').crop(b)
    # the SHAP card above is cut by the crop: paint its remnant with the page background
    page_bg = im.convert('RGB').getpixel((720, 600))
    for xx in range(560, cr.width):
        for yy_ in range(0, 205):
            cr.putpixel((xx, yy_), page_bg)
    cr.save(crop)
    pw = 5.8
    hh = pw * (b[3] - b[1]) / (b[2] - b[0])
    box(s, MX - 0.05, 1.45, pw + 0.1, hh + 0.1, name="Marco demo")
    picture(s, crop, MX, 1.5, w=pw, name="Captura de la demo",
            alt="Demo en Streamlit: riesgo calibrado, sugerencia y decisión registrada del profesional")
    text(s, MX, 1.5 + hh + 0.1, pw, 0.45,
         f"La demo aplica el umbral auditado: este paciente no recibiría llamada con la capacidad supuesta ({m('cap_score_cutoff')}). Su panel no es una revisión en funcionamiento.",
         size=12, color=MUTED)
    ry = 1.5 + hh + 0.62
    cwr = pw / 3
    table(s, MX, ry, [1.25, 1.55, 3.0], [["Responsibility", "Accountability", "Liability"],
                                 ["el proveedor", "el profesional y la institución",
                                  "en Bolivia, derecho de daños: Código Civil, arts. 984 y 992; CPE, art. 113 (Estado)"]],
          [0.3, 0.62], size=12,
          name="Tabla R/A/L")
    x2 = MX + pw + 0.4
    rw = W - MX - x2
    rows = [
        ("Banda fija: escalamiento a revisión", m("abstention_pct_escalated", "f2") + " % escalado",
         "Es revisión del médico, cuya capacidad no se midió: no se compara con las llamadas."),
        ("Fracaso silencioso (entradas triplicadas)", m("ood_cal_pct_flagged_ood", "f2") + " % señalado",
         f"Probabilidad calibrada media {m('ood_cal_mean_prob_id')} → {m('ood_cal_mean_prob_ood')}: el modelo no avisa de que la entrada es anómala."),
        ("Evasión: alguno de seis conteos, una unidad", m("adv_flip_pct_1unit", "f2") + " % desmarcado",
         f"de {m('adv_n_flagged_sampled', 'int')} marcados, en una muestra. Con la capacidad supuesta (corte fijo): {m('adv_cap_flip_pct_1unit', 'f2')} % ({m('adv_cap_flip_n_1unit', 'int')} de {m('adv_cap_n_flagged_sampled', 'int')})."),
    ]
    yy, rh = 1.45, 1.72
    for a, big, small in rows:
        box(s, x2, yy, rw, rh, name="Fila cifra")
        text(s, x2 + 0.25, yy + 0.1, rw - 0.5, 0.3, a, size=15, bold=True, color=INK)
        text(s, x2 + 0.25, yy + 0.5, rw - 0.5, 0.55, big, size=30, bold=True, color=INK)
        text(s, x2 + 0.25, yy + 1.1, rw - 0.5, 0.58, small, size=14, color=INK)
        yy += rh + 0.12
    return s


def s08(prs):
    s = new_slide(prs, "Impacto y riesgos: qué se pierde y qué falla", NOTES[8])
    lw = 5.6
    text(s, MX, 1.4, lw, 0.4, f"Por cada 1 000 altas; capacidad: {m('impact_per1000_capacity', 'int')} llamadas",
         size=16, bold=True, color=INK)
    rows = [["Indicador", "Umbral de Youden", "Capacidad supuesta"],
            ["Reingresos esperados", m("impact_per1000_readmissions", "int"), m("cap_readmissions_per1000", "int")],
            ["Marcados", m("impact_per1000_flagged", "int"), m("cap_flagged_per1000", "int")],
            ["Detectados", m("impact_per1000_detected", "int"), m("cap_detected_per1000", "int")],
            ["Perdidos", m("impact_per1000_missed", "int"), m("cap_missed_per1000", "int")],
            ["Falsos positivos", m("impact_per1000_false_positives", "int"), m("cap_false_positives_per1000", "int")]]
    table(s, MX, 1.95, [1.8, 1.9, 1.9], rows, [0.45] + [0.4] * 5, size=14, name="Tabla impacto")
    text(s, MX, 4.7, lw, 0.9,
         f"Con la capacidad supuesta detecta {m('cap_detected_per1000', 'int')} de {m('cap_readmissions_per1000', 'int')} "
         f"reingresos: pierde la mayoría. Con el corte fijado en validación, la prueba marca {m('capval_flagged_per1000', 'int')}, "
         f"detecta {m('capval_detected_per1000', 'int')} y pierde {m('capval_missed_per1000', 'int')}.",
         size=14, color=INK)
    table(s, MX, 5.7, [2.3, 1.1, 1.1, 1.1],
          [["Por edad, a la capacidad", "<40", "40-69", ">=70"],
           ["Perdidos", m("impact_cap_missed_per1000_age_lt40", "int"), m("impact_cap_missed_per1000_age_40_69", "int"), m("impact_cap_missed_per1000_age_ge70", "int")],
           ["Falsos positivos", m("impact_cap_false_positives_per1000_age_lt40", "int"), m("impact_cap_false_positives_per1000_age_40_69", "int"), m("impact_cap_false_positives_per1000_age_ge70", "int")]],
          [0.36, 0.36, 0.36], size=13, name="Tabla edad")
    # risk matrix (chart: shade = risk level = P x I with B=1, M=2, A=3, MA=4; article scale)
    gx, gy, cell_w, cell_h = 7.65, 1.9, 1.2, 0.95
    text(s, gx - 0.4, 1.4, 4.9, 0.4, "Riesgos: probabilidad × impacto", size=18, bold=True, color=INK)
    shade = {"crit": "E9A998", "alto": "F1C8BC", "medio": "F6E4DE", "bajo": "EDEDED"}
    levels = [  # rows P = A, M, B ; cols I = B, M, A, MA
        ["medio", "alto", "crit", "crit"],
        ["bajo", "medio", "alto", "crit"],
        ["bajo", "bajo", "medio", "medio"],
    ]
    labels = {(0, 1): "C3, C8", (0, 2): "C1, C2, C4", (1, 1): "C9", (1, 2): "C5, C6, C7", (1, 3): "C10"}
    for r_ in range(3):
        for c_ in range(4):
            cell = box(s, gx + c_ * cell_w, gy + r_ * cell_h, cell_w - 0.06, cell_h - 0.06,
                       fill=shade[levels[r_][c_]], line=None, name="Celda matriz")
            if (r_, c_) in labels:
                label_in(cell, labels[(r_, c_)], size=14, color=INK, bold=True)
    for r_, p_ in enumerate(["A", "M", "B"]):
        text(s, gx - 0.4, gy + r_ * cell_h, 0.3, cell_h - 0.06, p_, size=16, bold=True, align=PP_ALIGN.RIGHT,
             anchor=MSO_ANCHOR.MIDDLE)
    for c_, i_ in enumerate(["B", "M", "A", "MA"]):
        text(s, gx + c_ * cell_w, gy + 3 * cell_h + 0.02, cell_w - 0.06, 0.3, i_, size=16, bold=True,
             align=PP_ALIGN.CENTER)
    text(s, gx - 0.4, gy + 3 * cell_h + 0.4, 4.9, 0.7,
         "P: B sin mecanismo conocido, M solo en pruebas simuladas o requiere un ataque o un hecho futuro, A se observa en datos reales o el uso lo presupone. I: B ineficiencia, M daño reversible, A daño a un grupo, MA grave y masivo.",
         size=11, color=MUTED)
    text(s, gx - 0.4, 6.1, 4.9, 0.8, [
        [("Críticos (cuatro): ", {"bold": True}),
         ("C1, C2, C4 y C10. El de mayor impacto potencial (MA) es C10, el uso por aseguradoras (redlining digital).", {})]],
        size=14, color=INK)
    return s


def mit(attr: str, method: str, col: str = "delta_tpr") -> str:
    """One cell of results/tables/mitigation.csv, through the manifest."""
    df = pd.read_csv(TAB / "mitigation.csv")
    row = int(df.index[(df["attribute"] == attr) & (df["method"] == method)][0])
    return c("mitigation.csv", col, row)


def s09(prs):
    s = new_slide(prs, "Mitigación: cuánto cuesta la equidad", NOTES[9])
    fw = 7.4
    fh = fw * 1560 / 3750
    box(s, MX, 1.35, CW, fh + 0.14, name="Panel Pareto")
    picture(s, FIG / "pareto_tradeoff.png", MX + (CW - fw) / 2, 1.42, w=fw, name="Figura Pareto",
            alt="Compromiso entre brecha de TPR y exactitud balanceada para cada mitigación")
    yb = 1.35 + fh + 0.14 + 0.13
    hb = 6.9 - yb
    g4 = 0.2
    cw4 = (CW - 3 * g4) / 4
    cards = [("Reponderación",
              f"Edad: ΔTPR {mit('age', 'baseline')} → {mit('age', 'reweighing')} sin perder exactitud. "
              f"Raza: {mit('race', 'baseline')} → {mit('race', 'reweighing')}, pero marca a más de la mitad de las altas. Su ΔFPR ({mit('race', 'baseline', 'delta_fpr')} → {mit('race', 'reweighing', 'delta_fpr')}) no es una diferencia demostrada: el intervalo pareado incluye el cero."),
             ("Umbrales por grupo",
              f"ΔTPR baja en sexo y edad, pero sube en raza: {mit('race', 'baseline')} → {mit('race', 'threshold_optimizer_tpr')}. Usan el atributo al decidir y un sorteo."),
             ("CorrelationRemover",
              f"En raza, ΔTPR de {mit('race', 'baseline')} a {mit('race', 'correlation_remover')}, pero casi duplica su ΔFPR ({mit('race', 'baseline', 'delta_fpr')} → {mit('race', 'correlation_remover', 'delta_fpr')}); en edad no mejora ({mit('age', 'baseline')} → {mit('age', 'correlation_remover')})."),
             ("Contraste pareado",
              f"Pacientes remuestreados sobre las mismas predicciones; {m('mitigp_n_comparisons', 'int')} comparaciones sin corrección. ΔTPR: ninguno de doce intervalos excluye el cero, no se demuestra reducción. ΔFPR: {m('mitigp_n_ci_excludes_zero', 'int')} de doce lo excluyen; ocho la reducen y dos la aumentan (en raza, CorrelationRemover y umbrales por grupo).")]
    wds = [2.55, 2.45, 2.55]
    wds.append(CW - 3 * g4 - sum(wds))
    xs4 = [MX + sum(wds[:i]) + i * g4 for i in range(4)]
    for i, (a, bb) in enumerate(cards):
        x, cw4 = xs4[i], wds[i]
        box(s, x, yb, cw4, hb, name=a)
        text(s, x + 0.15, yb + 0.04, cw4 - 0.3, hb - 0.08,
             [[(a, {"bold": True, "size": 14})], [(bb, {"size": 13})]], size=13,
             anchor=MSO_ANCHOR.MIDDLE, space_after=2)
    return s


def s10(prs):
    s = new_slide(prs, "Veredicto: no desplegar en su forma actual", NOTES[10])
    text(s, MX, 1.2, CW, 0.7, [[("Solo un piloto en dos fases, como apoyo a la decisión; ", {"bold": True}),
                                  ("hoy no se cumplen C2, C3, C4 ni C7. Si falla C6, C8, C9 o C10, el piloto se detiene por completo; si falla otra condición, vuelve a la fase silenciosa.", {})]],
         size=17, anchor=MSO_ANCHOR.MIDDLE, name="Veredicto")
    conds = [
        ("C1. Validación local", "E2", "por verificar", "HGB solo si su AUROC local supera al de la RL (IC 95 % de la diferencia sobre cero); si no, RL; en ambos, AUROC local de al menos 0.70 (criterio del autor)"),
        ("C2. Equidad", "E2", "no se cumple", "ningún grupo fiable con IC 95 % por paciente de la FNR sobre la global; propuesta: contraste de cada grupo frente al resto, con Holm"),
        ("C3. Calibración", "E2", "no se cumple", f"brecha calibrada por grupo de hasta {m('cfg_eo_difference_bound', 'f2')}, menos de la quinta parte de la tasa base"),
        ("C4. Capacidad", "E2 y P", "no se cumple",
         f"E2: marcados no mayores que las llamadas medidas ({m('impact_per1000_flagged', 'int')} con el umbral auditado, {m('capval_flagged_per1000', 'int')} con el corte de validación; {m('impact_per1000_capacity', 'int')} supuestas); P: al menos el 90 % de las llamadas en plazo y medir con grupo de comparación si reducen reingresos"),
        ("C5. Supervisión", "P", "por verificar", "anulación con motivo; auditoría con casos de control si la aceptación supera el 95 % en un mes"),
        ("C6. Privacidad", "E1", "parcial", "sin pagador; seudonimización; k de al menos cinco en lo publicado; evaluación de impacto; registros de seis meses"),
        ("C7. Robustez", "E2", "no se cumple",
         f"ruido σ = 0.5 como máximo el 10 % (hoy {m('noise_flip_pct_sigma_0_5', 'f2')} %); un conteo en una unidad como máximo el 5 % (hoy {m('adv_flip_pct_1unit', 'f2')} %)"),
        ("C8. Trazabilidad", "E1", "parcial", "registro de solo anexado y ficha de modelo con prueba de fidelidad"),
        ("C9. Reclamación", "E1", "pendiente", "comité con pacientes y veto; aviso y opción de rechazar el seguimiento; canal de reclamo; conciliación (Ley 3131)"),
        ("C10. Finalidad", "E1", "pendiente", "prohibición contractual del uso del puntaje para primas"),
    ]
    rows = [["Condición", "Fase", "Hoy", "Evidencia o criterio"]] + [list(c_) for c_ in conds]
    table(s, MX, 1.95, [1.9, 0.7, 1.2, CW - 3.8], rows, [0.36] + [0.385] * 10, size=12, name="Tabla condiciones",
          bold_first_col=True)
    text(s, MX, 6.62, CW, 0.4,
         "E1: antes de la fase silenciosa; E2: antes de la asistida; P: durante el uso. Umbrales propuestos por el autor, a fijar con el hospital. Propuestas: la jefatura clínica podría detener el piloto y el comité de ética vetarlo; indicador social de la fase silenciosa: marcados sin medio de contacto.",
         size=12, color=MUTED)
    return s


def s11(prs):
    s = new_slide(prs, "Gracias: ¿preguntas?", NOTES[11])
    lw = 5.4
    text(s, MX, 1.5, lw, 0.4, "Repositorio público", size=20, bold=True, color=INK)
    text(s, MX, 2.0, lw, 1.3, "Código y resultados del proyecto", size=30, bold=True, color=INK, line_spacing=0.95)
    text(s, MX, 3.5, lw, 0.3, "Repositorio", size=14, bold=True, color=INK)
    tb = text(s, MX, 3.82, lw, 0.6, REPO_URL, size=14, color=INK, name="Enlace repositorio")
    for r in tb.text_frame.paragraphs[0].runs:
        r.hyperlink.address = REPO_URL
    text(s, MX, 4.6, lw, 0.3, "Material suplementario", size=14, bold=True, color=INK)
    tb2 = text(s, MX, 4.92, lw, 0.9, [REPO_URL, SUPP_URL[len(REPO_URL):]], size=14, color=INK,
               name="Enlace material suplementario")
    for para in tb2.text_frame.paragraphs:  # displayed on two lines; both runs link to the full URL
        for r in para.runs:
            r.hyperlink.address = SUPP_URL
    text(s, MX, 6.2, lw, 0.4, "José Alfredo Zambrana Cruz", size=16, color=INK)
    x2 = MX + lw + 0.5
    rw = W - MX - x2
    text(s, x2, 1.5, rw, 0.4, "Referencias clave", size=20, bold=True, color=INK)
    refs = [
        ("Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019a).",
         " Dissecting racial bias in an algorithm used to manage the health of populations. Science."),
        ("Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019b).",
         " Dissecting racial bias in an algorithm used to manage the health of populations: Public release synthetic data and code [Conjunto de datos]. GitLab."),
        ("Kleinberg, J., Mullainathan, S. y Raghavan, M. (2017).",
         " Inherent trade-offs in the fair determination of risk scores. ITCS."),
        ("Chouldechova, A. (2017).",
         " Fair prediction with disparate impact: A study of bias in recidivism prediction instruments. Big Data."),
        ("Clore, J., Cios, K., DeShazo, J. y Strack, B. (2014).",
         " Diabetes 130-US hospitals for years 1999–2008 [Conjunto de datos]. UCI Machine Learning Repository."),
        ("Reglamento (UE) 2024/1689 del Parlamento Europeo y del Consejo, de 13 de junio de 2024, por el que se establecen normas armonizadas en materia de inteligencia artificial (Reglamento de Inteligencia Artificial),",
         " Diario Oficial de la Unión Europea, L 2024/1689 (2024). https://data.europa.eu/eli/reg/2024/1689/oj"),
    ]
    text(s, x2, 2.05, rw, 4.8, [[(a, {"bold": True}), (b, {})] for a, b in refs], size=14, space_after=6)
    return s


# ---------------------------------------------------------------- notes (Spanish speaker script)
NOTES = {
1: "Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Lo audité con datos públicos de {{m:n_clean:int}} encuentros hospitalarios, en los quince contenidos de una auditoría ética. Soy José Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, con mi auditoría para el curso de Aspectos éticos y sociales de la IA.",
2: "GlucoReadmit no decide: sugiere. Al firmarse el alta mostraría al profesional la probabilidad calibrada de reingreso a 30 días, y él confirmaría o anularía la sugerencia, con motivo. Su objetivo es de beneficencia: con una capacidad supuesta de {{m:impact_per1000_capacity:int}} llamadas por cada mil altas, priorizar a quienes tienen mayor riesgo estimado de reingreso, que no equivale a mayor necesidad, sin que ningún grupo fiable tenga un intervalo por paciente de la tasa de falsos negativos sobre la global. Con la capacidad supuesta, no se cumple, por el tramo de ochenta a noventa; queda al borde de la significación tras Holm, p de {{m:gvr_cap_age_group_80_90_p_holm:f3}} con {{m:gvr_cap_n_hypotheses:int}} hipótesis distintas; la precisión del bootstrap no permite separarlo de 0.05: indicio fuerte, no demostración. El Reglamento europeo no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones; no rige en Bolivia y lo uso como referencia. Del marco del curso, supervisión humana y explicabilidad, lo aplico por analogía.",
3: "Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente es quien asume el falso negativo. Los datos son {{m:n_clean:int}} encuentros de {{m:n_patients:int}} pacientes, con una tasa base de reingreso de {{m:readmit_rate_clean:pct2}}. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Falta el nivel socioeconómico, y quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses de 1999 a 2008, sin representar a los grupos protegidos en Bolivia.",
4: "Con el umbral auditado, por sexo hay un indicio: {{m:fair_gender_fnr_max:f3}} en hombres y {{m:fair_gender_fnr_min:f3}} en mujeres, diferencia de {{m:cluster_fnr_gap_gender:f3}}, intervalo de {{m:cluster_fnr_gap_gender_ci_low:f3}} a {{m:cluster_fnr_gap_gender_ci_high:f3}}, que no sobrevive a Holm, {{m:gvr_youden_gender_Male_p_holm:f3}}. Con la capacidad supuesta la diferencia es {{m:cluster_cap_fnr_gap_gender:f3}}, con intervalo de {{m:cluster_cap_fnr_gap_gender_ci_low:f3}} a {{m:cluster_cap_fnr_gap_gender_ci_high:f3}}: incluye el cero. Por edad, el tramo de ochenta a noventa años tiene {{m:cluster_cap_fnr_age_group_80_90:f3}}, intervalo de {{m:cluster_cap_fnr_age_group_80_90_ci_low:f3}} a {{m:cluster_cap_fnr_age_group_80_90_ci_high:f3}}: es el único con todo el intervalo sobre la global, {{m:cluster_cap_fnr_overall:f3}}. Frente al resto, la diferencia es {{m:gvr_cap_age_group_80_90_diff:f3}}; queda al borde de la significación tras Holm, p de {{m:gvr_cap_age_group_80_90_p_holm:f3}} con {{m:gvr_cap_n_hypotheses:int}} hipótesis distintas; el bootstrap no permite separarlo de 0.05: indicio fuerte, no demostración. El Teorema de Imposibilidad obliga a elegir: salvo predicción perfecta o tasas base iguales, ningún puntaje cumple a la vez calibración por grupo y balance de las clases.",
5: "El sistema nunca recibe la raza: es fairness through unawareness. Pero sus entradas distinguen la raza blanca de la afroamericana con un AUROC de {{m:race_leakage_auc:f3}}. Sin los cinco proxies principales, solo baja a {{m:race_leakage_auc_without_top5:f3}}. Sin solo el pagador, la fuga baja a {{m:abl_nopayer_race_leakage_auc:f3}}: la ceguera no basta. Es una vía de discriminación indirecta, sin perjuicio racial demostrado: la FNR es {{m:cluster_fnr_race_AfricanAmerican:f3}} en afroamericanos y {{m:cluster_fnr_race_Caucasian:f3}} en blancos. A la derecha, el caso de Obermeyer, con datos sintéticos: con el costo como etiqueta, los pacientes negros son el {{m:obermeyer_black_share_top3_cost:pct2}} del tres por ciento de mayor riesgo; con la necesidad, el {{m:obermeyer_black_share_top3_need:pct2}}.",
6: "En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal. Pero plausibilidad no es fidelidad: en la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un {{m:cf_payer_flip_pct_max:f2}} por ciento de las decisiones cambia. En privacidad, con nueve cuasi-identificadores, el conjunto que llamo QI3, el {{m:kanon_qi3_pct_unique:f2}} por ciento de los pacientes es único en la muestra: no mide la reidentificación, pero desidentificar no la impide. El ataque de inferencia de membresía queda en {{m:mia_auc_hgb:f3}}, el azar.",
7: "A la izquierda, la demo. Una banda fija enviaría a revisión del médico el {{m:abstention_pct_escalated:f2}} por ciento de los casos. Esa capacidad de revisión no se midió, y no se compara con la de llamadas. El paciente {{m:shap_example_index:int}} tiene probabilidad {{m:shap_example_prob_raw:f3}}, sobre el umbral de Youden, {{m:hgb_threshold:f3}}, pero queda bajo el corte de la capacidad supuesta, {{m:cap_score_cutoff:f3}}: no recibiría llamada. Con entradas triplicadas, el detector solo señala el {{m:ood_cal_pct_flagged_ood:f2}} por ciento: un fracaso silencioso. La evasión, cambiar en una unidad un conteo, desmarca al {{m:adv_flip_pct_1unit:f2}} por ciento de una muestra de marcados y, con la capacidad supuesta, al {{m:adv_cap_flip_pct_1unit:f2}} por ciento. Responsibility, del proveedor; Accountability, del profesional y la institución; Liability, en Bolivia, derecho de daños: Código Civil, artículos 984 y 992, y Constitución, artículo 113.",
8: "Por cada mil altas habría {{m:impact_per1000_readmissions:int}} reingresos. Con Youden el sistema marca a {{m:impact_per1000_flagged:int}}, detecta {{m:impact_per1000_detected:int}} y pierde {{m:impact_per1000_missed:int}}, pero pide {{m:impact_per1000_capacity_excess:int}} llamadas más que la capacidad supuesta de {{m:impact_per1000_capacity:int}}. Con esa capacidad detecta solo {{m:cap_detected_per1000:int}} de {{m:cap_readmissions_per1000:int}} y pierde {{m:cap_missed_per1000:int}}. Por edad, las pérdidas son {{m:impact_cap_missed_per1000_age_lt40:int}}, {{m:impact_cap_missed_per1000_age_40_69:int}} y {{m:impact_cap_missed_per1000_age_ge70:int}} en menores de 40, de 40 a 69 y de 70 o más, con {{m:impact_cap_false_positives_per1000_age_lt40:int}}, {{m:impact_cap_false_positives_per1000_age_40_69:int}} y {{m:impact_cap_false_positives_per1000_age_ge70:int}} falsos positivos. Con el corte fijado en validación, la prueba marca {{m:capval_flagged_per1000:int}}, detecta {{m:capval_detected_per1000:int}} y pierde {{m:capval_missed_per1000:int}}. A la derecha, la matriz de riesgos: son críticos cuatro, y el de mayor impacto potencial es el uso por aseguradoras, el redlining digital.",
9: "¿Cuánto cuesta la equidad? La reponderación baja la brecha por edad, de {{c:mitigation.csv:delta_tpr:5:f3}} a {{c:mitigation.csv:delta_tpr:6:f3}}, sin perder exactitud; en raza la baja, de {{c:mitigation.csv:delta_tpr:0:f3}} a {{c:mitigation.csv:delta_tpr:1:f3}}, pero marca a más de la mitad de las altas; su ΔFPR, de {{c:mitigation.csv:delta_fpr:0:f3}} a {{c:mitigation.csv:delta_fpr:1:f3}}, no es una diferencia demostrada: el intervalo pareado incluye el cero. Los umbrales por grupo mejoran sexo y edad, pero empeoran raza, de {{c:mitigation.csv:delta_tpr:0:f3}} a {{c:mitigation.csv:delta_tpr:4:f3}}. CorrelationRemover mejora raza, pero casi duplica su ΔFPR, de {{c:mitigation.csv:delta_fpr:0:f3}} a {{c:mitigation.csv:delta_fpr:2:f3}}, y en edad no mejora: de {{c:mitigation.csv:delta_tpr:5:f3}} a {{c:mitigation.csv:delta_tpr:7:f3}}. Ambos usan el atributo sensible y tratan distinto a pacientes idénticos. Remuestreé pacientes sobre las mismas predicciones, con {{m:mitigp_n_comparisons:int}} comparaciones sin corrección. En ΔTPR, ninguno de doce intervalos excluye el cero: no se demuestra reducción. En ΔFPR, {{m:mitigp_n_ci_excludes_zero:int}} de doce lo excluyen: ocho la reducen y dos la aumentan, en raza CorrelationRemover y los umbrales por grupo.",
10: "Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. La alternativa es un piloto de apoyo en dos fases, una silenciosa que calcula sin sugerir y otra asistida. Hoy fallan equidad, calibración, capacidad, con {{m:impact_per1000_flagged:int}} marcados con el umbral auditado y {{m:capval_flagged_per1000:int}} con el corte fijado en validación, frente a {{m:impact_per1000_capacity:int}} llamadas supuestas, y robustez. En C1, la caja negra solo se usa si su AUROC local supera al de la regresión logística, con el intervalo de la diferencia sobre cero; si no, la regresión, y en ambos casos AUROC local de al menos 0.70, criterio del autor. En C2 propongo contrastar cada grupo con el resto, con Holm. En C4, medir con un grupo de comparación si las llamadas reducen reingresos; en C9, aviso y opción de rechazar el seguimiento. La jefatura clínica podría detener el piloto y el comité de ética vetarlo. Si falla privacidad, trazabilidad, reclamación o finalidad, se detiene por completo; si falla otra, vuelve a la fase silenciosa.",
11: "Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide distinguir la raza blanca de la afroamericana, sin perjuicio racial demostrado; que hay indicios, no hechos, de que los falsos negativos recaen más en hombres con el umbral auditado y en el tramo de ochenta a noventa años con la capacidad supuesta; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. Código y suplemento, en pantalla. Abajo dejo las referencias clave. Muchas gracias; con gusto respondo sus preguntas.",
}


def _blacken_hyperlinks(path: Path) -> None:
    """Theme hlink/folHlink -> near-black so links are not coloured (they stay underlined)."""
    import shutil
    import zipfile
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename.startswith("ppt/theme/theme"):
                t = data.decode("utf-8")
                t = re.sub(r"(<a:hlink>\s*<a:srgbClr val=\")[0-9A-Fa-f]{6}", r"\g<1>111111", t)
                t = re.sub(r"(<a:folHlink>\s*<a:srgbClr val=\")[0-9A-Fa-f]{6}", r"\g<1>111111", t)
                data = t.encode("utf-8")
            zout.writestr(it, data)
    shutil.move(tmp, path)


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
    prs.core_properties.author = "José Alfredo Zambrana Cruz"
    prs.core_properties.language = "es-BO"
    out = OUT / "presentacion.pptx"
    prs.save(out)
    _blacken_hyperlinks(out)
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
