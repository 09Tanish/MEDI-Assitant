"""
Rule-based response generation.

Every response is a structured dict the frontend renders safely:

    {
      "type": "emergency" | "symptom_check" | "condition" | "medication" | ...,
      "title": str,
      "blocks": [ {"kind": "paragraph"|"list"|"warning"|"conditions"|"sources"|"chips", ...} ],
      "emergency": {...} | None,
      "text": plain-text version (for export / text-to-speech)
    }

All medical content comes from the local knowledge base. Safety rules from the
project brief are enforced here (no diagnosis, no prescribing, no doses, no
advice to stop medicines, no false reassurance).
"""
from __future__ import annotations

from .emergency_detector import EMERGENCY_NUMBER_INDIA, EmergencyResult
from .symptom_checker import ConditionMatch, SymptomChecker

DISCLAIMER = ("MediBot provides general health information and educational assistance. "
              "It is not a substitute for professional medical advice, diagnosis, or treatment.")

NOT_A_DIAGNOSIS = ("Symptom matching is not a diagnosis. Many different conditions share the same symptoms, "
                   "and a condition is not ruled out just because some symptoms are missing. "
                   "Please consult a qualified healthcare professional for an evaluation.")

SUGGESTIONS = ["Check my symptoms", "What is hypertension?", "First aid for burns",
               "Side effects of ibuprofen", "How much sleep do adults need?"]


# Audit package 1 (AUD-00-008): a person who was not understood still sees where to get help.
NOT_UNDERSTOOD_HELP = (f"In an emergency call {EMERGENCY_NUMBER_INDIA}. If you are thinking about suicide or hurting "
                       "yourself, call Tele-MANAS 14416 (free, day and night) or 112 now.")


