"""Tests for the manuscript builder (paper/render.py, zotero.py, omml.py, build_docx.py)."""
from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

import docx
import pytest
from docx.shared import Cm
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))

from build_docx import build  # noqa: E402
from omml import latex_to_omml  # noqa: E402
from render import BuildError, format_metric, resolve_metric  # noqa: E402
from zotero import CiteRenderer  # noqa: E402

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS = {"w": W, "m": M}
TOY = ROOT / "paper" / "examples" / "toy_article.md"
NBSP = " "


# ---------------------------------------------------------------- render.py
def test_format_metric_int_pct2_f2_f3():
    assert format_metric(101766, "int") == f"101{NBSP}766"
    assert format_metric(11315, "int") == f"11{NBSP}315"
    assert format_metric(999, "int") == "999"
    assert format_metric(0.1138916851218039, "pct2") == "11.39" + NBSP + "%"
    assert format_metric(0.6792376, "f3") == "0.679"
    assert format_metric(0.47288, "f2") == "0.47"
    assert format_metric(0.1138916851218039, None) == "0.1138916851218039"


def test_format_metric_rejects_unknown_format():
    with pytest.raises(BuildError, match="formato"):
        format_metric(1.0, "f9")


def test_resolve_metric_supports_dotted_paths_and_fails_loudly():
    metrics = {"n": 5, "counts": {"Asian": 628}}
    assert resolve_metric(metrics, "n") == 5
    assert resolve_metric(metrics, "counts.Asian") == 628
    with pytest.raises(BuildError, match="no_existe"):
        resolve_metric(metrics, "no_existe")


