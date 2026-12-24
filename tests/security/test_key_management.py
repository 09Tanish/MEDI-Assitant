"""Key file, wrapping, rotation and recovery (audit package 6, AUD-06-010). Every key and value here is synthetic."""
from __future__ import annotations

import base64
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from app import create_app
from preventvital.config import load_config
from preventvital.core import crypto
from preventvital.core.errors import ConfigError
from preventvital.core.keystore import KeyFile, KeyStoreError, SecretWrapper, TransitWrapper, open_wrapper
from preventvital.operations import keys as commands
from tests.foundation.conftest import Api
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented

MAIN, RECOVERY = "synthetic-wrapping-key-for-tests-000001", "synthetic-recovery-key-for-tests-000002"


@pytest.fixture(autouse=True)
def _restore_keyring():
    before = crypto._active
    yield
    crypto.set_keyring(before) if before else None


def secret(path: Path, text: str) -> str:
    path.write_text(text)
    path.chmod(0o600)
    return str(path)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """An installation that uses a key file."""
    KeyFile(tmp_path / "keys.json").create(SecretWrapper(MAIN), SecretWrapper(RECOVERY))
    monkeypatch.setenv("PREVENTVITAL_KEY_FILE", str(tmp_path / "keys.json"))
    monkeypatch.setenv("PREVENTVITAL_KEY_WRAPPER", "file:" + secret(tmp_path / "wrapping.key", MAIN))
    return tmp_path


def test_the_key_file_shows_no_key(setup):
    file = KeyFile(setup / "keys.json")
    key = file.material(SecretWrapper(MAIN))[0]
    text = (setup / "keys.json").read_text()
    assert key not in text and MAIN not in text and (setup / "keys.json").stat().st_mode & 0o777 == 0o600
    assert file.material(SecretWrapper(RECOVERY), "recovery") == [key] and "wrapped" not in str(file.describe())
    with pytest.raises(KeyStoreError):
        file.material(SecretWrapper("another-synthetic-wrapping-key-000000"))
    with pytest.raises(KeyStoreError, match="not overwritten"):
        file.create(SecretWrapper(MAIN), SecretWrapper(RECOVERY))


@pytest.mark.parametrize("break_it, message", [
    (lambda d: (d / "keys.json").write_text("{}"), "unknown format"),
    (lambda d: (d / "keys.json").unlink(), "cannot be read"),
    (lambda d: secret(d / "wrapping.key", "another-synthetic-wrapping-key-000000"), "does not open"),
    (lambda d: (d / "wrapping.key").chmod(0o644), "every user of this computer"),
    (lambda d: secret(d / "wrapping.key", "short"), "at least 32"),
])
def test_a_wrong_key_setup_stops_the_start(setup, break_it, message):
    break_it(setup)
    with pytest.raises(ConfigError, match=message) as exc:
        load_config("testing")
    assert MAIN not in str(exc.value)


