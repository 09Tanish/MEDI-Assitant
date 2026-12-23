"""Audit package 2 on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL): shared limits and single use under real row locks."""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, func, select, text

from preventvital.models import RateLimit, StaffSecondFactor, User
from tests.foundation.conftest import PASSWORD, Api, code_now, make_admin
from tests.security.test_account_security import AUTH, _reset_token, _together, _workers

URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")


@pytest.fixture(scope="module")
def pg(tmp_path_factory):
    from app import create_app
    from preventvital import migrate
    name = f"pvacct_{uuid.uuid4().hex[:10]}"
    driver = URL.replace("postgresql://", "postgresql+psycopg://", 1)
    admin = create_engine(driver, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
    url = driver.rsplit("/", 1)[0] + "/" + name
    app = None
    try:
        migrate.upgrade(url)
        app = create_app(db_path=str(tmp_path_factory.mktemp("pg") / "x.db"), env="testing", overrides={"DATABASE_URL": url})
        yield app
    finally:
        if app is not None:
            app.extensions["preventvital"].db.dispose()
        with admin.connect() as c:
            c.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        admin.dispose()


@pytest.fixture(autouse=True)
def fresh_limits(request):
    if URL:
        request.getfixturevalue("pg").extensions["preventvital"].limiter.reset()


def test_three_processes_share_one_count_and_a_crash_keeps_it(pg):
    url = pg.extensions["preventvital"].cfg["DATABASE_URL"]
    assert sum(_workers(url, 3)) == 20
    assert sum(_workers(url, 1)) == 0


def test_simultaneous_first_attempts_create_one_counter(pg):
    lim = pg.extensions["preventvital"].limiter
    allowed = _together(12, lambda i: lim.hit("login_account:first@example.test", 5, 900)[0])
    assert sum(allowed) == 5
    with pg.extensions["preventvital"].db.session_factory() as s:
        assert s.scalar(select(func.count()).select_from(RateLimit)) == 1


def test_sweeps_and_attempts_at_the_same_time(pg):
    lim = pg.extensions["preventvital"].limiter
    real = lim._clock
    lim._clock = lambda: 0.0
    for i in range(40):
        lim.hit(f"old{i}", 5, 1)
    lim._clock = real
    results = _together(8, lambda i: lim.sweep() if i % 2 else lim.hit(f"old{i}", 5, 900)[0])
    assert all(r is True for r in results[::2])
    lim.sweep()
    with pg.extensions["preventvital"].db.session_factory() as s:
        assert s.scalar(select(func.count()).select_from(RateLimit)) == 4


def test_reset_link_registration_link_and_code_work_once_at_the_same_moment(pg):
    a = Api(pg)
    a.post(AUTH + "/register", {"email": "pg.race@example.test"})
    token = a.mailed_token("pg.race@example.test")
    codes = _together(6, lambda i: Api(pg).post(AUTH + "/register/confirm", {"token": token, "password": PASSWORD}).status_code)
    assert codes.count(201) == 1 and codes.count(400) == 5
    token = _reset_token(Api(pg), "pg.race@example.test")
    codes = _together(8, lambda i: Api(pg).post(AUTH + "/password/reset", {"token": token, "new_password": f"Simultaneous-Pass-{i}"}).status_code)
    assert codes.count(200) == 1 and codes.count(400) == 7

    make_admin(pg, "pg.admin@example.test")
    assert Api(pg).login("pg.admin@example.test").status_code == 200
    with pg.extensions["preventvital"].db.session_factory() as s:
        row = s.scalar(select(StaffSecondFactor).join(User, User.id == StaffSecondFactor.user_id).where(User.email == "pg.admin@example.test"))
        row.last_step, secret = 0, row.secret
        s.commit()
    browsers = [Api(pg) for _ in range(4)]
    for b in browsers:
        b.login_password_only("pg.admin@example.test")
        b.refresh_csrf()
    code = code_now(secret)
    codes = _together(4, lambda i: browsers[i].post(AUTH + "/second-factor/verify", {"code": code}).status_code)
    assert codes.count(200) == 1 and codes.count(400) == 3
