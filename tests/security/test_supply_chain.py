"""Phase 24 (SEC-05, SEC-17): locked dependencies, reviewed advisories, pinned CI actions, unprivileged container."""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_advisories  # noqa: E402

LOCK = (ROOT / "requirements.lock").read_text()


def test_every_requirement_is_locked_with_hashes():
    from packaging.requirements import Requirement
    locked = dict(re.findall(r"^([a-z0-9_.-]+)(?:\[[^\]]*\])?==(\S+) \\$", LOCK, re.M))
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            r = Requirement(line)
            version = locked[re.sub(r"[-_.]+", "-", r.name).lower()]
            assert r.specifier.contains(version), (line, version)
    entries = re.split(r"\n(?=[a-z0-9])", LOCK)
    assert all("--hash=sha256:" in e for e in entries if "==" in e.splitlines()[0])


def test_image_and_ci_install_only_the_locked_versions():
    assert "--require-hashes -r requirements.lock" in (ROOT / "Dockerfile").read_text()
    assert "--require-hashes -r requirements.lock" in (ROOT / ".github/workflows/tests.yml").read_text()
    # PO-02: the README installs the same versions, never from requirements.txt
    readme = (ROOT / "README.md").read_text()
    assert "pip install --require-hashes -r requirements.lock" in readme and "pip install -r requirements.txt" not in readme
    assert re.search(r"^USER preventvital$", (ROOT / "Dockerfile").read_text(), re.M)


def test_ci_actions_are_pinned_to_a_commit():
    for wf in (ROOT / ".github/workflows").glob("*.yml"):
        for use in re.findall(r"uses: (\S+)", wf.read_text()):
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", use), (wf.name, use)


def _audit(name, vuln):
    return {"dependencies": [{"name": name, "version": "1", "vulns": [vuln]}]}


def test_advisory_check_fails_for_new_fixed_and_expired_entries():
    acc = {"advisories": [{"package": "chromadb", "ids": ["CVE-1"], "review_by": "2027-01-01"}]}
    known = {"id": "PYSEC-1", "aliases": ["CVE-1"], "fix_versions": []}
    day = date(2026, 12, 23)
    assert check_advisories.problems(_audit("chromadb", known), acc, day) == []
    assert "not reviewed" in check_advisories.problems(_audit("orjson", known), acc, day)[0]
    assert "upgrade" in check_advisories.problems(_audit("chromadb", {**known, "fix_versions": ["2"]}), acc, day)[0]
    assert "review date" in check_advisories.problems(_audit("chromadb", known), acc, date(2027, 2, 1))[0]


def test_accepted_advisories_are_explained_and_not_called_independent():
    data = json.loads(check_advisories.ACCEPTED.read_text())
    for a in data["advisories"]:
        assert a["reason"] and a["review_by"] and "not confirmed" in a["accepted_by"]
