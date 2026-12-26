"""The deployment papers say the same as the register and the code, and call nothing ready for patients (Phase 17)."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAPERS = [*(ROOT / "docs/operations/phase17").glob("*.md"), ROOT / "docs/operations/DISASTER_RECOVERY_RUNBOOK.md",
          ROOT / "docs/quality/PHASE17_DEPLOYMENT_READINESS.md"]


def _load(name):
    return json.loads((ROOT / "governance" / name).read_text(encoding="utf-8"))


def _tool():
    spec = importlib.util.spec_from_file_location("build_deployment_docs", ROOT / "tools/build_deployment_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PLAN = _load("phase17_deployment_plan.json")


def test_the_matrix_is_current_and_refuses_readiness_for_patients():
    tool = _tool()
    tool.check(PLAN)
    assert tool.PAGE.read_text(encoding="utf-8") == tool.page(PLAN)
    changed = json.loads(json.dumps(PLAN))
    changed["requirements"][0]["patients"] = "eligible"
    with pytest.raises(SystemExit, match="DA-01"):
        tool.check(changed)


def test_every_area_and_every_field_is_filled():
    rows = PLAN["requirements"]
    assert [r["id"] for r in rows] == [f"DA-{n:02d}" for n in range(1, len(rows) + 1)]
    assert {r["area"] for r in rows} == {f"DR-0{n}" for n in range(1, 9)}
    assert all(all(r.values()) for r in rows)
    po06 = next(r for r in rows if "PO-06" in r["requirement"])
    assert po06["state"] == "missing" and "Outstanding" in po06["remaining"]


def test_links_in_the_papers_lead_to_files():
    assert len(PAPERS) == 10
    for page in PAPERS:
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", page.read_text(encoding="utf-8")):
            assert (page.parent / target).exists(), (page.name, target)


def test_the_page_for_faults_helps_without_anything_else():
    text = (ROOT / "deploy/maintenance.html").read_text(encoding="utf-8")
    assert 'href="tel:112"' in text and 'href="tel:14416"' in text
    assert not re.search(r"<script|<img|<link|src=|url\(|https?://", text)


def test_render_asks_for_every_key_and_stores_none():
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    for key in ("DATA_KEYS", "BACKUP_KEY", "LEDGER_KEY", "AUDIT_KEY"):
        assert re.search(rf"PREVENTVITAL_{key}\n\s+sync: false", text), key


def test_the_state_of_the_blockers_was_not_changed():
    record = _load("phase17_preparation_authorization_2026-12-26.json")
    assert record["release_blockers"]["RB-1"] == "open"
    assert len(_load("weaknesses.json")["weaknesses"]) == record["preserved"]["weaknesses"] == 28
    hazards = _load("hazards.json")["hazards"]
    assert len(hazards) == record["preserved"]["open_hazards"] == 83 and {h["status"] for h in hazards} == {"open"}
    assert {b["status"] for b in _load("phase16_regulatory_plan.json")["blockers"]} == {"open"}
