"""
Local research demonstration with invented data (docs/DEMONSTRATION.md). Works in PowerShell, macOS and Linux:

    python tools/demo.py setup            # once: own database, library, invented patient, two staff accounts (about a minute)
    python tools/demo.py start            # opens the server on http://127.0.0.1:5000
    python tools/demo.py start --only preventvital      # the same without MediBot; MediBot alone needs no data: python run_medibot.py
    python tools/demo.py code             # second window: the current sign-in codes of the two staff accounts
    python tools/demo.py setup --again    # delete the demonstration data and make it new

Everything lives in database/demo/ (never committed); other data on this computer is not read or changed. The records go
through the same API as a person's own entries. Nothing is approved, scored or estimated: every release gate stays closed.
"""
from __future__ import annotations

import argparse
import base64
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "database" / "demo"
ACCESS = HOME / "ACCESS.txt"
PORT = os.environ.get("MEDIBOT_PORT", "5000")
PATIENT, ADMIN, CLINICIAN = "patient@demo.example", "admin@demo.example", "clinician@demo.example"
LAB = "SYNTHETIC DEMO LABORATORY (NOT REAL)"
TODAY = date.today()

# Invented values, not a medical example. (printed name, unit, printed range, value on each of the four reports)
TESTS = [("HbA1c", "%", "4.0 - 5.6", ("6.3", "6.1", "5.9", "5.8")),
         ("Fasting Blood Sugar", "mg/dL", "70 - 100", ("112", "108", "101", "98")),
         ("Total Cholesterol", "mg/dL", "< 200", ("228", "219", "207", "196")),
         ("HDL Cholesterol", "mg/dL", "> 40", ("38", "40", "43", "45")),
         ("LDL Cholesterol", "mg/dL", "< 100", ("151", "143", "128", "118")),
         ("Triglycerides", "mg/dL", "< 150", ("188", "172", "150", "141")),
         ("Creatinine", "mg/dL", "0.6 - 1.2", ("0.9", "0.9", "1.0", "0.9")),
         ("TSH", "uIU/mL", "0.4 - 4.0", ("2.4", "2.6", "2.2", "2.5")),
         ("Hemoglobin", "g/dL", "12.0 - 16.0", ("12.9", "13.1", "13.3", "13.4"))]
REPORT_DAYS = (330, 210, 90, 6)          # days ago; the newest report waits for the person's check


def environment() -> dict[str, str]:
    # The demonstration listens on this computer only and never with a debugger, whatever the caller has set (IR-06).
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PREVENTVITAL_", "DATABASE_URL", "FLASK_", "MEDIBOT_HOST", "MEDIBOT_DEBUG"))}
    for k in ("PREVENTVITAL_EMERGENCY_MODEL_DIR",):
        if k in os.environ:
            env[k] = os.environ[k]
    return env | {"PYTHONUTF8": "1", "PREVENTVITAL_ENV": "development", "PREVENTVITAL_DEMO": "1", "MEDIBOT_HOST": "127.0.0.1",
                  "MEDIBOT_PORT": PORT,
                  "PREVENTVITAL_DATABASE_URL": f"sqlite:///{(HOME / 'demo.db').as_posix()}?timeout=30",
                  "PREVENTVITAL_LAB_STORAGE_DIR": str(HOME / "lab_files"),
                  "PREVENTVITAL_KNOWLEDGE_DIR": str(HOME / "knowledge_index"),
                  "PREVENTVITAL_PUBLIC_BASE_URL": f"http://127.0.0.1:{PORT}"}


class Person:
    """Uses the API as the pages do: session, CSRF token, validation, consent and audit log all apply."""

    def __init__(self, app):
        self.http = app.test_client()

    def __call__(self, method: str, path: str, data: dict | None = None, **kw) -> dict:
        token = self.http.get("/api/v1/auth/csrf").get_json()["csrf_token"]
        r = self.http.open("/api/v1" + path, method=method, json=data, headers={"X-CSRF-Token": token}, **kw)
        if r.status_code >= 400:
            raise SystemExit(f"demonstration data refused: {method} {path}: {r.status_code} {r.get_json(silent=True)}")
        return r.get_json(silent=True) or {}


def _password() -> str:
    return "-".join(secrets.token_hex(3) for _ in range(3))


def _account(s, app, email: str, password: str, role: str) -> str | None:
    """A confirmed account. Staff also get the key of an authenticator app, as after the first sign-in."""
    from sqlalchemy import select

    from preventvital.core.db import utcnow
    from preventvital.models import Role, StaffSecondFactor, User
    now = utcnow()
    u = User(email=email, password_hash=app.extensions["preventvital"].passwords.hash(password), password_changed_at=now)
    u.roles.append(s.scalar(select(Role).where(Role.name == role)))
    s.add(u)
    s.flush()
    if role == "patient":
        return None
    key = base64.b32encode(secrets.token_bytes(20)).decode()
    s.add(StaffSecondFactor(user_id=u.id, secret=key, confirmed_at=now, last_step=0))
    return key


