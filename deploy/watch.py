#!/usr/bin/env python3
"""
Watches PreventVital and tells a person when something is wrong (audit finding AUD-07-004). Standard library only.

    python deploy/watch.py            watch until stopped
    python deploy/watch.py --test     send one test alert and end; exit code 1 when nobody could be reached

Run it on another computer than the service when possible: a watcher that stops together with the service reports nothing.
For the same reason it calls PREVENTVITAL_HEARTBEAT_URL after each round, so that an outside service can notice its silence.

  PREVENTVITAL_WATCH_URLS           addresses of the instances, separated by commas (default: http://127.0.0.1:$PORT)
  PREVENTVITAL_METRICS_TOKEN        also read /api/metrics: errors, slow answers and the alerts of the application
  PREVENTVITAL_ALERT_WEBHOOK_URL    receives each alert as JSON (with a `text` field, which chat programs show)
  PREVENTVITAL_ALERT_WEBHOOK_TOKEN  sent as `Authorization: Bearer …`
  PREVENTVITAL_ALERT_EMAIL          receives each alert as mail, with the PREVENTVITAL_SMTP_* settings
  PREVENTVITAL_WATCH_SECONDS        time between two rounds (default 30)

An alert is sent when a problem was seen in two rounds in a row, again every four hours while it lasts, and once when it is
over. An alert that could not be delivered is tried again in the next round. Alerts hold a code, a fixed sentence and the
address of the instance: no person, record or question. The limits below are starting points of the developer [SPEC].
"""
from __future__ import annotations

import json
import os
import re
import signal
import smtplib
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from email.message import EmailMessage

CONFIRM = 2                     # rounds
REPEAT = 4 * 3600               # seconds
TIMEOUT = 10
MAX_ERROR_SHARE, MIN_ERRORS = 0.05, 3
MAX_SLOW_SHARE, SLOW, MIN_REQUESTS = 0.05, 2.5, 20
_BUCKET = re.compile(r'^preventvital_request_seconds_bucket\{(.*)\} (\d+)$', re.M)
_ALERT = re.compile(r'^preventvital_alert\{code="([\w-]+)",severity="(\w+)"\} 1$', re.M)

