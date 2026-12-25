"""Preventive programs through the API: catalogue, unavailable states, demo eligibility (all states), primary
selection, enrollment and transitions, activities and progress, governance, synthetic isolation, consent, ownership,
report deletion and evidence invalidation, erasure, encryption and key rotation, critical-first.
Synthetic data only."""

from __future__ import annotations

import re

import pytest
from sqlalchemy import select, text, update

from preventvital.programs.models import (
    PrioritizationPolicyRecord,
    ProgramActivityRecord,
    ProgramConfigRecord,
    ProgramEnrollment,
    ProgramEvaluation,
    ProgramEvaluationInput,
)
from tests.foundation.conftest import PASSWORD
from tests.programs.conftest import (
    ADMIN,
    DEMO_LABEL,
    DIABETES,
    ENROLL,
    HEART,
    NUTRITION,
    PROGRAMS,
    RECS,
    VITAMIN,
    WEIGHT,
    by_program,
    confirm_report,
    consented,
    demo_activate,
    program,
    real_like,
    real_policy,
    recent,
    set_production,
    staff,
    store,
    submit_and_approve,
    synthetic_policy,
)

CONFIRM_DELETE = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _rows(flask_app, model):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        return s.scalars(select(model)).all()


def _db(flask_app, stmt):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        s.execute(stmt)
        s.commit()


def _enroll(client, pid=DIABETES, **extra):
    return client.post(ENROLL, {"program_id": pid, "confirm": True, **extra})


@pytest.fixture()
def demo(app, patient):
    demo_activate(app)
    rid, ids = confirm_report(patient, sample_date=recent())
    return patient, rid, ids


# ------------------------------------------------------------------ unavailable and catalogue
def test_nothing_configured_means_unavailable_everywhere(app, patient):
    confirm_report(patient, sample_date=recent())
    cat = patient.get(PROGRAMS).get_json()
    assert cat["status"] == "configuration_unavailable" and cat["programs"] == []
    body = patient.get(RECS).get_json()
    assert body["status"] == "configuration_unavailable" and body["programs"] == [] and body["selection"] is None
    assert "says nothing" in body["message"]
    assert _rows(app, ProgramEvaluation) == []
    assert _enroll(patient).status_code == 404
    ready = patient.get(f"{PROGRAMS}/readiness").get_json()
    assert ready["status"] == "configuration_unavailable"
    assert ready["prioritization_policy"]["status"] == "no_approved_policy"


def test_catalogue_is_public_and_holds_no_personal_data(app, new_api):
    demo_activate(app)
    anon = new_api()
    body = anon.get(PROGRAMS).get_json()
    assert body["status"] == "available" and body["personalized"] is False
    assert body["demonstration_label"] == DEMO_LABEL
    progs = by_program(body)
    assert set(progs) == {DIABETES, HEART, WEIGHT, VITAMIN, NUTRITION}
    assert "eligibility" not in progs[DIABETES] and progs[DIABETES]["has_eligibility_criteria"] is True
    assert progs[NUTRITION]["has_eligibility_criteria"] is False
    assert {a["kind"] for a in progs[DIABETES]["activities"]} == {
        "general_health_education",
        "nutrition_awareness",
        "physical_activity_education",
        "health_monitoring_reminder",
        "follow_up_lab_test_reminder",
        "goal_check_in",
    }
    assert progs[DIABETES]["duration"]["weeks"] == 12 and progs[HEART]["duration"] is None
    kinds = {e["kind"] for e in progs[DIABETES]["required_evidence"]}
    assert kinds == {"lab_result", "risk_rule"}


def test_user_endpoints_need_login_and_consent(app, new_api):
    demo_activate(app)
    anon = new_api()
    for path in (RECS, ENROLL, f"{ENROLL}/x/progress", f"{PROGRAMS}/readiness"):
        assert anon.get(path).status_code == 401
    assert anon.post(ENROLL, {"program_id": DIABETES, "confirm": True}).status_code == 401
    user = new_api()
    user.register()
    r = user.get(RECS)
    assert r.status_code == 403 and r.get_json()["code"] == "consent_required"
    assert user.get(ENROLL).get_json()["code"] == "consent_required"