def _at(days: int, hour: int = 8) -> str:
    return (datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0) - timedelta(days=days)).isoformat()


def _reports(me: Person) -> None:
    sys.path.insert(0, str(ROOT / "tools"))
    import io

    from lab_samples import build_pdf
    token = me.http.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    for i, days in enumerate(REPORT_DAYS):
        day = TODAY - timedelta(days=days)
        pdf = build_pdf({"lab": LAB, "header": [("Patient Name: Invented Demo Patient", "Age/Sex: 46 Y/F"),
                                               (f"Sample Collected: {day:%d/%m/%Y}", "Ref. By: Self")],
                         "rows": [(n, v[i], u, r, "") for n, u, r, v in TESTS]})
        name = f"synthetic_report_{i + 1}.pdf"
        (HOME / name).write_bytes(pdf)
        r = me.http.post("/api/v1/labs/reports", data={"file": (io.BytesIO(pdf), name)}, headers={"X-CSRF-Token": token})
        if r.status_code != 201:
            raise SystemExit(f"report refused: {r.status_code} {r.get_json(silent=True)}")
        rid = r.get_json()["report"]["id"]
        if i < len(REPORT_DAYS) - 1:
            # the invented values are those of the file just built, so the unsure ones are marked as compared
            for o in me("GET", f"/labs/reports/{rid}/observations")["observations"]:
                if o["unsure_fields"]:
                    me("PATCH", f"/labs/reports/{rid}/observations/{o['id']}", {"verified_fields": o["unsure_fields"]})
            me("POST", f"/labs/reports/{rid}/confirm", {"exclude": []})


def _patient(me: Person) -> None:
    from preventvital.consent.purposes import PURPOSES
    for purpose in ("health_data_storage", "lab_report_processing", "health_tracking", "medical_history_storage",
                    "personalized_ai", "conversation_memory", "care_planning"):
        me("POST", "/me/consents", {"purpose": purpose, "granted": True, "notice_version": PURPOSES[purpose].version})
    me("PUT", "/me/profile", {"display_name": "Invented Demo Patient", "age": 46, "age_confirmed": True, "sex": "female"})
    note = "Invented for the demonstration"
    for n, (systolic, diastolic, pulse, kg) in enumerate(((142, 91, 82, "74.5"), (138, 89, 80, "73.8"), (136, 88, 78, "73.0"),
                                                          (133, 86, 77, "72.1"), (131, 84, 75, "71.6"), (128, 83, 74, "71.0"))):
        days = 155 - 30 * n
        for kind, values, unit, method in (
                ("blood_pressure", {"systolic": systolic, "diastolic": diastolic}, "mmHg", "automated_upper_arm"),
                ("heart_rate", {"value": pulse}, "/min", "blood_pressure_monitor"), ("weight", {"value": kg}, "kg", "unknown")):
            me("POST", "/health/vitals", {"kind": kind, "values": values, "unit": unit, "method": method, "measured_at": _at(days),
                                          "note": note})
    for kind, value, unit in (("height", "161", "cm"), ("waist_circumference", "86", "cm")):
        me("POST", "/health/vitals", {"kind": kind, "values": {"value": value}, "unit": unit, "measured_at": _at(30), "note": note})
    for domain, answers in (("physical_activity", {"moderate_minutes_per_week": 90, "activity_types": ["walking", "yoga"]}),
                            ("sleep", {"duration_hours": 6.5, "quality": "fairly_good"}), ("tobacco", {"status": "never"}),
                            ("sedentary", {"sitting_hours_per_day": 8}), ("stress", {"level": "moderate", "main_sources": ["work"]}),
                            ("diet", {"eating_pattern": "vegetarian", "fruit_servings_per_day": 1, "vegetable_servings_per_day": 2})):
        me("POST", "/health/lifestyle", {"domain": domain, "answers": {**answers, "note": note}})
    me("POST", "/health/history", {"category": "hypertension", "details": {
        "diagnosed_by_clinician": "yes", "year_diagnosed": TODAY.year - 2, "status": "current", "note": note}})
    for category in ("diabetes", "cardiac_event", "allergy"):
        me("POST", "/health/history", {"category": category, "none_reported": True})
    me("POST", "/health/family-history", {"details": {"relative": "father", "condition": "high_blood_pressure", "note": note}})
    me("POST", "/health/goals", {"title": "Walk more (invented goal)", "category": "physical_activity",
                                 "metric": "moderate_minutes_per_week", "target_value": 150, "direction": "at_least"})
    for kind, title, days in (("appointment", "Yearly check-up (invented)", 14), ("reminder", "Take the last reports along (invented)", 13),
                              ("question", "What does the printed range of LDL cholesterol mean for me? (invented)", None)):
        me("POST", "/experience/care", {"kind": kind, "title": title} | ({"due_at": _at(-days, 10)} if days else {}))
    _reports(me)
    conversation = me("POST", "/vita/conversations", {"title": "Demonstration (invented)"})
    cid = (conversation.get("conversation") or conversation)["id"]
    for question in ("Explain my latest lab report", "What is high blood pressure?"):
        me("POST", "/vita/messages", {"conversation_id": cid, "message": question})


