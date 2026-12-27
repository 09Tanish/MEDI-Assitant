"""SEP-3: PreventVital and MediBot each start on their own, and still together (docs/architecture/
PREVENTVITAL_MEDIBOT_SEPARATION.md, section 19). Synthetic accounts and messages only."""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from preventvital.config import ConfigError
from tests.production import ENV, set_env

ROOT = Path(__file__).resolve().parents[2]
OLD, NEW = Fernet.generate_key().decode(), Fernet.generate_key().decode()
CHEST = "I have crushing chest pain and cannot breathe"
BOT_PATHS = ("/api/conversations", "/api/symptoms", "/api/profile", "/api/content/faq")
SIGNING = "synthetic-signing-key-of-medibot-alone-1111111"


def make(name, folder, **kw):
    module = __import__(name)
    return module.create_app(db_path=str(folder / "one.db"), env="testing", **kw)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("two")


@pytest.fixture(scope="module")
def pv(folder):
    return make("preventvital_app", folder, overrides={"KNOWLEDGE_DIR": str(folder / "k")})


@pytest.fixture(scope="module")
def bot(folder):
    return make("medibot_app", folder)


@pytest.fixture(scope="module")
def both(folder):
    return make("app", folder, overrides={"KNOWLEDGE_DIR": str(folder / "k")})


def rules(app):
    return {r.rule for r in app.url_map.iter_rules()}


# ------------------------------------------------------------------------------------------------- addresses and pages
def test_neither_serves_the_addresses_of_the_other_and_together_nothing_is_lost(pv, bot, both):
    common = {"/api/health", "/api/ready", "/static/<path:filename>", "/"}
    assert rules(pv) & rules(bot) == common
    assert rules(pv) | rules(bot) == rules(both)
    assert not [r for r in rules(bot) if r.startswith("/api/v1")]
    assert "medibot" not in pv.extensions and "medibot_store" not in pv.extensions
    for path in BOT_PATHS:
        assert pv.test_client().get(path).status_code == 404 and bot.test_client().get(path).status_code == 200
    for path in ("/overview", "/labs", "/vita", "/api/v1/auth/csrf", "/api/v1/knowledge/health"):
        assert bot.test_client().get(path).status_code == 404 and pv.test_client().get(path).status_code == 200


def test_each_has_a_start_page_and_a_page_for_unknown_addresses_with_the_help(pv, bot):
    r = pv.test_client().get("/")
    assert r.status_code == 302 and r.headers["Location"] == "/overview"
    page = bot.test_client().get("/").get_data(as_text=True)
    assert "MediBot" in page and not re.search(r"preventvital|\bvita\b", page, re.I)
    for app, own, other in ((pv, "PreventVital", "MediBot"), (bot, "MediBot", "PreventVital")):
        r = app.test_client().get("/no-such-page")
        text = r.get_data(as_text=True)
        assert r.status_code == 404 and own in text and other not in text
        assert 'href="tel:112"' in text and 'href="tel:14416"' in text


def test_neither_serves_the_files_of_the_other(pv, bot, both):
    mine = {"js/chat.js": bot, "css/style.css": bot, "app/.vite/manifest.json": pv}
    for name, app in mine.items():
        other = pv if app is bot else bot
        assert app.test_client().get("/static/" + name).status_code == 200, name
        assert other.test_client().get("/static/" + name).status_code == 404, name
        assert both.test_client().get("/static/" + name).status_code == 200, name
    for way in ("css/../js/chat.js", "app/../js/chat.js", "app/%2e%2e/js/chat.js"):
        assert pv.test_client().get("/static/" + way).status_code == 404, way


# -------------------------------------------------------------------------------------------------------------- safety
@pytest.mark.parametrize("message,status", [(CHEST, "emergency"), ("I want to end my life", "emergency"),
                                            ("how many mg of paracetamol should I take", None), ("what is asthma", None)])
def test_medibot_alone_answers_as_it_does_together(bot, both, message, status):
    a, b = (x.test_client().post("/api/chat", json={"message": message}).get_json()["response"] for x in (bot, both))
    assert a == b
    if status:
        assert "112" in str(a)


def test_both_starts_use_the_same_decision_and_none_starts_without_it(pv, bot, monkeypatch):
    from preventvital import server
    from preventvital.knowledge.safety import precheck
    for app in (pv, bot):
        part = app.extensions["medical_safety"]
        assert part.decision is precheck and part.decide(CHEST).status == "emergency"
        monkeypatch.setattr(part, "decision", None)
        with pytest.raises(ConfigError, match="safety decision is not connected"):
            server.refuse_without_safety(app)


