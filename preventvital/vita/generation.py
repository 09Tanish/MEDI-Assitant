"""
Provider-independent generation policy for VITA (Phase 10).

VITA never lets a language model decide anything clinical and never gives a model the user's personal values. The
only thing a model could ever do is re-phrase evidence for a GENERAL question, inside the existing knowledge
pipeline, where every sentence is checked against the cited passages (`knowledge.answer.ask`: unsupported sentences
are dropped; with none left the answer falls back to extractive sentences or abstains).

Even that is off unless the configured model is listed in `governance/vita_generation.json` under
`approved_models`. The list is empty: the Qwen models evaluated in PR 8B / Phase 9B are recorded as NOT approved, so
configuring them does not activate them for VITA, in any environment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..knowledge.llm import LLMProvider, NoLLM

POLICY_PATH = Path(__file__).resolve().parents[2] / "governance" / "vita_generation.json"


@lru_cache(maxsize=1)
def policy() -> dict:
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class GenerationChoice:
    provider: LLMProvider
    mode: str  # "extractive" | "verified_generation"
    configured_provider: str
    configured_model: str | None
    reason: str


def _norm(model: str | None) -> str:
    return (model or "").strip().lower()


def is_approved(provider_name: str, model: str | None) -> bool:
    return any(a.get("provider") == provider_name and _norm(a.get("model")) == _norm(model)
               for a in policy()["approved_models"])


def choose(cfg: dict, knowledge_provider: LLMProvider) -> GenerationChoice:
    """The provider VITA may hand to the knowledge pipeline. Defaults to no generation (extractive)."""
    name = cfg.get("KNOWLEDGE_LLM_PROVIDER", "none")
    model = cfg.get("KNOWLEDGE_LLM_MODEL") if name != "none" else None
    if name == "none":
        return GenerationChoice(NoLLM(), "extractive", name, None, "extractive_default")
    if name == "mock" and cfg.get("ENV_NAME") == "testing":  # test double only; never outside the test config
        return GenerationChoice(knowledge_provider, "verified_generation", name, model, "test_double")
    if not is_approved(name, model):
        return GenerationChoice(NoLLM(), "extractive", name, model, "generation_model_not_approved")
    return GenerationChoice(knowledge_provider, "verified_generation", name, model, "approved_model")


def public_status(cfg: dict) -> dict:
    name = cfg.get("KNOWLEDGE_LLM_PROVIDER", "none")
    model = cfg.get("KNOWLEDGE_LLM_MODEL") if name != "none" else None
    approved = name != "none" and is_approved(name, model)
    return {"mode": "verified_generation" if approved else "extractive",
            "approved_models": [a["model"] for a in policy()["approved_models"]],
            "evaluated_not_approved": [m["model"] for m in policy()["evaluated_not_approved"]],
            "note": "Answers are sentences taken from approved reference sources, each with its citation. No "
                    "generative model is approved for medical answers in this release."}
