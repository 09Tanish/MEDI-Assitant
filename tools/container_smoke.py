#!/usr/bin/env python3
"""
Phase 24: against a running, isolated test deployment, register a synthetic person, upload a synthetic report and wait
until the queued worker has read it. Standard library only. Refuses any host except this machine.

    python3 tools/container_smoke.py http://localhost:8001 <folder of tools/local_mailbox.py>
    python3 tools/container_smoke.py http://localhost:8000 <folder> --locked

With --locked the server runs in production without any approval: the same upload must be refused and nothing stored, while
emergency help, own records, the export and deletion still work (RB-3, CHG-2026-046).
"""
from __future__ import annotations

import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_mailbox import mailed_token  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "samples/lab_reports/report_text_basic.pdf"


def main(base: str, mail_dir: str, locked: bool = False) -> int:
    if urlsplit(base).hostname not in ("localhost", "127.0.0.1"):
        print("refused: local test deployments only")
        return 2
    cookies: dict[str, str] = {}

    def call(method, path, body=None, token=None, raw=None, ctype="application/json", refused=False):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        origin = base.replace("http:", "https:") if locked else base       # production stands behind a proxy with HTTPS
        headers = {"Content-Type": ctype} | ({"X-Forwarded-Proto": "https"} if locked else {})
        if token:
            headers |= {"X-CSRF-Token": token, "Origin": origin, "Referer": origin + "/"}
        if cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers)   # nosec B310
        try:
            resp = urllib.request.urlopen(req, timeout=30)                                      # nosec B310
        except urllib.error.HTTPError as exc:
            answer = exc.read()
            if refused:
                return exc.code, json.loads(answer)
            print(method, path, exc.code, answer[:300])
            raise SystemExit(1) from None
        # The Secure cookies would not be sent back over plain HTTP by a cookie jar; TLS ends at the proxy in real use.
        for c in resp.headers.get_all("Set-Cookie") or []:
            k, v = c.split(";", 1)[0].split("=", 1)
            cookies[k] = v
        return resp.status, json.loads(resp.read() or b"{}")

    def csrf():
        return call("GET", "/api/v1/auth/csrf")[1]["csrf_token"]

    password = secrets.token_urlsafe(18)
    email = f"smoke-{secrets.token_hex(4)}@example.test"
    call("POST", "/api/v1/auth/register", {"email": email}, csrf())
    call("POST", "/api/v1/auth/register/confirm", {"token": mailed_token(mail_dir, email), "password": password}, csrf())
    print("account created with the mailed link")
    for purpose in ("health_data_storage", "lab_report_processing"):
        notice = next(p for p in call("GET", "/api/v1/consents/purposes")[1]["purposes"] if p["purpose"] == purpose)
        call("POST", "/api/v1/me/consents", {"purpose": purpose, "notice_version": notice["notice_version"],
                                             "granted": True}, csrf())
    b = secrets.token_hex(16)
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="synthetic.pdf"\r\n'
            "Content-Type: application/pdf\r\n\r\n").encode() + SAMPLE.read_bytes() + f"\r\n--{b}--\r\n".encode()
    status, up = call("POST", "/api/v1/labs/reports", token=csrf(), raw=body, ctype=f"multipart/form-data; boundary={b}", refused=locked)
    if locked:
        code = (up.get("error") or up).get("code") if isinstance(up.get("error"), dict) else up.get("code")
        stored = call("GET", "/api/v1/labs/reports")[1]["reports"]
        vita = call("POST", "/api/v1/vita/messages", {"message": "I have crushing chest pain"}, csrf())[1]
        export = call("POST", "/api/v1/me/export", {"password": password}, csrf())[0]
        gone = call("POST", "/api/v1/me/deletion-requests", {"password": password, "confirm": "DELETE MY ACCOUNT"}, csrf())[0]
        found = {"upload": (status, code), "stored": len(stored), "emergency_help": "112" in json.dumps(vita), "export": export, "deletion": gone}
        print(found)
        return 0 if found == {"upload": (403, "capability_not_released"), "stored": 0, "emergency_help": True, "export": 200, "deletion": 202} else 1
    rid, t0 = up["report"]["id"], time.monotonic()
    print("upload", status, up["report"]["status"])
    while time.monotonic() - t0 < 120:
        state = call("GET", f"/api/v1/labs/reports/{rid}")[1]["report"]["status"]
        if state not in ("uploaded", "processing"):
            print(f"worker finished: {state} after {time.monotonic() - t0:.1f} s")
            return 0 if state == "review_required" else 1
        time.sleep(1)
    print("the report was never read")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1].rstrip("/"), sys.argv[2], "--locked" in sys.argv[3:]))
