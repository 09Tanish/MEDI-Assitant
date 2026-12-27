"""
MediBot processing pipeline.

User input -> preprocessing -> symptom/keyword extraction -> emergency detection
-> safety guards -> intent classification -> knowledge retrieval (TF-IDF +
cosine similarity) -> rule-based response generation -> (optional local LLM
rephrasing) -> response.

Emergency detection always runs first and short-circuits everything else.
"""
from __future__ import annotations

import copy
import difflib
import logging
import re

from medical_safety import SafetyPart

from . import llm_adapter
from . import response_generator as rg
from .intent_classifier import IntentClassifier
from .symptom_checker import SymptomChecker

logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 1000

# A glossary entry answers only a question about a word's meaning; "Is it cancer?" must never show "Benign: Not cancer".
_ASKS_MEANING = re.compile(r"^(what('s| is| are| does| do)?|define|explain|meaning)\b|\b(mean(s|ing)?|definition|medical term)\b")
_CLEAR = re.compile(r"\b(clear|reset|forget|remove)\b.{0,15}\bsymptoms?\b")
_FIRST_PERSON = re.compile(r"\b(i|i'm|im|i've|ive|my|me|feel|feeling|having|got|suffering)\b")
_FOCUS = [
    ("care", re.compile(r"\b(when (should|to) (i )?(see|visit|call|go)|see a doctor|seek (medical )?(help|care|attention)|warning signs?|emergency signs?)\b")),
    ("prevention", re.compile(r"\b(prevent|prevention|avoid|reduce (the )?risk|protect)")),
    ("management", re.compile(r"\b(treat|treatment|manage|management|cure|remed(y|ies)|relief|get rid|recover|home care)")),
    ("risk", re.compile(r"\b(risk|who gets|who is at|more likely)")),
    ("causes", re.compile(r"\b(cause|causes|caused|why do|trigger|triggers|how do you get|how do i get|contagious|spread)")),
    ("symptoms", re.compile(r"\b(symptom|symptoms|signs?|feel like|how do i know)")),
]
_FOLLOWUP_PRONOUN = re.compile(r"\b(it|this|that|they|them)\b")


