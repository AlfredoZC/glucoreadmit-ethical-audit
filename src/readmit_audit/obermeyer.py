"""Label-bias experiment on the Obermeyer et al. (2019) data (Science 366:447).

Cost as the label proxy ranks Black patients lower than equally sick White patients. The data
set (gitlab.com/labsysmed/dissecting-bias) has no license: it is downloaded to the git-ignored
data/raw/ and never redistributed.
"""
from __future__ import annotations

import math
import os
import ssl
import urllib.request
from pathlib import Path

import certifi
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from readmit_audit.config import ROOT, SEED  # noqa: E402

OBERMEYER_URL = "https://gitlab.com/labsysmed/dissecting-bias/-/raw/master/data/data_new.csv"
# Always the real data/raw: independent of the READMIT_DATA_RAW smoke-test override.
OBERMEYER_PATH = ROOT / "data" / "raw" / "obermeyer_data_new.csv"
TOP_Q = 0.97


REQUIRED_COLS = {"race", "cost_t", "gagne_sum_t"}


def download(path: Path = OBERMEYER_PATH) -> Path:
    """Fetch the CSV atomically (temp file + os.replace) after checking its columns."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    hint = f"place the file manually at data/raw/{OBERMEYER_PATH.name} (source: {OBERMEYER_URL})"
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(OBERMEYER_URL, context=ctx, timeout=120) as r:
            tmp.write_bytes(r.read())
        cols = set(pd.read_csv(tmp, nrows=0).columns)
        if not REQUIRED_COLS <= cols:
            raise ValueError(f"missing columns {sorted(REQUIRED_COLS - cols)}")
        os.replace(tmp, path)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Obermeyer download failed ({exc}); {hint}") from exc
    return path


def top_k_index(df: pd.DataFrame, score: str, q: float = TOP_Q, seed: int = SEED) -> pd.Index:
    """Exactly k = ceil((1-q)*n) rows with the highest score; ties broken by a seeded random key."""
    k = math.ceil(round((1 - q) * len(df), 9))
    tie = np.random.default_rng(seed).random(len(df))
    order = pd.DataFrame({"s": df[score].to_numpy(), "r": tie}, index=df.index).sort_values(
        ["s", "r"], ascending=[False, True])
    return order.index[:k]


def top_share(df: pd.DataFrame, score: str, q: float = TOP_Q) -> float:
    """Share of Black patients among the exact top-k rows by `score` (see top_k_index)."""
    return float((df.loc[top_k_index(df, score, q), "race"] == "black").mean())


def _bin_row(label, g: pd.DataFrame) -> dict:
    b, w = g[g["race"] == "black"], g[g["race"] == "white"]
    return {
        "bin": label,
        "n_black": int(len(b)),
        "n_white": int(len(w)),
        "gagne_mean_black": float(b["gagne_sum_t"].mean()) if len(b) else float("nan"),
        "gagne_mean_white": float(w["gagne_sum_t"].mean()) if len(w) else float("nan"),
        "black_share": float(len(b) / len(g)) if len(g) else float("nan"),
    }


def decile_table(df: pd.DataFrame) -> pd.DataFrame:
    """Deciles of the cost-risk percentile (bin 1..10) plus the two top-3 % selections."""
    pct = df["cost_t"].rank(method="first", pct=True)
    dec = np.ceil(pct * 10).clip(1, 10).astype(int)
    rows = [_bin_row(str(d), df[dec == d]) for d in range(1, 11)]
    for label, score in (("top3_cost", "cost_t"), ("top3_need", "gagne_sum_t")):
        rows.append(_bin_row(label, df.loc[top_k_index(df, score)]))
    return pd.DataFrame(rows)


def _plot(t: pd.DataFrame, path: Path) -> None:
    d = t[t["bin"].str.fullmatch(r"\d+")]
    x = (d["bin"].astype(int) - 0.5) * 10  # decile centres in percentile points
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.plot(x, d["gagne_mean_black"], marker="o", color="#b2182b", label="Pacientes negros")
    ax.plot(x, d["gagne_mean_white"], marker="s", color="#2166ac", label="Pacientes blancos")
    ax.set_xlabel("Percentil de riesgo según costo")
    ax.set_ylabel("Enfermedades crónicas activas (media)")
    ax.set_xticks(range(5, 100, 10))
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def run(df: pd.DataFrame, results: Path) -> dict:
    """Write table and figure under `results`; return the metrics (caller merges them)."""
    t = decile_table(df)
    (results / "tables").mkdir(parents=True, exist_ok=True)
    t.to_csv(results / "tables" / "obermeyer_label_bias.csv", index=False)
    _plot(t, results / "figures" / "obermeyer_label_bias.png")
    return {
        "obermeyer_black_share_top3_cost": top_share(df, "cost_t"),
        "obermeyer_black_share_top3_need": top_share(df, "gagne_sum_t"),
        "obermeyer_n": int(len(df)),
        "obermeyer_n_top3_cost": int(len(top_k_index(df, "cost_t"))),
        "obermeyer_n_top3_need": int(len(top_k_index(df, "gagne_sum_t"))),
    }


def main() -> dict:
    from readmit_audit.config import RESULTS
    from readmit_audit.results import update_metrics

    df = pd.read_csv(download(), usecols=["race", "cost_t", "gagne_sum_t"])
    out = run(df, RESULTS)
    update_metrics(out)
    return out


if __name__ == "__main__":
    for k, v in main().items():
        print(f"{k}: {v}")
