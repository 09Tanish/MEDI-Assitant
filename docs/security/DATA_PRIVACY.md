# Data privacy: what is collected, why, and how it can be withdrawn or deleted

**Status:** designed with India's Digital Personal Data Protection Act 2023 (DPDP) in mind, but **not legally reviewed**. Items marked **[LEGAL]** need a qualified lawyer's decision before production. This document does not claim DPDP compliance.

Review of export and withdrawal, breach plan and the one-year question: [Phase 16](../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md).

## 1. Two modes of use

| | Anonymous chat (existing MediBot) | Account (new, opt-in) |
|---|---|---|
| Account needed | No | Yes (email + password) |
| Health profile | Since audit package 6 in the database, kept for six hours after the last use, encrypted with a key that only the session cookie of the browser holds; not in backups **[LEGAL]** | Stored **only with `health_data_storage` consent**, encrypted |
| Chats | The same six hours, unless "Save chats on this device" is switched on (365 days, encrypted with the data keys) | Same as anonymous for now (chats are not yet linked to accounts) |
| Emergency detection and safety refusals | Always on | Always on (same chatbot) |

Until audit package 6 (2026-12-24) unsaved chats and the anonymous profile were in the memory of the server only and were lost at every restart. They are now stored for
up to six hours, readable only with the cookie of the browser. A deletion removes them at once, and `privacy/ledger.py` keeps deleted saved chats deleted after a backup is restored. Whether
this needs another notice is a legal question **[LEGAL]**.

## 2. Personal data inventory (account mode)

| Data | Purpose | Lawful basis (proposed) | Stored | Encrypted | Deleted when |
|---|---|---|---|---|---|
| Email | Login, account messages | Necessary for the account the user asked for **[LEGAL]** | `users.email` | No (needed for lookup) | Account deletion |
| Password hash | Authentication | Same | `users.password_hash` | Hashed (Argon2id) | Account deletion |
| Display name, language | Personalising the interface | Same | `user_profiles` | Name: yes | Profile or account deletion |
| Age with the day it was given (no date of birth), sex, allergies, conditions, medications | Health profile the user chooses to store | **Consent:** `health_data_storage` | `user_profiles.health_data` | Yes | Consent withdrawal, profile deletion, account deletion |
| Lab report files (as uploaded) | Extraction and comparison during review | **Consent:** `health_data_storage` + `lab_report_processing` | `PREVENTVITAL_LAB_STORAGE_DIR` (not in DB) | Yes (Fernet) | Report deletion, withdrawal of either consent, account deletion |
| Extracted report details (lab, patient name/age/sex on the report, sample date) and results (raw, corrections, confirmed) | Review and the user's confirmed history | Same | `lab_reports`, `lab_observations`, `lab_revisions` | Yes | Same |
| Lab processing metadata (status, counts, warning codes, sizes, timestamps) | Operating the workflow | Same | `lab_reports`, `lab_extraction_jobs` | No (no content) | Same; a content-free tombstone of a user-deleted report remains until account deletion **[LEGAL]** retention |
| Session records (hashed token, user agent, timestamps) | Security | Legitimate security need **[LEGAL]** | `auth_sessions` | Token hashed | Account deletion |
| Rate-limit counters (keyed hash of account, address or network; counts; times) | Security | Legitimate security need **[LEGAL]** | `rate_limits` | Keyed hash | Expire by themselves, at most 60 days |
| Second factor of staff (app key, setup and recovery codes) | Security | Same | `staff_second_factors`, `staff_recovery_codes` | App key encrypted, codes hashed | Account deletion |
| Address of a person who registers and has no account yet | Sending the link | Necessary for the account the user asked for **[LEGAL]** | Not stored; inside the signed link only | — | — |
| Consent records | Proof of consent and withdrawal | Legal obligation / evidence **[LEGAL]** | `consent_records` | No (no health data) | **Kept** after deletion (pseudonymous). Retention period **[LEGAL]** |
| Audit events | Security and accountability | Legitimate security need **[LEGAL]** | `audit_events` | No (no health data, no email; IP as HMAC) | **Kept** (pseudonymous). Retention period **[LEGAL]** |

## 3. Consent model

