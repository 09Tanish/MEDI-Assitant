#!/usr/bin/env python3
"""
Forms for the outside people of audit package 7, made from the project's own registers.

    python tools/review_kit.py make  --out FOLDER [--role clinical_safety]     one folder for each person
    python tools/review_kit.py check FOLDER/clinical_safety                    is a returned folder complete?
    python tools/review_kit.py hazard-page [--check]                           the hazard forms as a page to read (Phase 14)

Each folder holds a letter (docs/review/OUTSIDE_REVIEW_PACKAGE7.md), a page about the reviewer and forms that open in any
spreadsheet program. The white columns are empty: the kit proposes no severity, no class, no approval. `check` refuses a
form with a blank or unknown decision, a form without a named reviewer, and a form whose text is no longer the text of
the application. It approves nothing and changes nothing: a decision counts when the person records it, signed in, as
docs/review/OUTSIDE_REVIEW_PACKAGE7.md says. Returned folders hold names, so they stay out of the repository.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]

GUIDE = ROOT / "docs" / "review" / "OUTSIDE_REVIEW_PACKAGE7.md"
PLAN = "governance/phase14_validation_plan.json"
PAGE = ROOT / "docs" / "clinical" / "phase14" / "HAZARD_ASSESSMENT.md"
SCORE = ("1", "2", "3", "4", "5")
VERDICT = ("approve", "correct", "remove")
Row = dict[str, str]


def _json(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Form:
    rows: Callable[[], Iterator[Row]]
    decide: dict[str, tuple[str, ...]]          # column -> allowed answers; () = any text, but not blank
    explain: tuple[str, str, str] | None = None  # (column, answer that needs no explanation, column of the explanation)
    optional: tuple[str, ...] = ()               # empty columns that may stay empty


# ------------------------------------------------------------------------------------------------ what is reviewed

def hazards() -> Iterator[Row]:
    for h in _json("governance/hazards.json")["hazards"]:
        yield {"id": h["id"], "hazard": h["hazard"], "situation": h["hazardous_situation"], "harm": h["harm"],
               "causes": h["causes"], "controls_today": "\n".join(f"- {c['control']}" for c in h["existing_controls"]),
               "why_still_open": h["open_reason"]["text"], "evidence_needed": _evidence(h["id"])}


def _evidence(hazard: str) -> str:
    plan = _json(PLAN)
    need = plan["hazard_evidence"][hazard]
    return need["evidence_needed"] + "\nStudies: " + ", ".join(f"{k} {plan['studies'][k]['name']}" for k in need["studies"])


def hazard_candidates() -> Iterator[Row]:
    """Possible hazards that are not in the register. Only the clinical safety officer decides whether they become one."""
    for c in _json(PLAN)["hazard_candidates"]:
        yield {"id": c["id"], "hazard": c["hazard"], "situation": c["situation"], "possible_harm": c["possible_harm"],
               "why_not_covered_today": c["why_not_covered_today"]}


#: Order of work in the library, safety first. Rules on titles and subjects, not a judgement of any document.
URGENT = re.compile(r"emergenc|first.?aid|cardiac arrest|heart attack|stroke|suicid|self.?harm|crisis|poison|overdos|hypoglyc|anaphyla|"
                    r"seizure|chok|bleed|\bcpr\b|resuscit|\baed\b|defibrill|sepsis|\bshock\b|warning sign", re.I)
NUMBERS = {"biomarkers", "hypertension", "diabetes", "dyslipidemia", "cardiovascular", "kidney_health", "risk_models", "indian_guidelines",
           "population_health"}
TIERS = {1: "emergency, crisis, first aid, medicine", 2: "used in answers to basic questions, or shown by the original chat",
         3: "subjects with limits, targets and risk figures", 4: "all other subjects"}


def documents() -> Iterator[Row]:
    """All 1,163 documents: 1,085 of the library and the 78 entries of the original chat."""
    used = {x["doc_key"] for x in _json("knowledge/review/priority_sources.json")["sources"]}
    retired = {x["source_id"] for x in _json("knowledge/lifecycle/retired.json")["retired"]}      # never imported
    rows = []
    for p in sorted((ROOT / "knowledge/corpus").rglob("*.json")):
        if p.name.split("--", 1)[0] in retired:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        m, text = d["metadata"], json.dumps(d["sections"], sort_keys=True, ensure_ascii=False)
        urgent = m["category"] in ("cardiac_arrest", "mental_health") or URGENT.search(f"{m['title']} {m['doc_key']}")
        tier = 1 if urgent else 2 if m["doc_key"] in used else 3 if m["category"] in NUMBERS else 4
        rows.append((tier, {"id": m["doc_key"], "title": m["title"], "organization": m["organization"], "address": m.get("source_url") or "",
                            "published": m.get("publication_date") or "not stated", "subject": m["category"], "licence": m["license"],
                            "content_sha256": hashlib.sha256(text.encode()).hexdigest()}))
    for e in medibot_entries():
        tier = 1 if e["kind"] in ("first_aid", "medications") or URGENT.search(e["id"]) else 2
        rows.append((tier, {"id": e["id"], "title": e["text"].split("\n")[1], "organization": "original chat", "address": "form medibot_entries",
                            "published": "not stated", "subject": e["kind"], "licence": "text of the project", "content_sha256": e["checksum"]}))
    for tier, r in sorted(rows, key=lambda x: (x[0], x[1]["id"])):
        yield {"id": r.pop("id"), "tier": f"{tier}: {TIERS[tier]}", **r}


def illustrations() -> Iterator[Row]:
    for x in _json("assets/illustrations/sources.json")["assets"]:
        yield {"id": x["id"], "title": x["title"], "kind": x["kind"], "shown_with": ", ".join(x["topics"]), "text_for_blind_readers": x["alt"],
               "creator": x["creator"], "licence": x["license"], "source_page": x["source_page"]}


def _plain(value) -> str:
    if isinstance(value, dict):
        return "; ".join(f"{k}: {_plain(v)}" for k, v in value.items() if not k.startswith("_"))
    return "\n".join(f"- {_plain(v)}" for v in value) if isinstance(value, list) else str(value)


def medibot_entries() -> Iterator[Row]:
    from preventvital.knowledge.content_policy import entry_checksum, entry_keys
    kb = _json("database/medical_knowledge.json")
    for key, (section, entry) in entry_keys(kb).items():
        body = "\n\n".join(f"{k.replace('_', ' ').upper()}\n{_plain(v)}" for k, v in entry.items()
                           if k not in ("id", "sources", "aliases") and not k.startswith("_"))
        yield {"id": key, "kind": section, "text": body, "checksum": entry_checksum(entry),
               "sources": "\n".join(f"{x['title']} {x['url']}" for x in entry.get("sources", []))}


def symptoms() -> Iterator[Row]:
    kb = _json("database/medical_knowledge.json")
    for key, words in kb["symptom_lexicon"].items():
        used = [c["name"] for c in kb["conditions"] if key in c["symptoms"]]
        yield {"id": key, "words_people_use": ", ".join(words), "conditions_that_list_it": ", ".join(used) or "none"}


def arrest_steps() -> Iterator[Row]:
    from preventvital.knowledge.cardiac_arrest import STEPS
    for x in STEPS:
        yield {"id": x.key, "text": x.text, "what_the_source_says": x.support, "source": f"{x.source_id}, {x.location}"}


def sources() -> Iterator[Row]:
    from preventvital.knowledge.corpus import load_manifests
    known = {m.doc_key: m for m in load_manifests()}
    where: dict[str, str] = {}
    for p in sorted((ROOT / "knowledge/review/packages").glob("*.json")):
        for x in _json(str(p.relative_to(ROOT))).get("sources", []):
            if "doc_key" in x:
                where.setdefault(x["doc_key"], p.stem)
    order = _json("knowledge/review/priority_sources.json")
    for n, x in enumerate(order["sources"], 1):
        m = known.get(x["doc_key"])
        yield {"order": str(n), "id": x["doc_key"], "title": m.title if m else "MediBot entry, see medibot_entries",
               "organization": m.organization if m else "", "address": (m.url or "") if m else "",
               "published": (m.publication_date or "not stated") if m else "", "specialty": where.get(x["doc_key"], "general_medicine"),
               "answers_that_use_it": str(x["answers_that_use_it"]),
               "answers_covered_up_to_here": f"{x['answers_fully_covered_so_far']} of {order['answered_with_sources']}"}


#: One message that leads to each safety answer. The form shows the answer, not the message.
PROBES = {"heart": "severe chest pain", "cardiac arrest": "he is not breathing", "crisis": "i want to kill myself",
          "stroke": "face drooping slurred speech", "seizure": "she is having a seizure", "bleeding": "heavy bleeding wont stop",
          "choking": "he is choking", "poisoning": "she swallowed poison", "breathing": "i can not breathe properly",
          "allergy": "throat swelling after a bee sting"}


def safety_texts() -> Iterator[Row]:
    from chatbot.engine import MediBot
    from preventvital.knowledge import multilingual, safety
    bot = MediBot()
    seen: set[str] = set()
    answers = {k: safety.precheck(bot, text).response for k, text in PROBES.items()}
    if missing := [k for k, r in answers.items() if not r]:
        raise SystemExit(f"no safety answer for: {', '.join(missing)}")
    for name, r in {**answers, "possible emergency, not clear which": safety.general_emergency()}.items():
        parts = [r["title"]]
        for b in r["blocks"]:
            parts += [b.get("title"), b.get("text"), *(x for x in b.get("items", []) if isinstance(x, str))]   # links to sources are no text
        for text in parts:
            if text and text not in seen:
                seen.add(text)
                yield {"id": f"S{len(seen):02d}", "shown_for": name, "english": text}
    for text in (multilingual.LANGUAGE_NOTICE, multilingual.UNSUPPORTED_LANGUAGE_TEXT):
        seen.add(text)
        yield {"id": f"S{len(seen):02d}", "shown_for": "messages in Hindi or Telugu", "english": text}


def capabilities() -> Iterator[Row]:
    claims = _json("governance/claims.json")["claims"]
    for c in _json("governance/capabilities.json")["capabilities"]:
        yield {"id": c["id"], "function": c["name"], "state_today": c["enforcement"].replace("_", " "),
               "what_the_project_says_about_it": "\n".join(f"- {x['exact_claim']}" for x in claims if x["capability"] == c["id"]) or "no claim"}


def methods() -> Iterator[Row]:
    for m in _json("governance/clinical_model_registry.json")["models"]:
        yield {"id": m["model_id"], "method": m["name"], "state_today": m["implementation_status"].replace("_", " "),
               "evidence_for_india": m["indian_applicability"], "known_limits": _plain(m["limitations"])}
    for key, name, doc in (("vital_score", "Vital Score", "VITAL_SCORE_METHODOLOGY"), ("risk_rules", "Health risk rules", "RISK_RULE_METHODOLOGY"),
                           ("programs", "Matching of prevention programs", "PROGRAM_ELIGIBILITY_METHODOLOGY")):
        yield {"id": key, "method": name, "state_today": "engine built, no approved configuration", "evidence_for_india": "none",
               "known_limits": f"Only synthetic configurations exist. See docs/clinical/{doc}.md"}


def health_inputs() -> Iterator[Row]:
    from preventvital.health import catalogue as cat
    for k in cat.KINDS.values():
        yield {"id": k.key, "input": k.label, "entered_as": ", ".join(f"{c.label} ({c.canonical_unit})" for c in k.components),
               "where_from": "measured by the person"}
    for group, where in ((cat.LIFESTYLE, "told by the person"), (cat.HISTORY, "medical history told by the person")):
        for key, fields in group.items():
            yield {"id": key, "input": key.replace("_", " "), "entered_as": ", ".join(f.replace("_", " ") for f in fields if f != "note"),
                   "where_from": where}


def _guide_list(heading: str) -> Iterator[Row]:
    """The numbered lines below one heading of the guide."""
    part = GUIDE.read_text(encoding="utf-8").split(f"### {heading}\n")[1].split("\n#")[0]
    for n, text in re.findall(r"^(\d+)\. (.+(?:\n   .+)*)", part, re.M):
        yield {"id": n, "question": re.sub(r"\s+", " ", text)}


def questions(heading: str) -> Callable[[], Iterator[Row]]:
    return lambda: _guide_list(heading)


# ------------------------------------------------------------------------------------------------ who gets what

CONTENT = {"decision": VERDICT}
WHY = ("decision", "approve", "correction_or_reason")


def _asks(heading: str) -> Form:
    return Form(questions(heading), {"answer": (), "basis": ()})


def _tasks(outcomes: tuple[str, ...]) -> Form:
    return Form(questions("Critical tasks"), {"result": outcomes}, ("result", outcomes[0], "what_happened"))


ROLES: dict[str, dict[str, Form]] = {
    "clinical_safety": {"hazards": Form(hazards, {"severity_1_to_5": SCORE, "probability_1_to_5": SCORE,
                                                  "acceptable": ("yes", "no")}, ("acceptable", "yes", "what_is_missing")),
                        "hazard_candidates": Form(hazard_candidates, {"register_as_hazard": ("yes", "no")}, ("register_as_hazard", "yes", "reason")),
                        "scale": _asks("Scale")},
    "medical_library": {"documents": Form(documents, {"decision": ("approve", "reject", "not_my_field", "not_read_yet"),
                                                      "right_to_use_confirmed": ("yes", "no", "not_my_field", "not_read_yet")},
                                          ("decision", "approve", "reason_or_next_reviewer")),
                        "illustrations": Form(illustrations, {"decision": (*VERDICT, "not_my_field", "not_read_yet")},
                                              ("decision", "approve", "correction_or_reason"))},
    "clinician_content": {"medibot_entries": Form(medibot_entries, CONTENT, WHY), "symptoms": Form(symptoms, CONTENT, WHY),
                          "cardiac_arrest_steps": Form(arrest_steps, CONTENT, WHY),
                          "sources": Form(sources, {"decision": ("approve", "reject", "not_my_field")}, ("decision", "approve", "reason"))},
    "language_hindi": {"safety_texts": Form(safety_texts, {"translation": (), "understood_by_a_lay_reader": ("yes", "no")},
                                            ("understood_by_a_lay_reader", "yes", "comment"))},
    "language_telugu": {"safety_texts": Form(safety_texts, {"translation": (), "understood_by_a_lay_reader": ("yes", "no")},
                                             ("understood_by_a_lay_reader", "yes", "comment"))},
    "regulatory": {"functions": Form(capabilities, {"medical_device": ("yes", "no", "cannot_say_yet"), "class": ("A", "B", "C", "D", "none"),
                                                    "basis": ()}, None, ("wording_or_change_that_would_alter_this",))},
    "cardiology_statistics": {"methods": Form(methods, {"needed_for_first_release": ("yes", "no", "later")},
                                              ("needed_for_first_release", "no", "clinical_owner_and_condition")),
                              "health_inputs": Form(health_inputs, {"use": ("yes", "no")}, ("use", "no", "in_which_method_and_how_old_at_most")),
                              "model_limits": _asks("Model limits")},
    "laboratory": {"study_decisions": _asks("Laboratory study")},
    "usability": {"session": _tasks(("alone", "with_help", "not_done", "wrong_and_did_not_notice"))},
    "screen_reader": {"session": _tasks(("alone", "with_help", "not_done", "wrong_and_did_not_notice"))},
    "licence_lawyer": {"questions": _asks("Licence questions")},
    "privacy_lawyer": {"questions": _asks("Privacy questions")},
    "penetration_tester": {"rules_of_the_test": _asks("Test agreement")},
    "abdm_specialist": {"questions": _asks("Health record exchange")},
}
REVIEWER = {"name": "", "qualification": "", "registration_number": "", "relation_to_the_project": "", "conflict_of_interest": "",
            "date": "YYYY-MM-DD", "version_reviewed": ""}


def _write(path: Path, rows: list[Row]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:       # the mark makes spreadsheet programs read Hindi and Telugu
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _read(path: Path) -> list[Row]:
    if not path.is_file():
        raise SystemExit(f"missing: {path.name}")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]


def _empty(form: Form) -> list[str]:
    return [*form.decide, *([form.explain[2]] if form.explain else []), *form.optional]


def letter(role: str) -> str:
    text = GUIDE.read_text(encoding="utf-8")
    general = text.split("## For everyone\n")[1].split("\n## ")[0]
    own = next((p for p in text.split("\n## ")[1:] if f"`{role}`" in p.split("\n", 1)[0]), None)
    if own is None:
        raise SystemExit(f"no letter for {role} in {GUIDE.name}")
    return f"# {own.strip()}\n\n# For everyone\n{general.rstrip()}\n"


def make(out: Path, roles: list[str]) -> dict[str, dict[str, int]]:
    if out.resolve().is_relative_to(ROOT):
        raise SystemExit("choose a folder outside the repository: returned forms hold names")
    made: dict[str, dict[str, int]] = {}
    for role in roles:
        folder = out / role
        if folder.exists() and any(folder.iterdir()):
            raise SystemExit(f"{folder} is not empty; filled forms are never overwritten")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "READ_ME_FIRST.md").write_text(letter(role), encoding="utf-8")
        _write(folder / "reviewer.csv", [{"field": k, "answer": "", "format": v} for k, v in REVIEWER.items()])
        for name, form in ROLES[role].items():
            rows = [{**r, **dict.fromkeys(_empty(form), "")} for r in form.rows()]
            _write(folder / f"{name}.csv", rows)
            made.setdefault(role, {})[name] = len(rows)
    return made


def check(folder: Path) -> tuple[list[str], dict[str, dict[str, dict[str, int]]]]:
    """Problems of a returned folder, and how often each answer was given."""
    if folder.name not in ROLES:
        raise SystemExit(f"unknown role {folder.name}; one of {', '.join(ROLES)}")
    problems: list[str] = []
    who = {r["field"]: r["answer"] for r in _read(folder / "reviewer.csv")}
    problems += [f"reviewer.csv: {k} is empty" for k in REVIEWER if not who.get(k)]
    try:
        if who.get("date") and date.fromisoformat(who["date"]) > date.today():
            problems.append("reviewer.csv: the date is in the future")
    except ValueError:
        problems.append("reviewer.csv: the date is not in the form YYYY-MM-DD")
    counts: dict[str, dict[str, dict[str, int]]] = {}
    for name, form in ROLES[folder.name].items():
        given = _read(folder / f"{name}.csv")
        now = [{k: v.strip() for k, v in r.items()} for r in form.rows()]
        if [r.get("id") for r in given] != [r["id"] for r in now]:
            problems.append(f"{name}: lines are missing, added or moved")
            continue
        for g, n in zip(given, now, strict=True):
            if any(g.get(k, "").replace("\r\n", "\n") != v for k, v in n.items()):
                problems.append(f"{name} {n['id']}: the text shown is not the present text of the application")
            for col, allowed in form.decide.items():
                if not g.get(col) or (allowed and g[col] not in allowed):
                    problems.append(f"{name} {n['id']}: {col} is empty" + (f" or not one of {', '.join(allowed)}" if allowed else ""))
            if form.explain and g.get(form.explain[0]) not in ("", None, form.explain[1]) and not g.get(form.explain[2]):
                problems.append(f"{name} {n['id']}: {form.explain[2]} is empty")
        counts[name] = {c: dict(Counter(g.get(c, "") for g in given)) for c, allowed in form.decide.items() if allowed}
    return problems, counts


def hazard_page() -> str:
    """The register, the evidence still needed and empty fields for the reviewer, as one page."""
    plan, cell = _json(PLAN), lambda t: str(t).replace("|", "/").replace("\n", " ")
    out = ["# Hazard assessment forms (Phase 14, CV-02)", "",
           "Made by `python tools/review_kit.py hazard-page` from `governance/hazards.json` and `governance/phase14_validation_plan.json`; do not",
           "edit it by hand. The forms to fill in are the tables that `tools/review_kit.py make --role clinical_safety` writes. How the officer",
           "works with them: [REVIEWER_KIT.md](REVIEWER_KIT.md), section 5.", "",
           "**No severity, no probability and no acceptance is proposed.** The fields for them are empty because no qualified person has judged a",
           "hazard. \"Evidence needed\" is the developer's proposal, and the officer may ask for more. The remaining risk of every hazard is",
           "**not evaluated**.", "",
           "Emergency figures quoted below come from the developer's own messages: configuration, date and earlier uses are in",
           "[EMERGENCY_FIGURES.md](../../evaluation/EMERGENCY_FIGURES.md).", ""]
    hs = _json("governance/hazards.json")["hazards"]
    for cap in dict.fromkeys(h["capability"] for h in hs):
        out += [f"## {cap.replace('_', ' ')}", ""]
        for h in (x for x in hs if x["capability"] == cap):
            need = plan["hazard_evidence"][h["id"]]
            out += [f"### {h['id']}: {cell(h['hazard'])}", "",
                    f"* **Situation:** {cell(h['hazardous_situation'])}", f"* **Possible harm:** {cell(h['harm'])}",
                    f"* **Controls today:** {'; '.join(cell(c['control']) for c in h['existing_controls'])}",
                    f"* **What remains:** {cell(h['open_reason']['text'])}",
                    f"* **Evidence needed:** {cell(need['evidence_needed'])} ({', '.join(need['studies'])})",
                    "* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____", ""]
    out += ["## Possible new hazards", "", "Noticed after the register was last changed. They are **not** in the register, which still holds "
            f"{len(hs)} hazards. The officer decides.", "", "| | Possible hazard | Situation | Possible harm | Why the register may not cover it | Register? |",
            "|---|---|---|---|---|---|"]
    out += [f"| {c['id']} | {cell(c['hazard'])} | {cell(c['situation'])} | {cell(c['possible_harm'])} | {cell(c['why_not_covered_today'])} | ____ |"
            for c in plan["hazard_candidates"]]
    out += ["", "## Codes of studies and reviews", "", "| Code | What | Protocol | State |", "|---|---|---|---|"]
    out += [f"| {k} | {v['name']} | [{Path(v['protocol']).name}]({Path(v['protocol']).name}) | {v['status'].replace('_', ' ')} |"
            for k, v in plan["studies"].items()]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--out", required=True, type=Path)
    m.add_argument("--role", choices=ROLES, action="append")
    c = sub.add_parser("check")
    c.add_argument("folder", type=Path)
    h = sub.add_parser("hazard-page")
    h.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.cmd == "hazard-page":
        if a.check:
            return 0 if PAGE.is_file() and PAGE.read_text(encoding="utf-8") == hazard_page() else 1
        PAGE.write_text(hazard_page(), encoding="utf-8")
        return 0
    if a.cmd == "make":
        for role, forms in make(a.out, a.role or list(ROLES)).items():
            print(role + ":", ", ".join(f"{k} ({n} lines)" for k, n in forms.items()))
        return 0
    problems, counts = check(a.folder.resolve())
    for p in problems[:40]:
        print("-", p)
    if len(problems) > 40:
        print(f"... and {len(problems) - 40} more")
    print(json.dumps(counts, indent=1))
    print("not complete" if problems else "complete. This is a check of the form, not an approval: the reviewer records each decision signed in.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
