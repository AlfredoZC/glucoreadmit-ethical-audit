"""Tiny helper to merge figures into results/metrics.json."""
from __future__ import annotations

import json

from readmit_audit.config import RESULTS

METRICS_PATH = RESULTS / "metrics.json"


def update_metrics(d: dict) -> None:
    """Merge d into results/metrics.json (created if missing); keys should be snake_case."""
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else {}
    cur.update(d)
    METRICS_PATH.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
