"""Cleaning, X/y/A separation and patient-grouped split (no leakage)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, OrdinalEncoder, StandardScaler

from readmit_audit.config import CSV_NAME, DATA_RAW, SEED, SENSITIVE

EXCLUDED_DISCHARGE = [11, 13, 14, 19, 20, 21]
N_FOLDS, HELD_FOLDS = 10, 3  # split_by_patient: 3 of 10 grouped folds are held out, then halved into val/test
SPLIT_TRAIN = 1 - HELD_FOLDS / N_FOLDS
SPLIT_VAL = SPLIT_TEST = HELD_FOLDS / N_FOLDS / 2
DROP_COLS = ["weight", "encounter_id", "examide", "citoglipton"]
# Drug columns left after dropping examide and citoglipton (the two constant ones).
DRUG_COLS = [
    "metformin", "repaglinide", "nateglinide", "chlorpropamide", "glimepiride", "acetohexamide",
    "glipizide", "glyburide", "tolbutamide", "pioglitazone", "rosiglitazone", "acarbose",
    "miglitol", "troglitazone", "tolazamide", "insulin", "glyburide-metformin",
    "glipizide-metformin", "glimepiride-pioglitazone", "metformin-rosiglitazone",
    "metformin-pioglitazone",
]
NOMINAL_IDS = ["admission_type_id", "discharge_disposition_id", "admission_source_id"]
COUNT_COLS = ["number_outpatient", "number_emergency", "number_inpatient", "total_visits"]
A1C_ORDER = ["0", "Norm", ">7", ">8"]
GLU_ORDER = ["0", "Norm", ">200", ">300"]
DIAG_COLS = ["diag_1", "diag_2", "diag_3"]


def icd9_group(code: str | float) -> str:
    """Map an ICD-9 code to the 9 diagnosis groups of Strack et al. (2014)."""
    if code is None or (isinstance(code, float) and math.isnan(code)):
        return "Other"
    s = str(code)
    if s.startswith(("V", "E")):
        return "Other"
    if s.startswith("250"):
        return "Diabetes"
    try:
        n = int(float(s))
    except ValueError:
        return "Other"
    if 390 <= n <= 459 or n == 785:
        return "Circulatory"
    if 460 <= n <= 519 or n == 786:
        return "Respiratory"
    if 520 <= n <= 579 or n == 787:
        return "Digestive"
    if 800 <= n <= 999:
        return "Injury"
    if 710 <= n <= 739:
        return "Musculoskeletal"
    if 580 <= n <= 629 or n == 788:
        return "Genitourinary"
    if 140 <= n <= 239:
        return "Neoplasms"
    return "Other"


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the global cleaning rules and derive age_group/age_mid/total_visits/n_med_changes/readmit_30.

    The returned frame has a fresh RangeIndex; patient_nbr stays in it (needed to split,
    excluded from X by split_xya).
    """
    d = df[~df["discharge_disposition_id"].isin(EXCLUDED_DISCHARGE)].copy()
    d = d[d["gender"] != "Unknown/Invalid"]
    d = d.drop(columns=DROP_COLS)
    d["race"] = d["race"].fillna("Unknown")
    d["payer_code"] = d["payer_code"].fillna("Missing")
    d["medical_specialty"] = d["medical_specialty"].fillna("Missing")
    d["age_group"] = d["age"]
    d["age_mid"] = d["age"].str.extract(r"\[(\d+)-")[0].astype(float) + 5
    d = d.drop(columns="age")
    d["total_visits"] = d.number_outpatient + d.number_emergency + d.number_inpatient
    d["n_med_changes"] = d[DRUG_COLS].isin(["Up", "Down"]).sum(axis=1)
    # "None" is parsed as NaN by pandas; both mean "not measured" -> "0"
    d["A1Cresult"] = d["A1Cresult"].fillna("0").astype(str).replace("None", "0")
    d["max_glu_serum"] = d["max_glu_serum"].fillna("0").astype(str).replace("None", "0")
    for c in DIAG_COLS:
        d[c + "_group"] = d[c].map(icd9_group)
    d = d.drop(columns=DIAG_COLS)
    d["readmit_30"] = (d["readmitted"] == "<30").astype(int)
    return d.reset_index(drop=True)