def seed() -> None:
    """Runs in its own process with environment()."""
    sys.path.insert(0, str(ROOT))
    from app import create_app
    from preventvital.assurance import workflow
    from preventvital.core.db import transaction
    from preventvital.knowledge.corpus_import import import_corpus, sync_claims, sync_register
    from preventvital.knowledge.service import get_service
    import json
    app = create_app()
    with app.app_context():
        print("1/3 library of sources (all wait for review) ...", flush=True)
        with transaction() as s:
            sync_register(s)
            sync_claims(s)
            report = import_corpus(get_service(), s)
        print(f"    {report.created} documents, {report.failed} failed", flush=True)
        print("2/3 accounts and review tasks ...", flush=True)
        rows = []
        with transaction() as s:
            for email, role in ((PATIENT, "patient"), (ADMIN, "admin"), (CLINICIAN, "clinician")):
                password = _password()
                rows.append((email, password, _account(s, app, email, password, role) or "-"))
        with transaction() as s:
            from sqlalchemy import select

            from preventvital.models import User
            tasks = json.loads((ROOT / "knowledge/review/packages/evidence_governance.json").read_text(encoding="utf-8"))["sources"]
            workflow.enqueue_package_tasks(s, s.scalar(select(User.id).where(User.email == ADMIN)),
                                           [t for t in tasks if "assurance_item_type" in t])
    print("3/3 records of the invented patient ...", flush=True)
    me = Person(app)
    me("POST", "/auth/login", {"email": rows[0][0], "password": rows[0][1]})
    _patient(me)
    ACCESS.write_text("Accounts of the local demonstration. Invented people, this computer only.\n\n" + "".join(
        f"{e}\t{p}\t{k}\n" for e, p, k in rows) + "\nThird column: key for an authenticator app (or use: python tools/demo.py code)\n",
        encoding="utf-8")


def accounts() -> list[list[str]]:
    if not ACCESS.exists():
        raise SystemExit("There is no demonstration data yet. First run: python tools/demo.py setup")
    return [r.split("\t") for r in ACCESS.read_text(encoding="utf-8").splitlines() if r.count("\t") == 2]


def show_accounts() -> None:
    print("\nAccounts (also in database/demo/ACCESS.txt):")
    for email, password, _key in accounts():
        print(f"  {email:<24} {password}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("setup", "start", "code", "_seed"))
    ap.add_argument("--again", action="store_true", help="with setup: delete database/demo and make it new")
    ap.add_argument("--only", choices=("preventvital",), help="with start: PreventVital without MediBot")
    a = ap.parse_args()
    if a.command == "_seed":
        if os.environ.get("PREVENTVITAL_DEMO") != "1" or str(HOME.as_posix()) not in os.environ.get("PREVENTVITAL_DATABASE_URL", ""):
            raise SystemExit("Use: python tools/demo.py setup")
        seed()
        return 0
    if a.command == "setup":
        if HOME.exists():
            if not a.again and ACCESS.exists():
                raise SystemExit("The demonstration data exists already. To make it new: python tools/demo.py setup --again")
            shutil.rmtree(HOME)          # only this folder, which only this file writes
        HOME.mkdir(parents=True)
        with sqlite3.connect(HOME / "demo.db") as db:
            db.execute("PRAGMA journal_mode = WAL")          # several open pages can read while one saves; kept in the file
        db.close()
        began, log = time.time(), HOME / "setup.log"
        with log.open("w", encoding="utf-8") as err:
            code = subprocess.call([sys.executable, __file__, "_seed"], cwd=ROOT, env=environment(), stderr=err)
        if code:
            print(log.read_text(encoding="utf-8", errors="replace")[-1500:], file=sys.stderr)
            print("Setup failed. Close other windows that use the demonstration, then: python tools/demo.py setup --again", file=sys.stderr)
            return 1
        print(f"Ready in {time.time() - began:.0f} s. Next: python tools/demo.py start")
        show_accounts()
        return 0
    if a.command == "code":
        sys.path.insert(0, str(ROOT))
        from preventvital.accounts.second_factor import totp
        for email, _, key in accounts():
            if key != "-":
                print(f"{email:<24} {totp(key, int(time.time()) // 30)}   valid for {30 - int(time.time()) % 30} s, works once")
        return 0
    show_accounts()
    print(f"\nPreventVital: http://127.0.0.1:{PORT}/overview    Stop: Ctrl+C\n", flush=True)
    try:
        program, env = ("run_preventvital.py" if a.only else "app.py"), environment()
        if a.only:
            env = {k: v for k, v in env.items() if not k.startswith("MEDIBOT_")} | {"PREVENTVITAL_PORT": PORT}
        return subprocess.call([sys.executable, program], cwd=ROOT, env=env)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
