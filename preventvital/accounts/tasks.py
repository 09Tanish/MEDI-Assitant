"""
Account work that must not be visible in the answer (audit finding AUD-06-006).

"Is there an account for this address?" is only looked up here, after the request has been answered, together with the
mail that follows from it. The request itself does the same work for every address, so neither the text nor the time of
the answer tells a visitor who uses this service.

One thread per process and a bounded queue: a flood cannot use unlimited memory or open unlimited mail connections.
Mail still waiting when the process ends normally is sent first. After a crash it is lost; the person can ask again.
"""
from __future__ import annotations

import atexit
import logging
import queue
import threading
import time

from flask import Flask

from ..core import audit

log = logging.getLogger("preventvital.security")
RETRY_AFTER = (0, 2, 10)        # seconds before each attempt to hand a message to the mail server


class AccountTasks:
    def __init__(self, app: Flask, *, inline: bool, size: int = 200) -> None:
        self._app, self._inline = app, inline
        self._queue: queue.Queue = queue.Queue(maxsize=size)
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def submit(self, fn, *args) -> None:
        """Never raises and never waits: the caller's answer may not depend on what happens here."""
        if self._inline:
            self._run(fn, args)
            return
        try:
            self._queue.put_nowait((fn, args))
        except queue.Full:
            log.error("security.alert account_tasks_full")
            return
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._work, name="account-tasks", daemon=True)
                self._thread.start()
                atexit.register(self.wait, 10.0)

    def wait(self, timeout: float = 10.0) -> bool:
        """Until everything submitted so far is done. True if it was in time."""
        end = time.monotonic() + timeout
        while self._queue.unfinished_tasks and time.monotonic() < end:
            time.sleep(0.01)
        return not self._queue.unfinished_tasks

    def _work(self) -> None:
        while True:
            fn, args = self._queue.get()
            try:
                self._run(fn, args)
            finally:
                self._queue.task_done()

    def _run(self, fn, args) -> None:
        try:
            with self._app.app_context():
                fn(*args)
        except Exception as exc:  # noqa: BLE001 - only the kind of error is logged: it can hold an address or a link
            log.error("security.alert account_task_failed %s %s", fn.__name__, type(exc).__name__)

    def deliver(self, to: str, subject: str, body: str) -> bool:
        """Hand a message to the mail server. Runs inside a task."""
        mailer = self._app.extensions["preventvital"].mailer
        for pause in (0,) if self._inline else RETRY_AFTER:
            time.sleep(pause)
            try:
                mailer.send(to, subject, body)
                return True
            except Exception as exc:  # noqa: BLE001
                reason = type(exc).__name__
                log.warning("account mail was not accepted by the mail server: %s", reason)
        audit.record("account.mail", "failure", details={"reason": reason})
        return False
