# Phase 7: Preventive Health Program Matching (PR 7)

> **No clinical programs, eligibility criteria or prioritization policies ship.** This PR delivers:
>
> * the program format and its governance;
> * a deterministic eligibility engine;
> * a prioritization step;
> * voluntary enrollment, activity tracking and progress;
> * storage, API, CLI and UI.
>
> Until an organization supplies program configurations and a clinician approves them, `/api/v1/programs` and the
> `/programs` page show **"Preventive programs are not available"**. A synthetic demonstration set exists for
> development only, and production refuses it. The eligibility method is in
> `docs/clinical/PROGRAM_ELIGIBILITY_METHODOLOGY.md`.

Tags: **[SPEC]** depends on the VITA product specification (never provided). **[CLINICAL]** needs clinical sign-off.
**[LEGAL]** needs legal or DPDP review.

## 1. What this PR adds

| Area | Files |
|---|---|
| Program and policy schema, categories, activity kinds, wording guard | `preventvital/programs/config.py` |
| Engine: eligibility and prioritization (pure, Decimal, three-valued; subclasses the PR 6 evaluator) | `preventvital/programs/engine.py` |
| Governance wrappers, selection, catalogue, evaluation, reproducibility, enrollment, progress, lifecycle | `preventvital/programs/service.py` |
| Storage | `preventvital/programs/models.py`, `migrations/versions/0008_programs.py` |
| API and user-facing texts | `preventvital/programs/api.py`, `preventvital/programs/schemas.py` |
| CLI | `preventvital/programs/cli.py` (`flask preventvital programs import\|list\|readiness\|demo-activate\|demo-deactivate`) |
| Synthetic fixtures (5 programs, 1 policy) | `preventvital/programs/fixtures/synthetic_demo_programs.json`, `synthetic_demo_policy.json` |
| UI component and page | `static/js/programs.js` (reusable `PreventVitalPrograms.mount`), `static/js/programs_page.js`, `static/css/programs.css`, `templates/programs.html`, route `/programs` |
| Shared pieces added for reuse | `clinical/governance.py` `Registry.active_rows`; `clinical/immutability.py` `protect_reviewed`; `risk/service.py` `observation_inputs` and `critical_notices` (risk behaviour unchanged; all risk tests pass) |
| Key rotation | `preventvital/cli.py` `rotate-encryption` also re-encrypts program evaluations, enrollments and activity records |
| Tests | `tests/programs/*` (config, engine, API and lifecycle, CLI); migration tests updated to 0008 |

Not in this PR, by instruction: personalized VITA conversations and the unified dashboard.

## 2. Categories

The known categories are:

* `diabetes_prevention`
* `heart_health`
* `nutrition_improvement`
* `weight_management`
* `vitamin_deficiency_education`

These are names only. A category carries no criteria, activities or duration.

To add a new category, submit a validated program configuration that declares a new `category` slug together with a
`category_label`. No code change is needed.

Each program configuration carries:

* identity: id, version, name, description;
* content: educational goals, references, activities, limitations;
* eligibility, all optional: population, criteria, exclusions, required evidence;
* duration and follow-up guidance, each only with a cited source;
* governance: approval status, reviewer identity, effective date.

The governance fields are written only by the clinician review endpoint.

## 3. Data flow

```
confirmed lab observations ─┐
PR 6 risk evaluation ───────┤
(approved-mode results only │
for an approved program)    ├─> engine.evaluate_program (one per active program)
PR 5 Vital Score ───────────┤        │
(only if a program's        │        ├─> eligible | not_eligible | insufficient_information |
criteria use it, and only   │        │   configuration_unavailable | not_applicable
when approved)              │        │
profile age / sex ──────────┘        └─> engine.prioritize(active policy) ─> at most one primary
(only if a population needs them)
                                           stored (encrypted) as one ProgramEvaluation
user-stated interests ─> interest match, applied at view time, never stored, never changes eligibility
```

The Vital Score is never required. It is read only when an active program's criteria contain a `vital_score` leaf,
and an approved program accepts it only when the score itself was calculated by an approved methodology.

No language model takes part. Nothing is sent to an external service. Program content is not given to the RAG
engine.

## 4. Reuse, not duplication