# ------------------------------------------------------------------ demonstration eligibility
def test_demo_states_selection_and_explanations(demo):
    patient, _rid, _ids = demo
    body = patient.get(RECS).get_json()
    assert body["status"] == "evaluated" and body["demonstration"] is True
    assert body["demonstration_label"] == DEMO_LABEL
    progs = by_program(body)
    states = {pid: p["eligibility"]["state"] for pid, p in progs.items()}
    assert states == {
        DIABETES: "eligible",
        HEART: "eligible",
        WEIGHT: "not_eligible",
        VITAMIN: "insufficient_information",
        NUTRITION: "configuration_unavailable",
    }
    # multiple eligible programs; the synthetic policy selects exactly one primary
    sel = body["selection"]
    assert sel["status"] == "primary_selected" and sel["primary"]["program_id"] == DIABETES
    assert sel["eligible_programs"] == [DIABETES, HEART] and sel["policy"]["policy_id"] == "synthetic-demo-priority"
    assert [p["program_id"] for p in body["programs"] if p["is_primary"]] == [DIABETES]
    d = progs[DIABETES]["eligibility"]
    assert d["personalized"] is True and d["matched_conditions"]
    assert any("synthetic-demo-glycaemic-pattern" in c for c in d["matched_conditions"])
    assert {o["label"] for o in d["supporting_observations"]} >= {"HbA1c (glycated haemoglobin)"}
    assert d["risk_evidence"][0]["risk_state"] == "rule_matched" and d["follow_up_guidance"]
    assert d["clinical_references"] and d["limitations"]
    assert "met" in progs[DIABETES]["why_shown"]
    v = progs[VITAMIN]["eligibility"]
    assert v["missing_information"][0]["reason"] == "missing" and "never treated as normal" in v["note"]
    assert progs[WEIGHT]["eligibility"]["follow_up_guidance"] == []
    assert "not an assessment of your health" in progs[WEIGHT]["eligibility"]["note"]
    n = progs[NUTRITION]["eligibility"]
    assert n["personalized"] is False and "no personal eligibility claim" in n["note"]
    assert progs[DIABETES]["review_status"]["status"] == "synthetic_demonstration"


def test_interest_is_separate_from_eligibility_and_not_stored(app, demo):
    patient, _, _ = demo
    plain = by_program(patient.get(RECS).get_json())
    body = patient.get(f"{RECS}?interests=vitamins,weight,sleep_hygiene").get_json()
    progs = by_program(body)
    assert progs[VITAMIN]["interest"]["matches_stated_interest"] is True
    assert progs[VITAMIN]["eligibility"]["state"] == "insufficient_information"  # interest never changes it
    assert progs[WEIGHT]["eligibility"] == plain[WEIGHT]["eligibility"]
    assert progs[DIABETES]["interest"]["matches_stated_interest"] is False
    assert len(_rows(app, ProgramEvaluation)) == 1  # same run reused
    assert "sleep_hygiene" not in str(_rows(app, ProgramEvaluation)[0].record)  # stated interests are not stored
    assert patient.get(f"{RECS}?interests=Bad Topic").status_code == 400


def test_no_policy_means_unranked_and_no_primary(app, patient):
    demo_activate(app, policy=None)
    confirm_report(patient, sample_date=recent())
    sel = patient.get(RECS).get_json()["selection"]
    assert sel["status"] == "no_approved_policy" and sel["primary"] is None and sel["ranked"] is False
    assert sel["eligible_programs"] == [DIABETES, HEART]


