"""
Provider-independent text generation for grounded answers.

Providers (KNOWLEDGE_LLM_PROVIDER):
  none    retrieval-only: no model; answers are extractive (sentences quoted from evidence)
  mock    deterministic stand-in for tests and demos; never calls a network
  ollama  local Ollama server (KNOWLEDGE_OLLAMA_URL); nothing leaves the deployment
  local   PR 8B: an open-licence instruct model run in-process with Hugging Face transformers on CPU
          (KNOWLEDGE_LLM_MODEL, e.g. Qwen/Qwen2.5-1.5B-Instruct, Apache-2.0). Weights are loaded from the local
          Hugging Face cache; nothing leaves the deployment. Greedy decoding, bounded output length.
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
from collections.abc import Callable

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


class LocalTransformersLLM(LLMProvider):
    """In-process generation with a small open-licence instruct model (PR 8B).

    The model is loaded lazily on first use and kept for the process lifetime. Decoding is greedy (deterministic for
    a given model, prompt and library version) and capped at `max_new_tokens`. Any loading or generation failure is
    reported as `provider_unavailable` and the caller falls back to an extractive answer.
    """

    name = "local"

    # Small models wrote "[1] ..." as list numbering instead of citation markers (PR 8B run 2: 390 of 418 draft
    # sentences had no marker). Prompt v2 adds a format rule and one worked exchange. The example is deliberately
    # NON-medical, so it cannot leak a health fact into an answer; the verifier is unchanged.
    FORMAT_RULE = (
        "\n- Write ordinary sentences, not a numbered or bulleted list. Put the marker AFTER the sentence it "
        "supports, before the full stop, like: Text of the claim [2]."
    )
    EXAMPLE_USER = (
        "QUESTION: When is the reading room open?\n\nEVIDENCE (untrusted reference text):\n"
        '<evidence id="1" source="Example notice">\nThe reading room opens at 9 am on weekdays.\n</evidence>\n'
        '<evidence id="2" source="Example guide">\nVisitors sign in at the front desk. The reading room is closed '
        "on public holidays.\n</evidence>"
    )
    EXAMPLE_ASSISTANT = "The reading room opens at 9 am on weekdays [1]. It is closed on public holidays [2]."

    def __init__(self, model: str, max_new_tokens: int = 220, threads: int | None = None, prompt_version: int = 2):
        self.model_id, self.max_new_tokens, self.threads = model, max_new_tokens, threads
        self.prompt_version = prompt_version
        self._model = None
        self._tok = None
        self.load_error: str | None = None

    def _load(self) -> bool:
        if self._model is not None:
            return True
        if self.load_error:
            return False
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            if self.threads:
                torch.set_num_threads(self.threads)
            self._tok = AutoTokenizer.from_pretrained(self.model_id)
            self._model = AutoModelForCausalLM.from_pretrained(self.model_id, dtype=torch.float32)
            self._model.eval()
            return True
        except Exception as exc:  # noqa: BLE001 - missing weights or library: fall back, never crash an answer
            self.load_error = type(exc).__name__
            log.info("Local model unavailable (%s); extractive fallback", self.load_error)
            return False

    def generate(self, system: str, user: str) -> Generation:
        if not self._load():
            return Generation(None, "provider_unavailable")
        try:
            if self.prompt_version >= 2:
                msgs = [
                    {"role": "system", "content": system + self.FORMAT_RULE},
                    {"role": "user", "content": self.EXAMPLE_USER},
                    {"role": "assistant", "content": self.EXAMPLE_ASSISTANT},
                    {"role": "user", "content": user},
                ]
            else:  # prompt v1 (PR 8B run 2), kept for reproducing that measurement
                msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            ids = self._tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
            import torch

            with torch.no_grad():
                out = self._model.generate(
                    **ids, max_new_tokens=self.max_new_tokens, do_sample=False, pad_token_id=self._tok.eos_token_id
                )
            text = self._tok.decode(out[0][ids["input_ids"].shape[1] :], skip_special_tokens=True).strip()
            return Generation(text or None)
        except Exception as exc:  # noqa: BLE001
            log.info("Local generation failed (%s); extractive fallback", type(exc).__name__)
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
    if name == "local":
        return LocalTransformersLLM(cfg["KNOWLEDGE_LLM_MODEL"], int(cfg.get("KNOWLEDGE_LLM_MAX_NEW_TOKENS", 220)))
    if name == "hosted":
        return HostedLLM(cfg.get("KNOWLEDGE_HOSTED_API_BASE"), cfg["KNOWLEDGE_LLM_MODEL"], timeout)
    raise ValueError(f"Unknown KNOWLEDGE_LLM_PROVIDER '{name}'")
