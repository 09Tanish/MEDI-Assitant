"""Audit package 2 (AUD-06-002 to 06-006, 06-009): adversarial tests of accounts and sign-in.

Every account is SYNTHETIC. Staff sign in through the real second-factor endpoints; nothing here switches a rule off.
"""
from __future__ import annotations

import base64
import re
import subprocess
import sys
import threading
import time
from datetime import timedelta

import pytest
from sqlalchemy import event, func, select, update

from preventvital.accounts import second_factor as sf
from preventvital.core.authz import hash_token
from preventvital.core.db import transaction, utcnow
from preventvital.core.ratelimit import SharedRateLimiter, network_key
from preventvital.models import (AuditEvent, AuthSession, PasswordResetToken, RateLimit, StaffRecoveryCode,
                                 StaffSecondFactor, User)
from tests.foundation.conftest import PASSWORD, Api, code_now, make_admin
from tests.security.test_access_sweep import PUBLIC, _fill, _routes

NEW = "Another-Long-Passphrase-2026"
AUTH = "/api/v1/auth"


def _ext(app):
    return app.extensions["preventvital"]


def _admin(app, email="admin@example.test"):
    make_admin(app, email)
    a = Api(app)
    assert a.login(email).status_code == 200
    return a


def _together(n, fn):
    """fn(i) in n threads that start at the same moment. Returns the results."""
    out, gate = [None] * n, threading.Barrier(n)

    def run(i):
        gate.wait()
        out[i] = fn(i)
    threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


