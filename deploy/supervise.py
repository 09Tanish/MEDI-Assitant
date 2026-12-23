#!/usr/bin/env python3
"""
Small process supervisor for the container (Phase 24). Standard library only: importing the application here would cost
about 260 MB of memory for a process that only waits.

    python deploy/supervise.py -- COMMAND...                 restart COMMAND when it crashes, hangs or is killed
    python deploy/supervise.py --every 3600 -- COMMAND...    run COMMAND now and then every 3600 seconds
"""
from __future__ import annotations

import os
import signal
import subprocess   # nosec B404 - the command comes from deploy/entrypoint.sh, never from input
import sys
import time


def supervise(command: list[str], *, should_stop, max_restarts: int | None = None, backoff=(1, 2, 5, 15, 30)) -> int:
    """Run the worker as a child process and restart it when it dies (crash in a parser, memory limit, hard deadline).
    The child has its own process group, so an OCR program it left behind is ended too. Returns the restart count."""
    restarts = 0
    while not should_stop():
        started = time.monotonic()
        child = subprocess.Popen(command, start_new_session=True)   # nosec B603
        while child.poll() is None:
            if should_stop():
                child.terminate()       # finishes the current document
                try:
                    child.wait(timeout=25)
                except subprocess.TimeoutExpired:
                    pass
                break
            time.sleep(0.2)
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        code = child.wait()
        if should_stop() or code == 0:
            break
        restarts += 1
        print(f"supervisor: the program ended unexpectedly (exit {code}); restart {restarts}", file=sys.stderr, flush=True)
        if max_restarts is not None and restarts >= max_restarts:
            break
        if time.monotonic() - started > 60:
            quick = 0
        else:
            quick = min(restarts, len(backoff)) - 1
        end = time.monotonic() + backoff[max(quick, 0)]
        while time.monotonic() < end and not should_stop():
            time.sleep(0.1)
    return restarts


def repeat(command: list[str], seconds: int, *, should_stop) -> None:
    """Run the command regularly. Its exit code and output go to the platform log; one failure does not end the schedule."""
    while not should_stop():
        code = subprocess.call(command)   # nosec B603
        if code:
            print(f"supervisor: the scheduled command failed (exit {code})", file=sys.stderr, flush=True)
        end = time.monotonic() + seconds
        while time.monotonic() < end and not should_stop():
            time.sleep(0.5)


def main(argv: list[str]) -> int:
    split = argv.index("--")
    options, command = argv[:split], argv[split + 1:]
    stop = {"flag": False}
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.update(flag=True))
    if options[:1] == ["--every"]:
        repeat(command, int(options[1]), should_stop=lambda: stop["flag"])
    else:
        supervise(command, should_stop=lambda: stop["flag"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
