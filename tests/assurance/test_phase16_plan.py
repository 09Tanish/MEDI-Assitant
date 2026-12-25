"""The regulatory papers say the same as the registers, and claim no compliance, approval or authorization."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAPERS = ROOT / "docs" / "regulatory" / "phase16"
REPORT = (ROOT / "docs/quality/PHASE16_REGULATORY_READINESS.md").read_text(encoding="utf-8")
BACKLOG = (ROOT / "docs/product/PREVENTVITAL_2_UI_UX_RESEARCH.md").read_text(encoding="utf-8")


def _load(name):
    return json.loads((ROOT / "governance" / name).read_text(encoding="utf-8"))


def _tool():
    spec = importlib.util.spec_from_file_location("build_regulatory_docs", ROOT / "tools/build_regulatory_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PLAN = _load("phase16_regulatory_plan.json")


def test_no_requirement_claims_compliance_and_every_field_is_filled():
    ids = [r["id"] for r in PLAN["requirements"]]
    assert ids == [f"RR-{n:02d}" for n in range(1, len(ids) + 1)]
    for r in PLAN["requirements"]:
        assert (r["legal_compliance"], r["authorization"]) == ("not_assessed", "none"), r["id"]
        assert all(r[k] for k in ("source", "applicability", "missing_evidence", "specialist", "priority", "release_impact")), r["id"]
        assert r["existing_evidence"] or r["engineering"] == "missing", r["id"]


def test_the_page_writer_refuses_a_claim_of_compliance():
    plan = json.loads(json.dumps(PLAN))
    plan["requirements"][0]["legal_compliance"] = "compliant"
    with pytest.raises(SystemExit, match="RR-01"):
        _tool()._check(plan)


def test_generated_pages_are_current():
    for path, text in _tool().pages().items():
        assert path.read_text(encoding="utf-8") == re.sub(r"[ \t]+\n", "\n", text), path.name


def test_every_function_is_viewed_and_none_is_decided():
    caps = {c["id"]: c for c in _load("capabilities.json")["capabilities"]}
    studies = _load("phase14_validation_plan.json")["studies"]
    assert {c["id"] for c in PLAN["capabilities"]} == set(caps)
    for c in PLAN["capabilities"]:
        assert c["decided_by"] is None and set(c["studies"]) <= set(studies)
        if c["device_view"] == "likely a device":
            assert caps[c["id"]]["enforcement"] in ("runtime_release_gate", "not_implemented"), c["id"]
        if c["device_view"] == "would be a device":
            assert caps[c["id"]]["enforcement"] == "prohibited", c["id"]


def test_blockers_stay_open_and_the_report_counts_right():
    known = {r["id"] for r in PLAN["requirements"]}
    assert all(b["status"] == "open" and set(b["requirements"]) <= known for b in PLAN["blockers"])
    assert PLAN["blockers"][0]["earlier_id"].startswith("RB-1")
    n = {k: sum(r["engineering"] == k for r in PLAN["requirements"]) for k in ("built", "partial", "prepared", "missing", "blocked")}
    assert (f"{n['built']} built and tested, {n['partial']} partly there, {n['prepared']} prepared on paper, {n['missing']} missing, "
            f"{n['blocked']} blocked") in REPORT
    assert f"{len(PLAN['requirements'])} requirements, {len(PLAN['blockers'])} blockers" in REPORT
    assert f"{sum(r['priority'] == 'P0' for r in PLAN['requirements'])} requirements must be met before any public use" in REPORT


def test_hazards_candidates_and_weaknesses_are_all_kept():
    page = (PAPERS / "EVIDENCE_TRACEABILITY.md").read_text(encoding="utf-8")
    hazards = [h["id"][4:] for h in _load("hazards.json")["hazards"]]
    table = page.split("## What each claim")[0]
    assert len(hazards) == 83 and all(re.search(rf"\b{h}\b", table) for h in hazards)
    assert len(set(re.findall(r"^\| (CAND-\d\d) ", page, re.M))) == 7
    assert len(set(re.findall(r"^\| (W\d\d) ", page, re.M))) == 28


def test_papers_state_their_limits_and_their_links_work():
    papers = [*PAPERS.glob("*.md"), ROOT / "docs/quality/PHASE16_REGULATORY_READINESS.md", ROOT / "docs/product/PREVENTVITAL_2_UI_UX_RESEARCH.md"]
    assert len(papers) == 13
    for p in papers:
        text = p.read_text(encoding="utf-8")
        if p.parent == PAPERS:
            assert "Not legal advice" in text and "no statement of compliance" in text, p.name
        for target in re.findall(r"\]\((?!https?://)([^)#]+)", text):
            assert (p.parent / target).exists(), f"{p.name}: {target}"


def test_licence_register_agrees_with_the_picture_register():
    assets = json.loads((ROOT / "frontend/src/illustrations/registry.json").read_text(encoding="utf-8"))
    assets = assets["assets"] if isinstance(assets, dict) else assets
    text = (PAPERS / "LICENSING_REGISTER.md").read_text(encoding="utf-8")
    assert len(assets) == 95 and f"CC BY 3.0 | {sum(a['license'] == 'CC BY 3.0' for a in assets)} |" in text
    assert all(f"`{a['id']}`" in text for a in assets if "SA" in a["license"])


def test_the_owners_twelve_packages_and_candidates_are_kept():
    names = ["Design system foundation", "Patient dashboard redesign", "Laboratory intelligence", "Medical analytics",
             "Interactive 3D body explorer", "VITA visual intelligence", "Heart Health experience", "Preventive care experience",
             "Mobile-first experience", "Clinical workspace", "Accessibility and localization", "Final usability and visual verification"]
    for n, name in enumerate(names, 1):
        assert f"| **UX-{n:02d}** | {name} |" in BACKLOG
    components, references = BACKLOG.split("## 4.")[1].split("## 5.")
    for c in ("OrganUI", "shadcn/ui", "assistant-ui", "Health Icons", "Tremor", "Recharts", "Radix UI", "React Aria", "Motion",
              "React Three Fiber", "Drei", "TanStack Table", "TanStack Query", "Astryx", "Bklit UI", "React Bits", "Magic UI",
              "21st.dev", "Storybook", "PDF.js"):
        assert f"| {c} |" in components, c
    for r in ("Apple Health", "Function Health", "InsideTracker", "Eka Care", "Samsung Health", "Visible Body", "Ada Health", "Oura",
              "WHOOP", "NHS Design System", "CMS Design System"):
        assert f"| {r} |" in references, r
