"""Audit package 7: forms for outside people. They propose nothing, and an incomplete or outdated form is refused."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import priority_sources  # noqa: E402
import review_kit as kit  # noqa: E402


@pytest.fixture(scope="module")
def folders(tmp_path_factory):
    out = tmp_path_factory.mktemp("kit")
    return out, kit.make(out, list(kit.ROLES))


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write(path, lines):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, list(lines[0]))
        w.writeheader()
        w.writerows(lines)


def fill(folder: Path, role: str) -> None:
    write(folder / "reviewer.csv", [{**r, "answer": "2026-01-15" if r["field"] == "date" else "SYNTHETIC"} for r in rows(folder / "reviewer.csv")])
    for name, form in kit.ROLES[role].items():
        done = {c: (allowed[0] if allowed else "SYNTHETIC") for c, allowed in form.decide.items()}
        extra = {form.explain[2]: "SYNTHETIC"} if form.explain else {}
        write(folder / f"{name}.csv", [{**r, **done, **extra} for r in rows(folder / f"{name}.csv")])


def test_forms_cover_every_register_line(folders):
    made = folders[1]
    n = lambda p, k: len(json.loads((ROOT / p).read_text())[k])   # noqa: E731
    assert made["clinical_safety"]["hazards"] == n("governance/hazards.json", "hazards")
    assert made["regulatory"]["functions"] == n("governance/capabilities.json", "capabilities")
    assert made["cardiology_statistics"]["methods"] == n("governance/clinical_model_registry.json", "models") + 3
    assert made["clinician_content"]["medibot_entries"] == 78 and made["clinician_content"]["cardiac_arrest_steps"] == 8
    assert all(v for forms in made.values() for v in forms.values())


def test_no_answer_is_proposed(folders):
    out, made = folders
    for role, forms in made.items():
        for name in forms:
            for r in rows(out / role / f"{name}.csv"):
                assert not any(r[c] for c in kit._empty(kit.ROLES[role][name])), (role, name)
        assert not any(r["answer"] for r in rows(out / role / "reviewer.csv"))
        text = (out / role / "READ_ME_FIRST.md").read_text(encoding="utf-8")
        assert "# For everyone" in text and all(f"`{name}.csv`" in text for name in forms), role


def test_the_checksum_is_the_one_the_application_reviews(folders):
    from chatbot.engine import MediBot
    from preventvital.knowledge.content_policy import entry_checksum, entry_keys
    served = {k: entry_checksum(e) for k, (_s, e) in entry_keys(MediBot().kb).items()}
    assert {r["id"]: r["checksum"] for r in rows(folders[0] / "clinician_content" / "medibot_entries.csv")} == served


def test_safety_texts_keep_the_emergency_numbers(folders):
    text = "\n".join(r["english"] for r in rows(folders[0] / "language_hindi" / "safety_texts.csv"))
    assert "112" in text and "14416" in text and "CPR" in text


@pytest.mark.parametrize("role", kit.ROLES)
def test_an_empty_folder_is_refused_and_a_filled_one_accepted(tmp_path, role):
    kit.make(tmp_path, [role])
    folder = tmp_path / role
    problems, _ = kit.check(folder)
    assert "reviewer.csv: name is empty" in problems and any("is empty" in p for p in problems if not p.startswith("reviewer"))
    fill(folder, role)
    assert kit.check(folder)[0] == []
    with pytest.raises(SystemExit, match="never overwritten"):
        kit.make(tmp_path, [role])


def test_wrong_changed_and_missing_lines_are_found(tmp_path):
    kit.make(tmp_path, ["clinician_content"])
    folder = tmp_path / "clinician_content"
    fill(folder, "clinician_content")
    path = folder / "medibot_entries.csv"
    good = rows(path)
    write(path, [{**good[0], "decision": "ok"}, {**good[1], "decision": "remove", "correction_or_reason": ""},
                 {**good[2], "text": "another text"}, *good[3:]])
    found = " | ".join(kit.check(folder)[0])
    assert "not one of approve, correct, remove" in found and "correction_or_reason is empty" in found and "not the present text" in found
    write(path, good[1:])
    assert "medibot_entries: lines are missing, added or moved" in kit.check(folder)[0]


def test_forms_stay_out_of_the_repository():
    with pytest.raises(SystemExit, match="outside the repository"):
        kit.make(ROOT / "forms", ["regulatory"])


def test_order_of_the_sources():
    qs = priority_sources.questions()
    parts = [{"question": q, "status": "answered", "sources": s} for q, s in zip(qs, [["a"], ["a", "b"], ["c"], ["a"]], strict=False)]
    parts += [{"question": q, "status": "insufficient_evidence", "sources": []} for q in qs[4:]]
    result = priority_sources.merge(parts)
    assert [(x["doc_key"], x["answers_fully_covered_so_far"]) for x in result["sources"]] == [("a", 2), ("b", 3), ("c", 4)]
    with pytest.raises(SystemExit, match="every question exactly once"):
        priority_sources.merge(parts[1:])
    kept = json.loads(priority_sources.OUT.read_text())
    assert kept["questions"] == len(qs) and kept["sources"][-1]["answers_fully_covered_so_far"] == kept["answered_with_sources"]


# ---------------------------------------------------------------------------------- Phase 14 preparation

PHASE14 = ROOT / "docs" / "clinical" / "phase14"


def test_phase14_library_form_holds_every_document_and_puts_safety_first(folders):
    lines = rows(folders[0] / "medical_library" / "documents.csv")
    assert len(lines) == len({x["id"] for x in lines}) == 1163
    tier = {x["id"]: x["tier"][0] for x in lines}
    assert [x["tier"][0] for x in lines] == sorted(tier.values())
    text = (PHASE14 / "CONTENT_REVIEW.md").read_text(encoding="utf-8")
    for t in "1234":
        assert f"| {sum(v == t for v in tier.values())} |" in next(x for x in text.splitlines() if x.startswith(f"| {t} | "))
    first = {r["id"] for r in rows(folders[0] / "clinician_content" / "sources.csv")}
    assert len(first) == 216 and {tier[k] for k in first} == {"1", "2"}
    assert len(rows(folders[0] / "medical_library" / "illustrations.csv")) == 95


def test_phase14_plan_covers_every_hazard_and_judges_none():
    plan = json.loads((ROOT / kit.PLAN).read_text(encoding="utf-8"))
    hazards = json.loads((ROOT / "governance/hazards.json").read_text(encoding="utf-8"))["hazards"]
    assert set(plan["hazard_evidence"]) == {h["id"] for h in hazards}
    for need in (*plan["hazard_evidence"].values(), *plan["hazard_candidates"]):
        assert need["studies"] and set(need["studies"]) <= set(plan["studies"])
        assert not {"severity", "probability", "acceptable"} & set(need)
    assert {x["status"] for x in plan["studies"].values()} == {"not_started"}
    assert all((ROOT / x["protocol"]).is_file() for x in plan["studies"].values())
    assert kit.PAGE.read_text(encoding="utf-8") == kit.hazard_page()


def test_phase14_matrix_agrees_with_the_release_gates():
    gates = [g["id"] for g in json.loads((ROOT / "governance/gates.json").read_text(encoding="utf-8"))["gates"]]
    caps = json.loads((ROOT / "governance/capabilities.json").read_text(encoding="utf-8"))["capabilities"]
    text = (PHASE14 / "ACCEPTANCE_MATRIX.md").read_text(encoding="utf-8")
    table = text.split("| Function | Use |")[1].split("\n\n")[0].splitlines()[2:]
    found = {(c := [x.strip() for x in line.strip("|").split("|")])[0].strip("`"): c[1:] for line in table}
    assert set(found) == {c["id"] for c in caps}
    for c in caps:
        assert found[c["id"]][:-1] == ["needed" if g in c["required_gates"] else "–" for g in gates]
