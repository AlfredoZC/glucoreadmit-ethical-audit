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
    p = next(p for p in d.paragraphs if "11.39 %" in p.text)
    for r in p.runs:
        r.text = r.text.replace("11.39 %", "11.39%")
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
    assert {"101 766", "11.39 %", "0.679", "0.47", "628"} <= texts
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
