"""UX-08 and UX-17: LE8 inputs without a score; staff overview without patient data."""
import inspect

from preventvital.experience import le8_readiness

from .conftest import E, staff


def test_le8_lists_inputs_and_never_scores(patient):
    r = patient.get(f"{E}/le8-readiness").get_json()
    assert r["status"] == "unapproved_methodology" and r["metric_count"] == 8
    diet = next(m for m in r["metrics"] if m["metric"] == "diet")
    assert diet["status"] == "not_collected" and "Indian diets" in diet["inputs"][0]["explanation"]
    assert not {"points", "composite", "category", "score"} & {k for m in r["metrics"] for k in m}
    src = inspect.getsource(le8_readiness)
    assert "import le8" not in src and "le8.score" not in src


def test_le8_needs_sign_in(api):
    assert api.get(f"{E}/le8-readiness").status_code == 401


def test_treatment_status_is_never_guessed(patient):
    r = patient.get(f"{E}/le8-readiness").get_json()
    items = {i["key"]: i["status"] for m in r["metrics"] for i in m["inputs"]}
    assert items["bp_treatment"] == items["lipid_treatment"] == "not_collected"


W = "/api/v1/admin/experience/workspace"


def test_workspace_is_role_gated(patient, api, new_api):
    assert new_api().get(W).status_code == 401
    assert patient.get(W).status_code == 403


def test_workspace_separates_evaluation_from_operations(app, new_api):
    c = staff(app, new_api, "clinician", "ws-clinician@example.org")
    r = c.get(W)
    assert r.status_code == 200, r.get_json()
    d = r.get_json()
    assert set(d["operational"]) & set(d["evaluation"]) <= {"note", "extraction"}
    assert "not clinical validation" in d["evaluation"]["note"]
    assert d["cardio_methods"]["approved"] == 0 and not any(m["approved"] for m in d["cardio_methods"]["methods"])
    assert d["illustrations"]["by_review_status"] == {"not_reviewed": d["illustrations"]["total"]}
    assert d["weaknesses"]["by_status"].get("closed", 0) == 0
