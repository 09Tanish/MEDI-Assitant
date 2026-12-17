# Phase 9: Vital signs, lifestyle and personal health data (PR 9)

PR 9 adds a structured, consented, encrypted personal health record. It is the data foundation that a future,
clinically approved Vital Score, Health Risk configuration, preventive program, VITA personalisation or WHO South Asia
cardiovascular risk assessment could read from.

It records and shows data. It does **not**:

* classify values;
* score lifestyle;
* diagnose;
* estimate risk;
* recommend medicines.

No new clinical threshold is activated.

Related documents:

* `docs/clinical/VITAL_SIGNS_AND_LIFESTYLE_DATA.md`: what is recorded, how, and the limitations.
* `docs/clinical/CVD_INPUT_READINESS.md`: what a future cardiovascular risk assessment would need, and what is still
  missing.

## What was inspected first

The new package follows the conventions of PR 1 to PR 7:

* `OwnedMixin` and owner-scoped queries.
* `EncryptedJSON` with the key ring in `core/crypto.py`.
* Consent purposes with dependencies and withdrawal handlers in `consent/`.
* `on_account_erasure` in `privacy/erasure.py`.
* The `rotate-encryption` CLI.
* Audit events with allow-listed detail keys.
* Per-user rate limits.
* Static page shells with CSP-safe JavaScript components, as for `/programs` and `/vital-score`.

`UserProfile.health_data`, which holds the MediBot profile (age, sex, allergies, conditions, medications as free
text), is unchanged. The structured history added here is separate, and the existing chatbot does not read it.

## Package layout

| File | Responsibility |
|---|---|
| `preventvital/health/catalogue.py` | Measurement kinds and their components, units with exact conversion factors, entry limits (typing-error guards), methods, context fields, lifestyle questions, history and family-history fields, goal metrics |
| `preventvital/health/validation.py` | Pure validation. Decimal parsing, unit conversion and date-time rules (time zone required, not in the future) |
| `preventvital/health/calculations.py` | BMI (`bmi-1.0.0`) and the deterministic choice of which height to use |
| `preventvital/health/models.py` | Ten owner-scoped tables, all values encrypted |
| `preventvital/health/service.py` | Create, import, confirm, correct and delete. Also lifestyle, history, family history, goals, trends, completeness and erasure handlers |
| `preventvital/health/integration.py` | The only read path for scoring, risk, program and assistant components, plus the WHO input-readiness view |
| `preventvital/health/api.py` | Versioned REST endpoints under `/api/v1/health` |
| `migrations/versions/0010_health_intelligence.py` | Alembic revision 0010 (after 0009) |
| `templates/health_profile.html`, `static/js/health_profile.js`, `static/js/health_profile_page.js`, `static/css/health_profile.css` | `/health-profile` page and reusable components |

## Data model (revision 0010)

| Table | Clear columns (no values) | Encrypted |
|---|---|---|
| `health_observations` | `kind`, `source_kind`, `confirmation`, `status` (current / superseded), `measured_at`, `supersedes_id`, `created_by` | Canonical and entered values with units, method, context, note, device |
| `health_provenance_events` | `observation_id`, `action` (created / imported / confirmed / corrected / superseded), actor, `channel`, `at` | Details (reason, previous source) |
| `health_calculations`, `health_calculation_inputs` | `kind`, `formula_version`, `calculated_at`; input links | Value, unit, formula, inputs, limitations |
| `health_lifestyle_records` | `domain`, `recorded_for` | Answers |
| `health_history_entries` | `category` | Details or `none_reported` |
| `health_family_history` | `entry_type` | Relationship category, condition, age at onset; or the user's answer to the premature-disease question |
| `health_goals`, `health_goal_checkins` | `status` | Title, category, metric, target, notes; check-ins |

The clear columns are what ordering, filtering and provenance need: which kind of measurement exists and when it was
taken. They hold no value. The encrypted column tables are listed in `ENCRYPTED_COLUMNS`. Key rotation iterates over
that list, so a new table cannot be left out of rotation silently.

### Provenance

* **Source kind.** Every observation has one of three source kinds:
  * `self_reported`: entered by the user. It is confirmed on entry.
  * `device_imported`: arrives through the import endpoint as `pending_confirmation`. It is not used by trends, BMI,
    completeness or the integration interface until the user confirms it.
  * `clinician_recorded`: exists in the schema, but no endpoint can create it. A clinician-recorded value needs a
    verified clinician–patient relationship, which PreventVital does not have yet **[SPEC]**. A patient who sends
    `source_kind: clinician_recorded` is refused (tested).
