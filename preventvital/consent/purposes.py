"""
Consent purposes.

Each purpose has a notice version. A grant is only valid for the CURRENT
version: publishing a new notice version (a material change) means users must
consent again. Notice wording here is a DRAFT and needs legal review against
India's DPDP Act 2023 and Rules before production. [LEGAL]
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ConsentPurpose:
    key: str
    version: str
    title: str
    notice: str
    requires: tuple[str, ...] = ()
    available: bool = True
    unavailable_reason: str | None = None
    tags: tuple[str, ...] = field(default=())


DRAFT = "0.1-draft"
# The lab notice changed materially when lab processing was implemented (PR 2): earlier grants
# (given while the feature was announced as unavailable) do not cover it.
LAB_NOTICE_VERSION = "0.2-draft"
# Phase 10: VITA now reads the user's own records and stores conversations; earlier grants (given for the announced,
# unimplemented features) do not cover what is now implemented.
VITA_NOTICE_VERSION = "0.2-draft"

PURPOSES: dict[str, ConsentPurpose] = {p.key: p for p in (
    ConsentPurpose(
        "health_data_storage", DRAFT, "Store my health information",
        "PreventVital will store the health information you enter (such as your health profile) in your "
        "account, encrypted, so you can use it across visits. You can withdraw at any time; your stored "
        "health information is then deleted."),
    ConsentPurpose(
        "lab_report_processing", LAB_NOTICE_VERSION, "Process my laboratory reports",
        "PreventVital will store the laboratory reports you upload (encrypted) and read them on our own "
        "server to extract test names, values, units, reference ranges, dates and the lab and patient "
        "details printed on them. Reports are not sent to outside AI services. You review and confirm the "
        "results before they are saved to your history; PreventVital does not decide whether a result is "
        "normal or abnormal. You can delete a report at any time. If you withdraw this consent, all your "
        "uploaded reports and extracted results are deleted.",
        requires=("health_data_storage",)),
    # PR 9. Separate purposes so that a user can keep measurements without medical history (or the reverse), and so
    # that withdrawing one deletes only what it covered. Both build on health_data_storage.
    ConsentPurpose(
        "health_tracking", DRAFT, "Record my vital signs, lifestyle and goals",
        "PreventVital will store, encrypted, the measurements you enter or import (blood pressure, heart rate, "
        "breathing rate, oxygen saturation, temperature, height, weight, waist), your answers about activity, "
        "sitting time, sleep, diet, tobacco, alcohol and stress, and the goals you set, so that you can see your "
        "history and trends. Your values are shown back to you; PreventVital does not label them normal or "
        "abnormal, does not score your lifestyle and does not diagnose. Measurements you enter are recorded as "
        "reported by you, not as clinically verified. They are not used by any score or risk assessment unless a "
        "clinically approved configuration is in place. You can correct or delete any entry; if you withdraw this "
        "consent, all of it is deleted.",
        requires=("health_data_storage",)),
    ConsentPurpose(
        "medical_history_storage", DRAFT, "Record my medical and family history",
        "PreventVital will store, encrypted, the medical history you choose to enter (conditions, medicines, "
        "previous heart events, allergies) and your family history. It is labelled as reported by you and is not "
        "confirmed as a diagnosis. Family history is information about other people: record only the relationship "
        "and the condition, never names. You can edit or delete any entry; if you withdraw this consent, all of it "
        "is deleted.",
        requires=("health_data_storage",)),
    ConsentPurpose(
        "personalized_ai", VITA_NOTICE_VERSION, "Let VITA show and explain my own health records",
        "When you ask about your own records, VITA, the assistant, reads only what the question needs from the "
        "information you have stored and allowed (measurements, confirmed lab results, lifestyle and history "
        "answers) and shows it to you exactly as recorded, with its date and source. VITA does not decide whether a "
        "value is normal, does not diagnose or prescribe, and never sends your values to the medical reference "
        "search or to any external service. You can switch personal context off for any message.",
        requires=("health_data_storage",)),
    ConsentPurpose(
        "conversation_memory", VITA_NOTICE_VERSION, "Save my VITA conversations",
        "PreventVital will store your VITA conversations, encrypted, so you can return to them. Saved "
        "conversations can include health information you typed or that VITA showed you. You can rename or delete "
        "any conversation; conversations are deleted automatically after a period without use; if you withdraw "
        "this consent, all of them are deleted. Conversations are never added to the medical reference library. "
        "Without this consent VITA still answers, and nothing is saved.",
        requires=("health_data_storage",)),
    # Phase 22. A separate purpose: the health_tracking notice does not mention appointments, so an earlier grant must
    # not be stretched to cover them.
    ConsentPurpose(
        "care_planning", DRAFT, "Keep my appointments and reminders",
        "PreventVital will store, encrypted, the appointments, reminders and questions for your doctor that you type "
        "in, so you can see them in the app. They are shown only when you open PreventVital: no message, email or "
        "alarm is sent, and nothing is shared with a clinic. PreventVital does not decide which check-ups you need. "
        "You can change or delete any entry; if you withdraw this consent, all of them are deleted.",
        requires=("health_data_storage",)),
    ConsentPurpose(
        "third_party_ai_processing", DRAFT, "Allow processing by an external AI provider",
        "Some AI features may send minimised, de-identified information to an external AI provider, which "
        "may be outside India. Without this consent only on-premise processing is used."),
    ConsentPurpose(
        "employer_wellness_sharing", DRAFT, "Share aggregated wellness information with my employer",
        "Only aggregated, de-identified information about groups of employees would be shared.",
        available=False, unavailable_reason="Employer data sharing is not enabled in this release."),
)}


def dependents_of(purpose: str) -> list[str]:
    """Purposes that require `purpose` (directly or indirectly)."""
    out: list[str] = []
    for p in PURPOSES.values():
        if purpose in p.requires:
            out.append(p.key)
            out.extend(d for d in dependents_of(p.key) if d not in out)
    return out