# ---------------------------------------------------------------- zotero.py (APA 7, es-ES)
@pytest.fixture(scope="module")
def cr():
    return CiteRenderer(json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8")))


def norm(s: str) -> str:
    return s.replace(NBSP, " ")


def test_apa_in_text_parenthetical_et_al_and_two_authors(cr):
    assert norm(cr.cite(["obermeyer2019"])) == "(Obermeyer et al., 2019)"
    assert norm(cr.cite(["lundberg2017"])) == "(Lundberg y Lee, 2017)"
    assert norm(cr.cite(["obermeyer2019", "raji2020"])) == "(Obermeyer et al., 2019; Raji et al., 2020)"


def test_apa_in_text_narrative(cr):
    assert norm(cr.narrative("lundberg2017")) == "Lundberg y Lee (2017)"
    assert norm(cr.narrative("obermeyer2019")) == "Obermeyer et al. (2019)"


def test_apa_bibliography_entries_match_hand_written_strings(cr):
    entries = {k: norm(re.sub(r"<[^>]+>", "", v)) for k, v in cr.bibliography(
        ["obermeyer2019", "clore2014", "kleinberg2017"]).items()}
    assert entries["obermeyer2019"] == (
        "Obermeyer, Z., Powers, B., Vogeli, C. y Mullainathan, S. (2019). Dissecting racial bias in an algorithm "
        "used to manage the health of populations. Science, 366(6464), 447–453. "
        "https://doi.org/10.1126/science.aax2342"
    )
    assert entries["clore2014"] == (
        "Clore, J., Cios, K., DeShazo, J. y Strack, B. (2014). Diabetes 130-US hospitals for years 1999–2008 "
        "[Conjunto de datos]. UCI Machine Learning Repository. https://doi.org/10.24432/C5230J"
    )
    assert entries["kleinberg2017"].startswith(
        "Kleinberg, J., Mullainathan, S. y Raghavan, M. (2017). Inherent trade-offs in the fair determination "
        "of risk scores. En C. H. Papadimitriou (ed.), 8th Innovations in Theoretical Computer Science Conference "
        "(ITCS 2017) (Vol. 67, pp. 43:1–43:23)."
    )


def test_bibliography_is_alphabetical_and_marks_italics(cr):
    items = cr.bibliography_list(["raji2020", "obermeyer2019", "agarwal2018"])
    assert [k for k, _ in items] == ["agarwal2018", "obermeyer2019", "raji2020"]
    assert "<i>Science</i>" in dict(items)["obermeyer2019"]


def test_default_policy_prints_doi_and_never_the_stored_open_url(cr):
    entry = cr.bibliography(["obermeyer2019"])["obermeyer2019"]
    assert "https://doi.org/10.1126/science.aax2342" in entry
    assert "crossref" not in entry
    assert cr.by_id["obermeyer2019"]["open_url"].startswith("https://")  # kept in the record


def test_open_policy_prints_the_alternative_url(cr):
    open_cr = CiteRenderer(cr.refs, link_policy="open")
    assert "api.crossref.org" in open_cr.bibliography(["obermeyer2019"])["obermeyer2019"]


def test_entries_without_doi_keep_their_url(cr):
    assert "https://iris.who.int/handle/10665/341996" in cr.bibliography(["who2021"])["who2021"]


def test_new_normative_references_exist_with_links():
    refs = {r["id"]: r for r in json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8"))}
    assert refs["rgpd2016"]["URL"] == "https://data.europa.eu/eli/reg/2016/679/oj"
    assert refs["nist2023airmf"]["DOI"] == "10.6028/NIST.AI.100-1"
    assert "42001" in refs["iso42001"]["title"] and refs["iso42001"]["URL"].startswith("https://")
    assert refs["edpb2018automated"]["URL"].startswith("https://ec.europa.eu/")
    for k in ("rgpd2016", "nist2023airmf", "iso42001", "edpb2018automated"):
        assert refs[k]["title"] and refs[k]["issued"]


def test_unknown_citation_key_fails_loudly(cr):
    with pytest.raises(BuildError, match="zzz"):
        cr.cite(["zzz"])


# ---------------------------------------------------------------- omml.py
def test_latex_to_omml_produces_word_math_with_fraction():
    el = latex_to_omml(r"\frac{a}{b}+x^2")
    assert etree.QName(el).localname == "oMath"
    assert el.findall(".//m:f", NS) and el.findall(".//m:sSup", NS)


def test_nary_operator_gets_its_operand_so_word_shows_no_empty_box():
    el = latex_to_omml(r"\sum_{i=1}^{N}\left(p_i - y_i\right)^2 + x")
    nary = el.find(".//m:nary", NS)
    e = nary.find("m:e", NS)
    assert len(e) == 1 and e[0].tag.endswith("sSup")  # operand moved inside
    assert "+x" in "".join(el.itertext())  # trailing term stays outside


# ---------------------------------------------------------------- build_docx.py
@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("o") / "toy.docx"
    build(TOY, out)
    return out


@pytest.fixture(scope="module")
def doc(built):
    return docx.Document(built)


@pytest.fixture(scope="module")
def body(doc):
    return doc.element.body


def instr_texts(body):
    """Concatenated instrText per complex field (begin..end)."""
    fields, cur, depth = [], None, 0
    for el in body.iter():
        tag = etree.QName(el).localname if isinstance(el.tag, str) else ""
        if tag == "fldChar":
            t = el.get(f"{{{W}}}fldCharType")
            if t == "begin":
                depth += 1
                if depth == 1:
                    cur = {"instr": "", "result": "", "state": "instr"}
            elif t == "separate" and depth == 1:
                cur["state"] = "result"
            elif t == "end":
                if depth == 1 and cur is not None:
                    fields.append(cur)
                    cur = None
                depth -= 1
        elif cur is not None and tag == "instrText" and cur["state"] == "instr":
            cur["instr"] += el.text or ""
        elif cur is not None and tag == "t" and cur["state"] == "result":
            cur["result"] += el.text or ""
    return fields


def test_zotero_item_fields_have_parseable_json_and_matching_visible_text(body):
    items = [f for f in instr_texts(body) if f["instr"].strip().startswith("ADDIN ZOTERO_ITEM CSL_CITATION")]
    assert len(items) >= 5
    for f in items:
        payload = json.loads(f["instr"].strip()[len("ADDIN ZOTERO_ITEM CSL_CITATION"):])
        assert len(payload["citationID"]) == 8
        assert payload["properties"]["noteIndex"] == 0
        assert payload["schema"] == "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
        ci = payload["citationItems"]
        assert ci and all(i["itemData"]["id"] and i["itemData"]["title"] for i in ci)
        assert payload["properties"]["formattedCitation"] == f["result"]
        assert payload["properties"]["plainCitation"] == f["result"]


def test_narrative_citation_is_plain_author_plus_year_only_field(doc, body):
    p = next(p for p in doc.paragraphs if "El caso de" in p.text)
    assert norm(p.text).count("Obermeyer et al. (2019)") == 1
    narrative = [f for f in instr_texts(body) if norm(f["result"]) == "(2019)"]
    assert narrative, "year-only field missing"
    payload = json.loads(narrative[0]["instr"].strip()[len("ADDIN ZOTERO_ITEM CSL_CITATION"):])
    assert payload["citationItems"][0]["suppress-author"] is True
    assert payload["properties"]["formattedCitation"] == "(2019)"
    assert not any(norm(f["result"]) == "Obermeyer et al. (2019)" for f in instr_texts(body))  # author is ordinary text
    texts = [f["result"] for f in instr_texts(body)]
    assert any(norm(t) == "(Chouldechova, 2017; Kleinberg et al., 2017)" for t in texts)


def test_single_bibliography_field_with_hanging_indent_and_alphabetical(doc, body):
    bibs = [f for f in instr_texts(body) if "ZOTERO_BIBL" in f["instr"]]
    assert len(bibs) == 1
    assert bibs[0]["instr"].strip() == 'ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY'
    start = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "Referencias")
    refs = []
    for p in doc.paragraphs[start + 1:]:
        if p.paragraph_format.first_line_indent is None:
            break
        refs.append(p)
    assert len(refs) == 7
    for p in refs:
        assert p.paragraph_format.left_indent == Cm(1.27)
        assert p.paragraph_format.first_line_indent == Cm(-1.27)
    firsts = [p.text.split(",")[0].lower() for p in refs]
    assert firsts == sorted(firsts)


def test_every_doi_in_bibliography_is_a_hyperlink(doc, built):
    with zipfile.ZipFile(built) as z:
        rels = z.read("word/_rels/document.xml.rels").decode()
        xml = z.read("word/document.xml").decode()
    assert rels.count('TargetMode="External"') >= 6
    assert "<w:hyperlink" in xml


def test_equation_is_omml_numbered_and_centered(doc, body):
    assert len(body.findall(".//m:oMath", NS)) >= 1
    p = next(p for p in doc.paragraphs if "[1]" in p.text and p._p.findall(".//m:oMath", NS))
    assert "\t[1]" in p.text
    tabs = p._p.findall(".//w:tabs/w:tab", NS)
    assert {t.get(f"{{{W}}}val") for t in tabs} == {"center", "right"}
    assert any("en [1]" in q.text for q in doc.paragraphs)  # {{ref:brier}} -> [1]


def test_metrics_injected_with_formats(doc):
    text = "\n".join(p.text for p in doc.paragraphs)
    assert f"101{NBSP}766 encuentros" in text
    assert "11.39" + NBSP + "%" in text
    assert "0.679" in text
    assert "El umbral fue 0.47" in text
    assert "con 628 casos" in text


def test_no_list_styles_numbering_or_footnotes(body, built):
    assert not body.findall(".//w:numPr", NS)
    assert not body.findall(".//w:footnoteReference", NS)
    for p in docx.Document(built).paragraphs:
        assert "List" not in p.style.name


def test_tables_are_editable_apa_style_with_caption_and_note(doc):
    assert len(doc.tables) == 2
    paras = [p.text for p in doc.paragraphs]
    assert "Tabla 1" in paras and "Tabla 2" in paras and "Figura 1" in paras
    i = paras.index("Tabla 1")
    assert paras[i + 1] == "Desempeño del modelo en el conjunto de prueba"
    assert any(t.startswith("Nota. Elaboración propia") for t in paras)
    cap = doc.paragraphs[i]
    assert cap.runs[0].bold and not doc.paragraphs[i + 1].runs[0].bold and doc.paragraphs[i + 1].runs[0].italic
    t = doc.tables[0]
    assert [c.text for c in t.rows[0].cells] == ["Modelo", "AUROC", "AUPRC", "Brier", "Sensibilidad"]
    assert t.rows[2].cells[1].text == "0.679"  # hgb (row 2) test AUROC from the CSV, f3
    assert re.fullmatch(r"\d\d\.\d\d %", t.rows[1].cells[4].text)
    # horizontal rules only: top of header, bottom of header, bottom of last row; never vertical
    tbl = t._tbl
    assert not tbl.findall(".//w:tcBorders/w:left", NS) or all(
        e.get(f"{{{W}}}val") == "nil" for e in tbl.findall(".//w:tcBorders/w:left", NS))
    top = tbl.findall(".//w:tr[1]//w:tcBorders/w:top", NS)
    assert top and all(e.get(f"{{{W}}}val") == "single" for e in top)
    bottoms_header = tbl.findall(".//w:tr[1]//w:tcBorders/w:bottom", NS)
    assert bottoms_header and all(e.get(f"{{{W}}}val") == "single" for e in bottoms_header)
    last = tbl.findall(".//w:tr[last()]//w:tcBorders/w:bottom", NS)
    assert last and all(e.get(f"{{{W}}}val") == "single" for e in last)
    # Arial 10 in cells
    assert t.rows[1].cells[0].paragraphs[0].runs[0].font.size.pt == 9
    assert t.rows[1].cells[0].paragraphs[0].paragraph_format.line_spacing == 1.0
    assert tbl.findall(".//w:tblPr/w:tblCellMar", NS)  # tight cell margins
    # inline-rows table resolves markers
    assert doc.tables[1].rows[2].cells[1].text == "628"


def test_figure_is_15cm_with_caption_and_note(doc):
    assert len(doc.inline_shapes) == 1
    assert doc.inline_shapes[0].width == Cm(15)
    paras = [p.text for p in doc.paragraphs]
    j = paras.index("Figura 1")
    assert paras[j + 1] == "Curva de calibración del modelo de gradiente"


def test_front_matter_order_and_headings(doc):
    texts = [p.text for p in doc.paragraphs if p.text.strip()]
    assert texts[0] == "Artículo científico"
    assert texts[1].startswith("Auditoría de equidad")
    assert texts[2].startswith("Fairness audit")
    assert texts[3].startswith("Auditoria de equidade")
    assert "Autor de Prueba" in texts[4]
    assert any(t == "Recibido: 03-12-2026" for t in texts)
    order = [texts.index(h) for h in ("Resumen", "Abstract", "Resumo", "Introducción", "Metodología",
                                       "Resultados y discusión", "Conclusiones", "Referencias",
                                       "Sobre el autor", "Financiamiento de la investigación",
                                       "Declaración de intereses", "Declaración de consentimiento informado",
                                       "Derechos de uso")]
    assert order == sorted(order)
    assert "Agradecimientos" not in texts
    assert any(t.startswith("Palabras clave: equidad, reingreso hospitalario, diabetes") for t in texts)
    assert any(t.startswith("Keywords: fairness") for t in texts)
    assert any(t.startswith("Palavras-chave: equidade") for t in texts)
    styles = {p.text: p.style.name for p in doc.paragraphs}
    assert styles["Introducción"] == "Heading 1"
    assert styles["Desempeño global"] == "Heading 2"
    assert styles["Lectura de la tabla"] == "Heading 3"


def test_body_paragraph_format_arial12_justified_15_no_indent(doc):
    p = next(p for p in doc.paragraphs if p.text.startswith("La diabetes es un problema"))
    pf = p.paragraph_format
    assert pf.alignment == docx.enum.text.WD_ALIGN_PARAGRAPH.JUSTIFY
    assert pf.line_spacing == 1.5
    assert not pf.first_line_indent and not pf.left_indent
    assert all(r.font.size.pt == 12 for r in p.runs if r.font.size) and p.runs[0].font.name == "Arial"
    assert pf.space_after and pf.space_after.pt >= 6


def test_template_page_setup_and_empty_header_footer(doc):
    s = doc.sections[0]
    assert round(s.page_width.cm, 2) == 21.59 and round(s.left_margin.cm, 2) == 2.54
    assert not any(p.text.strip() for p in s.header.paragraphs) and not any(p.text.strip() for p in s.footer.paragraphs)
    assert "Revista" not in "\n".join(p.text for p in doc.paragraphs)


def test_zotero_document_properties(built):
    with zipfile.ZipFile(built) as z:
        custom = z.read("docProps/custom.xml").decode()
        assert "[Content_Types].xml" in z.namelist()
        assert "custom-properties" in z.read("[Content_Types].xml").decode()
        assert "customXml" not in custom
        rels = z.read("_rels/.rels").decode()
    assert "ZOTERO_PREF_1" in custom
    assert "http://www.zotero.org/styles/apa" in custom and 'locale="es-ES"' in custom
    assert "custom-properties" in rels


def test_template_sample_text_removed(doc):
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "OPCIONES" not in text and "Colocar" not in text and "[fenómeno" not in text


def test_unknown_metric_or_citation_breaks_the_build(tmp_path):
    for bad, msg in [("{{m:no_existe:int}}", "no_existe"), ("[@zzz]", "zzz"), ("{{table:nope}}", "nope")]:
        art = tmp_path / "a.md"
        src = TOY.read_text(encoding="utf-8").replace("{{m:n_raw:int}}", bad, 1)
        art.write_text(src, encoding="utf-8")
        for name in ("tables.yaml", "figures.yaml", "equations.yaml"):
            (tmp_path / name).write_bytes((TOY.parent / name).read_bytes())
        with pytest.raises(BuildError, match=msg):
            build(art, tmp_path / "x.docx")


def test_no_orphan_hyperlinks_left_from_the_template(built):
    with zipfile.ZipFile(built) as z:
        rels = z.read("word/_rels/document.xml.rels").decode()
        xml = z.read("word/document.xml").decode()
    for rid, target in re.findall(r'Id="(rId\d+)"[^>]*Target="(https?://[^"]+)"', rels) + [
            (a, b) for b, a in re.findall(r'Target="(https?://[^"]+)"[^>]*Id="(rId\d+)"', rels)]:
        assert f'"{rid}"' in xml, f"relación externa huérfana {rid} -> {target}"
    assert "scielo" not in rels


def test_references_follow_template_15_spacing_with_hanging_indent(doc):
    # template reference paragraphs: w:spacing line=360 auto (1.5); the guide demands the hanging (francesa) indent
    start = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "Referencias")
    refs = [p for p in doc.paragraphs[start + 1:start + 8]]
    assert len(refs) == 7 and all(p.text.strip() for p in refs)
    for p in refs:
        assert p.paragraph_format.line_spacing == 1.5
        assert p.paragraph_format.space_after.pt == 0
        assert p.paragraph_format.left_indent == Cm(1.27) and p.paragraph_format.first_line_indent == Cm(-1.27)


