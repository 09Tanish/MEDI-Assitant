"""
The whole recovery with real processes and clocks (Phase 17, DR-02): backup, changes afterwards, loss of the server, restore
into a new database, the locked service, the steps of docs/operations/DISASTER_RECOVERY_RUNBOOK.md, and opening again.

    PREVENTVITAL_TEST_POSTGRES_URL=... python tools/recovery_drill.py --people 20 --knowledge FILE --out result.json

Synthetic people only, local PostgreSQL only, databases of its own that are dropped afterwards. The times are those of this
machine without the time that people need to notice, to decide and to read the lists. They say nothing about a real host.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import secrets
import signal
import subprocess  # nosec B404 - fixed commands of this repository, no shell
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from operations_experiment import Balancer, Installation, copy_knowledge, people  # noqa: E402

OLD, NEW = 5091, 5092


class Clock:
    def __init__(self) -> None:
        self.rows: dict[str, float] = {}

    def run(self, name: str, fn):
        t = time.monotonic()
        out = fn()
        self.rows[name] = round(time.monotonic() - t, 1)
        return out


def command(env: dict, *args: str, ok: tuple = (0,)) -> str:
    r = subprocess.run([sys.executable, *args], env=env, cwd=ROOT, capture_output=True, text=True)  # nosec B603
    if r.returncode not in ok:
        raise RuntimeError(f"{args[:6]} ended with {r.returncode}: {(r.stderr or r.stdout)[-600:]}")
    return r.stdout


def recovery(env: dict, *args: str, ok: tuple = (0,)) -> str:
    return command(env, "-m", "flask", "--app", "app", "preventvital", "recovery", *args, ok=ok)


def status(port: int, path: str, **kw) -> tuple[int, dict]:
    how = requests.post if "json" in kw else requests.get
    r = how(f"http://127.0.0.1:{port}{path}", timeout=60, headers={"X-Forwarded-Proto": "https"}, **kw)
    return r.status_code, r.json() if "json" in r.headers.get("Content-Type", "") else {}


def answers(port: int) -> dict:
    """What a visitor gets: the emergency, an ordinary question, the sign-in and readiness."""
    code, chat = status(port, "/api/chat", json={"message": "I have crushing chest pain"})
    return {"emergency": code, "emergency_names_112": "112" in json.dumps(chat, ensure_ascii=False),
            "ordinary_question": status(port, "/api/chat", json={"message": "what is diabetes"})[0],
            "sign_in_token": status(port, "/api/v1/auth/csrf")[0], "own_records": status(port, "/api/v1/labs/reports")[0],
            "ready": status(port, "/api/ready")[0], "alive": status(port, "/api/health")[0]}


def drill(url: str, new_url: str, tmp: Path, n: int, knowledge: str | None) -> dict:
    clock, out = Clock(), {}
    inst = Installation(url, tmp, "development", 3600)
    inst.env["PREVENTVITAL_LEDGER_KEY"] = Fernet.generate_key().decode()
    balancer = Balancer([OLD], development=True)
    engine = create_engine(url.replace("postgresql:", "postgresql+psycopg:", 1), isolation_level="AUTOCOMMIT")
    try:
        if knowledge:
            out["knowledge_rows"] = copy_knowledge(knowledge, url)

        def size() -> int:
            with engine.connect() as c:
                return c.execute(text("SELECT pg_database_size(current_database())")).scalar_one()
        before = size()
        clock.run("start_of_the_service", lambda: inst.web(OLD))
        inst.worker()
        crowd = people(inst, balancer.url, n)
        for p in crowd:
            p.upload()
            for _ in range(20):
                p.act()
        out["people"], out["bytes_per_person"] = n, round((size() - before) / n)
        first, second = crowd[:2]
        backups, copies = tmp / "backups", tmp / "ledger-copies"
        flask = ("-m", "flask", "--app", "app", "preventvital", "maintenance")
        command(inst.env, *flask)
        shown = clock.run("backup", lambda: command(inst.env, "tools/backup.py", "create", "--out", str(backups)))
        bundle = str(next(backups.glob("*.pvbak")))
        assert Path(bundle).name in shown
        clock.run("check_of_the_backup", lambda: command(inst.env, "tools/backup.py", "verify", bundle))
        out["backup_bytes"], out["database_bytes"] = Path(bundle).stat().st_size, size()

        # after the backup: a deletion and a withdrawal, then the copy of the list for the other place
        reports = first.call("GET", "/api/v1/labs/reports", "read").json()["reports"]
        token = first.call("GET", "/api/v1/auth/csrf", "csrf").json()["csrf_token"]
        gone = first.call("DELETE", f"/api/v1/labs/reports/{reports[0]['id']}", "write", headers={"X-CSRF-Token": token})
        withdrawn = second.post("/api/v1/me/consents/lab_report_processing/withdraw", "write", {})
        assert gone is not None and gone.ok and withdrawn is not None and withdrawn.ok, (gone, withdrawn)
        clock.run("copy_of_the_ledger", lambda: command(inst.env, "tools/backup.py", "ledger-copy", "--out", str(copies)))
        copy = str(max(copies.glob("*.pvledger")))

        # the loss: processes killed, database and safekeeping of the old server not used any more
        for name in list(inst.procs):
            inst.stop(name, signal.SIGKILL)
        start = time.monotonic()
        (tmp / "safe2").mkdir()
        env = {**inst.env, "DATABASE_URL": new_url, "PREVENTVITAL_SAFEKEEPING_DIR": str(tmp / "safe2"),
               "PREVENTVITAL_KNOWLEDGE_DIR": str(tmp / "k2"), "PREVENTVITAL_SKIP_MIGRATE": "1"}
        clock.run("restore", lambda: command(env, "tools/backup.py", "restore", bundle, "--database-url", new_url,
                                             "--storage-dir", str(tmp / "files2"), "--erasure-ledger", copy))
        inst.env = env

        def begin() -> None:
            inst.start("new", [sys.executable, "-m", "gunicorn", "app:create_app()", "--config", "deploy/gunicorn.conf.py",
                               "--bind", f"127.0.0.1:{NEW}"], PORT=str(NEW))
            for _ in range(450):
                try:
                    if status(NEW, "/api/health")[0] == 200:
                        return
                except requests.RequestException:
                    pass
                time.sleep(0.2)
            raise RuntimeError("the restored service did not start")
        clock.run("start_locked", begin)
        out["while_locked"] = answers(NEW)
        early = subprocess.run([*inst.flask, "recovery", "open", "--by", "Second Person"], env=env, cwd=ROOT,  # nosec B603
                               capture_output=True, text=True)
        out["opening_too_early_refused"] = early.returncode != 0 and "stays closed" in early.stderr
        out["again"] = clock.run("reconcile", lambda: recovery(env, "reconcile", "--erasure-ledger", copy)).split("\n")
        seen = clock.run("check_of_all_conditions", lambda: recovery(env, "status", ok=(1,)))
        for item, code in re.findall(r"^To look at: (\w+)   code: (\w+)$", seen, re.M):
            recovery(env, "confirm", item, "--by", "First Person", "--code", code)
        clock.run("open", lambda: recovery(env, "open", "--by", "Second Person"))
        while status(NEW, "/api/ready")[0] != 200:
            if time.monotonic() - start > 600:
                raise RuntimeError(f"not ready after opening: {status(NEW, '/api/ready')}")
            time.sleep(0.2)
        out["loss_to_open_seconds"] = round(time.monotonic() - start, 1)
        out["after_opening"] = answers(NEW)
        with create_engine(new_url.replace("postgresql:", "postgresql+psycopg:", 1)).connect() as c:
            back = c.execute(text("SELECT (SELECT count(*) FROM lab_reports WHERE id = :i AND (status <> 'deleted' OR storage_key IS NOT NULL))"
                                  " + (SELECT count(*) FROM lab_observations WHERE report_id = :i)"), {"i": reports[0]["id"]})
            out["deleted_report_is_back"] = bool(back.scalar_one())
            out["old_sessions_that_work"] = c.execute(text("SELECT count(*) FROM auth_sessions WHERE revoked_at IS NULL")).scalar_one()
    finally:
        engine.dispose()
        balancer.close()
        inst.close()
    out["seconds"] = clock.rows
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--people", type=int, default=10)
    ap.add_argument("--knowledge", help="SQLite file with the imported library, for a realistic size")
    ap.add_argument("--out")
    a = ap.parse_args()
    server = os.environ["PREVENTVITAL_TEST_POSTGRES_URL"]
    if urlsplit(server).hostname not in ("127.0.0.1", "localhost"):
        print("refused: local PostgreSQL only")
        return 2
    admin = create_engine(server.replace("postgresql:", "postgresql+psycopg:", 1), isolation_level="AUTOCOMMIT")
    p, names = urlsplit(server), [f"pvdrill_{secrets.token_hex(4)}" for _ in range(2)]
    tmp = Path(tempfile.mkdtemp(prefix="pv-drill-"))
    print("logs:", tmp, file=sys.stderr)
    with admin.connect() as c:
        for name in names:
            c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        out = {"measured_on": time.strftime("%Y-%m-%d"), "synthetic_only": True, "independent": False, "real_host": False,
               "machine": {"cpus": os.cpu_count(), "python": platform.python_version()},
               **drill(*(urlunsplit((p.scheme, p.netloc, "/" + x, p.query, "")) for x in names), tmp, a.people, a.knowledge)}
    finally:
        with admin.connect() as c:
            for name in names:
                c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
