"""Health Risk Engine API texts (PR 6). Rule structure lives in config.py."""

from __future__ import annotations

# Shown with every result produced by synthetic rules. Exact wording required by the PR 6 brief.
DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic risk rules, not medically validated."

UNAVAILABLE_MESSAGE = (
    "Health risk insights are not available: no clinically approved risk rules are configured. "
    "This says nothing about whether you have any health risk."
)
CATEGORY_UNAVAILABLE = "No approved rule exists for this category, so it was not evaluated."
PRODUCTION_NOTE = (
    "PreventVital ships without clinical risk rules. Rules run only after a clinician approves a cited, "
    "versioned configuration. Supported categories are names, not diagnoses."
)
CRITICAL_FIRST_NOTE = (
    "A result below needs prompt attention. It is shown before any risk insight. Contact your doctor or the "
    "laboratory promptly; if you feel unwell or this is an emergency, call 112."
)
GENERAL_NOTE = (
    "Risk insights are patterns in your confirmed lab results that approved rules mark for follow-up. They are not "
    "diagnoses. A rule that did not match does not mean you have no health risk."
)
