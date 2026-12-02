"""Number manifest: `<file>.numbers.json` lists every figure a builder injected from results/.

Any builder (docx, pptx) writes one so check_coherence can verify the built file exactly:
each number in the file must be one a marker injected, and each injected value must still match results/.
Entry schema: {"source": "metrics", "key", "fmt", "value", "text"} or
{"source": "csv", "file", "column", "fmt", "value", "text"}.
"""
from __future__ import annotations

import json
from pathlib import Path


def manifest_path(file: str | Path) -> Path:
    """`x.docx` -> `x.numbers.json`; a Markdown file keeps its name: `X.md` -> `X.md.numbers.json`."""
    f = Path(file)
    return Path(str(f) + ".numbers.json") if f.suffix.lower() == ".md" else f.with_suffix(".numbers.json")


def entry_for_metric(key: str, fmt: str | None, value: float, text: str) -> dict:
    return {"source": "metrics", "key": key, "fmt": fmt, "value": value, "text": text}


def entry_for_csv(file: str, column: str, fmt: str | None, value: float, text: str) -> dict:
    return {"source": "csv", "file": file, "column": column, "fmt": fmt, "value": float(value), "text": text}


def write_manifest(file: str | Path, entries: list[dict]) -> Path:
    path = manifest_path(file)
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def read_manifest(file: str | Path, explicit: str | Path | None = None) -> list[dict] | None:
    path = Path(explicit) if explicit else manifest_path(file)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
