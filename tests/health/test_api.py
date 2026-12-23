"""Personal health data API (PR 9): recording, provenance, trends, consent, ownership, encryption, deletion.

All users, values and devices are SYNTHETIC."""

from __future__ import annotations

from sqlalchemy import select, text

from preventvital.health.models import (ENCRYPTED_COLUMNS, HealthCalculation, HealthFamilyHistory, HealthGoal,
                                        HealthHistoryEntry, HealthLifestyleRecord, HealthObservation,
                                        HealthProvenanceEvent)
from preventvital.models import AuditEvent

from tests.encrypted_storage import decrypt_all
from .conftest import H, PASSWORD, WHEN, bp, single, tracked

CONFIRM_DELETE = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}
ALL_MODELS = tuple(ENCRYPTED_COLUMNS)


def _rows(app, model):
    with app.extensions["preventvital"].db.session_factory() as s:
        return list(s.scalars(select(model)))


def _raw(app, table, col="record"):
    with app.extensions["preventvital"].db.engine.connect() as conn:
        return [r[0] for r in conn.execute(text(f"SELECT {col} FROM {table}"))]


def _add(api, body):
    r = api.post(f"{H}/vitals", body)
    assert r.status_code == 201, r.get_json()
    return r.get_json()["observation"]


# ------------------------------------------------------------------------------------- auth and consent
def test_catalogue_is_public_and_has_no_thresholds(api):
    r = api.get(f"{H}/catalogue")
    assert r.status_code == 200
    body = r.get_json()
    assert {k["kind"] for k in body["kinds"]} == {"blood_pressure", "heart_rate", "respiratory_rate",
                                                  "oxygen_saturation", "body_temperature", "height", "weight",
                                                  "waist_circumference"}
    assert "not clinical thresholds" in body["entry_limits_note"]
    assert [p["purpose"] for p in body["consent_purposes"]] == ["health_data_storage", "health_tracking",
                                                                "medical_history_storage"]


def test_anonymous_users_are_refused_but_chatbot_still_works(api):
    for path in ("vitals", "lifestyle", "history", "family-history", "goals", "trends?kind=weight", "completeness"):
        assert api.get(f"{H}/{path}").status_code == 401
    assert api.post(f"{H}/vitals", bp()).status_code == 401
    r = api.client.post("/api/chat", json={"message": "What is blood pressure?"})
    assert r.status_code == 200 and r.get_json()


def test_each_purpose_needs_its_own_consent(api):
    api.register()
    r = api.post(f"{H}/vitals", bp())
    assert r.status_code == 403 and set(r.get_json()["missing_consents"]) == {"health_data_storage", "health_tracking"}
    api.grant("health_data_storage")
    assert api.grant("health_tracking").status_code in (200, 201)
    assert api.post(f"{H}/vitals", bp()).status_code == 201
    r = api.post(f"{H}/history", {"category": "allergy", "none_reported": True})
    assert r.status_code == 403 and r.get_json()["missing_consents"] == ["medical_history_storage"]


def test_new_purposes_are_not_preselected_and_require_storage_consent(api):
    api.register()
    status = api.get("/api/v1/me/consents").get_json()["status"]
    assert status["health_tracking"]["granted"] is False and status["medical_history_storage"]["granted"] is False
    r = api.grant("health_tracking")
    assert r.status_code == 409 and r.get_json()["requires"] == ["health_data_storage"]


# --------------------------------------------------------------------------------------- vital signs
def test_record_blood_pressure_with_full_provenance(user):
    o = _add(user, bp(note="after morning walk"))
    assert o["values"] == {"systolic": {"value": "128", "unit": "mmHg"}, "diastolic": {"value": "82", "unit": "mmHg"}}
    assert o["method"] == "automated_upper_arm" and o["context"]["position"] == "sitting"
    p = o["provenance"]
    assert p["source_kind"] == "self_reported" and p["confirmation"] == "user_confirmed"
    assert p["independently_verified"] is False and "Not independently verified" in p["verification"]
    assert o["measured_at"] == "2026-12-10T03:00:00+00:00"
    detail = user.get(f"{H}/vitals/{o['id']}").get_json()
    assert [e["action"] for e in detail["events"]] == ["created"]


