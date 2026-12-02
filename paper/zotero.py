"""APA 7 text (citeproc-py, official apa.csl, es-ES) and Zotero complex-field XML for Word."""
from __future__ import annotations

import html
import json
import hashlib
import re
import shutil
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


def _load_spanish_style(locale: str) -> CitationStylesStyle:
    """apa.csl adapted to Spanish APA conventions ('y' instead of '&', no comma before it).

    The derived file lives in a private temp dir that is removed once the style is parsed."""
    css = (CSL_DIR / "apa.csl").read_text(encoding="utf-8")
    css = css.replace('and="symbol"', 'and="text"').replace('delimiter-precedes-last="always"',
                                                              'delimiter-precedes-last="never"')
    # titles are printed exactly as stored in references.json (the title-case transform wrecks Spanish names
    # such as "Derecho y sociedad" -> "Derecho Y Sociedad")
    css = re.sub(r'\s*text-case="title"(?=[^<>]*variable="(?:container-title|title)")', "", css)
    css = re.sub(r'(variable="(?:container-title|title)"[^<>]*?)\s*text-case="title"', r"\1", css)
    tmp = Path(tempfile.mkdtemp(prefix="apa_es_"))
    try:
        path = tmp / "apa_es.csl"
        path.write_text(css, encoding="utf-8")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return CitationStylesStyle(str(path), locale=locale)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _sort_key(item: dict) -> tuple:
    def fold(s: str) -> str:
        return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()

    authors = [(fold(a.get("family") or a.get("literal", "")), fold(a.get("given", ""))) for a in item.get("author", [])]
    if not authors:  # legislation: entry starts with the title
        authors = [(fold(item.get("title", "")), "")]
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
        self._style = _load_spanish_style(locale)
        self.numeric_id = {r["id"]: i + 1 for i, r in enumerate(refs)}
        self.suffix: dict[str, str] = {}
        self._suffix_set = False

    def set_cited(self, keys) -> None:
        """APA year suffixes (2019a, 2019b): same authors + same year among the cited works, assigned in
        reference-list order (authors, year, title). Call before rendering any in-text citation."""
        groups: dict[tuple, list[str]] = {}
        for k in dict.fromkeys(k for k in keys if k in self.by_id):
            authors, year, _title = _sort_key(self.by_id[k])
            groups.setdefault((tuple(authors), year), []).append(k)
        self.suffix = {}
        for members in groups.values():
            if len(members) > 1:
                for i, k in enumerate(sorted(members, key=lambda k: _sort_key(self.by_id[k]))):
                    self.suffix[k] = chr(ord("a") + i)
        self._suffix_set = True

    # ---- csl items
    def _csl(self, key: str) -> dict:
        if key not in self.by_id:
            raise BuildError(f"cita desconocida: '{key}' no está en paper/references.json")
        item = {k: v for k, v in self.by_id[key].items() if k not in NON_CSL_FIELDS}
        if key in self.suffix:
            item["year-suffix"] = self.suffix[key]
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
        return self._collapse_years(str(bib.cite(c, lambda w: None)))

    @staticmethod
    def _collapse_years(cite: str) -> str:
        """'(A, 2019a; A, 2019b; B, 2020)' -> '(A, 2019a, 2019b; B, 2020)' (APA: same author, several works)."""
        if not (cite.startswith("(") and cite.endswith(")")):
            return cite
        out: list[list[str]] = []
        for seg in cite[1:-1].split("; "):
            author, sep, year = seg.rpartition(", ")
            if sep and out and out[-1][0] == author:
                out[-1].append(year)
            else:
                out.append([author, year] if sep else [seg])
        return "(" + "; ".join(", ".join(g) for g in out) + ")"

    def narrative_parts(self, key: str) -> tuple[str, str]:
        """('Autor et al.', '(2019)'): plain author text + the year-only citation (suppress-author)."""
        inner = self.cite([key])[1:-1]
        author, _, year = inner.rpartition(", ")
        return author, f"({year})"

    def narrative(self, key: str) -> str:
        """'Autor et al. (2019)' derived from the parenthetical form '(Autor et al., 2019)'."""
        author, year = self.narrative_parts(key)
        return f"{author} {year}"

    # ---- bibliography
    def bibliography(self, keys: list[str]) -> dict[str, str]:
        out = {}
        if not self._suffix_set:  # no in-text citation was rendered before: derive the suffixes from this list
            self.set_cited(keys)
        for k in dict.fromkeys(keys):
            item = self._csl(k)
            if item["type"] == "report" and not item.get("author"):
                out[k] = self._legal_entry(item)
                continue
            bib = self._bib([k], formatter.html)
            bib.register(Citation([CitationItem(k)]))
            entry = self._fix_ranges(str(bib.bibliography()[0]), item.get("page"))
            out[k] = self._with_accessed(entry, item)
        return out

    MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
              "noviembre", "diciembre")

    def _with_accessed(self, entry: str, item: dict) -> str:
        """APA 7 for web pages that change: 'Recuperado el D de mes de AAAA, de URL' (needs an accessed date)."""
        parts = (item.get("accessed") or {}).get("date-parts", [[]])[0]
        if item.get("type") != "webpage" or len(parts) < 3:
            return entry
        urls = list(URL_RE.finditer(entry))
        if not urls:
            return entry
        m = urls[-1]
        y, mo, d = parts[:3]
        return f"{entry[:m.start()]}Recuperado el {d} de {self.MONTHS[mo - 1]} de {y}, de {entry[m.start():]}"

    @staticmethod
    def _legal_entry(item: dict) -> str:
        """APA 7 legal form: Title of the act, Source, Number (Year). URL (citeproc-py cannot do it)."""
        year = item["issued"]["date-parts"][0][0]
        parts = [html.escape(item["title"], quote=False)]
        if item.get("publisher"):
            parts.append(html.escape(item["publisher"], quote=False))
        if item.get("number"):
            parts.append(html.escape(item["number"], quote=False))
        entry = ", ".join(parts) + f" ({year})."
        return entry + (f" {item['URL']}" if item.get("URL") else "")

    @staticmethod
    def _fix_ranges(entry: str, page: str | None) -> str:
        """citeproc-py prints the page range with a hyphen; APA wants an en dash. Only that range changes."""
        if not page or "–" not in page:
            return entry
        hyphenated = page.replace("–", "-")
        parts = URL_RE.split(entry)
        return "".join(p if i % 2 else p.replace(hyphenated, page) for i, p in enumerate(parts))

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


