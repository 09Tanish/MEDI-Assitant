"""
Provider-independent chat adapters with tool calling for VITA (Phase 11).

A provider only ever *proposes*: tool calls (name + arguments) and draft text. The server validates and authorizes
every tool call (`vita.tools`), verifies every sentence (`vita.verify`) and falls back to the deterministic,
extractive VITA answer on any failure. No provider decides authorization, classification or arithmetic.

Adapters
  openai_compatible  POST {base}/chat/completions with `tools` (OpenAI, Google Gemini's OpenAI-compatible endpoint,
                     open-weight models served by Gemini/vLLM/Ollama). urllib only; no extra dependency.
  anthropic          the official `anthropic` Python SDK (optional dependency: requirements-llm.txt). The base URL and
                     key are passed explicitly; ambient ANTHROPIC_* variables are never read.
  scripted           deterministic test double; never touches a network.

Keys come from environment variables named in the configuration (e.g. PREVENTVITAL_OPENAI_API_KEY); they are never
logged, stored or returned. Errors are normalised to: provider_not_configured, provider_auth_failed, rate_limited,
provider_timeout, provider_unavailable, invalid_response, refused_by_provider, truncated.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

log = logging.getLogger(__name__)

ERRORS = ("provider_not_configured", "provider_auth_failed", "rate_limited", "quota_exhausted", "provider_timeout",
          "provider_unavailable", "invalid_response", "refused_by_provider", "truncated")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Any  # dict when the provider sent valid JSON; the raw string otherwise (rejected by validation)


@dataclass
class ChatTurn:
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int = 0
    stop_reason: str | None = None
    raw_assistant: Any = None  # provider-native assistant message, replayed unchanged on the next round


class ChatProvider:
    """Conversation state is kept by the caller as a neutral list:
    {"role": "user", "content": str} | {"role": "assistant", "turn": ChatTurn} |
    {"role": "tool_results", "results": [(ToolCall, json_text, is_error)]}"""
    name = "base"
    model: str | None = None
    external = True

    def complete(self, system: str, messages: list[dict], tools: list[dict], *,
                 max_tokens: int = 1200) -> ChatTurn:  # pragma: no cover - interface
        raise NotImplementedError


def _args(raw: Any) -> Any:
    if isinstance(raw, dict):
        return raw
    try:
        val = json.loads(raw or "{}")
        return val if isinstance(val, dict) else raw
    except (TypeError, ValueError):
        return raw


# ------------------------------------------------------------------------------------------- OpenAI-compatible
class OpenAICompatibleChat(ChatProvider):
    def __init__(self, name: str, base_url: str, model: str, key_env: str | None, timeout: float,
                 *, external: bool = True, extra: dict | None = None) -> None:
        self.name, self.base_url, self.model, self.key_env = name, base_url.rstrip("/"), model, key_env
        self.timeout, self.external, self.extra = timeout, external, extra or {}

    def _messages(self, system: str, messages: list[dict]) -> list[dict]:
        out: list[dict] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                out.append(m["turn"].raw_assistant or {"role": "assistant", "content": m["turn"].text or ""})
            else:
                for call, text, _err in m["results"]:
                    out.append({"role": "tool", "tool_call_id": call.id, "content": text})
        return out

    def complete(self, system, messages, tools, *, max_tokens=1200) -> ChatTurn:
        key = os.environ.get(self.key_env) if self.key_env else None
        if self.key_env and not key:
            return ChatTurn(error="provider_not_configured")
        # http(s) only: never file:, ftp: or a custom scheme (the urlopen below relies on this)
        if urllib.parse.urlsplit(self.base_url).scheme not in ("https", "http"):
            return ChatTurn(error="provider_not_configured")
        payload = {"model": self.model, "messages": self._messages(system, messages), **self.extra}
        if "max_completion_tokens" not in payload and "max_tokens" not in payload:
            payload["max_completion_tokens"] = max_tokens
        if tools:
            payload["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                                 "parameters": t["parameters"]}} for t in tools]
            payload["tool_choice"] = "auto"
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        started = time.perf_counter()
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(payload).encode(),
                                     headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # nosec B310
                data = json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            code = exc.code
            err = ("provider_auth_failed" if code in (401, 403) else "rate_limited" if code == 429
                   else "invalid_response" if code in (400, 404, 422) else "provider_unavailable")
            if code == 429:
                try:
                    body = json.loads(exc.read().decode() or "{}").get("error") or {}
                except (ValueError, OSError, AttributeError):
                    body = {}
                quota = ("insufficient_quota", "credit_balance_exhausted")
                if isinstance(body, dict) and (body.get("type") in quota or body.get("code") in quota):
                    err = "quota_exhausted"
            log.info("VITA provider %s HTTP %s", self.name, code)
            return ChatTurn(error=err, latency_ms=int((time.perf_counter() - started) * 1000))
        except (TimeoutError, socket.timeout):
            return ChatTurn(error="provider_timeout", latency_ms=int((time.perf_counter() - started) * 1000))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            log.info("VITA provider %s unavailable (%s)", self.name, type(exc).__name__)
            return ChatTurn(error="provider_unavailable", latency_ms=int((time.perf_counter() - started) * 1000))
        ms = int((time.perf_counter() - started) * 1000)
        try:
            choice = data["choices"][0]
            msg = choice["message"]
            usage = data.get("usage") or {}
            calls = [ToolCall(c.get("id") or f"call_{i}", c["function"]["name"], _args(c["function"].get("arguments")))
                     for i, c in enumerate(msg.get("tool_calls") or [])]
        except (KeyError, IndexError, TypeError):
            return ChatTurn(error="invalid_response", latency_ms=ms)
        finish = choice.get("finish_reason")
        raw = {"role": "assistant", "content": msg.get("content") or None}
        if msg.get("tool_calls"):
            raw["tool_calls"] = msg["tool_calls"]
        return ChatTurn(text=(msg.get("content") or "").strip() or None, tool_calls=calls,
                        error="truncated" if finish == "length" and not calls else
                        "refused_by_provider" if finish == "content_filter" else None,
                        input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"),
                        latency_ms=ms, stop_reason=finish, raw_assistant=raw)


# ------------------------------------------------------------------------------------------- Anthropic
def _strict(schema: dict) -> dict:
    """Anthropic strict tool schemas: every object closed; defaults are not part of the contract."""
    props = {k: {kk: vv for kk, vv in v.items() if kk != "default"} for k, v in schema.get("properties", {}).items()}
    return {**schema, "properties": props, "additionalProperties": False}


class AnthropicChat(ChatProvider):
    name = "anthropic"

    def __init__(self, model: str, key_env: str, timeout: float, *, base_url: str = "https://api.anthropic.com",
                 effort: str = "low", client_factory: Callable[..., Any] | None = None) -> None:
        self.model, self.key_env, self.timeout, self.base_url, self.effort = model, key_env, timeout, base_url, effort
        self.client_factory = client_factory

    def _client(self, key: str):
        if self.client_factory:
            return self.client_factory(api_key=key, base_url=self.base_url, timeout=self.timeout)
        import anthropic  # optional dependency
        return anthropic.Anthropic(api_key=key, base_url=self.base_url, timeout=self.timeout, max_retries=1)

    def _messages(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                out.append({"role": "assistant", "content": m["turn"].raw_assistant})
            else:  # every tool result of a round in ONE user message
                out.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": c.id, "content": text, **({"is_error": True} if err else {})}
                    for c, text, err in m["results"]]})
        return out

    def complete(self, system, messages, tools, *, max_tokens=1200) -> ChatTurn:
        key = os.environ.get(self.key_env)
        if not key:
            return ChatTurn(error="provider_not_configured")
        try:
            client = self._client(key)
        except ImportError:
            return ChatTurn(error="provider_not_configured")
        started = time.perf_counter()
        kwargs: dict = {"model": self.model, "max_tokens": max_tokens, "system": system,
                        "messages": self._messages(messages), "output_config": {"effort": self.effort}}
        if tools:  # forced tool_choice is not accepted by current models: auto + strict schemas
            kwargs["tools"] = [{"name": t["name"], "description": t["description"], "strict": True,
                                "input_schema": _strict(t["parameters"])} for t in tools]
            kwargs["tool_choice"] = {"type": "auto"}
        try:
            resp = client.messages.create(**kwargs)
        except Exception as exc:  # noqa: BLE001 - mapped below without importing the optional SDK eagerly
            ms = int((time.perf_counter() - started) * 1000)
            n = type(exc).__name__
            err = ("rate_limited" if n == "RateLimitError" else "provider_auth_failed"
                   if n in ("AuthenticationError", "PermissionDeniedError") else "provider_timeout"
                   if "Timeout" in n else "invalid_response" if n in ("BadRequestError", "NotFoundError",
                                                                     "UnprocessableEntityError")
                   else "provider_unavailable")
            log.info("VITA provider anthropic failed (%s)", n)
            return ChatTurn(error=err, latency_ms=ms)
        ms = int((time.perf_counter() - started) * 1000)
        stop = getattr(resp, "stop_reason", None)
        blocks = list(getattr(resp, "content", []) or [])
        texts = [b.text for b in blocks if getattr(b, "type", None) == "text"]
        calls = [ToolCall(b.id, b.name, _args(b.input)) for b in blocks if getattr(b, "type", None) == "tool_use"]
        usage = getattr(resp, "usage", None)
        err = ("refused_by_provider" if stop == "refusal" else "truncated" if stop == "max_tokens" and not calls
               else None)
        return ChatTurn(text="\n".join(texts).strip() or None, tool_calls=calls, error=err,
                        input_tokens=getattr(usage, "input_tokens", None),
                        output_tokens=getattr(usage, "output_tokens", None), latency_ms=ms, stop_reason=stop,
                        raw_assistant=[b.model_dump() if hasattr(b, "model_dump") else b for b in blocks])


# ------------------------------------------------------------------------------------------- scripted (tests)
class ScriptedChat(ChatProvider):
    """Returns pre-written turns; `script(system, messages, tools)` may inspect what the server sent."""
    name = "scripted"
    external = False

    def __init__(self, script: Callable[[str, list, list], ChatTurn] | list[ChatTurn], model: str = "scripted"):
        self.script, self.model, self.seen = script, model, []

    def complete(self, system, messages, tools, *, max_tokens=1200) -> ChatTurn:
        self.seen.append({"system": system, "messages": [dict(m) for m in messages], "tools": tools})
        if callable(self.script):
            turn = self.script(system, messages, tools)
        else:
            turn = self.script.pop(0) if self.script else ChatTurn(error="invalid_response")
        if turn.raw_assistant is None:
            turn.raw_assistant = {"role": "assistant", "content": turn.text}
        return turn


# ------------------------------------------------------------------------------------------- factory
PRESETS = {
    "openai": ("https://api.openai.com/v1", "PREVENTVITAL_OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "PREVENTVITAL_GEMINI_API_KEY"),
    "ollama": ("http://127.0.0.1:11434/v1", None),
}


def build(provider: str, model: str | None, *, timeout: float = 30.0, base_url: str | None = None,
          key_env: str | None = None) -> ChatProvider | None:
    """An adapter for a configured provider name, or None for 'none'. Unknown names are a configuration error."""
    if provider in ("", "none", None):
        return None
    if not model:
        raise ValueError("VITA_LLM_MODEL is required when VITA_LLM_PROVIDER is set")
    if provider == "anthropic":
        return AnthropicChat(model, key_env or "PREVENTVITAL_ANTHROPIC_API_KEY", timeout,
                             base_url=base_url or "https://api.anthropic.com")
    if provider in PRESETS:
        base, env = PRESETS[provider]
        extra = ({"reasoning_effort": "low"} if (provider == "openai" and model.startswith(("gpt-5", "o")))
                 or (provider == "gemini" and model.startswith("gemini")) else {})
        return OpenAICompatibleChat(provider, base_url or base, model, key_env or env, timeout,
                                    external=provider != "ollama", extra=extra)
    if provider == "openai_compatible":
        if not base_url:
            raise ValueError("VITA_LLM_API_BASE is required for openai_compatible")
        return OpenAICompatibleChat(provider, base_url, model, key_env, timeout)
    raise ValueError(f"unknown VITA_LLM_PROVIDER {provider!r}")
