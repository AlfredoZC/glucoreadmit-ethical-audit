"""APA 7 text (citeproc-py, official apa.csl, es-ES) and Zotero complex-field XML for Word."""
from __future__ import annotations

import html
import json
import random
import re
import string
import tempfile
import unicodedata
import warnings
from pathlib import Path

from citeproc import Citation, CitationItem, CitationStylesBibliography, CitationStylesStyle, formatter
from citeproc.source.json import CiteProcJSON
from docx.oxml import parse_xml

from render import BuildError

CSL_DIR = Path(__file__).resolve().parent / "csl"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CSL_SCHEMA = "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
NON_CSL_FIELDS = ("open_url", "official_url")
URL_RE = re.compile(r"(https?://[^\s<>]+)")


def _spanish_style_file() -> Path:
    """apa.csl adapted to Spanish APA conventions: 'y' instead of '&' and no comma before it."""
    css = (CSL_DIR / "apa.csl").read_text(encoding="utf-8")
    css = css.replace('and="symbol"', 'and="text"').replace('delimiter-precedes-last="always"',
                                                              'delimiter-precedes-last="never"')
    tmp = Path(tempfile.gettempdir()) / "apa_es_derived.csl"
    tmp.write_text(css, encoding="utf-8")
    return tmp


def _sort_key(item: dict) -> tuple:
    def fold(s: str) -> str:
        return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()

    authors = [(fold(a.get("family") or a.get("literal", "")), fold(a.get("given", ""))) for a in item.get("author", [])]
    year = item.get("issued", {}).get("date-parts", [[0]])[0][0]
    return (authors, year, fold(item.get("title", "")))


class CiteRenderer:
    def __init__(self, refs: list[dict], link_policy: str = "doi", locale: str = "es-ES"):
        if link_policy not in ("open", "doi"):
            raise BuildError("link_policy debe ser 'open' o 'doi'")
        self.refs = refs
        self.by_id = {r["id"]: r for r in refs}
        self.link_policy = link_policy
        self.locale = locale
        self._style_path = _spanish_style_file()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self._style = CitationStylesStyle(str(self._style_path), locale=locale)
        self.numeric_id = {r["id"]: i + 1 for i, r in enumerate(refs)}

    # ---- csl items
    def _csl(self, key: str) -> dict:
        if key not in self.by_id:
            raise BuildError(f"cita desconocida: '{key}' no está en paper/references.json")
        item = {k: v for k, v in self.by_id[key].items() if k not in NON_CSL_FIELDS}
        if self.link_policy == "open" and self.by_id[key].get("open_url"):
            # bibliography prints the open landing page instead of the DOI link
            item.pop("DOI", None)
            item["URL"] = self.by_id[key]["open_url"]
        return item

    def item_data(self, key: str) -> dict:
        """CSL item embedded in the Zotero field (always the full record, DOI included)."""
        data = {k: v for k, v in self.by_id[key].items() if k not in NON_CSL_FIELDS}
        data["citation-key"] = key
        data["id"] = self.numeric_id[key]
        return data

    def _bib(self, keys: list[str], fmt) -> CitationStylesBibliography:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            src = CiteProcJSON([self._csl(k) for k in keys])
            return CitationStylesBibliography(self._style, src, fmt)

    # ---- in-text
    def cite(self, keys: list[str]) -> str:
        bib = self._bib(keys, formatter.plain)
        c = Citation([CitationItem(k) for k in keys])
        bib.register(c)
        return str(bib.cite(c, lambda w: None))

    def narrative(self, key: str) -> str:
        """'Autor et al. (2019)' derived from the parenthetical form '(Autor et al., 2019)'."""
        inner = self.cite([key])[1:-1]
        author, _, year = inner.rpartition(", ")
        return f"{author} ({year})"

    # ---- bibliography
    def bibliography(self, keys: list[str]) -> dict[str, str]:
        out = {}
        for k in dict.fromkeys(keys):
            bib = self._bib([k], formatter.html)
            bib.register(Citation([CitationItem(k)]))
            entry = str(bib.bibliography()[0])
            out[k] = self._fix_ranges(entry)
        return out

    @staticmethod
    def _fix_ranges(entry: str) -> str:
        # citeproc-py prints hyphens in page ranges; APA wants an en dash. Leave URLs/DOIs alone.
        parts = URL_RE.split(entry)
        pat = re.compile(r"(?<![\w/.\-])([eE]?\d+(?::\d+)?)-([eE]?\d+(?::\d+)?)(?![\w/\-])")
        return "".join(p if i % 2 else pat.sub(r"\1–\2", p) for i, p in enumerate(parts))

    def bibliography_list(self, keys: list[str]) -> list[tuple[str, str]]:
        entries = self.bibliography(keys)
        return sorted(entries.items(), key=lambda kv: _sort_key(self.by_id[kv[0]]))


