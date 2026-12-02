"""Render presentacion.pptx -> PDF (LibreOffice) -> one PNG per slide (PyMuPDF)."""
import subprocess, sys
from pathlib import Path
import fitz
out = Path(__file__).parent / "out"
subprocess.run(["C:/Program Files/LibreOffice/program/soffice.exe", "--headless", "--convert-to", "pdf",
                "--outdir", str(out), str(out / "presentacion.pptx")], check=True, capture_output=True)
png = out / "slides"; png.mkdir(exist_ok=True)
for f in png.glob("*.png"): f.unlink()
doc = fitz.open(out / "presentacion.pdf")
for i, p in enumerate(doc, 1):
    p.get_pixmap(dpi=100).save(png / f"slide_{i:02d}.png")
print(len(doc), "slides")
