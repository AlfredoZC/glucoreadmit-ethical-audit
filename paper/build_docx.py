"""Markdown article -> Word manuscript (journal template), with live Zotero citation fields.

Usage: python paper/build_docx.py paper/article.md paper/out/articulo.docx
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from checks.common import URL_RE, clean_url
from checks.manifest import write_manifest
from omml import latex_to_omml
from render import (BuildError, Tok, cited_keys, format_metric, inline_plain_text, load_yaml_section, number_blocks,
                    parse_article, parse_body, table_rows, tokenize)
from zotero import (BIBL_INSTR, CiteRenderer, W_NS, citation_runs, custom_props_xml, entry_segments, fld, instr_runs,
                    new_session_id, stable_id, text_run)

PAPER_DIR = Path(__file__).resolve().parent
REPO_DIR = PAPER_DIR.parent
TEMPLATE = PAPER_DIR / "template" / "guia.docx"
FONT = "Arial"
TEXT_WIDTH_CM = 16.51  # Letter, 2.54 cm margins


# ------------------------------------------------------------------ paragraph helpers
def style_run(run, size=12, bold=None, italic=None, color: RGBColor | None = RGBColor(0, 0, 0)) -> None:
    run.font.name = FONT
    rpr = run._r.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    for a in ("w:cs", "w:eastAsia"):
        rf.set(qn(a), FONT)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def fmt_para(p, *, align=WD_ALIGN_PARAGRAPH.JUSTIFY, spacing=1.5, after=6, before=0, keep_next=False,
             left=None, first=None) -> None:
    pf = p.paragraph_format
    pf.alignment = align
    pf.line_spacing = spacing
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)
    pf.keep_with_next = keep_next
    if left is not None:
        pf.left_indent = left
    if first is not None:
        pf.first_line_indent = first
    elif left is None:
        pf.first_line_indent = None


class Builder:
    def __init__(self, article_md: Path, *, metrics_path: Path | None, results_dir: Path | None,
                 refs_path: Path | None, template: Path | None, link_policy: str):
        self.article_md = Path(article_md)
        self.dir = self.article_md.parent
        self.results_dir = Path(results_dir) if results_dir else REPO_DIR / "results"
        self.metrics = json.loads(Path(metrics_path or self.results_dir / "metrics.json").read_text(encoding="utf-8"))
        refs = json.loads(Path(refs_path or PAPER_DIR / "references.json").read_text(encoding="utf-8"))
        self.cr = CiteRenderer(refs, link_policy=link_policy)
        self.doc = docx.Document(str(template or TEMPLATE))
        self.cited: list[str] = []
        self.numbering: dict = {}
        self.cite_count = 0
        self.seed = ""
        self.manifest: list[dict] = []  # every figure injected from results/, for check_coherence
        self._clean_template()

    # -------- template cleanup
    def _clean_template(self) -> None:
        body = self.doc.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)
        for sec in self.doc.sections:
            for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer,
                         sec.even_page_header, sec.even_page_footer):
                if part.is_linked_to_previous:
                    continue
                el = part._element
                for child in list(el):
                    el.remove(child)
                el.append(OxmlElement("w:p"))

    def _drop_orphan_rels(self) -> None:
        xml = self.doc.element.xml
        for rid, rel in list(self.doc.part.rels.items()):
            if rel.reltype.endswith(("/image", "/chart", "/oleObject", "/hyperlink")) and f'"{rid}"' not in xml:
                self.doc.part.drop_rel(rid)

    # -------- inline content
    def add_inline(self, p, text: str, size: int = 12, italic_all: bool = False, bold_all: bool = False) -> None:
        for tok in tokenize(text, self.metrics, self.numbering, self.manifest):
            if tok.kind == "text":
                self._add_text_with_links(p, tok.text, size, bold=bold_all or tok.bold or None,
                                          italic=italic_all or tok.italic or None)
            else:
                for k in tok.keys:
                    if k not in self.cited:
                        self.cited.append(k)
                narrative = tok.kind == "narr"
                if narrative:  # author as plain text, then the year-only field
                    r = p.add_run(self.cr.narrative_parts(tok.keys[0])[0] + " ")
                    style_run(r, size, italic=italic_all or None, bold=bold_all or None)
                self.cite_count += 1
                cid = stable_id(self.seed, str(self.cite_count), *tok.keys)
                for el in citation_runs(self.cr, list(tok.keys), narrative=narrative, size=size, citation_id=cid):
                    p._p.append(el)

    def _add_text_with_links(self, p, text: str, size: int, bold, italic) -> None:
        """Plain text runs; every bare https://... URL becomes a real hyperlink (trailing punctuation stays out)."""
        pos = 0
        for m in URL_RE.finditer(text):
            url = clean_url(m.group(0))
            if not url.startswith("http"):
                continue
            if m.start() > pos:
                style_run(p.add_run(text[pos:m.start()]), size, bold=bold, italic=italic)
            self.hyperlink(p, url, url, size=size, italic=bool(italic))
            pos = m.start() + len(url)
        if pos < len(text):
            style_run(p.add_run(text[pos:]), size, bold=bold, italic=italic)

    def para(self, text: str = "", *, align=WD_ALIGN_PARAGRAPH.JUSTIFY, spacing=1.5, after=6, before=0, size=12,
             bold=False, italic=False, keep_next=False, style: str | None = None):
        p = self.doc.add_paragraph(style=style)
        fmt_para(p, align=align, spacing=spacing, after=after, before=before, keep_next=keep_next)
        if text:
            self.add_inline(p, text, size=size, italic_all=italic, bold_all=bold)
        return p

    def plain(self, text: str, **kw):
        p = self.para(**kw)
        r = p.add_run(text)
        style_run(r, kw.get("size", 12), bold=kw.get("bold") or None, italic=kw.get("italic") or None)
        return p

    def heading(self, level: int, text: str):
        p = self.doc.add_paragraph(style=f"Heading {level}")
        align = WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT
        fmt_para(p, align=align, spacing=1.5, after=6, before=12 if level == 1 else 6, keep_next=True)
        r = p.add_run(text)
        style_run(r, 12, bold=True, italic=(level == 3))
        return p

    def hyperlink(self, p, url: str, text: str, size: int = 12, italic: bool = False) -> None:
        rid = self.doc.part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = parse_xml(
            f'<w:hyperlink xmlns:w="{W_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
            f'relationships" r:id="{rid}" w:history="1"><w:r><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" '
            f'w:cs="{FONT}"/>{"<w:i/>" if italic else ""}<w:color w:val="0563C1"/><w:sz w:val="{size * 2}"/>'
            f'<w:szCs w:val="{size * 2}"/><w:u w:val="single"/></w:rPr><w:t xml:space="preserve">'
            f"{text.replace('&', '&amp;').replace('<', '&lt;')}</w:t></w:r></w:hyperlink>")
        p._p.append(h)

    # -------- front matter
    def front_matter(self, meta: dict) -> None:
        a = meta["author"]
        p = self.doc.add_paragraph(style="Title")
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.15, after=6)
        r = p.add_run("Artículo científico")
        style_run(r, 16, bold=True)
        self.plain(meta["title_es"], align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.15, after=6, size=14, bold=True)
        self.plain(meta["title_en"], align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.5, after=0, italic=True)
        self.plain(meta["title_pt"], align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.5, after=12, italic=True)
        self.plain(a["name"], align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, after=0, bold=True)
        for line in (a["career"], a["faculty"], f"{a['university']}, {a['city']}"):
            self.plain(line, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, after=0)
        p = self.para(align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, after=0)
        self.hyperlink(p, a["orcid"], a["orcid"])
        p = self.para(align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, after=12)
        self.hyperlink(p, f"mailto:{a['email']}", a["email"])
        self.plain(f"Recibido: {meta['received']}", align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.5, after=6)
        for head, abstract, label, kws in (
            ("Resumen", meta["abstract_es"], "Palabras clave", meta["keywords_es"]),
            ("Abstract", meta["abstract_en"], "Keywords", meta["keywords_en"]),
            ("Resumo", meta["abstract_pt"], "Palavras-chave", meta["keywords_pt"]),
        ):
            self.plain(head, align=WD_ALIGN_PARAGRAPH.LEFT, bold=True, keep_next=True, before=6)
            self.para(abstract.strip(), after=6, spacing=1.15, style="Body Text")
            p = self.para(after=6, spacing=1.15, style="Body Text")
            style_run(p.add_run(f"{label}: "), 12, bold=True)
            style_run(p.add_run(", ".join(kws)), 12)

    # -------- blocks
    def caption(self, label: str, title: str) -> None:
        p = self.plain(label, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.0, after=0, before=6, bold=True,
                       keep_next=True, size=10)
        self.plain(title, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.0, after=3, italic=True, keep_next=True, size=10)
        return p

    def note(self, text: str) -> None:
        if not (text or "").strip():
            return
        p = self.para(align=WD_ALIGN_PARAGRAPH.JUSTIFY, spacing=1.0, after=8, before=3)
        style_run(p.add_run("Nota. "), 9, italic=True)
        self.add_inline(p, text, size=9)

    @staticmethod
    def _cell_borders(cell, top: bool, bottom: bool) -> None:
        tcPr = cell._tc.get_or_add_tcPr()
        b = OxmlElement("w:tcBorders")
        for side, on in (("top", top), ("left", False), ("bottom", bottom), ("right", False)):
            e = OxmlElement(f"w:{side}")
            e.set(qn("w:val"), "single" if on else "nil")
            if on:
                e.set(qn("w:sz"), "8")
                e.set(qn("w:space"), "0")
                e.set(qn("w:color"), "000000")
            b.append(e)
        tcPr.append(b)

    @staticmethod
    def column_widths(spec: dict, header: list[str], rows: list[list[str]]) -> list[float]:
        """Column widths in cm: `widths_cm` from the spec (validated), else proportional to content length
        (longest body cell or longest header word, capped) scaled to the text width."""
        cols = len(header)
        if spec.get("widths_cm") is not None:
            w = [float(x) for x in spec["widths_cm"]]
            if len(w) != cols or any(x <= 0 for x in w) or sum(w) > TEXT_WIDTH_CM + 0.01:
                raise BuildError(f"widths_cm debe tener {cols} valores positivos que sumen ≤ {TEXT_WIDTH_CM} cm")
            return w
        weights = []
        for ci in range(cols):
            longest_word = max((len(x) for x in header[ci].split()), default=1)
            body = max((len(r[ci]) for r in rows), default=1)
            weights.append(min(max(body, longest_word), 45) + 3)
        raw = [TEXT_WIDTH_CM * x / sum(weights) for x in weights]
        low = [max(r, 1.2) for r in raw]  # floor, then rescale the rest so the table keeps the text width
        extra = sum(low) - TEXT_WIDTH_CM
        free = sum(x for x in low if x > 1.2)
        return [x - extra * x / free if x > 1.2 else x for x in low]

    def table(self, ident: str, specs: dict) -> None:
        if ident not in specs:
            raise BuildError(f"{{{{table:{ident}}}}}: '{ident}' no está definido en tables.yaml")
        spec = specs[ident]
        n = self.numbering[ident][1]
        header, rows = table_rows(spec, self.results_dir / "tables", self.metrics, self.numbering, self.manifest)
        self.caption(f"Tabla {n}", inline_plain_text(spec["title"], self.metrics, self.numbering, self.manifest))
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        widths = self.column_widths(spec, header, rows)
        for ci, w in enumerate(widths):
            t.columns[ci].width = Cm(w)
        mar = OxmlElement("w:tblCellMar")  # tight cell margins (twips)
        for side, w in (("top", 15), ("left", 70), ("bottom", 15), ("right", 70)):
            e = OxmlElement(f"w:{side}")
            e.set(qn("w:w"), str(w))
            e.set(qn("w:type"), "dxa")
            mar.append(e)
        look = t._tbl.tblPr.find(qn("w:tblLook"))  # CT_TblPr order: ... tblLayout, tblCellMar, tblLook
        if look is not None:
            look.addprevious(mar)
        else:
            t._tbl.tblPr.append(mar)
        for ri, vals in enumerate([header, *rows]):
            for ci, v in enumerate(vals):
                cell = t.cell(ri, ci)
                cell.width = Cm(widths[ci])
                self._cell_borders(cell, top=(ri == 0), bottom=(ri == 0 or ri == len(rows)))
                p = cell.paragraphs[0]
                fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT if ci == 0 and ri > 0 else WD_ALIGN_PARAGRAPH.CENTER,
                         spacing=1.0, after=0, before=0)
                style_run(p.add_run(v), 9, bold=True if ri == 0 else None)
        self.note(spec.get("note", ""))

    def figure(self, ident: str, specs: dict) -> None:
        if ident not in specs:
            raise BuildError(f"{{{{figure:{ident}}}}}: '{ident}' no está definido en figures.yaml")
        spec = specs[ident]
        path = REPO_DIR / spec["path"]
        if not path.exists():
            raise BuildError(f"imagen no encontrada: {path}")
        n = self.numbering[ident][1]
        self.caption(f"Figura {n}", inline_plain_text(spec["title"], self.metrics, self.numbering, self.manifest))
        self.doc.add_picture(str(path), width=Cm(float(spec.get("width_cm", 15))))
        p = self.doc.paragraphs[-1]
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0, after=4)
        self.note(spec.get("note", ""))

    def equation(self, ident: str, specs: dict) -> None:
        if ident not in specs:
            raise BuildError(f"{{{{eq:{ident}}}}}: '{ident}' no está definido en equations.yaml")
        n = self.numbering[ident][1]
        p = self.doc.add_paragraph()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.5, after=6)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM / 2), WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT)
        style_run(p.add_run("\t"), 12)
        p._p.append(latex_to_omml(specs[ident]["latex"]))
        style_run(p.add_run(f"\t[{n}]"), 12)

    # -------- bibliography
    def bibliography(self) -> None:
        self.heading(1, "Referencias")
        entries = self.cr.bibliography_list(self.cited)
        for i, (key, entry_html) in enumerate(entries):
            p = self.doc.add_paragraph()
            # template reference paragraphs: line=360 auto (1.5); the guide demands the hanging (francesa) indent
            fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.5, after=0, left=Cm(1.27), first=Cm(-1.27))
            if i == 0:
                for x in [fld("begin"), *instr_runs(BIBL_INSTR), fld("separate")]:
                    p._p.append(parse_xml(x))
            for kind, text, italic in entry_segments(entry_html):
                if kind == "url":
                    self.hyperlink(p, text.rstrip("."), text.rstrip("."), italic=italic)
                    if text.endswith("."):
                        p._p.append(parse_xml(text_run(".")))
                else:
                    p._p.append(parse_xml(text_run(text, italic=italic)))
            if i == len(entries) - 1:
                p._p.append(parse_xml(fld("end")))

    # -------- main
    def run(self) -> docx.document.Document:
        raw = self.article_md.read_text(encoding="utf-8")
        self.seed = stable_id(raw, n=16)
        meta, body = parse_article(raw)
        blocks = parse_body(body)
        self.cr.set_cited(cited_keys(body, self.cr.by_id))
        self.numbering = number_blocks(blocks)
        tables = load_yaml_section(self.dir / "tables.yaml", "tables")
        figures = load_yaml_section(self.dir / "figures.yaml", "figures")
        equations = load_yaml_section(self.dir / "equations.yaml", "equations")
        if any(b.kind.startswith("heading") and b.text.lower().startswith(("referencias", "agradecimientos"))
               for b in blocks):
            raise BuildError("las secciones Referencias/Agradecimientos las agrega o elimina el constructor")
        self.front_matter(meta)
        for b in blocks:
            if b.kind.startswith("heading"):
                self.heading(int(b.kind[-1]), b.text)
            elif b.kind == "para":
                self.para(b.text)
            elif b.kind == "table":
                self.table(b.text, tables)
            elif b.kind == "figure":
                self.figure(b.text, figures)
            elif b.kind == "eq":
                self.equation(b.text, equations)
        self.bibliography()
        for head, key in (("Sobre el autor", "about_author"), ("Financiamiento de la investigación", "funding"),
                          ("Declaración de intereses", "interests"),
                          ("Declaración de consentimiento informado", "consent"), ("Derechos de uso", "rights")):
            self.heading(1, head)
            self.para(str(meta[key]).strip())
        cp = self.doc.core_properties
        cp.title, cp.author, cp.last_modified_by = meta["title_es"], meta["author"]["name"], meta["author"]["name"]
        cp.comments = cp.subject = cp.keywords = ""
        self._drop_orphan_rels()
        return self.doc