# ------------------------------------------------------------------ Word XML
def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def run_xml(inner: str, *, size: int = 12, italic: bool = False, bold: bool = False, style: str | None = None) -> str:
    rpr = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>'
    if bold:
        rpr += "<w:b/>"
    if italic:
        rpr += "<w:i/>"
    rpr += f'<w:sz w:val="{size * 2}"/><w:szCs w:val="{size * 2}"/>'
    if style:
        rpr = f'<w:rStyle w:val="{style}"/>' + rpr
    return f'<w:r xmlns:w="{W_NS}"><w:rPr>{rpr}</w:rPr>{inner}</w:r>'


def _esc(s: str) -> str:
    return html.escape(s, quote=False)


def fld(kind: str, size: int = 12) -> str:
    return run_xml(f'<w:fldChar w:fldCharType="{kind}"/>', size=size)


def instr_runs(instr: str, size: int = 12, chunk: int = 1500) -> list[str]:
    return [run_xml(f'<w:instrText xml:space="preserve">{_esc(instr[i:i + chunk])}</w:instrText>', size=size)
            for i in range(0, len(instr), chunk)]


def text_run(text: str, **kw) -> str:
    return run_xml(f'<w:t xml:space="preserve">{_esc(text)}</w:t>', **kw)


def citation_runs(renderer: CiteRenderer, keys: list[str], narrative: bool = False, size: int = 12) -> list:
    """A Zotero ZOTERO_ITEM complex field for one citation; visible text == formattedCitation."""
    visible = renderer.narrative(keys[0]) if narrative else renderer.cite(keys)
    payload = {
        "citationID": "".join(random.choices(string.ascii_lowercase + string.digits, k=8)),
        "properties": {"formattedCitation": visible, "plainCitation": visible, "noteIndex": 0},
        "citationItems": [{"id": renderer.numeric_id[k], "uris": [], "itemData": renderer.item_data(k)} for k in keys],
        "schema": CSL_SCHEMA,
    }
    instr = "ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    xml = [fld("begin", size), *instr_runs(instr, size), fld("separate", size), text_run(visible, size=size),
           fld("end", size)]
    return [parse_xml(x) for x in xml]


BIBL_INSTR = 'ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY'


def entry_segments(entry_html: str) -> list[tuple[str, str, bool]]:
    """Split a bibliography entry into (kind, text, italic): kind is 'text' or 'url'."""
    segs: list[tuple[str, str, bool]] = []
    italic = False
    for piece in re.split(r"(</?i>)", entry_html):
        if piece == "<i>":
            italic = True
        elif piece == "</i>":
            italic = False
        elif piece:
            text = html.unescape(piece)
            for j, part in enumerate(URL_RE.split(text)):
                if part:
                    segs.append(("url" if j % 2 else "text", part, italic))
    return segs


def new_session_id() -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=8))


def zotero_pref(session_id: str) -> str:
    return ('<data data-version="3"><session id="%s"/><style id="http://www.zotero.org/styles/apa" locale="es-ES" '
            'hasBibliography="1" bibliographyStyleHasBeenSet="1"/><prefs><pref name="fieldType" value="Field"/>'
            "</prefs></data>" % session_id)


def custom_props_xml(session_id: str) -> str:
    """docProps/custom.xml with ZOTERO_PREF_n (Word caps a property value at 255 chars)."""
    data = zotero_pref(session_id)
    chunks = [data[i:i + 250] for i in range(0, len(data), 250)]
    props = "".join(
        f'<property fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{i + 2}" name="ZOTERO_PREF_{i + 1}">'
        f"<vt:lpwstr>{_esc(c)}</vt:lpwstr></property>" for i, c in enumerate(chunks))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
            'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">' + props + "</Properties>")
