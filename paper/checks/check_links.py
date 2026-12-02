"""Link checker: every URL in the manuscript/presentation must open for an automated client.

Usage:
    python paper/checks/check_links.py [--refs paper/references.json] [files.docx|.pptx ...]
Writes paper/out/links_report.csv; exit code 1 if any URL is 'broken'.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import certifi
import pandas as pd
import requests
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.common import URL_RE, clean_url  # noqa: E402

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
DOI_API = "https://doi.org/api/handles/"
# doi.org sits behind Cloudflare, which rejects a spoofed Chrome UA coming from a non-browser TLS stack.
API_UA = "Mozilla/5.0 (compatible; link-checker/1.0)"
BLOCK_STATUSES = {401, 403, 429, 451, 999}
DOI_URL_RE = re.compile(r"^https?://(?:dx\.)?doi\.org/(10\..+)$", re.I)


def ua_for(url: str) -> str:
    """doi.org rejects a spoofed browser UA from a non-browser TLS stack; everything else gets the browser UA."""
    return API_UA if DOI_URL_RE.match(url) else BROWSER_UA


def _get(session: requests.Session, url: str, timeout: float) -> tuple[int, str, str]:
    """Return (status, final_url, error). status 0 = no response (timeout, DNS, TLS, refused)."""
    try:
        r = session.get(url, timeout=timeout, allow_redirects=True, stream=True, verify=certifi.where(),
                        headers={"User-Agent": ua_for(url)})
        r.close()
        return r.status_code, r.url, ""
    except requests.RequestException as e:
        return 0, url, type(e).__name__


def _fetch_with_retry(session, url, timeout, retry_delay) -> tuple[int, str, str]:
    status, final, err = _get(session, url, timeout)
    if status == 0 or status >= 500 or status == 429:
        time.sleep(retry_delay)
        status, final, err = _get(session, url, timeout)
    return status, final, err


def doi_handle(session: requests.Session, doi: str, doi_api: str, timeout: float) -> tuple[bool, str | None]:
    """Query the handle API: (registered?, landing-page URL)."""
    try:
        r = session.get(doi_api + doi, timeout=timeout, verify=certifi.where(), headers={"User-Agent": API_UA})
        data = r.json()
        if r.status_code == 200 and data.get("responseCode") == 1:
            target = next((v["data"]["value"] for v in data.get("values", []) if v.get("type") == "URL"), None)
            return True, target
    except (requests.RequestException, ValueError, KeyError):
        pass
    return False, None


def check_links(
    urls: list[str],
    *,
    doi_map: dict[str, str] | None = None,
    doi_api: str = DOI_API,
    timeout: float = 20,
    retry_delay: float = 2,
) -> pd.DataFrame:
    """Check each URL. doi_map maps url -> DOI (DOI-style URLs are detected automatically)."""
    doi_map = dict(doi_map or {})
    session = requests.Session()
    session.headers.update({"User-Agent": BROWSER_UA, "Accept": "text/html,application/pdf,*/*;q=0.8"})
    rows = []
    for url in dict.fromkeys(urls):  # de-duplicate, keep order
        doi = doi_map.get(url) or (m.group(1) if (m := DOI_URL_RE.match(url)) else None)
        doi_valid, _target = doi_handle(session, doi, doi_api, timeout) if doi else (None, None)
        # the printed URL itself is fetched (redirects followed); its final status is what a reader gets
        status, final, err = _fetch_with_retry(session, url, timeout, retry_delay)
        ok = 200 <= status < 400
        if ok:
            verdict = "ok"
        elif status in BLOCK_STATUSES and doi_valid:
            verdict = "blocked_but_doi_valid"  # the publisher blocks bots but the DOI is registered
        elif status == 0 or status >= 500:
            verdict = "unreachable"  # no excuse even with a valid DOI: the page did not answer
        else:
            verdict = "broken"
        rows.append({"url": url, "status": status, "final_url": final, "ok": ok, "doi": doi,
                     "doi_valid": doi_valid, "error": err, "verdict": verdict,
                     "passed": verdict in ("ok", "blocked_but_doi_valid")})
    return pd.DataFrame(rows, columns=["url", "status", "final_url", "ok", "doi", "doi_valid", "error", "verdict",
                                       "passed"])


def urls_from_references(path: str | Path, policy: str = "doi") -> tuple[list[str], dict[str, str]]:
    """Link of each reference. policy 'doi' (default, what the manuscript prints): the URL (DOI link when there
    is a DOI); policy 'open': the stored `open_url` (landing page that does not block bots) when defined."""
    refs = json.loads(Path(path).read_text(encoding="utf-8"))
    urls, doi_map = [], {}
    for r in refs:
        link = (r.get("open_url") if policy == "open" else None) or r.get("URL")
        if link:
            urls.append(link)
            if r.get("DOI"):
                doi_map[link] = r["DOI"]
    return urls, doi_map


_clean = clean_url
MD_LINK_RE = re.compile(r"\[[^\]]*\]\((https?://\S+?)\)(?=[\s.,;:*_]|$)")


def extract_urls(path: str | Path) -> list[str]:
    """URLs from a .docx/.pptx/.md: external hyperlink relationships + URLs typed in visible text.

    Visible text only (w:t / a:t); the Zotero field JSON in w:instrText is ignored on purpose.
    """
    found: list[str] = []
    if Path(path).suffix.lower() == ".md":  # GFM: bare URLs, <url> autolinks and [text](url) links
        text = Path(path).read_text(encoding="utf-8")
        text = MD_LINK_RE.sub(lambda m: " " + m.group(1) + " ", text)  # [label](url) -> url
        return list(dict.fromkeys(u for u in (_clean(x) for x in URL_RE.findall(text)) if u.startswith("http")))
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith(".rels"):
                root = etree.fromstring(z.read(name))
                for rel in root:
                    if rel.get("TargetMode") == "External" and rel.get("Type", "").endswith("/hyperlink"):
                        found.append(_clean(rel.get("Target")))
            elif name.endswith(".xml") and (name.startswith("word/") or name.startswith("ppt/slides/")
                                            or name.startswith("ppt/notesSlides/")):
                root = etree.fromstring(z.read(name))
                for el in root.iter():
                    if isinstance(el.tag, str) and el.tag.endswith("}t") and el.text:
                        found.extend(_clean(u) for u in URL_RE.findall(el.text))
    return list(dict.fromkeys(u for u in found if u.startswith("http")))


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--refs", default=str(Path(__file__).resolve().parents[1] / "references.json"))
    ap.add_argument("--policy", choices=("doi", "open"), default="doi")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "out" / "links_report.csv"))
    a = ap.parse_args(argv)
    urls, doi_map = urls_from_references(a.refs, a.policy)
    for f in a.files:
        urls += extract_urls(f)
    df = check_links(urls, doi_map=doi_map)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False, encoding="utf-8")
    print(df.verdict.value_counts().to_string())
    bad = df[df.verdict != "ok"]
    if len(bad):
        print(bad[["url", "status", "doi_valid", "verdict", "error"]].to_string(index=False))
    return 0 if df.passed.all() else 1


if __name__ == "__main__":
    sys.exit(main())