* **Independent verification.** `independently_verified` is true only for `clinician_recorded`. Self-reported and
  device values are labelled "not independently verified" everywhere: API, page and integration interface.
* **Corrections never overwrite.**
  * A correction creates a new row with `supersedes_id`. The old row becomes `superseded` and stays visible to the
    user.
  * Provenance events record both sides, the reason and the previous source kind.
  * A corrected device reading becomes `self_reported`, because the user typed the new value.
* **Deletion.** Deleting a measurement deletes its whole correction chain, its provenance events and every
  calculation that used any version of it.

## Consent

Two new purposes were added. Both are drafts, both require `health_data_storage`, and neither is ever pre-ticked:

| Purpose | Covers | Withdrawal deletes |
|---|---|---|
| `health_tracking` | Vital signs, device imports, lifestyle, goals, BMI | Observations, provenance, calculations, lifestyle, goals and check-ins |
| `medical_history_storage` | Medical history, family history | History and family-history entries |

They are separate so that a user can keep measurements without medical history, or the reverse.

Withdrawing `health_data_storage` cascades to both purposes and also deletes all PR 9 data directly. Account erasure
deletes everything through `on_account_erasure`.

The notice text needs legal review against the DPDP Act 2023 and Rules **[LEGAL]**. Family history is information
about third parties: the form records relationship categories only and has no name field. Unknown fields are refused,
so a name cannot be added through the API either.

## API (`/api/v1/health`)

The module docstring in `preventvital/health/api.py` lists every route. In summary:

* **Public.** `GET /catalogue` returns the measurement kinds, units, methods, questions and consent notices. It
  contains no personal data.
* **Signed in.**
  * `GET /completeness` reports what has been recorded.
  * `GET /cvd-input-readiness` reports which WHO model inputs exist. It computes no risk.
* **Signed in with `health_tracking`.**
  * Vitals: list, create, import, get (with versions and events), confirm, corrections, delete.
  * Trends and calculations.
  * Lifestyle: create, read, update, delete.
  * Goals: create, read, update, delete, plus check-ins.
* **Signed in with `medical_history_storage`.** History and family history: create, read, update, delete.

Every route is rate limited per user (`RATE_LIMITS["health"]`) and acts only on the caller's rows.

When a record exists but belongs to someone else, the response is `404`, the same as for a record that does not
exist. An `authz.cross_user_denied` audit event is written (tested).

Request bodies reject unknown fields. Writes need the CSRF token.

### Emergency-first

Any free text the user types (notes, names, reasons, goal titles) goes through the existing MediBot emergency
pre-check, `knowledge.safety.precheck`, before the response is returned. If it detects an emergency, the response
starts with the emergency card (112, or Tele-MANAS 14416 for a crisis). The page shows that card above everything
else.

Numbers are **never** checked against thresholds, because none are approved. Every vital-sign response and the page
itself carry a reminder that entering numbers does not check for an emergency.

## Calculations

BMI is calculated as weight (kg) / height (m)².

* **Recalculation.** It is recalculated deterministically whenever a height or weight is created, confirmed,
  corrected or deleted.
* **Height used.** Each weight uses the latest height measured on or before it. If there is none, it uses the
  earliest height measured after it.
* **What is stored.** The formula version, both inputs with their dates and source kinds, the days between the two
  inputs, whether either input was a self-estimate, the calculation time and a list of limitations. `interpretation`
  is always `null`, and no category is applied.

## Trends and missing data

`GET /health/trends?kind=&days=` returns the confirmed points (oldest first) and, per component:

* count;
* first and latest value;
* minimum, maximum and mean;
* the arithmetic difference between the latest and the first value.

The difference always carries the note "not an assessment of whether anything improved or worsened". The response
never uses words such as improvement, deterioration, better, worse, normal or high (tested).

When there are no points, the response says the data is unknown and is never treated as normal.

Completeness distinguishes these states:

