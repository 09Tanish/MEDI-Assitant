"""SEP-6: each application has its own tests, image, version and release list, and a release of one opens nothing of the other."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from preventvital import version

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import one_application  # noqa: E402
import release_check  # noqa: E402
import split_tests  # noqa: E402

RECORD = json.loads((ROOT / "governance/release_eligibility.json").read_text(encoding="utf-8"))
SHA = "c" * 40


def _use(name):
    return json.loads((ROOT / release_check.INTENDED_USE[name]).read_text(encoding="utf-8"))


def _released(name):
    """SYNTHETIC: a record in which this one application has everything. Nothing like it exists."""
    record = copy.deepcopy(RECORD)
    e = record["applications"][name]
    e.update(state="eligible", open_blockers=[], authorization={"authorized_by": "SYNTHETIC", "date": "2026-12-28",
                                                                "version": e["version"], "commit": SHA, "evidence_ref": "SYNTHETIC"})
    return record, {**_use(name), "status": "approved"}


@pytest.mark.parametrize("name", ["preventvital", "medibot"])
def test_neither_application_may_be_released_today(name):
    entry = RECORD["applications"][name]
    assert entry["authorization"] is None and entry["state"] == "not_eligible" and len(entry["open_blockers"]) >= 7
    assert (entry["version"], entry["tag"]) == (version.label(name), version.tag(name)) and version.tag(name).startswith(f"{name}-v")
    assert release_check.reasons(name, SHA, RECORD, _use(name)) and release_check.main([name, "--commit", SHA]) == 1


@pytest.mark.parametrize("name, other", [("preventvital", "medibot"), ("medibot", "preventvital")])
def test_a_test_release_of_one_leaves_the_other_locked(name, other):
    record, use = _released(name)
    assert release_check.reasons(name, SHA, record, use) == []                 # positive control
    assert len(release_check.reasons(other, SHA, record, _use(other))) >= 9    # the other list is untouched
    assert release_check.reasons(other, SHA, record, use), "the intended use of one is none for the other"


@pytest.mark.parametrize("change", [
    lambda e, u: e.update(authorization=None), lambda e, u: e["authorization"].update(commit="d" * 40),
    lambda e, u: e["authorization"].update(version="9.9.9"), lambda e, u: e["authorization"].update(authorized_by=" "),
    lambda e, u: e.update(state="not_eligible"), lambda e, u: u.update(status="draft"), lambda e, u: e.update(version="9.9.9"),
    lambda e, u: e["open_blockers"].append({"id": "X", "text": "open"}),
])
def test_one_missing_part_keeps_an_application_locked(change):
    record, use = _released("medibot")
    change(record["applications"]["medibot"], use)
    assert release_check.reasons("medibot", SHA, record, use)


# ------------------------------------------------------------------ groups of tests
def test_every_test_file_is_in_one_group():
    groups = {g: split_tests.group(g) for g in split_tests.GROUPS}
    assert sorted(f for g in groups.values() for f in g) == split_tests.files() and all(groups.values())
    assert "tests/integration/test_two_starts.py" in groups["joint"] and "tests/test_symptoms.py" in groups["medibot"]


@pytest.mark.parametrize("changed", [
    None, [], ["preventvital/vita/service.py"], ["medical_safety/emergency_rules.py"], ["app.py"], ["chatbot/engine.py", "README.md"],
    ["preventvital/chatmemory/store.py"], ["database/medical_knowledge.json"], ["migrations/versions/0025_stop_per_application.py"],
    ["a file nobody knows"], [".github/workflows/tests.yml"], ["governance/capabilities.json"], ["tests/conftest.py"],
])
def test_everything_runs_unless_only_medibots_own_files_changed(changed):
    assert split_tests.needed(changed) == split_tests.files()


def test_a_change_of_medibot_alone_still_runs_the_shared_and_joint_tests():
    chosen = split_tests.needed(["chatbot/engine.py", "templates/index.html", "static/js/chat.js"])
    left_out = set(split_tests.files()) - set(chosen)
    assert left_out == set(split_tests.group("preventvital")) and len(chosen) > 100
    assert {f for p in split_tests.split(3, chosen) for f in p} == set(chosen)


def test_an_unknown_starting_point_runs_everything():
    assert split_tests.changed_since("no-such-commit") is None


# ------------------------------------------------------------------ images
def test_an_image_holds_no_page_of_the_other_application_and_keeps_what_safety_needs():
    medibot, preventvital = (set(one_application.foreign(a)) for a in ("medibot", "preventvital"))
    assert {"app.py", "templates/spa.html", "preventvital_app.py"} <= medibot and any(f.startswith("static/app/") for f in medibot)
    assert {"app.py", "templates/index.html", "static/js/chat.js", "medibot_app.py"} <= preventvital
    kept = ("medical_safety/", "governance/", "migrations/", "database/medical_knowledge.json", "deploy/", "preventvital/")
    assert not [f for f in medibot | preventvital if f.startswith(kept)]


def test_the_tool_never_deletes_in_a_checkout():
    if (ROOT / ".git").exists():
        with pytest.raises(SystemExit, match="nothing was deleted"):
            one_application.main(["medibot"])


@pytest.mark.parametrize("image, start, refused", [("medibot", "preventvital", True), ("preventvital", "both", True), ("medibot", "", True)])
def test_an_image_of_one_application_never_starts_the_other(image, start, refused):
    env = {"PATH": "/usr/bin:/bin", "IMAGE_APPLICATION": image, **({"START_APPLICATION": start} if start else {})}
    if sys.platform == "win32":
        pytest.skip("the container starts on Linux only")
    run = subprocess.run(["sh", "deploy/entrypoint.sh", "nothing"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 2 and f"holds {image} only" in run.stderr


def test_no_local_data_goes_into_an_image():
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "database/*" in lines and [x for x in lines if x.startswith("!database")] == ["!database/medical_knowledge.json"]
    assert {".env", ".env.*", "*.key", "*.pem", ".git"} <= set(lines)


def test_the_base_image_is_fixed_by_its_checksum():
    first = next(x for x in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines() if x.startswith("FROM "))
    assert "@sha256:" in first
