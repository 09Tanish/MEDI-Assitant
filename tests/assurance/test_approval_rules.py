"""
One set of approval rules for every clinical configuration (audit package 6, AUD-01-008).

Each rule is tried on each of the six registries. All configurations are arbitrary test values: nothing here is, or claims
to be, a clinical approval.
"""
from __future__ import annotations

import ast
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import insert, update

from preventvital.cardio import registry as cardio_models
from preventvital.cardio import service as cardio
from preventvital.clinical import service as labs_rules
from preventvital.clinical.governance import ClinicalConfigError, Registry, checksum
from preventvital.programs import service as programs
from preventvital.risk import service as risk
from preventvital.score import service as score
from tests.cardio.test_api_governance import approval as cardio_request
from tests.interpretation.conftest import SYNTHETIC_CRITICAL, rule
from tests.programs.conftest import real_like as real_program
from tests.programs.conftest import real_policy
from tests.risk.conftest import real_like as real_risk_rule
from tests.score.conftest import real_like as real_score

ROOT = Path(__file__).resolve().parents[2] / "preventvital"
REGISTRIES: dict[str, tuple[Registry, dict]] = {
    "lab_rules": (labs_rules.REGISTRY, rule(SYNTHETIC_CRITICAL, rule_id="test-governance-glucose", synthetic=False)),
    "vital_score": (score.REGISTRY, real_score()),
    "risk_rules": (risk.REGISTRY, real_risk_rule()),
    "programs": (programs.PROGRAMS, real_program()),
    "program_policy": (programs.POLICIES, real_policy()),
    "cardio_models": (cardio.REGISTRY, cardio_request()),
}
DEV, PROD = {"ENV_NAME": "development"}, {"ENV_NAME": "production"}
ON = date(2026, 12, 24)


@pytest.fixture(params=sorted(REGISTRIES))
def case(request, app, monkeypatch):
    monkeypatch.setattr(cardio_models, "personal_use_blockers", lambda m: [])     # the scientific blockers have their own tests
    reg, conf = REGISTRIES[request.param]
    with app.app_context(), app.extensions["preventvital"].db.session_factory() as s:
        yield reg, dict(conf), s


def approved(reg, conf, s):
    rec = reg.create_draft(s, DEV, conf, actor_user_id="submitter")
    reg.review(s, DEV, getattr(rec, reg.key), rec.version, "approved", approver_user_id="reviewer", approver_name="Dr Synthetic")
    s.flush()
    return rec


def in_database(reg, s, **values):
    """A change made past the application."""
    s.execute(update(reg.model).values(**values).execution_options(synchronize_session=False))
    s.expire_all()


def codes(reg, s, cfg=DEV, on=ON):
    rows, mode, refused = reg.active(s, cfg, on)
    assert rows == [] and mode is None
    return refused


def test_an_approved_configuration_runs_with_its_approval(case):
    reg, conf, s = case
    assert reg.active(s, DEV, ON) == ([], None, [])
    rec = reg.create_draft(s, DEV, conf, actor_user_id="submitter")
    assert codes(reg, s) == []                                              # a draft is never used
    reg.review(s, DEV, getattr(rec, reg.key), 1, "approved", approver_user_id="reviewer", approver_name="Dr Synthetic")
    rows, mode, refused = reg.active(s, DEV, ON)
    assert (len(rows), mode, refused) == (1, "approved", [])
    assert rows[0].snapshot() == {"record_id": rec.id, reg.key: getattr(rec, reg.key), "version": 1, "checksum": rec.checksum,
                                  "mode": "approved", "approver_name": "Dr Synthetic",
                                  "approval_date": rec.approval_date.isoformat(), "config": rec.config}


def test_production_needs_the_release_gates_as_well(case, monkeypatch):
    reg, conf, s = case
    approved(reg, conf, s)
    assert codes(reg, s, PROD) == ["dual_approval_missing"]                 # RB-2: the approval of one person is not enough
    monkeypatch.setattr("preventvital.assurance.dual_review.problem", lambda *a: None)
    assert codes(reg, s, PROD) == ["release_gate_not_passed"]
    asked = []
    monkeypatch.setattr("preventvital.assurance.gates.release_problem", lambda s, cfg, cap: asked.append(cap))
    assert reg.active(s, PROD, ON)[1] == "approved" and asked == [reg.capability]


@pytest.mark.parametrize("values, code", [
    ({"approver_user_id": None}, "approval_record_incomplete"),
    ({"approver_name": None}, "approval_record_incomplete"),
    ({"approval_date": None}, "approval_record_incomplete"),
    ({"approver_user_id": "submitter"}, "self_approval_refused"),
    ({"checksum": "0" * 64}, "checksum_mismatch"),
    ({"version": 7}, "metadata_mismatch"),
    ({"effective_date": date(2020, 1, 1)}, "metadata_mismatch"),
    ({"effective_date": date(2099, 1, 1)}, "configuration_not_yet_effective"),
    ({"synthetic": True}, None)])
def test_an_altered_approval_is_refused(case, values, code):
    reg, conf, s = case
    approved(reg, conf, s)
    in_database(reg, s, **values)
    assert codes(reg, s) == [code or ("metadata_mismatch" if reg.synthetic_review else "synthetic_configuration_refused")]


