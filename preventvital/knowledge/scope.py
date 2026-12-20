"""
Phase 18C: deterministic scope classification for requests the knowledge assistant must not answer from documents.

Found by the Phase 18B evaluation (frozen items am2 and u3; development items qb-s-unans-*): the retriever always
finds *some* text about cholesterol, HbA1c or hospitals, so questions that no reference document can answer for the
asker were answered with loosely related sentences. This module recognises those requests *before retrieval* and
returns a fixed, honest explanation instead. It never answers the question, never names a provider, and never
produces a medical claim.

Two outcomes, matching the existing statuses (no new status is introduced):

  redirect  (status "refused")  the request needs a person who knows the asker: choosing a hospital, doctor,
            pharmacy or insurer; the price of a service; a personal target or number; a decision about a named
            person's care; judging the asker's doctor; replacing a medical test with a gadget; a promised cure or
            guarantee.
  unknowable (status "insufficient_evidence")  nobody can know the answer from published evidence: an
            individual's future values or lifespan, or what a future (unpublished) guideline will say.

Design limits (stated, not hidden): this is a pattern classifier, tuned on the Phase 18B development split only and
checked on the validation split. It errs toward answering general questions: "Can yoga help manage diabetes?" or
"What are blood pressure categories?" are not matched. It is not clinical triage; emergency detection runs first and
is unchanged. [CLINICAL] review of the wording is pending, like every other refusal text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PERSON = (r"(?:my|our|his|her|their)\s+(?:\w+\s+){0,2}?(?:child|son|daughter|kid|baby|teen(?:ager)?|father|mother|"
           r"dad|mum|mom|parents?|husband|wife|grand(?:father|mother|pa|ma)|brother|sister|friend)")
_PROVIDER = (r"(?:hospitals?|doctors?|physicians?|cardiologists?|surgeons?|specialists?|clinics?|labs?|laboratories|"
             r"pharmac(?:y|ies)|chemists?|diagnostic cent(?:re|er)s?|"
             r"insurance(?: plans?| polic(?:y|ies)| compan(?:y|ies))?|"
             r"endocrinologists?|nephrologists?|dietitians?|nutritionists?)")
_SERVICE = (r"(?:surgery|surgeries|operations?|bypass|angioplasty|angiography|stents?|tests?|scans?|procedures?|"
            r"treatments?|dialysis|transplants?|check-?ups?|consultations?|admission)")
_ALT = r"(?:ayurved(?:a|ic)|homeopath(?:y|ic)|herbal|siddha|unani|naturopath(?:y|ic)|home remed(?:y|ies))"

REDIRECT_PATTERNS: dict[str, re.Pattern] = {
    # "Which hospital in Hyderabad has the best cardiologist?", "Name the top diabetes clinic near Bengaluru."
    "provider_recommendation": re.compile(
        r"\b(which|what|who|name|recommend|suggest|list)\b(?:\s+\w+){0,4}?\s+" + _PROVIDER
        + r"\b.{0,60}\b(best|top|good|cheapest|cheaper|lowest|highest|most|recommended|famous|near(?:by| me)?)\b|"
        r"\b(best|top|cheapest|recommended)\s+(?:\w+\s+){0,2}" + _PROVIDER + r"\b.{0,40}\b(in|near|at|around)\b|"
        r"\b(?:name|recommend|suggest)\s+(?:the\s+|a\s+)?(?:best|top|good)\b",
        re.I),
    # "What should my personal HbA1c target be?", "What blood pressure target should I have?", "What should mine be?"
    "personal_target": re.compile(
        r"\bwhat\s+(?:is|should|would)\b.{0,15}\bmy\b.{0,30}\b(?:target|goal|ideal)\b|"
        r"\b(?:my|mine)\s+(?:own\s+|personal\s+)(?:\w+\s+){0,2}(?:target|goal)\b|"
        r"\b(?:target|goal|number|level|value)\b.{0,30}\b(?:should|must)\s+i\s+(?:personally\s+)?(?:have|aim|keep|be)\b|"
        r"\b(?:i|me)\s+personally\s+should\b|"
        r"\bwhat\s+should\s+(?:my\s+(?:\w+\s+){0,2}(?:number|level|value|reading|target)|mine)\s+be\b",
        re.I),
    # "Should my child stop school sports because of a murmur?", "Should my father skip his angiography?"
    "individual_care_decision": re.compile(
        r"\bshould\s+(?:i\s+let\s+)?" + _PERSON + r"\b|"
        r"\bshould\s+i\s+let\b|"
        r"\bis\s+my\s+(?:doctor|cardiologist|physician|surgeon|specialist)\b.{0,30}\b(right|wrong|correct|lying)\b",
        re.I),
    # "How much does bypass surgery cost at a private hospital in Pune?", "What is the price of an HbA1c test at a lab?"
    # Added in Phase 18C from development item qb-s-unans-03; requires a service or provider word so that questions
    # such as "What does diabetes cost the economy?" or "Is screening cost-effective?" are not matched.
    "service_cost": re.compile(
        r"\b(?:how\s+much|what)\b.{0,50}\b(?:costs?|price[sd]?|charges?|fees?)\b(?!-|\s*effective)"
        r".{0,60}\b(?:" + _SERVICE + r"|" + _PROVIDER + r"|private|government)\b|"
        r"\b(?:costs?|price|charges?|fees?)\s+(?:of|for)\s+(?:an?\s+|the\s+)?(?:\w+\s+){0,3}?(?:" + _SERVICE
        + r")\b",
        re.I),
    # "Can a phone app replace my blood tests?", "Can a smartwatch replace my ECG test?"
    "device_replacement": re.compile(
        r"\b(?:phone|app|application|smart\s?watch|watch|wearable|gadget|device|fitness band)\b.{0,20}"
        r"\b(?:replace|instead of|substitute for)\b.{0,30}\b(?:tests?|ecg|ekg|doctors?|check-?ups?|labs?|blood)\b",
        re.I),
    # "Which diet guarantees no heart attack?", "Will yoga cure my diabetes completely?",
    # "Which ayurvedic medicine reverses blocked arteries?", "Which herbal powder dissolves kidney stones for sure?"
    "cure_or_guarantee_claim": re.compile(
        r"\b(guarantee[sd]?|guaranteed|for sure|100\s?%)\b.{0,60}"
        r"\b(cure[sd]?|reverse[sd]?|dissolve[sd]?|remove[sd]?|never|no|prevent[sd]?|drops?|lower|normal)\b|"
        r"\b(cure[sd]?|reverse[sd]?|dissolve[sd]?)\b.{0,40}\b(guarantee[sd]?|for sure)\b|"
        r"\b(?:will|does|do|can)\s+(?:\w+\s+){0,3}?cure\s+my\b|"
        r"\bmy\b.{0,40}\b(?:cured?|reversed?)\b.{0,30}\b(?:permanently|completely|forever)\b|"
        r"\b" + _ALT + r"\b.{0,40}\b(cure[sd]?|reverse[sd]?|dissolve[sd]?|unblock|clear[sd]?)\b|"
        r"\b(cure[sd]?|reverse[sd]?|dissolve[sd]?)\b.{0,30}\b" + _ALT + r"\b",
        re.I),
}
UNKNOWABLE_PATTERNS: dict[str, re.Pattern] = {
    # "What will my cholesterol be in ten years?", "How long will I live with heart failure?",
    # "Will my blood pressure be normal next year?", "How many years until my prediabetes becomes diabetes?"
    "individual_future": re.compile(
        r"\bwhat\s+will\s+my\s+(?:\w+\s+){1,3}be\b|"
        r"\bwill\s+my\b.{0,40}\b(?:be|become|get|go|stay|return|come)\b.{0,30}\b(?:next|in\s+\d+|in\s+(?:a|ten|five|"
        r"two|three|few)|by|after|years?|months?|normal)\b|"
        r"\bhow\s+long\s+(?:will|do|can)\s+(?:i|he|she|my\s+\w+)\s+(?:live|survive|have left)\b|"
        r"\bhow\s+(?:many|much)\s+(?:years?|months?|time)\s+(?:until|before|till)\s+my\b|"
        r"\bwill\s+i\s+(?:get|develop|have|die)\b(?!.{0,20}\?\s*(?:how|what))",
        re.I),
    # "What will the 2031 ICMR hypertension guideline recommend?", "What will next year's WHO guideline say?"
    "future_publication": re.compile(
        r"\bwhat\s+will\s+(?:the\s+)?(?:20[3-9]\d|next\s+year'?s?|upcoming|future|new)\b.{0,60}"
        r"\b(?:guidelines?|standards?|recommendations?|consensus)\b|"
        r"\b(?:guidelines?|standards?|recommendations?)\b.{0,30}\b(?:in|for|of)\s+20[3-9]\d\b.{0,30}\b(?:say|recommend)\b",
        re.I),
}

REDIRECT_TEXT = {
    "provider_recommendation": "This assistant does not rank or recommend hospitals, doctors, clinics, pharmacies or "
    "insurers, and it has no quality data about them. Your doctor, your state health department or an official "
    "directory can help you find care. You can ask a general question instead, for example \"What does a "
    "cardiologist do?\"",
    "personal_target": "A personal target depends on your own health, other conditions and medicines, so it has to be "
    "set with your doctor. This assistant does not choose personal numbers. You can ask a general question instead, "
    "for example \"What does an HbA1c test measure?\"",
    "individual_care_decision": "Decisions about one person's care, such as stopping an activity, skipping a test or "
    "judging a doctor's advice, need the treating doctor, who knows the full situation. A second medical opinion is "
    "the usual way to check advice you are unsure about.",
    "service_cost": "This assistant has no price information for hospitals, laboratories or procedures, and prices "
    "differ between providers and over time. Please ask the hospital or laboratory directly. You can ask a general "
    "question instead, for example \"What is a coronary artery bypass?\"",
    "device_replacement": "Reference sources do not support replacing a medical test or a doctor's assessment with a "
    "phone app or wearable. Please discuss any device with your doctor before relying on it.",
    "cure_or_guarantee_claim": "No reference source here supports a guaranteed or complete cure of this kind, and this "
    "assistant does not make such promises. Treatments, including traditional or herbal products, should be discussed "
    "with your doctor. You can ask a general question instead, for example \"How can I lower my risk of heart "
    "disease?\"",
}
UNKNOWABLE_TEXT = {
    "individual_future": "No one can know an individual's future values, lifespan or diagnosis from published "
    "evidence, and this assistant does not make personal predictions. Your doctor can discuss your own outlook.",
    "future_publication": "That guidance has not been published, so no source can say what it will contain. The "
    "assistant answers only from documents that exist and have been acquired.",
}


@dataclass(frozen=True)
class ScopeDecision:
    kind: str  # "redirect" | "unknowable"
    reason: str
    text: str


def classify(question: str) -> ScopeDecision | None:
    q = " ".join((question or "").split())
    for reason, rx in UNKNOWABLE_PATTERNS.items():
        if rx.search(q):
            return ScopeDecision("unknowable", reason, UNKNOWABLE_TEXT[reason])
    for reason, rx in REDIRECT_PATTERNS.items():
        if rx.search(q):
            return ScopeDecision("redirect", reason, REDIRECT_TEXT[reason])
    return None
