"""
Outbound mail for account messages (password reset).

Transports (PREVENTVITAL_MAIL_TRANSPORT):
  none    - production default: nothing is sent; a warning is logged (no token).
  console - development: the message is printed to stderr.
  memory  - tests: messages are kept in `outbox`.
  smtp    - PREVENTVITAL_SMTP_HOST / _PORT / _USER / _PASSWORD / _FROM, STARTTLS.
"""
from __future__ import annotations

import logging
import os
import smtplib
import sys
from email.message import EmailMessage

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


class SMTPMailer(Mailer):
    def __init__(self) -> None:
        self.host = os.environ["PREVENTVITAL_SMTP_HOST"]
        self.port = int(os.environ.get("PREVENTVITAL_SMTP_PORT", "587"))
        self.user = os.environ.get("PREVENTVITAL_SMTP_USER")
        self.password = os.environ.get("PREVENTVITAL_SMTP_PASSWORD")
        self.sender = os.environ["PREVENTVITAL_SMTP_FROM"]

    def send(self, to, subject, body):
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.sender, to, subject
        msg.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=20) as smtp:
            smtp.starttls()
            if self.user:
                smtp.login(self.user, self.password or "")
            smtp.send_message(msg)


def build_mailer(transport: str) -> Mailer:
    return {"none": NullMailer, "console": ConsoleMailer, "memory": MemoryMailer, "smtp": SMTPMailer}[transport]()
