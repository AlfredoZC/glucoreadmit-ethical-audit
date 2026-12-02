import json

import numpy as np
import pandas as pd
import pytest

from readmit_audit import results
from readmit_audit.config import DATA_RAW, SEED
from readmit_audit.data import load_raw
from readmit_audit.preprocess import (
    build_preprocessor,
    clean,
    icd9_group,
    split_by_patient,
    split_xya,
)

EXCLUDED_DISCHARGE = {11, 13, 14, 19, 20, 21}


@pytest.fixture(scope="module")
def df():
    return clean(load_raw(DATA_RAW / "diabetic_data.csv"))


@pytest.fixture(scope="module")
def parts(df):
    return split_by_patient(df, SEED)


def test_icd9_group():
    assert icd9_group("250.83") == "Diabetes"
    assert icd9_group("428") == "Circulatory"
    assert icd9_group("785") == "Circulatory"
    assert icd9_group("486") == "Respiratory"
    assert icd9_group("788") == "Genitourinary"
    assert icd9_group("574") == "Digestive"
    assert icd9_group("820") == "Injury"
    assert icd9_group("715") == "Musculoskeletal"
    assert icd9_group("153") == "Neoplasms"
    assert icd9_group("V57") == "Other"
    assert icd9_group("E909") == "Other"
    assert icd9_group(float("nan")) == "Other"


def test_clean_exclusions(df):
    assert not df["discharge_disposition_id"].isin(EXCLUDED_DISCHARGE).any()
    assert not (df["gender"] == "Unknown/Invalid").any()
    for col in ["weight", "encounter_id", "examide", "citoglipton"]:
        assert col not in df.columns
    assert df["race"].notna().all() and "Unknown" in set(df["race"])
    assert df["payer_code"].notna().all() and df["medical_specialty"].notna().all()
    assert set(df["readmit_30"]) == {0, 1}
    assert {"age_mid", "age_group", "total_visits", "n_med_changes", "patient_nbr"} <= set(df.columns)
    assert df["age_group"].str.startswith("[").all()


def test_derived_features(df):
    assert (df["total_visits"] == df.number_outpatient + df.number_emergency + df.number_inpatient).all()
    assert df["age_mid"].between(5, 95).all()
    assert df["n_med_changes"].between(0, 23).all()


def test_split_no_patient_overlap(df, parts):
    sets = [set(df.loc[p, "patient_nbr"]) for p in parts]
    assert not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2])
    assert sum(len(p) for p in parts) == len(df)


def test_split_proportions(df, parts):
    for p, target in zip(parts, (0.70, 0.15, 0.15)):
        assert abs(len(p) / len(df) - target) <= 0.02
    base = df["readmit_30"].mean()
    for p in parts:
        assert abs(df.loc[p, "readmit_30"].mean() - base) < 0.01


def test_no_sensitive_in_X(df):
    X, y, A = split_xya(df)
    assert not [c for c in X.columns if c.startswith(("race", "gender", "age"))]
    assert "patient_nbr" not in X.columns and "readmitted" not in X.columns
    assert "readmit_30" not in X.columns
    assert list(A.columns) == ["race", "gender", "age_group"]
    assert X.index.equals(y.index) and X.index.equals(A.index) and len(X) == len(df)


def test_split_reproducible(df, parts):
    again = split_by_patient(df, SEED)
    for a, b in zip(parts, again):
        assert a.equals(b)


def test_preprocessor_fit_transform(df, parts):
    X, y, A = split_xya(df)
    pre = build_preprocessor(X)
    tr = pre.fit_transform(X.loc[parts[0]])
    out = pre.transform(X.loc[parts[2]])
    assert out.shape[1] == tr.shape[1]
    assert np.isfinite(out.toarray() if hasattr(out, "toarray") else out).all()
    names = pre.get_feature_names_out()
    assert not [n for n in names if "race" in n or "gender" in n or "age" in n.split("__")[1]]


def test_update_metrics_merges(tmp_path, monkeypatch):
    f = tmp_path / "metrics.json"
    monkeypatch.setattr(results, "METRICS_PATH", f)
    results.update_metrics({"a": 1})
    results.update_metrics({"b": 2})
    assert json.loads(f.read_text()) == {"a": 1, "b": 2}


def test_split_fractions_match_design_constants():
    import numpy as np
    import pandas as pd
    from readmit_audit import preprocess as pp
    rng = np.random.default_rng(0)
    n = 6000
    df = pd.DataFrame({"patient_nbr": rng.integers(0, 3000, n), "readmit_30": (rng.random(n) < 0.1).astype(int)})
    tr, va, te = pp.split_by_patient(df, 42)
    for part, frac in ((tr, pp.SPLIT_TRAIN), (va, pp.SPLIT_VAL), (te, pp.SPLIT_TEST)):
        assert abs(len(part) / n - frac) < 0.03
    assert pp.SPLIT_TRAIN == pytest.approx(1 - pp.HELD_FOLDS / pp.N_FOLDS)
    assert pp.SPLIT_VAL == pp.SPLIT_TEST == pytest.approx(pp.HELD_FOLDS / pp.N_FOLDS / 2)
