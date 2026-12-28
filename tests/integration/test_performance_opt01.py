"""OPT-01: fixed files compressed and kept, the combined answers, the pages of the lists, and one reading per summary."""
from __future__ import annotations

import gzip
import re
from pathlib import Path

from tests.foundation.conftest import Api, app, make_app  # noqa: F401
from tests.labs.conftest import consented

ROOT = Path(__file__).resolve().parents[2]


def _asset() -> str:
    return "/static/" + next(p.relative_to(ROOT / "static").as_posix()
                             for p in sorted((ROOT / "static" / "app" / "assets").glob("index-*.js")))


def test_fixed_files_are_compressed_and_the_ones_named_after_their_content_are_kept(app):  # noqa: F811
    c = app.test_client()
    path = _asset()
    plain, packed = c.get(path), c.get(path, headers={"Accept-Encoding": "gzip"})
    assert "Content-Encoding" not in plain.headers and packed.headers["Content-Encoding"] == "gzip"
    assert gzip.decompress(packed.data) == plain.data and int(packed.headers["Content-Length"]) == len(packed.data)
    for r in (plain, packed):
        assert r.headers["Vary"] == "Accept-Encoding" and r.headers["Cache-Control"] == "public, max-age=31536000, immutable"
        assert r.headers["X-Content-Type-Options"] == "nosniff" and r.mimetype.endswith("javascript")
    assert plain.headers["ETag"] != packed.headers["ETag"]
    again = c.get(path, headers={"Accept-Encoding": "gzip", "If-None-Match": packed.headers["ETag"]})
    assert again.status_code == 304 and again.data == b""
    head = c.head(path, headers={"Accept-Encoding": "gzip"})
    assert head.data == b"" and head.headers["Content-Length"] == packed.headers["Content-Length"]
    part = c.get(path, headers={"Accept-Encoding": "gzip", "Range": "bytes=0-9"})
    assert part.status_code == 206 and part.data == plain.data[:10] and "Content-Encoding" not in part.headers
    assert "Content-Encoding" not in c.get(path, headers={"Accept-Encoding": "gzip;q=0"}).headers
    other = c.get("/static/favicon.svg")
    assert other.headers["Cache-Control"] == "no-cache" and other.headers["ETag"]


def test_nothing_outside_the_folder_is_served_and_pages_and_api_are_never_compressed(app):  # noqa: F811
    c = app.test_client()
    for path in ("/static/../app.py", "/static/%2e%2e/app.py", "/static/app/%2e%2e/%2e%2e/app.py", "/static//etc/passwd",
                 "/static/app/..%2f..%2fapp.py", "/static/app/assets/none-abcdefgh.js"):
        r = c.get(path, headers={"Accept-Encoding": "gzip"})
        assert r.status_code in (404, 308) and "Content-Encoding" not in r.headers, path
    for path in ("/overview", "/api/v1/auth/csrf", "/api/health"):
        assert "Content-Encoding" not in c.get(path, headers={"Accept-Encoding": "gzip"}).headers
    assert c.get("/overview").headers["Cache-Control"] == "no-store"
    assert c.get("/api/v1/auth/csrf").headers["Cache-Control"] == "no-store"


def test_the_combined_answers_refuse_and_answer_like_the_single_routes(app):  # noqa: F811
    api = Api(app)
    assert api.get("/api/v1/me/home").status_code == 401 and api.get("/api/v1/me/trends").status_code == 401
    api.register("combined@example.test")

    def same():
        home = api.get("/api/v1/me/home").get_json()
        for key, path in (("consents", "/me/consents"), ("reports", "/labs/reports"), ("goals", "/health/goals"),
                          ("vitals", "/health/vitals"), ("care", "/experience/care"), ("data_quality", "/data-quality/summary"),
                          ("enrollments", "/programs/enrollments"), ("vita", "/vita/status"),
                          ("score_readiness", "/vital-score/readiness"), ("risk_readiness", "/risks/readiness"),
                          ("program_readiness", "/programs/readiness")):
            one = api.get("/api/v1" + path)
            assert home[key] == {"status": one.status_code, "body": one.get_json()}, key
        trends = api.get("/api/v1/me/trends?tests=hba1c&days=365").get_json()
        for section, path in ((trends["list"], "/labs/trends"), (trends["labs"]["hba1c"], "/labs/trends/hba1c"),
                              (trends["vitals"]["heart_rate"], "/health/trends?kind=heart_rate&days=365")):
            one = api.get("/api/v1" + path)
            assert section == {"status": one.status_code, "body": one.get_json()}, path
        return home, trends

    home, trends = same()                                   # no consent: each part refuses as its route does
    assert home["reports"]["status"] == 403 and home["latest_report"] is None and trends["list"]["status"] == 403
    consented(api)
    home, trends = same()
    assert home["reports"]["status"] == 200 and trends["list"]["body"]["tests"] == []
    assert api.get("/api/v1/me/home?page=2").status_code == 400
    assert api.get("/api/v1/me/trends?days=0").status_code == 400


def test_the_lock_of_a_route_also_locks_its_part(app, monkeypatch):  # noqa: F811
    from preventvital.assurance import access

    api = Api(app)
    api.register("locked@example.test")
    consented(api)
    real = access.capability_problem
    monkeypatch.setattr(access, "capability_problem", lambda s, cfg, cap: "gates_open" if cap == access.READING else real(s, cfg, cap))
    single = api.get("/api/v1/labs/trends")
    both = api.get("/api/v1/me/trends").get_json()
    assert single.status_code == 403 and both["list"] == {"status": 403, "body": single.get_json()}


def test_one_summary_reads_the_results_a_fixed_number_of_times(app, monkeypatch):  # noqa: F811
    from preventvital.dataquality import service as dq
    from preventvital.interpretation import service

    calls = []
    real = dq.lab_views
    monkeypatch.setattr(dq, "lab_views", lambda *a, **k: calls.append(1) or real(*a, **k))
    monkeypatch.setattr(service, "education", lambda *a, **k: (_ for _ in ()).throw(AssertionError("not shown, not asked")))
    with app.test_request_context():
        from preventvital.core.db import get_session
        with service.one_read():
            for _ in range(5):
                service.trend(get_session(), "nobody", "hba1c")
    assert len(calls) == 1


def test_page_size_is_at_most_100_and_alone_gives_the_first_page(app):  # noqa: F811
    api = Api(app)
    api.register("pages@example.test")
    consented(api)
    r = api.get("/api/v1/labs/reports?page_size=10").get_json()
    assert (r["page"], r["per_page"], r["page_size"], r["total"]) == (1, 10, 10, 0)
    assert "total" not in api.get("/api/v1/labs/reports").get_json()
    assert api.get("/api/v1/labs/reports?page_size=101").status_code == 400
    assert re.search("page_size", api.get("/api/v1/labs/reports?page_size=x").get_json()["error"])
