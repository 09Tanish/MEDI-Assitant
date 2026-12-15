"""
Provider-independent text generation for grounded answers.

Providers (KNOWLEDGE_LLM_PROVIDER):
  none    retrieval-only: no model; answers are extractive (sentences quoted from evidence)
  mock    deterministic stand-in for tests and demos; never calls a network
  ollama  local Ollama server (KNOWLEDGE_OLLAMA_URL); nothing leaves the deployment
  hosted  an OpenAI-compatible chat-completions endpoint (KNOWLEDGE_HOSTED_API_BASE),
          key from the PREVENTVITAL_LLM_API_KEY environment variable only.
          `external = True`: used only for signed-in users who granted
          `third_party_ai_processing` consent (enforced by the caller).

Whatever a provider returns is treated as a draft: answer.verify() drops any
sentence that is not supported by the cited evidence. A provider failure is
never an error for the user; the caller falls back to an extractive answer.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger(__name__)


@dataclass
class Generation:
    text: str | None
    error: str | None = None


class LLMProvider:
    name = "base"
    external = False

    def generate(self, system: str, user: str) -> Generation:  # pragma: no cover - interface
        raise NotImplementedError


class NoLLM(LLMProvider):
    name = "none"

    def generate(self, system: str, user: str) -> Generation:
        return Generation(None, "retrieval_only")


_EVIDENCE_RE = re.compile(r'<evidence id="(\d+)"[^>]*>\n(.*?)\n</evidence>', re.S)


def default_mock_responder(system: str, user: str) -> str:
    """Cites the first sentence of each evidence block, like an obedient model would."""
    parts = []
    for n, body in _EVIDENCE_RE.findall(user)[:3]:
        first = re.split(r"(?<=[.!?])\s+", body.strip())[0]
        parts.append(f"{first} [{n}]")
    return " ".join(parts) or "I could not find this in the sources."


class MockLLM(LLMProvider):
    name = "mock"

    def __init__(self, responder: Callable[[str, str], str] | None = None) -> None:
        self.responder = responder or default_mock_responder
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str) -> Generation:
        self.calls.append((system, user))
        return Generation(self.responder(system, user))


def _post_json(url: str, payload: dict, timeout: float, headers: dict | None = None) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **(headers or {})}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - configured URL only
        return json.loads(resp.read().decode())


class OllamaLLM(LLMProvider):
    name = "ollama"

    def __init__(self, url: str, model: str, timeout: float) -> None:
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout

    def generate(self, system: str, user: str) -> Generation:
        payload = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": 0.1},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            data = _post_json(f"{self.url}/api/chat", payload, self.timeout)
            return Generation((data.get("message") or {}).get("content", "").strip() or None)
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            log.info("Ollama unavailable (%s); extractive fallback", type(exc).__name__)
            return Generation(None, "provider_unavailable")


class HostedLLM(LLMProvider):
    name = "hosted"
    external = True

    def __init__(self, api_base: str | None, model: str, timeout: float) -> None:
        self.api_base, self.model, self.timeout = (api_base or "").rstrip("/"), model, timeout

    def generate(self, system: str, user: str) -> Generation:
        key = os.environ.get("PREVENTVITAL_LLM_API_KEY")
        if not self.api_base or not key:
            return Generation(None, "provider_not_configured")
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            data = _post_json(
                f"{self.api_base}/chat/completions", payload, self.timeout, {"Authorization": f"Bearer {key}"}
            )
            choice = (data.get("choices") or [{}])[0]
            return Generation(((choice.get("message") or {}).get("content") or "").strip() or None)
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            # Never log the response body or the request: it may contain the user's question.
            log.info("Hosted LLM unavailable (%s); extractive fallback", type(exc).__name__)
            return Generation(None, "provider_unavailable")


def build_provider(cfg: dict) -> LLMProvider:
    name = cfg["KNOWLEDGE_LLM_PROVIDER"]
    timeout = float(cfg["KNOWLEDGE_LLM_TIMEOUT_SECONDS"])
    if name == "none":
        return NoLLM()
    if name == "mock":
        return MockLLM()
    if name == "ollama":
        return OllamaLLM(cfg["KNOWLEDGE_OLLAMA_URL"], cfg["KNOWLEDGE_LLM_MODEL"], timeout)
    if name == "hosted":
        return HostedLLM(cfg.get("KNOWLEDGE_HOSTED_API_BASE"), cfg["KNOWLEDGE_LLM_MODEL"], timeout)
    raise ValueError(f"Unknown KNOWLEDGE_LLM_PROVIDER '{name}'")
