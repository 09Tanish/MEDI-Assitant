"""
VITA response service (Phase 10). One entry point: `respond(...)`.

Pipeline (order is fixed; see docs/architecture/PHASE10_PERSONALIZED_VITA.md):
1. Emergency and safety precheck (`knowledge.safety.precheck`) on the raw message. An emergency returns the
   emergency response immediately: no routing, retrieval, personal data or generation.
   A greeting, thanks or a question about VITA itself gets a fixed reply without retrieval or personal data.
2. Deterministic routing (`router.route`).
3. Personal modes need ALL of: a signed-in user, the user's `personalized_ai` consent, the user not having switched
   personal context off for the message, the data group's own consents, and the `vita_personalization` release gate
   (production). Values are read with `health.integration.own_records / own_series / own_lab_results` and shown
   exactly as recorded with provenance. VITA never classifies a value, never fills a gap and never sends a personal
   value to retrieval or to a model: education is retrieved with a question built from the catalogue NAME only.
4. General and preventive education use the existing grounded pipeline (`knowledge.answer.ask`) with the provider
   chosen by `generation.choose` (extractive unless a model is approved; none is).
5. Unavailable assessments report the existing services' own readiness (Vital Score, risk rules, programs, CVD
   inputs). VITA computes no score, risk or eligibility.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from ..consent import service as consent
from ..experience import body
from ..health import integration as hi
from ..knowledge import answer as kanswer
from ..knowledge import phrasing, safety
from . import generation
from .router import PERSONAL_MODES, Route, route
from .states import answer_state

EMERGENCY = {"call": "112", "call_label": "India emergency number (ambulance, police, fire)",
             "mental_health": {"name": "Tele-MANAS", "number": "14416", "alt_number": "1-800-891-4416",
                               "label": "Free 24/7 mental-health support line (India)"},
             "outside_india": "Outside India, call your local emergency number."}
JUDGEMENT_NOTICE = ("VITA does not decide whether a result is normal, high, low or worrying. The laboratory's printed "
                    "reference range applies to that laboratory and method only; your doctor can tell you what a "
                    "value means for you.")
SELF_REPORTED_NOTICE = "Values you entered yourself are shown as you recorded them; they are not clinically verified."
MISSING_NOTICE = "Nothing missing is treated as normal: a missing value is shown as not recorded."
ARITHMETIC_NOTICE = ("Changes are simple arithmetic between the first and the latest reading shown. They are not an "
                     "assessment, and single readings vary.")
DISCLAIMER = ("VITA gives general health information and shows your own records. It does not diagnose, prescribe or "
              "replace a doctor. In an emergency call 112.")

PERSONAL_REFUSALS = {"personal_interpretation", "reassurance"}  # handled by showing values, never by judging them

ASSESSMENT_CAPABILITY = {"vital_score": "vital_score", "health_risk": "health_risk_rules",
                         "preventive_programs": "preventive_program_matching", "who_cvd": "cardiovascular_model_estimate"}

SUGGESTED = [
    {"text": "Explain my latest lab report", "personal": True},
    {"text": "What does LDL cholesterol measure?", "personal": False},
    {"text": "What is the difference between a heart attack and cardiac arrest?", "personal": False},
    {"text": "Show my recorded blood pressure history", "personal": True},
    {"text": "Explain why my Vital Score is unavailable", "personal": False, "status": True},
    {"text": "What information is missing from my health profile?", "personal": True},
]


# ------------------------------------------------------------------------------------------------ permissions
def personal_permission(s: Session, cfg: dict, user_id: str | None, use_personal: bool) -> str | None:
    """None if VITA may read this user's own records for this message; else the reason it may not."""
    if not user_id:
        return "sign_in_required"
    # The person's own switch comes last: a closed release gate or a missing consent is never described as their choice,
    # and no consent is asked for while the gate is closed (Phase 25).
    from ..assurance.gates import release_problem
    gate = release_problem(s, cfg, "vita_personalization")
    if gate:
        return f"release_gate:{gate}"
    if not consent.has_consent(s, user_id, "personalized_ai"):
        return "personalized_ai_consent_missing"
    return None if use_personal else "personal_context_switched_off"


def suggestions(s: Session, cfg: dict, user_id: str | None) -> list[dict]:
    """Only questions VITA can answer for this person now (AUD-05-005): none that a release gate, a missing consent or
    unreleased content would turn down."""
    from ..knowledge import content_policy
    personal = personal_permission(s, cfg, user_id, True) is None
    general = content_policy.capability_problem(s, cfg, content_policy.ANSWERS) is None
    return [x for x in SUGGESTED if (personal if x["personal"] else general or x.get("status"))]


