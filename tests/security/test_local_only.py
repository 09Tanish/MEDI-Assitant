"""IR-06 (VITA remediation): a development or testing server is never reachable from another computer, and never debuggable."""
from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from preventvital import local_only
from preventvital.config import ConfigError, load_config
from tests.production import ENV, production_app, set_env

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("host,local", [
    ("127.0.0.1", True), ("localhost", True), ("::1", True), ("[::1]", True), ("127.0.0.5", True), ("::ffff:127.0.0.1", True),
    ("0.0.0.0", False), ("::", False), ("", False), (None, False), ("192.168.1.10", False), ("example.org", False),
    ("localhost.example.org", False), ("::ffff:10.0.0.1", False)])
def test_what_counts_as_this_computer(host, local):
    assert local_only.is_local(host) is local


@pytest.mark.parametrize("env,hosts,debug,demo,ok", [
    ("development", ["127.0.0.1"], False, False, True), ("development", ["127.0.0.1"], True, False, True),
    ("development", ["0.0.0.0"], False, False, False), ("testing", ["0.0.0.0"], False, False, False),
    ("development", ["::"], False, False, False), ("testing", ["127.0.0.1"], True, False, False),
    ("development", ["127.0.0.1"], True, True, False), ("production", ["0.0.0.0"], False, False, True)])
def test_which_starts_are_allowed(env, hosts, debug, demo, ok):
    assert (local_only.serving_problems(env, hosts, debug, demo) == []) is ok


@pytest.mark.parametrize("argv,env,found", [
    (["/x/bin/flask", "--app", "app", "run", "--host", "0.0.0.0"], {}, ["0.0.0.0"]),
    (["/x/flask/__main__.py", "run", "--host=0.0.0.0"], {}, ["0.0.0.0"]), (["flask", "run", "-h", "::"], {}, ["::"]),
    (["flask.exe", "run"], {"FLASK_RUN_HOST": "0.0.0.0"}, ["0.0.0.0"]), (["flask", "run"], {}, []),
    (["flask", "preventvital", "knowledge", "health"], {"FLASK_RUN_HOST": "0.0.0.0"}, []),
    (["gunicorn", "app:create_app()", "--bind", "0.0.0.0:8000"], {}, ["0.0.0.0"]), (["gunicorn", "-b", ":8000"], {}, [""]),
    (["gunicorn", "x", "-b", "[::1]:80"], {}, ["::1"]), (["gunicorn", "x"], {"GUNICORN_CMD_ARGS": "--bind=0.0.0.0:1"}, ["0.0.0.0"]),
    (["gunicorn", "x", "-b", "unix:/run/x.sock"], {}, ["localhost"]), (["pytest", "--host", "0.0.0.0"], {}, [])])
def test_the_address_is_read_from_the_command(argv, env, found):
    assert local_only.addresses_asked_for(argv, env) == found


def test_flask_run_on_an_open_address_stops_before_anything_is_created(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["flask", "run", "--host", "0.0.0.0"])
    with pytest.raises(ConfigError, match="must listen on 127.0.0.1"):
        load_config("development")
    monkeypatch.setattr(sys, "argv", ["flask", "run"])
    monkeypatch.setenv("FLASK_DEBUG", "1")
    with pytest.raises(ConfigError, match="development only"):
        load_config("testing")
    monkeypatch.setenv("PREVENTVITAL_DEMO", "1")
    with pytest.raises(ConfigError, match="demonstration"):
        load_config("development")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from app import create_app
    return create_app(db_path=str(tmp_path_factory.mktemp("local") / "m.db"), env="testing").test_client()


@pytest.mark.parametrize("path", ["/", "/vita", "/api/v1/vita/status", "/static/css/style.css", "/api/health"])
def test_a_request_from_elsewhere_gets_nothing(client, path):
    assert client.get(path).status_code != 403
    for how in ({"environ_base": {"REMOTE_ADDR": "192.168.1.20"}}, {"headers": {"X-Forwarded-For": "203.0.113.9"}},
                {"headers": {"Cf-Connecting-Ip": "203.0.113.9"}}, {"headers": {"Host": "rebound.example.org"}}):
        r = client.get(path, **how)
        assert r.status_code == 403 and "112" in r.get_data(as_text=True), how


def test_production_answers_visitors(monkeypatch, tmp_path):
    set_env(monkeypatch, PREVENTVITAL_LAB_STORAGE_DIR=str(tmp_path / "labs"))
    c = production_app(tmp_path / "prod.db").test_client()
    r = c.get("/api/health", headers={"X-Forwarded-For": "203.0.113.9"}, environ_base={"REMOTE_ADDR": "10.0.0.2"})
    assert r.status_code == 200


def _run(tmp_path, **env):
    keep = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "HF_HOME", "HF_HUB_OFFLINE") if k in os.environ}
    return {**keep, "PYTHONPATH": str(ROOT), "MEDIBOT_SECRET_KEY": ENV["MEDIBOT_SECRET_KEY"], "PREVENTVITAL_AUTO_MIGRATE": "1",
            "PREVENTVITAL_DATA_KEYS": ENV["PREVENTVITAL_DATA_KEYS"], "MEDIBOT_DB_PATH": str(tmp_path / "m.db"),
            "PREVENTVITAL_DATABASE_URL": f"sqlite:///{(tmp_path / 'p.db').as_posix()}", **env}


@pytest.mark.parametrize("env", [
    {"PREVENTVITAL_ENV": "development", "MEDIBOT_HOST": "0.0.0.0"}, {"PREVENTVITAL_ENV": "testing", "MEDIBOT_HOST": "0.0.0.0"},
    {"PREVENTVITAL_ENV": "development", "MEDIBOT_HOST": "0.0.0.0", "MEDIBOT_DEBUG": "1"},
    {"PREVENTVITAL_ENV": "testing", "MEDIBOT_DEBUG": "1"}, {"PREVENTVITAL_DEMO": "1", "MEDIBOT_DEBUG": "1"}])
def test_python_app_refuses_unsafe_starts(tmp_path, env):
    r = subprocess.run([sys.executable, str(ROOT / "app.py")], cwd=tmp_path, capture_output=True, text=True, timeout=120,
                       env=_run(tmp_path, **env))
    assert r.returncode != 0 and "Not started" in r.stderr, r.stderr[-800:]
    assert not (tmp_path / "p.db").exists(), "nothing was created"


def test_a_debug_server_on_this_computer_offers_no_console(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, str(ROOT / "app.py")], cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env=_run(tmp_path, MEDIBOT_PORT=str(port), MEDIBOT_DEBUG="1"), start_new_session=True)
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5)
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                time.sleep(0.25)
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/console", timeout=5)
        assert e.value.code == 404
    finally:
        os.killpg(p.pid, signal.SIGKILL)      # the reloader has started a second process
        p.wait(20)


def test_the_demonstration_ignores_an_open_address(monkeypatch):
    from tools import demo
    for k, v in {"MEDIBOT_HOST": "0.0.0.0", "MEDIBOT_DEBUG": "1", "FLASK_DEBUG": "1", "FLASK_RUN_HOST": "0.0.0.0"}.items():
        monkeypatch.setenv(k, v)
    env = demo.environment()
    assert env["MEDIBOT_HOST"] == "127.0.0.1" and not {"MEDIBOT_DEBUG", "FLASK_DEBUG", "FLASK_RUN_HOST"} & set(env)
