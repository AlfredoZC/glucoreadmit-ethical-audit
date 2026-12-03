import json
import re
from pathlib import Path

from readmit_audit import model_card as mc

ROOT = Path(__file__).resolve().parents[1]


def _metrics():
    return json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))


def test_render_uses_metrics_values():
    m = _metrics()
    txt = mc.render(m)
    assert f"{m['hgb_test_auroc']:.3f}".replace(".", ",") in txt or f"{m['hgb_test_auroc']:.3f}" in txt
    assert f"{m['n_test']:,}".replace(",", " ") in txt
    assert "{" not in txt and "}" not in txt  # no unfilled placeholder


def test_render_is_sober_spanish_without_emoji_or_rules():
    txt = mc.render(_metrics())
    assert not re.search(r"[\U0001F300-\U0001FAFF☀-➿]", txt)
    assert "\n---" not in txt
    for section in ("Uso previsto", "Datos", "Métricas", "Límites", "Equidad", "Supuestos"):
        assert section in txt


def test_render_handles_missing_keys_without_crashing():
    txt = mc.render({"audited_model": "hgb"})
    assert "no disponible" in txt


def test_render_states_capacity_is_an_assumption():
    txt = mc.render(_metrics())
    assert "supuesto" in txt.lower() and "no son datos" in txt.lower()


def test_render_is_deterministic():
    m = _metrics()
    assert mc.render(m) == mc.render(m)


def test_card_uses_decimal_point_and_two_decimal_percentages():
    m = _metrics()
    txt = mc.render(m)
    assert f"{m['readmit_rate_clean'] * 100:.2f} %" in txt  # e.g. 11.39 %
    assert not re.search(r"\d,\d", txt)  # no decimal comma


def test_card_does_not_claim_a_human_review_process():
    txt = mc.render(_metrics())
    assert "Simulación de escalamiento" in txt
    assert "no hay un proceso de revisión humana implementado" in txt
    assert "Escalamiento a revisión humana" not in txt


def test_card_expands_abbreviations_on_first_use():
    txt = mc.render(_metrics())
    assert txt.index("HistGradientBoosting") < txt.index("HGB")
    assert txt.index("tasa de falsos negativos") < txt.index("FNR")


def test_card_capacity_table_and_sensitivity_come_from_code_constants():
    from readmit_audit.capacity_audit import CAPACITIES

    txt = mc.render(_metrics())
    for c in CAPACITIES:
        assert f"| {int(round(c * 100))} % |" in txt


def test_card_shows_capacity_fnr_with_intervals_by_group():
    m = _metrics()
    txt = mc.render(m)
    assert f"{m['cap_fnr_gender_Male_ci_low']:.3f}" in txt and f"{m['cap_fnr_gender_Male_ci_high']:.3f}" in txt


def test_card_calls_the_cap_an_assumed_call_capacity_not_review_capacity():
    txt = mc.render(_metrics())
    assert "Capacidad de revisión del" not in txt
    assert "capacidad de revisión del" not in txt
    assert "capacidad de llamadas de seguimiento" in txt
    assert "100 llamadas de seguimiento por cada 1 000 altas" in txt
    assert "no es capacidad de revisión humana" in txt
    assert "no hay un proceso de revisión humana implementado" in txt


def test_card_has_explainability_section_from_metrics():
    m = _metrics()
    txt = mc.render(m)
    assert "## Explicabilidad" in txt
    sec = txt.split("## Explicabilidad")[1].split("\n## ")[0]
    for feat in m["shap_top5"]:
        assert feat in sec
    assert f"{m['shap_stability_spearman']:.3f}" in sec
    assert f"{m['cf_payer_flip_pct_max']:.2f} %" in sec and f"{m['cf_admission_flip_pct']:.2f} %" in sec
    assert f"{m['cf_payer_flip_n_max']:,}".replace(",", " ") in sec
    assert f"{m['cf_admission_flip_n']:,}".replace(",", " ") in sec
    assert f"{m['cf_n_test']:,}".replace(",", " ") in sec
    assert "máximo" in sec and "importancia global" in sec
    assert "no es fiel" not in sec and "infiel" not in sec


def test_card_states_each_bootstrap_replicate_count():
    m = _metrics()
    sec = mc.render(m).split("## Supuestos")[1]
    fmt = lambda k: f"{m[k]:,}".replace(",", " ")  # noqa: E731
    assert f"{fmt('cfg_n_boot_fairness')} por encuentro en las métricas de equidad por grupo" in sec
    assert f"{fmt('cfg_n_boot_mitigation')} por encuentro en los IC de la ΔTPR de las mitigaciones" in sec
    assert f"{fmt('cluster_n_boot')} por paciente" in sec
    assert f"{fmt('mitigp_n_boot')} por paciente en el contraste pareado de las mitigaciones" in sec
