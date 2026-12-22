"""W07 / DQ-15: while governance/snomed_licence_record.json holds no permission evidence, no SNOMED CT content may
exist in runtime data or in anything the FHIR prototype emits."""
from __future__ import annotations

import json
import re
from pathlib import Path

from preventvital.dataquality import fhir

ROOT = Path(__file__).resolve().parents[2]
RECORD = json.loads((ROOT / "governance" / "snomed_licence_record.json").read_text(encoding="utf-8"))
SCT = re.compile(r"snomed\.info/sct|\bSCTID\b|\bsnomed[_ ]?ct[_ ]?(code|concept|id)\b", re.I)


def test_licence_record_is_blocked_without_evidence():
    assert RECORD["weakness"] == "W07"
    if not RECORD["permission_evidence"]:
        assert RECORD["decision"] == "blocked"
    w07 = next(w for w in json.loads((ROOT / "governance" / "weaknesses.json").read_text(encoding="utf-8"))[
        "weaknesses"] if w["id"] == "W07")
    assert w07["status"] != "closed" or RECORD["permission_evidence"]


def test_no_snomed_content_in_runtime_data():
    if RECORD["permission_evidence"]:
        return
    offenders = []
    for base in ("preventvital", "knowledge", "data"):
        root = ROOT / base
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.suffix.lower() in (".json", ".yaml", ".yml", ".csv", ".tsv", ".txt") and p.is_file():
                if SCT.search(p.read_text(encoding="utf-8", errors="ignore")):
                    offenders.append(str(p.relative_to(ROOT)))
    assert offenders == []


def test_fhir_prototype_emits_no_snomed_coding():
    from tests.dataquality.test_fhir import FIXTURE
    for shape in fhir.SHAPES:
        assert "snomed.info" not in json.dumps(fhir.build_bundle(FIXTURE, shape=shape))


def test_phase20b_licence_verification_recorded_without_granting_permission():
    v = RECORD["verification_2026_12_20"]
    assert any(s["url"] == "https://www.snomed.org/members" and len(s["sha256"]) == 64 for s in v["sources_read"])
    assert RECORD["decision"] == "blocked" and RECORD["permission_evidence"] == []
    assert any("W07 remains OPEN" in c for c in v["conclusions"])