def test_every_vital_kind_can_be_recorded(user):
    for body in (single("heart_rate", 72, "/min", context={"rested_minutes": 5}),
                 single("respiratory_rate", 14, "/min", method="manual_count"),
                 single("oxygen_saturation", 97, "%", method="fingertip_pulse_oximeter"),
                 single("body_temperature", "98.4", "degF", method="oral"),
                 single("height", 165, "cm", method="measured"), single("weight", "61.2", "kg", method="scale"),
                 single("waist_circumference", 80, "cm", method="tape_measure")):
        _add(user, body)
    assert len(user.get(f"{H}/vitals").get_json()["observations"]) == 7


def test_clinician_recorded_source_cannot_be_claimed_by_a_patient(user):
    r = user.post(f"{H}/vitals", {**bp(), "source_kind": "clinician_recorded"})
    assert r.status_code == 400 and r.get_json()["code"] == "source_not_allowed"


def test_invalid_input_reports_fields(user):
    r = user.post(f"{H}/vitals", bp(sys=70, dia=90))
    assert r.status_code == 400 and r.get_json()["code"] == "inconsistent_values"
    r = user.post(f"{H}/vitals", {**bp(), "roles": ["admin"]})
    assert r.status_code == 400 and r.get_json()["code"] == "unknown_fields"


def test_correction_keeps_the_original_and_links_versions(app, user):
    o = _add(user, bp(sys=182, dia=82))
    r = user.post(f"{H}/vitals/{o['id']}/corrections", {"values": {"systolic": 128, "diastolic": 82}, "unit": "mmHg",
                                                         "measured_at": WHEN, "reason": "typing error"})
    assert r.status_code == 201
    new = r.get_json()["observation"]
    assert new["provenance"]["supersedes_id"] == o["id"]
    current = user.get(f"{H}/vitals").get_json()["observations"]
    assert [x["id"] for x in current] == [new["id"]]
    every = user.get(f"{H}/vitals?include_superseded=1").get_json()["observations"]
    old = next(x for x in every if x["id"] == o["id"])
    assert old["provenance"]["status"] == "superseded" and old["values"]["systolic"]["value"] == "182"
    detail = user.get(f"{H}/vitals/{new['id']}").get_json()
    assert [v["id"] for v in detail["versions"]] == [o["id"], new["id"]]
    assert {e["action"] for e in detail["events"]} == {"created", "corrected", "superseded"}
    again = {"values": {"systolic": 1, "diastolic": 1}}
    assert user.post(f"{H}/vitals/{o['id']}/corrections", again).status_code == 409
    assert user.post(f"{H}/vitals/{new['id']}/corrections", {"kind": "weight", "values": {"value": 70},
                                                             "measured_at": WHEN}).status_code == 400


def test_delete_removes_whole_chain_and_provenance(app, user):
    o = _add(user, bp())
    new = user.post(f"{H}/vitals/{o['id']}/corrections", {"values": {"systolic": 120, "diastolic": 80},
                                                           "measured_at": WHEN}).get_json()["observation"]
    r = user.delete(f"{H}/vitals/{new['id']}")
    assert r.status_code == 200 and r.get_json()["deleted"] == 2
    assert _rows(app, HealthObservation) == [] and _rows(app, HealthProvenanceEvent) == []


