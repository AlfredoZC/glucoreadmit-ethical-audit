import numpy as np
import pandas as pd

import json

import pytest

from readmit_audit.obermeyer import decile_table, download, run, top_k_index, top_share


def _frame(n=1000, seed=0):
    rng = np.random.default_rng(seed)
    race = np.where(rng.random(n) < 0.2, "black", "white")
    need = rng.poisson(1.5, n) + (race == "black") * 1  # black patients sicker at same cost
    cost = rng.gamma(2.0, 1000.0, n) + 500.0 * need - (race == "black") * 800.0
    return pd.DataFrame({"race": race, "cost_t": cost.clip(0), "gagne_sum_t": need})


def test_top_share_toy():
    df = pd.DataFrame({"race": ["black"] * 3 + ["white"] * 97, "cost_t": np.arange(100.0),
                       "gagne_sum_t": np.arange(100.0)[::-1]})
    # top 3 % by cost = the 3 highest values (white rows 97..99 are indices 3..99) -> no black
    assert top_share(df, "cost_t", 0.97) == 0.0  # k = ceil(3) = 3
    # by need the top 3 are indices 0,1,2 -> all black
    assert top_share(df, "gagne_sum_t", 0.97) == 1.0


def test_decile_table_columns_and_counts():
    df = _frame()
    t = decile_table(df)
    assert {"bin", "n_black", "n_white", "gagne_mean_black", "gagne_mean_white"} <= set(t.columns)
    dec = t[t["bin"].astype(str).str.fullmatch(r"\d+")]
    assert len(dec) == 10
    assert dec["n_black"].sum() == (df.race == "black").sum()
    assert dec["n_white"].sum() == (df.race == "white").sum()


def test_run_writes_outputs_and_metrics(tmp_path):
    out = run(_frame(), tmp_path)
    assert (tmp_path / "tables" / "obermeyer_label_bias.csv").exists()
    assert (tmp_path / "figures" / "obermeyer_label_bias.png").exists()
    assert out["obermeyer_n"] == 1000
    # synthetic label bias: black share under cost proxy is lower than under need
    assert out["obermeyer_black_share_top3_cost"] < out["obermeyer_black_share_top3_need"]


def test_top_k_exact_size_with_heavy_ties():
    rng = np.random.default_rng(1)
    n = 1000
    df = pd.DataFrame({"race": np.where(rng.random(n) < 0.3, "black", "white"),
                       "cost_t": rng.gamma(2.0, 1000.0, n),
                       "gagne_sum_t": rng.poisson(0.7, n)})  # few distinct values -> many ties
    assert (df["gagne_sum_t"] >= df["gagne_sum_t"].quantile(0.97)).sum() > 30  # ties would over-select
    k = int(np.ceil(0.03 * n))
    for score in ("cost_t", "gagne_sum_t"):
        idx = top_k_index(df, score)
        assert len(idx) == k and idx.is_unique
        thr = df.loc[idx, score].min()
        assert (df.loc[idx, score] >= thr).all() and (df[score] > thr).sum() <= k  # exact-k rule
    assert top_k_index(df, "gagne_sum_t").equals(top_k_index(df, "gagne_sum_t"))  # seeded
    out = run(df, __import__("pathlib").Path(__import__("tempfile").mkdtemp()))
    assert out["obermeyer_n_top3_cost"] == out["obermeyer_n_top3_need"] == k


def test_download_is_atomic_and_checks_columns(tmp_path, monkeypatch):
    import readmit_audit.obermeyer as ob

    class R:
        def __init__(self, b): self.b = b
        def read(self): return self.b
        def __enter__(self): return self
        def __exit__(self, *a): return False

    target = tmp_path / "o.csv"
    monkeypatch.setattr(ob.urllib.request, "urlopen", lambda *a, **k: R(b"<html>error</html>"))
    with pytest.raises(RuntimeError, match="obermeyer_data_new.csv"):
        download(target)
    assert not target.exists() and not list(tmp_path.glob("*.tmp"))
    good = b"race,cost_t,gagne_sum_t\nblack,1,1\n"
    monkeypatch.setattr(ob.urllib.request, "urlopen", lambda *a, **k: R(good))
    assert download(target) == target and target.read_bytes() == good
