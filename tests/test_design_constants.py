import json

from readmit_audit import design_constants as dc
from readmit_audit.privacy import QI1, QI2, QI3


def test_design_constants_values_come_from_modules():
    c = dc.design_constants()
    assert c["cfg_seed"] == 42
    assert (c["cfg_split_train"], c["cfg_split_val"], c["cfg_split_test"]) == (0.70, 0.15, 0.15)
    assert (c["cfg_min_n"], c["cfg_min_pos"]) == (100, 30)
    assert (c["cfg_n_boot_fairness"], c["cfg_n_boot_mitigation"]) == (1000, 500)
    assert c["cfg_abstention_halfwidth"] == 0.05 and c["cfg_capacity_pct"] == 0.10
    assert c["cfg_noise_sigmas"] == [0.1, 0.25, 0.5] and c["cfg_ood_multiplier"] == 3
    assert (c["cfg_shap_sample"], c["cfg_mia_n"]) == (2000, 5000)
    assert (c["cfg_eo_difference_bound"], c["cfg_ba_loss_budget"]) == (0.02, 0.02)
    assert (c["cfg_kanon_qi1"], c["cfg_kanon_qi2"], c["cfg_kanon_qi3"]) == (QI1, QI2, QI3)
    json.dumps(c)


def test_write_design_constants_merges_into_metrics(tmp_path, monkeypatch):
    from readmit_audit import results
    monkeypatch.setattr(results, "METRICS_PATH", tmp_path / "metrics.json")
    dc.write_design_constants()
    assert json.loads((tmp_path / "metrics.json").read_text())["cfg_min_n"] == 100
