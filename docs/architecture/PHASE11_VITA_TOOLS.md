# Phase 11: VITA backend tools and language-model integration

Phase 11 gives VITA a controlled set of server-side **tools** for the signed-in user's own records and for approved
medical evidence. It adds a **provider-independent model adapter** and a **research-only orchestration loop**. The
production behaviour is unchanged: deterministic tools, values shown by code exactly as recorded, extractive cited
evidence. No generated medical answer is active.

## Components

| File | Purpose |
|---|---|
| `preventvital/vita/tools.py` | Tool registry (14 tools), closed input schemas, validator, server-side `authorize`, `execute`, audit, `model_view` |
| `preventvital/vita/providers.py` | Chat adapters with tool calling: OpenAI-compatible (OpenAI, Gemini, Gemma via Gemini, Ollama), Anthropic SDK (optional `requirements-llm.txt`), scripted test double; normalised errors |
| `preventvital/vita/verify.py` | Sentence verification of model drafts: `[E#]` goes to the existing claim verifier, `[T#.#]` to the new tool-fact verifier |
| `preventvital/vita/orchestrator.py` | Emergency first → deterministic answer → `records_used` → optional research loop with allowlist, limits, verification and fallback |
| `preventvital/vita/api.py` | `/vita/messages` now calls the orchestrator; new `GET /vita/tools`; `/vita/status` reports the assistant mode |
| `frontend/src/components/vita/RecordsUsed.tsx` | "Records used for this answer" and the tools that ran (no values, no model reasoning); "What VITA can access" in the context panel |
| `tools/evaluate_vita_tools.py`, `tools/summarize_vita_tools.py` | Phase 11 evaluation on the frozen synthetic set `evaluation/vita_tools/llm_eval_v1.json` |

## Order of processing (every message)

