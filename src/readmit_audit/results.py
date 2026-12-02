"""Tiny helper to merge figures into results/metrics.json."""
from __future__ import annotations

import json
import math

from readmit_audit.config import RESULTS

METRICS_PATH = RESULTS / "metrics.json"


def _clean(v):
    """NaN/inf -> None so metrics.json stays strict JSON (null)."""
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def update_metrics(d: dict) -> None:
    """Merge d into results/metrics.json (created if missing); keys should be snake_case."""
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else {}
    cur.update(_clean(d))
    METRICS_PATH.write_text(json.dumps(cur, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