def test_risk_rules_unavailable_make_risk_based_program_insufficient(app, patient):
    demo_activate(app, risk=False)
    confirm_report(patient, sample_date=recent())
    progs = by_program(patient.get(RECS).get_json())
    d = progs[DIABETES]["eligibility"]
    assert d["state"] == "insufficient_information"
    assert any(m["reason"] == "risk_evaluation_unavailable" for m in d["missing_information"])
    assert progs[HEART]["eligibility"]["state"] == "eligible"  # optional risk evidence, LDL criterion met


def test_exclusion_blocks_eligibility_and_enrollment(app, patient):
    demo_activate(app)
    confirm_report(patient, sample_date=recent(), corrections={"glucose_fasting": {"value": "190"}})
    d = by_program(patient.get(RECS).get_json())[DIABETES]["eligibility"]
    assert d["state"] == "not_eligible" and d["state_reason"] == "exclusion_applies" and d["matched_exclusions"]
    r = _enroll(patient)
    assert r.status_code == 409 and r.get_json()["code"] == "excluded_by_program_criteria"


def test_no_lab_results_is_insufficient_never_not_eligible(app, patient):
    demo_activate(app)
    body = patient.get(RECS).get_json()
    for p in body["programs"]:
        assert p["eligibility"]["state"] in ("insufficient_information", "configuration_unavailable")
    assert body["selection"]["primary"] is None


def test_critical_notices_come_first(app, patient):
    from tests.interpretation.conftest import SYNTHETIC_CRITICAL
    from tests.interpretation.conftest import submit_and_approve as approve_clinical
    from tests.foundation.conftest import Api

    approve_clinical(app, lambda: Api(app), SYNTHETIC_CRITICAL)
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    body = patient.get(RECS).get_json()
    assert body["priority"] == "critical_notices_first" and body["critical_notices"]
    assert "112" in body["critical_notice_text"]
    # still first when no program is configured at all
    with app.extensions["preventvital"].db.session_factory() as s:
        s.execute(update(ProgramConfigRecord).values(status="retired"))
        s.commit()
    body = patient.get(RECS).get_json()
    assert body["status"] == "configuration_unavailable" and body["priority"] == "critical_notices_first"


def test_chatbot_emergency_still_first(api):
    r = api.client.post("/api/chat", json={"message": "I have crushing chest pain and can't breathe"})
    body = r.get_json()
    assert "112" in str(body)


# ------------------------------------------------------------------ synthetic isolation and governance
def test_synthetic_programs_refused_in_production(app, demo, monkeypatch):
    patient, _, _ = demo
    patient.get(RECS)
    assert _enroll(patient).status_code == 201
    set_production(app, monkeypatch)
    from tests.assurance.helpers import pass_all_gates
    pass_all_gates(app, "preventive_program_matching")      # SYNTHETIC: the outer lock is open, so the test meets the check inside
    assert patient.get(PROGRAMS).get_json()["status"] == "configuration_unavailable"
    body = patient.get(RECS).get_json()
    assert body["status"] == "configuration_unavailable"
    assert "synthetic_configuration_refused_in_production" in body["refused_configuration_codes"]
    assert patient.get(ENROLL).get_json()["enrollments"] == []  # demo participation hidden in production
    assert _enroll(patient, HEART).status_code == 404


def test_demo_activation_and_synthetic_drafts_refused_in_production(app, monkeypatch):
    from preventvital.programs import service
    from preventvital.programs.service import ProgramConfigError

    store(app, "program", program())
    set_production(app, monkeypatch)
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        with pytest.raises(ProgramConfigError) as exc:
            service.demo_activate(s, ext.cfg, "program", HEART, 1)
        assert exc.value.code == "demo_forbidden_in_production"
        with pytest.raises(ProgramConfigError) as exc:
            service.create_draft(s, ext.cfg, "policy", synthetic_policy(version=2), actor_user_id=None)
        assert exc.value.code == "synthetic_rejected"


