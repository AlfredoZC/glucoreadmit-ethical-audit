import os
from pathlib import Path

SEED: int = 42
ROOT: Path = Path(__file__).resolve().parents[2]
# Optional overrides (smoke tests write to a temporary dir and never touch the real results/)
DATA_RAW: Path = Path(os.environ.get("READMIT_DATA_RAW") or ROOT / "data" / "raw")
RESULTS: Path = Path(os.environ.get("READMIT_RESULTS_DIR") or ROOT / "results")
SENSITIVE: list[str] = ["race", "gender", "age_group"]
UCI_URL = (
    "https://archive.ics.uci.edu/static/public/296/"
    "diabetes+130-us+hospitals+for+years+1999-2008.zip"
)
CSV_NAME = "diabetic_data.csv"
