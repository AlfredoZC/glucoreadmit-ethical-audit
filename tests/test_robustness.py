from readmit_audit.robustness import OOD_N, ood_sample_size


def test_ood_sample_size_capped_on_tiny_input():
    assert ood_sample_size(1490) == 1490  # smoke run: never larger than the test set
    assert ood_sample_size(14901) == OOD_N  # full data unchanged
    assert ood_sample_size(0) == 0
