"""
One answer where a page used to ask many times (OPT-01).

GET /api/v1/me/home      what Home shows
GET /api/v1/me/trends    the list of tests, one trend per test and the trends of readings (Trends, Heart Health)

There is no second rule here. Each `section` is what the single route of that name gives the same person at the same
moment: its release lock is asked (assurance/access.py), then its own view runs, with its sign-in, consent, ownership,
limit and audit entry. A section is {"status": <HTTP status>, "body": <the JSON of that route>}, so a missing consent or a
closed function looks exactly as it does there. These routes write nothing themselves.
"""
from __future__ import annotations

from collections.abc import Callable

from flask import current_app, jsonify, request

from ..api import bp
from ..assurance import access
from ..core.authz import login_required
from ..core.db import get_session
from ..core.errors import ApiError
from ..health.api import _days, trends_answer
from ..interpretation.service import one_read

PREFIX = access.PREFIX
MAX_TESTS, MAX_KINDS = 40, 10
HEART_KINDS = ("blood_pressure", "heart_rate")


def _section(name: str, view: Callable | None = None, **args) -> dict:
    app = current_app._get_current_object()  # type: ignore[attr-defined]
    endpoint = PREFIX + name
    response = access.check_request(app, endpoint)
    if response is None:
        try:
            response = app.make_response((view or app.view_functions[endpoint])(**args))
        except ApiError as exc:
            response = exc.to_response()
        finally:
            get_session().rollback()        # as at the end of a request: what a view did not commit is dropped
    return {"status": response.status_code, "body": response.get_json()}


def _asked(allowed: set[str]) -> None:
    """Only these arguments, so that none reaches a view inside, which would read it as its own."""
    if unknown := sorted(set(request.args) - allowed):
        raise ApiError(400, "unknown_fields", "Unknown fields in request.", fields=unknown)


def _names(key: str, most: int) -> list[str]:
    names = [n for n in (request.args.get(key) or "").split(",") if n]
    if len(names) > most or any(len(n) > 64 for n in names):
        raise ApiError(400, "invalid_field", f"'{key}' takes at most {most} names.", fields=[key])
    return list(dict.fromkeys(names))


def _newest_two(section: dict) -> dict:
    """Home shows the latest reading of each kind with the one before it."""
    if section["status"] == 200:
        kept: list[dict] = []
        seen: dict[str, int] = {}
        for v in sorted(section["body"]["observations"], key=lambda v: v["measured_at"], reverse=True):
            seen[v["kind"]] = seen.get(v["kind"], 0) + 1
            if seen[v["kind"]] <= 2:
                kept.append(v)
        section["body"]["observations"] = kept
    return section


@bp.get("/me/home")
@login_required
def me_home():
    _asked(set())
    out = {key: _section(name) for key, name in (
        ("consents", "my_consents"), ("reports", "list_reports"), ("goals", "goals_list"),
        ("enrollments", "programs_enrollments"), ("care", "care_list"), ("data_quality", "dq_summary"),
        ("vita", "vita_status"), ("score_readiness", "vital_score_readiness"), ("risk_readiness", "risks_readiness"),
        ("program_readiness", "programs_readiness"))}
    out["vitals"] = _newest_two(_section("vitals_list"))
    reports = out["reports"]["body"]["reports"] if out["reports"]["status"] == 200 else []
    confirmed = sorted((r for r in reports if r["status"] == "confirmed"),
                       key=lambda r: (r.get("sample_date") or "", r.get("confirmed_at") or ""), reverse=True)
    out["latest_report"] = None if not confirmed else {
        "report_id": confirmed[0]["id"], **_section("lab_report_summary", report_id=confirmed[0]["id"])}
    return jsonify(out)


@bp.get("/me/trends")
@login_required
def me_trends():
    """`tests`: further test ids beside those with confirmed results. `kinds`: readings (default: the two of Heart
    Health). `days`: as for /health/trends."""
    _asked({"tests", "kinds", "days"})
    wanted, kinds = _names("tests", MAX_TESTS), _names("kinds", MAX_KINDS) or list(HEART_KINDS)
    _days()                                 # a wrong value is refused here, as there
    with one_read():
        listing = _section("lab_trends")
        have = [t["test_id"] for t in listing["body"]["tests"]] if listing["status"] == 200 else []
        tests = list(dict.fromkeys(have + wanted))[:MAX_TESTS]
        labs = {t: _section("lab_trend", test_id=t) for t in tests}
    readings = {k: _section("vitals_trends", lambda k=k: trends_answer(k, _days)) for k in kinds}
    return jsonify({"list": listing, "labs": labs, "vitals": readings})