* **Separate, specific purposes** (`GET /api/v1/consents/purposes`): health data storage; lab report processing; personalised AI; conversation memory; third-party AI processing; employer wellness sharing.
* **Not pre-selected:** a new account has no consent. The API accepts only an explicit `"granted": true`, so the future UI must use unchecked controls.
* **Informed:** each grant records the notice version the user saw. A new notice version requires fresh consent.
* **Granular dependencies:** lab processing, personalised AI and memory each require health data storage.
* **Withdrawal is as easy as granting:** one call. Withdrawing also withdraws dependent purposes and deletes the data they covered.
* **Employer sharing** is defined but **cannot be enabled** in this release. When it is built, it must expose only aggregated, de-identified data above a minimum group size **[LEGAL]/[SPEC]**, with consent separate from all other purposes.
* **Third-party AI processing:** no external AI provider is called in this phase. Later phases must check this consent before sending anything off-platform, including any cross-border transfer **[LEGAL]**.
* **Lab report processing** is now live. Its notice was rewritten and re-versioned to `0.2-draft`, so grants of the earlier "not available yet" text do not count. Reports are processed only on PreventVital's own server; nothing is sent to external AI services. The app never classifies results as normal or abnormal.
* Notice texts are drafts (`0.1-draft`, lab `0.2-draft`) and must be rewritten and approved **[LEGAL]**, including in the languages users actually use.

## 4. User rights (implemented in the API)

| Right | How |
|---|---|
| Access | `GET /api/v1/me/profile`, `GET /api/v1/me/consents`, `GET /api/v1/me/audit-events` |
| Correction | `PUT /api/v1/me/profile`; lab results via `PATCH /api/v1/labs/reports/<id>/observations/<obs_id>` (originals kept, history recorded) |
| Withdraw consent | `POST /api/v1/me/consents/<purpose>/withdraw` |
| Erase a lab report | `DELETE /api/v1/labs/reports/<id>` (works even after consent has lapsed) |
| Erase the health profile | `DELETE /api/v1/me/profile`, or withdraw `health_data_storage` |
| Erase the account | `POST /api/v1/me/deletion-requests` (password + typed confirmation) |
| Grievance redressal / nominee | **Not implemented.** Needs a process and contact point **[LEGAL]** |
| Data export (portability) | `POST /api/v1/me/export` with password (since 2026-12-25): all own records as JSON; computed results named without their text; no page yet. Whether it meets the law is undecided [LEGAL] |

## 5. What account deletion keeps

A pseudonymous tombstone (`users.id`, status, timestamps), consent records, audit events and the deletion request itself. None of these contain email, password, profile or health data. They are kept as evidence that consent was given or withdrawn and that deletion was carried out. **Whether this is permitted, and for how long, is a [LEGAL] decision.**

## 6. Children

The profile accepts ages 0–120, because the anonymous chatbot did. DPDP requires verifiable parental consent to process children's data. **Account registration must not be offered to minors until an age-gating and guardian-consent process is designed. [LEGAL]/[SPEC]**

## 7. Development and test data

All automated tests use synthetic data (`@example.test` addresses, fake conditions). Real patient data must never be used in development or tests, or committed to the repository.

## 8. Knowledge Q&A (PR 3)

* Questions to `/api/v1/knowledge/ask` are processed in memory. They are not stored, audited or logged, and are never combined with profiles, lab results or conversation history.
* Retrieval and the default answer mode run on the server. The optional `hosted` LLM provider is the only path to an external AI service. It is used only for signed-in users with `third_party_ai_processing` consent; everyone else gets local (extractive or Ollama) answers.
* Personalised explanations were implemented in Phase 10 as VITA (section "VITA AI (Phase 10)" below). Questions to `/api/v1/knowledge/ask` are still never combined with personal data.
* Knowledge documents are reference material and must not contain personal data.

## 9. Lab interpretations (PR 4)

* **What is stored.** One encrypted record per calculation in `lab_interpretations`: the confirmed value and unit, the
  printed range and flag, the result state, limitations, the ids and checksums of the rules used, and the ids of the
  cited education chunks. Age and sex are copied into the record only when an approved rule needed them. Pregnancy
  status is not collected.
* **Legal basis.** The same consents as lab reports: `health_data_storage` and `lab_report_processing`. No new
  consent purpose was added.
* **Deletion.** Records are removed with their report (database cascade), on withdrawal of either consent, and on
  account erasure. Tests cover all three.
* **No external processing.** Interpretation is deterministic code. The education lookup sends only the catalogue
  test name to the local knowledge index, never a personal value, and never uses a hosted language model.
* **Audit and logs.** Audit events hold ids and counts only. Result values and states are not logged.
* **Clinical rule records** are not personal data, apart from the approving clinician's user id and the name they
  enter, which are kept as an accountability record. **[LEGAL]** Retention of that record must be decided.

## 10. Vital Score (PR 5)

* **What is stored.** One encrypted snapshot per distinct calculation in `vital_score_snapshots`: the candidate lab
  inputs, the configuration snapshot, the profile age and sex used for the population check, and the result (domain
  and parameter breakdown, coverage, explanation). `vital_score_inputs` links each snapshot to the observations and
  reports it read. Clear columns hold no health values.