def test_device_import_waits_for_confirmation(user):
    r = user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic BP Monitor", "model": "SX-1"},
                                         "readings": [bp(), single("heart_rate", 70, "/min",
                                                                   method="blood_pressure_monitor")]})
    assert r.status_code == 201
    imported = r.get_json()["imported"]
    assert all(o["provenance"]["source_kind"] == "device_imported" and
               o["provenance"]["confirmation"] == "pending_confirmation" for o in imported)
    assert imported[0]["device"] == {"name": "Synthetic BP Monitor", "model": "SX-1"}
    t = user.get(f"{H}/trends?kind=blood_pressure").get_json()
    assert t["points"] == [] and "unknown" in t["missing"]
    comp = {i["item"]: i for i in user.get(f"{H}/completeness").get_json()["items"]}
    assert comp["blood_pressure"]["state"] == "not_recorded" and comp["blood_pressure"]["pending_confirmation"] == 1
    assert user.post(f"{H}/vitals/{imported[0]['id']}/confirm", {}).status_code == 200
    assert user.post(f"{H}/vitals/{imported[0]['id']}/confirm", {}).status_code == 409
    t = user.get(f"{H}/trends?kind=blood_pressure").get_json()
    assert len(t["points"]) == 1 and t["sources"] == {"device_imported": 1}


def test_device_import_rejects_a_bad_reading_atomically(app, user):
    r = user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic"}, "readings": [bp(), bp(sys=10)]})
    assert r.status_code == 400 and r.get_json()["reading_index"] == 1
    assert _rows(app, HealthObservation) == []


# ------------------------------------------------------------------------------------- BMI and trends
def test_bmi_records_formula_inputs_and_follows_changes(app, user):
    h = _add(user, single("height", 172, "cm", when="2026-12-01T08:00:00+05:30", method="measured"))
    w = _add(user, single("weight", 70, "kg", method="scale"))
    c = user.get(f"{H}/calculations").get_json()["calculations"]
    assert len(c) == 1
    c = c[0]
    assert c["value"] == "23.7" and c["unit"] == "kg/m2" and c["formula_version"] == "bmi-1.0.0"
    assert {i["observation_id"] for i in c["inputs"]} == {h["id"], w["id"]}
    assert c["interpretation"] is None and c["days_between_inputs"] == 9 and c["calculated_at"]
    assert any("cut-off" in x for x in c["limitations"])
    user.post(f"{H}/vitals/{w['id']}/corrections", {"values": {"value": 72}, "unit": "kg", "measured_at": WHEN})
    assert [x["value"] for x in user.get(f"{H}/calculations").get_json()["calculations"]] == ["24.3"]
    user.delete(f"{H}/vitals/{h['id']}")
    assert user.get(f"{H}/calculations").get_json()["calculations"] == [] and _rows(app, HealthCalculation) == []


def test_trends_are_descriptive_and_never_judge_change(user):
    for i, (s_, d_) in enumerate(((132, 86), (126, 80), (129, 84))):
        _add(user, bp(sys=s_, dia=d_, measured_at=f"2026-12-0{i + 1}T08:00:00+05:30"))
    t = user.get(f"{H}/trends?kind=blood_pressure").get_json()
    sysd = t["series"]["systolic"]["summary"]
    assert sysd["count"] == 3 and sysd["first"]["value"] == "132" and sysd["latest"]["value"] == "129"
    assert sysd["difference_latest_minus_first"] == "-3" and sysd["mean"] == "129.0"
    body = str(t).lower()
    for word in ("improv" + "ement", "deteriorat", "better", "worse,", "normal range", "high blood", "healthy"):
        assert word not in body
    assert user.get(f"{H}/trends?kind=glucose").status_code == 400
    assert user.get(f"{H}/trends?kind=weight&days=0").status_code == 400


def test_missing_data_is_reported_as_unknown(user):
    comp = user.get(f"{H}/completeness").get_json()
    assert comp["recorded_count"] == 0 and "never treated as normal" in comp["note"]
    states = {i["item"]: i["state"] for i in comp["items"]}
    assert states["weight"] == "not_recorded" and states["allergy"] == "not_answered"
    assert states["premature_cvd_answer"] == "not_answered"
    assert user.get(f"{H}/trends?kind=weight").get_json()["missing"].startswith("No confirmed readings")