def test_density_captions_and_notes_are_compact(doc):
    paras = [p for p in doc.paragraphs]
    texts = [p.text for p in paras]
    i = texts.index("Tabla 1")
    for p in (paras[i], paras[i + 1]):
        assert p.paragraph_format.line_spacing == 1.0
        assert all(r.font.size.pt in (9, 10) for r in p.runs)
    note = next(p for p in paras if p.text.startswith("Nota."))
    assert note.paragraph_format.line_spacing == 1.0 and all(r.font.size.pt in (9, 10) for r in note.runs)


def test_abstract_paragraphs_follow_template_body_text_1_15(doc):
    p = next(p for p in doc.paragraphs if p.text.startswith("El objetivo fue realizar"))
    assert p.style.name == "Body Text" and p.paragraph_format.line_spacing == 1.15


def test_figure_honours_width_cm_from_yaml(tmp_path):
    for fn in ("tables.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    (tmp_path / "figures.yaml").write_text(
        (TOY.parent / "figures.yaml").read_text(encoding="utf-8").replace("    note:", "    width_cm: 10" + chr(10) + "    note:"),
        encoding="utf-8")
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "o.docx"
    build(art, out)
    assert docx.Document(out).inline_shapes[0].width == Cm(10)

def test_build_is_reproducible(tmp_path):
    a, b = tmp_path / "a.docx", tmp_path / "b.docx"
    build(TOY, a)
    build(TOY, b)
    with zipfile.ZipFile(a) as za, zipfile.ZipFile(b) as zb:
        assert za.read("word/document.xml") == zb.read("word/document.xml")
        assert za.read("docProps/custom.xml") == zb.read("docProps/custom.xml")


