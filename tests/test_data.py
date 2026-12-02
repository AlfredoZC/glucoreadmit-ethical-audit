import pytest

from readmit_audit import config
from readmit_audit.data import download_uci, load_raw


@pytest.fixture(scope="module")
def raw_df():
    csv = download_uci(config.DATA_RAW)
    return load_raw(csv)


def test_load_raw_shape(raw_df):
    assert raw_df.shape == (101766, 50)
    assert (raw_df.readmitted == "<30").sum() == 11357


def test_missing_values_parsed_as_nan(raw_df):
    assert raw_df["race"].isna().sum() > 0
    assert not (raw_df["race"] == "?").any()


def test_config_constants():
    assert config.SEED == 42
    assert config.SENSITIVE == ["race", "gender", "age_group"]
    assert config.DATA_RAW.name == "raw"
