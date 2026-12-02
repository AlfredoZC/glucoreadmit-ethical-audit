"""Number coherence checks.

1. article.md: no figure written by hand (everything goes through {{m:...}} markers), except the allowlist
   (years, law/article numbers, codes, dataset names; see allowlist.txt).
2. built .docx / .pptx / rendered supplement .md: every number visible in the file traces back to results/metrics.json or
   results/tables/*.csv (after formatting: thousands separator, % scaling, 0-4 decimals).

Usage: python paper/checks/check_coherence.py [--article paper/article.md] [--docx f.docx] [--pptx f.pptx] [--supplement f.md]
Exit code 1 if anything is flagged.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import docx
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.common import URL_RE, find_hand_typed_citations, load_allowlist, sections  # noqa: E402
from checks.manifest import read_manifest  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:[  ]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?!\d)")
MASK_MD = [re.compile(r"\[@[^\]]+\]"), re.compile(r"(?<![\w.])@[A-Za-z][A-Za-z0-9_]*"), re.compile(r"\{\{[^}]*\}\}")]


@dataclass
class Issue:
    kind: str
    text: str
    where: str = ""
    context: str = ""

    def __str__(self) -> str:
        return f"[{self.kind}] {self.text!r} {self.where} ... {self.context}"


def _mask(text: str, patterns: list[re.Pattern]) -> str:
    """Blank out (same length) the union of all pattern matches, so overlapping masks cannot leave debris."""
    spans = [m.span() for p in patterns for m in p.finditer(text)]
    chars = list(text)
    for a, b in spans:
        for i in range(a, b):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)


MINUS = "-−–"  # hyphen-minus, Unicode minus, en dash


def _tokens(masked: str):
    for m in NUM_RE.finditer(masked):
        yield m


def _signed(masked: str, m: re.Match) -> str:
    """Number text with its sign normalised to '-'. A minus glued to the digits is a sign unless it follows a
    letter/digit/closing bracket: then it is a separator (ranges 1999-2008, 7.9–29.7 = two positive numbers)."""
    a = m.start(1)
    num = m.group(1)
    if a > 0 and masked[a - 1] in MINUS:
        before = masked[a - 2] if a > 1 else " "
        if not (before.isalnum() or before in ")]%"):
            return "-" + num
    return num


# ----------------------------------------------------------------- article.md
def check_article_md(path: str | Path, allowlist: Path | None = None) -> list[Issue]:
    raw = Path(path).read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n.*?\n---\s*\n", raw, re.S)
    body = raw[m.end():] if m else raw
    offset_lines = raw[: m.end()].count("\n") if m else 0
    masked = _mask(body, MASK_MD + load_allowlist(allowlist))
    issues = []
    for cite in find_hand_typed_citations(_mask(body, MASK_MD)):
        line = body[: body.find(cite)].count("\n") + 1 + offset_lines
        issues.append(Issue("hand-typed-citation", cite, f"line {line}", "usar [@clave] o @clave"))
    for t in _tokens(masked):
        line = body[: t.start()].count("\n") + 1 + offset_lines
        ctx = body[max(0, t.start() - 30): t.end() + 30].replace("\n", " ")
        issues.append(Issue("hand-written-number", _signed(masked, t), f"line {line}", ctx))
    return issues


# ----------------------------------------------------------------- results registry
def _walk(obj, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _walk(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk(v, out)


def source_values(metrics_path: Path | None = None, tables_dir: Path | None = None) -> list[float]:
    metrics_path = Path(metrics_path or REPO / "results" / "metrics.json")
    tables_dir = Path(tables_dir or REPO / "results" / "tables")
    vals: list[float] = []
    _walk(json.loads(metrics_path.read_text(encoding="utf-8")), vals)
    for csv in sorted(tables_dir.glob("*.csv")):
        df = pd.read_csv(csv)
        for col in df.select_dtypes("number").columns:
            vals.extend(float(v) for v in df[col].dropna())
    return vals


class Registry:
    """Accepted spellings of every source value: 0-4 decimals, plain or x100 (percent)."""

    def __init__(self, values: list[float]):
        self.s: set[str] = set()
        for v in values:  # signed spellings: a lost minus must not pass
            for d in range(0, 5):
                self.s.add(f"{v:.{d}f}")
                self.s.add(f"{v * 100:.{d}f}")

    def has(self, token: str) -> bool:
        t = re.sub(r"\s", "", token)
        t = "-" + t[1:] if t[:1] in MINUS else t
        return t in self.s


def _check_text(text: str, where: str, reg: Registry, allow: list[re.Pattern]) -> list[Issue]:
    masked = _mask(text, allow)
    return [Issue("number-not-in-results", _signed(masked, t), where,
                  text[max(0, t.start() - 30): t.end() + 30])
            for t in _tokens(masked) if not reg.has(_signed(masked, t))]


# ----------------------------------------------------------------- docx
def _docx_texts(document: docx.document.Document):
    """(where, text) for paragraphs and table cells, skipping the reference list."""
    secs = sections(document)
    skip = set(secs.get("Referencias", []))
    ps = {p._p: i for i, p in enumerate(document.paragraphs)}
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.split("}")[1]
        if tag == "p" and child in ps and ps[child] not in skip:
            yield f"par {ps[child]}", docx.text.paragraph.Paragraph(child, document).text
        elif tag == "tbl":
            tbl = docx.table.Table(child, document)
            for ri, row in enumerate(tbl.rows):
                for ci, cell in enumerate(row.cells):
                    yield f"tabla fila {ri} col {ci}", cell.text


def _norm(token: str) -> str:
    """Comparable form of a figure: no whitespace/NBSP, no %, any minus variant normalised to '-'."""
    t = re.sub(r"\s", "", token).replace("%", "")
    return "-" + t[1:] if t[:1] in MINUS else t


def _stale_issues(manifest: list[dict], metrics_path, tables_dir) -> list[Issue]:
    """The numbers injected at build time must still match results/ (docx not older than the results)."""
    import numpy as np

    metrics = json.loads(Path(metrics_path or REPO / "results" / "metrics.json").read_text(encoding="utf-8"))
    tdir = Path(tables_dir or REPO / "results" / "tables")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from render import BuildError, format_metric, resolve_metric

    issues, seen = [], set()
    for m in manifest:
        sig = json.dumps(m, sort_keys=True)
        if sig in seen:
            continue
        seen.add(sig)
        ctx = f"{m.get('key') or m.get('file') + ':' + m.get('column', '')} era {m['text']!r}"
        if m["source"] == "metrics":
            try:
                now = format_metric(resolve_metric(metrics, m["key"]), m["fmt"])
            except BuildError:
                issues.append(Issue("stale-number", m["text"], "manifiesto", ctx + ", ya no existe en metrics.json"))
                continue
            if now != m["text"]:
                issues.append(Issue("stale-number", m["text"], "manifiesto", ctx + f", ahora {now!r}"))
        else:
            col = pd.read_csv(tdir / m["file"])[m["column"]].dropna().to_numpy(dtype=float)
            if not np.isclose(col, m["value"], rtol=0, atol=1e-12).any():
                issues.append(Issue("stale-number", m["text"], "manifiesto", ctx + ", ya no está en el CSV"))
    return issues


def _check_texts(texts, man: list[dict] | None, metrics_path, tables_dir) -> list[Issue]:
    """Exact check with a manifest (multiset of injected figures + staleness); weak pool check without one."""
    allow = load_allowlist() + [URL_RE]  # digits inside URLs (repo names, DOIs) are not results figures
    issues: list[Issue] = []
    if man is not None:
        from collections import Counter

        budget = Counter(_norm(m["text"]) for m in man)
        for where, text in texts:
            masked = _mask(text, allow)
            for t in _tokens(masked):
                key = _norm(_signed(masked, t))
                if budget[key] > 0:
                    budget[key] -= 1
                else:
                    issues.append(Issue("number-not-from-marker", _signed(masked, t), where,
                                        text[max(0, t.start() - 30): t.end() + 30]))
        issues += _stale_issues(man, metrics_path, tables_dir)
    else:
        reg = Registry(source_values(metrics_path, tables_dir))
        for where, text in texts:
            issues += _check_text(text, where, reg, allow)
    return issues


def check_docx_numbers(path: str | Path, metrics_path=None, tables_dir=None, manifest=None) -> list[Issue]:
    """Every number in the docx must come from results/ (exact with `<docx>.numbers.json`, weak without)."""
    d = docx.Document(str(path))
    return _check_texts(_docx_texts(d), read_manifest(path, manifest), metrics_path, tables_dir)


# ----------------------------------------------------------------- markdown (supplementary material)
def _md_texts(text: str):
    """(where, line) for every line except the FINAL reference list (the last level-1/2 heading is exactly
    'Referencias'); a section such as '## Referencias cruzadas' is checked like any other."""
    lines = text.splitlines()
    heads = [(n, m.group(2).strip().lower()) for n, line in enumerate(lines)
             if (m := re.match(r"^(#{1,2}) (.+?)\s*$", line))]
    skip_from = heads[-1][0] if heads and heads[-1][1] == "referencias" else len(lines)
    for n, line in enumerate(lines):
        if n < skip_from:
            yield f"línea {n + 1}", line


def check_md_numbers(path: str | Path, metrics_path=None, tables_dir=None, manifest=None) -> list[Issue]:
    """Same exact check for a rendered Markdown file (`<file>.md.numbers.json`, written by build_supplement)."""
    text = Path(path).read_text(encoding="utf-8")
    return _check_texts(_md_texts(text), read_manifest(path, manifest), metrics_path, tables_dir)


# ----------------------------------------------------------------- pptx
def _pptx_texts(prs):
    def shape_texts(shapes, where):
        for sh in shapes:
            if sh.shape_type == 6:  # group
                yield from shape_texts(sh.shapes, where)
            if sh.has_text_frame:
                yield where, sh.text_frame.text
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        yield where, cell.text

    for i, slide in enumerate(prs.slides, 1):
        yield from shape_texts(slide.shapes, f"diapositiva {i}")
        if slide.has_notes_slide:
            yield f"notas {i}", slide.notes_slide.notes_text_frame.text


def check_pptx_numbers(path: str | Path, metrics_path=None, tables_dir=None, manifest=None) -> list[Issue]:
    """Same as check_docx_numbers for a .pptx (slides + notes); a pptx builder should write a manifest."""
    from pptx import Presentation

    prs = Presentation(str(path))
    return _check_texts(_pptx_texts(prs), read_manifest(path, manifest), metrics_path, tables_dir)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--article", default=str(REPO / "paper" / "article.md"))
    ap.add_argument("--docx")
    ap.add_argument("--pptx")
    ap.add_argument("--supplement", help="rendered MATERIAL_SUPLEMENTARIO.md (with its .md.numbers.json)")
    a = ap.parse_args(argv)
    issues: list[Issue] = []
    if a.article and Path(a.article).exists():
        issues += check_article_md(a.article)
    if a.docx:
        issues += check_docx_numbers(a.docx)
    if a.pptx:
        issues += check_pptx_numbers(a.pptx)
    if a.supplement:
        issues += check_md_numbers(a.supplement)
    for i in issues:
        print(i)
    print(f"{'FAIL' if issues else 'PASS'}: {len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
