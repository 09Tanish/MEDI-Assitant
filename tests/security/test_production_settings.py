"""Audit package 2 (AUD-06-005, 06-009 and the mail part of 06-002): production settings, cookies and mail encryption."""
from __future__ import annotations

import os
import ssl
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from preventvital.accounts.mailer import SMTPMailer
from preventvital.config import ConfigError, load_config
from tests.foundation.conftest import PASSWORD, Api, make_admin
from tests.production import ENV, production_app, set_env

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from local_mailbox import Mailbox  # noqa: E402

AUTH = "/api/v1/auth"
SECRET = "sentinel-VALUE-that-must-never-be-printed-9f3a"


# ----------------------------------------------------------------- settings
def test_there_is_no_default_environment(monkeypatch, tmp_path):
    from app import create_app
    monkeypatch.delenv("PREVENTVITAL_ENV", raising=False)
    for start in (load_config, lambda: create_app(db_path=str(tmp_path / "x.db"))):
        with pytest.raises(ConfigError, match="PREVENTVITAL_ENV is not set"):
            start()
    monkeypatch.setenv("PREVENTVITAL_ENV", "prod")
    with pytest.raises(ConfigError, match="must be one of"):
        load_config()
    assert not (tmp_path / "x.db").exists(), "nothing was created before the check"


@pytest.mark.parametrize("name,value", [
    ("MEDIBOT_SECRET_KEY", None), ("MEDIBOT_SECRET_KEY", "short"), ("MEDIBOT_SECRET_KEY", "s" * 64),
    ("MEDIBOT_SECRET_KEY", ENV["PREVENTVITAL_DATA_KEYS"]),
    ("PREVENTVITAL_DATA_KEYS", None), ("PREVENTVITAL_DATA_KEYS", "k" * 44),
    ("PREVENTVITAL_AUDIT_KEY", ENV["MEDIBOT_SECRET_KEY"]), ("PREVENTVITAL_BACKUP_KEY", ENV["PREVENTVITAL_DATA_KEYS"]),
    ("PREVENTVITAL_MAIL_TRANSPORT", "none"), ("PREVENTVITAL_MAIL_TRANSPORT", "console"),
    ("PREVENTVITAL_MAIL_TRANSPORT", "memory"),
    ("PREVENTVITAL_SMTP_HOST", None), ("PREVENTVITAL_SMTP_FROM", None), ("PREVENTVITAL_SMTP_PORT", "abc"),
    ("PREVENTVITAL_SMTP_SECURITY", "off"), ("PREVENTVITAL_SMTP_USER", "somebody"),
    ("PREVENTVITAL_PUBLIC_BASE_URL", None), ("PREVENTVITAL_PUBLIC_BASE_URL", "http://preventvital.example.test"),
    ("PREVENTVITAL_PUBLIC_BASE_URL", "https://preventvital.example.test/path"),
    ("PREVENTVITAL_TRUSTED_PROXY_COUNT", "99"), ("MEDIBOT_DEBUG", "1"), ("FLASK_DEBUG", "1"),
])
def test_one_unsafe_setting_stops_production(monkeypatch, name, value):
    set_env(monkeypatch)
    load_config("production")
    monkeypatch.setenv(name, value) if value is not None else monkeypatch.delenv(name)
    with pytest.raises(ConfigError, match=name) as err:
        load_config("production")
    if value and len(value) > 6:
        assert value not in str(err.value), "the message names the setting, not its value"


def test_unencrypted_mail_only_to_this_machine(monkeypatch):
    set_env(monkeypatch, PREVENTVITAL_SMTP_HOST="mail.example.test")
    with pytest.raises(ConfigError, match="PREVENTVITAL_SMTP_SECURITY=local"):
        load_config("production")


def _start(tmp_path, code, **env):
    keep = {k: os.environ[k] for k in ("PATH", "HF_HOME", "HF_HUB_OFFLINE") if k in os.environ}
    return subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120,
                          env={**keep, "PYTHONPATH": str(ROOT), **env})