* **Evaluator.** `engine._ProgramEval` subclasses the PR 6 `risk.engine._Eval`. It adds two leaf types, `risk_flag`
  and `vital_score`. The leaves `compare`, `between`, `interpretation` and `repeated`, and the `all`/`any` logic, are
  the PR 6 code paths unchanged: three-valued, Decimal-only, with the same missing-data reasons. Leaf schemas
  (`ObservationSpec`, `Compare`, `Between`, `Interp`, `Repeated`, `MissingData`, `FORBIDDEN_KEYS`) are imported from
  `risk/config.py`.
* **Inputs.** Observation selection, unit and terminology checks and the PR 4 interpretation come from
  `risk.service.observation_inputs`. PR 6 used this logic privately; it is now public.
* **Critical notices.** These come from `risk.service.critical_notices`, computed over all confirmed results.
* **Governance.** Programs and policies are two more instances of the shared `clinical.governance.Registry` (PR 6).
  They follow the same rules:
  * drafts by admin;
  * approval only by a clinician who is not the submitter, with an attestation;
  * synthetic configurations cannot be approved;
  * production refuses synthetic or demonstration rows;
  * configurations are immutable after review (`clinical/immutability.py`).
* **Platform services.** Consent, authorization, ownership (`OwnedMixin`), encryption (`EncryptedJSON`), audit,
  erasure hooks and the report-deletion hook are reused as they are.

## 5. Prioritization

* At most **one** primary program, and only from programs that are **eligible**.
* It is chosen by an approved, versioned `PrioritizationPolicy`, which is an ordered list of program ids or
  categories with a cited rationale.
* There are no scores or weights. A program's position in the policy is its priority. Ties within a category entry
  are broken by `program_id`, then `version`, in ascending string order. This is the only `tie_break` value the
  schema accepts, and the policy states it.
* With no approved policy, the programs are returned **unranked** and no primary is chosen
  (`no_approved_policy`). Eligible programs the policy does not mention are listed, but none becomes primary.
* More than one active policy is refused (`multiple_active_policies`). A demonstration policy is never combined with
  approved programs (`policy_mode_mismatch`).
* Prioritization never enrolls anyone.

## 6. Enrollment, activities and progress

* **Enrollment needs the user's explicit action.** `POST /programs/enrollments` requires `confirm: true`; the UI
  checkbox is never preselected. Nothing enrolls a user automatically, including a risk flag or eligibility.
* **The basis is recorded.**
  * `eligible`: an approved eligibility run said so; a snapshot of that run's explanation is stored with the
    enrollment.
  * `self_selected`: the user chose a program without an eligibility claim. This covers a general education
    program, a program whose eligibility is undetermined, or a user who has not given lab consents.
* **Exclusions block enrollment.** When an approved exclusion applies, enrollment is refused with
  `excluded_by_program_criteria`.
* **State machine.**

  | Action | From | To |
  |---|---|---|
  | `pause` | active | paused |
  | `resume` | paused | active (refused if the program is no longer active) |
  | `leave` | active, paused | left |

  Other transitions return 409. Only one open (active or paused) enrollment per program is allowed per user, which a
  unique index on `(user_id, program_key, open_slot)` enforces. A user who left can enroll again.
* **Deleting participation.** `DELETE /programs/enrollments/<id>` deletes the enrollment and its activity records.
* **Activities.** Activities come from the program configuration: education, nutrition awareness, physical activity
  education, monitoring reminders, follow-up lab reminders and goal check-ins.
  * There are no personalized exercise prescriptions or dietary restrictions; the wording guard rejects promises and
    diagnostic language.
  * A repeat interval on a clinical reminder kind requires `interval_source`.
  * Activities can be logged only while the enrollment is active. `goal_status` is accepted only for goal check-ins.
* **Progress.** Progress is the number of activities completed at least once out of the total, plus the user's own
  goal check-ins and the next reminder dates. It never measures or claims a health change.
  * Lab history for the tests a program's criteria read is shown only with lab consents, with the note "Changes in
    these results are not attributed to the program."

## 7. Evaluations, reproducibility and lifecycle

* **What is stored.** One encrypted `ProgramEvaluation` per distinct input set. A keyed HMAC fingerprint covers:
  * the engine version and mode;
  * program and policy checksums;
  * the inputs, risk and score evidence, and population used;
  * the critical notices and result reasons.

  An unchanged fingerprint reuses the stored run; a change supersedes it. The record holds the program and policy
  snapshots, so `GET /programs/evaluations/<id>/reproduce` re-runs the engine from the record and reports whether
  the results match.
* **Input links.** `program_evaluation_inputs` links each run to every observation it read, either directly or
  through the risk evaluation or Vital Score it used.