def test_governance_roles_and_self_approval(app, new_api):
    admin = staff(app, new_api, "admin", "padmin@example.test")
    r = admin.post(f"{ADMIN}/configs", real_like())
    assert r.status_code == 201 and r.get_json()["configuration"]["status"] == "draft"
    r = admin.post(
        f"{ADMIN}/configs/test-governance-heart-program/versions/1/review",
        {"decision": "approved", "approver_name": "x", "attestation": True},
    )
    assert r.status_code == 403  # admins cannot approve
    patient = new_api()
    patient.register()
    assert patient.post(f"{ADMIN}/configs", real_like(version=2)).status_code == 403
    doc = staff(app, new_api, "clinician", "pdoc@example.test")
    r = doc.post(
        f"{ADMIN}/configs/test-governance-heart-program/versions/1/review",
        {"decision": "approved", "approver_name": "Dr Synthetic"},
    )
    assert r.status_code == 400 and r.get_json()["code"] == "attestation_required"
    # a clinician who submits cannot approve their own draft
    with app.extensions["preventvital"].db.session_factory() as s:
        from preventvital.programs import service

        service.create_draft(
            s,
            app.extensions["preventvital"].cfg,
            "program",
            real_like(version=3),
            actor_user_id=doc.get("/api/v1/auth/me").get_json()["user"]["id"],
        )
        s.commit()
    r = doc.post(
        f"{ADMIN}/configs/test-governance-heart-program/versions/3/review",
        {"decision": "approved", "approver_name": "Dr Synthetic", "attestation": True},
    )
    assert r.get_json()["code"] == "self_review_forbidden"
    assert admin.get(f"{ADMIN}/nonsense").status_code == 404


def test_synthetic_cannot_be_approved_and_approval_cannot_be_imported(app, new_api):
    admin = staff(app, new_api, "admin", "padmin2@example.test")
    assert admin.post(f"{ADMIN}/configs", program()).status_code == 201
    doc = staff(app, new_api, "clinician", "pdoc2@example.test")
    r = doc.post(
        f"{ADMIN}/configs/{HEART}/versions/1/review",
        {"decision": "approved", "approver_name": "Dr Synthetic", "attestation": True},
    )
    assert r.get_json()["code"] == "synthetic_cannot_be_approved"
    for field in ("approver_name", "status", "checksum", "approved_by"):
        r = admin.post(f"{ADMIN}/configs", real_like(**{field: "x", "version": 9}))
        assert r.status_code == 400 and r.get_json()["code"] == "invalid_configuration"
    r = admin.post(f"{ADMIN}/policies", real_policy(approver_name="x"))
    assert r.get_json()["code"] == "invalid_configuration"


def test_approved_program_and_policy_drive_real_mode(app, new_api, patient):
    """Approved (non-synthetic, test-only) configurations replace demo ones; demo risk rules cannot support them."""
    demo_activate(app)
    submit_and_approve(app, new_api, "program", real_like())
    submit_and_approve(app, new_api, "policy", real_policy(order=[{"category": "heart_health"}]))
    confirm_report(patient, sample_date=recent())
    body = patient.get(RECS).get_json()
    assert body["mode"] == "approved" and body["demonstration"] is False and body["demonstration_label"] is None
    progs = by_program(body)
    assert set(progs) == {"test-governance-heart-program"}
    p = progs["test-governance-heart-program"]
    assert p["eligibility"]["state"] == "eligible"  # LDL criterion; risk evidence optional
    assert p["eligibility"]["risk_evidence"][0]["usable"] is False  # demo risk results refused for real programs
    assert p["review_status"]["approved_by"] == "Synthetic Reviewer (test fixture)"
    assert body["selection"]["primary"]["program_id"] == "test-governance-heart-program"