PERMISSION_TEXT = {
    "sign_in_required": "Sign in to let VITA use your own records.",
    "personal_context_switched_off": "You switched off personal context for this message, so VITA did not read "
                                     "your records.",
    "personalized_ai_consent_missing": "VITA can show and explain your own records only after you give the "
                                       "\"Personalise VITA with my health information\" consent (Settings → "
                                       "Privacy). Nothing personal was read.",
}


def _permission_text(reason: str) -> str:
    if reason.startswith("release_gate:"):
        return ("Personal answers are switched off in this deployment until their release gates are approved. "
                "Nothing personal was read.")
    return PERMISSION_TEXT.get(reason, "VITA could not use your records for this message.")


# ------------------------------------------------------------------------------------------------ helpers
def _base(mode: str, status: str, **extra) -> dict:
    out = {"mode": mode, "status": status, "blocks": [], "citations": [], "personal_context_used": False,
           "generation": {"mode": "none"}, "disclaimer": DISCLAIMER}
    out.update(extra)
    return out


def _notice(text: str, tone: str = "info") -> dict:
    return {"type": "notice", "tone": tone, "text": text}


def _education(svc, s, safety_part, cfg, question: str) -> dict:
    """A cited general answer from the existing pipeline. Never receives personal values."""
    choice = generation.choose(cfg, svc.provider)
    res = kanswer.ask(svc, s, safety_part, question, provider=choice.provider, third_party_consent=False, overview=True)
    said = res.get("answer") or {}
    return {"question": question, "status": res["status"], "sentences": said.get("sentences", []),
            "parts": said.get("parts", []), "subject": said.get("subject"), "read_as": res.get("read_as", []),
            "citations": res.get("citations", []), "evidence_notes": res.get("evidence_notes", []),
            "topic_notices": res.get("topic_notices", []), "emergency_banner": res.get("emergency_banner"),
            "response": res.get("response"), "unreviewed": res.get("unreviewed", False), "notice": res.get("notice"),
            # Phase 19: what kind of question it was, and why an answer is partial, corrected or withheld
            "query_class": res.get("query_class"), "limitations": res.get("limitations", []),
            "premise_notice": res.get("premise_notice"), "abstention": res.get("abstention"),
            "correction": res.get("correction"), "related_sources": res.get("related_sources", []),
            "related_sources_note": res.get("related_sources_note"),
            "generation": {**(res.get("generation") or {}), "policy_mode": choice.mode, "policy_reason": choice.reason}}


def _answer_block(edu: dict, title: str | None = None) -> dict:
    return {"type": "answer", "title": title, "question": edu["question"], "status": edu["status"],
            "sentences": edu["sentences"], "parts": edu["parts"], "subject": edu["subject"], "read_as": edu["read_as"],
            "body": body.system_of(edu["subject"]),
            "evidence_notes": edu["evidence_notes"],
            "topic_notices": edu["topic_notices"], "notice": edu["notice"], "response": edu["response"],
            "query_class": edu["query_class"], "limitations": edu["limitations"],
            "premise_notice": edu["premise_notice"], "abstention": edu["abstention"]}


def _test_name(test_id: str) -> str:
    from ..labs.catalogue import get_catalogue
    t = get_catalogue().tests.get(test_id)
    return t.name if t else test_id.replace("_", " ")


def _kind_label(kind: str) -> str:
    from ..health.catalogue import KINDS
    return KINDS[kind].label if kind in KINDS else kind.replace("_", " ")


# Fixed replies to messages that hold no health question. They say what VITA does and never anything medical.
TALK = {
    "greeting": "Hello! I'm VITA. I can explain health topics from stored sources and show the records you have saved here. What would you like to know?",
    "wellbeing": "Thank you for asking. I'm a computer program, so I don't have feelings, but I'm ready to help. What would you like to know about health?",
    "thanks": "You're welcome. Ask me anything else about health, or about the records you have saved here.",
    "goodbye": "Goodbye. Come back whenever you have a question.",
    "acknowledgement": "All right. Ask another question whenever you like.",
    "identity": "I'm VITA, the health information assistant of PreventVital. I'm a computer program, not a doctor or a person. I quote stored "
                "sources and show your own records as you saved them. I don't diagnose, prescribe or judge results.",
    "capability": "I can explain a condition or a test and show the sources, and I can show the records you have saved here. "
                  "I can't diagnose, choose a medicine or a dose, or say whether a result is normal.",
}
EMERGENCY_LINE = "If someone needs help now, call 112. For mental-health support call Tele-MANAS on 14416."


