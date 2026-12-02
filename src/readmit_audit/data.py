"""Download and load the UCI Diabetes 130-US hospitals dataset (UCI id 296)."""
from __future__ import annotations

import shutil
import ssl
import urllib.request
import zipfile
from pathlib import Path

import certifi
import pandas as pd

from readmit_audit.config import CSV_NAME, UCI_URL

ZIP_NAME = "diabetes.zip"


def _fetch(url: str, target: Path) -> None:
    """Download url to target using certifi's CA bundle (verification stays on)."""
    ctx = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(url, context=ctx, timeout=120) as resp, open(target, "wb") as fh:
        shutil.copyfileobj(resp, fh)


def download_uci(dest: Path) -> Path:
    """Ensure diabetic_data.csv exists in dest (download + unzip if missing); return its path."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    csv_path = dest / CSV_NAME
    if csv_path.exists():
        return csv_path
    zip_path = dest / ZIP_NAME
    if not zip_path.exists():
        _fetch(UCI_URL, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        # read the single member by name and write it ourselves (no path traversal)
        csv_path.write_bytes(zf.read(CSV_NAME))
    return csv_path


def load_raw(path: Path) -> pd.DataFrame:
    """Read the raw CSV, treating '?' as missing."""
    return pd.read_csv(path, na_values="?", low_memory=False)