def test_policy_mode_must_match_programs(app, new_api, patient):
    demo_activate(app, policy=None)
    submit_and_approve(app, new_api, "policy", real_policy())
    confirm_report(patient, sample_date=recent())
    body = patient.get(RECS).get_json()
    assert body["mode"] == "demonstration" and body["selection"]["status"] == "no_approved_policy"
    assert "policy_mode_mismatch" in body["refused_configuration_codes"]


@pytest.mark.parametrize(
    "tamper",
    [
        {"checksum": "0" * 64},
        {"approver_user_id": None},
        {"synthetic": True},
        {"expiry_date": "2020-01-01"},
        {"effective_date": "2999-01-01"},
        {"category": "heart_health_x"},
    ],
)
def test_tampered_or_incomplete_programs_refused(app, new_api, patient, tamper):
    import datetime

    submit_and_approve(app, new_api, "program", real_like())
    vals = {k: (datetime.date.fromisoformat(v) if k.endswith("_date") else v) for k, v in tamper.items()}
    with app.extensions["preventvital"].db.engine.begin() as conn:
        sets = ", ".join(f"{k} = :{k}" for k in vals)
        conn.execute(text(f"UPDATE program_configs SET {sets}"), vals)
    confirm_report(patient, sample_date=recent())
    body = patient.get(RECS).get_json()
    assert body["status"] == "configuration_unavailable" and body["refused_configuration_codes"]


def test_reviewed_configurations_are_immutable(app, new_api):
    submit_and_approve(app, new_api, "program", real_like())
    with app.extensions["preventvital"].db.session_factory() as s:
        rec = s.scalars(select(ProgramConfigRecord)).one()
        rec.config = {**rec.config, "name": "changed"}
        with pytest.raises(PermissionError):
            s.flush()


def test_new_version_retires_old_and_invalidates_runs(app, new_api, patient):
    submit_and_approve(app, new_api, "program", real_like())
    confirm_report(patient, sample_date=recent())
    first = patient.get(RECS).get_json()["evaluation_id"]
    submit_and_approve(app, new_api, "program", real_like(version=2))
    body = patient.get(RECS).get_json()
    assert body["evaluation_id"] != first and by_program(body)["test-governance-heart-program"]["version"] == 2
    statuses = {(r.program_id, r.version): r.status for r in _rows(app, ProgramConfigRecord)}
    assert statuses == {
        ("test-governance-heart-program", 1): "retired",
        ("test-governance-heart-program", 2): "approved",
    }
    assert {r.status for r in _rows(app, ProgramEvaluation)} == {"current", "superseded"}


# ------------------------------------------------------------------ enrollment
def test_enrollment_lifecycle_and_transitions(app, demo):
    patient, _, _ = demo
    patient.get(RECS)
    assert _rows(app, ProgramEnrollment) == []  # never automatic
    r = patient.post(ENROLL, {"program_id": DIABETES})
    assert r.status_code == 400 and r.get_json()["code"] == "confirmation_required"
    r = _enroll(patient, goals=["Learn what my results mean"])
    assert r.status_code == 201
    e = r.get_json()["enrollment"]
    assert e["status"] == "active" and e["basis"] == "eligible" and e["evidence_status"] == "recorded"
    assert e["eligibility"]["state"] == "eligible" and e["demonstration_label"] == DEMO_LABEL
    assert _enroll(patient).get_json()["code"] == "already_enrolled"
    eid = e["id"]
    path = f"{ENROLL}/{eid}"
    assert patient.patch(path, {"action": "resume"}).get_json()["code"] == "invalid_transition"
    assert patient.patch(path, {"action": "pause"}).get_json()["enrollment"]["status"] == "paused"
    r = patient.post(f"{path}/activities", {"activity_id": "learn_basics"})
    assert r.status_code == 409 and r.get_json()["code"] == "enrollment_not_active"
    assert patient.patch(path, {"action": "resume"}).get_json()["enrollment"]["status"] == "active"
    assert patient.patch(path, {"goals": ["New goal"]}).get_json()["enrollment"]["goals"] == ["New goal"]
    left = patient.patch(path, {"action": "leave"}).get_json()["enrollment"]
    assert left["status"] == "left" and left["left_at"]
    assert [t["action"] for t in left["transitions"]] == ["enroll", "pause", "resume", "leave"]
    assert patient.patch(path, {"action": "resume"}).get_json()["code"] == "invalid_transition"
    assert patient.patch(path, {"action": "dance"}).status_code == 400
    # re-joining after leaving is a new enrollment
    assert _enroll(patient).status_code == 201
    assert len(patient.get(ENROLL).get_json()["enrollments"]) == 2