def _inject_custom_props(path: Path, seed: str) -> None:
    """Add/merge docProps/custom.xml (ZOTERO_PREF_n) with its content type and package relationship."""
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin:
        names = zin.namelist()
        existing = zin.read("docProps/custom.xml").decode("utf-8") if "docProps/custom.xml" in names else None
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == "docProps/custom.xml":
                    continue
                data = zin.read(item.filename)
                if item.filename == "[Content_Types].xml" and "/docProps/custom.xml" not in data.decode("utf-8"):
                    data = data.decode("utf-8").replace(
                        "</Types>", '<Override PartName="/docProps/custom.xml" ContentType="application/vnd.'
                        'openxmlformats-officedocument.custom-properties+xml"/></Types>').encode("utf-8")
                elif item.filename == "_rels/.rels" and "custom-properties" not in data.decode("utf-8"):
                    data = data.decode("utf-8").replace(
                        "</Relationships>", '<Relationship Id="rIdZotero1" Type="http://schemas.openxmlformats.org/'
                        'officeDocument/2006/relationships/custom-properties" Target="docProps/custom.xml"/>'
                        "</Relationships>").encode("utf-8")
                zout.writestr(item, data)
            zout.writestr("docProps/custom.xml", custom_props_xml(new_session_id(seed), existing))
    shutil.move(tmp, path)


def build(article_md, out_docx, *, metrics_path=None, results_dir=None, refs_path=None, template=None,
          link_policy: str = "doi") -> Path:
    out = Path(out_docx)
    out.parent.mkdir(parents=True, exist_ok=True)
    b = Builder(Path(article_md), metrics_path=metrics_path, results_dir=results_dir, refs_path=refs_path,
                template=template, link_policy=link_policy)
    doc = b.run()
    doc.save(str(out))
    _inject_custom_props(out, b.seed)
    write_manifest(out, b.manifest)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("article", nargs="?", default=str(PAPER_DIR / "article.md"))
    ap.add_argument("out", nargs="?", default=str(PAPER_DIR / "out" / "articulo.docx"))
    ap.add_argument("--link-policy", choices=("open", "doi"), default="doi")
    a = ap.parse_args(argv)
    try:
        out = build(a.article, a.out, link_policy=a.link_policy)
    except BuildError as e:
        print(f"ERROR de construcción: {e}", file=sys.stderr)
        return 2
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