TEXT = {
    "unreachable": "The service does not answer.",
    "not_ready": "The service answers but cannot serve patients.",
    "many_errors": "Many requests end with a server error.",
    "slow_answers": "Many answers take longer than 2.5 seconds.",
    "metrics_unreadable": "The numbers of the service cannot be read. Check the access token.",
    "database_down": "The service has lost its database.",
    "test": "This is a test of the alert path. Nothing is wrong.",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None                         # the access token goes to the address of the operator and nowhere else


_open = urllib.request.build_opener(_NoRedirect).open


def get(url: str, token: str | None = None) -> tuple[int, str]:
    # An instance is asked directly, behind the server that ends HTTPS. In production it would otherwise answer with a
    # redirect to https. It believes this header when PREVENTVITAL_TRUSTED_PROXY_COUNT is 1 or more.
    req = urllib.request.Request(url, headers={"X-Forwarded-Proto": "https",
                                               **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with _open(req, timeout=TIMEOUT) as r:
            return r.status, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, exc.read(100_000).decode("utf-8", "replace")
    except (OSError, ValueError):
        return 0, ""


def traffic(metrics: str) -> dict[str, int]:
    """Requests since the start of the process: all, with a server error, slow. Report uploads may take longer."""
    out = {"all": 0, "errors": 0, "timed": 0, "fast": 0}
    for labels, n in _BUCKET.findall(metrics):
        field = dict(re.findall(r'(\w+)="([^"]*)"', labels))
        if field.get("le") == "+Inf":
            out["all"] += int(n)
            out["errors"] += int(n) if field["status"] == "5xx" else 0
        if "/labs/reports" not in field["route"] and field.get("le") in ("+Inf", str(SLOW)):
            out["timed" if field["le"] == "+Inf" else "fast"] += int(n)
    return out


class Watcher:
    def __init__(self, urls: list[str], deliver: Callable[[dict], bool], token: str | None = None,
                 clock: Callable[[], float] = time.time) -> None:
        self.urls, self.deliver, self.token, self.clock = urls, deliver, token, clock
        self.before: dict[str, dict[str, int]] = {}
        self.open: dict[tuple[str, str], dict] = {}

    def look(self, url: str) -> dict[tuple[str, str], tuple[str, str]]:
        """Problems seen now: {(instance, code): (severity, text)}. The instance is empty for the whole installation."""
        code, body = get(f"{url}/api/ready")
        if code == 0:
            return {(url, "unreachable"): ("error", TEXT["unreachable"])}
        found = {}
        if code != 200:
            try:
                checks = json.loads(body)["checks"]
                why = sorted({c["code"] for c in checks.values() if re.fullmatch(r"\w{1,40}", c.get("code") or "")})
            except (ValueError, KeyError, TypeError, AttributeError):
                why = []
            found[url, "not_ready"] = ("error", TEXT["not_ready"] + (f" Reason: {', '.join(why)}." if why else ""))
        if self.token:
            code, body = get(f"{url}/api/metrics", self.token)
            if code != 200:
                found[url, "metrics_unreadable"] = ("warning", TEXT["metrics_unreadable"])
                return found
            for name, severity in _ALERT.findall(body):
                found["", name] = (severity, "The application reports: " + name.replace("_", " ") + ".")
            if "\npreventvital_database_up 0" in body:
                found[url, "database_down"] = ("error", TEXT["database_down"])
            now, last = traffic(body), self.before.get(url)
            self.before[url] = now
            if last and now["all"] >= last["all"]:          # smaller numbers: the process was restarted
                d = {k: now[k] - last[k] for k in now}
                if d["errors"] >= MIN_ERRORS and d["errors"] > MAX_ERROR_SHARE * d["all"]:
                    found[url, "many_errors"] = ("error", TEXT["many_errors"])
                if d["timed"] >= MIN_REQUESTS and d["timed"] - d["fast"] > MAX_SLOW_SHARE * d["timed"]:
                    found[url, "slow_answers"] = ("warning", TEXT["slow_answers"])
        return found

    def _send(self, key: tuple[str, str], state: dict, status: str) -> bool:
        return self.deliver(message(key[1], state["severity"], state["text"], status, key[0], state["since"], self.clock()))

    def round(self) -> None:
        found: dict[tuple[str, str], tuple[str, str]] = {}
        for url in self.urls:
            found |= self.look(url)
        now = self.clock()
        for key, (severity, text) in found.items():
            state = self.open.setdefault(key, {"since": now, "seen": 0, "sent": None})
            state.update(seen=state["seen"] + 1, clear=0, severity=severity, text=text)
            if state["seen"] >= CONFIRM and (state["sent"] is None or now - state["sent"] >= REPEAT):
                if self._send(key, state, "firing"):
                    state["sent"] = now
        for key in [k for k in self.open if k not in found]:
            state = self.open[key]
            state["clear"] = state.get("clear", 0) + 1
            if state["sent"] is None:
                del self.open[key]                          # seen once, never reported
            elif state["clear"] >= CONFIRM and self._send(key, state, "resolved"):
                del self.open[key]


def message(code: str, severity: str, text: str, status: str, instance: str, since: float, now: float) -> dict:
    stamp = [time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)) for t in (since, now)]
    head = "OVER" if status == "resolved" else severity.upper()
    return {"service": "preventvital", "status": status, "severity": severity, "code": code, "instance": instance or None,
            "since": stamp[0], "sent_at": stamp[1],
            "text": f"PreventVital {head}: {text}" + (f" ({instance})" if instance else "") + f" Since {stamp[0]}."}


# --------------------------------------------------------------------------- delivery
def webhook(url: str, token: str | None) -> Callable[[dict], None]:
    def send(alert: dict) -> None:
        req = urllib.request.Request(url, method="POST", data=json.dumps(alert).encode(), headers={
            "Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
        with urllib.request.urlopen(req, timeout=TIMEOUT):  # nosec B310 - the address comes from the operator
            pass
    return send


def mail(to: str, env: dict) -> Callable[[dict], None]:
    host, port = env["PREVENTVITAL_SMTP_HOST"], int(env.get("PREVENTVITAL_SMTP_PORT", "587"))
    security, user = env.get("PREVENTVITAL_SMTP_SECURITY", "starttls"), env.get("PREVENTVITAL_SMTP_USER")

    def send(alert: dict) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = env["PREVENTVITAL_SMTP_FROM"], to, alert["text"][:120]
        msg.set_content(alert["text"] + "\n\nWhat to do: docs/operations/INCIDENT_RESPONSE.md\n")
        context = ssl.create_default_context()
        with (smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context) if security == "tls"
              else smtplib.SMTP(host, port, timeout=TIMEOUT)) as smtp:
            if security == "starttls":
                smtp.starttls(context=context)
            if user:
                smtp.login(user, env.get("PREVENTVITAL_SMTP_PASSWORD", ""))
            smtp.send_message(msg)
    return send


def delivery(channels: list[Callable[[dict], None]]) -> Callable[[dict], bool]:
    """Every alert goes to the log and to every channel. True when at least one person could be reached."""
    def deliver(alert: dict) -> bool:
        print(json.dumps({"logger": "preventvital.watch", **alert}), file=sys.stderr, flush=True)
        reached = not channels                              # without a channel the platform log is the only receiver
        for send in channels:
            try:
                send(alert)
                reached = True
            except (OSError, smtplib.SMTPException, ValueError) as exc:
                print(f"watch: an alert could not be delivered ({type(exc).__name__})", file=sys.stderr, flush=True)
        return reached
    return deliver


def settings(env: dict) -> dict:
    env = dict(env)
    for name in ("PREVENTVITAL_METRICS_TOKEN", "PREVENTVITAL_ALERT_WEBHOOK_TOKEN", "PREVENTVITAL_SMTP_PASSWORD"):
        if env.get(name + "_FILE"):
            with open(env[name + "_FILE"], encoding="utf-8") as fh:
                env[name] = fh.read().strip()
    channels = []
    if env.get("PREVENTVITAL_ALERT_WEBHOOK_URL"):
        channels.append(webhook(env["PREVENTVITAL_ALERT_WEBHOOK_URL"], env.get("PREVENTVITAL_ALERT_WEBHOOK_TOKEN")))
    if env.get("PREVENTVITAL_ALERT_EMAIL"):
        channels.append(mail(env["PREVENTVITAL_ALERT_EMAIL"], env))
    urls = env.get("PREVENTVITAL_WATCH_URLS") or f"http://127.0.0.1:{env.get('PORT', '8000')}"
    return {"urls": [u.strip().rstrip("/") for u in urls.split(",") if u.strip()], "channels": channels,
            "token": env.get("PREVENTVITAL_METRICS_TOKEN"), "heartbeat": env.get("PREVENTVITAL_HEARTBEAT_URL"),
            "every": max(1.0, float(env.get("PREVENTVITAL_WATCH_SECONDS", "30")))}


def main(argv: list[str]) -> int:
    cfg = settings(dict(os.environ))
    deliver = delivery(cfg["channels"])
    if not cfg["channels"]:
        print("watch: no webhook and no mail address is set: alerts reach only this log", file=sys.stderr, flush=True)
    if "--test" in argv:
        now = time.time()
        return 0 if deliver(message("test", "info", TEXT["test"], "firing", "", now, now)) and cfg["channels"] else 1
    stop = {"flag": False}
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.update(flag=True))
    watcher = Watcher(cfg["urls"], deliver, cfg["token"])
    end = time.monotonic() + cfg["every"]                   # the service may still be starting
    while not stop["flag"]:
        if time.monotonic() >= end:
            end = time.monotonic() + cfg["every"]
            watcher.round()
            if cfg["heartbeat"]:
                get(cfg["heartbeat"])
        time.sleep(0.2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