def test_self_selected_enrollment_for_non_eligible_and_general_programs(demo):
    patient, _, _ = demo
    for pid in (WEIGHT, NUTRITION, VITAMIN):
        e = _enroll(patient, pid).get_json()["enrollment"]
        assert e["basis"] == "self_selected"
    assert _enroll(patient, "nope").status_code == 404


def test_storage_consent_only_enrollment_records_no_evidence(app, new_api):
    demo_activate(app)
    user = new_api()
    user.register()
    assert user.grant("health_data_storage").status_code in (200, 201)
    e = _enroll(user).get_json()["enrollment"]
    assert e["basis"] == "self_selected" and e["evidence_status"] == "none" and e["eligibility"] is None
    assert user.get(RECS).status_code == 403


def test_duplicate_open_enrollment_blocked_by_database(app, demo):
    patient, _, _ = demo
    _enroll(patient)
    row = _rows(app, ProgramEnrollment)[0]
    from sqlalchemy.exc import IntegrityError

    with app.extensions["preventvital"].db.session_factory() as s:
        s.add(
            ProgramEnrollment(
                user_id=row.user_id,
                program_key=row.program_key,
                open_slot="open",
                status="active",
                synthetic=True,
                basis="self_selected",
                evidence_status="none",
                record={},
            )
        )
        with pytest.raises(IntegrityError):
            s.commit()


# ------------------------------------------------------------------ activities and progress
def test_activities_and_progress(app, demo):
    patient, _, _ = demo
    eid = _enroll(patient, goals=["Walk more"]).get_json()["enrollment"]["id"]
    for act in ("learn_basics", "learn_basics", "lab_follow_up"):
        assert patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": act}).status_code == 201
    r = patient.post(
        f"{ENROLL}/{eid}/activities",
        {"activity_id": "goal_check_in", "goal_status": "in_progress", "note": "Going fine"},
    )
    assert r.status_code == 201
    bad = patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics", "goal_status": "achieved"})
    assert bad.status_code == 400
    assert patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "nope"}).status_code == 400
    p = patient.get(f"{ENROLL}/{eid}/progress").get_json()
    assert p["summary"] == {
        "activities_total": 6,
        "activities_completed": 3,
        "activity_completion_percent": 50,
        "total_completions": 4,
        "measures": "completed activities only",
    }
    acts = {a["activity_id"]: a for a in p["activities"]}
    assert acts["learn_basics"]["completions"] == 2 and acts["food_awareness"]["completions"] == 0
    assert acts["lab_follow_up"]["next_reminder_date"] and acts["lab_follow_up"]["interval_source"]
    assert acts["learn_basics"]["next_reminder_date"] is None
    assert p["goal_check_ins"][0]["goal_status"] == "in_progress" and p["goals"] == ["Walk more"]
    assert "does not measure or claim any change in your health" in p["note"]
    assert p["lab_history"] and "not attributed to the program" in p["lab_history_note"]
    assert {o["test_id"] for o in p["lab_history"]} == {"hba1c", "glucose_fasting"}
    for word in ("improv", "better health", "worse"):
        assert word not in str(p).lower()


