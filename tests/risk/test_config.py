"""Risk rule validation: constrained declarative conditions only."""
from __future__ import annotations

import pytest

from preventvital.risk.config import RISK_CATEGORIES, parse_config
from tests.risk.conftest import real_like, synthetic, synthetic_rules


def test_fixtures_are_valid_and_synthetic():
    for r in synthetic_rules():
        conf = parse_config(r)
        assert conf.synthetic and conf.rule_id.startswith("synthetic-") and conf.category in RISK_CATEGORIES


def test_supported_categories():
    assert set(RISK_CATEGORIES) == {"prediabetes_indicators", "dyslipidemia", "fatty_liver_pattern",
                                    "anemia_indicators", "vitamin_d_deficiency", "vitamin_b12_deficiency",
                                    "kidney_function_change", "thyroid_imbalance"}


@pytest.mark.parametrize("key", ["status", "approver_name", "approval_date", "approved_by", "checksum"])
def test_approval_fields_cannot_be_imported(key):
    with pytest.raises(ValueError, match="approval"):
        parse_config({**synthetic(), key: "x"})


def _cond(c):
    return synthetic(condition=c)


@pytest.mark.parametrize("cfg", [
    synthetic(synthetic=False),                                      # synthetic id without flag
    real_like(synthetic=True),                                       # flag without synthetic- prefix
    synthetic(category="cancer_risk"),                               # unsupported category
    synthetic(clinical_references=[]),
    synthetic(limitations=[]),
    synthetic(expiry_date="2025-01-01"),
    synthetic(flag_label="You have dyslipidemia"),                   # diagnostic wording
    synthetic(flag_label="Diagnosis: high LDL"),
    synthetic(extra_field=1),
    _cond({"compare": {"obs": "ldl", "op": "ge", "value": "abc"}}),  # not a decimal
    _cond({"compare": {"obs": "ldl", "op": ">=", "value": "1"}}),    # operator not in the allowed set
    _cond({"compare": {"obs": "ldl", "op": "ge", "value": "1", "expr": "__import__('os')"}}),
    _cond({"python": "ldl > 1"}),                                     # arbitrary expressions are not a node type
    _cond({"compare": {"obs": "ldl", "op": "ge", "value": "1"}, "any": []}),  # two node kinds
    _cond({"all": []}),
    _cond({"compare": {"obs": "nope", "op": "ge", "value": "1"}}),    # undeclared observation
    _cond({"between": {"obs": "ldl", "low": "5", "high": "1", "low_inclusive": True, "high_inclusive": True}}),
    _cond({"interpretation": {"obs": "ldl", "states": ["very_bad"]}}),
    _cond({"repeated": {"obs": "ldl", "op": "ge", "value": "1", "min_count": 1, "within_days": 30}}),
    synthetic(observations=[{"ref": "ldl", "test_id": "not_a_test", "unit": "mg/dL", "max_age_days": 30}]),
    synthetic(observations=[{"ref": "ldl", "test_id": "ldl_cholesterol", "unit": "kg", "max_age_days": 30}]),
    synthetic(observations=[{"ref": "ldl", "test_id": "ldl_cholesterol", "unit": "mg/dL", "max_age_days": 0}]),
])
def test_malformed_rules_rejected(cfg):
    with pytest.raises(ValueError):
        parse_config(cfg)


def test_unused_observation_rejected():
    r = synthetic("synthetic-demo-hdl-pattern")
    r["observations"].append({"ref": "ldl", "test_id": "ldl_cholesterol", "unit": "mg/dL", "max_age_days": 30})
    with pytest.raises(ValueError, match="not used"):
        parse_config(r)


def test_nesting_depth_limited():
    node = {"compare": {"obs": "hdl", "op": "lt", "value": "1"}}
    for _ in range(7):
        node = {"all": [node]}
    with pytest.raises(ValueError, match="nested"):
        parse_config(synthetic("synthetic-demo-hdl-pattern", condition=node))


def test_needs_a_required_observation():
    r = synthetic("synthetic-demo-hdl-pattern")
    r["observations"][0]["required"] = False
    with pytest.raises(ValueError, match="required"):
        parse_config(r)
