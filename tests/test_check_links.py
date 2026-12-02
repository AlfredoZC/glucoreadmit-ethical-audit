"""Tests for paper/checks/check_links.py using a real local HTTP server (no mocks)."""
from __future__ import annotations

import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paper"))

from checks.check_links import check_links, extract_urls, urls_from_references  # noqa: E402

HITS: dict[str, int] = {}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def do_GET(self):  # noqa: N802
        HITS[self.path] = HITS.get(self.path, 0) + 1
        if self.path == "/ok":
            self._send(200, b"hello")
        elif self.path == "/redir":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
        elif self.path == "/missing":
            self._send(404, b"nope")
        elif self.path == "/blocked":
            self._send(403, b"bot")
        elif self.path == "/err500":
            self._send(500, b"boom")
        elif self.path == "/flaky":
            self._send(200 if HITS[self.path] > 1 else 503, b"x")
        elif self.path == "/slow":
            import time

            time.sleep(2)
            self._send(200, b"late")
        elif self.path == "/api/handles/10.1/good":
            self._send(200, json.dumps({"responseCode": 1}).encode())
        elif self.path == "/api/handles/10.1/bad":
            self._send(404, json.dumps({"responseCode": 100}).encode())
        else:
            self._send(404, b"?")

    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def base():
    class Quiet(http.server.ThreadingHTTPServer):
        def handle_error(self, *a):  # clients that time out on /slow break the pipe: expected
            pass

    srv = Quiet(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def row(df, url):
    return df[df.url == url].iloc[0]


def test_ok_redirect_and_broken(base):
    df = check_links([f"{base}/ok", f"{base}/redir", f"{base}/missing"], retry_delay=0)
    assert row(df, f"{base}/ok").verdict == "ok"
    r = row(df, f"{base}/redir")
    assert r.verdict == "ok" and r.final_url == f"{base}/ok" and r.status == 200
    m = row(df, f"{base}/missing")
    assert m.verdict == "broken" and m.status == 404 and not m.ok


def test_retries_once_on_server_error(base):
    HITS.clear()
    df = check_links([f"{base}/flaky"], retry_delay=0)
    assert row(df, f"{base}/flaky").verdict == "ok"
    assert HITS["/flaky"] == 2


def test_timeout_is_unreachable_without_doi(base):
    df = check_links([f"{base}/slow"], timeout=0.3, retry_delay=0)
    r = df.iloc[0]
    assert r.verdict == "unreachable" and r.status == 0 and not r.passed


def test_unreachable_and_5xx_are_not_excused_by_a_valid_doi(base):
    urls = [f"{base}/slow", f"{base}/err500"]
    dm = {u: "10.1/good" for u in urls}
    df = check_links(urls, doi_map=dm, doi_api=f"{base}/api/handles/", timeout=0.3, retry_delay=0)
    assert list(df.verdict) == ["unreachable", "unreachable"]
    assert not df.passed.any()


def test_connection_refused_is_unreachable_after_retry():
    df = check_links(["http://127.0.0.1:9/x"], timeout=1, retry_delay=0)
    assert df.iloc[0].verdict == "unreachable"


def test_doi_org_urls_use_the_non_spoofed_user_agent():
    from checks.check_links import API_UA, BROWSER_UA, ua_for

    assert ua_for("https://doi.org/10.1/x") == API_UA
    assert ua_for("https://example.org/x") == BROWSER_UA


def test_blocked_but_doi_valid(base):
    # A DOI URL whose landing page blocks bots but whose handle is registered.
    url = f"{base}/blocked"
    df = check_links([url], doi_map={url: "10.1/good"}, doi_api=f"{base}/api/handles/", retry_delay=0)
    r = df.iloc[0]
    assert r.verdict == "blocked_but_doi_valid" and bool(r.doi_valid)


def test_blocked_with_invalid_doi_is_broken(base):
    url = f"{base}/blocked"
    df = check_links([url], doi_map={url: "10.1/bad"}, doi_api=f"{base}/api/handles/", retry_delay=0)
    assert df.iloc[0].verdict == "broken"


def test_404_with_valid_doi_stays_broken(base):
    url = f"{base}/missing"
    df = check_links([url], doi_map={url: "10.1/good"}, doi_api=f"{base}/api/handles/", retry_delay=0)
    assert df.iloc[0].verdict == "broken"


def test_urls_from_references_collects_url_and_doi(tmp_path):
    refs = tmp_path / "r.json"
    refs.write_text(json.dumps([
        {"id": "a", "DOI": "10.1/x", "URL": "https://doi.org/10.1/x"},
        {"id": "b", "URL": "https://example.org/p"},
    ]))
    urls, doi_map = urls_from_references(refs)
    assert urls == ["https://doi.org/10.1/x", "https://example.org/p"]
    assert doi_map == {"https://doi.org/10.1/x": "10.1/x"}


def test_default_policy_checks_the_doi_link_and_open_policy_the_alternative(tmp_path):
    refs = tmp_path / "r.json"
    refs.write_text(json.dumps([
        {"id": "a", "DOI": "10.1/x", "URL": "https://doi.org/10.1/x", "open_url": "https://pmc.example.org/PMC1/"},
    ]))
    urls, doi_map = urls_from_references(refs)
    assert urls == ["https://doi.org/10.1/x"] and doi_map == {"https://doi.org/10.1/x": "10.1/x"}
    urls, doi_map = urls_from_references(refs, policy="open")
    assert urls == ["https://pmc.example.org/PMC1/"]
    assert doi_map == {"https://pmc.example.org/PMC1/": "10.1/x"}


def test_blocked_doi_counts_as_pass(base):
    url = f"{base}/blocked"
    df = check_links([url], doi_map={url: "10.1/good"}, doi_api=f"{base}/api/handles/", retry_delay=0)
    assert bool(df.iloc[0].passed) is True
    df = check_links([f"{base}/missing"], retry_delay=0)
    assert bool(df.iloc[0].passed) is False


def test_extract_urls_ghassemi_and_ncdrisc_dois_are_complete(tmp_path):
    import docx

    d = docx.Document()
    d.add_paragraph("https://doi.org/10.1016/S2589-7500(21)00208-9. Y https://doi.org/10.1016/S0140-6736(24)02317-1.")
    d.save(tmp_path / "g.docx")
    assert extract_urls(tmp_path / "g.docx") == ["https://doi.org/10.1016/S2589-7500(21)00208-9",
                                                 "https://doi.org/10.1016/S0140-6736(24)02317-1"]


def test_extract_urls_keeps_balanced_parentheses_in_dois(tmp_path):
    import docx

    d = docx.Document()
    d.add_paragraph("Fuente (https://doi.org/10.1016/S0140-6736(24)02317-1), y más.")
    d.save(tmp_path / "p.docx")
    assert extract_urls(tmp_path / "p.docx") == ["https://doi.org/10.1016/S0140-6736(24)02317-1"]


def test_extract_urls_from_docx_and_pptx(tmp_path):
    import docx
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx import Presentation

    d = docx.Document()
    p = d.add_paragraph("Ver https://example.org/texto. Y más")
    rid = d.part.relate_to("https://example.org/enlace", RT.HYPERLINK, is_external=True)
    assert rid
    d.save(tmp_path / "a.docx")
    assert set(extract_urls(tmp_path / "a.docx")) == {"https://example.org/texto", "https://example.org/enlace"}

    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[5])
    s.shapes.title.text = "Fuente http://data.europa.eu/eli/reg/2024/1689/oj"
    pr.save(tmp_path / "a.pptx")
    assert extract_urls(tmp_path / "a.pptx") == ["http://data.europa.eu/eli/reg/2024/1689/oj"]
