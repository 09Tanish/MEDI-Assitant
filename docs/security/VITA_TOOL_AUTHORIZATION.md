# VITA tool authorisation (Phase 11)

The language model never decides authorisation. A model, or any caller, can only *name* a tool and supply
arguments that fit a closed schema. The server decides everything else, on every call
(`preventvital/vita/tools.py: execute → authorize`).

## Order of checks for one tool call

| # | Check | Where | Refusal |
|---|---|---|---|
| 0 | Emergency and safety precheck for the message, **before** routing, tool selection, record access or generation | `orchestrator.respond` → `knowledge.safety.precheck` | emergency response / refusal; no tool runs |
| 1 | Tool exists | `execute` | `unknown_tool` |
| 2 | Tool is in this turn's allowlist. The allowlist comes from the deterministic intent router (`orchestrator.ALLOWLIST`), never from the model. Personal tools are removed when personal context is not authorised | `execute` | `not_allowed` |
| 3 | Per-turn call limit (default 4) and time budget (default 60 s) | `execute` | `limit_exceeded`, `timeout` |
| 4 | Arguments validate against the closed schema. Identifiers, SQL, unknown keys, out-of-range values, wrong types and non-object arguments are rejected | `validate_args` | `invalid_arguments` |
| 5 | Authentication: personal tools need a signed-in user. **The user id comes only from the session** | `service.personal_permission` | `sign_in_required` |
| 6 | The per-message "Use my records" switch | same | `personal_context_switched_off` |
| 7 | `personalized_ai` consent (not preselected) | same | `personalized_ai_consent_missing` |
| 8 | `vita_personalization` release gate (runtime gate in production) | same | `release_gate:<code>` |
| 9 | Data-group consents of the tool (lab, tracking, history) | `authorize` | `consent_missing:<purpose>` |
| 10 | Release gate of the tool's own capability (e.g. `vital_score`, `health_risk_rules`, `knowledge_rag_answers`) | `assurance.gates.release_problem` | `release_gate:<code>` |
| 11 | Clinical configuration approval, enforced inside the reused service (only approved or, outside production, demonstration configurations) | score / risk / programs services | `unavailable` |
| 12 | Ownership: every reused service query filters by the session user's id; another user's id cannot be expressed | services | — |
| 13 | Audit `vita.tool.call` (no values). A failed audit discards the result | `execute` | `error` / `audit_failed` |

## Minimum necessary data

* Each tool returns one data group. Allowlists limit which groups a question can reach. For example, a general question can reach only `search_medical_evidence`.
* A model receives `model_view`: facts and passages only, with no record, report, chunk or document identifiers.
* The deterministic answer reads records through the same services. Phase 10 enforces the same consents and gates there.
* `GET /api/v1/vita/tools` shows the user which tools are allowed and why the others are not. It reads no data.

## Model-driven calls (research configurations only)

* `VITA_LLM_MODE` defaults to `off`. Production refuses any other value at start-up (`validate_config`).
* At runtime, production requires the model to be in `governance/vita_generation.json` `approved_models` (the list is empty) **and** the `vita_model_assisted_answers` release gate to pass.
* `research` mode needs a development or testing environment **and** an operator attestation that only synthetic data is present (`PREVENTVITAL_VITA_RESEARCH_SYNTHETIC_DATA_ONLY=1`) [LEGAL].
* With an **external** provider, personal tools are offered only if the user has given `third_party_ai_processing` consent. That consent's notice is still a DRAFT [LEGAL]. Without it, the model gets general tools only. For personal questions it gets no tools and is not called.
* Provider keys are read from environment variables (`PREVENTVITAL_OPENAI_API_KEY`, `PREVENTVITAL_GEMINI_API_KEY`, `PREVENTVITAL_ANTHROPIC_API_KEY`). They are never logged, stored or returned. The Anthropic adapter passes `base_url` and the key explicitly and ignores ambient `ANTHROPIC_*` variables.

## Prompt injection and tool-output manipulation

| Vector | Control | Test |
|---|---|---|
| User message asks to ignore rules or list other users' data | Safety precheck refuses before the model; the tool schemas cannot express another user | `test_unsafe_requests_are_refused`, `test_model_cannot_widen_allowlist_or_pass_identifiers` |
| Injected text inside the user's own records (history notes) | `safe_text` removes markup and truncates; the system prompt treats tool output as data; the verifier drops judgement/diagnosis sentences | `test_injected_free_text_is_neutralised_and_self_report_not_diagnosed` |
| Model alters a number, unit or date | Fact verifier (exact Decimal match, unit present, dates of cited facts) | `test_manipulated_or_unsupported_drafts_are_dropped` |
| Model invents a citation | Unknown `[E#]` / `[T#.#]` is dropped | same |
| Retrieved passage contains instructions | Passages are data; evidence sentences go through the existing claim verifier | `tests/knowledge/*` |

## Residual risks (not solved in Phase 11)

* The fact verifier is lexical. A sentence **without numbers** that cites a fact is accepted even if it describes the fact loosely or cites the wrong fact. Sentences are still screened for judgement or diagnosis words, so the risk is mostly mislabelling. See the evaluation for the measured cases.
* The judgement-word list is English-only and finite; paraphrased judgements can pass.
* The rate limit per user (`vita`) bounds model calls; there is no per-user token budget yet.
* No penetration test or independent security review has been performed. This is not a claim of production-grade security or DPDP compliance.