* **Report deletion** deletes every run linked to the report. Enrollments whose eligibility snapshot came from those
  runs keep their participation and progress, but the snapshot is removed and `evidence_status` becomes
  `invalidated`; the UI says so.
* **Withdrawing `lab_report_processing`** deletes all runs and invalidates all enrollment evidence. Enrollments,
  goals and activity records stay: they are user-entered and covered by `health_data_storage`.
* **Withdrawing `health_data_storage`, or account erasure,** deletes runs, enrollments and activity records.
* **Configuration changes.** Approving, retiring or demo-activating any program or policy marks current runs
  superseded, so the next view re-evaluates.
* **Key rotation.** `rotate-encryption` re-encrypts all three encrypted tables.

All of the above are covered by tests.

## 8. Safety ordering

* Critical-result notices (PR 4) are returned and shown **before** any program, including in the unavailable state.
  The note gives emergency number 112.
* The chatbot's emergency detection (112, Tele-MANAS 14416) runs before RAG and the LLM, and is unchanged; tests
  re-check it.
* Program content is never passed to the chatbot or the RAG engine.

## 9. API

Endpoints are summarized here; the full list with consent requirements is in the `preventvital/programs/api.py`
module docstring.

* **Public, rate-limited per IP:** `GET /api/v1/programs`, the catalogue. It holds no personal data.
* **Signed in:** `GET /programs/readiness`.
* **Signed in with both lab consents (own data only):** `GET /programs/recommendations[?interests=…]` and
  `GET /programs/evaluations/<id>/reproduce`.
* **Signed in with `health_data_storage`:**
  * `GET` and `POST /programs/enrollments`;
  * `PATCH` and `DELETE /programs/enrollments/<id>`;
  * `GET /programs/enrollments/<id>/progress`;
  * `POST /programs/enrollments/<id>/activities`.

  Another user's id returns 404 and is audited as `authz.cross_user_denied`.
* **Governance:** `GET/POST /api/v1/admin/programs/<configs|policies>`, and `.../<key>/versions/<v>/review` and
  `/retire`. Listing needs admin or clinician; drafts need admin; review needs a clinician who is not the submitter;
  retiring needs a clinician or admin.

Audit records hold ids, statuses and counts, never program ids for user actions, lab values or goals.

## 10. Browser demonstration (measured, synthetic data only)

Run with Playwright and Chromium on the development server, using the synthetic report, the five synthetic programs,
the synthetic policy and the synthetic risk rules. There were no console errors. Screenshots were not committed.

* **Anonymous visitor.**
  * The catalogue shows the demonstration label.
  * There are no personal results.
  * A note says signing in is needed for eligibility.
* **Signed-in user with lab consents.**
  * Diabetes prevention and heart health are **eligible**; diabetes prevention is **primary** under the synthetic
    policy.
  * Weight management shows **"criteria not met"**.
  * Vitamin education shows **"not enough information"**, listing the missing vitamin D result.
  * Nutrition basics shows as general education with no eligibility claim.
* **Interests.** Selecting an interest highlights the matching programs without changing eligibility.
* **Enrollment.**
  * The join checkbox starts unchecked.
  * Joining diabetes prevention, marking one activity done and logging a goal check-in showed **2 of 6 activities
    (33%)**.
  * Joining heart health and pausing it worked.
  * Reminders and lab history appeared with their notes.
* **No configurations:** "Preventive programs are not available".
* **`PREVENTVITAL_ENV=production` with demo rows still in the database:** also unavailable.

## 11. Assumptions and open items

* **[CLINICAL]** Every program, criterion, exclusion, duration, follow-up text, reminder interval and prioritization
  order must be written and approved by the organization's clinicians. None ship.
* **[CLINICAL]** The synthetic thresholds in the fixtures are arbitrary, as are the 30-, 90- and 7-day intervals and
  the 12-week duration. They are not medical guidance.
* **[SPEC]** These are not defined: program content format beyond plain text and links, reminder delivery (no push or
  email exists; reminders are dates shown in the UI), goal formats, and how programs appear in VITA conversations or
  a dashboard.
* **[SPEC]** Progress is defined as activity completion. Whether a program should "complete" after its duration is
  not specified, so enrollments stay open until the user leaves.
* **[LEGAL]** Program participation is stored under the existing `health_data_storage` consent. Whether a separate
  purpose or notice text is needed has not been reviewed. Employer data sharing is not enabled.
* No DPDP legal review has been performed. Do not describe this as DPDP-compliant.
