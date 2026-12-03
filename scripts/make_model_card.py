"""Generate MODEL_CARD.md from results/metrics.json (no number is typed by hand)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from readmit_audit.model_card import main  # noqa: E402

if __name__ == "__main__":
    main()