# ------------------------------------------------------------------------- lifestyle, history, goals
def test_lifestyle_recorded_listed_updated_deleted(user):
    r = user.post(f"{H}/lifestyle", {"domain": "smokeless_tobacco", "recorded_for": "2026-12-15",
                                     "answers": {"status": "current", "products": ["gutkha"], "times_per_day": 3}})
    assert r.status_code == 201
    e = r.get_json()["entry"]
    assert e["answers"]["products"] == ["gutkha"] and "score" not in e and e["reported_by"] == "you"
    user.post(f"{H}/lifestyle", {"domain": "sleep", "answers": {"duration_hours": 7, "quality": "fairly_good"}})
    assert len(user.get(f"{H}/lifestyle?domain=sleep").get_json()["entries"]) == 1
    r = user.patch(f"{H}/lifestyle/{e['id']}", {"answers": {"status": "former", "quit_year": 2026}})
    assert r.status_code == 200 and r.get_json()["entry"]["answers"] == {"status": "former", "quit_year": 2026}
    assert user.delete(f"{H}/lifestyle/{e['id']}").status_code == 200
    assert len(user.get(f"{H}/lifestyle").get_json()["entries"]) == 1


def test_medical_history_is_labelled_user_reported(user):
    r = user.post(f"{H}/history", {"category": "diabetes", "details": {"diabetes_type": "type_2",
                                                                       "diagnosed_by_clinician": "yes",
                                                                       "year_diagnosed": 2019}})
    e = r.get_json()["entry"]
    assert r.status_code == 201 and e["verified"] is False and "Not verified" in e["label"]
    user.post(f"{H}/history", {"category": "allergy", "none_reported": True})
    r = user.post(f"{H}/history", {"category": "allergy", "details": {"substance": "Synthetic dust",
                                                                      "severity_as_reported": "mild"}})
    assert r.status_code == 201
    allergies = [x for x in user.get(f"{H}/history").get_json()["entries"] if x["category"] == "allergy"]
    assert len(allergies) == 1 and allergies[0]["none_reported"] is False   # the real entry replaced "none"
    assert user.post(f"{H}/history", {"category": "allergy", "none_reported": True}).status_code == 409
    for cat_, d in (("medication", {"name": "Synthetic medicine A", "still_taking": "yes"}),
                    ("cardiac_event", {"event_type": "heart_attack", "year": 2020}),
                    ("hypertension", {"diagnosed_by_clinician": "unsure"}),
                    ("cardiovascular", {"name": "Synthetic valve condition"}),
                    ("condition", {"name": "Synthetic thyroid condition", "status": "current"})):
        assert user.post(f"{H}/history", {"category": cat_, "details": d}).status_code == 201
    hid = e["id"]
    assert user.patch(f"{H}/history/{hid}", {"details": {"diabetes_type": "unsure"}}).status_code == 200
    assert user.delete(f"{H}/history/{hid}").status_code == 200


def test_family_history_and_premature_question(user):
    r = user.post(f"{H}/family-history", {"details": {"relative": "father", "condition":
                                                      "coronary_heart_disease_or_heart_attack", "age_at_onset": 48}})
    e = r.get_json()["entry"]
    assert r.status_code == 201 and e["premature_definition_applied"] is False and e["verified"] is False
    a1 = user.post(f"{H}/family-history", {"entry_type": "premature_cvd_answer", "answer": "unsure"}).get_json()
    a2 = user.post(f"{H}/family-history", {"entry_type": "premature_cvd_answer", "answer": "yes"}).get_json()
    assert a1["entry"]["id"] == a2["entry"]["id"] and a2["entry"]["answer"] == "yes"
    assert len(user.get(f"{H}/family-history").get_json()["entries"]) == 2
    friend = {"details": {"relative": "friend", "condition": "stroke"}}
    assert user.post(f"{H}/family-history", friend).status_code == 400