def test_a_refused_start_prints_no_secret(tmp_path):
    env = {**ENV, "MEDIBOT_SECRET_KEY": SECRET, "PREVENTVITAL_DATA_KEYS": SECRET, "PREVENTVITAL_SMTP_USER": "u",
           "PREVENTVITAL_SMTP_PASSWORD": SECRET + "-mail", "PREVENTVITAL_PUBLIC_BASE_URL": f"https://u:{SECRET}@h.example.test"}
    r = _start(tmp_path, "import app; app.create_app(db_path='x.db', env='production')", **env)
    assert r.returncode != 0 and "Unsafe production configuration" in r.stderr
    assert SECRET not in r.stdout + r.stderr


def test_production_never_writes_a_key_file(monkeypatch, tmp_path):
    import app as application
    set_env(monkeypatch)
    monkeypatch.delenv("MEDIBOT_SECRET_KEY")
    monkeypatch.setattr(application, "BASE_DIR", tmp_path)
    with pytest.raises(ConfigError):
        application._load_secret_key("production")
    assert list(tmp_path.iterdir()) == []
    assert application._load_secret_key("development")
    assert (tmp_path / "database" / ".secret_key").stat().st_mode & 0o077 == 0, "readable by the owner only"


@pytest.mark.parametrize("host,starts", [("127.0.0.1", True), ("0.0.0.0", False)])
def test_the_start_command_is_development_only_on_this_computer(tmp_path, host, starts):
    code = ("import runpy, flask\nflask.Flask.run = lambda self, **kw: print('ENV', self.config['PREVENTVITAL_ENV'])\n"
            f"runpy.run_path({str(ROOT / 'app.py')!r}, run_name='__main__')")
    r = _start(tmp_path, code, MEDIBOT_HOST=host, MEDIBOT_SECRET_KEY=ENV["MEDIBOT_SECRET_KEY"],
               PREVENTVITAL_DATA_KEYS=ENV["PREVENTVITAL_DATA_KEYS"], MEDIBOT_DB_PATH=str(tmp_path / "m.db"),
               PREVENTVITAL_DATABASE_URL=f"sqlite:///{tmp_path}/p.db", PREVENTVITAL_AUTO_MIGRATE="1")
    if starts:
        assert "ENV development" in r.stdout, r.stderr[-1500:]
    else:
        assert r.returncode != 0 and "PREVENTVITAL_ENV is not set" in r.stderr


# ----------------------------------------------------------------- a production application
@pytest.fixture()
def prod(monkeypatch, tmp_path):
    """The test client speaks HTTPS here, because production sets PREFERRED_URL_SCHEME."""
    set_env(monkeypatch, PREVENTVITAL_LAB_STORAGE_DIR=str(tmp_path / "labs"))
    return production_app(tmp_path / "prod.db")


def _cookies(resp):
    return {c.split("=")[0]: c for c in resp.headers.getlist("Set-Cookie")}


def test_every_cookie_is_protected_in_production(prod):
    a = Api(prod)
    jar = {}
    for resp in (a.get("/"), a.get("/overview"), a.get(AUTH + "/csrf"), a.post("/api/chat", {"message": "hello"}, csrf=False)):
        jar.update(_cookies(resp))
    assert set(jar) == {"__Host-session", "medibot_device"}, "a new cookie must be added here on purpose"
    for name, cookie in jar.items():
        assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie, cookie
        assert "Path=/" in cookie and "Domain" not in cookie
    assert "Expires" not in jar["__Host-session"], "ends with the browser; the server ends it earlier"