def test_medibot_answers_an_emergency_without_a_database(tmp_path, monkeypatch):
    app = make("medibot_app", tmp_path)
    app.extensions["preventvital"].db.engine.dispose()
    from sqlalchemy.exc import OperationalError

    def gone(*a, **k):
        raise OperationalError("select 1", {}, Exception("gone"))
    monkeypatch.setattr(app.extensions["preventvital"].db.engine.pool, "connect", gone)
    r = app.test_client().post("/api/chat", json={"message": CHEST})
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)


# --------------------------------------------------------------------------------------------- cookies and sign-in
def test_every_start_signs_its_own_cookie(pv, bot, both):
    assert [a.config["SESSION_COOKIE_NAME"] for a in (pv, bot, both)] == ["preventvital_session", "medibot_session", "session"]


def test_medibot_never_reads_a_sign_in(pv, bot):
    """A browser sends the cookies of 127.0.0.1 to every port. The chat neither uses, changes nor returns a sign-in."""
    client = pv.test_client()
    token = client.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    signed = client.get_cookie("preventvital_session").value
    visitor = bot.test_client()
    visitor.set_cookie("preventvital_session", signed)
    visitor.set_cookie("session", signed)                         # the cookie of the joint server from before
    r = visitor.post("/api/chat", json={"message": "hello"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 200 and visitor.get_cookie("preventvital_session").value == signed
    names = {h.split("=")[0] for h in r.headers.getlist("Set-Cookie")}
    assert names == {"medibot_session", "medibot_device"}
    # and the other way round: what MediBot signed is no session of PreventVital
    client.set_cookie("medibot_session", visitor.get_cookie("medibot_session").value)
    assert client.get("/api/v1/auth/me").get_json()["signed_in"] is False


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _environment(folder, **more):
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "VIRTUAL_ENV") if k in os.environ}
    return {**keep, "PYTHONPATH": str(ROOT), "PREVENTVITAL_DATA_KEYS": OLD, "PREVENTVITAL_SECRET_KEY": ENV["MEDIBOT_SECRET_KEY"],
            "MEDIBOT_SECRET_KEY": SIGNING, "PREVENTVITAL_DATABASE_URL": f"sqlite:///{folder}/run.db",
            "PREVENTVITAL_KNOWLEDGE_DIR": str(folder / "k"), "PREVENTVITAL_LAB_STORAGE_DIR": str(folder / "labs"), **more}


def test_both_run_at_the_same_time_and_leave_each_others_cookies_alone(tmp_path):
    """R7: the real start commands, two ports, one browser."""
    ports, running = {"preventvital": _free_port(), "medibot": _free_port()}, []
    env = _environment(tmp_path, PREVENTVITAL_PORT=str(ports["preventvital"]), MEDIBOT_PORT=str(ports["medibot"]))
    jar = CookieJar()
    browser = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar))

    def get(name, path):
        with browser.open(f"http://127.0.0.1:{ports[name]}{path}", timeout=20) as r:
            return r.read().decode(), r.geturl()
    try:
        for name in ports:
            log = (tmp_path / f"{name}.log").open("w")
            running.append(subprocess.Popen([sys.executable, str(ROOT / f"run_{name}.py")], env=env, cwd=tmp_path, stdout=log, stderr=log))
        end = time.time() + 90
        for name in ports:
            while True:
                try:
                    get(name, "/api/health")
                    break
                except OSError:
                    assert time.time() < end and all(p.poll() is None for p in running), (tmp_path / f"{name}.log").read_text()[-1500:]
                    time.sleep(.3)
        get("preventvital", "/api/v1/auth/csrf")
        get("medibot", "/api/conversations")
        cookies = {c.name: c.value for c in jar}
        assert set(cookies) == {"preventvital_session", "medibot_session", "medibot_device"}
        for name, path in (("medibot", "/api/conversations"), ("preventvital", "/api/v1/auth/csrf"), ("medibot", "/")):
            get(name, path)
        assert {c.name: c.value for c in jar} == cookies, "neither replaced the session of the other"
        assert get("preventvital", "/")[1].endswith("/overview") and "MediBot" in get("medibot", "/")[0]
    finally:
        for p in running:
            p.terminate()
        for p in running:
            p.wait(20)