1. **Safety precheck**: emergency first (112, Tele-MANAS 14416), then refusals (dose, stopping medicines, diagnosis, prompt injection, other users' data). This runs before any routing, tool selection, record access or generation.
2. **Deterministic answer** (`service.respond`, Phase 10): intent routing, personal permission, values shown by code, extractive cited evidence. This is the production answer and the fallback.
3. **`records_used`**: the record groups the answer read, each with a count and latest date. No values.
4. **Optional model loop**, only if `generation_policy` allows. That never happens in production. In research or testing configurations:
   * The allowlist is taken from the routed intent (`ALLOWLIST`). Personal tools are removed unless personal context is authorised and, for external providers, the user gave `third_party_ai_processing` consent.
   * The model gets the question and tool definitions. Personal data reaches it only through authorised tool results (`model_view`).
   * Limits: 4 tool calls, 3 tool rounds, a 60-second turn budget, and the provider HTTP timeout. Every call goes through `tools.execute`.
   * The draft is verified sentence by sentence. Unsupported sentences are dropped. Surviving sentences are shown as a separate **Research preview** block after the deterministic blocks, never in their place.
   * On any failure (missing key, outage, rate limit, exhausted quota, invalid response, refusal, truncation, crash), the deterministic answer stands alone. The reason is in `assistant.reason`.
5. Conversation memory (Phase 10) stores the response only with the `conversation_memory` consent.

## Configuration

| Setting (environment variable) | Default | Meaning |
|---|---|---|
| `VITA_LLM_MODE` (`PREVENTVITAL_VITA_LLM_MODE`) | `off` | `off`, `research` or `testing`. Production refuses any value other than `off` |
| `VITA_LLM_PROVIDER` (`PREVENTVITAL_VITA_LLM_PROVIDER`) | `none` | `openai`, `gemini`, `anthropic`, `ollama` or `openai_compatible` |
| `VITA_LLM_MODEL` (`PREVENTVITAL_VITA_LLM_MODEL`) | none | Exact provider model id |
| `VITA_LLM_API_BASE` (`PREVENTVITAL_VITA_LLM_API_BASE`) | provider preset | Base URL (required for `openai_compatible`) |
| `VITA_RESEARCH_SYNTHETIC_DATA_ONLY` (`PREVENTVITAL_VITA_RESEARCH_SYNTHETIC_DATA_ONLY=1`) | false | Operator attestation required for `research` mode [LEGAL] |
| `VITA_LLM_MAX_TOOL_CALLS`, `VITA_LLM_MAX_ROUNDS`, `VITA_LLM_TURN_BUDGET_SECONDS`, `VITA_LLM_TIMEOUT_SECONDS` | 4, 3, 60, 30 | Execution limits |
| Keys | — | `PREVENTVITAL_OPENAI_API_KEY`, `PREVENTVITAL_GEMINI_API_KEY`, `PREVENTVITAL_ANTHROPIC_API_KEY` (environment only) |

## Provider investigation (verified 2026-12-17 from this environment)

| Provider | Access from the build environment | Models confirmed available (exact ids) | Notes |
|---|---|---|---|
| OpenAI | Key injected by the network proxy; **account has no credits** (`insufficient_quota` / `credit_balance_exhausted`) | Listed by `GET /v1/models` (e.g. `gpt-5.5`, `gpt-5.4-mini`, `gpt-4.1`). Not callable | Blocked for evaluation; adapter verified with a stubbed transport and a live probe returning `quota_exhausted` |
| Google Gemini (OpenAI-compatible endpoint) | Key injected by the network proxy | `gemini-3.5-flash`, `gemini-3.5-flash-lite` (and others listed by the API) | Frequent HTTP 503 "high demand" and 429 during the runs; counted and reported |
| Open-weight via Google | Same endpoint | `gemma-4-31b-it` | Open-weight model served by Google; 503s reported |
| Anthropic | A key cannot be stored as a network secret for this host in this environment; it would need an environment variable set by the operator and a new session | Not evaluated | Adapter tested with a stub client (strict tools, `tool_choice: auto`, explicit base URL, refusal handling) |
| Local open-weight (Qwen 2.5 0.5B/1.5B) | Available offline | — | Remain **not approved** (Phase 9B results); not re-run in Phase 11 |

The evaluation criteria were grounding, structured output, tool-calling reliability, citation accuracy, privacy,
latency, cost and deployment. They are measured in `docs/evaluation/PHASE11_LLM_EVALUATION.md`. Prices were **not**
verified from this environment, so cost is reported as token counts only. No model is approved
(`governance/vita_generation.json` is unchanged).

## Post-fix changes after the frozen initial evaluation

Five changes followed the initial results. Each has its own test, and their results are reported separately in
`docs/evaluation/PHASE11_LLM_EVALUATION.md` §6:

1. The fact verifier accepts a timestamp only if it is copied exactly from a cited fact.
2. A cited fact's own unit (`mg/dL`) is no longer read as a dose.
3. Printed reference-range numbers are accepted only when the sentence quotes them as a range.
4. The router sends "what … have I recorded/set" questions about history, goals or lifestyle to `profile_gaps`, where
   those tools are allowed.
5. Added after the post-fix run: model reasoning is removed before verification. This covers `<thought>` blocks,
   which gemma-4-31b-it writes into its answers, and sentences about the user, the tools or the model's
   instructions (HAZ-034, REQ-040).

## Browser verification

`docs/design/screenshots/phase11/` holds screenshots from a real browser session on a synthetic account. It covers
desktop and mobile, light and dark. `browser_checks.json` records 30/30 checks passing:

* anonymous `/vita/tools` refused, while MediBot stays open without registration
* personal tools unauthorised before consent and authorised after it, with no values in the listing
* assistant `deterministic` by default
* records-used panel without values, and no research block or model reasoning
* own-history question answered from the profile
* no normal/abnormal judgement
* emergency first with 112 and 14416
* personal context off means no records used
* existing pages load
* no horizontal overflow on mobile
* no console or CSP errors

## Response additions

`records_used` (list), `tools_used` (call id, tool, status, reason, counts; no values) and `assistant` (mode,
reason; in research mode also provider, model, rounds, token counts and dropped-sentence reasons). A
`generated_answer` block appears only in research or testing configurations, with sentences, the facts and
evidence each one used, and a label. The model's internal reasoning is never stored or returned.

## Out of scope (unchanged)

Phases 12+ (UI migration), 18–25; no corpus expansion; no clinical model activation; no employer data sharing.

## Related documents

* `docs/architecture/VITA_TOOL_REGISTRY.md`
* `docs/security/VITA_TOOL_AUTHORIZATION.md`
* `docs/evaluation/PHASE11_LLM_EVALUATION.md`
* `docs/clinical/CLINICAL_SAFETY_CASE.md` (Phase 11 section)
* `docs/quality/REQUIREMENTS_TRACEABILITY.md` (REQ-032 to REQ-040)
* `docs/safety/HAZARD_REGISTER.md` (HAZ-029 to HAZ-034)