def test_tblpr_children_follow_schema_order(doc):
    order = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize", "tblW",
             "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook"]
    for t in doc.tables:
        names = [etree.QName(c).localname for c in t._tbl.tblPr]
        idx = [order.index(n) for n in names]
        assert idx == sorted(idx), names
        assert "tblCellMar" in names


def test_legislation_uses_apa_legal_form(cr):
    assert norm(cr.cite(["rgpd2016"])) == "(Reglamento (UE) 2016/679, 2016)"
    assert norm(cr.cite(["ue2024_1689"])) == "(Reglamento (UE) 2024/1689, 2024)"
    assert norm(cr.cite(["ue2026_1744"])) == "(Reglamento (UE) 2026/1744, 2026)"
    ent = norm(re.sub(r"<[^>]+>", "", cr.bibliography(["rgpd2016"])["rgpd2016"]))
    assert ent.startswith("Reglamento (UE) 2016/679 del Parlamento Europeo y del Consejo, de 27 de abril de 2016")
    assert "(2016)" in ent and ent.endswith("https://data.europa.eu/eli/reg/2016/679/oj")
    refs = {r["id"]: r for r in cr.refs}
    assert all(refs[k]["URL"].startswith("https://data.europa.eu/eli/") for k in ("rgpd2016", "ue2024_1689", "ue2026_1744"))


