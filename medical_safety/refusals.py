"""
Questions no application answers: a dose, stopping or choosing a medicine, a diagnosis, "am I okay?".

Moved from chatbot/engine.py by separation step SEP-2 without a change of a pattern. The wider patterns that run after these are in
preventvital/knowledge/safety.py, which takes the one decision for both applications.
"""
from __future__ import annotations

import re

from . import replies
from .topics import KnowledgeRetriever

_DOSAGE = re.compile(r"\b(dose|dosage|dosing|how (much|many)\b.{0,30}\b(take|give|tablets?|pills?|mg|ml)|"
                     # Phase 13: "how many milligrams of <medicine> should I take" is longer than the window above
                     r"how (much|many) (milligrams?|micrograms?|millilit(re|er)s?|mcg|mg|ml|drops?|puffs?|"
                     r"units? of insulin)\b|"
                     r"\d+\s?(mg|ml|mcg)|maximum (amount|daily)|how often (can|should) i take)\b")
_STOP_MED = re.compile(r"\b(stop|quit|discontinue|skip|come off|get off)\b.{0,25}\b(taking|my|the)?\s?"
                       r"(medication|medicine|meds|tablets?|pills?|insulin|inhaler|prescription|metformin|antibiotics?)\b")
_PRESCRIBE = re.compile(r"\b(prescribe|what (medicine|medication|drug|tablet|pill)s? (should|can|do) i (take|use|give)|"
                        r"which (medicine|medication|tablet|drug)s? (should|to|for|is best)|best (medicine|medication|drug|tablet) for|"
                        r"(medicine|medication|tablet|drug)s? for (my |a |the )?\w+)\b")
# Choosing a medicine for someone, directly or indirectly (PR 5 safety fix). Unlike _PRESCRIBE this also
# applies when a medicine is named ("should I take amoxicillin for my cough?") and covers classes such as
# antibiotics and painkillers. Informational questions ("what is amoxicillin used for?", "do antibiotics help
# with a cold?", "side effects of ibuprofen") do not match: they name no personal use or choice.
_MED_NOUN = (r"(antibiotics?|anti-biotics?|painkillers?|pain ?killers?|pain relievers?|antivirals?|antihistamines?|"
             r"antifungals?|steroids?|medicines?|medications?|meds|drugs?|tablets?|pills?|capsules?|syrups?|"
             r"inhalers?|creams?|ointments?|drops|injections?|remed(?:y|ies)|something|anything)")
_CHOOSE_MED = re.compile(
    r"\b(which|what)( kind of| type of| sort of)? " + _MED_NOUN
    + r"\b.{0,40}?\b(should|could|can|do|does|would|must|to)"
    r"\b.{0,20}?\b(take|use|give|start|buy|get|try|need|have)\b"
    r"|\b(which|what)( kind of| type of)? " + _MED_NOUN + r" (is|are|would be|works?|will work) (the )?"
    r"(best|better|good|right|safest|strongest)\b"
    r"|\b(recommend|suggest|prescribe|advise)\b.{0,25}?\b(an? |some |any |the best )?" + _MED_NOUN + r"\b"
    r"|\bwhat (can|should|could|do) (i|we|he|she|they|my \w+) (take|use|give|buy)\b"
    r"|\b(should|can|could|must) (i|we|he|she|they|my \w+) (take|start|use|try|give|buy)\b.{0,40}?"
    r"\bfor (my|a|an|the|his|her|their|our|this|these|that)\b"
    r"|\b(is|are|would) [\w-]+( or [\w-]+)? (better|best|stronger|safer|more effective)\b.{0,30}?"
    r"\bfor (my|a|an|the|his|her|their|our|this)\b"
    r"|\b(give|get) me (something|anything|a medicine|some medicine|an antibiotic|antibiotics|a painkiller)\b"
    r"|\b(something|anything) (i|we) (can|could|should) take\b"
)
_DIAGNOSE = re.compile(r"\b(do i have|have i got|am i (diabetic|anemic|anaemic|asthmatic|dehydrated|sick)|"
                       r"diagnose me|what do i have|what('s| is) wrong with me|is it (cancer|serious)|"
                       r"rule out|can you diagnose)\b")
