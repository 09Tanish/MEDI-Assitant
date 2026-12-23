#!/usr/bin/env python3
"""
Phase 24: against a running, isolated test deployment, register a synthetic person, upload a synthetic report and wait
until the queued worker has read it. Standard library only. Refuses any host except this machine.

    python3 tools/container_smoke.py http://localhost:8000 <folder of tools/local_mailbox.py>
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


def main(base: str, mail_dir: str) -> int:
    if urlsplit(base).hostname not in ("localhost", "127.0.0.1"):
        print("refused: local test deployments only")
        return 2
    cookies: dict[str, str] = {}

    def call(method, path, body=None, token=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {"X-Forwarded-Proto": "https", "Content-Type": ctype}
        if token:
            headers |= {"X-CSRF-Token": token, "Origin": base.replace("http:", "https:"),
                        "Referer": base.replace("http:", "https:") + "/"}
        if cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers)   # nosec B310
        try:
            resp = urllib.request.urlopen(req, timeout=30)                                      # nosec B310
        except urllib.error.HTTPError as exc:
            print(method, path, exc.code, exc.read()[:300])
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
    status, up = call("POST", "/api/v1/labs/reports", token=csrf(), raw=body, ctype=f"multipart/form-data; boundary={b}")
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
    raise SystemExit(main(sys.argv[1].rstrip("/"), sys.argv[2]))
