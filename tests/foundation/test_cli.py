"""Operator CLI commands."""
from __future__ import annotations

from cryptography.fernet import Fernet

from .conftest import PASSWORD, Api


def test_create_admin_and_login(app):
    runner = app.test_cli_runner()
    out = runner.invoke(args=["preventvital", "create-admin", "--email", "ops@example.test"],
                        input=f"{PASSWORD}\n{PASSWORD}\n")
    assert out.exit_code == 0, out.output
    api = Api(app)
    assert api.login("ops@example.test").get_json()["user"]["roles"] == ["admin"]
    assert api.get("/api/v1/admin/users").status_code == 200

    dup = runner.invoke(args=["preventvital", "create-admin", "--email", "ops@example.test"],
                        input=f"{PASSWORD}\n{PASSWORD}\n")
    assert dup.exit_code != 0


def test_create_admin_enforces_password_policy(app):
    out = app.test_cli_runner().invoke(args=["preventvital", "create-admin", "--email", "weak@example.test"],
                                       input="short\nshort\n")
    assert out.exit_code != 0


def test_migrate_and_revision_commands(app):
    runner = app.test_cli_runner()
    assert "0015" in runner.invoke(args=["preventvital", "migrate"]).output
    assert runner.invoke(args=["preventvital", "revision"]).output.strip() == "0015"


def test_generate_key_outputs_valid_fernet_key(app):
    key = app.test_cli_runner().invoke(args=["preventvital", "generate-key"]).output.strip()
    Fernet(key.encode())
