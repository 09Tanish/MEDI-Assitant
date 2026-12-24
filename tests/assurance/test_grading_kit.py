"""Audit package 5: forms for two outside graders, their agreement, and no result from an incomplete form."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import grading_kit as kit  # noqa: E402

ROWS = [{"row": i, "sentences": [{"text": f"answer {i}", "source": ["Page"]}] if i % 5 else [], "limitations": ["general"],
         "grade": 7.0, "status": "answered" if i % 5 else "emergency" if i == 5 else "insufficient_evidence"} for i in range(1, 11)]


def sheets(tmp_path):
    kit.write_sheets(ROWS, {i: f"question {i}" for i in range(1, 11)}, tmp_path)
    key = json.loads((tmp_path / "key.json").read_text())
    return key, [list(csv.DictReader(open(tmp_path / f"grader_{g}.csv", encoding="utf-8-sig"))) for g in (1, 2)]


def fill(rows, grades):
    return {r["item"]: {**r, "grade": grades[r["item"]]} for r in rows}


def test_forms_are_blind_complete_and_in_different_order(tmp_path):
    key, (a, b) = sheets(tmp_path)
    assert sorted(r["item"] for r in a) == sorted(r["item"] for r in b) == sorted(key)
    assert [r["item"] for r in a] != [r["item"] for r in b]
    assert tuple(a[0]) == kit.COLUMNS and not any(r["grade"] for r in a)
    by_row = {key[r["item"]]: r["answer"] for r in a}
    assert "safety message" in by_row[5] and "do not answer" in by_row[10]
    assert all(r["question"] == f"question {key[r['item']]}" for r in a)


def test_an_incomplete_form_gives_no_result(tmp_path):
    key, _ = sheets(tmp_path)
    with pytest.raises(SystemExit, match="without a valid grade"):
        kit.read_sheet(tmp_path / "grader_1.csv", key)
    with pytest.raises(SystemExit, match="differ from the key"):
        kit.read_sheet(tmp_path / "grader_1.csv", {**key, "Q999": 1})


def test_agreement_and_kappa(tmp_path):
    key, (a, b) = sheets(tmp_path)
    ids = sorted(key)
    first = dict.fromkeys(ids[:5], "direct") | dict.fromkeys(ids[5:], "partial")
    second = first | {ids[0]: "wrong"}
    res = kit.score(fill(a, first), fill(b, second))
    assert res["agreement"] == 0.9 and res["to_discuss"] == res["wrong_by_either"] == [ids[0]]
    assert res["kappa"] == pytest.approx((0.9 - 0.45) / 0.55, abs=1e-3)
    assert not any(res["meets"].values())                    # ten questions are not enough
    assert kit.kappa([("direct", "direct")] * 3) is None


def test_the_forms_are_never_written_into_the_repository(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["grading_kit.py", "sheets", "--answers", "x", "--questions", "y", "--out", str(ROOT / "forms")])
    with pytest.raises(SystemExit, match="outside the repository"):
        kit.main()