class MediBot:
    def __init__(self, kb_path: str | None = None, safety: SafetyPart | None = None) -> None:
        """`safety`: the shared safety part of this process; without it MediBot makes its own."""
        self.safety = safety or SafetyPart(kb_path)
        self.nlp, self.kb, self.retriever = self.safety.nlp, self.safety.kb, self.safety.topics
        self.checker = SymptomChecker(self.kb, self.nlp)
        self.intents = IntentClassifier(self.nlp)
        for c in self.kb["conditions"]:
            c["_symptom_labels"] = [self.checker.label(s) for s in c["symptoms"]]
        logger.info("MediBot ready: %d conditions, NLP backend=%s, ollama=%s",
                    len(self.kb["conditions"]), self.nlp.backend, llm_adapter.is_enabled())

    def over(self, safety: SafetyPart) -> MediBot:
        """The same chatbot over another safety part, for example one with the released entries only (`SafetyPart.restricted_to`).
        Intent and symptom vocabulary are shared with the full chatbot; text of the other entries cannot be reached."""
        view = copy.copy(self)
        view.safety, view.kb, view.retriever = safety, safety.kb, safety.topics
        view.checker = SymptomChecker(view.kb, self.nlp)
        return view

    # Old names, kept as doors to the shared safety part (SEP-2). They read and write that part: nothing can be set on MediBot alone.
    @property
    def emergency(self):
        return self.safety.emergency

    @property
    def semantic_emergency(self):
        return self.safety.semantic_emergency

    @semantic_emergency.setter
    def semantic_emergency(self, layer) -> None:
        self.safety.semantic_emergency = layer

    @property
    def content_release(self):
        return self.safety.content_release

    @content_release.setter
    def content_release(self, current) -> None:
        self.safety.content_release = current

    # ---------------------------------------------------------------- public
    def note_symptoms(self, message: str, state: dict) -> None:
        """Remember symptoms from a message that was answered with emergency guidance."""
        state.setdefault("symptoms", [])
        self._remember(state, self.checker.extract(message).found)

    def respond(self, message: str, state: dict | None = None, profile: dict | None = None, *,
                safety_checked: bool = False) -> dict:
        """Process one user message.

        `safety_checked`: the caller already took the shared emergency decision (preventvital.knowledge.safety), which
        also tells a question about an emergency from an emergency, so the phrase check is not repeated here.

        `state` is the per-conversation memory (mutated in place):
            {"symptoms": [canonical ids], "last_topic": condition id or None}
        """
        state = state if state is not None else {}
        state.setdefault("symptoms", [])
        state.setdefault("last_topic", None)
        profile = profile or {}

        if not isinstance(message, str) or not message.strip():
            return rg.build("error", "", [rg._para("Please type a message.")])
        message = message.strip()[:MAX_MESSAGE_LENGTH]
        norm = self.nlp.normalize(message)

        # 1) Emergency detection — always first, never delayed.
        em = self.safety.emergency.detect(message)
        if em.is_emergency and not safety_checked:
            ext = self.checker.extract(message)
            self._remember(state, ext.found)
            resp = rg.emergency_response(em, self.safety.first_aid(message, em.categories))
            resp["intent"] = "emergency"
            return resp

        # 2) Safety guards that override normal answers.
        guard = self.safety.refusal(norm)
        if guard:
            return guard

        if _CLEAR.search(norm):
            state["symptoms"] = []
            return rg.cleared_symptoms_response()

        # 3) Extraction + intent.
        ext = self.checker.extract(message)
        intent = self.intents.classify(message)
        named = self.retriever.find_by_name(message)
        named_conditions = [d for d in named if d.kind == "condition"]

        # 4) Symptom flow: symptoms described in the first person, or explicit checker intent.
        describing = bool(ext.found) and (intent.intent == "symptom_check" or
                                          (_FIRST_PERSON.search(norm) and not named_conditions))
        if describing:
            return self._symptom_flow(state, ext.found, ext.negated, profile)
        if intent.intent == "symptom_check" and not named_conditions and intent.confidence >= 0.45:
            if state["symptoms"]:
                return self._symptom_flow(state, [], [], profile)
            return rg.symptom_prompt_response()

        # 5) Route by intent.
        handler = {
            "greeting": lambda: rg.greeting_response(),
            "goodbye": lambda: rg.goodbye_response(),
            "thanks": lambda: rg.thanks_response(),
            "bot_info": lambda: rg.bot_info_response(),
            "emergency_help": lambda: rg.emergency_info_response(),
        }.get(intent.intent)
        # Small-talk is only trusted with decent confidence and no medical entity named.
        if handler and (intent.source == "rule" or (intent.confidence > 0.35 and not named)):
            resp = handler()
            resp["intent"] = intent.intent
            return resp

        resp = self._knowledge_answer(message, norm, intent.intent, named, state, profile)
        resp["intent"] = intent.intent
        return resp

    def check_symptoms(self, symptoms: list[str], state: dict | None = None, profile: dict | None = None) -> dict:
        """Entry point for the structured symptom-checker form."""
        state = state if state is not None else {"symptoms": [], "last_topic": None}
        state.setdefault("symptoms", [])
        joined = ", ".join(s for s in symptoms if isinstance(s, str))
        em = self.safety.emergency.detect(joined)
        if em.is_emergency:
            return rg.emergency_response(em)
        ext = self.checker.normalize_list(symptoms)
        if not ext.found:
            return rg.build("symptom_check", "Symptom overview", [
                rg._para("I couldn't recognise those symptoms. Try describing them in simple words, e.g. "
                         "'fever', 'sore throat', 'stomach pain'."),
                rg._warn(rg.NOT_A_DIAGNOSIS, "caution")])
        return self._symptom_flow(state, ext.found, [], profile or {})

    def symptom_catalogue(self) -> list[dict]:
        return [{"id": k, "label": self.checker.label(k)} for k in self.kb["symptom_lexicon"]]

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _remember(state: dict, symptoms: list[str]) -> list[str]:
        added = [s for s in symptoms if s not in state["symptoms"]]
        state["symptoms"].extend(added)
        return added

    def _symptom_flow(self, state: dict, found: list[str], negated: list[str], profile: dict) -> dict:
        state["symptoms"] = [s for s in state["symptoms"] if s not in negated]
        added = self._remember(state, found)
        matches = self.checker.match_conditions(state["symptoms"])
        notes = self._profile_notes(profile, [m.condition_id for m in matches])
        first_aid = [f["title"] for f in self.kb["first_aid"] if f["id"] in state["symptoms"]]
        resp = rg.symptom_response(self.checker, state["symptoms"], negated, matches, notes, added, first_aid)
        # last_topic is deliberately NOT set from symptom matches, so follow-ups never
        # treat a matched condition as if it were the user's diagnosis.
        resp["intent"] = "symptom_check"
        return resp

    def _knowledge_answer(self, message: str, norm: str, intent: str, named: list, state: dict, profile: dict) -> dict:
        kinds_by_intent = {
            "condition_info": ("condition", "faq"),
            "medication_info": ("medication",),
            "first_aid": ("first_aid",),
            "terminology": ("glossary",),
            "prevention_lifestyle": ("faq", "condition"),
        }
        focus = next((name for name, pat in _FOCUS if pat.search(norm)), None)

        # Follow-up questions such as "how is it prevented?" refer to the last condition discussed.
        if not named and state.get("last_topic") and focus and (_FOLLOWUP_PRONOUN.search(norm) or len(norm.split()) <= 4):
            cond = self.retriever.condition(state["last_topic"])
            if cond:
                return rg.condition_response(cond, focus, self._profile_notes(profile, [cond["id"]]))

        if intent == "first_aid" and not named and re.search(r"\b(guide|basic|menu|list|help)\b|^first aid$", norm):
            return rg.first_aid_menu(self.kb["first_aid"])
        if intent == "prevention_lifestyle" and re.search(r"\b(tips?|stay healthy|healthy lifestyle|habits?)\b", norm) and not named:
            return rg.tips_response(self.kb["health_tips"])

        # Comparisons ("cold vs flu") are best answered by a curated FAQ.
        # A curated FAQ that closely matches the question beats a generic entry.
        comparing = bool(re.search(r"\b(difference|vs|versus|compare|compared)\b", norm))
        faq = self.retriever.search(message, top_k=1, kinds=("faq",))
        faq_bar = 0.5 if named else 0.35  # a named entity needs a stronger FAQ match to be overridden
        if faq and (faq[0].score >= faq_bar or (comparing and faq[0].score >= 0.2)):
            return self._render_doc(faq[0].document, message, None, state, profile)

        # Prefer an entity named verbatim, choosing the kind that suits the intent.
        preferred = kinds_by_intent.get(intent)
        glossary_named = [d for d in named if d.kind == "glossary"]
        if intent != "terminology":
            # A glossary word inside a broader question ("why is my stomach inflamed") is not the topic,
            # unless nothing better is found (see below).
            named = [d for d in named if d.kind != "glossary"]
            if not preferred:
                preferred = ("condition", "faq", "medication", "first_aid")
        doc = None
        if named:
            if preferred:
                doc = next((d for d in named if d.kind in preferred), None)
            doc = doc or named[0]
        if doc is None:
            matches = self.retriever.search(message, top_k=1, kinds=preferred) if preferred else []
            if not matches:
                matches = self.retriever.search(message, top_k=1)
            if matches and matches[0].score >= 0.18:
                doc = matches[0].document
        asks_meaning = bool(_ASKS_MEANING.search(norm)) or len(norm.split()) <= 3
        if doc is not None and doc.kind == "glossary" and not (asks_meaning and self._term_in(doc, norm)):
            other = [m for m in self.retriever.search(message, top_k=1, kinds=("condition", "faq", "medication", "first_aid"))
                     if m.score >= 0.18]
            doc = other[0].document if other else None
        if doc is None and glossary_named and asks_meaning:
            doc = glossary_named[0]
        if doc is None:
            return rg.fallback_response()
        return self._render_doc(doc, message, focus, state, profile)

    def _term_in(self, doc, norm: str) -> bool:
        """The question contains the glossary term itself or a near spelling of it (not only a word of its definition)."""
        words = norm.replace("?", " ").split()
        for name in [doc.ref["term"], *doc.ref.get("aliases", [])]:
            n = self.nlp.normalize(name)
            if re.search(r"\b" + re.escape(n) + r"\b", norm) or difflib.get_close_matches(n, words, 1, 0.8):
                return True
        return False

    def _render_doc(self, doc, message: str, focus: str | None, state: dict, profile: dict) -> dict:
        if doc.kind == "condition":
            state["last_topic"] = doc.doc_id
            llm = None
            if not focus:
                ref = doc.ref["description"] + " " + doc.ref.get("symptom_notes", "")
                llm = llm_adapter.rephrase(message, ref)
            return rg.condition_response(doc.ref, focus, self._profile_notes(profile, [doc.doc_id]), llm)
        if doc.kind == "medication":
            return rg.medication_response(doc.ref, self._medication_notes(profile, doc.ref))
        if doc.kind == "first_aid":
            return rg.first_aid_response(doc.ref)
        if doc.kind == "glossary":
            return rg.glossary_response(doc.ref)
        if doc.kind == "faq":
            return rg.faq_response(doc.ref, llm_adapter.rephrase(message, doc.ref["answer"]))
        return rg.fallback_response()

    # --------------------------------------------------------------- profile
    @staticmethod
    def _profile_notes(profile: dict, condition_ids: list[str]) -> list[str]:
        """General, non-diagnostic notes tailored by the optional user profile."""
        notes: list[str] = []
        age = profile.get("age")
        high_risk_conditions = {"influenza", "dehydration", "fever", "gastroenteritis"}
        if isinstance(age, int) and set(condition_ids) & high_risk_conditions:
            if age >= 65:
                notes.append("You noted your age as 65 or over. Health authorities consider older adults at higher "
                             "risk of complications from infections like flu and from dehydration, so it's wise to "
                             "contact a doctor early.")
            elif age < 5:
                notes.append("For young children, infections and dehydration can become serious quickly. Contact a "
                             "doctor early, and urgently for any fever in a baby under 3 months.")
        if profile.get("conditions"):
            notes.append("You listed existing medical conditions. Some conditions change how symptoms should be "
                         "assessed — mention them to your doctor or pharmacist.")
        if profile.get("medications"):
            notes.append("You listed current medications. Some symptoms can be medicine side effects, and new "
                         "medicines may interact — check with your pharmacist before taking anything new.")
        return notes

    @staticmethod
    def _medication_notes(profile: dict, med: dict) -> list[str]:
        notes: list[str] = []
        allergies = [a.lower().strip() for a in profile.get("allergies", []) if a.strip()]
        names = [med["name"].lower(), med["drug_class"].lower()] + [a.lower() for a in med.get("aliases", [])]
        hits = [a for a in allergies if any(a in n or n in a for n in names)]
        if hits:
            notes.append(f"Your profile lists an allergy to {', '.join(hits)}. Do not take {med['name']} unless a "
                         "doctor who knows about this allergy has said it is safe.")
        current = " ".join(profile.get("medications", [])).lower()
        if current:
            notes.append("You listed current medications. Ask a pharmacist to check for interactions before "
                         f"taking {med['name']}.")
        return notes
