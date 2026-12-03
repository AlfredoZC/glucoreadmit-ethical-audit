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
        [("Jose Alfredo Zambrana Cruz", {"bold": True, "size": 18})],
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
    text(s, MX, 3.6, CW, 0.4, "Objetivo: concentrar el seguimiento en quienes más lo necesitan.", size=20,
         color=INK, bold=True)
    cw = (CW - 0.3) / 2
    cards = [("Clasificación de riesgo",
              "Previsiblemente de alto riesgo según el Reglamento (UE) 2024/1689: no figura en el listado, pero lo sería si una autoridad pública lo usara para decidir prestaciones sanitarias. La auditoría lo trata como de alto riesgo."),
             ("Marco de decisión del curso",
              "Diagnosis médica = crítico, así que supervisión humana (HITL) y explicabilidad (XAI).")]
    for i, (a, b) in enumerate(cards):
        x = MX + i * (cw + 0.3)
        box(s, x, 4.3, cw, 2.2, name="Tarjeta riesgo")
        text(s, x + 0.3, 4.55, cw - 0.6, 0.4, a, size=18, bold=True, color=INK)
        text(s, x + 0.3, 5.0, cw - 0.6, 1.35, b, size=16, color=INK)
    return s


def s03(prs):
    s = new_slide(prs, "Datos amplios, pero sin nivel socioeconómico", NOTES[3])
    text(s, MX, 1.4, 7.0, 0.65, "Nueve actores, más comité, aseguradoras y reguladores; el paciente, con menos voz, asume el falso negativo",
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
    fw = fh * 1800 / 1440
    box(s, MX, 1.4, fw + 0.1, fh + 0.1, name="Panel figura")
    picture(s, FIG / "article_fnr_reliable.png", MX + 0.05, 1.45, h=fh, name="Figura FNR por grupo fiable",
            alt="Tasa de falsos negativos por raza, sexo y edad con intervalos de confianza, solo grupos fiables")
    x2 = MX + fw + 0.1 + 0.3
    rw = W - MX - x2
    ch, g = 1.22, 0.14
    cards = [
        ("Sexo: el hallazgo robusto",
         f"Hombres {m('fair_gender_fnr_max')} frente a mujeres {m('fair_gender_fnr_min')}; el intervalo de los hombres excluye la FNR global ({m('fair_overall_fnr')})."),
        ("Edad: no son los mayores",
         f"La brecha (ΔTPR {m('fair_age_delta_tpr')}) viene del tramo [20-30), pequeño: FNR {m('fair_age_fnr_min')}. No hay desventaja demostrada para los mayores."),
        ("Raza: frágil",
         f"ΔTPR {m('fair_race_delta_tpr')}; depende del grupo hispano y de intervalos amplios."),
        ("El falso negativo", "es el paciente sin seguimiento: por eso se prioriza la FNR."),
    ]
    for i, (a, b) in enumerate(cards):
        y = 1.4 + i * (ch + g)
        box(s, x2, y, rw, ch, name=f"Hallazgo {a}")
        text(s, x2 + 0.2, y + 0.08, rw - 0.4, ch - 0.16, [[(a, {"bold": True, "size": 15})], [(b, {"size": 14})]],
             size=14, anchor=MSO_ANCHOR.MIDDLE, space_after=2)
    return s


def s05(prs):
    s = new_slide(prs, "Ser ciego a la raza no evita la discriminación", NOTES[5])
    lw = 6.0
    box(s, MX, 1.5, lw, 5.3, name="Panel proxies")
    text(s, MX + 0.3, 1.65, lw - 0.6, 0.7, "Sin recibir la raza, las entradas la reconstruyen (AUROC)", size=18,
         bold=True, color=INK)
    text(s, MX + 0.3, 2.3, lw - 0.6, 1.0, m("race_leakage_auc"), size=60, bold=True, color=INK)
    text(s, MX + 0.3, 3.45, lw - 0.6, 1.2, [
        [("Sin los cinco proxies sigue en ", {}), (m("race_leakage_auc_without_top5"), {"bold": True})],
        [("Sin solo el pagador: fuga ", {}), (m("abl_nopayer_race_leakage_auc"), {"bold": True}),
         (", AUROC del modelo ", {}), (m("abl_nopayer_auroc"), {"bold": True})]], size=18, space_after=4)
    proxies = ["Especialidad médica", "Pagador (seguro)", "Tipo de admisión", "Origen de admisión",
               "Cantidad de diagnósticos"]
    cx, cy = MX + 0.3, 4.9
    pos = [(0, 0, 2.6), (2.75, 0, 2.35), (0, 0.6, 2.3), (2.45, 0.6, 2.65), (0, 1.2, 3.2)]
    for (dx, dy, wd), p in zip(pos, proxies):
        sh = box(s, cx + dx, cy + dy, wd, 0.5, name="Proxy")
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
    text(s, x2 + 0.3, 5.55, rw - 0.6, 1.0, "El costo como etiqueta lo subestima: el proxy hereda la desigualdad.",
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
    text(s, xs[1] + 0.25, 2.5, cw - 0.5, 1.0, m("cf_payer_flip_pct_max", "f2") + " %", size=44, bold=True,
         color=INK)
    text(s, xs[1] + 0.25, 3.7, cw - 0.5, 2.8,
         "de las decisiones cambia al cambiar solo el seguro del paciente: el promedio global oculta efectos individuales.", size=20)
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
    text(s, MX, 1.5 + hh + 0.12, pw, 0.3, "Demo: la decisión del profesional queda registrada", size=12, color=MUTED)
    ry = 1.5 + hh + 0.45
    cwr = pw / 3
    table(s, MX, ry, [cwr] * 3, [["Responsibility", "Accountability", "Liability"],
                                 ["el proveedor", "el profesional y la institución que despliega",
                                  "la institución y, por defectos, el proveedor"]], [0.36, 0.9], size=13,
          name="Tabla R/A/L")
    x2 = MX + pw + 0.45
    rw = W - MX - x2
    rows = [
        ("Calibración (Brier)", f"{m('brier_test_raw')} → {m('brier_test_calibrated')}",
         "Probabilidades confiables tras calibrar."),
        ("Ilusión de certeza", f"{m('id_mean_prob')} → {m('ood_mean_prob')}",
         "Fuera de distribución, el riesgo medio sube."),
        ("Abstención de banda fija", m("abstention_pct_escalated", "f2") + " % escalado",
         f"Inviable: la capacidad humana es {m('abstention_cap10_pct_escalated', 'int')} %."),
        ("Evasión: un conteo editable, una unidad", m("adv_flip_pct_1unit", "f2") + " % desmarcado",
         "de los pacientes marcados: un error de registro saca a alguien."),
    ]
    yy, rh = 1.45, 1.28
    for a, big, small in rows:
        box(s, x2, yy, rw, rh, name="Fila cifra")
        text(s, x2 + 0.25, yy + 0.08, rw - 0.5, 0.3, a, size=15, bold=True, color=INK)
        text(s, x2 + 0.25, yy + 0.38, rw - 0.5, 0.5, big, size=28, bold=True, color=INK)
        text(s, x2 + 0.25, yy + 0.9, rw - 0.5, 0.3, small, size=14, color=INK)
        yy += rh + 0.1
    return s


def s08(prs):
    s = new_slide(prs, "Impacto y riesgos: qué se pierde y qué falla", NOTES[8])
    lw = 5.3
    text(s, MX, 1.4, lw, 0.4, "Impacto por cada 1 000 altas", size=18, bold=True, color=INK)
    rows = [["Indicador", "Hoy"],
            ["Reingresos esperados", m("impact_per1000_readmissions", "int")],
            ["Detectados", m("impact_per1000_detected", "int")],
            ["Perdidos (falsos negativos)", m("impact_per1000_missed", "int")],
            ["Marcados", m("impact_per1000_flagged", "int")],
            ["Falsos positivos", m("impact_per1000_false_positives", "int")],
            ["Llamadas posibles (capacidad)", m("impact_per1000_capacity", "int")]]
    table(s, MX, 1.9, [lw - 1.3, 1.3], rows, [0.42] + [0.5] * 6, size=16, name="Tabla impacto")
    text(s, MX, 5.45, lw, 1.3,
         f"{m('impact_per1000_calls_per_detected', 'f2')} llamadas por reingreso detectado; "
         f"{m('impact_per1000_capacity_excess', 'int')} llamadas sobre la capacidad. Quien no recibe "
         "llamada queda sin seguimiento.", size=16, color=INK)
    # risk matrix (chart: shade = risk level; P x I, article scale)
    gx, gy, cell_w, cell_h = 7.75, 1.9, 1.65, 1.2
    text(s, gx, 1.4, 3 * cell_w, 0.4, "Riesgos: probabilidad × impacto", size=18, bold=True, color=INK)
    crit, alto = "E9A998", "F6E4DE"
    grid = [  # rows: P = A, M ; cols: I = M, A, MA
        [(alto, "C3, C8"), (crit, "C1, C2, C4"), (crit, "")],
        [(alto, ""), (alto, "C5, C6, C7, C9"), (crit, "C10")],
    ]
    for r_, row in enumerate(grid):
        for c_, (col, lab) in enumerate(row):
            cell = box(s, gx + c_ * cell_w, gy + r_ * cell_h, cell_w - 0.06, cell_h - 0.06, fill=col, line=None,
                       name="Celda matriz")
            if lab:
                label_in(cell, lab, size=16, color=INK, bold=True)
    for r_, p in enumerate(["A", "M"]):
        text(s, gx - 0.45, gy + r_ * cell_h, 0.35, cell_h - 0.06, p, size=16, bold=True, align=PP_ALIGN.RIGHT,
             anchor=MSO_ANCHOR.MIDDLE)
    for c_, i_ in enumerate(["M", "A", "MA"]):
        text(s, gx + c_ * cell_w, gy + 2 * cell_h + 0.02, cell_w - 0.06, 0.3, i_, size=16, bold=True,
             align=PP_ALIGN.CENTER)
    text(s, gx - 0.45, gy + 2 * cell_h + 0.38, 3 * cell_w + 0.45, 0.5,
         "P: A si se observa en esta auditoría, M si requiere un ataque o un hecho futuro. I: M reversible, A daño a un grupo, MA grave y masivo.",
         size=12, color=MUTED)
    text(s, gx - 0.45, 5.3, 3 * cell_w + 0.45, 1.5, [
        [("Críticos (cuatro): ", {"bold": True}),
         ("C1 transferencia sin validar, C2 discriminación indirecta, C4 supervisión inviable y C10 uso por aseguradoras (redlining digital).", {})]],
        size=15, color=INK)
    return s


def s09(prs):
    s = new_slide(prs, "Mitigación: cuánto cuesta la equidad", NOTES[9])
    fw = 9.4
    fh = fw * 1560 / 3750
    box(s, MX, 1.35, CW, fh + 0.14, name="Panel Pareto")
    picture(s, FIG / "pareto_tradeoff.png", MX + (CW - fw) / 2, 1.42, w=fw, name="Figura Pareto",
            alt="Compromiso entre brecha de TPR y exactitud balanceada para cada mitigación")
    yb = 1.35 + fh + 0.14 + 0.13
    hb = 6.9 - yb
    cw3, g3 = (CW - 0.4) / 3, 0.2
    cards = [("Reponderación",
              f"Edad: ΔTPR {m('mitig_age_baseline_delta_tpr')} → {m('mitig_age_reweighing_delta_tpr')} sin perder exactitud. "
              f"Raza: sensibilidad {m('mitig_race_reweighing_recall')}, marca a más de la mitad de las altas."),
             ("Umbrales por grupo y CorrelationRemover", "Menor brecha, pero usan el atributo al decidir: pacientes clínicamente idénticos, trato distinto."),
             ("Intervalos de confianza", "Todos se superponen con la línea base: ninguna mitigación es concluyente.")]
    for i, (a, bb) in enumerate(cards):
        x = MX + i * (cw3 + g3)
        box(s, x, yb, cw3, hb, name=a)
        text(s, x + 0.2, yb + 0.04, cw3 - 0.4, hb - 0.08,
             [[(a, {"bold": True, "size": 15})], [(bb, {"size": 14})]], size=14,
             anchor=MSO_ANCHOR.MIDDLE, space_after=2)
    return s


def s10(prs):
    s = new_slide(prs, "Veredicto: no desplegar en su forma actual", NOTES[10])
    text(s, MX, 1.3, CW, 0.85, [[("Solo como apoyo a la decisión, en un piloto local que cumpla C1 a C10; ", {"bold": True}),
                                 ("hoy no se cumplen C2, C3, C4 ni C7. Si una condición falla, el piloto se detiene.", {})]],
         size=19, anchor=MSO_ANCHOR.MIDDLE, name="Veredicto")
    conds = [
        ("C1. Validación local", "por verificar", "AUROC local con IC no menor que el de la regresión logística"),
        ("C2. Equidad", "no se cumple", "los hombres superan la FNR global con intervalo de confianza"),
        ("C3. Calibración", "no se cumple", "brecha de calibración por grupo sobre el límite (material suplementario)"),
        ("C4. Capacidad", "no se cumple",
         f"{m('impact_per1000_flagged', 'int')} marcados frente a {m('impact_per1000_capacity', 'int')} llamadas por cada 1 000 altas"),
        ("C5. Supervisión", "por verificar", "anulación con motivo; auditoría si la aceptación es casi total"),
        ("C6. Privacidad", "parcial", "sin pagador, seudonimización y evaluación de impacto"),
        ("C7. Robustez", "no se cumple",
         f"ruido {m('noise_flip_pct_sigma_0_5', 'f2')} % y evasión {m('adv_flip_pct_1unit', 'f2')} % de decisiones cambiadas"),
        ("C8. Trazabilidad", "parcial", "registro inmutable de quién, qué, cuándo y por qué; ficha de modelo"),
        ("C9. Reclamación", "pendiente", "comité con pacientes y canal de reclamo"),
        ("C10. Finalidad", "pendiente", "prohibición contractual del uso del puntaje para primas"),
    ]
    rows = [["Condición", "Hoy", "Evidencia o criterio"]] + [list(c_) for c_ in conds]
    table(s, MX, 2.25, [2.7, 1.7, CW - 4.4], rows, [0.38] + [0.41] * 10, size=14, name="Tabla condiciones",
          bold_first_col=True)
    return s


def s11(prs):
    s = new_slide(prs, "Gracias: ¿preguntas?", NOTES[11])
    lw = 5.4
    text(s, MX, 1.5, lw, 0.4, "Código, datos y resultados", size=20, bold=True, color=INK)
    text(s, MX, 2.0, lw, 1.3, "Todo es reproducible y abierto", size=30, bold=True, color=INK, line_spacing=0.95)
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
    text(s, MX, 6.2, lw, 0.4, "Jose Alfredo Zambrana Cruz", size=16, color=INK)
    x2 = MX + lw + 0.5
    rw = W - MX - x2
    text(s, x2, 1.5, rw, 0.4, "Referencias clave", size=20, bold=True, color=INK)
    refs = [
        ("Obermeyer, Z., Powers, B., Vogeli, C., & Mullainathan, S. (2019).",
         " Dissecting racial bias in an algorithm used to manage the health of populations. Science."),
        ("Kleinberg, J., Mullainathan, S., & Raghavan, M. (2017).",
         " Inherent trade-offs in the fair determination of risk scores. ITCS."),
        ("Ghassemi, M., Oakden-Rayner, L., & Beam, A. L. (2021).",
         " The false hope of current approaches to explainable AI in health care. The Lancet Digital Health."),
        ("Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014).",
         " Diabetes 130-US hospitals for years 1999–2008 [Conjunto de datos]. UCI Machine Learning Repository."),
        ("Unión Europea. (2024).", " Reglamento (UE) 2024/1689 (Ley de IA)."),
    ]
    text(s, x2, 2.05, rw, 4.8, [[(a, {"bold": True}), (b, {})] for a, b in refs], size=16, space_after=9)
    return s


# ---------------------------------------------------------------- notes (Spanish speaker script)
NOTES = {
1: "Buenas tardes. Les planteo una pregunta simple: ¿desplegaríamos GlucoReadmit? Es un sistema hipotético de inteligencia artificial que, al momento del alta, estima el riesgo de que un paciente con diabetes reingrese al hospital en 30 días. Para auditarlo usé datos públicos de {{m:n_clean:int}} encuentros hospitalarios y lo revisé en los quince contenidos de una auditoría ética, desde los sesgos hasta la responsabilidad. En los próximos minutos veremos a quién le falla más, por qué quitar la raza no alcanza y cuánto cuesta corregirlo. Y al final les doy mi veredicto. Soy Jose Alfredo Zambrana Cruz, de Ingeniería en Inteligencia Artificial, y esta es mi auditoría para el curso de Aspectos éticos y sociales de la IA.",
2: "GlucoReadmit no decide: sugiere. Al firmarse el alta, recibe diagnósticos, medicación y destino, y devuelve una probabilidad calibrada de reingreso; el profesional clínico confirma o anula la sugerencia, con motivo. Su objetivo es de beneficencia: concentrar llamadas y citas tempranas en quienes más lo necesitan. En cuanto al nivel de riesgo, el Reglamento europeo de inteligencia artificial no lo lista, pero sería de alto riesgo si una autoridad pública lo usara para decidir el acceso a prestaciones sanitarias, o como software de un producto sanitario; como su error recae sobre la salud, la auditoría lo trata como de alto riesgo. Y en el marco de decisión del curso, una diagnosis médica es crítica: supervisión humana, HITL, y explicabilidad, XAI. Con esa vara vamos a medirlo.",
3: "Intervienen nueve actores: hospitales, equipo de datos, desarrollador, proveedor del modelo, integrador, empresa, institución que despliega, profesional clínico y paciente, más el comité, las aseguradoras y los reguladores. El paciente, con menos voz, es quien asume el falso negativo. Los datos son {{m:n_clean:int}} encuentros de {{m:n_patients:int}} pacientes, con una tasa base de reingreso de {{m:readmit_rate_clean:pct2}}. Son datos de salud, categoría especial del artículo 9 del RGPD, reutilizados sin consentimiento individual. Faltan el nivel socioeconómico y, además, la etiqueta solo ve reingresos en la misma red: quien reingresa en otro centro cuenta como negativo. Son datos estadounidenses, de 1999 a 2008, y sus categorías raciales no representan a los grupos protegidos en Bolivia.",
4: "Aquí está el hallazgo central de fairness. Cada punto es la tasa de falsos negativos de un grupo con muestra suficiente; la línea punteada es la tasa global, {{m:fair_overall_fnr:f3}}. El hallazgo robusto es por sexo: los hombres tienen una FNR de {{m:fair_gender_fnr_max:f3}}, con un intervalo que excluye la global, y las mujeres de {{m:fair_gender_fnr_min:f3}}. La brecha por edad, Delta TPR de {{m:fair_age_delta_tpr:f3}}, es la mayor, pero proviene de un solo tramo pequeño, de veinte a treinta años, con una FNR de {{m:fair_age_fnr_min:f3}}: no hay desventaja demostrada para los mayores. La brecha racial, Delta TPR de {{m:fair_race_delta_tpr:f3}}, depende del grupo hispano y es frágil. Prioricé la FNR porque el falso negativo es el paciente sin seguimiento; elegir qué error minimizar es una declaración de valores morales, y el teorema de imposibilidad impide cumplirlo todo a la vez.",
5: "El sistema nunca recibe la raza: es fairness through unawareness. Pero la raza no está en X y, aun así, la probabilidad de la raza dado X es alta: las entradas la reconstruyen con un AUROC de {{m:race_leakage_auc:f3}}. Aun quitando los cinco proxies principales, solo baja a {{m:race_leakage_auc_without_top5:f3}}. Retirar solo el pagador cuesta poca discriminación, con un AUROC de {{m:abl_nopayer_auroc:f3}} frente a {{m:hgb_test_auroc:f3}}, y baja la fuga a {{m:abl_nopayer_race_leakage_auc:f3}}: la ceguera no basta, pero quitar el pagador ayuda. A la derecha, el caso de Obermeyer, con datos sintéticos: cuando la etiqueta es el costo, los pacientes negros son el {{m:obermeyer_black_share_top3_cost:pct2}} del tres por ciento de mayor riesgo; con la necesidad llegan al {{m:obermeyer_black_share_top3_need:pct2}}. La etiqueta también discrimina.",
6: "En explicabilidad, SHAP muestra que lo que más pesa es plausible: hospitalizaciones previas, destino al alta y diagnóstico principal, con una importancia de {{c:shap_global_importance.csv:mean_abs_shap:0:f3}} para la primera. Pero la importancia global promedia y esconde lo individual: plausibilidad no es fidelidad. En la prueba contrafactual cambiamos solo el seguro del paciente, y hasta un {{m:cf_payer_flip_pct_max:f2}} por ciento de las decisiones cambia. El seguro, un proxy socioeconómico, mueve sugerencias que la explicación global no deja ver. En privacidad, con tres atributos casi nadie es único, pero con nueve cuasi-identificadores, el conjunto que llamo QI3, el {{m:kanon_qi3_pct_unique:f2}} por ciento de los pacientes es único: seudonimizar no es anonimizar. La buena noticia: el ataque de inferencia de membresía queda en {{m:mia_auc_hgb:f3}}, casi azar.",
7: "Un humano en el circuito solo funciona si puede hacer su trabajo. Primero, calibración: el Brier baja de {{m:brier_test_raw:f3}} a {{m:brier_test_calibrated:f3}}. Segundo, ilusión de certeza: ante datos fuera de distribución, la probabilidad media sube de {{m:id_mean_prob:f3}} a {{m:ood_mean_prob:f3}} sin decir no lo sé. Tercero, una banda fija de escalamiento enviaría a un humano el {{m:abstention_pct_escalated:f2}} por ciento de los casos, frente a una capacidad del {{m:abstention_cap10_pct_escalated:int}} por ciento. Cuarto, evasión: cambiar en una unidad un solo conteo editable desmarca al {{m:adv_flip_pct_1unit:f2}} por ciento de los marcados; un error de registro puede sacar a alguien del seguimiento. La responsabilidad se reparte así: Responsibility, del proveedor; Accountability, del profesional y de la institución que despliega; y Liability, de la institución y, por defectos, del proveedor. A la izquierda, la demo con la decisión registrada.",
8: "Por cada mil altas habría {{m:impact_per1000_readmissions:int}} reingresos. El sistema marca a {{m:impact_per1000_flagged:int}}, detecta {{m:impact_per1000_detected:int}}, pierde {{m:impact_per1000_missed:int}} y genera {{m:impact_per1000_false_positives:int}} falsos positivos: {{m:impact_per1000_calls_per_detected:f2}} llamadas por reingreso detectado, con una capacidad de solo {{m:impact_per1000_capacity:int}} llamadas, o sea {{m:impact_per1000_capacity_excess:int}} de exceso. A la derecha, la matriz califica cada riesgo por probabilidad e impacto, con una escala explícita, y asigna a cada uno su condición de control. Son críticos cuatro: la transferencia sin validar, la discriminación indirecta, la supervisión inviable y el uso por aseguradoras, que sería redlining digital. En Bolivia el riesgo crece: según NCD-RisC, una de cada seis personas adultas vive con diabetes y no hay una ley integral de datos comparable al RGPD.",
9: "¿Cuánto cuesta la equidad? Comparé técnicas con atributos agrupados; por eso estas cifras no se comparan con las de la diapositiva cuatro. La reponderación reduce la brecha por edad, de {{m:mitig_age_baseline_delta_tpr:f3}} a {{m:mitig_age_reweighing_delta_tpr:f3}}, sin perder exactitud. En raza también la reduce, pero eleva la sensibilidad a {{m:mitig_race_reweighing_recall:f3}} marcando a más de la mitad de las altas, lejos de la capacidad. Los umbrales por grupo y CorrelationRemover logran brechas menores, pero usan el atributo sensible al decidir: dos pacientes clínicamente idénticos reciben trato distinto, discutible ante la ley boliviana. Y todos los intervalos se superponen con la línea base, por ejemplo de {{m:mitig_age_baseline_delta_tpr_ci_low:f3}} a {{m:mitig_age_baseline_delta_tpr_ci_high:f3}} en edad: ninguna mitigación es concluyente. La mitigación de fondo es redefinir la etiqueta.",
10: "Mi veredicto: GlucoReadmit no debería desplegarse en su forma actual. Solo como apoyo a la decisión, en un piloto local que cumpla las condiciones de la uno a la diez, y detenido si una falla. Hoy no se cumplen cuatro: equidad, porque los hombres superan la tasa global; calibración; capacidad, con {{m:impact_per1000_flagged:int}} marcados frente a {{m:impact_per1000_capacity:int}} llamadas por cada mil altas; y robustez, con {{m:noise_flip_pct_sigma_0_5:f2}} por ciento de decisiones que cambian con ruido y {{m:adv_flip_pct_1unit:f2}} por ciento con evasión. Dos están por verificar, la validación local y la supervisión; dos son parciales, privacidad y trazabilidad; y dos están pendientes, la vía de reclamación y la prohibición contractual de que una aseguradora use el puntaje para fijar primas.",
11: "Para cerrar: la auditoría muestra que excluir raza, sexo y edad no impide reconstruir la raza ni repartir de forma desigual los falsos negativos, que afectan más a los hombres; que una edición mínima de una entrada puede sacar a un paciente del seguimiento; y que la supervisión solo es significativa con capacidad. Todo lo que mostré es reproducible: el código, los datos y cada cifra salen del repositorio abierto, y el material suplementario está enlazado en pantalla. Abajo dejo las referencias clave: Obermeyer, Kleinberg, Ghassemi, el conjunto de datos de Clore y colaboradores y el Reglamento europeo de inteligencia artificial. Muchas gracias por su atención. Con gusto respondo sus preguntas.",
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
    prs.core_properties.author = "Jose Alfredo Zambrana Cruz"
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