def test_audit_holds_no_program_ids_goals_notes_or_values(app, demo):
    patient, _, _ = demo
    patient.get(RECS)
    eid = _enroll(patient, goals=["Secret goal text"]).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "goal_check_in", "note": "Private note text"})
    patient.patch(f"{ENROLL}/{eid}", {"action": "pause"})
    with app.extensions["preventvital"].db.session_factory() as s:
        rows = s.execute(
            text("SELECT action, target_id, details FROM audit_events WHERE action LIKE 'program.%'")
        ).all()
    assert {r[0] for r in rows} >= {
        "program.recommendations.view",
        "program.enroll",
        "program.activity.record",
        "program.enrollment.update",
    }
    dumped = str(rows).lower()
    for secret in (DIABETES, "diabetes", "secret goal", "private note", "goal_check_in", "6.1", "hba1c"):
        assert secret not in dumped


def test_delete_participation(app, demo):
    patient, _, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"})
    r = patient.delete(f"{ENROLL}/{eid}")
    assert r.status_code == 200 and r.get_json()["activity_records_deleted"] == 1
    assert _rows(app, ProgramEnrollment) == [] and _rows(app, ProgramActivityRecord) == []


def test_cross_user_access_denied(app, demo, new_api):
    patient, _, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    ev = patient.get(RECS).get_json()["evaluation_id"]
    other = new_api()
    other.register()
    consented(other)
    for r in (
        other.get(f"{ENROLL}/{eid}/progress"),
        other.patch(f"{ENROLL}/{eid}", {"action": "pause"}),
        other.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"}),
        other.delete(f"{ENROLL}/{eid}"),
        other.get(f"{PROGRAMS}/evaluations/{ev}/reproduce"),
    ):
        assert r.status_code == 404
    assert other.get(ENROLL).get_json()["enrollments"] == []
    assert _rows(app, ProgramEnrollment)[0].status == "active"
    with app.extensions["preventvital"].db.session_factory() as s:
        n = s.execute(text("SELECT count(*) FROM audit_events WHERE action = 'authz.cross_user_denied'")).scalar()
    assert n >= 5


# ------------------------------------------------------------------ storage, reproducibility, lifecycle
def test_runs_are_stored_reused_and_reproducible(app, demo):
    patient, _, _ = demo
    a = patient.get(RECS).get_json()
    b = patient.get(RECS).get_json()
    assert a["evaluation_id"] == b["evaluation_id"] and len(_rows(app, ProgramEvaluation)) == 1
    rep = patient.get(f"{PROGRAMS}/evaluations/{a['evaluation_id']}/reproduce").get_json()
    assert rep["identical"] is True and rep["checksums_verified"] is True
    links = _rows(app, ProgramEvaluationInput)
    assert links and all(link.evaluation_id == a["evaluation_id"] for link in links)
    # new confirmed results change the run
    confirm_report(patient, sample_date=recent(5), corrections={"ldl_cholesterol": {"value": "120"}})
    c = patient.get(RECS).get_json()
    assert c["evaluation_id"] != a["evaluation_id"]
    assert {r.status for r in _rows(app, ProgramEvaluation)} == {"current", "superseded"}


def test_health_data_is_encrypted_at_rest(app, demo):
    patient, _, _ = demo
    patient.get(RECS)
    eid = _enroll(patient, goals=["My private goal"]).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "goal_check_in", "note": "secret note"})
    with app.extensions["preventvital"].db.engine.connect() as conn:
        raw = " ".join(
            str(r)
            for t in ("program_evaluations", "program_enrollments", "program_activity_records")
            for r in conn.execute(text(f"SELECT * FROM {t}")).all()
        )
    # Stored timestamps ("...06:31:56.212897") can contain "6.1" by chance: remove them before the plaintext check.
    raw = re.sub(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(\.\d+)?|datetime\.datetime\([^)]*\)", "<time>", raw)
    for plain in ("My private goal", "secret note", DIABETES, "HbA1c", "6.1", 'eligible"', "blood sugar"):
        assert plain not in raw