* **Legal basis.** The same consents as lab reports (`health_data_storage`, `lab_report_processing`). No new purpose
  was added. **[LEGAL]** Confirm the existing notice covers deriving a summary score.
* **Deletion.** Deleting a lab report deletes every snapshot that read it. Withdrawal of either lab consent and
  account erasure delete all snapshots. Tests cover all three.
* **No external processing, no language model.** Scoring is deterministic local code.
* **Audit and logs.** `vital_score.view` records only the result status and snapshot id; scores are not logged.
* **Demonstration scores** are synthetic, labelled "DEMONSTRATION ONLY — Synthetic score, not medically validated.",
  impossible in production, and hidden from history if a database is moved into production.
* **Scoring configuration records** are not personal data apart from the approving clinician's user id and the name
  they enter. **[LEGAL]** Retention must be decided.

## 11. Health risk insights (PR 6)

* **What is stored.** One encrypted evaluation per distinct result set in `risk_evaluations`. It holds:
  * the rule snapshots;
  * the confirmed lab inputs with their PR 4 interpretation;
  * profile age and sex, **only when a rule's population needs them**;
  * every per-rule result and any critical notices.

  `risk_evaluation_inputs` links each evaluation to the observations and reports it read. Clear columns hold no
  health values.
* **Legal basis.** The same consents as lab reports (`health_data_storage`, `lab_report_processing`). No new purpose
  was added. **[LEGAL]** Confirm the existing notice covers evaluating results against risk rules.
* **Deletion.** Deleting a lab report deletes every evaluation that read it. Withdrawal of either lab consent and
  account erasure delete all evaluations. Encryption key rotation re-encrypts them. Tests cover all four.
* **No external processing, no language model.** Evaluation is deterministic local code. Nothing from it is sent to
  an external AI service, and the knowledge Q&A does not receive it.
* **Audit and logs.** `risk.view` records only the status and evaluation id. Values and flags are not logged (tested).
* **Demonstration results** are synthetic, labelled "DEMONSTRATION ONLY — Synthetic risk rules, not medically
  validated.", impossible in production, and hidden if a database is moved into production.
* **Risk rule records** are not personal data apart from the approving clinician's user id and the name they enter.
  **[LEGAL]** Retention must be decided.
* **Not reviewed.** This has not had a DPDP legal review. Do not describe it as DPDP-compliant.

## 12. Preventive programs (PR 7)

* **What is stored, all encrypted.**
  * Eligibility runs (`program_evaluations`) hold the same kinds of inputs as risk evaluations, plus the risk and
    Vital Score evidence that was used.
  * Enrollments hold the program snapshot, the user's own goals and, when the basis is `eligible`, a snapshot of the
    eligibility explanation.
  * Activity records hold the activity, an optional note and the goal status.

  Clear columns hold no health values. The program a user joined is stored only as a keyed HMAC (`program_key`).
  Interest topics a user selects are used for that request only and are **not stored**.
* **Legal basis.**
  * Recommendations use the existing lab consents (`health_data_storage` and `lab_report_processing`).
  * Enrollment and progress need `health_data_storage`.
  * Browsing the catalogue needs no account and uses no personal data.

  No new purpose was added. **[LEGAL]** Confirm the notice covers program matching and participation tracking.
* **Voluntary.** No one is enrolled automatically, and the join confirmation is never preselected. Users can pause,
  resume, leave or delete their participation at any time.
* **Deletion and invalidation.**
  * Deleting a lab report deletes the eligibility runs that read it, directly or through a risk evaluation or Vital
    Score. Enrollments that relied on those runs lose their eligibility snapshot and are marked "evidence
    invalidated", but the user's own participation, goals and activity records are kept, because the report deletion
    did not ask for them to be removed.
  * Withdrawing `lab_report_processing` deletes all runs and invalidates all enrollment evidence.
  * Withdrawing `health_data_storage`, or account erasure, deletes every program record.
  * Key rotation re-encrypts all three encrypted tables.

  Tests cover each case.
* **No external processing, no language model.** Eligibility is deterministic local code. Nothing is sent to an
  external AI service, and program data is not given to the knowledge Q&A or chatbot.
* **Audit and logs.** User actions are audited with record ids, statuses and counts only. No program ids, goals,
  notes or lab values are logged (tested).
* **No employer sharing.** Program participation is not shared with employers or anyone else. **[LEGAL]**
* **Demonstration programs** are synthetic, labelled, impossible in production, and hidden if a database is moved
  into production.
* **Not reviewed.** This has not had a DPDP legal review. Do not describe it as DPDP-compliant.

## Personal health data (PR 9)

