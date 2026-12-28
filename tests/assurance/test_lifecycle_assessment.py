"""The lifecycle assessment (R06) agrees with the registers and calls nothing complete."""
import copy
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/quality/FINAL_LIFECYCLE_ASSESSMENT.md"


def _tool():
    spec = importlib.util.spec_from_file_location("build_lifecycle_docs", ROOT / "tools/build_lifecycle_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TOOL = _tool()
DATA = json.loads((ROOT / "governance/lifecycle_assessment.json").read_text(encoding="utf-8"))


def test_the_matrix_is_current():
    TOOL.check(DATA)
    assert TOOL.PAGE.read_text(encoding="utf-8") == TOOL.page(DATA)


def _complete(d):
    d["complete"] = ["1"]


def _missing(d):
    d["milestones"].pop()


def _hidden(d):
    d["open_problems"].pop("AUD-00-008")


def _embellished(d):
    row = next(r for r in d["milestones"] if r["id"] == "19")
    row["state"], row["gaps"] = "built", []


@pytest.mark.parametrize("change, reason", [(_complete, "complete"), (_missing, "28 milestones"), (_hidden, "AUD-00-008"), (_embellished, "19:")])
def test_it_refuses_a_nicer_picture(change, reason):
    data = copy.deepcopy(DATA)
    change(data)
    with pytest.raises(SystemExit, match=reason):
        TOOL.check(data)


def test_the_report_quotes_the_registers():
    f, text = TOOL.figures(), REPORT.read_text(encoding="utf-8")
    for quoted in (f"{f['weaknesses']} of 28", f"{f['hazards']}, 0; {f['hazard_candidates']} candidates",
                   f"{f['audit_target_met']}, {f['audit_open']} of {f['audit_problems']}", f"{f['regulatory_blockers']} of 15",
                   f"{f['pilot_prerequisites_met']} of 12", f"{f['locked_functions']} of 13",
                   f"{f['library_documents']:,} of the library **and** {f['chat_entries']} entries"):
        assert quoted in text, quoted
    for state, name in (("built", "Built."), ("built_with_gaps", "Built, with gaps."), ("prepared", "Papers only.")):
        ids = [r["id"] for r in DATA["milestones"] if r["state"] == state]
        line = next(x for x in text.splitlines() if x.startswith(f"| **{name}**"))
        assert f"| {len(ids)} | {', '.join(ids)} |" in line


def test_links_of_the_report_lead_to_files():
    for page in (REPORT, TOOL.PAGE):
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", page.read_text(encoding="utf-8")):
            assert (page.parent / target).exists(), (page.name, target)


def test_the_acceptance_of_phase_17_changed_no_limit():
    record = json.loads((ROOT / "governance/lifecycle_assessment_authorization_2026-12-27.json").read_text(encoding="utf-8"))
    kept, f = record["preserved"], TOOL.figures()
    assert record["release_blockers"]["RB-1"] == "open" and kept["clinical_approvals"] == 0
    assert (kept["weaknesses"], kept["open_hazards"], kept["candidate_hazards"]) == (f["weaknesses"], f["hazards"], f["hazard_candidates"])