def stable_id(*parts: str, n: int = 8) -> str:
    """Deterministic short id (lowercase hex) so identical builds give identical files."""
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:n]


def citation_runs(renderer: CiteRenderer, keys: list[str], narrative: bool = False, size: int = 12,
                  citation_id: str | None = None) -> list:
    """A Zotero ZOTERO_ITEM complex field for one citation; visible text == formattedCitation.

    A narrative citation is the author as plain text (added by the caller) followed by this field holding
    only the year, with suppress-author so a Zotero refresh keeps 'Autor et al. (2019)'."""
    visible = renderer.narrative_parts(keys[0])[1] if narrative else renderer.cite(keys)
    items = []
    for k in keys:
        it = {"id": renderer.numeric_id[k], "uris": [], "itemData": renderer.item_data(k)}
        if narrative:
            it["suppress-author"] = True
        items.append(it)
    payload = {
        "citationID": citation_id or stable_id(*keys),
        "properties": {"formattedCitation": visible, "plainCitation": visible, "noteIndex": 0},
        "citationItems": items,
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


def new_session_id(seed: str = "") -> str:
    return stable_id("session", seed)


def zotero_pref(session_id: str) -> str:
    return ('<data data-version="3"><session id="%s"/><style id="http://www.zotero.org/styles/apa" locale="es-ES" '
            'hasBibliography="1" bibliographyStyleHasBeenSet="1"/><prefs><pref name="fieldType" value="Field"/>'
            "</prefs></data>" % session_id)


PROP_FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
CP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"


def custom_props_xml(session_id: str, existing: str | None = None) -> str:
    """docProps/custom.xml with ZOTERO_PREF_n (Word caps a property value at 255 chars).

    If the template already has custom properties they are kept; only ZOTERO_PREF_* are (re)written."""
    from lxml import etree

    data = zotero_pref(session_id)
    chunks = [data[i:i + 250] for i in range(0, len(data), 250)]
    if existing:
        root = etree.fromstring(existing.encode("utf-8"))
        for prop in list(root):
            if (prop.get("name") or "").startswith("ZOTERO_PREF_"):
                root.remove(prop)
        pid = max([int(p.get("pid", "1")) for p in root] + [1])
    else:
        root = etree.Element(f"{{{CP_NS}}}Properties", nsmap={None: CP_NS, "vt": VT_NS})
        pid = 1
    for i, c in enumerate(chunks):
        prop = etree.SubElement(root, f"{{{CP_NS}}}property", fmtid=PROP_FMTID, pid=str(pid + i + 1),
                                name=f"ZOTERO_PREF_{i + 1}")
        etree.SubElement(prop, f"{{{VT_NS}}}lpwstr").text = c
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True).decode("utf-8")
