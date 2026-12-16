# Safety incident reporting and response (Phase 9B)

Status key: **[VERIFIED]** implemented and tested · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[LEGAL]**.

## 1. Reporting [VERIFIED]

Any signed-in user can report a safety concern: `POST /api/v1/assurance/incidents`
(form on `/validation`). Tests: `tests/assurance/test_incidents.py`.

| Field | Values |
|---|---|
| `category` | `missed_emergency`, `false_emergency`, `incorrect_information`, `lab_extraction_error`, `privacy_concern`, `security_concern`, `usability`, `other` |
| `reported_severity` | `unsure` (default), `no_harm`, `potential_harm`, `harm_occurred` — the reporter's view, not a clinical assessment |
| `capability_id` | optional; must be a registered capability |
| `description` | free text, ≤ 4,000 characters, encrypted at rest (`EncryptedText`) |

Safeguards:

* **Emergency first.** The description passes through the same emergency precheck as every message; if it
  describes a current emergency the response carries 112 / Tele-MANAS guidance immediately. A report is not a way
  to get urgent help, and the form says so.
* Rate limited (`incident_report`: 20 per hour per user).
* Reporters see only their own reports. Description text is never logged; audit records hold ids and categories only.
* **Account erasure** replaces the description with a fixed marker and removes the reporter link; category,
  severity and status remain as an anonymous safety record (`erase_incident_descriptions`) **[LEGAL: retention
  basis to confirm]**.

## 2. Triage [VERIFIED mechanism; PROPOSED process]

Administrators list (`GET /api/v1/admin/assurance/incidents?status=`) and triage
(`PATCH /api/v1/admin/assurance/incidents/<id>`). Every triage step appends to an encrypted history with status
(`triaged` → `investigating` → `closed`), a note, and links to hazard ids that must exist in the hazard register.
Counts by category and status (no content) appear on the public dashboard.

Proposed service levels — to be set by the clinical safety officer **[PENDING]**; no time is promised here:

| Reported as | First look | Who |
|---|---|---|
| `missed_emergency`, `harm_occurred` | Highest priority | Clinical safety officer |
| `privacy_concern`, `security_concern` | High | Data-protection lead / security |
| `incorrect_information`, `lab_extraction_error`, `false_emergency` | Normal | Clinical reviewer |
| `usability`, `other` | Normal | Product owner |

## 3. Investigation and correction [PROPOSED]

1. Reproduce with synthetic data (never copy the user's data into tests).
2. Link to an existing hazard or propose a new one.
3. If a control failed: fix through change control (`docs/quality/CHANGE_CONTROL.md`), add a regression test or a
   new item to a **new** frozen evaluation set (never edit a frozen set).
4. If a capability is unsafe: revoke its release-gate decision (`POST /api/v1/admin/assurance/gates` with
   `decision: revoked`) — the capability is refused in production immediately.
5. Close with a note; the history is retained.

**No automatic retraining or model update follows from incidents.**

## 4. External obligations [PENDING: LEGAL]

* Personal-data breach notification under the DPDP Act 2023 (to the Data Protection Board and affected
  individuals) — procedure to be defined with counsel.
* Medical-device vigilance reporting to CDSCO — applies only if a function is a regulated device
  (`docs/regulatory/REGULATORY_CLASSIFICATION.md`).
* CERT-In cyber-incident reporting directions for security incidents — applicability and timelines to confirm.
