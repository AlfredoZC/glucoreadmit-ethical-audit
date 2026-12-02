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
URL_RE = re.compile(r"https?://[^\s<>\"']+")


def clean_url(u: str) -> str:
    """Strip trailing sentence punctuation / markdown emphasis and unbalanced closing brackets
    (keeps DOIs like ...(24)02317-1)."""
    while u:
        if u[-1] in ".,;:*_":
            u = u[:-1]
        elif (u[-1] == ")" and u.count(")") > u.count("(")) or (u[-1] == "]" and u.count("]") > u.count("[")):
            u = u[:-1]
        else:
            break
    return u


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


def text_outside_fields(p) -> str:
    """Paragraph text without the visible result of Zotero/Word fields (citations are fields)."""
    out, depth, in_result = [], 0, []
    for el in p._p.iter():
        if not isinstance(el.tag, str):
            continue
        name = etree.QName(el).localname
        if name == "fldChar":
            t = el.get(f"{{{W}}}fldCharType")
            if t == "begin":
                depth += 1
                in_result.append(False)
            elif t == "separate" and in_result:
                in_result[-1] = True
            elif t == "end" and in_result:
                in_result.pop()
                depth -= 1
        elif name == "t" and not any(in_result):
            out.append(el.text or "")
        elif name == "tab" and not any(in_result) and el.getparent().tag.endswith("}r"):
            out.append("\t")
    return "".join(out)


_YEAR = r"\d{4}[a-z]?"
HAND_CITE_RE = re.compile(
    r"(?:[A-ZÁÉÍÓÚ]\w+(?: y [A-ZÁÉÍÓÚ]\w+)?(?: et al\.)? \(" + _YEAR + r"\))"  # Autor (2020)
    r"|(?:\((?:[^()]*[,;]\s)?" + _YEAR + r"\))")  # (Autor et al., 2020)


def find_hand_typed_citations(text: str) -> list[str]:
    """Author-year citations typed by hand. Ranges such as (1999–2008) and law numbers (2016/679) are not citations."""
    found = []
    for m in HAND_CITE_RE.finditer(text):
        s = m.group(0)
        if re.search(r"\d{4}\s*[–-]\s*\d{4}", s) or "/" in s:
            continue
        found.append(s)
    return found


def author_year(item: dict) -> tuple[str, str]:
    a = (item.get("author") or [{}])[0]
    fam = a.get("family") or a.get("literal") or item.get("title-short") or item.get("title") or ""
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