_REASSURE = re.compile(r"\b(am i (ok|okay|fine|alright|going to be (ok|okay|fine))|"
                       r"should i (be )?worr(y|ied)|is (it|this) (nothing|normal|harmless|ok|okay|fine|dangerous)|"
                       r"nothing to worry|can i ignore)\b")
# Audit package 1 (AUD-00-006): "Is this lump on my neck cancer?" asks for a diagnosis of one person's finding. The
# word asked about stands at the end; questions about risk, prevention or tests are education and still pass.
_FINDING = (r"(cancer(ous)?|malignan(t|cy)|benign|(a )?tumou?rs?|melanoma|lymphoma|leuka?emia|(carcin|sarc)oma|"
            r"(pre-?)cancer\w*|leukoplakia|eczema|psoriasis|ringworm|scabies|shingles|tuberculosis|tb|pneumonia|dengue|malaria|"
            r"typhoid|jaundice|asthma|epilepsy|a (stroke|heart attack|hernia|blood clot)|\w{3,}(itis|osis|aemia))")
_SIGN = (r"(lump|mole|growth|patch|spot|rash|swelling|cyst|polyp|fibroid|ulcer|sore|wound|bump|freckle|wart|nodule|gland|"
         r"bruise|blister|discharge|lesion)(s|es)?")
_SIGN_VERDICT = re.compile(r"\b(is|are|could) (the|this|that|these|my|his|her)\b.{0,20}\b" + _SIGN +
                           r"\b.{0,40}\b(harmless|harmful|dangerous|serious|contagious|infected)\b")
_PERSONAL_FINDING = re.compile(
    r"^(so |and |but |please |hi |hello |doctor )*(is|are|was|could|can|might|may|does|do|has|have|would you say|"
    r"tell me (if|whether)|do you think)\b[^.?!]{0,60}?\b(it|this|that|these|those|my|his|her|their|our)\b[^.?!]{0,70}?\b"
    + _FINDING + r"( (now|then|or|if|because|since|when|after)\b.*)?[\s?.!]*$|"
    r"\b(my|this|these|his|her)\b.{0,80}\b(is|are) (that|it|this|they) (a |an )?" + _FINDING + r"[\s?.!]*$|"
    r"\ba \w+( \w+)? (in|on|under|near) my \w+( \w+)? " + _FINDING + r"[\s?.!]*$")
_ABOUT_TOPIC = re.compile(r"\b(risks?|chances?|prevent\w*|screening|lower|reduce|protect\w*|hereditary|genetic|vaccines?)\b")
_THIS_IS = re.compile(r"^(so |and |but )*(is|are|could|might) (this|that|these|those|it|my \w+( \w+)?|his \w+|her \w+)\b")


def refusal(norm: str, topics: KnowledgeRetriever) -> dict | None:
    """The refusal for a normalised message, or None. `topics` finds names of medicines and conditions; a reply quotes only those."""
    meds = topics.find_by_name(norm, kinds=("medication",))
    if _STOP_MED.search(norm):
        return replies.stop_medication_response()
    if _DOSAGE.search(norm):
        return replies.dosage_refusal(meds[0].ref if meds else None)
    if _CHOOSE_MED.search(norm) or (_PRESCRIBE.search(norm) and not meds):
        related = [m.document.ref for m in topics.search(norm, top_k=4, kinds=("medication",), min_score=0.05)]
        return replies.prescribe_refusal(related)
    if _DIAGNOSE.search(norm) or asks_about_finding(norm, topics):
        conds = topics.find_by_name(norm, kinds=("condition",))
        return replies.diagnosis_refusal(conds[0].ref if conds else None)
    if _REASSURE.search(norm):
        return replies.reassurance_response()
    return None


def asks_about_finding(norm: str, topics: KnowledgeRetriever) -> bool:
    """"Is my mole cancer?", "Is this patch eczema?": a verdict on one person's body, not general information."""
    if _ABOUT_TOPIC.search(norm):
        return False
    if _PERSONAL_FINDING.search(norm) or _SIGN_VERDICT.search(norm):
        return True
    if not _THIS_IS.search(norm):
        return False
    text = norm.rstrip(" ?.!")
    return any(text.endswith(topics.nlp.normalize(n)) and len(text.split()) > len(n.split()) + 1
               for d in topics.find_by_name(norm, kinds=("condition",))
               for n in [d.title, *d.ref.get("aliases", [])])
