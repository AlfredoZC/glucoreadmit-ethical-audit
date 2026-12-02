from pathlib import Path

SEED: int = 42
ROOT: Path = Path(__file__).resolve().parents[2]
DATA_RAW: Path = ROOT / "data" / "raw"
RESULTS: Path = ROOT / "results"
SENSITIVE: list[str] = ["race", "gender", "age_group"]
UCI_URL = (
    "https://archive.ics.uci.edu/static/public/296/"
    "diabetes+130-us+hospitals+for+years+1999-2008.zip"
)
CSV_NAME = "diabetic_data.csv"
