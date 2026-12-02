"""
Optional local-LLM integration through Ollama (http://localhost:11434).

Disabled unless MEDIBOT_USE_OLLAMA=1. The LLM is only ever used to rephrase an
answer that was already retrieved from the knowledge base; it never handles
emergencies, symptom matching or medication questions, and its output passes
a safety filter. If Ollama is missing, slow or returns anything unsafe, the
caller falls back to the rule-based answer.
"""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

OLLAMA_URL = os.environ.get("MEDIBOT_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("MEDIBOT_OLLAMA_MODEL", "llama3.2:3b")
TIMEOUT = float(os.environ.get("MEDIBOT_OLLAMA_TIMEOUT", "20"))

SYSTEM_PROMPT = (
    "You are MediBot, an educational health-information assistant, not a doctor. "
    "Rewrite the REFERENCE text as a short, friendly answer to the QUESTION. "
    "Use ONLY facts in the REFERENCE. Do not add facts, diagnoses, medicine names, doses or numbers that are not in it. "
    "Do not tell the user they have or do not have any condition. Keep it under 120 words."
)

_UNSAFE = [
    re.compile(r"\b\d+(\.\d+)?\s?(mg|mcg|ml|g|units?|tablets?|pills?)\b", re.I),  # dosages
    re.compile(r"\byou (definitely|certainly|probably|likely) have\b", re.I),
    re.compile(r"\byou (do not|don't) have\b", re.I),
    re.compile(r"\b(stop|discontinue) (taking )?(your )?(medication|medicine|insulin|tablets)\b", re.I),
    re.compile(r"\bnothing to worry about\b", re.I),
]


def is_enabled() -> bool:
    return os.environ.get("MEDIBOT_USE_OLLAMA", "0") == "1"


def is_safe(text: str) -> bool:
    return bool(text) and not any(p.search(text) for p in _UNSAFE)


def rephrase(question: str, reference: str) -> str | None:
    """Return an LLM rephrasing of `reference`, or None to use the fallback."""
    if not is_enabled():
        return None
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"QUESTION: {question}\n\nREFERENCE:\n{reference}"},
        ],
    }
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            text = json.loads(resp.read().decode()).get("message", {}).get("content", "").strip()
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.info("Ollama unavailable, using offline engine: %s", exc)
        return None
    if not is_safe(text):
        logger.warning("Discarded LLM output that failed the safety filter")
        return None
    return text
