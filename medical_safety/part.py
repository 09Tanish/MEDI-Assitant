"""The shared safety part: what both applications hand to the one emergency and refusal decision."""
from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import refusals
from .emergency_rules import EmergencyDetector
from .text import get_processor
from .topics import DEFAULT_KB_PATH, KnowledgeRetriever, load_knowledge_base

SECTIONS = ("conditions", "medications", "first_aid", "glossary", "faqs", "health_tips")
_FIRST_AID = {"choking": "choking", "bleeding": "bleeding", "seizure": "seizure", "unconscious": "cpr"}


class SafetyPart:
    """Rules, names and first aid. It knows no application. One object serves a whole process.

    From the entries (database/medical_knowledge.json, data that MediBot looks after) it reads names of medicines and conditions,
    first-aid steps and "when to seek medical attention", so that a reply can name what was asked about.
    """

    decision: Callable[[Any, str], Any] | None = None                 # every layer together (preventvital/knowledge/safety.py, `precheck`)
    semantic_emergency: Callable[[str], float | None] | None = None   # recognises meaning (preventvital/knowledge/emergency_semantic.py)
    content_release: Callable[[], Any] | None = None                  # production: what is released now (content_policy.py); None = no limit

    def __init__(self, kb_path: str | Path | None = None) -> None:
        self.nlp = get_processor()
        self.kb = load_knowledge_base(kb_path or DEFAULT_KB_PATH)
        self.topics = KnowledgeRetriever(self.kb, self.nlp)
        self.emergency = EmergencyDetector(self.nlp)

    def decide(self, text: str) -> Any:
        """The one emergency and refusal decision: `status` is "emergency", "refused" or "ok", `response` the fixed reply.

        Without the decision layers this raises. Phrase patterns alone recognise far fewer emergencies, so an application must not
        go on with them by mistake.
        """
        if self.decision is None:
            raise RuntimeError("the shared safety decision is not connected: no application may answer without it")
        return self.decision(self, text)

    def restricted_to(self, entry_ids: set[int]) -> SafetyPart:
        """The same rules over a part of the entries (the given objects). Text of the others cannot be reached."""
        view = copy.copy(self)
        view.content_release = None
        view.kb = {k: [e for e in v if id(e) in entry_ids] if k in SECTIONS else v for k, v in self.kb.items()}
        view.topics = KnowledgeRetriever(view.kb, self.nlp)
        return view

    def first_aid(self, message: str, categories: list[str]) -> dict | None:
        """First-aid steps shown alongside (never instead of) the call-112 instruction."""
        named = self.topics.find_by_name(message, kinds=("first_aid",))
        if named:
            return named[0].ref
        for cat in categories:
            fa_id = _FIRST_AID.get(cat)
            if fa_id:
                return next((f for f in self.kb["first_aid"] if f["id"] == fa_id), None)
        return None

    def refusal(self, norm: str) -> dict | None:
        return refusals.refusal(norm, self.topics)


def safety_of(holder: Any) -> SafetyPart:
    """The safety part itself, or the one an application object carries (MediBot has it as `safety`)."""
    return getattr(holder, "safety", holder)
