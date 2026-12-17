# Phase 10: personalised VITA AI

VITA is the signed-in assistant in PreventVital. It answers general health-education questions from the approved
knowledge corpus. With the user's consent, it shows and explains **the user's own recorded data**. It does not
diagnose, prescribe or classify results, and it does not estimate personal risk. The original anonymous MediBot
chatbot (`/` and `/api/chat`) is unchanged and still needs no account.

> **Status.** Working software, tested on synthetic data only. **Not clinically validated.** Personal answers are a
> `runtime_release_gate` capability (`vita_personalization`): production refuses them until every required release
> gate is signed off (`governance/capabilities.json`, `preventvital/assurance/gates.py`).

## Components

| Module | Responsibility |
|---|---|
| `preventvital/vita/router.py` | Deterministic routing of a question to a mode (regular expressions plus lab catalogue aliases). No model is involved. |
| `preventvital/vita/service.py` | `respond()`: safety precheck, mode handling, evidence, citations, the response contract |
| `preventvital/vita/context.py` | The context panel: latest vitals, lab-report dates, history and lifestyle entries, and missing items, all read only with consent |
| `preventvital/vita/generation.py` | Generation policy. Extractive (no model) by default. `governance/vita_generation.json` lists approved models, and the list is empty. |
| `preventvital/vita/conversations.py` | Consent-gated, encrypted conversation memory with retention, deletion and erasure |
| `preventvital/vita/api.py` | `/api/v1/vita/*` endpoints: authenticated, CSRF-protected and rate-limited |
| `preventvital/health/integration.py` | The **only** way VITA reads health data: `own_records`, `own_series` and `own_lab_results` (see `docs/security/VITA_CONTEXT_AUTHORIZATION.md`) |
| `frontend/` | The React interface (see `FRONTEND_ARCHITECTURE.md`) |

Existing services are reused, not duplicated:

* Knowledge RAG: `knowledge.answer.ask`.
* Safety: `knowledge.safety.precheck`, which reuses the MediBot emergency detector.
* Health records: `health.service`.
* Lab results: `labs.service.confirmed_history` through `integration.own_lab_results`.
* Vital Score, risk and programs: their `readiness()` functions.
* Release gates: `assurance.gates.release_problem`.
* Consent: `consent.service`.

## Order of processing (every message)

1. **Emergency detection first.** `precheck` runs before routing, retrieval or any record access. On an emergency,
   VITA returns the emergency response (112; Tele-MANAS 14416) and does nothing else. This holds even when the
   emergency is inside a personal question (`test_emergency_wins_even_inside_a_personal_question`).
2. **Refusals.** Requests for dosage, stopping medication, prescribing, diagnosis, personal probability or prompt
   injection are refused. Two refusal reasons (`personal_interpretation`, `reassurance`) are passed to a personal
   mode instead. That mode then shows the user's values without any judgement (`JUDGEMENT_NOTICE`).
3. **Routing** to one of the modes below.
4. **Permission** for personal modes. The user must be signed in, have switched "Use my records" on, and have
   granted the `personalized_ai` consent. In production the release gates must also have passed. Otherwise VITA
   says why and answers the general part only.
5. **Evidence.** Each statement is either a value copied from the user's own record (with date, source and
   verification status) or a sentence from an approved source with a citation. No other statements are produced.

## Modes

| Mode | Example | What VITA does |
|---|---|---|
| `general_education` | "What is LDL cholesterol?" | Cited, extractive answer from approved sources. No personal data. |
| `preventive_education` | "How can I lower my risk of type 2 diabetes?" | The same, routed to prevention topics |
| `personal_explanation` | "Explain my latest lab report" / "Is my LDL high?" | Shows the user's values **exactly as recorded**, with the report's printed reference range and printed flag, plus general education about each test (by catalogue name only). It never says high, low, normal or abnormal. |
| `health_history` | "How has my blood pressure changed?" | Dated readings and arithmetic only (first to latest change, same unit only, Decimal arithmetic), with a note that single readings vary |
| `profile_gaps` | "What information is missing from my profile?" | Lists unrecorded items. Missing is reported as "not recorded", never as normal or abnormal. |
| `unavailable_assessment` | "What is my Vital Score?" | Explains why an assessment is unavailable (no approved configuration, or the release gate). Nothing is computed. |
| emergency | Any emergency wording | Step 1 |

## Generation

Extractive by default. The Qwen 0.5B and 1.5B models evaluated in Phase 8B are listed under
`evaluated_not_approved` in `governance/vita_generation.json` and cannot be activated: `choose()` returns
`generation_model_not_approved`. Provider-independent interface: any future provider must be added to
`approved_models` through change control. Even then, every generated sentence passes the existing claim
verification, and unsupported sentences are dropped (`test_unsupported_generated_claims_are_dropped`). A `mock`
provider exists only when `ENV_NAME == "testing"`.

## Conversation memory

Stored only with **both** the `conversation_memory` and `health_data_storage` consents, neither of which is
preselected.

* Title and messages are encrypted (`EncryptedText` / `EncryptedJSON`).
* Retention is `VITA_CONVERSATION_RETENTION_DAYS = 90`. Expired conversations are purged when their owner lists
  them, and for every user by `flask --app app preventvital purge-vita-conversations`. Schedule that command daily:
  it is what enforces retention for users who never sign in again.
* Users can rename, delete one, or delete all.
* Withdrawing consent deletes all conversations (consent withdrawal hook). Account erasure deletes them too.
* Conversations are owner-scoped (`OwnedMixin`): another user's conversation is a 404.
* Conversations never enter the shared knowledge index.
* Audit events record mode, status and outcome only, never message text.

## Data model

Migration `0012_vita`:

* `vita_conversations`: id, user_id, title (encrypted), created_at, updated_at, expires_at.
* `vita_messages`: id, conversation_id (FK, cascade), user_id, role, content (encrypted), created_at.

## API

All under `/api/v1/vita`, signed-in users only, rate limit `vita` (240 per hour).

| Method | Path | Purpose |
|---|---|---|
| GET | `/status` | Consents, permission state, generation status, suggested questions, emergency numbers |
| GET | `/context` | Context panel (consent-gated) |
| POST | `/messages` | `{message, conversation_id?, use_personal_context}`. Returns the response, plus `stored` and `storage_note` |
| GET, POST, DELETE | `/conversations` | List, create, delete all |
| GET, PATCH, DELETE | `/conversations/<id>` | Read, rename, delete one |

## Related documents

* `docs/security/VITA_CONTEXT_AUTHORIZATION.md`: the authorisation fix and context rules.
* `docs/design/VITA_CHAT_EXPERIENCE.md`: the user interface.
* `docs/evaluation/VITA_PERSONALIZATION_EVALUATION.md`: what was measured.
* `docs/clinical/LAB_PHOTO_INVESTIGATION.md` and `docs/security/DEPENDENCY_ADVISORIES.md`: backlog items.