def test_report_deletion_removes_runs_and_invalidates_evidence_but_keeps_progress(app, demo):
    patient, rid, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"})
    assert _rows(app, ProgramEvaluation)
    assert patient.delete(f"/api/v1/labs/reports/{rid}").status_code == 200
    assert _rows(app, ProgramEvaluation) == [] and _rows(app, ProgramEvaluationInput) == []
    e = patient.get(ENROLL).get_json()["enrollments"][0]
    assert e["evidence_status"] == "invalidated" and e["eligibility"] is None and e["evidence_note"]
    assert patient.get(f"{ENROLL}/{eid}/progress").get_json()["summary"]["total_completions"] == 1
    body = patient.get(RECS).get_json()
    assert by_program(body)[DIABETES]["eligibility"]["state"] == "insufficient_information"


def test_lab_consent_withdrawal_removes_runs_keeps_participation(app, demo):
    patient, _, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    r = patient.post("/api/v1/me/consents/lab_report_processing/withdraw", {})
    assert r.status_code == 200, r.get_json()
    assert _rows(app, ProgramEvaluation) == []
    rows = _rows(app, ProgramEnrollment)
    assert len(rows) == 1 and rows[0].evidence_status == "invalidated" and rows[0].record["eligibility"] is None
    assert patient.get(f"{ENROLL}/{eid}/progress").status_code == 200


def test_storage_consent_withdrawal_erases_participation(app, demo):
    patient, _, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"})
    assert patient.post("/api/v1/me/consents/health_data_storage/withdraw", {}).status_code == 200
    for model in (ProgramEvaluation, ProgramEnrollment, ProgramActivityRecord, ProgramEvaluationInput):
        assert _rows(app, model) == []


def test_account_erasure_removes_everything(app, demo):
    patient, _, _ = demo
    eid = _enroll(patient).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"})
    assert patient.post("/api/v1/me/deletion-requests", CONFIRM_DELETE).status_code == 202
    for model in (ProgramEvaluation, ProgramEnrollment, ProgramActivityRecord, ProgramEvaluationInput):
        assert _rows(app, model) == []
    assert _rows(app, ProgramConfigRecord) and _rows(app, PrioritizationPolicyRecord)  # governance trail kept


def test_key_rotation_reencrypts_program_data(app, demo):
    from preventvital.cli import rotate_lab_encryption

    patient, _, _ = demo
    eid = _enroll(patient, goals=["Rotate me"]).get_json()["enrollment"]["id"]
    patient.post(f"{ENROLL}/{eid}/activities", {"activity_id": "learn_basics"})

    def raw():
        with app.extensions["preventvital"].db.engine.connect() as conn:
            return {
                t: [r[0] for r in conn.execute(text(f"SELECT record FROM {t}"))]
                for t in ("program_evaluations", "program_enrollments", "program_activity_records")
            }

    before = raw()
    with app.app_context():
        counts = rotate_lab_encryption()
    after = raw()
    assert counts["rows"] >= 3
    for t in before:
        assert before[t] and before[t] != after[t]  # fresh ciphertext
    assert patient.get(f"{ENROLL}/{eid}/progress").get_json()["goals"] == ["Rotate me"]


def test_no_llm_and_no_values_in_logs(app, demo, caplog, monkeypatch):
    patient, _, _ = demo
    from preventvital.knowledge import llm

    def forbidden(*_a, **_k):
        raise AssertionError("an LLM was called")

    for name in dir(llm):
        cls = getattr(llm, name)
        if isinstance(cls, type) and hasattr(cls, "generate"):
            monkeypatch.setattr(cls, "generate", forbidden)
    caplog.set_level("DEBUG")
    patient.get(RECS)
    eid = _enroll(patient, goals=["Private goal text"]).get_json()["enrollment"]["id"]
    patient.get(f"{ENROLL}/{eid}/progress")
    for needle in ("6.1", "Private goal text", "HbA1c"):
        assert needle not in caplog.text
