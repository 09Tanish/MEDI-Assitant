"""Phase 24 (SEC-06): a report that crashes, hangs or exhausts memory cannot stop report reading."""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time

import pytest

from preventvital.labs import jobs

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX process control")


def _run(code: str, timeout=20):
    return subprocess.run([sys.executable, "-c", textwrap.dedent(code)], timeout=timeout, capture_output=True,
                          env={**os.environ, "PYTHONPATH": os.getcwd()})


def test_supervisor_restarts_a_crashed_worker_and_stops_on_clean_exit(tmp_path):
    marker = tmp_path / "runs"
    code = (f"import os,signal; p={str(marker)!r}; n=len(open(p).read()) if os.path.exists(p) else 0; "
            "open(p,'a').write('x'); os.kill(os.getpid(), signal.SIGSEGV) if n < 2 else None")
    n = jobs.supervise([sys.executable, "-c", code], should_stop=lambda: False, backoff=(0.05,))
    assert n == 2 and marker.read_text() == "xxx"


def test_supervisor_ends_programs_the_worker_left_behind(tmp_path):
    pid_file = tmp_path / "pid"
    code = (f"import subprocess,os; c=subprocess.Popen(['sleep','60']); open({str(pid_file)!r},'w').write(str(c.pid)); "
            "os._exit(3)")
    jobs.supervise([sys.executable, "-c", code], should_stop=lambda: False, max_restarts=1, backoff=(0.05,))
    pid = int(pid_file.read_text())
    for _ in range(50):
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if not state or state.startswith("Z"):
            return
        time.sleep(0.1)
    pytest.fail("the left-over program is still running")


def test_supervisor_stops_when_asked():
    t0 = time.monotonic()
    jobs.supervise([sys.executable, "-c", "import time; time.sleep(60)"],
                   should_stop=lambda: time.monotonic() - t0 > 1)
    assert time.monotonic() - t0 < 10


def test_hard_deadline_ends_a_process_stuck_in_native_code():
    """An uninterruptible C call (here a catastrophic regular expression) ignores Python-level deadlines."""
    r = _run("""
        import re
        from preventvital.labs import jobs
        jobs.LEASE_MARGIN_SECONDS = 0
        jobs._hard_deadline({"LAB_WORKER_HARD_KILL": True, "LAB_PROCESS_DEADLINE_SECONDS": 1}, on=True)
        re.match(r"(a+)+$", "a" * 60 + "b")
    """)
    assert r.returncode == -14


def test_hard_deadline_is_cleared_and_off_by_default():
    r = _run("""
        import time
        from preventvital.labs import jobs
        jobs.LEASE_MARGIN_SECONDS = 0
        on = {"LAB_WORKER_HARD_KILL": True, "LAB_PROCESS_DEADLINE_SECONDS": 1}
        jobs._hard_deadline(on, on=True); jobs._hard_deadline(on, on=False)
        jobs._hard_deadline({"LAB_PROCESS_DEADLINE_SECONDS": 1}, on=True)
        time.sleep(1.5)
    """)
    assert r.returncode == 0, r.stderr


def test_production_limits_worker_memory_and_database_waits():
    from preventvital.config import ProductionConfig
    assert ProductionConfig.LAB_WORKER_MEMORY_MB > 0 and ProductionConfig.DB_STATEMENT_TIMEOUT_MS > 0