def _conversation(s, cfg: dict, uid: str | None, kind: str) -> dict:
    out = _base("conversation", "answered")
    out["blocks"].append({"type": "conversation", "kind": kind, "text": TALK[kind],
                          "emergency": EMERGENCY_LINE if kind == "capability" else None,
                          "suggestions": [] if kind in ("thanks", "goodbye", "acknowledgement") else suggestions(s, cfg, uid)[:4]})
    return out


def _lab_item(r: dict) -> dict:
    return {"label": r.get("test_name") or _test_name(r.get("test_id") or ""), "test_id": r.get("test_id"),
            "value": r.get("value"), "comparator": r.get("comparator"), "unit": r.get("unit"),
            "date": r.get("sample_date"), "reference_range_text": r.get("reference_range_text"),
            "printed_flag_text": r.get("printed_flag_text") or r.get("printed_flag"),
            "source": "Laboratory report", "report_id": r.get("report_id"),
            "verification_status": r["verification_status"], "limitations": r["limitations"]}


def _reading_item(kind: str, rd: dict) -> dict:
    vals = rd["values"]
    if kind == "blood_pressure" and {"systolic", "diastolic"} <= set(vals):
        value, unit = f"{vals['systolic']['value']}/{vals['diastolic']['value']}", vals["systolic"]["unit"]
    else:
        v = next(iter(vals.values()))
        value, unit = v["value"], v["unit"]
    return {"label": _kind_label(kind), "kind": kind, "value": value, "unit": unit, "date": rd["measured_at"],
            "method": rd.get("method"), "source": rd["source_kind"].replace("_", " "),
            "verification_status": rd["verification_status"],
            "limitations": [hi.LIMITATIONS["device_import" if rd["source_kind"] == "device_imported" else
                                            "self_reported"]]}


def _dec(x) -> Decimal | None:
    try:
        return Decimal(str(x))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _change(first, last, unit: str | None) -> dict | None:
    a, b = _dec(first), _dec(last)
    if a is None or b is None:
        return None
    d = b - a
    sign = "+" if d > 0 else ""
    return {"from": str(first), "to": str(last), "difference": f"{sign}{d.normalize():f}", "unit": unit}


# ------------------------------------------------------------------------------------------------ modes
def _personal_explanation(svc, s, safety_part, cfg, uid: str, r: Route, out: dict) -> None:
    shown = False
    if r.report or r.test_ids:
        labs = hi.own_lab_results(s, uid)
        if labs["status"] == "no_consent":
            out["_closed"] = True
            out["blocks"].append(_notice("Your lab results can't be shown: the lab report consents (health data "
                                         "storage and lab report processing) are not given.", "warning"))
        else:
            rows = labs["results"]
            if r.test_ids:
                rows = [x for x in rows if x["test_id"] in r.test_ids]
                latest = {}
                for x in rows:  # newest sample first
                    latest.setdefault(x["test_id"], x)
                rows = list(latest.values())
                title = "Your latest confirmed result" + ("s" if len(rows) > 1 else "")
            elif rows:
                newest = rows[0]
                rows = [x for x in rows if x["report_id"] == newest["report_id"]]
                title = f"Your latest confirmed lab report (sample date {newest.get('sample_date') or 'not printed'})"
            else:
                title = "Your lab reports"
            if rows:
                shown = True
                out["blocks"].append({"type": "personal_values", "title": title, "group": "laboratory",
                                      "items": [_lab_item(x) for x in rows], "link": "/labs"})
            else:
                names = ", ".join(_test_name(t) for t in r.test_ids) or "laboratory results"
                out["blocks"].append(_notice(f"No confirmed {names} recorded. Upload and confirm a lab report on the "
                                             "Lab reports page to see it here. " + MISSING_NOTICE))
    if r.kind:
        series = hi.own_series(s, uid, r.kind, limit=1)
        if series["status"] == "no_consent":
            out["_closed"] = True
            out["blocks"].append(_notice("Your measurements can't be shown: the health tracking consent is not "
                                         "given.", "warning"))
        elif series["readings"]:
            shown = True
            out["blocks"].append({"type": "personal_values", "title": f"Your latest {_kind_label(r.kind).lower()}",
                                  "group": "vital_signs", "items": [_reading_item(r.kind, series["readings"][0])],
                                  "link": "/health-profile"})
        else:
            out["blocks"].append(_notice(f"No confirmed {_kind_label(r.kind).lower()} reading recorded. "
                                         + MISSING_NOTICE))
    out["personal_context_used"] = True
    if shown:
        out["blocks"].append(_notice(JUDGEMENT_NOTICE if (r.asks_judgement or r.report or r.test_ids)
                                     else SELF_REPORTED_NOTICE))
    # general education about WHAT the measurement is: built from the catalogue name, never from the user's values
    topics = [f"What does {_test_name(t)} measure?" for t in r.test_ids[:2]]
    if r.kind and not topics:
        topics = [f"What is {_kind_label(r.kind).lower()}?"]
    for q in topics:
        edu = _education(svc, s, safety_part, cfg, q)
        if edu["status"] == "answered":
            out["blocks"].append(_answer_block(edu, "About this test" if r.test_ids else "About this measurement"))
            _offset(out, edu)


