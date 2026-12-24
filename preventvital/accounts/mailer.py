"""
Outbound mail for account messages (registration, password reset, security notices).

Transports (PREVENTVITAL_MAIL_TRANSPORT):
  none    - nothing is sent; a warning is logged (no token). Refused in production: nobody could register or recover.
  console - development: the message is printed to stderr.
  memory  - tests: messages are kept in `outbox`.
  smtp    - PREVENTVITAL_SMTP_HOST / _PORT / _USER / _PASSWORD / _FROM. PREVENTVITAL_SMTP_SECURITY is
            starttls (default), tls (encrypted from the first byte, usually port 465) or local (no encryption, accepted
            only for a mail server on this machine). The server's certificate is always checked: these messages contain
            links that open an account.
"""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage

from ..core.errors import ConfigError

log = logging.getLogger(__name__)


class Mailer:
    def send(self, to: str, subject: str, body: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class NullMailer(Mailer):
    def send(self, to, subject, body):
        log.warning("Account email '%s' not sent: no mail transport is configured.", subject)


class ConsoleMailer(Mailer):
    def send(self, to, subject, body):
        print(f"\n--- DEVELOPMENT EMAIL (not sent) ---\nTo: {to}\nSubject: {subject}\n\n{body}\n---\n",
              file=sys.stderr)


class MemoryMailer(Mailer):
    def __init__(self) -> None:
        self.outbox: list[dict] = []

    def send(self, to, subject, body):
        self.outbox.append({"to": to, "subject": subject, "body": body})


SMTP_SECURITY = ("starttls", "tls", "local")
LOOPBACK = ("127.0.0.1", "localhost", "::1")


def smtp_problems() -> list[str]:
    """What is wrong with the mail settings, by name and never by value."""
    env, problems = os.environ.get, []
    for name in ("PREVENTVITAL_SMTP_HOST", "PREVENTVITAL_SMTP_FROM"):
        if not env(name):
            problems.append(f"{name} must be set (outgoing account mail)")
    if not env("PREVENTVITAL_SMTP_PORT", "587").isdigit():
        problems.append("PREVENTVITAL_SMTP_PORT must be a number")
    security = env("PREVENTVITAL_SMTP_SECURITY", "starttls")
    if security not in SMTP_SECURITY:
        problems.append("PREVENTVITAL_SMTP_SECURITY must be starttls, tls or local")
    elif security == "local" and env("PREVENTVITAL_SMTP_HOST") not in LOOPBACK:
        problems.append("PREVENTVITAL_SMTP_SECURITY=local is accepted only for a mail server on this machine")
    if bool(env("PREVENTVITAL_SMTP_USER")) != bool(env("PREVENTVITAL_SMTP_PASSWORD")):
        problems.append("PREVENTVITAL_SMTP_USER and PREVENTVITAL_SMTP_PASSWORD must be set together")
    return problems


class SMTPMailer(Mailer):
    def __init__(self) -> None:
        problems = smtp_problems()
        if problems:
            raise ConfigError("Mail settings: " + "; ".join(problems))
        self.host = os.environ["PREVENTVITAL_SMTP_HOST"]
        self.port = int(os.environ.get("PREVENTVITAL_SMTP_PORT", "587"))
        self.user = os.environ.get("PREVENTVITAL_SMTP_USER")
        self.password = os.environ.get("PREVENTVITAL_SMTP_PASSWORD")
        self.sender = os.environ["PREVENTVITAL_SMTP_FROM"]
        self.security = os.environ.get("PREVENTVITAL_SMTP_SECURITY", "starttls")

    def send(self, to, subject, body):
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, to, subject
        msg.set_content(body)
        if self.security == "tls":
            smtp = smtplib.SMTP_SSL(self.host, self.port, timeout=20, context=ssl.create_default_context())
        else:
            smtp = smtplib.SMTP(self.host, self.port, timeout=20)
        with smtp:
            if self.security == "starttls":
                # without a context smtplib accepts any certificate, also one of somebody in between
                smtp.starttls(context=ssl.create_default_context())
            if self.user:
                smtp.login(self.user, self.password or "")
            smtp.send_message(msg)


def build_mailer(transport: str) -> Mailer:
    return {"none": NullMailer, "console": ConsoleMailer, "memory": MemoryMailer, "smtp": SMTPMailer}[transport]()