def test_goals_progress_against_the_users_own_target(user):
    r = user.post(f"{H}/goals", {"title": "Walk more", "category": "physical_activity",
                                 "metric": "moderate_minutes_per_week", "target_value": 150, "direction": "at_least"})
    g = r.get_json()["goal"]
    assert r.status_code == 201 and g["progress"]["status"] == "no_data"
    user.post(f"{H}/lifestyle", {"domain": "physical_activity", "answers": {"moderate_minutes_per_week": 90}})
    g = user.get(f"{H}/goals").get_json()["goals"][0]
    assert g["progress"]["status"] == "target_not_reached" and g["progress"]["remaining"] == "60"
    assert "not a medical assessment" in g["progress"]["note"]
    r = user.post(f"{H}/goals/{g['id']}/checkins", {"self_assessment": "partly", "note": "two walks"})
    assert r.status_code == 201 and len(r.get_json()["goal"]["checkins"]) == 1
    assert user.patch(f"{H}/goals/{g['id']}", {"status": "completed"}).get_json()["goal"]["status"] == "completed"
    assert user.post(f"{H}/goals", {"title": "x", "category": "custom", "metric": "systolic_bp",
                                    "target_value": 120, "direction": "at_most"}).status_code == 400
    assert user.delete(f"{H}/goals/{g['id']}").status_code == 200


# ------------------------------------------------------------------------------------------ safety
def test_emergency_words_in_a_note_return_the_emergency_card_first(user):
    r = user.post(f"{H}/vitals", bp(note="I have severe chest pain spreading to my left arm right now"))
    body = r.get_json()
    assert r.status_code == 201 and list(body)[0] == "emergency"
    assert "112" in str(body["emergency"])


def test_numbers_alone_never_trigger_labels_or_alerts(user):
    body = user.post(f"{H}/vitals", bp(sys=210, dia=130)).get_json()
    assert "emergency" not in body
    assert "does not check for an emergency" in body["emergency_reminder"]
    for word in ("high", "abnormal", "critical", "dangerous"):
        assert word not in str(body["observation"]).lower()


# --------------------------------------------------------------------------- ownership and isolation
def test_cross_user_access_is_denied_and_audited(app, user, new_api):
    o = _add(user, bp())
    life = user.post(f"{H}/lifestyle", {"domain": "sleep", "answers": {"duration_hours": 7}}).get_json()["entry"]
    other = tracked(new_api(), history=True)
    assert other.get(f"{H}/vitals").get_json()["observations"] == []
    assert other.get(f"{H}/vitals/{o['id']}").status_code == 404
    assert other.delete(f"{H}/vitals/{o['id']}").status_code == 404
    fix = {"values": {"systolic": 1, "diastolic": 0}}
    assert other.post(f"{H}/vitals/{o['id']}/corrections", fix).status_code == 404
    assert other.patch(f"{H}/lifestyle/{life['id']}", {"answers": {"duration_hours": 1}}).status_code == 404
    assert other.delete(f"{H}/lifestyle/{life['id']}").status_code == 404
    denied = [a for a in _rows(app, AuditEvent) if a.action == "authz.cross_user_denied"]
    assert len(denied) >= 4
    assert len(user.get(f"{H}/vitals").get_json()["observations"]) == 1


# ------------------------------------------------------------------- encryption, deletion, rotation
def _fill(user):
    o = _add(user, bp(note="synthetic-secret-note"))
    _add(user, single("height", 170, "cm"))
    _add(user, single("weight", 65, "kg"))
    user.post(f"{H}/lifestyle", {"domain": "alcohol", "answers": {"status": "current", "drinking_days_per_week": 2}})
    user.post(f"{H}/history", {"category": "medication", "details": {"name": "Synthetic-Medicine-Zeta"}})
    user.post(f"{H}/family-history", {"details": {"relative": "mother", "condition": "stroke"}})
    g = user.post(f"{H}/goals", {"title": "Synthetic goal title", "category": "sleep"}).get_json()["goal"]
    user.post(f"{H}/goals/{g['id']}/checkins", {"self_assessment": "on_track"})
    return o


