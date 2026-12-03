"""Capture desktop/mobile screenshots of the running demo (dev tool). Usage: python app/capture.py [port]"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

port = sys.argv[1] if len(sys.argv) > 1 else "8599"
out = Path(__file__).parent / "screenshots"
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, (w, h) in {"desktop": (1440, 900), "mobile": (390, 844)}.items():
        pg = b.new_page(viewport={"width": w, "height": h})
        errs = []
        pg.on("console", lambda m, e=errs: m.type == "error" and e.append(m.text))
        pg.on("pageerror", lambda e, l=errs: l.append(str(e)))
        pg.goto(f"http://localhost:{port}", wait_until="networkidle")
        pg.wait_for_selector(".gr-prob", timeout=60000)
        pg.get_by_role("button", name="Registrar decisión").wait_for(timeout=60000)
        pg.wait_for_timeout(1200)
        h = pg.evaluate("document.querySelector('[data-testid=stMain]').scrollHeight")
        pg.set_viewport_size({"width": w, "height": h + 20})
        pg.wait_for_timeout(800)
        pg.screenshot(path=str(out / f"{name}.png"), full_page=True)
        print(name, "console errors:", errs)
        pg.close()
    b.close()
