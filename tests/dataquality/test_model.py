"""DQ-01, 05, 08, 10, 12: pure data-quality classifiers. Synthetic values only."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from preventvital.dataquality import model as M


def view(value="104", unit="mg/dL", test_id="glucose_fasting", sample="2026-03-12", confirmation="confirmed",
         comparator=None, mapping="exact"):
    return {"current": {"value": value, "unit": unit, "comparator": comparator},
            "identity": {"test_id": test_id, "mapping_method": mapping}, "confirmation": confirmation,
            "dates": {"sample": sample}, "method": M.method_of(None)}


@pytest.mark.parametrize("kw,status,reason", [
    ({}, M.VALID, None),
    ({"value": "Positive", "unit": None}, M.VALID, None),               # qualitative results are valid
    ({"value": "0.5", "comparator": "<"}, M.VALID, None),                # censored results are valid
    ({"value": "99999"}, M.VALID, None),                                  # never rejected as clinically unusual
    ({"value": "-3"}, M.VALID, None),
    ({"confirmation": "unconfirmed"}, M.UNCONFIRMED, "not_confirmed_by_user"),
    ({"value": None}, M.INCOMPLETE, "value_missing"),
    ({"value": "not done"}, M.INCOMPLETE, "value_not_measured"),
    ({"value": "1o4"}, M.INVALID_FORMAT, "value_not_a_number_or_recognised_result"),
    ({"sample": None}, M.INCOMPLETE, "sample_date_missing"),
    ({"unit": None}, M.INCOMPLETE, "unit_missing"),
    ({"test_id": None}, M.UNSUPPORTED, "test_identity_unknown"),
    ({"unit": "bananas/L"}, M.UNSUPPORTED, "unit_not_in_registry"),
    ({"value": "6,2"}, M.AMBIGUOUS, "decimal_comma_ambiguous"),
    ({"mapping": "fuzzy"}, M.AMBIGUOUS, "test_name_matched_approximately"),
])
def test_validation(kw, status, reason):
    out = M.validate(view(**kw))
    assert out["status"] == status
    assert (reason in out["reasons"]) if reason else out["reasons"] == []


def test_missing_states_are_explicit_never_zero_or_normal():
    for st in M.MISSING_STATES:
        m = M.missing(st)
        assert m["value"] is None and m["missing"] == st and "normal" not in m["missing_text"].lower()
    with pytest.raises(ValueError):
        M.missing("assumed_normal")


def test_freshness_reports_age_only_without_an_approved_rule():
    now = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
    f = M.freshness({"sample": "2025-12-18"}, now=now)
    assert f["age_days"] == 365 and f["too_old"] is None
    unapproved = M.freshness({"sample": "2025-12-18"}, now=now, recency_rule={"max_age_days": 30})
    assert unapproved["too_old"] is None
    approved = M.freshness({"sample": "2025-12-18"}, now=now,
                           recency_rule={"max_age_days": 30, "approved": True, "config_id": "synthetic"})
    assert approved["too_old"] is True and approved["recency_rule"]["config_id"] == "synthetic"


def test_freshness_unknown_and_timezone_edge_cases():
    now = datetime(2026, 12, 18, 0, 30, tzinfo=timezone.utc)
    assert M.freshness({}, now=now)["date_status"] == "unknown"
    assert M.freshness({"measurement": "2026-12-17T10:00:00"}, now=now)["date_status"] == "timezone_unknown"
    # 23:30 IST on the 17th is 18:00 UTC on the 17th: same instant whatever zone it was written in
    a = M.freshness({"measurement": "2026-12-17T23:30:00+05:30"}, now=now)
    b = M.freshness({"measurement": "2026-12-17T18:00:00+00:00"}, now=now)
    assert a["age_days"] == b["age_days"] == 0
    assert M.freshness({"sample": "2027-01-01"}, now=now)["date_status"] == "in_future"
    assert M.freshness({"sample": "31/12/2026"}, now=now)["date_status"] == "invalid"


def test_method_is_preserved_and_never_inferred():
    assert M.method_of(None)["status"] == "not_recorded"
    m = M.method_of({"specimen": "serum", "fasting_status": "fasting"})
    assert m["specimen"] == "serum" and m["assay"] is None and m["recorded_fields"] == ["fasting_status", "specimen"]
    a, b = M.method_of({"specimen": "serum"}), M.method_of({"specimen": "plasma"})
    assert M.method_compatible(a, b)["status"] == "method_incompatible"
    assert M.method_compatible(a, M.method_of(None), required=("assay",))["status"] == "method_unknown"
    assert M.method_compatible(M.method_of({"assay": "x"}), M.method_of({"assay": "X"}),
                               required=("assay",))["status"] == "verified_compatible"


def test_lab_view_preserves_original_and_never_claims_clinical_verification():
    obs = SimpleNamespace(id="o1", status="confirmed", raw={"printed_name": "FBS", "value_text": "104",
                          "unit_text": "mg/dl", "reference_range_text": "70 - 100", "flag_text": "H", "page": 1,
                          "source": "ocr"}, normalized={"test_id": "glucose_fasting", "mapping_method": "exact"},
                          user_values={"value": "105"}, confirmed={"test_id": "glucose_fasting", "value": "105",
                          "unit": "mg/dL", "sample_date": "2026-03-12", "test_name": "Fasting glucose"},
                          created_at=datetime(2026, 3, 13), confirmed_at=datetime(2026, 3, 14))
    rep = SimpleNamespace(id="r1", status="confirmed", metadata_confirmed={"sample_date": "2026-03-12"},
                          metadata_user=None, metadata_raw=None)
    v = M.lab_view(obs, rep, revisions=[{"sequence": 1, "kind": "observation", "observation_id": "o1",
                                          "changes": {"value": {"from": "104", "to": "105"}},
                                          "created_at": "2026-03-13T00:00:00+00:00"}])
    assert v["original"]["value"] == "104" and v["current"]["value"] == "105"
    assert v["provenance"]["sources"] == [M.OCR_EXTRACTED, M.PATIENT_CORRECTED, M.PATIENT_CONFIRMED]
    assert v["provenance"]["clinically_verified"] is False
    assert "not clinically verified" in v["provenance"]["verification"]
    assert v["correction_history"][0]["fields"] == ["value"]
    assert v["dates"]["confirmation"].endswith("+00:00")
    for text in M.VERIFICATION_STATEMENT.values():
        assert "clinically verified" not in text.replace("not clinically verified", "")


def test_date_only_sample_is_not_in_the_future_while_it_is_today_somewhere():
    """Phase 20 benchmark F04 (found by the frozen benchmark): 19 Dec is already today in India at 20:00 UTC."""
    from datetime import datetime, timezone
    from preventvital.dataquality import model as M
    now = datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc)
    f = M.freshness({"sample": "2026-12-19"}, now=now)
    assert f["date_status"] == "known" and f["age_days"] == 0 and f["precision"] == "day_timezone_unknown"
    assert M.freshness({"sample": "2026-12-21"}, now=now)["date_status"] == "in_future"


def test_official_ucum_codes_resolve_to_the_same_units():
    """Phase 20 benchmark C07/C08/C19/C22: UCUM codes such as [lb_av], [in_i], [ft_i] and mm[Hg] resolve."""
    from preventvital.dataquality import units as U
    assert U.convert("5", "[ft_i]", "[in_i]").unrounded == "60"
    assert U.convert("154", "[lb_av]", "kg").unrounded.startswith("69.85322498")
    assert U.convert("120", "mm[Hg]", "kPa").unrounded == "15.99864"
    assert U.convert("37", "Cel", "[degF]").unrounded == "98.6"
    assert U.convert("40", "[IU]/L", "U/L").status == U.ARBITRARY
