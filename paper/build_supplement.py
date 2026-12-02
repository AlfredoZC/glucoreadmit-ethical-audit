"""Supplementary material: paper/supplement.md -> GitHub-flavoured Markdown MATERIAL_SUPLEMENTARIO.md.

Same marker contract as article.md ({{m:key:fmt}}, {{ref:id}}, {{table:id}}, [@key], @key) plus:
  * tables come from `supplement_tables.yaml` next to the source (same schema as tables.yaml) and are numbered
    "Tabla S1", "Tabla S2", ... so they are never confused with the article's tables;
  * citations are plain APA text "(Autor, año)"; the APA reference list (DOI links) is built from references.json;
  * lists and hand-written GFM tables are allowed (the journal restrictions apply to the article only);
  * figures and equations are not supported (fails loudly).
Also writes `<out>.numbers.json` (number manifest) so check_coherence verifies the file exactly.

Usage: python paper/build_supplement.py [paper/supplement.md] [MATERIAL_SUPLEMENTARIO.md]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

from checks.manifest import write_manifest
from render import BuildError, cited_keys, inline_plain_text, load_yaml_section, table_rows, tokenize
from zotero import CiteRenderer, entry_segments

PAPER_DIR = Path(__file__).resolve().parent
REPO_DIR = PAPER_DIR.parent
BLOCK_RE = re.compile(r"^\{\{(table):([A-Za-z0-9_]+)\}\}$")
HEADING_RE = re.compile(r"^(#{1,6}) (.+)$")
MD_SPECIAL = re.compile(r"([\\*_<>\[\]`&~])")


def _md_escape(text: str) -> str:
    return MD_SPECIAL.sub(r"\\\1", text)


def _emphasis(text: str, mark: str) -> str:
    """Wrap `text` in emphasis marks keeping edge whitespace outside (CommonMark needs that)."""
    core = text.strip()
    if not core:
        return text
    lead, trail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
    return f"{lead}{mark}{core}{mark}{trail}"


def parse_source(raw: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        return {}, raw
    return (yaml.safe_load(m.group(1)) or {}), m.group(2)


def _cell(v: str) -> str:
    return _md_escape(str(v).replace("\n", " ").strip()).replace("|", "\\|")


class SupplementBuilder:
    def __init__(self, src: Path, *, metrics_path, results_dir, refs_path, link_policy: str):
        self.src = Path(src)
        self.results_dir = Path(results_dir) if results_dir else REPO_DIR / "results"
        self.metrics = json.loads(Path(metrics_path or self.results_dir / "metrics.json").read_text(encoding="utf-8"))
        refs = json.loads(Path(refs_path or PAPER_DIR / "references.json").read_text(encoding="utf-8"))
        self.cr = CiteRenderer(refs, link_policy=link_policy)
        self.numbering: dict = {}
        self.cited: list[str] = []
        self.manifest: list[dict] = []

    # ---- inline
    def inline(self, text: str) -> str:
        out = []
        for tok in tokenize(text, self.metrics, self.numbering, self.manifest):
            if tok.kind == "text":
                s = tok.text
                out.append(_emphasis(s, "**") if tok.bold else _emphasis(s, "*") if tok.italic else s)
            else:
                for k in tok.keys:
                    if k not in self.cited:
                        self.cited.append(k)
                out.append(self.cr.narrative(tok.keys[0]) if tok.kind == "narr" else self.cr.cite(list(tok.keys)))
        return "".join(out)

    # ---- blocks
    def table(self, ident: str, specs: dict) -> str:
        if ident not in specs:
            raise BuildError(f"{{{{table:{ident}}}}}: '{ident}' no está definido en supplement_tables.yaml")
        spec = specs[ident]
        header, rows = table_rows(spec, self.results_dir / "tables", self.metrics, self.numbering, self.manifest)
        title = _md_escape(inline_plain_text(spec["title"], self.metrics, self.numbering, self.manifest))
        lines = [f"**Tabla {self.numbering[ident][1]}.** *{title}*", "",
                 "| " + " | ".join(_cell(h) for h in header) + " |",
                 "| " + " | ".join("---" if i == 0 else ":---:" for i in range(len(header))) + " |"]
        lines += ["| " + " | ".join(_cell(c) for c in r) + " |" for r in rows]
        note = _md_escape(inline_plain_text(spec.get("note", "") or "", self.metrics, self.numbering,
                                            self.manifest).strip())
        if note:
            lines += ["", f"*Nota.* {note}"]
        return "\n".join(lines)

    def references(self) -> str:
        if not self.cited:
            return ""
        parts = []
        for _key, entry_html in self.cr.bibliography_list(self.cited):
            md = ""
            for kind, text, italic in entry_segments(entry_html):
                if kind == "url":
                    url = text.rstrip(".")
                    md += f"[{url}]({url})" + ("." if text.endswith(".") else "")
                else:
                    md += _emphasis(_md_escape(text), "*") if italic else _md_escape(text)
            parts.append(md)
        return "## Referencias\n\n" + "\n\n".join(parts)

    def run(self) -> str:
        meta, body = parse_source(self.src.read_text(encoding="utf-8"))
        self.cr.set_cited(cited_keys(body, self.cr.by_id))
        chunks = [c.strip("\n") for c in re.split(r"\n\s*\n", body.strip()) if c.strip()]
        tables = load_yaml_section(self.src.parent / "supplement_tables.yaml", "tables")
        n = 0
        for c in chunks:
            b = BLOCK_RE.match(c.strip())
            if b:
                n += 1
                if b.group(2) in self.numbering:
                    raise BuildError(f"bloque repetido: {b.group(2)}")
                self.numbering[b.group(2)] = ("table", f"S{n}")
            elif re.search(r"\{\{(?:figure|eq):[^}]*\}\}", c):
                raise BuildError("el suplemento no admite {{figure:..}} ni {{eq:..}}; use tablas")
            elif re.search(r"\{\{table:[^}]*\}\}", c):
                raise BuildError("el marcador {{table:..}} debe ir solo en su párrafo")
        out: list[str] = []
        if meta.get("title"):
            out.append(f"# {meta['title']}")
            out.append("<!-- Generado por paper/build_supplement.py desde paper/supplement.md; no editar a mano. -->")
        for c in chunks:
            b = BLOCK_RE.match(c.strip())
            if b:
                out.append(self.table(b.group(2), tables))
            elif HEADING_RE.match(c) and "\n" not in c:
                out.append(self.inline(c))
            else:
                out.append("\n".join(self.inline(line) for line in c.split("\n")))
        refs = self.references()
        if refs:
            out.append(refs)
        if not out or not out[0].startswith("# "):
            raise BuildError("el suplemento necesita `title:` en la cabecera YAML o un primer encabezado '# '")
        return "\n\n".join(out) + "\n"


def build_supplement(src, out, *, metrics_path=None, results_dir=None, refs_path=None, link_policy="doi") -> Path:
    out = Path(out)
    b = SupplementBuilder(Path(src), metrics_path=metrics_path, results_dir=results_dir, refs_path=refs_path,
                          link_policy=link_policy)
    text = b.run()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    write_manifest(out, b.manifest)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", nargs="?", default=str(PAPER_DIR / "supplement.md"))
    ap.add_argument("out", nargs="?", default=str(REPO_DIR / "MATERIAL_SUPLEMENTARIO.md"))
    ap.add_argument("--link-policy", choices=("open", "doi"), default="doi")
    a = ap.parse_args(argv)
    try:
        out = build_supplement(a.source, a.out, link_policy=a.link_policy)
    except (BuildError, FileNotFoundError) as e:
        print(f"ERROR de construcción: {e}", file=sys.stderr)
        return 2
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