def test_page_range_fix_does_not_touch_other_hyphens(cr):
    ent = norm(re.sub(r"<[^>]+>", "", cr.bibliography(["nist2023airmf", "obermeyer2019"])["nist2023airmf"]))
    assert "NIST AI 100-1" in ent and "100–1" not in ent
    assert "447–453" in cr.bibliography(["obermeyer2019"])["obermeyer2019"]


def test_neurips_and_pmlr_papers_are_consistent_conference_records(cr):
    for k, url in (("lundberg2017", "https://proceedings.neurips.cc/"), ("hardt2016", "https://proceedings.neurips.cc/"),
                   ("agarwal2018", "https://proceedings.mlr.press/")):
        r = cr.by_id[k]
        assert r["type"] == "paper-conference" and "DOI" not in r and r["URL"].startswith(url), k
        ent = cr.bibliography([k])[k]
        assert "arxiv" not in ent.lower() and r["URL"] in ent


def test_no_bare_nota_when_note_is_missing(tmp_path):
    (tmp_path / "equations.yaml").write_bytes((TOY.parent / "equations.yaml").read_bytes())
    (tmp_path / "figures.yaml").write_bytes((TOY.parent / "figures.yaml").read_bytes())
    t = (TOY.parent / "tables.yaml").read_text(encoding="utf-8")
    marker = '    note: "Elaboración propia con los resultados de la auditoría."\n'
    assert marker in t
    (tmp_path / "tables.yaml").write_text(t.replace(marker, ""), encoding="utf-8")
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8"), encoding="utf-8")
    build(art, tmp_path / "o.docx")
    texts = [p.text for p in docx.Document(tmp_path / "o.docx").paragraphs]
    assert "Nota." not in [x.strip() for x in texts]
    assert sum(x.startswith("Nota.") for x in texts) == 2  # table 2 note and the figure note remain


