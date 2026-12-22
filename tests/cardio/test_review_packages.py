"""CR-04, CR-07 to CR-10: review packages are complete, unapproved, and match the live registries."""
from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from preventvital.cardio import registry

ROOT = Path(__file__).resolve().parents[2]
PK = json.loads((ROOT / "governance" / "phase23_review_packages.json").read_text())


def test_nothing_is_approved():
    def walk(x):
        if isinstance(x, dict):
            if "approved" in x:
                assert x == {"approved": False, "reviewer": None, "date": None}
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(PK)
    assert {c["status"] for c in PK["vital_score"]["candidates"]} == {"disabled"}


def test_conversion_package_matches_the_cited_registry_which_stays_unapproved():
    reg = json.loads((ROOT / "preventvital" / "dataquality" / "analyte_conversions.json").read_text())
    assert reg["approval"]["approved"] is False
    by = {t: e for e in reg["entries"] for t in e["test_ids"]}
    for i in PK["conversions"]["items"]:
        for t in i["test_ids"]:
            assert by[t]["evidence"]["molar_mass_g_per_mol"] == i["molar_mass_g_per_mol"]
            assert (by[t]["mass_unit"], by[t]["substance_unit"]) == (i["from"], i["to"])
            assert Decimal(i["factor"].split("/")[-1].strip()) == Decimal(i["molar_mass_g_per_mol"])
    assert all(by[t]["status"] != "evidence_cited" for t in PK["conversions"]["stays_refused"])


def test_no_model_input_gets_an_age_limit():
    assert all(i["published_window"] is None for i in PK["freshness"]["input_validity"])
    assert {i["model_id"] for i in PK["freshness"]["input_validity"]} <= set(registry.models())


def test_all_six_conflicts_are_investigated_and_none_resolved():
    packs = json.loads((ROOT / "knowledge/evidence/conflict_adjudication_packages.json").read_text())["packages"]
    assert {i["conflict_id"] for i in PK["conflicts"]["items"]} == {p["conflict_id"] for p in packs}
    assert all(p["decision"]["resolution"] is None for p in packs)


def test_rendered_documents_are_current():
    r = subprocess.run([sys.executable, "tools/build_phase23_docs.py", "--check"], cwd=ROOT, capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stdout + r.stderr