# ================================================================= AUTH-01: limits
def test_the_block_survives_a_restart_and_is_shared(make_app):
    first = make_app()
    api = Api(first)
    api.register("held@example.test")
    codes = [Api(first).login("held@example.test", "Wrong-Password-123").status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    _ext(first).db.dispose()
    second = make_app()         # a new process on the same database: nothing in memory is left
    r = Api(second).login("held@example.test")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0, "the correct password is refused as well"


WORKER = """
import os, sys, time
from preventvital.core.db import Database
from preventvital.core.ratelimit import SharedRateLimiter
limiter = SharedRateLimiter(Database(sys.argv[1]), "one-secret-for-every-worker")
print("ready", flush=True); sys.stdin.readline()
print(sum(limiter.hit("login_account:a@example.test", 20, 900)[0] for _ in range(15)), flush=True)
os._exit(9)     # a crash: no clean-up of any kind
"""


def _workers(url, n):
    procs = [subprocess.Popen([sys.executable, "-c", WORKER, url], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
             for _ in range(n)]
    for p in procs:
        assert p.stdout.readline().strip() == "ready"
    for p in procs:
        p.stdin.write("go\n")
        p.stdin.flush()
    allowed = [int(p.stdout.readline()) for p in procs]
    assert [p.wait(30) for p in procs] == [9] * n
    return allowed


def test_processes_share_one_count_and_a_crash_keeps_it(app):
    url = _ext(app).cfg["DATABASE_URL"]
    assert sum(_workers(url, 3)) == 20, "45 simultaneous attempts in three processes: exactly the limit passes"
    assert sum(_workers(url, 1)) == 0, "a worker that starts after the crash still refuses"


def test_simultaneous_requests_cannot_pass_the_limit(app):
    results = _together(12, lambda i: Api(app).login("busy@example.test", "Wrong-Password-123").status_code)
    results += [Api(app).login("busy@example.test", "Wrong-Password-123").status_code for _ in range(3)]
    assert results.count(401) == 10 and results.count(429) == 5


def test_the_window_slides_and_ends(app):
    now = [1_000_000.0]
    lim = SharedRateLimiter(_ext(app).db, "s", clock=lambda: now[0])
    assert [lim.hit("k", 4, 100)[0] for _ in range(5)] == [True] * 4 + [False]
    now[0] += 110       # next window: 90 % of the earlier four still count
    ok, wait = lim.hit("k", 4, 100)
    assert ok is False and 0 < wait <= 100
    now[0] += wait
    assert lim.hit("k", 4, 100)[0], "Retry-After tells the truth"
    now[0] += 500
    assert [lim.hit("k", 4, 100)[0] for _ in range(5)] == [True] * 4 + [False], "an old window is forgotten"


def test_no_more_than_one_and_a_half_limits_in_any_window(app):
    now = [0.0]
    lim = SharedRateLimiter(_ext(app).db, "s", clock=lambda: now[0])
    passed = []
    for _ in range(400):
        now[0] += 1
        if lim.hit("k", 10, 60)[0]:
            passed.append(now[0])
    assert max(sum(t <= p < t + 60 for p in passed) for t in passed) <= 15


def test_many_different_keys_do_not_pile_up(app, db_session):
    now = [0.0]
    lim = SharedRateLimiter(_ext(app).db, "s", clock=lambda: now[0])
    for i in range(lim.SWEEP_EVERY - 1):
        lim.hit(f"login_account:flood{i}@example.test", 10, 60)
    assert db_session.scalar(select(func.count()).select_from(RateLimit)) == lim.SWEEP_EVERY - 1
    now[0] += 500
    lim.hit("login_account:one-more@example.test", 10, 60)
    assert db_session.scalar(select(func.count()).select_from(RateLimit)) == 1, "expired rows are removed on the way"
    assert not any("example" in k for k in db_session.scalars(select(RateLimit.key_hash))), "no address is stored"


def test_maintenance_removes_expired_limits(app, db_session):
    from preventvital.operations.maintenance import run
    lim = SharedRateLimiter(_ext(app).db, "s", clock=lambda: 0.0)
    lim.hit("old", 1, 1)
    with app.app_context():
        report = run()
    assert "rate_limits" in str(report)
    assert db_session.scalar(select(func.count()).select_from(RateLimit)) == 0


@pytest.mark.parametrize("path,body,limit", [
    ("/login", {"email": "a@example.test", "password": "Wrong-Password-123"}, 10),
    ("/password/reset-request", {"email": "a@example.test"}, None),
    ("/password/reset", {"token": "x", "new_password": NEW}, None),
    ("/register", {"email": "a@example.test"}, 3),
    ("/register/confirm", {"token": "x", "password": NEW}, None),
])
def test_every_sensitive_endpoint_is_limited(app, path, body, limit):
    codes = []
    for _ in range(60):
        codes.append(Api(app).post(AUTH + path, body).status_code)
        if codes[-1] == 429:
            break
    assert codes[-1] == 429 and (limit is None or len(codes) == limit + 1)


def test_a_hundred_failures_in_a_row_need_a_password_reset(make_app):
    app = make_app(RATE_LIMITS={"login_account": (10_000, 60), "login_ip": (10_000, 60), "login_account_total": (5, 10**6)})
    assert _ext(app).cfg["RATE_LIMITS"]["login_account"][0] == 10_000
    api = Api(app)
    api.register("long@example.test")
    for _ in range(4):
        Api(app).login("long@example.test", "Wrong-Password-123")
    assert Api(app).login("long@example.test").status_code == 200, "a success starts the count again"
    codes = [Api(app).login("long@example.test", "Wrong-Password-123").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    r = Api(app).login("long@example.test")
    assert r.status_code == 429 and "Forgot password" in r.get_json()["error"]
    unknown = [Api(app).login("nobody@example.test", "Wrong-Password-123") for _ in range(6)][-1]
    assert unknown.status_code == 429 and unknown.get_json()["error"] == r.get_json()["error"], "same for unknown addresses"
    a = Api(app)
    a.post(AUTH + "/password/reset-request", {"email": "long@example.test"})
    assert a.post(AUTH + "/password/reset", {"token": a.mailed_token("long@example.test"), "new_password": NEW}).status_code == 200
    assert Api(app).login("long@example.test", NEW).status_code == 200


def test_default_long_limit_follows_the_standard(app):
    limits = _ext(app).cfg["RATE_LIMITS"]
    assert limits["login_account_total"][0] <= 100 and limits["second_factor_total"][0] <= 100


def test_one_ipv6_customer_is_one_visitor():
    assert network_key("2001:db8:1:2::1") == network_key("2001:db8:1:2:ffff::9") != network_key("2001:db8:1:3::1")
    assert network_key("::ffff:192.0.2.7") == network_key("192.0.2.7") == "192.0.2.7"
    assert network_key(None) == network_key("junk") == "unknown"


def test_without_the_database_accounts_close_and_the_emergency_answer_stays(app, api):
    from sqlalchemy import create_engine
    api.refresh_csrf()
    db = _ext(app).db
    broken = create_engine("sqlite:////nonexistent-directory/x.db")
    db.session_factory.configure(bind=broken)
    _ext(app).limiter._db.engine = broken
    r = api.login("a@example.test")
    assert r.status_code == 503 and "112" in r.get_json()["error"], "never 'allowed because the count is unknown'"
    r = api.post("/api/chat", {"message": "I have crushing chest pain and cannot breathe"}, csrf=False)
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)


# ================================================================= AUTH-05: what an answer reveals
def _statements(app, call):
    seen = []

    def note(conn, cursor, statement, params, context, many):
        seen.append(re.sub(r"\s+", " ", statement))
    engine = _ext(app).db.engine
    event.listen(engine, "before_cursor_execute", note)
    try:
        resp = call()
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return resp, seen


@pytest.mark.parametrize("path,extra", [("/register", {}), ("/password/reset-request", {}),
                                        ("/login", {"password": "Wrong-Password-123"})])
def test_known_unknown_and_disabled_addresses_get_the_same_answer_for_the_same_work(app, api, new_api, db_session, path, extra):
    api.register("known@example.test")
    new_api().register("disabled@example.test")
    db_session.execute(update(User).where(User.email == "disabled@example.test").values(status="disabled"))
    db_session.commit()
    tasks = []
    _ext(app).tasks.submit = lambda fn, *args: tasks.append((fn.__name__, args))    # what the visitor waits for
    results = {}
    for who in ("known", "unknown", "disabled"):
        a = new_api()
        a.refresh_csrf()
        resp, seen = _statements(app, lambda a=a, who=who: a.post(AUTH + path, {"email": f"{who}@example.test", **extra}))
        results[who] = (resp.status_code, resp.get_json(), sorted(k for k, _ in resp.headers), seen)
    assert results["known"] == results["unknown"] == results["disabled"]
    if path != "/login":
        assert not any("users" in s for s in results["known"][3]), "the account is not looked up while the visitor waits"
        assert len(tasks) == 3 and {t[0] for t in tasks} == {tasks[0][0]}


def test_the_password_is_checked_for_unknown_addresses_too(app, api, new_api):
    api.register("known@example.test")
    pw, calls = _ext(app).passwords, []
    real = pw._hasher

    class Counting:
        def verify(self, stored, password):
            calls.append(stored[:30])       # algorithm and cost parameters
            return real.verify(stored, password)

        def __getattr__(self, name):
            return getattr(real, name)
    pw._hasher = Counting()
    new_api().login("known@example.test", "Wrong-Password-123")
    new_api().login("unknown@example.test", "Wrong-Password-123")
    assert len(calls) == 2 and calls[0] == calls[1]


def test_mail_goes_out_after_the_answer_and_a_slow_mail_server_is_not_felt(make_app):
    app = make_app(ACCOUNT_TASKS_INLINE=False)
    sent = _ext(app).mailer.outbox
    released = threading.Event()
    real = _ext(app).mailer.send

    def slow(to, subject, body):
        released.wait(20)
        real(to, subject, body)
    _ext(app).mailer.send = slow
    a = Api(app)
    r = a.post(AUTH + "/register", {"email": "slow@example.test"})
    assert r.status_code == 202 and sent == []
    released.set()
    assert _ext(app).tasks.wait(10) and [m["to"] for m in sent] == ["slow@example.test"]


def test_a_flood_of_mail_requests_is_bounded(make_app):
    from preventvital.accounts.tasks import AccountTasks
    app = make_app()
    tasks, block, done = AccountTasks(app, inline=False, size=5), threading.Event(), []
    for i in range(50):
        tasks.submit(lambda i=i: (block.wait(20), done.append(i)))
    assert tasks._queue.qsize() <= 5
    block.set()
    assert tasks.wait(10) and len(done) <= 6
    assert sum(t.name == "account-tasks" for t in threading.enumerate()) <= 3, "one thread per process, not per request"


def test_a_failing_mail_server_is_recorded_without_the_address(app, api, db_session, caplog):
    def refuse(to, subject, body):
        raise OSError(f"cannot deliver to {to}: {body}")
    _ext(app).mailer.send = refuse
    assert api.post(AUTH + "/register", {"email": "lost@example.test"}).status_code == 202
    ev = db_session.scalars(select(AuditEvent).where(AuditEvent.action == "account.mail")).one()
    assert ev.outcome == "failure" and ev.details == {"reason": "OSError"}
    assert "lost@example.test" not in caplog.text and "token=" not in caplog.text


# ================================================================= registration
def test_no_account_exists_until_the_link_is_used(app, api, db_session):
    api.post(AUTH + "/register", {"email": "later@example.test"})
    assert db_session.scalar(select(User).where(User.email == "later@example.test")) is None
    token = api.mailed_token("later@example.test")
    r = api.post(AUTH + "/register/confirm", {"token": token, "password": PASSWORD})
    assert r.status_code == 201 and r.get_json()["user"]["roles"] == ["patient"]
    again = Api(app).post(AUTH + "/register/confirm", {"token": token, "password": NEW})
    assert again.status_code == 400 and again.get_json()["code"] == "invalid_token", "single use"
    assert Api(app).login("later@example.test", NEW).status_code == 401


@pytest.mark.parametrize("spoil", [lambda t: t[:-2] + ("AA" if t[-2:] != "AA" else "BB"), lambda t: "x" + t[1:], lambda t: "", lambda t: "a.b.c"])
def test_changed_registration_links_are_refused(app, api, spoil):
    api.post(AUTH + "/register", {"email": "spoil@example.test"})
    r = api.post(AUTH + "/register/confirm", {"token": spoil(api.mailed_token("spoil@example.test")), "password": PASSWORD})
    assert r.status_code == 400


def test_registration_links_end_and_are_no_reset_tokens(make_app):
    app = make_app(REGISTRATION_TTL_SECONDS=-1)
    a = Api(app)
    a.post(AUTH + "/register", {"email": "late@example.test"})
    token = a.mailed_token("late@example.test")
    assert a.post(AUTH + "/register/confirm", {"token": token, "password": PASSWORD}).get_json()["code"] == "invalid_token"
    assert a.post(AUTH + "/password/reset", {"token": token[:200], "new_password": NEW}).get_json()["code"] == "invalid_token"


def test_one_link_used_many_times_at_once_gives_one_account(app, api, db_session):
    api.post(AUTH + "/register", {"email": "race@example.test"})
    token = api.mailed_token("race@example.test")
    codes = _together(6, lambda i: Api(app).post(AUTH + "/register/confirm", {"token": token, "password": PASSWORD}).status_code)
    assert codes.count(201) == 1 and codes.count(400) == 5
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


# ================================================================= AUTH-02: recovery
def _reset_token(a, email):
    assert a.post(AUTH + "/password/reset-request", {"email": email}).status_code == 202
    return a.mailed_token(email)


def test_one_reset_link_used_many_times_at_once_works_once(app, api):
    api.register("many@example.test")
    token = _reset_token(Api(app), "many@example.test")
    passwords = [f"Simultaneous-Password-{i}" for i in range(8)]
    codes = _together(8, lambda i: Api(app).post(AUTH + "/password/reset", {"token": token, "new_password": passwords[i]}).status_code)
    assert codes.count(200) == 1 and codes.count(400) == 7
    winner = passwords[codes.index(200)]
    assert Api(app).login("many@example.test", winner).status_code == 200


def test_reset_ends_every_session_and_is_told_to_the_owner(app, api, new_api):
    api.register("owner@example.test")
    other = new_api()
    other.login("owner@example.test")
    token = _reset_token(new_api(), "owner@example.test")
    third = new_api()
    r = third.post(AUTH + "/password/reset", {"token": token, "new_password": NEW})
    assert r.status_code == 200 and "Set-Cookie" not in str(r.headers.get("pv_auth"))
    assert not any(a.get(AUTH + "/me").get_json()["signed_in"] for a in (api, other, third)), "nobody is signed in by a reset"
    assert "was changed" in _ext(app).mailer.outbox[-1]["subject"]
    assert new_api().login("owner@example.test").status_code == 401
    assert new_api().login("owner@example.test", NEW).status_code == 200


def test_a_weak_password_does_not_use_the_link_up(app, api):
    api.register("weak@example.test")
    token = _reset_token(api, "weak@example.test")
    assert Api(app).post(AUTH + "/password/reset", {"token": token, "new_password": "short"}).get_json()["code"] == "weak_password"
    assert Api(app).post(AUTH + "/password/reset", {"token": token, "new_password": NEW}).status_code == 200


def test_only_the_newest_link_works_and_it_ends(app, api, db_session):
    api.register("newest@example.test")
    first, second = _reset_token(api, "newest@example.test"), _reset_token(api, "newest@example.test")
    assert Api(app).post(AUTH + "/password/reset", {"token": first, "new_password": NEW}).status_code == 400
    db_session.execute(update(PasswordResetToken).values(expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    assert Api(app).post(AUTH + "/password/reset", {"token": second, "new_password": NEW}).status_code == 400
    assert Api(app).login("newest@example.test").status_code == 200, "the password is unchanged"


def test_a_password_change_closes_open_reset_links_and_other_sessions(app, api, new_api):
    api.register("change@example.test")
    other = new_api()
    other.login("change@example.test")
    token = _reset_token(new_api(), "change@example.test")
    old_cookie = api.client.get_cookie("session").value
    r = api.post(AUTH + "/password/change", {"current_password": PASSWORD, "new_password": NEW})
    assert r.status_code == 200
    api.csrf = r.get_json()["csrf_token"]
    assert api.get(AUTH + "/me").get_json()["signed_in"] and not other.get(AUTH + "/me").get_json()["signed_in"]
    copied = app.test_client()
    copied.set_cookie("session", old_cookie)
    assert not copied.get(AUTH + "/me").get_json()["signed_in"], "a copied cookie from before the change is worthless"
    assert new_api().post(AUTH + "/password/reset", {"token": token, "new_password": PASSWORD + "x"}).status_code == 400


def test_mail_links_carry_the_token_only_after_the_hash_sign(app, api):
    """A fragment is never sent to a server, so it stays out of access logs, proxies and Referer headers."""
    api.register("frag@example.test")
    _reset_token(api, "frag@example.test")
    for m in _ext(app).mailer.outbox:
        for link in re.findall(r"https?://\S+", m["body"]):
            assert "token" not in link.split("#")[0]


# ================================================================= AUTH-03: second factor
@pytest.mark.parametrize("step,expected", [(59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"),
                                           (1234567890, "89005924"), (2000000000, "69279037"), (20000000000, "65353130")])
def test_codes_match_the_published_examples(monkeypatch, step, expected):
    """RFC 6238, appendix B (SHA-1, eight digits)."""
    monkeypatch.setattr(sf, "DIGITS", 8)
    assert sf.totp(base64.b32encode(b"12345678901234567890").decode(), step // 30) == expected


def _waiting(app, email, ready):
    """A browser in which a staff member has given the password only."""
    make_admin(app, email)
    if ready:
        assert Api(app).login(email).status_code == 200
    a = Api(app)
    r = a.login_password_only(email)
    assert r.status_code == 200 and r.get_json()["signed_in"] is False
    assert r.get_json()["second_factor"] == ("verify" if ready else "setup") and r.get_json()["user"] is None
    a.csrf = r.get_json()["csrf_token"]
    return a


@pytest.mark.parametrize("ready", [True, False])
def test_the_password_alone_opens_no_route_for_staff(app, ready):
    """The bypass test: every route of the application, called directly, with the session of a half-finished sign-in."""
    a = _waiting(app, "half@example.test", ready)
    own = {"GET /auth/second-factor", "POST /auth/second-factor/verify", "POST /auth/second-factor/setup",
           "POST /auth/second-factor/setup/confirm"}
    checked = 0
    for method, rule in _routes(app):
        name = f"{method} {rule.removeprefix('/api/v1')}"
        if name in PUBLIC | own:
            continue
        r = a._call(method, _fill(rule, "0" * 32), json=None if method == "GET" else {})
        assert r.status_code == 401, (name, r.status_code)
        checked += 1
    assert checked > 100
    assert a.get(AUTH + "/me").get_json() == {"signed_in": False, "user": None, "second_factor": "verify" if ready else "setup"}
    for name in own - {"GET /auth/second-factor"}:
        r = a.post("/api/v1" + name.split()[1], {"code": "000000", "setup_code": "AAAA-AAAA"})
        assert r.status_code in (400, 403) and not a.get(AUTH + "/me").get_json()["signed_in"]


def test_older_pages_and_public_routes_see_nobody_during_a_half_finished_sign_in(app):
    a = _waiting(app, "pages@example.test", True)
    for rule in app.url_map.iter_rules():
        if "GET" in rule.methods and not rule.arguments and not str(rule).startswith(("/api/", "/static")):
            body = a.get(str(rule)).get_data(as_text=True)
            assert "pages@example.test" not in body, str(rule)


def test_every_session_with_staff_rights_has_a_second_factor(app, db_session):
    """The rule from the acceptance text, checked on the stored sessions after normal use of the API."""
    admin = _admin(app)
    assert admin.get("/api/v1/admin/users").status_code == 200
    for auth in db_session.scalars(select(AuthSession).where(AuthSession.revoked_at.is_(None))):
        assert auth.second_factor_at is not None


def test_a_role_given_during_a_session_does_not_work_in_that_session(app, api):
    uid = api.register("promoted@example.test")["id"]
    admin = _admin(app)
    r = admin.put(f"/api/v1/admin/users/{uid}/roles/clinician")
    code = r.get_json()["setup_code"]
    assert r.status_code == 200 and re.fullmatch(r"([A-Z2-9]{4}-){5}[A-Z2-9]{4}", code)
    assert api.get("/api/v1/health/vitals").status_code == 401, "from this moment the account needs the second factor"
    assert api.get(AUTH + "/me").get_json()["second_factor"] == "setup"
    secret = api.post(AUTH + "/second-factor/setup", {"setup_code": code}).get_json()["secret"]
    done = api.post(AUTH + "/second-factor/setup/confirm", {"setup_code": code, "code": code_now(secret)})
    assert done.status_code == 200 and len(set(done.get_json()["recovery_codes"])) == 10
    assert api.get(AUTH + "/me").get_json()["user"]["roles"] == ["clinician", "patient"]
    assert admin.put(f"/api/v1/admin/users/{uid}/roles/clinician").get_json()["setup_code"] is None


def test_setup_needs_the_code_from_the_administrator(app, db_session):
    a = _waiting(app, "setup@example.test", False)
    uid = db_session.scalar(select(User.id).where(User.email == "setup@example.test"))
    for body in ({}, {"setup_code": ""}, {"setup_code": "AAAA-BBBB-CCCC-DDDD-EEEE-FFFF"}):
        assert a.post(AUTH + "/second-factor/setup", body).status_code == 400
    with app.app_context(), transaction():
        old = sf.issue_setup_code(uid, None)
        code = sf.issue_setup_code(uid, None)
    assert a.post(AUTH + "/second-factor/setup", {"setup_code": old}).get_json()["code"] == "invalid_setup_code"
    db_session.execute(update(StaffSecondFactor).values(setup_expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    assert a.post(AUTH + "/second-factor/setup", {"setup_code": code}).get_json()["code"] == "invalid_setup_code"
    assert not any(code in m["body"] or "setup code" in m["body"].lower() for m in _ext(app).mailer.outbox), "never by mail"


def test_a_setup_code_works_once(app, db_session):
    a = _waiting(app, "once@example.test", False)
    uid = db_session.scalar(select(User.id).where(User.email == "once@example.test"))
    with app.app_context(), transaction():
        code = sf.issue_setup_code(uid, None)
    secret = a.post(AUTH + "/second-factor/setup", {"setup_code": code.lower().replace("-", " ")}).get_json()["secret"]
    assert a.post(AUTH + "/second-factor/setup/confirm", {"setup_code": code, "code": "000000"}).get_json()["code"] == "invalid_code"
    assert a.post(AUTH + "/second-factor/setup/confirm", {"setup_code": code, "code": code_now(secret)}).status_code == 200
    b = Api(app)
    b.login_password_only("once@example.test")
    b.refresh_csrf()
    assert b.post(AUTH + "/second-factor/setup", {"setup_code": code}).status_code == 403, "an existing factor is never replaced"


def _secret(db_session, email):
    db_session.expire_all()
    return db_session.scalar(select(StaffSecondFactor).join(User, User.id == StaffSecondFactor.user_id).where(User.email == email))


def test_a_code_works_once_and_only_near_its_time(app, db_session):
    a = _waiting(app, "replay@example.test", True)
    row = _secret(db_session, "replay@example.test")
    row.last_step = 0
    db_session.commit()
    verify = AUTH + "/second-factor/verify"
    assert a.post(verify, {"code": code_now(row.secret, -3)}).status_code == 400
    assert a.post(verify, {"code": code_now(row.secret, 3)}).status_code == 400
    code = code_now(row.secret)
    before = a.client.get_cookie("session").value
    r = a.post(verify, {"code": code})
    assert r.status_code == 200 and r.get_json()["signed_in"]
    copied = app.test_client()
    copied.set_cookie("session", before)
    assert copied.get(AUTH + "/me").get_json() == {"signed_in": False, "user": None, "second_factor": None}, "new session token"
    b = Api(app)
    b.login_password_only("replay@example.test")
    b.refresh_csrf()
    assert b.post(verify, {"code": code}).status_code == 400, "a code seen by somebody else is worthless"


def test_the_same_code_at_the_same_moment_opens_one_session(app, db_session):
    make_admin(app, "twice@example.test")
    Api(app).login("twice@example.test")
    row = _secret(db_session, "twice@example.test")
    row.last_step = 0
    db_session.commit()
    browsers = []
    for _ in range(4):
        b = Api(app)
        b.login_password_only("twice@example.test")
        b.refresh_csrf()
        browsers.append(b)
    code = code_now(row.secret)
    codes = _together(4, lambda i: browsers[i].post(AUTH + "/second-factor/verify", {"code": code}).status_code)
    assert codes.count(200) == 1 and codes.count(400) == 3


def test_guessing_codes_is_blocked_across_restarts_and_the_owner_is_told(app, make_app, db_session):
    a = _waiting(app, "guess@example.test", True)
    codes = [a.post(AUTH + "/second-factor/verify", {"code": f"{i:06d}"}).status_code for i in range(6)]
    assert codes == [400] * 5 + [429]
    assert "Wrong sign-in codes" in _ext(app).mailer.outbox[-1]["subject"]
    b = Api(make_app())
    b.login_password_only("guess@example.test")
    b.refresh_csrf()
    row = _secret(db_session, "guess@example.test")
    r = b.post(AUTH + "/second-factor/verify", {"code": code_now(row.secret, 1)})
    assert r.status_code == 429, "after a restart even the right code is refused until the window ends"


def test_recovery_codes_work_once_and_are_stored_as_digests(app, db_session):
    admin = _admin(app, "recover@example.test")
    codes = admin.post(AUTH + "/second-factor/recovery-codes").get_json()["recovery_codes"]
    stored = db_session.scalars(select(StaffRecoveryCode.code_hash)).all()
    assert len(stored) == len(codes) == 10 and not set(codes) & set(stored)
    b = Api(app)
    b.login_password_only("recover@example.test")
    b.refresh_csrf()
    r = b.post(AUTH + "/second-factor/verify", {"recovery_code": codes[0].lower()})
    assert r.status_code == 200 and r.get_json()["recovery_codes_left"] == 9
    assert "recovery code was used" in _ext(app).mailer.outbox[-1]["subject"].lower()
    c = Api(app)
    c.login_password_only("recover@example.test")
    c.refresh_csrf()
    assert c.post(AUTH + "/second-factor/verify", {"recovery_code": codes[0]}).status_code == 400
    admin.post(AUTH + "/second-factor/recovery-codes")
    assert c.post(AUTH + "/second-factor/verify", {"recovery_code": codes[1]}).status_code == 400, "earlier set is closed"


def test_a_password_reset_does_not_get_around_the_second_factor(app):
    admin = _admin(app, "mailbox@example.test")
    thief = Api(app)        # somebody who reads the mailbox
    token = _reset_token(thief, "mailbox@example.test")
    r = thief.post(AUTH + "/password/reset", {"token": token, "new_password": NEW})
    assert r.get_json() == {"reset": True, "second_factor_needed": True}
    r = thief.login_password_only("mailbox@example.test", NEW)
    assert r.get_json()["second_factor"] == "verify" and thief.get("/api/v1/admin/users").status_code == 401
    assert admin.get("/api/v1/admin/users").status_code == 401, "the sessions of the owner ended with the reset"


def test_the_time_between_the_two_steps_is_short(app, db_session):
    a = _waiting(app, "slow@example.test", True)
    auth = db_session.scalars(select(AuthSession).where(AuthSession.second_factor_at.is_(None),
                                                         AuthSession.revoked_at.is_(None))).one()
    assert auth.expires_at - auth.created_at <= timedelta(minutes=10)
    auth.expires_at = utcnow() - timedelta(seconds=1)
    db_session.commit()
    r = a.post(AUTH + "/second-factor/verify", {"code": "123456"})
    assert r.status_code == 401


SENSITIVE = [("put", "/api/v1/admin/users/{u}/roles/clinician"), ("delete", "/api/v1/admin/users/{u}/roles/clinician"),
             ("post", "/api/v1/admin/users/{u}/second-factor/reset"), ("post", AUTH + "/second-factor/recovery-codes"),
             ("post", AUTH + "/second-factor/setup")]


@pytest.mark.parametrize("method,path", SENSITIVE)
def test_changing_who_may_do_what_needs_a_recent_code(app, api, db_session, method, path):
    uid = api.register("target@example.test")["id"]
    admin = _admin(app)
    db_session.execute(update(AuthSession).where(AuthSession.second_factor_at.is_not(None))
                       .values(second_factor_at=utcnow() - timedelta(minutes=16)))
    db_session.commit()
    r = admin._call(method.upper(), path.format(u=uid), json={})
    assert r.status_code == 403 and r.get_json()["code"] == "second_factor_required"
    assert admin.get("/api/v1/admin/users").status_code == 200, "reading goes on"
    row = _secret(db_session, "admin@example.test")
    row.last_step = 0
    db_session.commit()
    r = admin.post(AUTH + "/second-factor/verify", {"code": code_now(row.secret)})
    admin.csrf = r.get_json()["csrf_token"]
    assert admin._call(method.upper(), path.format(u=uid), json={}).status_code != 403


def test_an_administrator_restarts_a_lost_factor_but_never_the_own_one(app, new_api, db_session):
    admin = _admin(app)
    doctor = new_api()
    did = doctor.register("doctor@example.test")["id"]
    admin.put(f"/api/v1/admin/users/{did}/roles/clinician")
    doctor.second_factor()
    aid = db_session.scalar(select(User.id).where(User.email == "admin@example.test"))
    assert admin.post(f"/api/v1/admin/users/{aid}/second-factor/reset").get_json()["code"] == "self_lockout"
    assert doctor.post(f"/api/v1/admin/users/{aid}/second-factor/reset").status_code == 403
    r = admin.post(f"/api/v1/admin/users/{did}/second-factor/reset")
    assert r.status_code == 200 and r.get_json()["user"]["second_factor"] is False
    assert doctor.get("/api/v1/health/vitals").status_code == 401, "open sessions end"
    assert db_session.scalar(select(func.count()).select_from(StaffRecoveryCode).where(StaffRecoveryCode.user_id == did)) == 0
    again = new_api()
    assert again.login_password_only("doctor@example.test").get_json()["second_factor"] == "setup"
    again.refresh_csrf()
    code = r.get_json()["setup_code"]
    secret = again.post(AUTH + "/second-factor/setup", {"setup_code": code}).get_json()["secret"]
    assert again.post(AUTH + "/second-factor/setup/confirm", {"setup_code": code, "code": code_now(secret)}).status_code == 200


def test_a_patient_cannot_use_the_staff_endpoints(api):
    uid = api.register()["id"]
    assert api.post(AUTH + "/second-factor/verify", {"code": "123456"}).status_code == 403
    assert api.post(AUTH + "/second-factor/setup", {}).status_code == 403
    assert api.post(f"/api/v1/admin/users/{uid}/second-factor/reset").status_code == 403


def test_secrets_are_encrypted_and_in_no_log_or_audit_event(app, db_session, caplog):
    from sqlalchemy import text
    admin = _admin(app, "sealed@example.test")
    codes = admin.post(AUTH + "/second-factor/recovery-codes").get_json()["recovery_codes"]
    secret = _secret(db_session, "sealed@example.test").secret
    raw = str(db_session.execute(text("SELECT * FROM staff_second_factors")).mappings().all())
    events = str([(e.action, e.details) for e in db_session.scalars(select(AuditEvent))])
    for word in (secret, *codes, PASSWORD):
        assert word not in raw and word not in events and word not in caplog.text


def test_the_picture_for_the_phone_holds_the_same_key(app, db_session, monkeypatch):
    """A fixed key: OpenCV's own reader cannot read about 6 of 100 random codes; zxing failed on 1 of 2,103."""
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    monkeypatch.setattr(sf.secrets, "token_bytes", lambda n: bytes(range(n)))
    a = _waiting(app, "qr@example.test", False)
    uid = db_session.scalar(select(User.id).where(User.email == "qr@example.test"))
    with app.app_context(), transaction():
        code = sf.issue_setup_code(uid, None)
    out = a.post(AUTH + "/second-factor/setup", {"setup_code": code}).get_json()
    png = cv2.imdecode(np.frombuffer(base64.b64decode(out["qr_png"].split(",")[1]), np.uint8), cv2.IMREAD_GRAYSCALE)
    text = cv2.QRCodeDetector().detectAndDecode(png)[0]
    assert text == out["uri"] and out["secret"] in text


def test_key_rotation_and_erasure_include_the_second_factor(app):
    from preventvital.cli import rotation_targets
    assert rotation_targets()[StaffSecondFactor] == ("secret", "pending_secret")


def test_status_counts_staff_without_a_second_factor(app):
    make_admin(app, "missing@example.test")
    assert _admin(app).get("/api/v1/admin/security/status").get_json()["counts"]["staff_without_second_factor"] == 1


# ----------------------------------------------------------------- operator commands
def _cli(app, *args, **kw):
    return app.test_cli_runner().invoke(args=["preventvital", *args], **kw)


def test_the_first_administrator_gets_a_setup_code_at_the_command_line(app):
    out = _cli(app, "create-admin", "--email", "first@example.test", input=f"{PASSWORD}\n{PASSWORD}\n")
    code = re.search(r"([A-Z2-9]{4}-){5}[A-Z2-9]{4}", out.output).group(0)
    a = Api(app)
    assert a.login_password_only("first@example.test").get_json()["second_factor"] == "setup"
    a.refresh_csrf()
    secret = a.post(AUTH + "/second-factor/setup", {"setup_code": code}).get_json()["secret"]
    a.csrf = a.post(AUTH + "/second-factor/setup/confirm", {"setup_code": code, "code": code_now(secret)}).get_json()["csrf_token"]
    assert a.get("/api/v1/admin/users").status_code == 200
    out = _cli(app, "reset-second-factor", "--email", "first@example.test")
    assert out.exit_code == 0 and re.search(r"([A-Z2-9]{4}-){5}[A-Z2-9]{4}", out.output)
    assert a.get("/api/v1/admin/users").status_code == 401


def test_the_recovery_command_is_for_staff_only(app, api):
    api.register("patient@example.test")
    for email in ("patient@example.test", "nobody@example.test"):
        assert _cli(app, "reset-second-factor", "--email", email).exit_code != 0


def test_nobody_records_a_clinical_review_in_another_name_in_production(app, monkeypatch):
    monkeypatch.setitem(_ext(app).cfg, "ENV_NAME", "production")
    out = _cli(app, "knowledge", "review", "any-doc", "--version", "1", "--decision", "approved", "--reviewer-email", "a@example.test",
               "--reviewer-name", "Nobody")
    assert out.exit_code != 0 and "own signed-in account" in out.output


# ================================================================= AUTH-06: sessions
def test_signing_in_again_ends_the_earlier_session_of_this_browser(app, api):
    api.register("again@example.test")
    before = api.client.get_cookie("session").value
    api.login("again@example.test")
    copied = app.test_client()
    copied.set_cookie("session", before)
    assert not copied.get(AUTH + "/me").get_json()["signed_in"]


def test_signing_out_elsewhere(api, new_api):
    api.register("devices@example.test")
    others = [new_api() for _ in range(2)]
    [o.login("devices@example.test") for o in others]
    assert api.post(AUTH + "/sessions/revoke-others").get_json() == {"ended": 2}
    assert api.get(AUTH + "/me").get_json()["signed_in"]
    assert not any(o.get(AUTH + "/me").get_json()["signed_in"] for o in others)


def test_signing_out_ends_a_half_finished_sign_in(app, db_session):
    a = _waiting(app, "stop@example.test", True)
    before = a.client.get_cookie("session").value
    a.post(AUTH + "/logout")
    copied = app.test_client()
    copied.set_cookie("session", before)
    assert copied.get(AUTH + "/me").get_json()["second_factor"] is None


def test_session_tokens_are_random_and_never_in_an_answer(app, api):
    api.register("body@example.test")
    with api.client.session_transaction() as cookie:
        token = cookie["pv_auth"]
    assert len(token) >= 43 and token not in api.get(AUTH + "/me").get_data(as_text=True)
    assert hash_token(token) != token


def test_time_of_the_answers(app, api):
    """A coarse guard next to the statement test above: medians for known and unknown addresses stay close."""
    api.register("timed@example.test")
    _ext(app).tasks.submit = lambda fn, *args: None
    a = Api(app)
    a.refresh_csrf()

    def median(path, address, extra):
        out = []
        for i in range(15):
            _ext(app).limiter.reset()
            t = time.perf_counter()
            a.post(AUTH + path, {"email": address(i), **extra})
            out.append(time.perf_counter() - t)
        return sorted(out)[7]
    for path, extra in (("/register", {}), ("/password/reset-request", {}), ("/login", {"password": "Wrong-Password-123"})):
        known, unknown = median(path, lambda i: "timed@example.test", extra), median(path, lambda i: f"u{i}@example.test", extra)
        assert abs(known - unknown) < 0.02 + 0.5 * max(known, unknown), (path, known, unknown)
