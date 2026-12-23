"""One place for an application in PRODUCTION mode in tests. Synthetic keys; mail stays in memory; no network."""
from __future__ import annotations

ENV = {
    "MEDIBOT_SECRET_KEY": "synthetic-production-like-session-key-000000",
    "PREVENTVITAL_DATA_KEYS": "synthetic-production-like-key-material-000000",
    "PREVENTVITAL_ALLOW_SQLITE": "1",
    "PREVENTVITAL_SMTP_HOST": "127.0.0.1",
    "PREVENTVITAL_SMTP_SECURITY": "local",
    "PREVENTVITAL_SMTP_FROM": "no-reply@example.test",
    "PREVENTVITAL_PUBLIC_BASE_URL": "https://preventvital.example.test",
}


def set_env(monkeypatch, **more) -> None:
    for name, value in {**ENV, **more}.items():
        monkeypatch.setenv(name, value)


def production_app(db_path, **overrides):
    """Call set_env first. Every production rule applies; only the last step of sending mail is replaced."""
    from app import create_app
    from preventvital.accounts.mailer import MemoryMailer
    app = create_app(db_path=str(db_path), env="production",
                     overrides={"AUTO_MIGRATE": True, "ACCOUNT_TASKS_INLINE": True, **overrides})
    app.extensions["preventvital"].mailer = MemoryMailer()
    return app


def production_cfg(**extra) -> dict:
    """A hand-made production configuration for tests of one rule in validate_config. Call set_env first."""
    return {"ENV_NAME": "production", "DATA_KEYS": [ENV["PREVENTVITAL_DATA_KEYS"]], "DATABASE_URL": "postgresql://u@h/db",
            "ALLOW_SQLITE": False, "KNOWLEDGE_LLM_PROVIDER": "none", "MAIL_TRANSPORT": "smtp", "TRUSTED_PROXY_COUNT": 1,
            "PUBLIC_BASE_URL": ENV["PREVENTVITAL_PUBLIC_BASE_URL"], **extra}
