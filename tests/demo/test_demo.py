"""The research demonstration (tools/demo.py): labelled, local, without approvals, refused in production."""
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app import create_app
from preventvital.config import load_config, validate_config
from preventvital.ops import DEMO_NOTICE

ROOT = Path(__file__).resolve().parents[2]


def test_pages_say_that_the_data_is_invented_only_in_the_demonstration(monkeypatch):
    for on in (True, False):
        monkeypatch.setenv("PREVENTVITAL_DEMO", "1" if on else "0")
        client = create_app().test_client()
        for path in ("/overview", "/"):
            assert (DEMO_NOTICE in client.get(path).get_data(as_text=True)) is on, (path, on)


def test_production_refuses_the_demonstration(monkeypatch):
    monkeypatch.setenv("PREVENTVITAL_DEMO", "1")
    monkeypatch.setenv("PREVENTVITAL_ENV", "production")
    with pytest.raises(RuntimeError, match="PREVENTVITAL_DEMO"):
        validate_config(load_config())


def test_figures_module_loads_on_a_system_without_sysconf(monkeypatch):
    """Windows has no os.sysconf; the application did not start there. CI job windows-demo runs the whole demonstration on Windows."""
    from preventvital.operations import metrics
    spec = importlib.util.spec_from_file_location("preventvital.operations.metrics_elsewhere", metrics.__file__)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.delattr(os, "sysconf")
    monkeypatch.setattr("builtins.open", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
    code = Path(metrics.__file__).read_bytes()
    exec(compile(code, metrics.__file__, "exec"), module.__dict__)
    assert module._memory() == 0


def test_setup_makes_labelled_records_and_no_approval(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools"))
    import demo
    home = tmp_path / "demo"
    monkeypatch.setattr(demo, "HOME", home)
    monkeypatch.setattr(demo, "ACCESS", home / "ACCESS.txt")
    home.mkdir()
    runner = f"import sys; sys.path.insert(0, {str(ROOT / 'tools')!r})\nfrom pathlib import Path\nimport demo\n" \
             f"demo.HOME = Path({str(home)!r}); demo.ACCESS = demo.HOME / 'ACCESS.txt'\n" \
             "from types import SimpleNamespace\nimport preventvital.knowledge.corpus_import as c\n" \
             "c.import_corpus = lambda *a: SimpleNamespace(created=0, failed=0)      # the import has its own tests; CI job windows-demo runs all of it\n" \
             "demo.seed()\n"
    r = subprocess.run([sys.executable, "-c", runner], cwd=ROOT, env=demo.environment(), capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stderr[-1500:]
    assert [a[0] for a in demo.accounts()] == [demo.PATIENT, demo.ADMIN, demo.CLINICIAN]
    assert not any(p in r.stdout + r.stderr for _, p, _ in demo.accounts())          # passwords only in the file
    db = sqlite3.connect(home / "demo.db")
    tables = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    column = {t: {c[1] for c in db.execute(f"PRAGMA table_info({t})")} for t in tables}
    assert not db.execute("SELECT count(*) FROM knowledge_documents WHERE review_status = 'approved'").fetchone()[0]
    assert not db.execute("SELECT count(*) FROM review_decisions").fetchone()[0]
    assert not db.execute("SELECT count(*) FROM release_gate_decisions").fetchone()[0]
    for empty in ("vital_score_snapshots", "risk_evaluations", "cardio_model_approvals", "reviewer_credentials"):
        assert not db.execute(f"SELECT count(*) FROM {empty}").fetchone()[0], empty
    for t in tables:
        if "status" in column[t] and "config" in t:
            assert not db.execute(f"SELECT count(*) FROM {t} WHERE status = 'approved'").fetchone()[0], t
    assert dict(db.execute("SELECT status, count(*) FROM lab_reports GROUP BY 1")) == {"confirmed": 3, "review_required": 1}


def test_baseline_keeps_what_is_open():
    b = json.loads((ROOT / "governance/research_demo_baseline.json").read_text(encoding="utf-8"))
    assert b["still_open"]["deferred"] == ["PO-06"] and b["still_open"]["medical_documents_approved"] == 0
    assert len(json.loads((ROOT / "governance/hazards.json").read_text(encoding="utf-8"))["hazards"]) == b["still_open"]["hazards_open"]
