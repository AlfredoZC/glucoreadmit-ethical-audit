"""Design constants of the audit exposed as metrics (cfg_*), read from the modules that use them."""
from __future__ import annotations

from readmit_audit import fairness, mitigation, preprocess, privacy, robustness
from readmit_audit.config import SEED
from readmit_audit.explain import SAMPLE_N


def design_constants() -> dict:
    return {
        "cfg_seed": SEED,
        "cfg_split_train": preprocess.SPLIT_TRAIN, "cfg_split_val": preprocess.SPLIT_VAL,
        "cfg_split_test": preprocess.SPLIT_TEST,
        "cfg_min_n": fairness.MIN_N, "cfg_min_pos": fairness.MIN_POS,
        "cfg_n_boot_fairness": fairness.N_BOOT_FAIRNESS, "cfg_n_boot_mitigation": mitigation.N_BOOT_MITIGATION,
        "cfg_abstention_halfwidth": robustness.ABSTAIN_WIDTH, "cfg_capacity_pct": robustness.CAPACITY_PCT,
        "cfg_noise_sigmas": list(robustness.NOISE_SIGMAS), "cfg_ood_multiplier": robustness.OOD_FACTOR,
        "cfg_shap_sample": SAMPLE_N, "cfg_mia_n": privacy.MIA_N,
        "cfg_eo_difference_bound": mitigation.EO_DIFFERENCE_BOUND, "cfg_ba_loss_budget": mitigation.BA_BUDGET,
        "cfg_kanon_qi1": list(privacy.QI1), "cfg_kanon_qi2": list(privacy.QI2), "cfg_kanon_qi3": list(privacy.QI3),
    }


def write_design_constants() -> None:
    from readmit_audit import results

    results.update_metrics(design_constants())