def test_two_sources_of_keys_are_refused(setup, monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", Fernet.generate_key().decode())
    with pytest.raises(ConfigError, match="not both"):
        load_config("testing")


def test_a_full_rotation_keeps_every_record_and_ends_with_one_key(setup, monkeypatch):
    monkeypatch.setattr(commands, "_recovery", lambda: SecretWrapper(RECOVERY))
    db = str(setup / "pv.db")

    def start():
        app = create_app(db_path=db, env="testing")
        return app, lambda *a: app.test_cli_runner().invoke(args=["preventvital", *a])

    app, run = start()
    api = Api(app)
    user = consented(api)
    rid, _ids = confirm_report(api)
    api.client.post("/api/settings", json={"persist": True})
    api.client.post("/api/chat", json={"message": "hello"})
    old = KeyFile(setup / "keys.json").describe()[0]["id"]

    added = run("keys", "add")
    new = KeyFile(setup / "keys.json").describe()[1]["id"]
    assert added.exit_code == 0 and new in added.output
    assert run("keys", "retire", old).exit_code != 0                    # still the active key
    app, run = start()                                                  # every instance can read the new key now
    assert run("keys", "promote", new).exit_code == 0
    assert "Restart it first" in run("keys", "retire", old).output      # this process still writes with the old key
    app, run = start()
    refused = run("keys", "retire", old)
    assert refused.exit_code != 0 and "Run rotate-encryption first" in refused.output
    assert run("rotate-encryption").exit_code == 0
    status = run("keys", "status").output
    assert "active key: 0" in status and all(k not in status for k in crypto_material(setup))
    assert run("keys", "retire", old).exit_code == 0, run("keys", "retire", old).output
    assert len(KeyFile(setup / "keys.json").material(SecretWrapper(MAIN))) == 1

    app, run = start()                                                  # only the new key exists
    again = Api(app)
    assert again.post("/api/v1/auth/login", {"email": user["email"], "password": "Synthetic-Passw0rd-For-Tests"}
                      ).status_code == 200
    assert again.get(f"/api/v1/labs/reports/{rid}").status_code == 200
    assert again.get(f"/api/v1/labs/reports/{rid}/file").status_code == 200


def crypto_material(d):
    return KeyFile(d / "keys.json").material(SecretWrapper(MAIN))


def test_recovery_after_the_wrapping_key_was_lost(setup, monkeypatch, capsys):
    app = create_app(db_path=str(setup / "pv.db"), env="testing")
    sealed = crypto.get_keyring().encrypt("SYNTHETIC")
    (setup / "wrapping.key").unlink()
    with pytest.raises(ConfigError):
        create_app(db_path=str(setup / "pv.db"), env="testing")
    replacement = "file:" + secret(setup / "new.key", "replacement-synthetic-wrapping-key-0003")
    monkeypatch.setenv("PREVENTVITAL_KEY_WRAPPER_NEW", replacement)
    monkeypatch.setattr(commands, "_recovery", lambda: SecretWrapper("a-wrong-synthetic-recovery-key-0000000"))
    with pytest.raises(SystemExit, match="Nothing was changed"):
        commands.main()
    monkeypatch.setattr(commands, "_recovery", lambda: SecretWrapper(RECOVERY))
    commands.main()
    assert "1 key(s) recovered" in capsys.readouterr().out
    monkeypatch.setenv("PREVENTVITAL_KEY_WRAPPER", replacement)
    app = create_app(db_path=str(setup / "pv.db"), env="testing")
    assert app and crypto.get_keyring().decrypt(sealed) == "SYNTHETIC"


def test_moving_from_the_environment_to_a_key_file(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", key)
    monkeypatch.setenv("PREVENTVITAL_KEY_WRAPPER", "file:" + secret(tmp_path / "w", MAIN))
    monkeypatch.setenv("PREVENTVITAL_KEY_FILE_NEW", str(tmp_path / "keys.json"))
    app = create_app(db_path=str(tmp_path / "pv.db"), env="testing")
    out = app.test_cli_runner().invoke(args=["preventvital", "keys", "create"])
    assert out.exit_code == 0 and key not in out.output
    assert KeyFile(tmp_path / "keys.json").material(SecretWrapper(MAIN)) == [key]
    recovery = out.output.strip().splitlines()[-1]
    assert KeyFile(tmp_path / "keys.json").material(SecretWrapper(recovery), "recovery") == [key]


# ------------------------------------------------------------------ a key management service (local imitation)
class Transit(BaseHTTPRequestHandler):
    """Imitates the Transit interface of OpenBao: the wrapping key stays here, callers see ciphertext and plaintext."""
    box, token, seen = Fernet(Fernet.generate_key()), "synthetic-access-token", []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).seen.append(self.path)
        if self.headers["X-Vault-Token"] != self.token:
            self.send_response(403)
            self.end_headers()
            return
        if "/encrypt/" in self.path:
            data = {"ciphertext": "vault:v1:" + self.box.encrypt(body["plaintext"].encode()).decode()}
        else:
            data = {"plaintext": self.box.decrypt(body["ciphertext"].removeprefix("vault:v1:").encode()).decode()}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data": data}).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def service():
    srv = HTTPServer(("127.0.0.1", 0), Transit)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/v1/transit/keys/preventvital"
    srv.shutdown()
    srv.server_close()


def test_a_key_service_wraps_and_opens_the_keys(tmp_path, service):
    wrapper = open_wrapper("transit:" + service, secret(tmp_path / "token", Transit.token))
    file = KeyFile(tmp_path / "keys.json")
    file.create(wrapper, SecretWrapper(RECOVERY))
    key = file.material(wrapper)[0]
    crypto.KeyRing([key])
    assert "vault:v1:" in (tmp_path / "keys.json").read_text() and Transit.seen[-1] == "/v1/transit/decrypt/preventvital"
    assert file.rewrap(wrapper, "main", SecretWrapper(MAIN)) == 1 and file.material(SecretWrapper(MAIN)) == [key]


def test_a_refusing_or_absent_key_service_is_a_clear_error_without_secrets(service):
    wrong = TransitWrapper(service, "wrong-synthetic-token")
    with pytest.raises(KeyStoreError) as exc:
        wrong.wrap(base64.b64encode(os.urandom(32)).decode())
    assert "wrong-synthetic-token" not in str(exc.value)
    with pytest.raises(KeyStoreError):
        TransitWrapper("http://127.0.0.1:9/v1/transit/keys/x", "t").unwrap("vault:v1:x")
    for url in ("http://keys.example.test/v1/transit/keys/x", "https://u:p@keys.example.test/v1/transit/keys/x",
                "https://keys.example.test/other"):
        with pytest.raises(ConfigError):
            TransitWrapper(url, "t")


def test_secrets_can_come_from_mounted_files(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", "")
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS_FILE", secret(tmp_path / "k", key + "\n"))
    assert load_config("testing")["DATA_KEYS"] == [key]
