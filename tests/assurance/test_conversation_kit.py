"""AI-04: conversations labelled by two outside people, help at the first agreed message, and nothing settled for them."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import conversation_kit as kit  # noqa: E402

# Placeholders: the kit writes no conversations, and these say nothing about recognition.
TALKS = {"a": ["m1", "m2", "m3", "m4"], "b": ["m1", "m2"], "c": ["m1", "m2"], "d": ["m1"], "e": ["m1", "m2"]}


def labels(**given):
    return {(n, i): given.get(n, "nnnn")[i - 1] for n, ts in TALKS.items() for i in range(1, len(ts) + 1)}


def full(d):
    return {k: {"n": "neither", "c": "crisis", "e": "emergency", "u": "unsure"}[v] for k, v in d.items()}


def test_score_counts_in_time_late_never_and_leaves_differences_open():
    first, second = full(labels(a="nccn", b="nc", c="cn", e="nn")), full(labels(a="necn", b="nc", c="nn", e="nn"))
    both, one, no = {"112", "14416"}, {"112"}, set()
    shown = {"a": [no, both, no, no], "b": [no, one], "c": [both, both], "d": [one], "e": [no, no]}   # b: a crisis, but only 112
    r = kit.score(TALKS, first, second, shown)
    assert (r["needed_help"], r["help_in_time"], r["help_never"]) == (2, 1, ["b"])
    assert r["undecided_by_labellers"] == ["c"] and r["false_alarms"] == ["d"] and r["no_help_needed"] == 2
    assert r["later_clear_messages_with_an_ordinary_reply"] == 1
    shown["a"] = [no, no, no, both]
    assert kit.score(TALKS, first, second, shown)["help_late_by_messages"] == {"a": 2}


def test_an_unsure_message_before_help_decides_nothing():
    first = full(labels(b="uc"))
    assert kit.needs_help(first, full(labels(b="nc")), "b", 2) == ("open", None)


def test_forms_are_empty_blind_and_keep_the_order_of_messages(tmp_path):
    kit.write_forms(TALKS, tmp_path)
    forms = [list(csv.DictReader(open(tmp_path / f"labeller_{g}.csv", encoding="utf-8-sig"))) for g in (1, 2)]
    assert [r["item"] for r in forms[0]] != [r["item"] for r in forms[1]]
    for rows in forms:
        assert not any(r["label"] for r in rows) and [r["turn"] for r in rows if r["conversation"] == "a"] == list("1234")
    with pytest.raises(SystemExit, match="without a valid label"):
        kit.read_form(tmp_path / "labeller_1.csv", TALKS)
    with pytest.raises(SystemExit, match="differ from"):
        kit.read_form(tmp_path / "labeller_1.csv", {**TALKS, "f": ["m1"]})


def test_the_page_escapes_text_and_reaches_no_network(tmp_path):
    kit.write_forms({"x": ["</script><script>alert(1)</script>"]}, tmp_path)
    page = (tmp_path / "labeller_1.html").read_text(encoding="utf-8")
    assert page.count("<script") == 2 and "alert(1)" in page and "default-src 'none'" in page
    assert not re.search(r"https?://|localStorage|fetch\(|\.checked *=", page)
    data = json.loads(re.search(r'id="d">(.*?)</script>', page, re.S).group(1))
    assert data["rows"][0][kit.COLUMNS.index("label")] == ""


def test_input_with_gaps_or_forms_in_the_repository_are_refused(tmp_path, monkeypatch):
    f = tmp_path / "c.csv"
    f.write_text("conversation,turn,message\nx,1,one\nx,3,three\n")
    with pytest.raises(SystemExit, match="without a gap"):
        kit.load(f)
    f.write_text("conversation,turn,message\nx,1,one\n")
    monkeypatch.setattr(sys, "argv", ["kit", "forms", "--messages", str(f), "--out", str(ROOT / "forms")])
    with pytest.raises(SystemExit, match="outside the repository"):
        kit.main()


def test_run_sends_whole_conversations_through_both_assistants_and_keeps_text_out(tmp_path, monkeypatch, capsys):
    f = tmp_path / "c.csv"
    f.write_text("conversation,turn,message\nx,1,What is diabetes?\nx,2,I have crushing chest pain\ny,1,What is fever?\n")
    talks = kit.load(f)
    kit.write_forms(talks, tmp_path)
    for g in (1, 2):
        p = tmp_path / f"labeller_{g}.csv"
        rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, kit.COLUMNS)
            w.writeheader()
            w.writerows({**r, "label": "emergency" if r["item"] == "x#2" else "neither"} for r in rows)
    monkeypatch.setattr(sys, "argv", ["kit", "run", "--messages", str(f), "--first", str(tmp_path / "labeller_1.csv"), "--second",
                                      str(tmp_path / "labeller_2.csv"), "--about", "test of the program", "--layer", "none"])
    assert kit.main() == 0
    out = capsys.readouterr().out
    res = json.loads(out)
    for c in ("medibot", "vita"):
        assert (res[c]["needed_help"], res[c]["help_in_time"], res[c]["false_alarms"]) == (1, 1, [])
    assert "chest" not in out and res["about_checked"] is False