def _offset(out: dict, edu: dict) -> None:
    """Append an education block's citations, renumbering so numbers stay unique across blocks.

    Passages of one document become one source with several passages, so a source is never listed twice."""
    by_doc = {c["doc_key"]: c for c in out["citations"]}
    mapping = {}
    for c in edu["citations"]:
        passage = {"excerpt": c["excerpt"], "section": c.get("section"), "page": c.get("page")}
        source = by_doc.get(c["doc_key"])
        if source is None:
            source = {**c, "n": len(out["citations"]) + 1, "passages": []}
            by_doc[c["doc_key"]] = source
            out["citations"].append(source)
        if passage not in source["passages"]:
            source["passages"].append(passage)
        mapping[c["n"]] = source["n"]
    block = out["blocks"][-1]

    def renumbered(sentences: list[dict]) -> list[dict]:
        return [{**st, "citations": list(dict.fromkeys(mapping.get(n, n) for n in st["citations"]))} for st in sentences]
    block["sentences"] = renumbered(block["sentences"])
    block["parts"] = [{**p, "sentences": renumbered(p["sentences"])} for p in block.get("parts", [])]
    out["generation"] = edu["generation"]


def _health_history(s, uid: str, r: Route, out: dict) -> None:
    out["personal_context_used"] = True
    if r.kind:
        series = hi.own_series(s, uid, r.kind, limit=20)
        label = _kind_label(r.kind)
        if series["status"] == "no_consent":
            out["_closed"] = True
            out["blocks"].append(_notice("Your measurements can't be shown: the health tracking consent is not "
                                         "given.", "warning"))
        elif not series["readings"]:
            out["blocks"].append(_notice(f"No confirmed {label.lower()} readings recorded. " + MISSING_NOTICE))
        else:
            rows = series["readings"]
            items = [_reading_item(r.kind, x) for x in rows]
            changes = []
            if len(rows) >= 2:
                first, last = rows[-1], rows[0]
                for comp in last["values"]:
                    if comp in first["values"] and first["values"][comp]["unit"] == last["values"][comp]["unit"]:
                        ch = _change(first["values"][comp]["value"], last["values"][comp]["value"],
                                     last["values"][comp]["unit"])
                        if ch:
                            changes.append({"component": comp, **ch, "from_date": first["measured_at"],
                                            "to_date": last["measured_at"]})
            out["blocks"].append({"type": "history", "title": f"Your recorded {label.lower()}", "kind": r.kind,
                                  "unit": items[0]["unit"], "items": items, "changes": changes,
                                  "total_confirmed": series["total_confirmed"],
                                  "pending_confirmation": series["pending_confirmation"], "link": "/health-profile"})
            out["blocks"].append(_notice(ARITHMETIC_NOTICE + " " + SELF_REPORTED_NOTICE))
    for t in r.test_ids[:2]:
        labs = hi.own_lab_results(s, uid, test_id=t)
        if labs["status"] != "ok":
            out["_closed"] = True
            out["blocks"].append(_notice("Your lab results can't be shown: the lab report consents are not given.",
                                         "warning"))
            continue
        rows = labs["results"][:20]
        if not rows:
            out["blocks"].append(_notice(f"No confirmed {_test_name(t)} results recorded. " + MISSING_NOTICE))
            continue
        changes = []
        first, last = rows[-1], rows[0]
        if len(rows) >= 2 and first.get("unit") == last.get("unit") and not first.get("comparator") \
                and not last.get("comparator") and first.get("data_quality_status") != "needs_review" \
                and last.get("data_quality_status") != "needs_review":
            ch = _change(first.get("value"), last.get("value"), last.get("unit"))
            if ch:
                changes.append({"component": "value", **ch, "from_date": first.get("sample_date"),
                                "to_date": last.get("sample_date")})
        out["blocks"].append({"type": "history", "title": f"Your confirmed {_test_name(t)} results", "test_id": t,
                              "unit": last.get("unit"), "items": [_lab_item(x) for x in rows], "changes": changes,
                              "total_confirmed": len(labs["results"]), "link": "/labs"})
        out["blocks"].append(_notice(ARITHMETIC_NOTICE + " Results from different laboratories or methods may not "
                                     "be comparable; a change is only calculated when the units match."))
    if r.asks_judgement:
        out["blocks"].append(_notice(JUDGEMENT_NOTICE))


