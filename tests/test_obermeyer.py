import numpy as np
import pandas as pd

from readmit_audit.obermeyer import decile_table, run, top_share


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
    assert top_share(df, "cost_t", 0.97) == 0.0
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
