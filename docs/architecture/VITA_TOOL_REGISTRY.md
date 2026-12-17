# VITA tool registry (Phase 11)

Source: `preventvital/vita/tools.py` (schema version `vita-tools-1.0.0`). Tests: `tests/vita/test_tools.py`.

VITA reads data only through these 14 tools. Each one is **read-only** and **reuses an existing service**. No
tool calculates anything clinical. A Vital Score, a risk insight or program matching appears only when the
existing service returns it, and that happens only with an approved configuration (or a demonstration
configuration outside production) whose release gate passes.

## Common rules

* **Inputs are closed JSON schemas** (`additionalProperties: false`). Strings are enumerations or have length limits; integers have bounds and booleans are rejected. No schema has a user, patient or record identifier. The user always comes from the authenticated session (`ToolContext.user_id`).
* **Outputs are typed `ToolResult`s.** `status` is one of: `ok`, `no_data`, `refused`, `invalid_arguments`, `unknown_tool`, `not_allowed`, `unavailable`, `timeout`, `limit_exceeded`, `error`. A result can also carry `reason`, `items` (facts), `missing`, `notices`, `evidence` (passages), `personal` and `duration_ms`.
* **A fact** keeps the value as a string exactly as stored, plus the comparator, unit, date (and its kind), source, `confirmation_status`, `verification_status` and `limitations`. Lab facts add the laboratory's printed reference range and flag, verbatim. Owner-facing results carry a `record_ref`.
* **Missing data** is listed under `missing` with its state: `not_recorded`, `missing`, `no_consent`, `declined`, `unsure`, `pending_confirmation_only` or `not_enrolled`. Nothing is defaulted.
* **User-entered free text** (history notes, goal titles, program goals) is untrusted. `safe_text` removes markup and control characters and truncates it at 240 characters.
* **Model view** (`model_view`) is the minimum-necessary projection a model may see. It contains facts with ids `T<call>.<n>` and evidence with ids `E<n>`. It never includes `record_ref`, chunk ids, document keys or page numbers.

## Tools

| Tool | Personal | Consents (besides `personalized_ai`) | Capability gate | Reuses | Arguments |
|---|---|---|---|---|---|
| `get_lab_reports` | yes | health_data_storage, lab_report_processing | vita_personalization | `health.integration.own_lab_results` | `max_reports` 1–3 |
| `get_lab_history` | yes | health_data_storage, lab_report_processing | vita_personalization | `own_lab_results(test_id)` | `test_id` (lab catalogue enum), `limit` 1–20 |
| `get_vital_signs` | yes | health_data_storage, health_tracking | vita_personalization | `own_series` | `kind` (enum, optional), `limit` 1–20 |
| `get_measurement_trend` | yes | per data group (checked by the service) | vita_personalization | `own_series` / `own_lab_results` | `measurement` (vital kind or lab test enum), `limit` |
| `get_health_profile` | yes | health_data_storage, health_tracking | vita_personalization | `own_records` (vital.*, derived.bmi), profile age/sex | none |
| `get_lifestyle` | yes | health_data_storage, health_tracking | vita_personalization | `own_records` (lifestyle.*) | none |
| `get_medical_history` | yes | health_data_storage, medical_history_storage | vita_personalization | `own_records` (history.*, family.*) | none |
| `get_health_goals` | yes | health_data_storage, health_tracking | vita_personalization | `health.service.list_goals` / `goal_json` | none |
| `get_vital_score` | yes | health_data_storage, lab_report_processing | vital_score | `score.service.current_score` | none |
| `get_risk_insights` | yes | health_data_storage, lab_report_processing | health_risk_rules | `risk.service.evaluate` (critical notices first) | none |
| `get_program_participation` | yes | health_data_storage | vita_personalization | `programs.service.list_enrollments`, `readiness` | none |
| `search_medical_evidence` | no | none | knowledge_rag_answers | `knowledge.answer.ask` (no generator; approved collection only) | `query` 3–200 characters |
| `get_assessment_availability` | no | none | vita_personalization | `score`/`risk`/`programs` `readiness`, `WHO_STATUS`, release gates | `assessment` enum |
| `get_missing_information` | yes | health_data_storage | vita_personalization | `health.service.completeness`, `who_cvd_readiness` | none |

Notes:
* `get_measurement_trend` computes only the arithmetic difference between the first and latest values, using the Phase 10 rule. It runs only when there are at least two values, the units match and neither value has a comparator. It is labelled "not an assessment".
* `get_medical_history` labels every item "reported by you" with `verification_status: user_reported_not_a_confirmed_diagnosis`.
* `search_medical_evidence` returns `no_data` when the only sources available are unreviewed. The safety precheck inside `ask` still applies (an emergency or refusal returns no passages).
* `get_vital_score` and `get_risk_insights` return `unavailable` when no approved configuration is active. In this release no configuration is approved, so outside demonstration mode they are always `unavailable`.

## Execution (`tools.execute`)

1. Unknown tool → `unknown_tool`. Tool not in this turn's allowlist → `not_allowed`.
2. Call counter above the turn limit → `limit_exceeded`. Turn time budget exhausted → `timeout`.
3. Arguments validated → `invalid_arguments` on any violation.
4. `authorize` (see `docs/security/VITA_TOOL_AUTHORIZATION.md`) → `refused` with the reason.
5. Handler. An exception becomes `error` / `tool_failed`; its message is not logged.
6. Audit `vita.tool.call`: outcome, tool name, origin (`deterministic` or `model`), status, reason, and the item count. **Never values.** If the audit write fails, the result is discarded (`error` / `audit_failed`).

`catalogue_json` (API `GET /api/v1/vita/tools`) lists the tools and whether each one is authorised for the caller right now. It reads no health data.