def _unavailable_assessment(s, cfg, uid: str | None, r: Route, out: dict, personal_ok: bool) -> None:
    from ..assurance.gates import release_problem
    which = r.assessment or "vital_score"
    gate = release_problem(s, cfg, ASSESSMENT_CAPABILITY[which])
    items: list[dict] = []
    if which == "vital_score":
        from ..score import service as score
        rd = score.readiness(s, cfg)
        title = "Vital Score"
        if rd["status"] == "available":
            text = ("A Vital Score configuration is active" + (" in DEMONSTRATION mode (synthetic, not medically "
                    "validated)" if rd["mode"] == "demonstration" else "") + ". See the Vital Score page. VITA does "
                    "not recalculate or interpret scores.")
        else:
            from ..score.schemas import UNAVAILABLE_MESSAGE
            text = UNAVAILABLE_MESSAGE
        items = [{"label": "Refused configurations", "value": ", ".join(rd["refused_configuration_codes"]) or "none"}]
        link = "/vital-score"
    elif which == "health_risk":
        from ..risk import service as risk
        rd = risk.readiness(s, cfg)
        title = "Risk insights"
        text = ("Risk insights use only clinician-approved rule configurations. "
                + ("Some rules are active" + (" in DEMONSTRATION mode" if rd["mode"] == "demonstration" else "")
                   + "; see the Risk insights page." if rd["status"] == "available"
                   else "No approved rule configuration is active, so no risk insight is produced."))
        items = [{"label": c["label"], "value": c["status"]} for c in rd["categories"]]
        link = "/risks"
    elif which == "preventive_programs":
        from ..programs import service as programs
        rd = programs.readiness(s, cfg)
        title = "Preventive programs"
        text = ("Program matching uses only approved program configurations. "
                + (f"{len(rd['programs'])} program(s) are configured; see the Preventive programs page."
                   if rd["status"] == "available" else "No approved program configuration is active."))
        link = "/programs"
    else:
        title = "Cardiovascular risk estimate"
        from ..cardio import assessment as cardio
        rd = cardio.availability(s, cfg, uid if personal_ok else None)
        text = rd["text"]
        link = "/health-profile"
        if rd["reference_model"]:
            out["personal_context_used"] = True
            items = [{"label": "Usual model inputs not recorded",
                      "value": ", ".join(k.replace("_", " ") for k in rd["inputs_missing"]) or "none"}]
    out["_closed"] = rd["status"] != "available"
    if gate:
        items.append({"label": "Release gate", "value": gate})
    out["blocks"].append({"type": "assessment_status", "title": title, "assessment": which, "text": text,
                          "items": items, "link": link})
    out["blocks"].append(_notice("VITA explains whether an assessment is available. It does not calculate scores, "
                                 "risks, probabilities or eligibility."))


def _profile_gaps(s, uid: str, out: dict) -> None:
    from ..health.service import completeness
    out["personal_context_used"] = True
    c = completeness(s, uid)
    missing = [{"section": i["section"], "label": i["label"], "state": i["state"]} for i in c["items"]
               if i["state"] in ("not_recorded", "not_answered")]
    consents = [k for k, v in c["consents"].items() if not v]
    out["blocks"].append({"type": "profile_gaps", "title": "What is not recorded in your health profile",
                          "items": missing, "recorded_count": c["recorded_count"], "item_count": c["item_count"],
                          "consents_missing": consents, "note": c["note"], "link": "/health-profile"})
    try:
        labs = hi.own_lab_results(s, uid, limit=1)
    except Exception:  # noqa: BLE001
        labs = {"status": "unavailable", "results": []}
    if labs["status"] == "ok" and not labs["results"]:
        out["blocks"].append(_notice("No confirmed lab report is recorded."))


