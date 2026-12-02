"""Source-format handling: article.md parsing, metric markers, numbering and inline tokenizing.

Contract:
  {{m:key}} {{m:key:int|pct2|f2|f3}}   figures from results/metrics.json (dotted keys for nested dicts)
  [@a; @b]  parenthetical citation      @a  narrative citation
  {{table:id}} {{figure:id}} {{eq:id}}  blocks (own paragraph), defined in tables/figures/equations.yaml
  {{ref:id}}                            "Tabla N" / "Figura N" / "[N]"
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

NBSP = " "
FORMATS = ("int", "pct2", "f2", "f3")


class BuildError(Exception):
    """Any problem in the article source: fail loudly, never guess."""


# ----------------------------------------------------------------- metrics
def format_metric(value: Any, fmt: str | None) -> str:
    if fmt is None:
        return str(value)
    if fmt not in FORMATS:
        raise BuildError(f"formato desconocido '{fmt}' (válidos: {', '.join(FORMATS)})")
    if fmt == "int":
        return f"{int(round(float(value))):,}".replace(",", NBSP)
    if fmt == "pct2":
        return f"{float(value) * 100:.2f}{NBSP}%"
    return f"{float(value):.{int(fmt[1])}f}"


def resolve_metric(metrics: dict, key: str) -> Any:
    node: Any = metrics
    if key in metrics:  # flat key containing dots/brackets wins
        return metrics[key]
    for part in key.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            raise BuildError(f"cifra desconocida: '{key}' no existe en results/metrics.json")
    if isinstance(node, dict):
        raise BuildError(f"cifra '{key}' es un grupo, no un valor")
    return node


# ----------------------------------------------------------------- article.md
REQUIRED_META = ("title_es", "title_en", "title_pt", "received", "author", "abstract_es", "abstract_en",
                 "abstract_pt", "keywords_es", "keywords_en", "keywords_pt", "about_author", "funding",
                 "interests", "consent", "rights")
REQUIRED_AUTHOR = ("name", "career", "faculty", "university", "city", "orcid", "email")


def parse_article(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        raise BuildError("article.md debe iniciar con una cabecera YAML entre '---'")
    meta = yaml.safe_load(m.group(1)) or {}
    missing = [k for k in REQUIRED_META if k not in meta]
    if missing:
        raise BuildError(f"faltan claves en la cabecera YAML: {', '.join(missing)}")
    missing = [k for k in REQUIRED_AUTHOR if k not in meta["author"]]
    if missing:
        raise BuildError(f"faltan claves en author: {', '.join(missing)}")
    return meta, m.group(2)


@dataclass
class Block:
    kind: str  # heading1|heading2|heading3|para|table|figure|eq
    text: str = ""


BLOCK_RE = re.compile(r"^\{\{(table|figure|eq):([A-Za-z0-9_]+)\}\}$")


def parse_body(body: str) -> list[Block]:
    blocks: list[Block] = []
    for chunk in re.split(r"\n\s*\n", body.strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        if re.match(r"^- |^\* |^\d+\. ", chunk):
            raise BuildError(f"prohibido: viñetas/listas ({chunk[:40]!r})")
        if "[^" in chunk:
            raise BuildError("prohibido: notas al pie")
        h = re.match(r"^(#{1,3}) (.+)$", chunk)
        if h and "\n" not in chunk:
            blocks.append(Block(f"heading{len(h.group(1))}", h.group(2).strip()))
            continue
        b = BLOCK_RE.match(chunk)
        if b:
            blocks.append(Block(b.group(1), b.group(2)))
            continue
        inline = re.search(r"\{\{(?:table|figure|eq):[^}]*\}\}", chunk)
        if inline:
            raise BuildError(f"el marcador de bloque {inline.group(0)} debe ir solo en su párrafo")
        blocks.append(Block("para", re.sub(r"\s*\n\s*", " ", chunk)))
    return blocks


def number_blocks(blocks: list[Block]) -> dict[str, tuple[str, int]]:
    """id -> (kind, n), numbered by order of appearance per kind."""
    counters = {"table": 0, "figure": 0, "eq": 0}
    numbering: dict[str, tuple[str, int]] = {}
    for b in blocks:
        if b.kind in counters:
            if b.text in numbering:
                raise BuildError(f"bloque repetido: {b.text}")
            counters[b.kind] += 1
            numbering[b.text] = (b.kind, counters[b.kind])
    return numbering


def ref_label(numbering: dict[str, tuple[str, int]], ident: str) -> str:
    if ident not in numbering:
        raise BuildError(f"{{{{ref:{ident}}}}}: '{ident}' no está definido ni usado como bloque")
    kind, n = numbering[ident]
    return {"table": f"Tabla {n}", "figure": f"Figura {n}", "eq": f"[{n}]"}[kind]


# ----------------------------------------------------------------- inline tokens
@dataclass
class Tok:
    kind: str  # text|cite|narr
    text: str = ""
    keys: tuple[str, ...] = ()
    italic: bool = False
    bold: bool = False


TOKEN_RE = re.compile(
    r"""(?P<cite>\[@[^\]]+\])
      |(?P<marker>\{\{(?P<mk>m|ref):(?P<body>[^}]+)\}\})
      |(?P<narr>(?<![\w@.])@(?P<nk>[A-Za-z][A-Za-z0-9_]*))
      |(?P<strong>\*\*(?P<sb>[^*]+)\*\*)
      |(?P<em>\*(?P<eb>[^*]+)\*)""",
    re.X,
)
LEFTOVER_RE = re.compile(r"\{\{|\}\}")


def tokenize(text: str, metrics: dict, numbering: dict[str, tuple[str, int]],
             record: list[dict] | None = None) -> list[Tok]:
    """Split inline text into tokens; metric and ref markers are resolved here.

    `record` (optional) collects every injected figure for the number manifest."""
    toks: list[Tok] = []
    pos = 0

    def add_text(s: str, **kw: bool) -> None:
        if s:
            if LEFTOVER_RE.search(s):
                raise BuildError(f"marcador mal formado o desconocido en: {s[:60]!r}")
            toks.append(Tok("text", s, **kw))

    for m in TOKEN_RE.finditer(text):
        add_text(text[pos:m.start()])
        pos = m.end()
        if m.group("cite"):
            keys = tuple(k.strip().lstrip("@") for k in m.group("cite")[1:-1].split(";"))
            toks.append(Tok("cite", keys=keys))
        elif m.group("marker"):
            if m.group("mk") == "m":
                key, _, fmt = m.group("body").partition(":")
                value = resolve_metric(metrics, key.strip())
                shown = format_metric(value, fmt.strip() or None)
                if record is not None:
                    record.append({"source": "metrics", "key": key.strip(), "fmt": fmt.strip() or None,
                                   "value": value, "text": shown})
                toks.append(Tok("text", shown))
            else:
                toks.append(Tok("text", ref_label(numbering, m.group("body").strip())))
        elif m.group("narr"):
            toks.append(Tok("narr", keys=(m.group("nk"),)))
        elif m.group("strong"):
            add_text(m.group("sb"), bold=True)
        else:
            add_text(m.group("eb"), italic=True)
    add_text(text[pos:])
    return toks


def cited_keys(text: str, known=None) -> list[str]:
    """Citation keys ([@a; @b] and narrative @a) in order of appearance (optionally only the known ones)."""
    keys: list[str] = []
    for m in TOKEN_RE.finditer(text):
        if m.group("cite"):
            found = [k.strip().lstrip("@") for k in m.group("cite")[1:-1].split(";")]
        elif m.group("narr"):
            found = [m.group("nk")]
        else:
            continue
        keys += [k for k in found if k not in keys and (known is None or k in known)]
    return keys


def inline_plain_text(text: str, metrics: dict, numbering: dict, record: list[dict] | None = None) -> str:
    """Resolve markers only (no citations): used for table cells and notes."""
    return "".join(t.text for t in tokenize(text, metrics, numbering, record) if t.kind == "text")


# ----------------------------------------------------------------- yaml configs and tables
def load_yaml_section(path: Path, section: str) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get(section, {}) or {}


def table_rows(spec: dict, tables_dir: Path, metrics: dict, numbering: dict,
               record: list[dict] | None = None) -> tuple[list[str], list[list[str]]]:
    """Return (header, rows) as display strings for a tables.yaml spec."""
    if "csv" in spec:
        path = tables_dir / spec["csv"]
        if not path.exists():
            raise BuildError(f"CSV de tabla no encontrado: {path}")
        df = pd.read_csv(path)
        for col, val in (spec.get("filter") or {}).items():
            if col not in df.columns:
                raise BuildError(f"filtro sobre columna inexistente '{col}' en {spec['csv']}")
            df = df[df[col].astype(str) == str(val)]
        cols = spec.get("columns") or list(df.columns)
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise BuildError(f"columnas inexistentes en {spec['csv']}: {missing}")
        fmts = spec.get("formats") or {}
        rename = spec.get("rename") or {}
        header = [rename.get(c, c) for c in cols]
        rows = []
        for _, r in df.iterrows():
            row = []
            for c in cols:
                if c in fmts and pd.notna(r[c]):
                    shown = format_metric(r[c], fmts[c])
                    if record is not None:
                        record.append({"source": "csv", "file": spec["csv"], "column": c, "fmt": fmts[c],
                                       "value": float(r[c]), "text": shown})
                    row.append(shown)
                else:
                    row.append("" if pd.isna(r[c]) else str(r[c]))
            rows.append(row)
        if not rows:
            raise BuildError(f"la tabla de {spec['csv']} quedó vacía tras el filtro")
        return header, rows
    if "rows" not in spec or "header" not in spec:
        raise BuildError("una tabla necesita `csv:` o `header:` + `rows:`")
    header = [inline_plain_text(str(c), metrics, numbering, record) for c in spec["header"]]
    rows = [[inline_plain_text(str(c), metrics, numbering, record) for c in r] for r in spec["rows"]]
    return header, rows
