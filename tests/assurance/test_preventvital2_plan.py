"""The PreventVital 2.0 plan (R07) stays a plan, and its prototype stays harmless."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN = (ROOT / "docs/product/PREVENTVITAL_2_MASTER_PLAN.md").read_text(encoding="utf-8")
BACKLOG = (ROOT / "docs/product/PREVENTVITAL_2_UI_UX_RESEARCH.md").read_text(encoding="utf-8")
PROTOTYPE = (ROOT / "docs/product/preventvital2/prototype.html").read_text(encoding="utf-8")
ROADMAP = PLAN.split("## 9. Roadmap")[1].split("## 10.")[0]


def test_every_package_of_the_owner_is_in_the_roadmap_under_its_own_name():
    names = dict(re.findall(r"\| \*\*(UX-\d\d)\*\* \| ([^|]+?) \|", BACKLOG))
    assert len(names) == 12
    for key, name in names.items():
        assert f"**{key}** {name}" in ROADMAP, key
    for key in ("AI-01", "AI-02", "AI-03", "AI-04", "OPT-01", "RES-01"):
        assert f"**{key}**" in ROADMAP, key


def test_open_safety_work_comes_first_and_nothing_is_called_validated():
    assert ROADMAP.index("**AI-04**") < ROADMAP.index("**UX-01**")
    assert "RB-1 is open. RB-2 and RB-3 are corrected in code and wait for an independent check." in ROADMAP
    for kept in ("83 hazards", "7 candidate hazards", "28 weaknesses", "15 regulatory blockers", "b7dc8fb"):
        assert kept in ROADMAP
    assert "Nothing is V" in PLAN


def test_no_candidate_was_installed():
    declared = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))
    names = set(declared["dependencies"]) | set(declared["devDependencies"])
    new = {"@tanstack/react-table", "@assistant-ui/react", "@tremor/react", "motion", "three", "@react-three/fiber",
           "@react-three/drei", "react-aria-components", "storybook", "pdfjs-dist", "@astryxdesign/core", "healthicons-react"}
    assert not names & new


def test_the_prototype_is_marked_and_makes_no_outside_request():
    assert "Every person, report and value is invented. Nothing is clinically approved." in PROTOTYPE
    loaded = re.findall(r"""(?:src=|url\(|@import|fetch\(|XMLHttpRequest|<link)\s*["'(]?([^"'\s>)]{0,40})""", PROTOTYPE)
    assert all(x.startswith("data:") or x.startswith("${IMG") for x in loaded), loaded
    assert "<script src" not in PROTOTYPE and "localStorage" not in PROTOTYPE
    assert 'href="tel:112"' in PROTOTYPE and 'href="tel:14416"' in PROTOTYPE


def test_the_service_does_not_deliver_the_prototype():
    for folder in ("templates", "static", "preventvital", "frontend/src"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in {".py", ".html", ".tsx", ".ts"}:
                assert "preventvital2/prototype" not in path.read_text(encoding="utf-8", errors="ignore"), path