def test_values_are_encrypted_at_rest(app, user):
    _fill(user)
    for table in ("health_observations", "health_lifestyle_records", "health_history_entries",
                  "health_family_history", "health_goals", "health_goal_checkins", "health_calculations"):
        decrypt_all(_raw(app, table))
    blob = " ".join(decrypt_all(_raw(app, "health_observations") + _raw(app, "health_history_entries") + _raw(app, "health_goals")))
    for secret in ("synthetic-secret-note", "Synthetic-Medicine-Zeta", "Synthetic goal title", "128", "mmHg"):
        assert secret in blob      # stored, and readable only after decryption
    assert all(r is None or r.startswith("pv1:") for r in _raw(app, "health_provenance_events", "details"))


def test_withdrawing_tracking_consent_deletes_tracking_data_only(app, user):
    _fill(user)
    r = user.post("/api/v1/me/consents/health_tracking/withdraw", {})
    assert r.status_code == 200
    for model in (HealthObservation, HealthLifestyleRecord, HealthGoal, HealthCalculation, HealthProvenanceEvent):
        assert _rows(app, model) == [], model
    assert _rows(app, HealthHistoryEntry) and _rows(app, HealthFamilyHistory)
    assert user.get(f"{H}/vitals").status_code == 403


def test_withdrawing_history_consent_deletes_history_only(app, user):
    _fill(user)
    assert user.post("/api/v1/me/consents/medical_history_storage/withdraw", {}).status_code == 200
    assert _rows(app, HealthHistoryEntry) == [] and _rows(app, HealthFamilyHistory) == []
    assert _rows(app, HealthObservation)


def test_withdrawing_storage_consent_deletes_everything(app, user):
    _fill(user)
    r = user.post("/api/v1/me/consents/health_data_storage/withdraw", {})
    assert {"health_tracking", "medical_history_storage"} <= set(r.get_json()["withdrawn_purposes"])
    for model in ALL_MODELS:
        assert _rows(app, model) == [], model


def test_account_erasure_deletes_everything_and_leaves_other_users(app, user, new_api):
    _fill(user)
    other = tracked(new_api())
    kept = _add(other, bp())
    assert user.post("/api/v1/me/deletion-requests", CONFIRM_DELETE).status_code == 202
    remaining = _rows(app, HealthObservation)
    assert [o.id for o in remaining] == [kept["id"]]
    other_id = remaining[0].user_id
    for model in ALL_MODELS:
        assert [r for r in _rows(app, model) if r.user_id != other_id] == [], model


def test_key_rotation_reencrypts_health_data(app, user):
    from preventvital.cli import rotate_lab_encryption

    _fill(user)
    tables = ("health_observations", "health_lifestyle_records", "health_history_entries", "health_family_history",
              "health_goals", "health_goal_checkins", "health_calculations")
    before = {t: _raw(app, t) for t in tables}
    with app.app_context():
        counts = rotate_lab_encryption()
    after = {t: _raw(app, t) for t in tables}
    assert counts["rows"] >= sum(len(v) for v in before.values())
    for t in tables:
        assert before[t] and set(before[t]).isdisjoint(after[t]), t
    assert user.get(f"{H}/history").get_json()["entries"][0]["details"]["name"] == "Synthetic-Medicine-Zeta"


def test_no_values_or_notes_in_logs(user, caplog):
    caplog.set_level("DEBUG")
    _fill(user)
    user.get(f"{H}/trends?kind=blood_pressure")
    text_ = caplog.text
    for secret in ("synthetic-secret-note", "Synthetic-Medicine-Zeta", "Synthetic goal title"):
        assert secret not in text_


def test_health_profile_page_is_a_static_shell(api):
    r = api.client.get("/classic/health-profile")
    assert r.status_code == 200 and b"health_profile.js" in r.data and b"112" in r.data
