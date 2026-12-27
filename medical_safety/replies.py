"""
Fixed texts and building blocks of the safety replies: emergency, doses, stopping, choosing a medicine, diagnosis, reassurance.

Every reply is a structured dict that the pages draw safely:

    {"type": ..., "title": str, "blocks": [{"kind": "paragraph"|"list"|"warning"|"sources"|"chips", ...}],
     "emergency": {...} | None, "text": plain text}

Both applications show the same words (docs/architecture/MEDICAL_SAFETY_INTERFACE.md). Moved here from
chatbot/response_generator.py by separation step SEP-2 without a change of wording; MediBot's own replies stayed there.
"""
from __future__ import annotations

import re

from .emergency_rules import EMERGENCY_NUMBER_INDIA, EmergencyResult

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



# ------------------------------------------------------------------ refusals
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


# What text written by a language model must never contain; the caller then uses its own fixed text.
UNSAFE_OUTPUT = [
    re.compile(r"\b\d+(\.\d+)?\s?(mg|mcg|ml|g|units?|tablets?|pills?)\b", re.I),  # dosages
    re.compile(r"\byou (definitely|certainly|probably|likely) have\b", re.I),
    re.compile(r"\byou (do not|don't) have\b", re.I),
    re.compile(r"\b(stop|discontinue) (taking )?(your )?(medication|medicine|insulin|tablets)\b", re.I),
    re.compile(r"\bnothing to worry about\b", re.I),
]
