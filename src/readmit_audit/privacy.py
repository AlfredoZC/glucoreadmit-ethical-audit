"""Privacy risk: k-anonymity (re-identification) and membership inference (train-test gap)."""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from readmit_audit.config import DATA_RAW, RESULTS, SEED

QI1 = ["age_group", "gender", "race"]
QI2 = QI1 + ["payer_code", "admission_source_id"]
QI3 = QI2 + ["medical_specialty", "discharge_disposition_id", "time_in_hospital", "diag_1_group"]
QI_SETS = {"qi1": QI1, "qi2": QI2, "qi3": QI3}
EPS = 1e-12
MIA_N = 5000  # members / non-members per membership-inference attack


def k_anonymity(df: pd.DataFrame, quasi_ids: list[str]) -> dict:
    """k of each row = size of its equivalence class over quasi_ids.

    pct_unique: % of rows with k == 1; pct_k_lt_5: % of rows with k < 5; median_k over rows.
    """
    k = df.groupby(quasi_ids, dropna=False, observed=True)[quasi_ids[0]].transform("size")
    return {
        "pct_unique": float((k == 1).mean() * 100),
        "pct_k_lt_5": float((k < 5).mean() * 100),
        "median_k": float(k.median()),
    }


def _neg_loss(model, X, y) -> np.ndarray:
    """Attack score = -log-loss of the true label (higher = more 'member-like')."""
    p = np.clip(model.predict_proba(X)[:, 1], EPS, 1 - EPS)
    y = np.asarray(y)
    return np.where(y == 1, np.log(p), np.log(1 - p))


def membership_inference_auc(model, X_tr, y_tr, X_te, y_te, n: int = MIA_N, seed: int = SEED) -> float:
    """AUC of a loss-threshold attack: n random train rows (members) vs n test rows (non-members).

    0.5 = no leakage; the further above 0.5, the more the model reveals who was in the training set.
    """
    rng = np.random.default_rng(seed)
    n = min(n, len(X_tr), len(X_te))
    i_tr = rng.choice(len(X_tr), n, replace=False)
    i_te = rng.choice(len(X_te), n, replace=False)
    s_in = _neg_loss(model, X_tr.iloc[i_tr], np.asarray(y_tr)[i_tr])
    s_out = _neg_loss(model, X_te.iloc[i_te], np.asarray(y_te)[i_te])
    return float(roc_auc_score(np.r_[np.ones(n), np.zeros(n)], np.r_[s_in, s_out]))


def train_test_gap(model, X_tr, y_tr, X_te, y_te) -> float:
    """Train AUROC minus test AUROC (a large gap = memorization = a privacy breach)."""
    a_tr = roc_auc_score(y_tr, model.predict_proba(X_tr)[:, 1])
    a_te = roc_auc_score(y_te, model.predict_proba(X_te)[:, 1])
    return float(a_tr - a_te)


def kanonymity_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per patient (first encounter), three quasi-identifier sets."""
    one = df.drop_duplicates("patient_nbr", keep="first")
    rows = [{"qi_set": name, "quasi_ids": "+".join(qi), "n_patients": len(one), **k_anonymity(one, qi)}
            for name, qi in QI_SETS.items()]
    return pd.DataFrame(rows)


def main() -> None:
    from readmit_audit.config import CSV_NAME
    from readmit_audit.data import load_raw
    from readmit_audit.preprocess import clean, split_xya
    from readmit_audit.results import update_metrics

    df = clean(load_raw(DATA_RAW / CSV_NAME))
    tables = RESULTS / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    metrics: dict = {}

    kt = kanonymity_table(df)
    kt.to_csv(tables / "privacy_kanonymity.csv", index=False)
    for r in kt.itertuples():
        metrics[f"kanon_{r.qi_set}_pct_unique"] = r.pct_unique
        metrics[f"kanon_{r.qi_set}_pct_k_lt_5"] = r.pct_k_lt_5

    X, y, _ = split_xya(df)
    idx = joblib.load(RESULTS / "cache" / "split_idx.joblib")
    X_tr, y_tr, X_te, y_te = X.loc[idx["train"]], y.loc[idx["train"]], X.loc[idx["test"]], y.loc[idx["test"]]
    rows = []
    for name in ("logreg", "hgb"):
        m = joblib.load(RESULTS / "cache" / f"{name}.joblib")
        auc = membership_inference_auc(m, X_tr, y_tr, X_te, y_te)
        gap = train_test_gap(m, X_tr, y_tr, X_te, y_te)
        rows.append({"model": name, "mia_auc": auc, "train_test_gap": gap})
        metrics[f"mia_auc_{name}"] = auc
        metrics[f"train_test_gap_{name}"] = gap
    pd.DataFrame(rows).to_csv(tables / "privacy_mia.csv", index=False)
    update_metrics(metrics)
    print(kt.to_string(index=False))
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