* `not_recorded`;
* `recorded`;
* `none_reported` (the user's explicit "nothing to report");
* `not_answered`;
* pending confirmations.

## Clinical integration interface

> **Superseded in Phase 10.** The interface below trusted a caller-supplied `mode="approved"`. It was replaced by
> `engine_inputs(session, cfg, user_id, ClinicalRequest(...), requested_ids)`, which verifies the configuration on
> the server, and a separate consent-gated `own_records` path for VITA. See
> `docs/security/VITA_CONTEXT_AUTHORIZATION.md`. The text below records the PR 9 design.

`integration.engine_inputs(session, user_id, ConsumerContext(consumer, mode, configuration_id), requested_ids,
production=…, as_of=…)` is the only way a scoring, risk, program or assistant component can read this data.

* **Consumers.** `vital_score`, `health_risk`, `preventive_programs`, `vita` and `who_cvd_south_asia`.
* **Approval gate.**
  * `mode="approved"` with a configuration id is accepted.
  * `mode="demonstration"` is accepted only outside production.
  * Anything else is refused, returns no data and is audited.
* **Consent.**
  * Vital-sign and lifestyle inputs need `health_tracking`.
  * History inputs need `medical_history_storage`.
  * `vita` additionally needs `personalized_ai`.
  * An input without consent is returned as `no_consent`.
* **Missing data.** An input that cannot be returned has one of these statuses: `missing`, `no_consent`,
  `pending_confirmation_only`, `declined` or `unsure`. A user's explicit "none" for a history category is returned
  as `reported_absent`, labelled self-reported. No input is ever defaulted to a normal or population value.
* **Provenance.** Every value carries its source kind, method, context, timestamp and whether it was independently
  verified.
* **Point in time.** Values after `as_of` are ignored.

**Nothing calls this interface yet.** The Vital Score, Health Risk and program configurations shipped in PR 5 to PR 7
are defined on laboratory tests only. Using vital signs in them needs two things:

* a configuration-schema extension, for example a parameter source of `health_input` with these input ids;
* clinical approval of each configuration that uses them **[CLINICAL]**.

A test asserts that the score, risk, programs, interpretation and knowledge packages do not import the health
package. VITA personalisation has not been started, as instructed.

## Frontend

`/health-profile` is a static shell. `health_profile.js` exports reusable components for the future unified dashboard:

* `privacy`
* `completeness`
* `bloodPressure`
* `measurement`
* `measurements`
* `trend` (an SVG chart with an arithmetic summary)
* `calculations`
* `lifestyle` (generated from the catalogue; used for sleep, activity and the full questionnaire)
* `medicalHistory`
* `familyHistory`
* `goals`
* `readiness`
* `emergencyCard`

How the page behaves:

* Forms are drawn once and survive refreshes. Only their lists reload.
* Text is set through `textContent` only, with no inline script or style, so it works under the existing CSP.
* Colours are neutral. No value is shown green or red.
* Consent boxes start unticked.
* Sections stay hidden until the consent that covers them is given.

## Verification

| Check | Result |
|---|---|
| `tests/health/` | 67 tests: validation, unit handling, BMI, provenance, corrections, imports, trends, missing data, consent, authentication, ownership and cross-user access, encryption at rest, withdrawal, account erasure, key rotation, logs, the integration interface and WHO readiness |
| Migration drift test | Revision 0010 matches the models, on SQLite and PostgreSQL |
| Full suite and CI | See the pull request |
| Browser demonstration | Playwright, desktop and mobile viewports: 39 of 39 checks passed. Covered sign-in, consent not pre-ticked, BP/HR/height/weight entry with lb→kg conversion, BMI without a category, trend chart, correction, sleep, activity and smokeless tobacco, goal progress, medical and family history, the emergency card from a note, completeness, readiness, and consent withdrawal deleting history. No console or CSP errors |

## Known limitations

* **Entry limits** are wide typing-error guards chosen by the developer, not clinically reviewed **[CLINICAL]**. Rare
  real values outside them cannot be entered.
* **No clinician-recorded path** exists, and no device integration either: imports are a JSON export format, not a
  vendor API.
* **Trends describe all confirmed readings.** They do not separate readings by position, time of day or method. The
  method is shown per point.
* **Lifestyle answers are free self-reports.** "Drink" and "serving" are as the user counts them. No standard-unit
  conversion is made.
* **Medication entries** are names and reasons only. Doses are deliberately not collected.
* **Validation and notices are English only.**
* **Device readings** are confirmed one by one. There is no bulk confirmation.
* **Not reviewed.** The consent wording and data-retention behaviour need legal review **[LEGAL]**. The security
  measures have not been independently tested. This PR does not claim DPDP compliance or production-grade security.