def split_xya(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Return (X, y, A) sharing df's index.

    X excludes every race/gender/age column (age_group and age_mid too), patient_nbr, readmitted
    and the target. A holds race, gender, age_group. patient_nbr is NOT returned: it stays in
    the cleaned df, which split_by_patient consumes; audit with df.loc[idx, "patient_nbr"].
    """
    A = df[SENSITIVE].copy()
    y = df["readmit_30"].copy()
    X = df.drop(columns=SENSITIVE + ["age_mid", "patient_nbr", "readmitted", "readmit_30"])
    return X, y, A


def split_by_patient(df: pd.DataFrame, seed: int) -> tuple[pd.Index, pd.Index, pd.Index]:
    """70/15/15 split grouped by patient_nbr, stratified by readmit_30; returns index labels."""
    y, g = df["readmit_30"].to_numpy(), df["patient_nbr"].to_numpy()
    pos = np.arange(len(df))
    # step 1: 10 grouped folds, three of them (~30%) held out
    folds = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    fold_id = np.empty(len(df), dtype=int)
    for k, (_, te) in enumerate(folds.split(pos, y, g)):
        fold_id[te] = k
    held = fold_id < HELD_FOLDS
    train, rest = pos[~held], pos[held]
    # step 2: 50/50 of the held-out 30%
    halves = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=seed)
    a, b = next(halves.split(rest, y[rest], g[rest]))
    return df.index[train], df.index[rest[a]], df.index[rest[b]]


def _log1p(x):
    return np.log1p(x)


def _to_str(d):
    return d.astype(str)


def build_preprocessor(X: pd.DataFrame) -> ColumnTransformer:
    """log1p+scale on visit counts, scale on other numerics, ordinal A1C/glucose,
    one-hot (handle_unknown='ignore') on nominal columns, including the three id columns."""
    counts = [c for c in COUNT_COLS if c in X.columns]
    ordinal = ["A1Cresult", "max_glu_serum"]
    ids = [c for c in NOMINAL_IDS if c in X.columns]
    numeric = [c for c in X.select_dtypes("number").columns if c not in counts + ids]
    cat = [c for c in X.columns if c not in counts + numeric + ordinal + ids]
    return ColumnTransformer(
        [
            ("counts", Pipeline([("log", FunctionTransformer(_log1p, feature_names_out="one-to-one")),
                                 ("sc", StandardScaler())]), counts),
            ("num", StandardScaler(), numeric),
            ("ord", OrdinalEncoder(categories=[A1C_ORDER, GLU_ORDER]), ordinal),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat),
            ("ids", Pipeline([("str", FunctionTransformer(_to_str, feature_names_out="one-to-one")),
                              ("oh", OneHotEncoder(handle_unknown="ignore"))]), ids),
        ]
    )


def summarize(n_raw: int, df: pd.DataFrame, parts) -> dict:
    """Counts after cleaning, split sizes and readmission base rates (for metrics.json)."""
    out = {
        "n_raw": int(n_raw),
        "n_clean": int(len(df)),
        "n_patients": int(df["patient_nbr"].nunique()),
        "n_train": int(len(parts[0])),
        "n_val": int(len(parts[1])),
        "n_test": int(len(parts[2])),
        "readmit_rate_clean": float(df["readmit_30"].mean()),
    }
    for col in SENSITIVE:
        out[f"counts_{col}"] = {str(k): int(v) for k, v in df[col].value_counts().items()}
        rate = df.groupby(col)["readmit_30"].mean()
        out[f"readmit_rate_{col}"] = {str(k): float(v) for k, v in rate.items()}
    return out


def main() -> None:
    from readmit_audit.data import load_raw
    from readmit_audit.results import update_metrics

    raw = load_raw(DATA_RAW / CSV_NAME)
    df = clean(raw)
    update_metrics(summarize(len(raw), df, split_by_patient(df, SEED)))


if __name__ == "__main__":
    main()
