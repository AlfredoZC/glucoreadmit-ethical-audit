"""Shared helpers for the checkers: reading a built .docx the way a grader would."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import docx
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS = {"w": W, "m": M}
NBSP = " "
ITEM_PREFIX = "ADDIN ZOTERO_ITEM CSL_CITATION"


@dataclass
class Field:
    par: int  # index of the paragraph where the field begins
    instr: str
    result: str


def fold(s: str) -> str:
    """Lowercase, accent-free text for loose matching."""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def words(s: str) -> int:
    return len(s.split())


def paragraph_fields(document: docx.document.Document) -> list[Field]:
    """Complex fields in document order (fields may span paragraphs, e.g. the bibliography)."""
    fields: list[Field] = []
    stack: list[dict] = []
    for pi, p in enumerate(document.paragraphs):
        for el in p._p.iter():
            if not isinstance(el.tag, str):
                continue
            name = etree.QName(el).localname
            if name == "fldChar":
                t = el.get(f"{{{W}}}fldCharType")
                if t == "begin":
                    stack.append({"par": pi, "instr": "", "result": "", "state": "instr"})
                elif t == "separate" and stack:
                    stack[-1]["state"] = "result"
                elif t == "end" and stack:
                    f = stack.pop()
                    fields.append(Field(f["par"], f["instr"], f["result"]))
            elif stack and name == "instrText" and stack[-1]["state"] == "instr":
                stack[-1]["instr"] += el.text or ""
            elif stack and name == "t" and stack[-1]["state"] == "result":
                stack[-1]["result"] += el.text or ""
    return fields


def citation_items(f: Field) -> list[dict]:
    """itemData dicts of a ZOTERO_ITEM field ([] if it is not one / not parseable)."""
    s = f.instr.strip()
    if not s.startswith(ITEM_PREFIX):
        return []
    try:
        return [i["itemData"] for i in json.loads(s[len(ITEM_PREFIX):])["citationItems"]]
    except (ValueError, KeyError):
        return []


def is_heading1(p) -> bool:
    return p.style.name == "Heading 1"


def sections(document: docx.document.Document) -> dict[str, list[int]]:
    """Heading 1 text -> paragraph indices below it. Key '' = front matter before the first heading."""
    out: dict[str, list[int]] = {"": []}
    cur = ""
    for i, p in enumerate(document.paragraphs):
        if is_heading1(p):
            cur = p.text.strip()
            out[cur] = []
        else:
            out[cur].append(i)
    return out


def author_year(item: dict) -> tuple[str, str]:
    a = (item.get("author") or [{}])[0]
    fam = a.get("family") or a.get("literal") or ""
    year = str(item.get("issued", {}).get("date-parts", [[""]])[0][0])
    return fam, year


def load_allowlist(path: Path | None = None) -> list[re.Pattern]:
    path = path or Path(__file__).with_name("allowlist.txt")
    pats = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            pats.append(re.compile(line, re.I))
    return pats
