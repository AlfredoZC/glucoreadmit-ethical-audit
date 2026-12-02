"""Tests for paper/checks/check_format.py and check_coherence.py (run against the toy article)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import docx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))

from build_docx import build  # noqa: E402
from checks.check_coherence import check_article_md, check_docx_numbers, check_pptx_numbers  # noqa: E402
from checks.check_format import count_pages, main as format_main, run_checks  # noqa: E402

TOY = ROOT / "paper" / "examples" / "toy_article.md"


@pytest.fixture(scope="module")
def toy_docx(tmp_path_factory):
    out = tmp_path_factory.mktemp("c") / "toy.docx"
    build(TOY, out)
    return out


@pytest.fixture(scope="module")
def toy_pdf(toy_docx):
    from checks.check_format import docx_to_pdf

    return docx_to_pdf(toy_docx, toy_docx.parent)


def status(results, cid):
    return next(r for r in results if r.id == cid).status


def variant(tmp_path, old, new, name="v.docx"):
    for fn in ("tables.yaml", "figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    art = tmp_path / "a.md"
    src = TOY.read_text(encoding="utf-8")
    assert old in src
    art.write_text(src.replace(old, new, 1), encoding="utf-8")
    out = tmp_path / name
    build(art, out)
    return out


# ------------------------------------------------------------------ check_format
def test_page_count_uses_libreoffice_pdf(toy_pdf):
    assert 3 <= count_pages(toy_pdf) <= 8


def test_toy_passes_everything_except_the_length_gates(toy_docx, toy_pdf):
    res = run_checks(toy_docx, pdf=toy_pdf)
    failed = {r.id for r in res if r.status == "FAIL"}
    # the toy is intentionally short: <6 pages, <10 references, Resultados <3 pages
    assert failed == {"F30-pages", "F22-refcount", "F12-results-length"}, [(r.id, r.detail) for r in res if r.status == "FAIL"]
    assert status(res, "F1-title") == "PASS"
    assert status(res, "F6-abstract") == "PASS"
    assert status(res, "F7-keywords") == "PASS"
    assert status(res, "F23-citations") == "PASS"
    assert status(res, "F15-no-lists") == "PASS"


def test_title_longer_than_12_words_fails(tmp_path):
    out = variant(tmp_path, "Auditoría de equidad de un modelo de reingreso hospitalario en diabetes",
                  "Auditoría de equidad de un modelo de reingreso hospitalario en pacientes con diabetes mellitus tipo dos")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F1-title") == "FAIL"


def test_abstract_with_citation_or_over_200_words_fails(tmp_path):
    out = variant(tmp_path, "El objetivo fue realizar", "El objetivo fue realizar [@obermeyer2019]")
    r = run_checks(out, pdf=None, skip_pdf=True)
    assert status(r, "F6-abstract") == "FAIL"
    long = " ".join(["palabra"] * 205)
    out = variant(tmp_path, "El objetivo fue realizar", long + ". El objetivo fue realizar", "w.docx")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F6-abstract") == "FAIL"


def test_keyword_missing_from_title_fails(tmp_path):
    out = variant(tmp_path, "keywords_es: [equidad, reingreso hospitalario, diabetes]",
                  "keywords_es: [equidad, reingreso hospitalario, insulina]")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F7-keywords") == "FAIL"


def test_citation_in_methodology_fails(tmp_path):
    out = variant(tmp_path, "Se entrenó un modelo", "Se entrenó [@weerts2023] un modelo")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F11-method-no-cites") == "FAIL"


def test_bullets_and_footnotes_fail(toy_docx, tmp_path):
    d = docx.Document(toy_docx)
    p = next(p for p in d.paragraphs if p.text.startswith("El modelo discrimina"))
    p.style = d.styles["List Paragraph"]
    out = tmp_path / "bul.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F15-no-lists") == "FAIL"


def test_uncited_or_missing_reference_fails(toy_docx, tmp_path):
    d = docx.Document(toy_docx)
    i = next(i for i, p in enumerate(d.paragraphs) if p.text.strip() == "Referencias")
    victim = d.paragraphs[i + 2]  # remove one bibliography entry (cited in text but now not listed)
    victim._p.getparent().remove(victim._p)
    out = tmp_path / "ref.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F23-citations") == "FAIL"


def test_percent_without_space_fails(toy_docx, tmp_path):
    d = docx.Document(toy_docx)
    p = next(p for p in d.paragraphs if "11.39" + chr(160) + "%" in p.text)
    for r in p.runs:
        r.text = r.text.replace("11.39" + chr(160) + "%", "11.39%")
    out = tmp_path / "pct.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F17-number-format") == "FAIL"


def test_unformatted_thousands_fail(toy_docx, tmp_path):
    d = docx.Document(toy_docx)
    p = next(p for p in d.paragraphs if "101 766" in p.text)
    for r in p.runs:
        r.text = r.text.replace("101 766", "101766")
    out = tmp_path / "th.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F17-number-format") == "FAIL"


def test_cli_prints_table_and_exits_nonzero_on_fail(toy_docx, toy_pdf, capsys):
    code = format_main([str(toy_docx), "--pdf", str(toy_pdf)])
    out = capsys.readouterr().out
    assert code == 1
    assert "PASS" in out and "FAIL" in out and "F30-pages" in out


# ------------------------------------------------------------------ check_coherence: article.md
def test_toy_article_has_no_hand_written_numbers():
    assert check_article_md(TOY) == []


def test_hand_written_number_is_flagged(tmp_path):
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8").replace("{{m:n_raw:int}} encuentros", "101 766 encuentros")
                   .replace("fue {{m:hgb_test_auroc:f3}}", "fue 0.68"), encoding="utf-8")
    issues = check_article_md(art)
    texts = " ".join(i.text for i in issues)
    assert "101 766" in texts and "0.68" in texts


def test_allowlist_years_law_numbers_codes_and_names(tmp_path):
    art = tmp_path / "a.md"
    head = TOY.read_text(encoding="utf-8").split("---\n", 2)
    body = ("# Introducción\n\nSegún el art. 14 del Reglamento (UE) 2024/1689 y @obermeyer2019 [@kleinberg2017] "
            "en 2019, con HbA1c y el código E11 sobre {{m:n_raw:int}} casos de Diabetes 130-US, en la {{ref:tab_perf}} "
            "y las predicciones a 30 días [@weerts2023]. Véase GDPR art. 9 y el Anexo III.\n")
    art.write_text("---\n" + head[1] + "---\n" + body, encoding="utf-8")
    assert check_article_md(art) == []


def test_digits_in_front_matter_are_ignored(tmp_path):
    # the toy header has "03-12-2026" and an ORCID full of digits; they must not be reported
    assert check_article_md(TOY) == []


# ------------------------------------------------------------------ check_coherence: built files
def test_toy_docx_numbers_all_trace_to_results(toy_docx):
    assert check_docx_numbers(toy_docx) == []


def test_build_writes_number_manifest(toy_docx):
    import json

    man = json.loads(toy_docx.with_suffix(".numbers.json").read_text(encoding="utf-8"))
    texts = {m["text"] for m in man}
    assert {"101 766", "11.39 %", "0.679", "0.47", "628"} <= texts
    assert any(m["source"] == "csv" for m in man) and any(m["source"] == "metrics" for m in man)


def test_tampered_docx_number_is_flagged(toy_docx, tmp_path):
    import shutil

    d = docx.Document(toy_docx)
    p = next(p for p in d.paragraphs if "AUROC en prueba fue 0.679" in p.text)
    for r in p.runs:
        r.text = r.text.replace("0.679", "0.689")  # 0.689 may exist elsewhere in results: manifest must catch it
    out = tmp_path / "t.docx"
    d.save(out)
    shutil.copy(toy_docx.with_suffix(".numbers.json"), out.with_suffix(".numbers.json"))
    issues = check_docx_numbers(out)
    assert [i.text for i in issues] == ["0.689"]
    assert issues[0].kind == "number-not-from-marker"


def test_stale_docx_is_flagged_when_results_change(toy_docx, tmp_path):
    import json

    m = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    m["n_raw"] = 101767  # results regenerated after the docx was built
    alt = tmp_path / "metrics.json"
    alt.write_text(json.dumps(m), encoding="utf-8")
    issues = check_docx_numbers(toy_docx, metrics_path=alt)
    assert any(i.kind == "stale-number" and "n_raw" in i.context for i in issues)


def test_pptx_numbers_checked_against_results(tmp_path):
    from pptx import Presentation

    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = "AUROC 0.679 y tasa 11.39 % en 99 340 encuentros"
    s.notes_slide.notes_text_frame.text = "Guion: 14 901 pacientes de prueba."
    prs.save(tmp_path / "ok.pptx")
    assert check_pptx_numbers(tmp_path / "ok.pptx") == []
    s.shapes.title.text = "AUROC 0.77712"
    prs.save(tmp_path / "bad.pptx")
    assert [i.text for i in check_pptx_numbers(tmp_path / "bad.pptx")] == ["0.77712"]


def test_pptx_manifest_helper_gives_exact_check(tmp_path):
    import json

    from pptx import Presentation

    from checks.manifest import entry_for_metric, manifest_path, write_manifest

    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = "AUROC 0.689"  # 0.689 may exist somewhere in results/: only the manifest can tell
    f = tmp_path / "p.pptx"
    prs.save(f)
    write_manifest(f, [entry_for_metric("hgb_test_auroc", "f3", 0.6792376041173496, "0.679")])
    assert manifest_path(f) == tmp_path / "p.numbers.json"
    assert json.loads(manifest_path(f).read_text(encoding="utf-8"))[0]["text"] == "0.679"
    issues = check_pptx_numbers(f)
    assert [(i.kind, i.text) for i in issues] == [("number-not-from-marker", "0.689")]
    s.shapes.title.text = "AUROC 0.679"
    prs.save(f)
    assert check_pptx_numbers(f) == []


def test_hand_typed_citations_outside_zotero_fields_fail_in_docx(tmp_path):
    out = variant(tmp_path, "y el AUROC en prueba fue",
                  "y Fantasma y Pérez (2021) lo vieron (Inventado et al., 2020). El AUROC en prueba fue")
    r = run_checks(out, pdf=None, skip_pdf=True)
    assert status(r, "F23-citations") == "FAIL"
    assert "Inventado" in next(x for x in r if x.id == "F23-citations").detail


def test_narrative_citations_from_markers_are_not_flagged_as_hand_typed(toy_docx):
    assert status(run_checks(toy_docx, pdf=None, skip_pdf=True), "F23-citations") == "PASS"


def test_hand_typed_citations_are_flagged_in_article_md(tmp_path):
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8").replace(
        "El modelo discrimina", "Fantasma y Pérez (2021) y (Inventado et al., 2020) dicen que el modelo discrimina"),
        encoding="utf-8")
    found = [(i.kind, i.text) for i in check_article_md(art)]
    assert any(k == "hand-typed-citation" and "Fantasma" in t for k, t in found)
    assert any(k == "hand-typed-citation" and "Inventado" in t for k, t in found)
    assert check_article_md(TOY) == []  # markers and ranges such as (1999–2008) are fine


def _md_issues(tmp_path, body):
    art = tmp_path / "y.md"
    head = TOY.read_text(encoding="utf-8").split("---\n", 2)
    art.write_text("---\n" + head[1] + "---\n" + body, encoding="utf-8")
    return [i.text for i in check_article_md(art)]


def test_years_are_masked_only_in_year_contexts(tmp_path):
    assert _md_issues(tmp_path, "# Introducción\n\nSe incluyeron 2010 pacientes.\n") == ["2010"]
    assert _md_issues(tmp_path, "# Introducción\n\nEntre 1999 y 2008, desde 2010, (1999–2008) y en 2019.\n") == []
    assert _md_issues(tmp_path, "# Introducción\n\nEl grupo de 5 100 casos.\n") == ["5 100"]
    assert _md_issues(tmp_path, "# Introducción\n\nEjemplo 3D y 20x más.\n") == ["3", "20"]


def test_docx_year_like_count_is_flagged_by_coherence_and_f17(toy_docx, tmp_path):
    import shutil

    d = docx.Document(toy_docx)
    p = next(p for p in d.paragraphs if "con 628 casos asiáticos" in p.text)
    for r in p.runs:
        if r.text == "628":  # the injected figure is its own run
            r.text = "2010 pacientes y 628"
    out = tmp_path / "y.docx"
    d.save(out)
    shutil.copy(toy_docx.with_suffix(".numbers.json"), out.with_suffix(".numbers.json"))
    assert "2010" in [i.text for i in check_docx_numbers(out)]
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F17-number-format") == "FAIL"


def test_f22_requires_doi_links_to_be_printed(tmp_path):
    for fn in ("tables.yaml", "figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8").replace("[@obermeyer2019]", "[@obermeyer2019; @char2018]", 1),
                   encoding="utf-8")
    out = tmp_path / "open.docx"
    build(art, out, link_policy="open")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F22-doi-printed") == "FAIL"
    out2 = tmp_path / "doi.docx"
    build(art, out2)
    assert status(run_checks(out2, pdf=None, skip_pdf=True), "F22-doi-printed") == "PASS"


def test_long_paragraph_warns_above_10_lines(tmp_path):
    long = " ".join(["palabra"] * 130)  # ~1000 characters = 11+ lines
    out = variant(tmp_path, "El modelo discrimina de forma modesta", long + ". El modelo discrimina de forma modesta")
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F15-paragraph-length") == "WARN"


def test_libreoffice_failure_is_a_fail_row_not_a_traceback(toy_docx, monkeypatch):
    import checks.check_format as cf

    monkeypatch.setattr(cf, "SOFFICE", "C:/no/such/soffice.exe")
    r = cf.run_checks(toy_docx, pdf=None)
    row = next(x for x in r if x.id == "F30-pages")
    assert row.status == "FAIL" and "LibreOffice" in row.detail


def test_libreoffice_command_uses_isolated_profile(tmp_path):
    from checks.check_format import lo_command

    cmd = lo_command(tmp_path / "a.docx", tmp_path / "out", tmp_path / "profile")
    assert any(c.startswith("-env:UserInstallation=file:///") for c in cmd)


def test_parenthetical_with_words_before_a_year_is_not_a_citation(tmp_path):
    assert _md_issues(tmp_path, "# Introducción\n\nLa cifra (prevalencia estandarizada de 2022) y © 2026 Autor.\n") == []


# ------------------------------------------------------------------ round 3: references 1.5, style, urls
WNS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def test_f22_hanging_requires_15_spacing(toy_docx, tmp_path):
    d = docx.Document(toy_docx)
    start = next(i for i, p in enumerate(d.paragraphs) if p.text.strip() == "Referencias")
    d.paragraphs[start + 1].paragraph_format.line_spacing = 1.0
    out = tmp_path / "sp.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F22-hanging") == "FAIL"
    assert status(run_checks(toy_docx, pdf=None, skip_pdf=True), "F22-hanging") == "PASS"


def test_style_check_passes_on_builder_output(toy_docx):
    assert status(run_checks(toy_docx, pdf=None, skip_pdf=True), "F-style") == "PASS"


def test_style_check_flags_coloured_text_and_shaded_cells(toy_docx, tmp_path):
    from docx.oxml import parse_xml
    from docx.shared import RGBColor

    d = docx.Document(toy_docx)
    d.paragraphs[0].runs[0].font.color.rgb = RGBColor(0x00, 0x20, 0x60)
    out = tmp_path / "c.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F-style") == "FAIL"

    def shaded(cell_row, fill, name):
        d2 = docx.Document(toy_docx)
        d2.tables[0].cell(cell_row, 0)._tc.get_or_add_tcPr().append(
            parse_xml(f'<w:shd xmlns:w="{WNS}" w:val="clear" w:fill="{fill}"/>'))
        o = tmp_path / name
        d2.save(o)
        return status(run_checks(o, pdf=None, skip_pdf=True), "F-style")

    assert shaded(1, "DDEEFF", "s1.docx") == "FAIL"  # coloured body cell
    assert shaded(1, "F2F2F2", "s2.docx") == "FAIL"  # grey is only allowed in the header row
    assert shaded(0, "FFC000", "s3.docx") == "FAIL"  # coloured header
    assert shaded(0, "F2F2F2", "s4.docx") == "PASS"  # very light grey header: allowed


def test_style_check_flags_paragraph_borders_and_shading(toy_docx, tmp_path):
    from docx.oxml import parse_xml

    d = docx.Document(toy_docx)
    d.paragraphs[3]._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr xmlns:w="{WNS}"><w:bottom w:val="single" w:sz="6" w:space="1" w:color="000000"/></w:pBdr>'))
    out = tmp_path / "b.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F-style") == "FAIL"


def test_urls_in_docx_text_do_not_trip_the_number_check(tmp_path):
    for fn in ("tables.yaml", "figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8").replace(
        "Este trabajo de curso", "Código: https://github.com/user/repo-2024x7. Este trabajo de curso", 1),
        encoding="utf-8")
    out = tmp_path / "u.docx"
    build(art, out)
    assert check_docx_numbers(out) == []


# ------------------------------------------------------------------ supplementary material
SUP = ROOT / "paper" / "examples" / "toy_supplement.md"


@pytest.fixture(scope="module")
def toy_sup(tmp_path_factory):
    from build_supplement import build_supplement

    out = tmp_path_factory.mktemp("s") / "MATERIAL_SUPLEMENTARIO.md"
    build_supplement(SUP, out)
    return out


def _copy_with_manifest(src, dst, text):
    import shutil

    dst.write_text(text, encoding="utf-8")
    shutil.copy(str(src) + ".numbers.json", str(dst) + ".numbers.json")


def test_supplement_renders_gfm_with_tables_citations_and_references(toy_sup):
    t = toy_sup.read_text(encoding="utf-8").replace(" ", " ")
    assert t.startswith("# ") and "{{" not in t and "[@" not in t
    assert "| Modelo | AUROC |" in t and "| --- |" in t
    assert "**Tabla S1.**" in t and "Tabla S1" in t.split("**Tabla S1.**", 1)[0]  # {{ref}} gives the same label
    assert "Obermeyer et al., 2019)" in t and "Obermeyer et al. (2019)" in t  # plain APA text, not a Zotero field
    assert "101 766" in t and "11.39" in t
    refs = t.split("## Referencias", 1)[1]
    assert "[https://doi.org/10.1126/science.aax2342](https://doi.org/10.1126/science.aax2342)" in refs
    authors = [e.split(",")[0].lower() for e in refs.strip().split("\n\n") if e.strip()]
    assert len(authors) == 2 and authors == sorted(authors)


def test_supplement_writes_manifest_and_check_is_exact(toy_sup):
    import json

    from checks.check_coherence import check_md_numbers

    man = json.loads(Path(str(toy_sup) + ".numbers.json").read_text(encoding="utf-8"))
    assert {"101 766", "11.39 %"} <= {m["text"] for m in man}
    assert check_md_numbers(toy_sup) == []


def test_supplement_tampered_number_is_flagged(toy_sup, tmp_path):
    from checks.check_coherence import check_md_numbers

    out = tmp_path / "MATERIAL_SUPLEMENTARIO.md"
    _copy_with_manifest(toy_sup, out, toy_sup.read_text(encoding="utf-8").replace("0.679", "0.689", 1))
    issues = check_md_numbers(out)
    assert [i.text for i in issues] == ["0.689"] and issues[0].kind == "number-not-from-marker"


def test_supplement_numbers_in_references_and_urls_are_ignored(toy_sup, tmp_path):
    from checks.check_coherence import check_md_numbers

    out = tmp_path / "MATERIAL_SUPLEMENTARIO.md"
    body, refs = toy_sup.read_text(encoding="utf-8").split("## Referencias", 1)
    _copy_with_manifest(toy_sup, out, body + "Ver https://example.org/a/99887766.\n\n## Referencias" + refs + "\nExtra 1234 5678\n")
    assert check_md_numbers(out) == []  # the reference list is skipped, URLs are masked


def test_links_are_extracted_from_the_supplement(toy_sup):
    from checks.check_links import extract_urls

    urls = extract_urls(toy_sup)
    assert "https://doi.org/10.1126/science.aax2342" in urls
    assert all(not u.endswith((")", ".", "*")) for u in urls)


@pytest.mark.parametrize("bad", ["Texto {{m:no_such_key}}", "Texto [@nadie2099]", "{{table:no_existe}}", "{{figure:x}}"])
def test_supplement_unknown_marker_citation_or_block_fails_loudly(tmp_path, bad):
    from build_supplement import build_supplement
    from render import BuildError

    (tmp_path / "supplement_tables.yaml").write_bytes((SUP.parent / "supplement_tables.yaml").read_bytes())
    src = tmp_path / "s.md"
    src.write_text("# Titulo\n\n" + bad + "\n", encoding="utf-8")
    with pytest.raises(BuildError):
        build_supplement(src, tmp_path / "o.md")


# ------------------------------------------------------------------ round 3 fixes
def test_only_the_final_references_section_is_skipped_by_the_md_check(toy_sup, tmp_path):
    from checks.check_coherence import check_md_numbers

    body, refs = toy_sup.read_text(encoding="utf-8").split("## Referencias", 1)
    out = tmp_path / "MATERIAL_SUPLEMENTARIO.md"
    _copy_with_manifest(toy_sup, out, body + "## Referencias cruzadas\n\nHay 1234 casos.\n\n## Referencias" + refs)
    assert [i.text for i in check_md_numbers(out)] == ["1234"]


def test_theme_accent_colour_counts_as_colour(toy_docx, tmp_path):
    from docx.enum.dml import MSO_THEME_COLOR

    d = docx.Document(toy_docx)
    d.paragraphs[0].runs[0].font.color.theme_color = MSO_THEME_COLOR.ACCENT_1
    out = tmp_path / "t.docx"
    d.save(out)
    assert status(run_checks(out, pdf=None, skip_pdf=True), "F-style") == "FAIL"
    d = docx.Document(toy_docx)
    d.paragraphs[0].runs[0].font.color.theme_color = MSO_THEME_COLOR.TEXT_1
    out2 = tmp_path / "t2.docx"
    d.save(out2)
    assert status(run_checks(out2, pdf=None, skip_pdf=True), "F-style") == "PASS"


def test_supplement_escapes_markdown_specials_in_tables(tmp_path):
    from build_supplement import build_supplement

    (tmp_path / "supplement_tables.yaml").write_text(
        'tables:\n  t1:\n    title: "Modelo [x] y_z"\n    note: "Ver [1] <b> y a_b*"\n    header: ["col_a", "b*c"]\n'
        '    rows:\n      - ["a\\\\", "x [y] <z>"]\n', encoding="utf-8")
    src = tmp_path / "s.md"
    src.write_text('---\ntitle: "T"\n---\n\n{{table:t1}}\n', encoding="utf-8")
    out = tmp_path / "o.md"
    build_supplement(src, out)
    t = out.read_text(encoding="utf-8")
    assert r"| col\_a | b\*c |" in t
    assert "| a" + chr(92) * 2 + r" | x \[y\] \<z\> |" in t
    assert r"*Modelo \[x\] y\_z*" in t
    assert r"*Nota.* Ver \[1\] \<b\> y a\_b\*" in t


# ------------------------------------------------------------------ round 4
def test_page_limit_is_configurable_default_16_and_reported(toy_docx, toy_pdf, monkeypatch):
    import checks.check_format as cf

    res = run_checks(toy_docx, pdf=toy_pdf)
    assert "6-16" in next(r for r in res if r.id == "F30-pages").name
    monkeypatch.setattr(cf, "count_pages", lambda p: 15)
    r = next(r for r in run_checks(toy_docx, pdf=toy_pdf) if r.id == "F30-pages")
    assert r.status == "PASS" and "15 páginas" in r.detail
    monkeypatch.setattr(cf, "count_pages", lambda p: 17)
    assert status(run_checks(toy_docx, pdf=toy_pdf), "F30-pages") == "FAIL"
    r = next(r for r in run_checks(toy_docx, pdf=toy_pdf, max_pages=20) if r.id == "F30-pages")
    assert r.status == "PASS" and "6-20" in r.name
    monkeypatch.setattr(cf, "count_pages", lambda p: 5)
    assert status(run_checks(toy_docx, pdf=toy_pdf), "F30-pages") == "FAIL"  # the minimum stays


def test_cli_accepts_max_pages(toy_docx, toy_pdf, capsys):
    format_main([str(toy_docx), "--pdf", str(toy_pdf), "--max-pages", "30"])
    assert "6-30" in capsys.readouterr().out


def test_year_suffixed_citations_pass_f23_and_hand_typed_ones_are_detected(tmp_path):
    from checks.common import find_hand_typed_citations

    for fn in ("tables.yaml", "figures.yaml", "equations.yaml"):
        (tmp_path / fn).write_bytes((TOY.parent / fn).read_bytes())
    art = tmp_path / "a.md"
    art.write_text(TOY.read_text(encoding="utf-8").replace(
        "[@obermeyer2019]", "[@obermeyer2019; @obermeyer_data2019]", 1), encoding="utf-8")
    out = tmp_path / "s.docx"
    build(art, out)
    res = run_checks(out, pdf=None, skip_pdf=True)
    text = "\n".join(p.text for p in docx.Document(out).paragraphs)
    assert "2019a" in text and "2019b" in text
    assert status(res, "F23-citations") == "PASS", [r.detail for r in res if r.id == "F23-citations"]
    assert status(res, "F22-doi-printed") == "PASS"
    assert find_hand_typed_citations("fue (Obermeyer et al., 2019a, 2019b) o Obermeyer et al. (2019b)") == [
        "(Obermeyer et al., 2019a, 2019b)", "Obermeyer et al. (2019b)"]


def test_negative_numbers_from_csv_tables_are_not_miscounted(tmp_path):
    import json

    from build_supplement import build_supplement
    from checks.check_coherence import check_md_numbers

    res = tmp_path / "results"
    (res / "tables").mkdir(parents=True)
    (res / "metrics.json").write_text(json.dumps({"a": 1.0}), encoding="utf-8")
    (res / "tables" / "neg.csv").write_text("g,d\nx,-0.052\ny,0.031\n", encoding="utf-8")
    (tmp_path / "supplement_tables.yaml").write_text(
        'tables:\n  t1:\n    title: "Brechas"\n    csv: neg.csv\n    columns: [g, d]\n    formats: {d: f3}\n', encoding="utf-8")
    src = tmp_path / "s.md"
    src.write_text('---\ntitle: "T"\n---\n\n{{table:t1}}\n', encoding="utf-8")
    out = tmp_path / "o.md"
    build_supplement(src, out, results_dir=res)
    kw = dict(metrics_path=res / "metrics.json", tables_dir=res / "tables")
    assert check_md_numbers(out, **kw) == []
    for variant in ("\u22120.052", "-0.052"):  # Unicode minus or hyphen
        out2 = tmp_path / "o2.md"
        out2.write_text(out.read_text(encoding="utf-8").replace("-0.052", variant) + "\nY otra: " + variant + "\n",
                        encoding="utf-8")
        (tmp_path / "o2.md.numbers.json").write_text(Path(str(out) + ".numbers.json").read_text(encoding="utf-8"))
        issues = check_md_numbers(out2, **kw)
        assert [i.text for i in issues] == ["-0.052"]  # the extra occurrence, with its sign
    out3 = tmp_path / "o3.md"  # weak (manifest-less) mode accepts the negative spelling too
    out3.write_text("# T\n\nBrecha \u22120.052 y -0.052\n", encoding="utf-8")
    assert check_md_numbers(out3, **kw) == []


def test_sign_is_compared_and_en_dash_ranges_are_separators(tmp_path):
    import json

    from build_supplement import build_supplement
    from checks.check_coherence import check_md_numbers

    res = tmp_path / "results"
    (res / "tables").mkdir(parents=True)
    (res / "metrics.json").write_text(json.dumps({"lo": 7.9, "hi": 29.7}), encoding="utf-8")
    (res / "tables" / "neg.csv").write_text("g,d\nx,-0.052\n", encoding="utf-8")
    (tmp_path / "supplement_tables.yaml").write_text(
        'tables:\n  t1:\n    title: "B"\n    csv: neg.csv\n    columns: [g, d]\n    formats: {d: f3}\n', encoding="utf-8")
    src = tmp_path / "s.md"
    src.write_text('---\ntitle: "T"\n---\n\nIC {{m:lo:f2}}\u2013{{m:hi:f2}}\n\n{{table:t1}}\n', encoding="utf-8")
    out = tmp_path / "o.md"
    build_supplement(src, out, results_dir=res)
    kw = dict(metrics_path=res / "metrics.json", tables_dir=res / "tables")
    assert check_md_numbers(out, **kw) == []  # the en dash range is two positive numbers
    base = out.read_text(encoding="utf-8")
    manifest = Path(str(out) + ".numbers.json").read_text(encoding="utf-8")

    def check(text):
        o = tmp_path / "x.md"
        o.write_text(text, encoding="utf-8")
        (tmp_path / "x.md.numbers.json").write_text(manifest, encoding="utf-8")
        return [i.text for i in check_md_numbers(o, **kw)]

    assert check(base.replace("-0.052", "\u22120.052")) == []  # Unicode minus equals the CSV value
    assert check(base.replace("-0.052", "0.052")) == ["0.052"]  # a lost sign is an error
    assert check(base.replace("-0.052", "\u20130.052")) == []  # en dash used as a minus
    weak = tmp_path / "w.md"
    weak.write_text("# T\n\nBrecha \u22120.052 y IC 7.9\u201329.7 y 0.052\n", encoding="utf-8")
    assert [i.text for i in check_md_numbers(weak, **kw)] == ["0.052"]
