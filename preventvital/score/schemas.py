"""Vital Score API texts and request bodies (PR 5). Configuration structure lives in config.py."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

# Shown wherever a synthetic configuration produced a number. Exact wording required by the PR 5 brief.
DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic score, not medically validated."

UNAVAILABLE_MESSAGE = (
    "A Vital Score is not available: no clinically approved scoring methodology is configured. "
    "Your confirmed lab results are still available on the lab reports page."
)
PRODUCTION_UNAVAILABLE_NOTE = (
    "PreventVital ships without a scoring methodology. A score is only calculated with a configuration "
    "approved by a clinician through the review workflow. Domains such as metabolic, heart, liver and "
    "kidney, nutrition and lifestyle are proposals, not approved categories."
)


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: str
    approver_name: str = Field(min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=1000)
    attestation: bool | None = None
