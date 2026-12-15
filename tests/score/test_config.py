"""Scoring configuration validation."""
from __future__ import annotations

import pytest

from preventvital.score.config import parse_config
from tests.score.conftest import real_like, synthetic


def test_fixture_is_valid_and_synthetic():
    c = parse_config(synthetic())
    assert c.synthetic and c.formula_id.startswith("synthetic-")
    assert {d.id for d in c.domains} <= {"metabolic", "heart", "liver_kidney", "nutrition", "lifestyle"}


@pytest.mark.parametrize("key", ["status", "approver_name", "approval_date", "approved_by", "review_status"])
def test_approval_fields_cannot_be_imported(key):
    with pytest.raises(ValueError, match="approval"):
        parse_config({**synthetic(), key: "Dr Example"})


@pytest.mark.parametrize("changes", [
    {"synthetic": False},                                     # synthetic id without the flag
    {"formula_id": "demo-formula"},                           # synthetic flag without the prefix
    {"domains": []},
    {"clinical_references": []},
    {"limitations": []},
    {"expiry_date": "2025-01-01"},                            # before effective date
    {"unknown_field": 1},
    {"missing_data": {"min_domain_coverage": "1.5", "min_overall_coverage": "0.2", "min_scored_domains": 1}},
    {"recency": {"max_age_days": 0}},
    {"scale": {"min": "100", "max": "0"}},
])
def test_malformed_configurations_rejected(changes):
    with pytest.raises(ValueError):
        parse_config(synthetic(**changes))


def _param(**p):
    c = synthetic()
    c["parameters"][0].update(p)
    return c


@pytest.mark.parametrize("cfg", [
    _param(test_id="not_a_test"),
    _param(unit="kg"),
    _param(domain="nope"),
    _param(weight="0"),
    _param(weight="-1"),
    _param(normalization={"method": "piecewise_linear", "points": [["1", "0"], ["0", "100"]]}),
    _param(normalization={"method": "piecewise_linear", "points": [["0", "0"], ["1", "500"]]}),  # outside scale
    _param(normalization={"method": "bands", "bands": []}),
])
def test_bad_parameters_rejected(cfg):
    with pytest.raises(ValueError):
        parse_config(cfg)


def test_every_domain_needs_a_parameter():
    c = synthetic()
    c["domains"].append({"id": "lifestyle", "label": "Lifestyle", "weight": "1"})
    with pytest.raises(ValueError, match="lifestyle"):
        parse_config(c)


def test_real_configuration_shape_validates():
    assert not parse_config(real_like()).synthetic
