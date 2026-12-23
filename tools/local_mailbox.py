#!/usr/bin/env python3
"""
A mail server for tests on this machine only (audit package 2). It accepts every message, delivers nothing and keeps the
text, so that password recovery can be tested from the sent e-mail to the sign-in without a real mail service.
Standard library only.

    python3 tools/local_mailbox.py --port 2525 --dir /tmp/mail      # writes one JSON file per message, until stopped
"""
from __future__ import annotations

import argparse
import json
import socketserver
import ssl
import threading
import time
from email import message_from_bytes, policy
from pathlib import Path
from urllib.parse import unquote


def mailed_token(directory: str, email: str, timeout: float = 30.0) -> str:
    """The token of the newest message to this address, from the files that a running mailbox writes."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for path in sorted(Path(directory).glob("*.json"), reverse=True):
            item = json.loads(path.read_text())
            if email in item["to"] and "#token=" in item["body"]:
                return unquote(item["body"].split("#token=")[1].split()[0])
        time.sleep(0.1)
    raise TimeoutError("no message with a link arrived")


class _Handler(socketserver.StreamRequestHandler):
    def _say(self, text: str) -> None:
        self.wfile.write(text.encode() + b"\r\n")

    def handle(self) -> None:
        box: Mailbox = self.server.box          # type: ignore[attr-defined]
        rcpt: list[str] = []
        self._say("220 local-mailbox (nothing is delivered)")
        while line := self.rfile.readline(2048):
            verb = line.decode("latin-1").strip()
            cmd = verb.upper()
            if cmd.startswith("EHLO"):
                self._say("250-local-mailbox")
                self._say("250-STARTTLS" if box.tls and not isinstance(self.connection, ssl.SSLSocket) else "250-8BITMIME")
                self._say("250 SIZE 1000000")
            elif cmd.startswith("STARTTLS") and box.tls:
                self._say("220 go ahead")
                try:
                    self.connection = box.tls.wrap_socket(self.connection, server_side=True)
                except (ssl.SSLError, OSError):
                    return                      # the client did not accept the certificate
                self.rfile, self.wfile = self.connection.makefile("rb"), self.connection.makefile("wb", 0)
            elif cmd.startswith("RCPT TO:"):
                rcpt.append(verb[8:].strip().strip("<>"))
                self._say("250 ok")
            elif cmd == "DATA":
                self._say("354 end with a dot")
                data = b""
                while (part := self.rfile.readline(65536)) not in (b".\r\n", b""):
                    data += part[1:] if part.startswith(b"..") else part
                if box.delay:
                    time.sleep(box.delay)
                box.store(rcpt, data, isinstance(self.connection, ssl.SSLSocket))
                rcpt = []
                self._say("250 stored")
            elif cmd == "QUIT":
                self._say("221 bye")
                return
            else:
                self._say("250 ok")


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class Mailbox:
    """`with Mailbox() as box:` then `box.port`, `box.messages`, `box.wait(n)`. `tls` is a server-side SSLContext."""

    def __init__(self, port: int = 0, directory: str | None = None, tls: ssl.SSLContext | None = None,
                 delay: float = 0.0) -> None:
        self.messages: list[dict] = []
        self.tls, self.delay = tls, delay
        self.directory = Path(directory) if directory else None
        if self.directory:
            self.directory.mkdir(parents=True, exist_ok=True)
        self._changed = threading.Condition()
        self._server = _Server(("127.0.0.1", port), _Handler)
        self._server.box = self                 # type: ignore[attr-defined]
        self.port = self._server.server_address[1]

    def store(self, rcpt: list[str], data: bytes, encrypted: bool) -> None:
        msg = message_from_bytes(data, policy=policy.default)
        item = {"to": rcpt, "subject": str(msg["Subject"]), "body": msg.get_content(), "encrypted": encrypted}
        with self._changed:
            self.messages.append(item)
            if self.directory:
                name = self.directory / f"{len(self.messages):04d}.json"
                name.with_suffix(".tmp").write_text(json.dumps(item))
                name.with_suffix(".tmp").rename(name)
            self._changed.notify_all()

    def wait(self, count: int, timeout: float = 10.0) -> list[dict]:
        with self._changed:
            if not self._changed.wait_for(lambda: len(self.messages) >= count, timeout):
                raise TimeoutError(f"{len(self.messages)} of {count} messages arrived")
            return list(self.messages)

    def __enter__(self) -> "Mailbox":
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *_exc) -> None:
        self._server.shutdown()
        self._server.server_close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=2525)
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    with Mailbox(args.port, args.dir) as mailbox:
        print(f"local mailbox on 127.0.0.1:{mailbox.port}", flush=True)
        while True:
            time.sleep(3600)