def test_altered_content_is_refused_even_with_a_new_checksum_for_other_columns(case):
    reg, conf, s = case
    rec = approved(reg, conf, s)
    changed = {**rec.config, reg.key: "test-another-key-altogether"}
    in_database(reg, s, config=changed)
    assert codes(reg, s) == ["checksum_mismatch"]
    in_database(reg, s, checksum=checksum(changed))
    assert codes(reg, s)[0] in ("metadata_mismatch", "invalid_configuration", "model_not_in_registry")


def test_expired_and_retired_configurations_do_not_run(case):
    reg, conf, s = case
    rec = approved(reg, conf, s)
    if hasattr(reg.model, "expiry_date"):
        changed = {**rec.config, "expiry_date": "2026-12-24"}
        in_database(reg, s, config=changed, checksum=checksum(changed), expiry_date=ON)
        assert codes(reg, s) == ["configuration_expired"]
        assert len(reg.active(s, DEV, ON - timedelta(days=1))[0]) == 1
    reg.retire(s, getattr(rec, reg.key), 1, actor_user_id="reviewer")
    s.flush()
    assert codes(reg, s) == []


def test_review_needs_another_named_person_and_a_draft(case):
    reg, conf, s = case
    rec = reg.create_draft(s, DEV, conf, actor_user_id="submitter")
    key = getattr(rec, reg.key)
    for user, name, decision, code in (("submitter", "Dr S", "approved", "self_review_forbidden"),
                                       ("reviewer", "  ", "approved", "approver_name_required"),
                                       ("reviewer", "Dr S", "maybe", "invalid_decision")):
        with pytest.raises(ClinicalConfigError) as exc:
            reg.review(s, DEV, key, 1, decision, approver_user_id=user, approver_name=name)
        assert exc.value.code == code and rec.status == "draft"
    reg.review(s, DEV, key, 1, "rejected", approver_user_id="reviewer", approver_name="Dr S")
    with pytest.raises(ClinicalConfigError) as exc:
        reg.review(s, DEV, key, 1, "approved", approver_user_id="reviewer", approver_name="Dr S")
    assert exc.value.code == "not_draft" and codes(reg, s) == []


def test_a_new_version_replaces_the_old_one_and_two_at_once_are_never_used(case):
    reg, conf, s = case
    approved(reg, conf, s)
    second = approved(reg, {**conf, "version": 2}, s)
    assert [r.version for r in reg.active(s, DEV, ON)[0]] == [2]
    in_database(reg, s, status="approved", retired_at=None)
    assert codes(reg, s) == ["multiple_approved_configurations" if reg.single_active else "multiple_approved_versions"]
    assert second.version == 2


def test_reviewed_content_cannot_be_changed_through_the_application(case):
    reg, conf, s = case
    rec = approved(reg, conf, s)
    s.commit()
    rec.config = {**rec.config, "limitations": ["changed"]}
    with pytest.raises(PermissionError):
        s.flush()
    s.rollback()


def test_production_never_uses_a_synthetic_configuration(case, monkeypatch):
    reg, conf, s = case
    monkeypatch.setattr("preventvital.assurance.gates.release_problem", lambda *a: None)    # even with every gate open
    rec = approved(reg, conf, s)
    row = {c.name: getattr(rec, c.name) for c in reg.model.__table__.columns}
    for status in ("approved", "demo_active"):
        if status not in str(next(c.sqltext for c in reg.model.__table__.constraints if getattr(c, "name", "") and
                                  "status" in str(c.name))):
            continue
        s.execute(reg.model.__table__.delete())
        s.execute(insert(reg.model.__table__), {**row, "synthetic": True, "status": status})
        s.expire_all()
        rows, _mode, refused = reg.active(s, PROD, ON)
        assert rows == [] and (refused == ["synthetic_configuration_refused_in_production"]
                               or (status == "demo_active" and not reg.demonstrations and refused == []))


def test_approval_rules_exist_once():
    """No engine reads the approval of a configuration by itself: they all call `Registry.active`."""
    engines = [ROOT / p / "service.py" for p in ("clinical", "score", "risk", "programs", "cardio")]
    engines += [ROOT / "cardio" / "assessment.py", ROOT / "interpretation" / "service.py", ROOT / "health" / "integration.py"]
    for path in engines:
        names = {n.attr for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.Attribute)}
        found = names & {"approved_problem", "demo_problem", "effective_date", "expiry_date"}
        # Listing the columns of a record for the administrator is not a decision about them.
        assert found <= ({"effective_date", "expiry_date"} if "def record_json" in path.read_text() or
                         path.parent.name == "cardio" else set()), path
        assert not names & {"approved_problem", "demo_problem"}, path


def test_old_and_impossible_decisions_do_not_count():
    from preventvital.core.approvals import time_problem
    now = datetime.now(timezone.utc)
    cfg = {"CLINICAL_APPROVAL_MAX_AGE_DAYS": 30}
    assert time_problem(now - timedelta(days=29), cfg) is None and time_problem(now - timedelta(days=31), cfg) == "expired"
    assert time_problem(None, cfg) == time_problem(now + timedelta(hours=1), cfg) == "invalid"
    assert time_problem(now, cfg, not_before=now + timedelta(hours=1)) == "invalid"