def _para(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def _list(title: str, items: list[str]) -> dict:
    return {"kind": "list", "title": title, "items": list(items)}


def _warn(text: str, level: str = "info") -> dict:
    return {"kind": "warning", "level": level, "text": text}


def _sources(items: list[dict]) -> dict:
    return {"kind": "sources", "items": items}


def _chips(items: list[str]) -> dict:
    return {"kind": "chips", "items": items}


def to_plain_text(resp: dict) -> str:
    """Flatten a structured response for export and text-to-speech."""
    lines: list[str] = []
    if resp.get("title"):
        lines.append(resp["title"])
    for b in resp.get("blocks", []):
        k = b.get("kind")
        if k in ("paragraph", "warning"):
            lines.append(b["text"])
        elif k == "list":
            if b.get("title"):
                lines.append(b["title"] + ":")
            lines.extend(f"- {i}" for i in b["items"])
        elif k == "conditions":
            for c in b["items"]:
                lines.append(f"- {c['name']} (shares: {', '.join(c['matched'])}): {c['description']}")
        elif k == "sources":
            lines.append("Sources: " + "; ".join(f"{s['title']} ({s['url']})" for s in b["items"]))
    return "\n".join(lines)


def build(rtype: str, title: str, blocks: list[dict], emergency: dict | None = None, **extra) -> dict:
    resp = {"type": rtype, "title": title, "blocks": blocks, "emergency": emergency}
    resp.update(extra)
    resp["text"] = to_plain_text(resp)
    return resp


# ----------------------------------------------------------------- emergency
def emergency_response(em: EmergencyResult, first_aid: dict | None = None) -> dict:
    crisis_only = em.categories == ["crisis"]
    title = em.labels[0] if crisis_only else "⚠ Seek emergency medical care now"
    blocks = []
    if not crisis_only:
        blocks.append(_warn(f"What you describe may be a medical emergency. Call {EMERGENCY_NUMBER_INDIA} "
                            "(India emergency number) or go to the nearest emergency department immediately. "
                            "If you are outside India, call your local emergency number.", "danger"))
    for label, advice in zip(em.labels, em.advice):
        blocks.append(_list(label, [advice]))
    if crisis_only:
        blocks.append(_para("You don't have to go through this alone. Talking to someone can help, "
                            "and a trained counsellor is available any time."))
    else:
        if first_aid:
            blocks.append({"kind": "list", "title": f"While waiting for help — {first_aid['title']}",
                           "items": first_aid["steps"], "ordered": True})
            blocks.append(_list("Important", first_aid["do_not"]))
        blocks.append(_para("Do not wait for symptoms to pass and do not rely on this chatbot. "
                            "If possible, ask someone nearby to stay with you."))
    return build("emergency", title, blocks,
                 emergency={"number": EMERGENCY_NUMBER_INDIA, "categories": em.categories, "labels": em.labels})


# ----------------------------------------------------------- symptom checker
def symptom_response(checker: SymptomChecker, symptoms: list[str], negated: list[str],
                     matches: list[ConditionMatch], profile_notes: list[str], newly_added: list[str],
                     first_aid_titles: list[str] | None = None) -> dict:
    label = checker.label
    blocks: list[dict] = []
    if newly_added and len(symptoms) > len(newly_added):
        blocks.append(_para("I've added " + ", ".join(label(s).lower() for s in newly_added)
                            + " to the symptoms you mentioned earlier in this conversation."))
    blocks.append(_list("Symptoms I noted", [label(s) for s in symptoms]))
    if negated:
        blocks.append(_para("You mentioned not having: " + ", ".join(label(s).lower() for s in negated) + "."))
    if matches:
        blocks.append(_para("These conditions in my knowledge base commonly include some of these symptoms. "
                            "This list is for learning only and is not ranked by likelihood:"))
        blocks.append({"kind": "conditions", "items": [{
            "id": m.condition_id, "name": m.name, "description": m.description,
            "matched": [label(s).lower() for s in m.matched],
            "seek_care": m.when_to_seek_care[:3],
        } for m in matches]})
    else:
        blocks.append(_para("I couldn't find a condition in my knowledge base that clearly fits these symptoms. "
                            "That does not mean nothing is wrong."))
    for note in profile_notes:
        blocks.append(_warn(note, "info"))
    blocks.append(_warn(NOT_A_DIAGNOSIS, "caution"))
    blocks.append(_list("Get medical help promptly if", [
        "Symptoms are severe, getting worse, or not improving after a few days",
        "You have a high fever, trouble breathing, chest pain, confusion, or signs of dehydration",
        f"Anything feels like an emergency — call {EMERGENCY_NUMBER_INDIA}",
    ]))
    chips = [f"First aid for {t.lower()}" for t in (first_aid_titles or [])]
    chips += [f"Tell me about {m.name.split(' (')[0].lower()}" for m in matches[:2]] + ["Clear my symptoms"]
    blocks.append(_chips(chips))
    return build("symptom_check", "Symptom overview", blocks,
                 symptoms=[label(s) for s in symptoms])


def symptom_prompt_response() -> dict:
    return build("symptom_prompt", "Symptom checker", [
        _para("Tell me what you're experiencing in your own words — for example: "
              "\"I've had a fever, headache and sore throat since yesterday.\" "
              "You can also use the Symptom Checker button to pick symptoms from a list."),
        _warn(NOT_A_DIAGNOSIS, "caution"),
    ])


# ---------------------------------------------------------------- conditions
def condition_response(cond: dict, focus: str | None, profile_notes: list[str],
                       llm_summary: str | None = None) -> dict:
    blocks = [_para(llm_summary or cond["description"])]
    sections = {
        "symptoms": ("Common symptoms", None),
        "causes": ("Possible causes", cond["causes"]),
        "risk": ("Risk factors", cond["risk_factors"]),
        "prevention": ("Prevention", cond["prevention"]),
        "management": ("General management", cond["management"]),
        "care": ("When to seek medical attention", cond["when_to_seek_care"]),
    }
    if cond.get("symptom_notes"):
        sym_list = cond.get("_symptom_labels") or []
        sections["symptoms"] = ("Common symptoms", sym_list + [cond["symptom_notes"]] if sym_list else [cond["symptom_notes"]])
    order = ["symptoms", "causes", "risk", "prevention", "management", "care"]
    if focus and focus in sections:
        order.remove(focus)
        order.insert(0, focus)
        order = order[:2] + (["care"] if "care" not in order[:2] else [])  # focused answer stays short
    for key in order:
        title, items = sections[key]
        if items:
            blocks.append(_list(title, items))
    for note in profile_notes:
        blocks.append(_warn(note, "info"))
    blocks.append(_warn("This is general information. Only a qualified healthcare professional can diagnose "
                        "a condition or recommend treatment for you.", "caution"))
    blocks.append(_sources(cond.get("sources", [])))
    if focus:
        blocks.append(_chips([f"Prevention of {cond['name'].split(' (')[0].lower()}",
                              f"Symptoms of {cond['name'].split(' (')[0].lower()}"]))
    return build("condition", cond["name"], blocks, ref=cond["id"])


# --------------------------------------------------------------- medications
def medication_response(med: dict, profile_notes: list[str]) -> dict:
    blocks = [
        _para(f"Type: {med['drug_class']}."),
        _list("Commonly used for", med["common_uses"]),
        _list("Important cautions", med["important_cautions"]),
        _list("Common side effects", med["common_side_effects"]),
    ]
    for note in profile_notes:
        blocks.append(_warn(note, "danger" if "allerg" in note.lower() else "info"))
    blocks.append(_warn("MediBot does not prescribe medicines or give doses. Always follow the label or your "
                        "prescription, and ask a pharmacist or doctor whether a medicine is right for you. "
                        "Never stop a prescribed medicine without talking to your doctor.", "caution"))
    blocks.append(_sources(med.get("sources", [])))
    return build("medication", med["name"], blocks, ref=med["id"])


def dosage_refusal(med: dict | None) -> dict:
    name = med["name"] if med else "this medicine"
    blocks = [
        _para(f"I can't recommend a dose for {name}. The right amount depends on age, weight, other "
              "medicines and health conditions, and getting it wrong can be harmful."),
        _list("Where to get the correct dose", [
            "The dosing instructions on the package label or leaflet",
            "Your prescription label, if a doctor prescribed it",
            "A pharmacist — they can check it against your other medicines",
            "Your doctor",
        ]),
        _warn(f"If someone may have taken too much of a medicine, call {EMERGENCY_NUMBER_INDIA} right away, "
              "even if they seem fine.", "danger"),
    ]
    if med:
        blocks.append(_chips([f"Tell me about {med['name'].split(' (')[0].lower()}"]))
    return build("safety", "About medicine doses", blocks)


def stop_medication_response() -> dict:
    return build("safety", "Please talk to your prescriber first", [
        _para("I can't advise you to stop, skip or change a prescribed medicine. Stopping some medicines suddenly "
              "can be dangerous, even if you feel better or are having side effects."),
        _list("What you can do", [
            "Contact the doctor who prescribed it and explain your concern or side effects",
            "Ask your pharmacist — they can often advise the same day",
            f"For severe reactions such as swelling of the face or throat or trouble breathing, call {EMERGENCY_NUMBER_INDIA}",
        ]),
    ])


def prescribe_refusal(topic_matches: list[dict]) -> dict:
    blocks = [
        _para("I can't prescribe or choose a medicine for you. A doctor or pharmacist can recommend what is safe "
              "based on your age, health and other medicines."),
    ]
    if topic_matches:
        blocks.append(_para("I can share general information about medicines in my knowledge base:"))
        blocks.append(_chips([f"Tell me about {m['name'].split(' (')[0].lower()}" for m in topic_matches[:4]]))
    return build("safety", "About choosing a medicine", blocks)


def diagnosis_refusal(cond: dict | None) -> dict:
    blocks = [_para("I can't tell you whether you have (or don't have) a condition — only a qualified healthcare "
                    "professional can make a diagnosis, usually with an examination and tests.")]
    if cond:
        blocks.append(_para(f"I can share general information about {cond['name'].lower()} so you know what to "
                            "discuss with your doctor."))
        blocks.append(_list("When to seek medical attention", cond["when_to_seek_care"]))
        blocks.append(_chips([f"Tell me about {cond['name'].split(' (')[0].lower()}", "Check my symptoms"]))
    else:
        blocks.append(_chips(["Check my symptoms"]))
    return build("safety", "I can't diagnose", blocks, **({"ref": cond["id"]} if cond else {}))


def reassurance_response() -> dict:
    return build("safety", "I can't confirm that you're okay", [
        _para("I'm not able to tell whether a symptom is harmless, and I don't want to give you false reassurance. "
              "If you are worried, that alone is a good reason to check with a doctor."),
        _list("Get medical help promptly if", [
            "Symptoms are severe, sudden, or getting worse",
            "You have chest pain, trouble breathing, confusion, fainting or severe pain",
            "Symptoms last longer than expected or keep coming back",
        ]),
        _chips(["Check my symptoms"]),
    ])


# ---------------------------------------------------------- other knowledge
def first_aid_response(item: dict) -> dict:
    return build("first_aid", "First aid: " + item["title"], [
        _warn(f"If the situation is serious or you are unsure, call {EMERGENCY_NUMBER_INDIA} first.", "danger"),
        {"kind": "list", "title": "Steps", "items": item["steps"], "ordered": True},
        _list("Important", item["do_not"]),
        _sources(item.get("sources", [])),
    ], ref=item["id"])


def first_aid_menu(items: list[dict]) -> dict:
    return build("first_aid", "Basic first-aid guide", [
        _para("Choose a topic:"),
        _chips([f"First aid for {i['aliases'][0]}" for i in items]),
        _warn(f"In any emergency, call {EMERGENCY_NUMBER_INDIA} first.", "danger"),
    ])


def glossary_response(term: dict) -> dict:
    return build("glossary", term["term"], [_para(term["definition"])])


def faq_response(faq: dict, llm_text: str | None = None) -> dict:
    return build("faq", faq["question"], [_para(llm_text or faq["answer"]), _sources(faq.get("sources", []))])


def tips_response(tips: list[dict]) -> dict:
    return build("tips", "Everyday health tips", [_list("", [f"{t['title']}: {t['text']}" for t in tips])])


def emergency_info_response() -> dict:
    return build("emergency_info", "Emergency help (India)", [
        _warn(f"Call {EMERGENCY_NUMBER_INDIA} — India's single emergency number for ambulance, police and fire.", "danger"),
        _list("Call immediately for", [
            "Chest pain or pressure", "Severe difficulty breathing", "Sudden face drooping, arm weakness or slurred speech",
            "Loss of consciousness", "Severe allergic reaction (swelling of face or throat)", "Bleeding that won't stop",
            "A seizure lasting more than 5 minutes",
        ]),
        _para("Mental health support: Tele-MANAS 14416 (free, 24/7). Outside India, use your local emergency number."),
    ])


def greeting_response(name_hint: str | None = None) -> dict:
    return build("smalltalk", "", [
        _para("Hello! I'm MediBot, an educational health-information assistant. I can explain common conditions "
              "and symptoms, medical terms, first aid, general medicine information and healthy habits."),
        _chips(SUGGESTIONS),
    ])


def bot_info_response() -> dict:
    return build("smalltalk", "About MediBot", [
        _para("I'm an offline health-information assistant. I'm not a doctor and I can't diagnose conditions, "
              "prescribe medicines or give doses."),
        _list("I can help with", ["Explaining common conditions and symptoms", "A symptom checker for learning purposes",
                                  "Medical terms in plain language", "Basic first aid", "General medicine information",
                                  "Prevention, nutrition and lifestyle tips"]),
        _chips(SUGGESTIONS),
    ])


def thanks_response() -> dict:
    return build("smalltalk", "", [_para("You're welcome. Take care — and check with a healthcare professional "
                                         "if anything worries you.")])


def goodbye_response() -> dict:
    return build("smalltalk", "", [_para("Goodbye, and take care. If your symptoms change or worsen, please seek medical advice.")])


def fallback_response() -> dict:
    return build("fallback", "", [
        _para("I'm not sure I understood that, or it may be outside what my offline knowledge base covers. "
              "Could you rephrase it? For personal medical concerns, please consult a healthcare professional."),
        _warn(NOT_UNDERSTOOD_HELP, "caution"),
        _chips(SUGGESTIONS),
    ])


def cleared_symptoms_response() -> dict:
    return build("smalltalk", "", [_para("Done — I've cleared the symptoms from this conversation.")])