RACE = """
import sys, time
from pathlib import Path
from preventvital.core.crypto import development_key
from preventvital.migrate import upgrade
base = Path(sys.argv[1])
(base / ("ready" + sys.argv[2])).touch()
while not (base / "go").exists():
    time.sleep(.001)
print(development_key(base))
upgrade(f"sqlite:///{base}/new.db")
"""


def test_two_first_starts_at_the_same_moment_make_one_key_and_one_database(tmp_path):
    """Before, each built the tables of a new SQLite file at once and one of them stopped (seen online)."""
    running = [subprocess.Popen([sys.executable, "-c", RACE, str(tmp_path), str(i)], cwd=ROOT, text=True, env=_environment(tmp_path),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(3)]
    end = time.time() + 60
    while len(list(tmp_path.glob("ready*"))) < 3 and time.time() < end:
        time.sleep(.01)
    (tmp_path / "go").touch()
    done = [(*p.communicate(timeout=90), p.returncode) for p in running]
    assert [code for *_, code in done] == [0, 0, 0], [err[-600:] for _, err, _ in done]
    assert len({out.strip() for out, *_ in done}) == 1, "one key"


def test_the_hourly_work_runs_once_also_with_a_file_database(tmp_path):
    from sqlalchemy import create_engine
    from preventvital.core.db import only_one
    engine = create_engine(f"sqlite:///{tmp_path}/x.db")
    with only_one(engine, "maintenance") as first, only_one(engine, "maintenance") as second:
        assert (first, second) == (True, False)
    with only_one(engine, "maintenance") as again:
        assert again
    engine.dispose()


# ------------------------------------------------------------------------------------------------------------- the keys
CODE = """
import sys, json, {module} as m
app = m.create_app(env="testing")
c = app.test_client()
c.set_cookie("medibot_device", "a" * 32)
c.post("/api/settings", json={{"persist": True}})
{body}
"""
SAVE = """r = c.post("/api/chat", json={"message": "saved words"}); print(r.status_code)"""
READ = """print(json.dumps([c.get("/api/conversations/" + x["id"]).get_json()["messages"][0]["text"] for x in c.get("/api/conversations").get_json()["conversations"]]))"""


def _run(folder, module, body, **env):
    r = subprocess.run([sys.executable, "-c", CODE.format(module=module, body=body)], cwd=folder, text=True, capture_output=True,
                       timeout=120, env=_environment(folder, **env))
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout.strip().splitlines()


def _command(folder, *args, **env):
    r = subprocess.run([sys.executable, "-m", "flask", "--app", *args], cwd=ROOT, text=True, capture_output=True, timeout=120,
                       env=_environment(folder, PREVENTVITAL_ENV="testing", **env))
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout


def test_saved_chats_stay_readable_on_the_way_there_and_back(tmp_path):
    """R6: saved together; read by MediBot alone with the old key as second; encrypted again; the way back works too."""
    _run(tmp_path, "app", SAVE)
    assert _run(tmp_path, "medibot_app", READ)[-1] == '["saved words"]', "with PreventVital's key, as before"
    own = {"MEDIBOT_DATA_KEYS": NEW}
    assert _run(tmp_path, "medibot_app", READ, **own)[-1] == '["saved words"]', "own key first, the old one for reading"
    out = _command(tmp_path, "medibot_app", "medibot", "rotate-encryption", **own)
    assert "Still on an older key: 0" in out
    alone = {**own, "PREVENTVITAL_DATA_KEYS": ""}
    assert _run(tmp_path, "medibot_app", READ, **alone)[-1] == '["saved words"]', "PreventVital's key is no longer needed"
    assert _run(tmp_path, "app", READ, **own)[-1] == '["saved words"]', "the way back"


def test_preventvital_alone_leaves_chats_as_they_are_and_says_when_a_key_is_still_needed(tmp_path):
    _run(tmp_path, "app", SAVE)
    both_keys = {"PREVENTVITAL_DATA_KEYS": f"{NEW},{OLD}"}
    out = _command(tmp_path, "preventvital_app", "preventvital", "rotate-encryption", **both_keys)
    assert "Chats belong to MediBot" in out
    status = _command(tmp_path, "preventvital_app", "preventvital", "keys", "status", **both_keys)
    left = int(re.search(r"active key: (\d+)", status).group(1))
    assert left > 0, "chats still need the old key: it may not be removed yet"
    _command(tmp_path, "medibot_app", "medibot", "rotate-encryption", MEDIBOT_DATA_KEYS=Fernet.generate_key().decode())
    status = _command(tmp_path, "preventvital_app", "preventvital", "keys", "status", **both_keys)
    assert status.strip().endswith("active key: 0"), "chats with MediBot's own key are no matter of PreventVital"


def test_the_check_of_a_restored_backup_knows_that_chats_may_have_a_key_of_their_own(tmp_path, monkeypatch):
    from tools import backup
    _run(tmp_path, "medibot_app", SAVE, MEDIBOT_DATA_KEYS=NEW)
    url = _environment(tmp_path)["PREVENTVITAL_DATABASE_URL"]
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", OLD)
    monkeypatch.delenv("MEDIBOT_DATA_KEYS", raising=False)
    without = backup._check_data_keys(url, str(tmp_path), [])
    assert without["failed"] == 0 and without["chats_failed"] > 0, "said, and not mixed up with health data"
    monkeypatch.setenv("MEDIBOT_DATA_KEYS", NEW)
    with_key = backup._check_data_keys(url, str(tmp_path), [])
    assert with_key["chats_failed"] == 0 and with_key["decrypted"] == without["chats_failed"]


def test_the_hourly_work_of_medibot_ends_old_chats_and_deletes_again_after_a_restore(tmp_path):
    _run(tmp_path, "app", SAVE)
    gone = _run(tmp_path, "medibot_app", 'x = c.get("/api/conversations").get_json()["conversations"][0]["id"]; print(x)')[-1]
    folder = tmp_path / "labs"
    folder.mkdir(exist_ok=True)
    with (folder / ".erased-accounts").open("a") as f:
        f.write(f"chat:{gone}\n")
    out = _command(tmp_path, "medibot_app", "medibot", "maintenance")
    assert "deleted_again_after_restore: 1" in out
    assert _run(tmp_path, "medibot_app", READ)[-1] == "[]"


def test_a_chat_deleted_in_medibot_alone_is_written_to_the_common_list_of_deletions(tmp_path):
    _run(tmp_path, "medibot_app", SAVE + "; c.delete('/api/conversations')")
    assert re.search(r"^chat:[0-9a-f]{32}$", (tmp_path / "labs/.erased-accounts").read_text(), re.M)


# --------------------------------------------------------------------------------------------------------- production
@pytest.fixture()
def bot_env(monkeypatch, tmp_path):
    for k in list(os.environ):
        if k.startswith(("PREVENTVITAL_", "MEDIBOT_")):
            monkeypatch.delenv(k)
    for k, v in {"MEDIBOT_ENV": "production", "MEDIBOT_SECRET_KEY": SIGNING, "MEDIBOT_DATA_KEYS": NEW, "MEDIBOT_ALLOW_SQLITE": "1",
                 "MEDIBOT_SAFEKEEPING_DIR": str(tmp_path / "safe")}.items():
        monkeypatch.setenv(k, v)
    return monkeypatch


@pytest.fixture()
def model_present(monkeypatch):
    from preventvital.knowledge import emergency_model
    monkeypatch.setattr(emergency_model, "problem", lambda folder: None)


def test_medibot_starts_in_production_with_its_own_settings_only(bot_env, model_present, tmp_path):
    import medibot_app
    app = medibot_app.create_app(db_path=str(tmp_path / "p.db"), overrides={"AUTO_MIGRATE": True})
    assert app.config["SESSION_COOKIE_NAME"] == "__Host-medibot_session" and app.config["SESSION_COOKIE_SECURE"]
    c = app.test_client()
    r = c.post("/api/chat", json={"message": CHEST}, base_url="https://localhost")
    assert r.status_code == 200 and "112" in r.get_data(as_text=True)
    r = c.post("/api/chat", json={"message": "what is asthma"}, base_url="https://localhost").get_json()
    assert "not been" in str(r["response"]) or "review" in str(r["response"]).lower(), "nothing is released: no medical text"
    r = c.post("/api/settings", json={"persist": True}, base_url="https://localhost")
    assert r.status_code == 403, "saving chats stays closed"


@pytest.mark.parametrize("name,value", [
    ("MEDIBOT_SECRET_KEY", None), ("MEDIBOT_SECRET_KEY", "short"), ("MEDIBOT_SECRET_KEY", NEW), ("MEDIBOT_DATA_KEYS", None),
    ("MEDIBOT_DATA_KEYS", "k" * 44), ("MEDIBOT_SAFEKEEPING_DIR", None), ("MEDIBOT_SAFEKEEPING_DIR", "relative"),
    ("MEDIBOT_USE_OLLAMA", "1"), ("MEDIBOT_DEBUG", "1"), ("PREVENTVITAL_SECRET_KEY", SIGNING), ("MEDIBOT_TRUSTED_PROXY_COUNT", "99"),
    ("PREVENTVITAL_DEMO", "1")])
def test_one_unsafe_setting_stops_medibot_in_production(bot_env, model_present, tmp_path, name, value):
    import medibot_app
    bot_env.setenv(name, value) if value is not None else bot_env.delenv(name)
    with pytest.raises(ConfigError, match=name.removeprefix("MEDIBOT_").removeprefix("PREVENTVITAL_")) as err:
        medibot_app.create_app(db_path=str(tmp_path / "x.db"))
    assert not (tmp_path / "x.db").exists() and (not value or len(value) < 20 or value not in str(err.value))


def test_medibot_needs_postgresql_in_production_like_the_joint_server(bot_env, model_present, tmp_path):
    import medibot_app
    bot_env.delenv("MEDIBOT_ALLOW_SQLITE")
    with pytest.raises(ConfigError, match="PostgreSQL"):
        medibot_app.create_app(db_path=str(tmp_path / "x.db"))


@pytest.mark.parametrize("module", ["medibot_app", "preventvital_app"])
@pytest.mark.parametrize("missing", ["model", "decision", "release records"])
def test_neither_starts_in_production_without_the_safety_part(monkeypatch, tmp_path, module, missing):
    import importlib

    from preventvital.assurance import registry
    from preventvital.knowledge import emergency_model, safety
    set_env(monkeypatch, PREVENTVITAL_SAFEKEEPING_DIR=str(tmp_path / "safe"))
    monkeypatch.setattr(emergency_model, "problem", lambda folder: "model.onnx is missing" if missing == "model" else None)
    app = importlib.import_module(module)
    if missing == "decision":
        monkeypatch.setattr(safety, "precheck", None)
    start = app.server.refuse_without_safety

    def check(server_app):
        if missing == "release records":
            monkeypatch.setattr(registry, "get", lambda: (_ for _ in ()).throw(ValueError("unreadable")))
        start(server_app)
    monkeypatch.setattr(app.server, "refuse_without_safety", check)
    with pytest.raises(ConfigError, match={"model": "emergency model", "decision": "safety decision"}.get(missing, missing)):
        app.create_app(db_path=str(tmp_path / "x.db"), env="production", overrides={"AUTO_MIGRATE": True})


def test_preventvital_takes_its_own_name_for_the_signing_key_and_the_earlier_one_with_a_notice(monkeypatch, caplog):
    from preventvital.config import BOTH, MEDIBOT, PREVENTVITAL, signing_key
    monkeypatch.delenv("PREVENTVITAL_SECRET_KEY", raising=False)
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "earlier")
    assert signing_key(BOTH) == signing_key(MEDIBOT) == ("MEDIBOT_SECRET_KEY", "earlier") and not caplog.records
    assert signing_key(PREVENTVITAL)[1] == "earlier"
    assert "earlier name" in caplog.text and not [r for r in caplog.records if r.getMessage().endswith("earlier")]
    monkeypatch.setenv("PREVENTVITAL_SECRET_KEY", "own")
    assert signing_key(PREVENTVITAL)[1] == signing_key(BOTH)[1] == "own" and signing_key(MEDIBOT)[1] == "earlier"


@pytest.mark.parametrize("name", ["preventvital", "medibot"])
def test_the_start_commands_are_for_this_computer_only(tmp_path, name):
    env = _environment(tmp_path, **{f"{name.upper()}_HOST": "0.0.0.0"})
    r = subprocess.run([sys.executable, str(ROOT / f"run_{name}.py")], env=env, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "PREVENTVITAL_ENV is not set" in r.stderr
    r = subprocess.run([sys.executable, str(ROOT / f"run_{name}.py")], env={**env, "PREVENTVITAL_ENV": "development"}, cwd=tmp_path,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "must listen on 127.0.0.1" in r.stderr