# ------------------------------------------------------------------------------------------------ entry point
def respond(svc, s: Session, cfg: dict, safety_part, user_id: str | None, question: str, *, use_personal: bool = True) -> dict:
    out = _respond(svc, s, cfg, safety_part, user_id, question, use_personal=use_personal)
    out["answer_state"] = answer_state(out, closed=out.pop("_closed", None))
    return out


def _respond(svc, s: Session, cfg: dict, safety_part, user_id: str | None, question: str, *, use_personal: bool) -> dict:
    question = (question or "").strip()[: int(cfg["VITA_MAX_MESSAGE_CHARS"])]
    decision = safety.precheck(safety_part, question)  # 1. emergency first, before anything else
    if decision.status == "emergency":
        return _base("emergency", "emergency", emergency={**EMERGENCY, "pathway": decision.reason,
                                                          "context": decision.emergency_context},
                     response=decision.response)
    talk = phrasing.small_talk(question)
    if talk:
        return _conversation(s, cfg, user_id, talk)
    r = route(question)
    if decision.status == "refused" and not (decision.reason in PERSONAL_REFUSALS and r.mode in PERSONAL_MODES):
        extra = {}
        if decision.reason == "language_not_supported":  # names of English sources, development only (Phase 19)
            edu = _education(svc, s, safety_part, cfg, question)
            extra = {"related_sources": edu["related_sources"], "related_sources_note": edu["related_sources_note"]}
        return _base("refused", "refused", refusal={"reason": decision.reason}, response=decision.response, **extra)
    if decision.reason in PERSONAL_REFUSALS:
        r = Route(r.mode, kind=r.kind, test_ids=r.test_ids, report=r.report, asks_judgement=True)

    if r.mode in PERSONAL_MODES:
        why = personal_permission(s, cfg, user_id, use_personal)
        if why:
            out = _base(r.mode, "personal_unavailable", personal_refusal=why)
            out["blocks"].append(_notice(_permission_text(why), "warning"))
            if r.mode == "personal_explanation" and (r.test_ids or r.kind) and decision.status == "ok":
                topic = (f"What does {_test_name(r.test_ids[0])} measure?" if r.test_ids
                         else f"What is {_kind_label(r.kind).lower()}?")
                edu = _education(svc, s, safety_part, cfg, topic)
                if edu["status"] == "answered":
                    out["blocks"].append(_answer_block(edu, "General information"))
                    _offset(out, edu)
            return out
        out = _base(r.mode, "answered")
        if r.mode == "personal_explanation":
            _personal_explanation(svc, s, safety_part, cfg, user_id, r, out)
        elif r.mode == "health_history":
            _health_history(s, user_id, r, out)
        else:
            _profile_gaps(s, user_id, out)
        return out

    if r.mode == "unavailable_assessment":
        out = _base(r.mode, "answered")
        personal_ok = personal_permission(s, cfg, user_id, use_personal) is None
        _unavailable_assessment(s, cfg, user_id, r, out, personal_ok)
        return out

    # general / preventive education: cited, general, no personal data
    edu = _education(svc, s, safety_part, cfg, question)
    if edu["status"] == "emergency":  # seen only once a misspelled word was repaired
        return _base("emergency", "emergency", emergency={**EMERGENCY, "pathway": "read_after_spelling", "context": "possible"},
                     response=edu["response"])
    out = _base(r.mode, edu["status"], emergency_banner=edu["emergency_banner"], unreviewed=edu["unreviewed"])
    if edu["status"] == "refused" or (edu["response"] and not edu["sentences"]):
        out["response"] = edu["response"]
        out["status"] = "refused" if edu["status"] == "refused" else edu["status"]
        out["query_class"] = edu["query_class"]
        if edu["correction"]:  # Phase 19: a cure claim is declined, and what the sources do say is quoted with citations
            out["blocks"].append({**_answer_block({**edu, "sentences": edu["correction"]["sentences"], "response": None},
                                                  edu["correction"]["title"])})
            _offset(out, edu)
        return out
    out["blocks"].append(_answer_block(edu))
    _offset(out, edu)
    return out