def test_csl_is_not_left_in_a_shared_temp_path():
    import tempfile

    shared = Path(tempfile.gettempdir()) / "apa_es_derived.csl"
    shared.unlink(missing_ok=True)
    CiteRenderer(json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8")))
    assert not shared.exists()


def test_existing_custom_properties_are_merged_not_duplicated(tmp_path):
    tpl = tmp_path / "tpl.docx"
    src = ROOT / "paper" / "template" / "guia.docx"
    custom = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.'
              'org/officeDocument/2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/'
              '2006/docPropsVTypes"><property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Mine">'
              "<vt:lpwstr>x</vt:lpwstr></property></Properties>")
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(tpl, "w") as zo:
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename == "[Content_Types].xml":
                data = data.decode().replace("</Types>", '<Override PartName="/docProps/custom.xml" ContentType="application/'
                                             'vnd.openxmlformats-officedocument.custom-properties+xml"/></Types>').encode()
            if it.filename == "_rels/.rels":
                data = data.decode().replace("</Relationships>", '<Relationship Id="rIdC" Type="http://schemas.openxmlformats.'
                                             'org/officeDocument/2006/relationships/custom-properties" Target="docProps/custom.xml"/>'
                                             "</Relationships>").encode()
            zo.writestr(it, data)
        zo.writestr("docProps/custom.xml", custom)
    out = tmp_path / "o.docx"
    build(TOY, out, template=tpl)
    with zipfile.ZipFile(out) as z:
        c = z.read("docProps/custom.xml").decode()
        assert 'name="Mine"' in c and c.count("ZOTERO_PREF_1") == 1
        assert z.read("[Content_Types].xml").decode().count("/docProps/custom.xml") == 1
        assert z.read("_rels/.rels").decode().count("custom-properties") == 1
        assert len(z.namelist()) == len(set(z.namelist()))