* **What is stored.**
  * Vital-sign measurements, device imports, lifestyle answers, goals and BMI calculations, under the new purpose
    `health_tracking`.
  * User-reported medical history and family history, under the new purpose `medical_history_storage`.
  * Both purposes require `health_data_storage`. Both are draft notices, and neither is pre-ticked. **[LEGAL]**
    Review the wording, especially for family history, which is information about third parties.
* **Minimisation.**
  * Family history stores relationship categories only. There is no name field, and unknown fields are refused.
  * Medicines are stored by name and reason, with no dose.
  * Nothing is collected that the forms do not show.
* **Encryption.**
  * Every value, note, device description and answer is encrypted in a `record` / `details` column.
  * The clear columns hold only:
    * the measurement kind, lifestyle domain or history category;
    * the source kind;
    * the confirmation and current/superseded status;
    * timestamps.
  * Key rotation re-encrypts every table listed in `preventvital.health.models.ENCRYPTED_COLUMNS` (tested).
* **Deletion.**
  * A single entry can be deleted. Deleting a measurement also deletes its correction chain, provenance and any BMI
    that used it.
  * Withdrawing `health_tracking` deletes tracking data. Withdrawing `medical_history_storage` deletes history.
  * Withdrawing `health_data_storage` deletes both. Account erasure deletes both.
  * Each case is tested.
* **Isolation and audit.**
  * Owner-only queries. Another user's record returns 404, and the attempt is audited as
    `authz.cross_user_denied`.
  * Audit events hold ids, kinds and counts only.
  * Logs contain no values or notes (tested).
* **No sharing and no AI processing.**
  * Health data is not sent to any external service or language model.
  * The chatbot does not read it.
  * VITA personalisation was not implemented at that time (superseded in Phase 10; see below).
  * The integration interface refuses any consumer without an approved configuration and requires
    `personalized_ai` for VITA.
* **Not a compliance claim.** These measures have not been independently reviewed.


## Clinical assurance records (Phase 9B)

| Data | Purpose | Stored | Encrypted | Deleted when |
|---|---|---|---|---|
| Safety incident report: category, reporter's severity view, capability, status | Patient-safety monitoring and correction | `incident_reports` | No (no free text) | **Kept** as an anonymous safety record after account deletion (reporter link removed) **[LEGAL]** retention |
| Incident description (free text the user writes) | Understanding the incident | `incident_reports.description` | Yes | Replaced by a fixed marker on account deletion |
| Triage history (staff notes, hazard links) | Investigation | `incident_reports.triage` | Yes | Kept with the anonymous record **[LEGAL]** |
| Reviewer decisions (reviewer's stated name, qualification, comments, conflict declaration) | Accountability for clinical review | `review_decisions` | No (no patient data) | Kept as governance evidence **[LEGAL]** |
| Release-gate decisions (decider's stated name, role, rationale) | Accountability for releases | `release_gate_decisions` | No (no patient data) | Kept as governance evidence |

Review items and gate decisions must never contain patient data; the review API refuses identifier fields,
email addresses and Indian mobile numbers. The incident form asks users not to include names or contact details and says reports are not monitored in real time (112 / Tele-MANAS 14416 for emergencies);
the description passes through the emergency check before it is stored. Description text is never logged.
The full privacy risk assessment is in `docs/security/PRIVACY_IMPACT_ASSESSMENT.md`.


## VITA AI (Phase 10)

| Data | Purpose | Consent | Stored | Encrypted | Deleted when |
|---|---|---|---|---|---|
| Records read to answer a question (vitals, lab results, history, lifestyle) | Showing and explaining the user's own data | `personalized_ai` plus the record group's own consent; the per-message "Use my records" switch | Not copied: read at question time | n/a | n/a |
| VITA conversation titles and messages (questions and full responses) | Conversation history for the user | `conversation_memory` + `health_data_storage` | `vita_conversations`, `vita_messages` | Yes | User deletes one or all; withdrawal of either consent; account erasure; 90 days after the last activity (`purge-vita-conversations`) |
| Audit events `vita.message` | Security and accountability | (legitimate security need **[LEGAL]**) | `audit_events` | No: mode, status and outcome only, **never text** | Kept (pseudonymous) |

* Without `conversation_memory`, nothing is written. The interface says so beside the composer.
* Personal data and conversations are **never** added to the shared knowledge index. Retrieval for education uses
  the test or topic name only, never the user's value.
* No external AI service is called: generation is extractive and no generative model is approved
  (`governance/vita_generation.json`).
* Notices `personalized_ai` and `conversation_memory` were rewritten for VITA (`0.2-draft`), so earlier grants of the
  older text do not count. They remain drafts for legal review **[LEGAL]**.
* Lab photos (JPG, HEIC) are no longer accepted (`docs/clinical/LAB_PHOTO_INVESTIGATION.md`).
