"""Format checker for the built manuscript (journal requirements F1-F30 + Zotero).

Usage: python paper/checks/check_format.py paper/out/articulo.docx [--pdf f.pdf]
Prints a PASS/FAIL/WARN table; exit code 1 if any check is FAIL.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.common import (ITEM_PREFIX, NBSP, NS, W, author_year, citation_items, find_hand_typed_citations,  # noqa: E402
                           fold, load_allowlist, paragraph_fields, sections, text_outside_fields, words)
from checks.check_coherence import _mask  # noqa: E402

SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"
PAGE_CONTENT_PT = 22.86 / 2.54 * 72  # usable page height (27.94 - 2 x 2.54 cm)
REQUIRED_SECTIONS = ["Introducción", "Metodología", "Resultados y discusión", "Conclusiones", "Referencias",
                     "Sobre el autor", "Financiamiento de la investigación", "Declaración de intereses",
                     "Declaración de consentimiento informado", "Derechos de uso"]
# 16 = page limit agreed with the teacher (CLI --max-pages)
LIMITS = {"pages": (6, 16), "refs": (10, 50), "abstract_words": 200, "title_words": 12, "results_pages": 3.0,
          "link_ratio": 0.9, "keywords": (3, 5)}


@dataclass
class Result:
    id: str
    name: str
    status: str  # PASS | FAIL | WARN
    detail: str = ""


# ----------------------------------------------------------------- PDF
def lo_command(docx_path: str | Path, outdir: str | Path, profile_dir: str | Path) -> list[str]:
    """LibreOffice headless command with an isolated profile (a locked default profile makes it hang/fail)."""
    return [SOFFICE, f"-env:UserInstallation=file:///{Path(profile_dir).resolve().as_posix()}", "--headless",
            "--convert-to", "pdf", "--outdir", str(outdir), str(docx_path)]


def docx_to_pdf(docx_path: str | Path, outdir: str | Path | None = None) -> Path:
    """Convert with LibreOffice; one retry with a fresh profile. Raises RuntimeError('LibreOffice ...')."""
    outdir = Path(outdir or tempfile.mkdtemp(prefix="pdfcheck_"))
    pdf = outdir / (Path(docx_path).stem + ".pdf")
    last = ""
    for attempt in range(2):
        profile = Path(tempfile.mkdtemp(prefix="lo_profile_"))
        try:
            subprocess.run(lo_command(docx_path, outdir, profile), check=True, capture_output=True, timeout=180)
            if pdf.exists():
                return pdf
            last = f"no se produjo {pdf.name}"
        except (OSError, subprocess.SubprocessError) as e:
            last = f"{type(e).__name__}: {e}"
        finally:
            shutil.rmtree(profile, ignore_errors=True)
    raise RuntimeError(f"LibreOffice falló tras 2 intentos ({last})")


def count_pages(pdf: str | Path) -> int:
    import fitz

    with fitz.open(pdf) as d:
        return len(d)


def results_length_pages(pdf: str | Path) -> float | None:
    """Length (in page-heights) between the 'Resultados' and 'Conclusiones' headings."""
    import fitz

    start = end = None
    with fitz.open(pdf) as d:
        for pi, page in enumerate(d):
            for b in page.get_text("blocks"):
                t = b[4].strip()
                if start is None and t.startswith("Resultados"):
                    start = (pi, b[1])
                elif start is not None and end is None and t == "Conclusiones":
                    end = (pi, b[1])
    if start is None or end is None:
        return None
    return (end[0] - start[0]) + (end[1] - start[1]) / PAGE_CONTENT_PT


# ----------------------------------------------------------------- checks
def _entries_for(entries: list[str], item: dict) -> list[int]:
    """Indexes of the reference entries that belong to a cited item: same first author, same year (a year suffix
    such as 2019a/2019b allowed); when several share author+year, the title tells them apart."""
    fam, yr = author_year(item)
    hits = [i for i, e in enumerate(entries) if e.startswith(fam) and re.search(rf"\({re.escape(yr)}[a-z]?\)", e)]
    if len(hits) > 1 and item.get("title"):
        by_title = [i for i in hits if fold(item["title"])[:30] in fold(entries[i])]
        hits = by_title or hits
    return hits


# ----------------------------------------------------------------- sober style
def _is_grey(hex_: str, lo: int = 0x80) -> bool:
    """Grey (R = G = B) between `lo` and white; 'auto' counts as neutral."""
    h = hex_.lstrip("#")
    if h.lower() in ("auto", ""):
        return True
    return bool(re.fullmatch(r"[0-9A-Fa-f]{6}", h)) and h[0:2].lower() == h[2:4].lower() == h[4:6].lower()         and int(h[0:2], 16) >= lo


def _effective_rgb(run, par) -> str | None:
    """Hex colour of a run (own, else paragraph style chain); None = automatic / theme text colour."""
    from docx.enum.dml import MSO_THEME_COLOR

    def of(font):
        c = font.color
        if c is None or c.type is None:
            return None, False
        if c.theme_color is not None:  # a theme colour wins over the stored rgb (Word shows the theme colour)
            return ("000000" if c.theme_color in (MSO_THEME_COLOR.TEXT_1, MSO_THEME_COLOR.DARK_1) else "THEME"), True
        return (str(c.rgb) if c.rgb is not None else None), True

    v, found = of(run.font)
    st = par.style
    while not found and st is not None:
        v, found = of(st.font)
        st = st.base_style
    return v


def style_violations(d) -> list[str]:
    """Sober-document rules: black text (hyperlinks excepted), no coloured/zebra fills (only a very light grey
    header row), no coloured borders, no paragraph borders/shading or highlight (decorative lines and boxes)."""
    bad: list[str] = []
    body = d.element.body
    ns = {"w": W}
    from docx.text.paragraph import Paragraph
    from docx.text.run import Run

    for pel in body.iter(f"{{{W}}}p"):
        par = Paragraph(pel, d)
        for rel in pel.findall("w:r", ns):  # direct runs only: hyperlink runs are not direct children
            if not "".join(rel.itertext()).strip():
                continue
            col = _effective_rgb(Run(rel, par), par)
            if col not in (None, "000000"):
                bad.append(f"texto de color {col}: {par.text[:30]!r}")
                break
    if body.xpath(".//w:pBdr"):
        bad.append("bordes de párrafo (líneas decorativas)")
    if body.xpath(".//w:highlight"):
        bad.append("texto resaltado")
    for shd in body.xpath(".//w:shd"):
        fill = shd.get(f"{{{W}}}fill") or "auto"
        if fill.lower() in ("auto", "ffffff"):
            continue
        tc = shd.getparent().getparent() if shd.getparent().tag == f"{{{W}}}tcPr" else None
        first_row = tc is not None and tc.getparent().getparent().findall(f"{{{W}}}tr")[0] is tc.getparent()
        if not (first_row and _is_grey(fill, 0xD9)):
            bad.append(f"relleno {fill} fuera de la fila de encabezado en gris muy claro")
    for col in body.xpath(".//w:tcBorders/*/@w:color | .//w:tblBorders/*/@w:color"):
        if not _is_grey(col, 0x00):
            bad.append(f"borde de color {col}")
    return bad


def run_checks(docx_path: str | Path, pdf: str | Path | None = None, skip_pdf: bool = False,
               max_pages: int | None = None) -> list[Result]:
    path = Path(docx_path)
    d = docx.Document(str(path))
    P = d.paragraphs
    texts = [p.text for p in P]
    secs = sections(d)
    fields = paragraph_fields(d)
    res: list[Result] = []

    def add(i, name, ok, detail="", warn=False):
        res.append(Result(i, name, "PASS" if ok else ("WARN" if warn else "FAIL"), detail))

    def sec_idx(name):
        return secs.get(name, [])

    # ---- front matter
    nonempty = [(i, t) for i, t in enumerate(texts) if t.strip()]
    fm = [(i, t) for i, t in nonempty if i < (sec_idx("Introducción") or [10**6])[0]]
    title_es = fm[1][1] if len(fm) > 1 else ""
    title_en = fm[2][1] if len(fm) > 2 else ""
    title_pt = fm[3][1] if len(fm) > 3 else ""
    add("F1-title", f"Título ≤ {LIMITS['title_words']} palabras", 0 < words(title_es) <= LIMITS["title_words"],
        f"{words(title_es)} palabras")
    add("F2-F3-titles", "Títulos en inglés y portugués presentes", bool(title_en.strip() and title_pt.strip()))
    rec = next((t for _, t in fm if t.startswith("Recibido:")), "")
    add("F4-received", "Recibido: dd-mm-aaaa", bool(re.fullmatch(r"Recibido: \d{2}-\d{2}-\d{4}", rec.strip())), rec)
    front = "\n".join(t for _, t in fm)
    has_orcid = "orcid.org" in front.lower()
    has_mail = bool(re.search(r"\S+@\S+\.\S+", front))
    add("F5-author", "Autor: nombre, facultad, universidad, ORCID, correo",
        has_orcid and has_mail and "Facultad" in front and "Universidad" in front,
        f"orcid={has_orcid} correo={has_mail}")

    # ---- abstracts and keywords (ES, EN, PT)
    langs = [("Resumen", "Palabras clave:", title_es), ("Abstract", "Keywords:", title_en),
             ("Resumo", "Palavras-chave:", title_pt)]
    abs_ok, abs_detail, kw_ok, kw_detail, abs_par_idx = True, [], True, [], []
    for head, kwlabel, title in langs:
        hi = next((i for i, t in fm if t.strip() == head), None)
        ki = next((i for i, t in fm if t.startswith(kwlabel)), None)
        if hi is None or ki is None:
            abs_ok = kw_ok = False
            abs_detail.append(f"{head}: falta encabezado o palabras clave")
            continue
        paras = [i for i, t in nonempty if hi < i < ki]
        abs_par_idx += paras
        text = " ".join(texts[i] for i in paras)
        n = words(text)
        has_cite = any(f.par in paras and f.instr.strip().startswith(ITEM_PREFIX) for f in fields)
        paren_cite = bool(re.search(r"\([A-ZÁÉÍÓÚ][^()]*\d{4}\)", text))
        colon_bad = re.search(r":\s+[A-ZÁÉÍÓÚÑ]", text)
        problems = []
        if len(paras) != 1:
            problems.append(f"{len(paras)} párrafos (debe ser 1)")
        if n > LIMITS["abstract_words"]:
            problems.append(f"{n} palabras")
        if has_cite or paren_cite:
            problems.append("contiene citas")
        if colon_bad:
            problems.append("mayúscula tras dos puntos")
        if problems:
            abs_ok = False
        abs_detail.append(f"{head}: {n} palabras" + (f" ({'; '.join(problems)})" if problems else ""))
        kws = [k.strip() for k in texts[ki][len(kwlabel):].split(",") if k.strip()]
        lo, hi_ = LIMITS["keywords"]
        kp = []
        if not lo <= len(kws) <= hi_:
            kp.append(f"{len(kws)} palabras clave")
        for k in kws:
            if k != k.lower():
                kp.append(f"'{k}' no está en minúsculas")
            if fold(k) not in fold(title):
                kp.append(f"'{k}' no está en el título")
            if fold(k) not in fold(text):
                kp.append(f"'{k}' no está en el resumen")
        if kp:
            kw_ok = False
        kw_detail.append(f"{head}: " + ("; ".join(kp) if kp else f"{len(kws)} ok"))
    add("F6-abstract", "Resúmenes ≤ 200 palabras, 1 párrafo, sin citas", abs_ok, " | ".join(abs_detail))
    add("F7-keywords", "3-5 palabras clave en minúscula, presentes en título y resumen", kw_ok, " | ".join(kw_detail))

    # ---- structure
    present = [h for h in REQUIRED_SECTIONS if h in secs]
    missing = [h for h in REQUIRED_SECTIONS if h not in secs]
    order = [list(secs).index(h) for h in present]
    add("F10-F29-sections", "Secciones obligatorias, en orden", not missing and order == sorted(order),
        f"faltan: {missing}" if missing else "ok")
    add("F24-no-acknowledgements", "Sin sección Agradecimientos", "Agradecimientos" not in secs)
    intro = " ".join(texts[i] for i in sec_idx("Introducción")).lower()
    add("F10-intro-course", "Introducción declara trabajo de curso/licenciatura",
        "curso" in intro and "licenciatura" in intro)
    concl = " ".join(texts[i] for i in sec_idx("Conclusiones")).lower()
    bad_c = re.search(r"se requiere(n)? más|más información|más investigación|se necesitan más", concl)
    add("F21-conclusions", "Conclusiones sin 'se requiere más información'", not bad_c, bad_c.group(0) if bad_c else "")
    about = " ".join(texts[i] for i in sec_idx("Sobre el autor"))
    add("F25-about-author", "Sobre el autor: 4-5 líneas (25-100 palabras)", 25 <= words(about) <= 100,
        f"{words(about)} palabras")
    rights = " ".join(texts[i] for i in sec_idx("Derechos de uso"))
    add("F29-rights", "Derechos de uso CC BY 4.0", "CC BY 4.0" in rights or "Creative Commons" in rights)
    heads = [p for p in P if p.style.name.startswith("Heading")]
    add("F-headings", "Sólo encabezados de nivel 1-3", all(int(p.style.name[-1]) <= 3 for p in heads))

    # ---- Zotero citations / bibliography
    item_fields = [f for f in fields if f.instr.strip().startswith(ITEM_PREFIX)]
    bib_fields = [f for f in fields if "ZOTERO_BIBL" in f.instr]
    items = [(f, it) for f in item_fields for it in citation_items(f)]
    with zipfile.ZipFile(path) as z:
        custom = z.read("docProps/custom.xml").decode("utf-8") if "docProps/custom.xml" in z.namelist() else ""
        doc_xml = z.read("word/document.xml").decode("utf-8")
        names = z.namelist()
    n_items_parse = sum(len(citation_items(f)) > 0 for f in item_fields)
    add("I3-zotero", "Campos Zotero: ≥1 ZOTERO_ITEM válido, 1 ZOTERO_BIBL, ZOTERO_PREF_1",
        bool(item_fields) and n_items_parse == len(item_fields) and len(bib_fields) == 1 and "ZOTERO_PREF_1" in custom,
        f"{len(item_fields)} citas, {len(bib_fields)} bibliografía, pref={'ZOTERO_PREF_1' in custom}")
    ref_idx = sec_idx("Referencias")
    entries = [texts[i] for i in ref_idx if texts[i].strip()]
    lo, hi_ = LIMITS["refs"]
    add("F22-refcount", "10-50 referencias", lo <= len(entries) <= hi_, f"{len(entries)} referencias")
    cited = {}
    for _, it in items:
        cited[it.get("citation-key") or it.get("id")] = it
    unmatched_cites, used = [], set()
    for k, it in cited.items():
        fam, yr = author_year(it)
        hit = _entries_for(entries, it)
        if not hit:
            unmatched_cites.append(f"{fam} {yr}")
        used.update(hit)
    uncited = [entries[i][:40] for i in range(len(entries)) if i not in used]
    ref_set = set(ref_idx)
    typed = [(i, c) for i, p in enumerate(P) if i not in ref_set for c in find_hand_typed_citations(text_outside_fields(p))]
    add("F23-citations", "Toda cita en el texto está en la lista y viceversa; ninguna cita escrita a mano",
        not unmatched_cites and not uncited and not typed,
        f"citadas sin referencia: {unmatched_cites}; referencias sin cita: {uncited}; "
        f"citas escritas a mano fuera de campos Zotero: {[c for _, c in typed][:5]}")
    missing_doi = []
    for k, it in cited.items():
        doi = it.get("DOI")
        if doi:
            fam, yr = author_year(it)
            ent = next(iter(_entries_for(entries, it)), None)
            ent = entries[ent] if ent is not None else ""
            if ent and f"https://doi.org/{doi}".lower() not in ent.lower():
                missing_doi.append(f"{fam} {yr}")
    add("F22-doi-printed", "Referencias con DOI imprimen https://doi.org/<doi>", not missing_doi, f"sin DOI impreso: {missing_doi}")
    linked = [e for e in entries if "http" in e]
    ratio = len(linked) / len(entries) if entries else 0
    add("F22-links", "≥ 90 % de las referencias con enlace", ratio >= LIMITS["link_ratio"], f"{ratio:.0%}")
    keys = [fold(e.split(",")[0]) for e in entries]
    add("F22-alphabetical", "Referencias en orden alfabético", keys == sorted(keys))
    ref_ps = [P[i] for i in ref_idx if texts[i].strip()]
    add("F22-hanging", "Referencias con sangría francesa 1.27 cm e interlineado 1.5 (como la plantilla)",
        bool(ref_ps) and all(p.paragraph_format.left_indent == Cm(1.27) and p.paragraph_format.first_line_indent == Cm(-1.27)
                             and p.paragraph_format.line_spacing == 1.5 for p in ref_ps))
    add("F22-doi-links", "DOI escritos como https://doi.org/...",
        not re.search(r"(?<!https://)doi\.org/|\bdoi:", "\n".join(entries), re.I))
    meth_par = set(sec_idx("Metodología"))
    meth_cites = [f.result for f in item_fields if f.par in meth_par]
    add("F11-method-no-cites", "Metodología sin citas", not meth_cites, f"{meth_cites}")
    abs_cites = [f.result for f in item_fields if f.par in set(abs_par_idx)]
    add("F6-no-cites-in-abstract", "Resumen sin campos de cita", not abs_cites, f"{abs_cites}")
    disc = {it.get("citation-key") or it.get("id") for f in item_fields if f.par in set(sec_idx("Resultados y discusión"))
            for it in citation_items(f)}
    add("F19-discussion-cites", "Resultados y discusión cita ≥ 3 fuentes", len(disc) >= 3, f"{len(disc)} citas distintas")

    # ---- lists, footnotes
    has_numpr = bool(d.element.body.findall(".//w:numPr", NS))
    list_styles = [p.style.name for p in P if "List" in p.style.name]
    bullets = [t[:30] for t in texts if re.match(r"^\s*[•·▪●○◦■□\-–—*]\s", t)]
    has_fn = bool(d.element.body.findall(".//w:footnoteReference", NS)) or bool(re.search(r"<w:endnoteReference", doc_xml))
    add("F15-no-lists", "Sin viñetas, listas ni notas al pie", not (has_numpr or list_styles or bullets or has_fn),
        f"numPr={has_numpr} estilos={list_styles[:2]} viñetas={bullets[:2]} notas={has_fn}")

    # ---- tables / figures / equations
    body_texts = [t for i, t in enumerate(texts) if i not in set(ref_idx)]
    caps = [(i, t) for i, t in enumerate(texts) if re.fullmatch(r"(Tabla|Figura) \d+", t.strip())]
    problems = []
    for i, t in caps:
        kind, n = t.split()
        mentioned = any(re.search(rf"\b{kind} {n}\b", x) for j, x in enumerate(texts) if j != i and not
                        re.fullmatch(r"(Tabla|Figura) \d+", x.strip()))
        if not mentioned:
            problems.append(f"{t} no se menciona en el texto")
        runs, nxt = P[i].runs, P[i + 1] if i + 1 < len(P) else None
        if not (runs and runs[0].bold):
            problems.append(f"{t}: rótulo sin negrita")
        if nxt is None or not (nxt.runs and nxt.runs[0].italic and not nxt.runs[0].bold):
            problems.append(f"{t}: título sin cursiva/con negrita")
    n_tab = sum(1 for _, t in caps if t.startswith("Tabla"))
    n_fig = sum(1 for _, t in caps if t.startswith("Figura"))
    nums_tab = [int(t.split()[1]) for _, t in caps if t.startswith("Tabla")]
    nums_fig = [int(t.split()[1]) for _, t in caps if t.startswith("Figura")]
    if nums_tab != list(range(1, n_tab + 1)) or nums_fig != list(range(1, n_fig + 1)):
        problems.append("numeración no consecutiva")
    if len(d.tables) < n_tab:
        problems.append("hay rótulos de tabla sin tabla de Word (¿captura?)")
    if len(d.inline_shapes) < n_fig:
        problems.append("hay rótulos de figura sin imagen")
    notes = [t for t in texts if t.startswith("Nota.")]
    if len(notes) < n_tab + n_fig:
        problems.append("falta 'Nota.' bajo alguna tabla/figura")
    add("F13-F14-tables-figures", "Tablas/figuras: numeradas, referenciadas, editables, estilo APA, con 'Nota.'",
        not problems, "; ".join(problems) or f"{n_tab} tablas, {n_fig} figuras")
    omath = d.element.body.findall(".//m:oMath", NS)
    eq_pars = [p for p in P if p._p.findall(".//m:oMath", NS)]
    eq_nums = [re.search(r"\[(\d+)\]\s*$", p.text) for p in eq_pars]
    eq_ok = bool(omath) and all(eq_nums) and [int(m.group(1)) for m in eq_nums if m] == list(range(1, len(eq_pars) + 1))
    eq_center = all({t.get(f"{{{W}}}val") for t in p._p.findall(".//w:tabs/w:tab", NS)} >= {"center", "right"}
                    for p in eq_pars)
    add("F18-equations", "Ecuaciones OMML, numeradas [n] y centradas", eq_ok and eq_center,
        f"{len(omath)} ecuaciones", warn=not omath)

    # ---- number formatting (F17)
    masked_all = [_mask(t, load_allowlist()) for i, t in enumerate(texts) if i not in set(ref_idx)]
    joined = "\n".join(body_texts)
    nf = []
    if re.search(r"\d%", joined):
        nf.append("porcentaje sin espacio ('11.39%')")
    if re.search(r"(?<![\w])\d{1,3},\d{3}(?!\d)", joined):
        nf.append("miles con coma")
    if re.search(r"(?<![\w.])\d+,\d+(?!\d)", joined):
        nf.append("decimal con coma")
    if any(re.search(r"(?<![\w.,/-])\d{4,}(?![\w/-])", m) for m in masked_all):
        nf.append("entero ≥ 1000 sin espacio duro")
    if re.search(r"\d [\d]{3}(?!\d)", joined.replace(NBSP, "")) and re.search(r"\d \d{3}\b", joined):
        nf.append("miles con espacio normal (usar espacio duro)")
    add("F17-number-format", "Decimal con punto, miles con espacio duro, % con espacio", not nf, "; ".join(nf))
    pct_abs = re.findall(r"\d+\.\d+[ \u00a0]%(?![ \u00a0]\(n = )", joined)
    add("F17-pct-with-n", "Porcentajes acompañados de (n = ...) en el texto", not pct_abs,
        f"{len(pct_abs)} porcentajes sin (n = ...)", warn=True)

    # ---- body layout (F30)
    skip = set(ref_idx) | {i for i, _ in caps} | {i + 1 for i, _ in caps}
    skip |= {i for i, t in enumerate(texts) if t.startswith("Nota.")}
    skip |= {i for i in range(len(P)) if is_front(i, fm)} | {i for i, p in enumerate(P) if p.style.name.startswith(("Heading", "Title"))}
    skip |= {i for i, p in enumerate(P) if p._p.findall(".//m:oMath", NS) or p._p.findall(".//w:drawing", NS)}
    layout_bad = []
    for i, p in enumerate(P):
        if i in skip or not texts[i].strip():
            continue
        pf = p.paragraph_format
        if pf.line_spacing != 1.5:
            layout_bad.append((i, "interlineado"))
        if pf.first_line_indent not in (None, 0) or pf.left_indent not in (None, 0):
            layout_bad.append((i, "sangría"))
        if pf.alignment != WD_ALIGN_PARAGRAPH.JUSTIFY:
            layout_bad.append((i, "alineación"))
        for r in p.runs:
            if (r.font.name or "Arial") != "Arial" or (r.font.size is not None and r.font.size.pt != 12):
                layout_bad.append((i, "fuente"))
                break
    hanging_outside = [i for i, p in enumerate(P) if i not in set(ref_idx) and p.paragraph_format.first_line_indent not in (None, 0)]
    add("F30-body-format", "Cuerpo: Arial 12, justificado, interlineado 1.5, sin sangrías",
        not layout_bad and not hanging_outside, f"{len(layout_bad)} desvíos {layout_bad[:3]}, sangría fuera de referencias: {hanging_outside[:3]}")
    style_bad = style_violations(d)
    add("F-style", "Estilo sobrio: texto negro (salvo enlaces), sin relleno de color, sin líneas decorativas",
        not style_bad, "; ".join(style_bad[:4]))
    long_lines = []
    for i, p in enumerate(P):
        if i in skip or len(texts[i]) < 150:
            continue
        lines = len(texts[i]) / 88
        if lines > 10:
            long_lines.append(i)
    add("F15-paragraph-length", "Párrafos de 6-10 líneas (sin muros de texto)", not long_lines,
        f"{len(long_lines)} párrafos > 10 líneas", warn=True)

    # ---- pages
    if skip_pdf:
        return res
    lo, hi_ = LIMITS["pages"][0], max_pages or LIMITS["pages"][1]
    pages_name = f"{lo}-{hi_} páginas (PDF de LibreOffice)"
    try:
        pdf_path = Path(pdf) if pdf else docx_to_pdf(path)
        n = count_pages(pdf_path)
    except Exception as e:  # noqa: BLE001 - the report must say what failed, not crash
        add("F30-pages", pages_name, False, f"LibreOffice/PDF: {e}")
        add("F12-results-length", "Resultados y discusión ≥ 3 páginas", False, "sin PDF")
        return res
    add("F30-pages", pages_name, lo <= n <= hi_, f"{n} páginas")
    rl = results_length_pages(pdf_path)
    add("F12-results-length", "Resultados y discusión ≥ 3 páginas", rl is not None and rl >= LIMITS["results_pages"],
        "no se encontró el encabezado" if rl is None else f"{rl:.1f} páginas")
    return res


def is_front(i: int, fm: list[tuple[int, str]]) -> bool:
    return i < (fm[-1][0] + 1 if fm else 0)


def format_table(results: list[Result]) -> str:
    w = max(len(r.id) for r in results)
    lines = [f"{r.status:<5} {r.id:<{w}}  {r.name}" + (f"  -> {r.detail}" if r.detail and r.status != "PASS" else "")
             for r in results]
    counts = {s: sum(r.status == s for r in results) for s in ("PASS", "WARN", "FAIL")}
    lines.append(f"\nPASS {counts['PASS']}  WARN {counts['WARN']}  FAIL {counts['FAIL']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("docx")
    ap.add_argument("--pdf")
    ap.add_argument("--max-pages", type=int, default=LIMITS["pages"][1],
                    help="maximum page count (default 16, agreed with the teacher; minimum stays 6)")
    a = ap.parse_args(argv)
    results = run_checks(a.docx, pdf=a.pdf, max_pages=a.max_pages)
    print(format_table(results))
    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