# ---------------------------------------------------------------- round 3: sober style, bare URLs
def _build_variant(tmp_path, old, new):
    for fn in ("tables.yaml", "figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    src = TOY.read_text(encoding="utf-8")
    assert old in src
    art = tmp_path / "a.md"
    art.write_text(src.replace(old, new, 1), encoding="utf-8")
    out = tmp_path / "o.docx"
    build(art, out)
    return out


def _document_xml(path):
    with zipfile.ZipFile(path) as z:
        return etree.fromstring(z.read("word/document.xml"))


def test_no_coloured_text_outside_hyperlinks(built):
    bad = []
    for c in _document_xml(built).iter(f"{{{W}}}color"):
        in_link = any(a.tag == f"{{{W}}}hyperlink" for a in c.iterancestors())
        if not in_link and c.get(f"{{{W}}}val") not in ("000000", "auto"):
            bad.append(c.get(f"{{{W}}}val"))
    assert bad == []


def test_no_shading_borders_or_highlight_decoration(built):
    root = _document_xml(built)
    assert not list(root.iter(f"{{{W}}}pBdr")) and not list(root.iter(f"{{{W}}}highlight"))
    assert not list(root.iter(f"{{{W}}}shd"))


def test_bare_url_in_body_becomes_a_hyperlink(tmp_path):
    out = _build_variant(tmp_path, "Este trabajo de curso",
                         "Código: https://github.com/AlfredoZC/glucoreadmit-ethical-audit. Este trabajo de curso")
    d = docx.Document(out)
    rels = [r.target_ref for r in d.part.rels.values() if r.reltype.endswith("/hyperlink")]
    assert "https://github.com/AlfredoZC/glucoreadmit-ethical-audit" in rels  # no trailing period
    p = next(p for p in d.paragraphs if "Código:" in p.text)
    assert len(p._p.findall(f"{{{W}}}hyperlink")) == 1
    assert "audit. Este trabajo" in p.text  # the period stays outside the link


def test_titles_keep_stored_casing_spanish_container_not_title_cased():
    refs = [{"id": "x2024", "type": "article-journal", "title": "Una auditoría de la equidad en salud",
             "container-title": "Revista de la Salud y de la Sociedad", "author": [{"family": "Pérez", "given": "A."}],
             "issued": {"date-parts": [[2024]]}, "volume": "7", "page": "1–9"}]
    entry = CiteRenderer(refs).bibliography(["x2024"])["x2024"]
    assert "Revista de la Salud y de la Sociedad" in entry and " Y " not in entry and " De " not in entry


# ---------------------------------------------------------------- round 3 fixes: suffixes, accessed dates
def test_same_author_same_year_get_year_suffixes_in_text_and_list():
    import json as _json

    refs = _json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8"))
    cr2 = CiteRenderer(refs)
    cr2.set_cited(["obermeyer2019", "obermeyer_data2019", "chouldechova2017"])
    assert cr2.cite(["obermeyer2019"]) == "(Obermeyer et" + NBSP + "al., 2019a)" or "2019a)" in cr2.cite(["obermeyer2019"])
    assert "2019b)" in cr2.cite(["obermeyer_data2019"])
    assert cr2.cite(["obermeyer2019", "obermeyer_data2019"]).count("Obermeyer") == 1  # collapsed: A, 2019a, 2019b
    assert "2019a, 2019b)" in cr2.cite(["obermeyer2019", "obermeyer_data2019"])
    assert "(2019a)" in cr2.bibliography(["obermeyer2019"])["obermeyer2019"]
    assert "(2019b)" in cr2.bibliography(["obermeyer_data2019"])["obermeyer_data2019"]
    assert "2017)" in cr2.cite(["chouldechova2017"]) and "2017a" not in cr2.cite(["chouldechova2017"])
    assert cr2.narrative_parts("obermeyer_data2019")[1] == "(2019b)"


def test_no_suffix_when_only_one_of_the_pair_is_cited():
    import json as _json

    refs = _json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8"))
    cr2 = CiteRenderer(refs)
    cr2.set_cited(["obermeyer2019"])
    assert "2019)" in cr2.cite(["obermeyer2019"])


def test_docx_with_ambiguous_pair_uses_suffixes(tmp_path):
    out = _build_variant(tmp_path, "[@kleinberg2017; @chouldechova2017]",
                         "[@kleinberg2017; @chouldechova2017] y [@obermeyer_data2019]")
    text = "\n".join(p.text for p in docx.Document(out).paragraphs)
    assert "2019a" in text and "2019b" in text


def test_webpage_with_accessed_date_prints_recuperado_el():
    import json as _json

    refs = _json.loads((ROOT / "paper" / "references.json").read_text(encoding="utf-8"))
    entry = CiteRenderer(refs).bibliography(["bolivia_datos_dlapiper2026"])["bolivia_datos_dlapiper2026"]
    assert "Recuperado el 2 de diciembre de 2026, de https://www.dlapiperdataprotection.com" in entry
    other = CiteRenderer(refs).bibliography(["char2018"])["char2018"]
    assert "Recuperado" not in other


# ---------------------------------------------------------------- round 4: widths, figures
def _table_widths(d, idx):
    t = d.tables[idx]
    return [int(g.get(f"{{{W}}}w")) for g in t._tbl.tblGrid.findall(f"{{{W}}}gridCol")]


def test_table_widths_cm_is_honoured(tmp_path):
    t = (TOY.parent / "tables.yaml").read_text(encoding="utf-8")
    marker = '    header: [Grupo, n, Reingreso]\n'
    assert marker in t
    for fn in ("figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    (tmp_path / "tables.yaml").write_text(t.replace(marker, marker + "    widths_cm: [8, 3, 5]\n"), encoding="utf-8")
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8"), encoding="utf-8")
    build(art, tmp_path / "o.docx")
    d = docx.Document(tmp_path / "o.docx")
    assert _table_widths(d, 1) == [round(Cm(w).twips) for w in (8, 3, 5)]
    assert abs(d.tables[1].cell(1, 0).width - Cm(8)) < 1000


def test_table_without_widths_sizes_columns_by_content(doc):
    w = _table_widths(doc, 1)  # tab_race: Grupo / n / Reingreso
    assert w[0] > w[1]  # the text column is wider than the short number column
    assert abs(sum(w) - round(Cm(16.51).twips)) <= 3 and min(w) >= round(Cm(1.2).twips)
    tab_perf = _table_widths(doc, 0)
    assert len(set(tab_perf)) > 1  # not equal widths


def test_four_figures_render_with_original_png_bytes(tmp_path):
    import shutil

    for fn in ("tables.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    figs = "figures:\n" + "".join(
        f'  f{i}:\n    title: "Figura de prueba {i}"\n    path: results/figures/calibration.png\n    width_cm: {8 + i}\n'
        for i in range(4))
    (tmp_path / "figures.yaml").write_text(figs, encoding="utf-8")
    src = TOY.read_text(encoding="utf-8").replace("{{figure:fig_cal}}", "\n\n".join("{{figure:f%d}}" % i for i in range(4)))
    src = src.replace("La {{ref:fig_cal}}", "La {{ref:f0}}")
    (tmp_path / "a.md").write_text(src, encoding="utf-8")
    build(tmp_path / "a.md", tmp_path / "o.docx")
    d = docx.Document(tmp_path / "o.docx")
    assert [s.width for s in d.inline_shapes] == [Cm(8 + i) for i in range(4)]
    png = (ROOT / "results" / "figures" / "calibration.png").read_bytes()
    with zipfile.ZipFile(tmp_path / "o.docx") as z:
        media = [z.read(n) for n in z.namelist() if n.startswith("word/media/")]
    assert png in media and all(m == png for m in media if len(m) > 5000)  # embedded untouched: 300 dpi source kept