def test_the_production_journey_and_the_closed_gates(prod):
    """Register by mail, sign in, staff with a second factor; the release gates of package 1 stay as they were."""
    from sqlalchemy import func, select

    from preventvital.assurance.models import ReleaseGateDecision
    a = Api(prod)
    a.register("patient@example.test")
    link = prod.extensions["preventvital"].mailer.outbox[0]["body"]
    assert "https://preventvital.example.test/account/confirm#token=" in link
    a.post(AUTH + "/logout")
    assert a.login("patient@example.test").status_code == 200
    assert a.get("/api/v1/admin/users").status_code == 403
    make_admin(prod, "admin@example.test")
    b = Api(prod)
    r = b.login_password_only("admin@example.test")
    assert r.get_json()["second_factor"] == "setup"
    assert b.get("/api/v1/admin/users").status_code == 401
    b.csrf = r.get_json()["csrf_token"]
    b.second_factor()
    assert b.get("/api/v1/admin/users").status_code == 200
    with prod.extensions["preventvital"].db.session_factory() as s:
        assert s.scalar(select(func.count()).select_from(ReleaseGateDecision)) == 0
    for path, body in (("/api/chat", {"message": "What is hypertension?"}), ("/api/v1/knowledge/ask", {"question": "What is hypertension?"})):
        text = a.post(path, body).get_data(as_text=True)
        assert "reviewed" in text.lower(), "unreviewed content stays closed"


def test_forged_requests_are_refused_in_production(prod):
    a = Api(prod)
    a.register("csrf@example.test")
    for headers in ({}, {"X-CSRF-Token": "wrong"}, {"X-CSRF-Token": a.refresh_csrf(), "Origin": "https://evil.example"}):
        r = a.client.post(AUTH + "/password/change", json={"current_password": PASSWORD, "new_password": PASSWORD + "2"},
                          headers=headers)
        assert r.status_code == 403, headers
    assert a.get(AUTH + "/me").get_json()["signed_in"]


def test_an_error_answer_shows_no_setting(prod, caplog):
    prod.config["PROPAGATE_EXCEPTIONS"] = False

    def boom(*a):
        raise RuntimeError("internal " + ENV["MEDIBOT_SECRET_KEY"])
    prod.extensions["preventvital"].passwords.verify = boom
    a = Api(prod)
    r = a.login("a@example.test")
    assert r.status_code == 500 and ENV["MEDIBOT_SECRET_KEY"] not in r.get_data(as_text=True)


# ----------------------------------------------------------------- mail encryption
@pytest.fixture(scope="module")
def certificate(tmp_path_factory):
    """A synthetic certificate for 127.0.0.1, which no computer trusts unless told to."""
    import ipaddress

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "synthetic test mail server")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    path = tmp_path_factory.mktemp("cert") / "server.pem"
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()) + cert.public_bytes(serialization.Encoding.PEM))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(path)
    return path, context


def test_mail_is_not_given_to_a_server_with_an_unknown_certificate(monkeypatch, certificate):
    path, context = certificate
    with Mailbox(tls=context) as box:
        set_env(monkeypatch, PREVENTVITAL_SMTP_SECURITY="starttls", PREVENTVITAL_SMTP_PORT=str(box.port))
        with pytest.raises(ssl.SSLCertVerificationError):
            SMTPMailer().send("a@example.test", "Reset", "token=SYNTHETIC")
        assert box.messages == []
        monkeypatch.setenv("SSL_CERT_FILE", str(path))      # now trusted
        SMTPMailer().send("a@example.test", "Reset", "token=SYNTHETIC")
        assert box.wait(1, 5) and box.messages[0]["encrypted"] is True


def test_mail_is_not_sent_in_the_clear_when_encryption_is_missing(monkeypatch):
    import smtplib
    with Mailbox() as box:
        set_env(monkeypatch, PREVENTVITAL_SMTP_SECURITY="starttls", PREVENTVITAL_SMTP_PORT=str(box.port))
        with pytest.raises(smtplib.SMTPNotSupportedError):
            SMTPMailer().send("a@example.test", "Reset", "token=SYNTHETIC")
        assert box.messages == []
