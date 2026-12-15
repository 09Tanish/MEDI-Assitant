# Phase 5: Vital Score engine (PR 5)

> The production scoring methodology remains **unavailable until clinically approved**. This PR delivers the
> configuration framework, engine, storage, API and dashboard component, plus a synthetic demonstration mode that is
> refused in production. See `docs/clinical/VITAL_SCORE_METHODOLOGY.md`.

## 1. What this PR adds

| Area | Files |
|---|---|
| Configuration schema | `preventvital/score/config.py` |
| Engine (pure, Decimal) | `preventvital/score/engine.py` |
| Governance, selection, snapshots, history, reproducibility, erasure | `preventvital/score/service.py` |
| Storage | `preventvital/score/models.py`, `migrations/versions/0006_vital_score.py` |
| API | `preventvital/score/api.py`; texts in `preventvital/score/schemas.py` |
| CLI | `preventvital/score/cli.py` (`flask preventvital score import|list|readiness|demo-activate|demo-deactivate`) |
| Synthetic fixture | `preventvital/score/fixtures/synthetic_demo_config.json` |
| Dashboard component | `static/js/vital_score.js` (reusable `PreventVitalScore.mount`), `static/css/vital_score.css`, page `/vital-score` |
| Lab deletion hook | `preventvital/labs/service.py` `on_report_deletion` |
| Safety fix | `chatbot/engine.py`, `chatbot/emergency_detector.py`, `preventvital/knowledge/safety.py` |
| Tests | `tests/score/*`, `tests/test_medication_safety.py`, migration tests updated to 0006 |

## 2. Data flow

```
confirmed lab results (labs.service.confirmed_history)  ─┐
profile age/sex (only if the formula's population needs) ─┼─> engine.compute(config, inputs, population, as_of)
active configuration (approved, or demo outside prod)  ──┘            │
                                                                      ▼
                       vital_score_snapshots (encrypted record) + vital_score_inputs (links to observations/reports)
```

No active configuration → `scoring_configuration_unavailable`, nothing stored, no number.

## 3. Snapshots and reproducibility

`GET /vital-score` computes with today's date, then fingerprints (keyed HMAC) the engine version, configuration
checksum and mode, population used, result status and each parameter's selected input and exclusion reason. If the
current snapshot has the same fingerprint it is returned; otherwise a new snapshot becomes `current` and the old one
`superseded`. The record holds every candidate input, the full configuration snapshot, the population used and the
result. `GET /vital-score/snapshots/<id>/reproduce` re-runs the engine on the stored record (with its stored
`as_of`), verifies the configuration checksum, and reports `identical`.

## 4. API

| Method | Path | Access |
|---|---|---|
| GET | `/api/v1/vital-score` | signed in + `health_data_storage` + `lab_report_processing` |
| GET | `/api/v1/vital-score/history` | same; oldest first; `change_from_previous` only within one formula version, `assessment: null` |
| GET | `/api/v1/vital-score/domains` | same; current domains with their parameters and per-domain history |
| GET | `/api/v1/vital-score/snapshots/<id>/reproduce` | same; other users' ids → 404 (audited) |
| GET | `/api/v1/vital-score/readiness` | any signed-in user |
| GET | `/api/v1/admin/score/configs` | admin or clinician; synthetic configurations are not listed in production |
| POST | `/api/v1/admin/score/configs` | admin: submit a draft (synthetic refused in production; approval fields refused) |
| POST | `/api/v1/admin/score/configs/<formula_id>/versions/<v>/review` | clinician, not the submitter; `{"decision", "approver_name", "attestation": true}` |
| POST | `/api/v1/admin/score/configs/<formula_id>/versions/<v>/retire` | clinician or admin |

Rate limit `vital_score` (300/hour per user); governance shares `clinical_admin`. Audit actions:
`vital_score.view` (status only), `vital_score.config.create|review|retire|demo_activate`.

## 5. Privacy and lifecycle

* Snapshot records are `EncryptedJSON`; clear columns hold only ids, formula id/version/checksum, engine version,
  status, the HMAC fingerprint and timestamps. Included in `rotate-encryption`.
* **Lab report deletion** deletes every snapshot that read any result of that report (hook runs before the
  observations are removed; link rows also cascade).
* Withdrawal of `lab_report_processing` (or `health_data_storage`, which withdraws it) and account erasure delete all
  snapshots and links. Tests cover all paths.
* No new consent purpose: the score is derived only from lab data already covered by the two lab consents. **[LEGAL]**
  confirm that deriving a score falls within the existing notice text.

## 6. Dashboard component

`PreventVitalScore.mount(container, {fetchJson})` renders: the overall score or the unavailable state; the
demonstration banner (top and bottom) when synthetic; calculation date; input coverage and confidence; formula and
engine version; clinical validation status; domain breakdown; results used and not used (with reasons); history chart
(points from different formula versions are not joined) and table; explanation and limitations. Built with DOM APIs
and SVG only (CSP-safe). Neutral colours: a score is never shown as good or bad. Page: `/vital-score`.

## 7. Safety fix (MediBot and RAG)

The PR 4 open item is closed. `chatbot/engine.py` gains `_CHOOSE_MED`, which refuses direct and indirect requests to
choose, recommend or start a medicine ("which antibiotic should I take", "what should my daughter take for her
fever", "is amoxicillin or azithromycin better for my cough", "give me something for my fever"), while informational
questions ("what is amoxicillin used for", "do antibiotics help with a cold") are still answered. The RAG endpoint
runs MediBot's guard, so both paths enforce it; its prompt-injection check now runs before topic guards so injection
attempts are labelled as such. Emergency detection still runs first. One emergency pattern was **widened** (never
narrowed): quantity overdose wording such as "swallowed a bottle of pills" or "ate a whole strip of tablets" is now
an emergency. Regression tests: `tests/test_medication_safety.py`.

## 8. Assumptions

* The score uses confirmed lab results only; lifestyle has no data source and is omitted from the synthetic formula.
* At most one approved formula is active at a time.
* Recency is measured from the calculation date to the sample date.
* Profile age and sex are read only for the population check and kept in the record for reproducibility.

## 9. Blockers **[SPEC] [CLINICAL] [LEGAL]**

* No approved scoring methodology: production shows no score. See methodology doc §7.
* The VITA specification is still not provided.
* Regulatory status of a health score (software as a medical device) is undetermined.
