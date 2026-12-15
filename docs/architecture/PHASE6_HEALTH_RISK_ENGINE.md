# Phase 6: Health Risk Engine (PR 6)

> **No clinical risk rules ship.** This PR delivers the rule format, governance, deterministic engine, storage, API,
> CLI and UI component. Until an organization supplies risk rules and a clinician approves them, every category is
> **`clinical_configuration_unavailable`** and nothing is evaluated. A synthetic demonstration rule set exists for
> development only; production refuses it. The rule method is in `docs/clinical/RISK_RULE_METHODOLOGY.md`.

Tags: **[SPEC]** depends on the VITA product specification (never provided). **[CLINICAL]** needs clinical sign-off.
**[LEGAL]** needs legal or DPDP review.

## 1. What this PR adds

| Area | Files |
|---|---|
| Shared configuration governance (used by Vital Score and risk rules) | `preventvital/clinical/governance.py` (`Registry`) |
| Vital Score refactored onto it (behaviour unchanged, 78 score tests pass) | `preventvital/score/service.py` |
| Categories and catalogue gaps, rule schema | `preventvital/risk/config.py` |
| Engine (pure, Decimal, three-valued) | `preventvital/risk/engine.py` |
| Governance wrappers, rule selection, evaluation, history, reproducibility, lifecycle | `preventvital/risk/service.py` |
| Storage | `preventvital/risk/models.py`, `migrations/versions/0007_risk_engine.py` |
| API and texts | `preventvital/risk/api.py`, `preventvital/risk/schemas.py` |
| CLI | `preventvital/risk/cli.py` (`flask preventvital risk import|list|readiness|demo-activate|demo-deactivate`) |
| Synthetic fixture (4 rules) | `preventvital/risk/fixtures/synthetic_demo_rules.json` |
| UI component and page | `static/js/risk_insights.js` (reusable `PreventVitalRisks.mount`), `static/js/risks_page.js`, `static/css/risk_insights.css`, `templates/risks.html`, route `/risks` |
| Key rotation | `preventvital/cli.py` `rotate-encryption` also re-encrypts `risk_evaluations` |
| Tests | `tests/risk/*` (config, engine, API/lifecycle, CLI); migration tests updated to 0007 |

Not in this PR, by instruction: preventive program matching and VITA personalization.

## 2. Supported categories and what the catalogue lacks

The eight categories are **names for grouping rules, not diagnoses and not approved clinical rules**. A category has
no rule until one is approved. The table lists the lab catalogue tests a rule could use today and observations a
credible rule may need but PreventVital cannot record yet. No LOINC code, unit conversion or criterion was added.

| Category | Catalogue tests available | Not in the catalogue |
|---|---|---|
| Prediabetes risk indicators | hba1c, glucose_fasting | oral glucose tolerance test (2-hour glucose) |
| Dyslipidemia | cholesterol_total, ldl_cholesterol, hdl_cholesterol, triglycerides | non-HDL cholesterol; apolipoprotein B; lipoprotein(a); LDL method (direct vs calculated) is not recorded |
| Fatty liver patterns | alt, ast | GGT; platelet count; albumin; imaging findings; BMI / waist circumference; alcohol intake |
| Anemia indicators | hemoglobin | MCV / red-cell indices; ferritin; transferrin saturation; reticulocyte count; pregnancy status |
| Vitamin D deficiency | vitamin_d_25oh | none |
| Vitamin B12 deficiency | vitamin_b12 | folate; methylmalonic acid; homocysteine |
| Kidney function changes | creatinine | eGFR (needs an approved equation); urine albumin-creatinine ratio; urea / BUN; cystatin C |
| Thyroid imbalance | tsh | free T4; free T3; thyroid antibodies |

Further gaps that affect every category:

* **Lab method is never recorded** on an observation, so any rule that requires a method is always
  `insufficient_data` (`method_not_recorded`). **[SPEC]**
* **Catalogue terminology (LOINC) is unverified** (catalogue review status `PENDING_REVIEW`). A rule that requires
  verified terminology is `insufficient_data` until the catalogue review is approved. **[CLINICAL]**
* **Pregnancy status is not collected** in the profile, so a rule restricted by pregnancy is `insufficient_data`.
* The readiness endpoint and `flask preventvital risk readiness` show this inventory per category.

## 3. Data flow

```
approved risk rules (or synthetic demo rules outside production) ──┐
confirmed lab observations (labs.service.confirmed_history)      ──┤
PR 4 interpretation per observation (approved clinical rules)    ──┼─> engine.evaluate_rule(...) per rule
profile age/sex, only if a rule's population needs them          ──┘            │
                                                                                ▼
              risk_evaluations (encrypted record) + risk_evaluation_inputs (links to observations and reports)
```

* The engine never reads the Vital Score, never calls a language model or a network service, and returns no
  probability.
* History is read only by `repeated` conditions, which a rule must declare.
* No usable rule: the response is `clinical_configuration_unavailable` for all eight categories, and nothing is stored.

## 4. Governance (shared with the Vital Score)

`preventvital/clinical/governance.py` holds one `Registry` used by scoring configurations (PR 5) and risk rules
(PR 6). The Vital Score's governance logic moved there unchanged, instead of being copied.

* **Drafts only on import.** Admins submit drafts via the API or CLI. Approval fields and `checksum` in an imported
  file are rejected (`FORBIDDEN_KEYS`), so an approval identity cannot be imported.
* **Clinician approval.** Only a clinician account approves, with an attestation. It cannot be the submitter
  (`self_review_forbidden`), and no configuration can approve itself.
* **Synthetic rules** (`synthetic: true`, `synthetic-` prefix) cannot be approved (`synthetic_cannot_be_approved`).
  `demo-activate` is refused in production, and production refuses any synthetic row at use time.
* **Immutability.** After a row leaves draft, an ORM `before_update` listener refuses changes to rule id, version,
  category, synthetic flag, configuration, checksum and dates. A change needs a new version, and earlier versions
  stay in the table for audit.
* **Approving version N+1 retires earlier approved versions of the same rule id.** Several rules can be active at
  once (`single_active=False`), one version per rule id.
* **Checks every time a rule is used:**
  * status and approval record complete, and approver differs from submitter;
  * effective and expiry dates;
  * SHA-256 checksum matches the stored configuration;
  * the configuration still validates, and its metadata (rule id, version, synthetic, category) matches its columns;
  * not synthetic in production;
  * `demo_active` only on synthetic rows.

  A failing rule is skipped with a refusal code, shown in `refused_configuration_codes`. Retired, expired,
  incomplete and tampered rules cannot run.
* **Approved rules take precedence.** If any approved rule is usable, demo rules are ignored.
* **Invalidation.** Approving, retiring or demo-activating a rule marks every current evaluation `superseded`, so
  the next read re-evaluates.

Audit actions: `risk.rule.create`, `risk.rule.review`, `risk.rule.retire`, `risk.view`, `authz.cross_user_denied`.
Audit details hold ids, versions and decisions only, never values.

## 5. Evaluations, reproducibility and lifecycle

* **Fingerprint.** `GET /risks` evaluates as of today. It computes a keyed HMAC fingerprint over:
  * engine version and mode;
  * population used and the terminology flag;
  * rule versions and checksums;
  * inputs and per-rule outcome reasons.

  If the current evaluation has the same fingerprint it is returned. Otherwise a new row becomes `current` and the
  old one becomes `superseded`.
* **Stored record** (`record`, EncryptedJSON): rule snapshots (full configuration and checksum), the inputs with
  their PR 4 interpretation, the population used, every per-rule result with the condition tree, critical notices
  and refusal codes. Clear columns hold no health values.
* **`/risks/<id>/reproduce`** re-verifies each stored rule's checksum and re-runs the engine on the stored record.
  It returns `identical: true|false`.
* **`/risks/history`** lists evaluations oldest first, with each rule's state changes since the previous
  evaluation. It makes no assessment (`assessment: null`): no "improving" or "worsening".
* **Lifecycle:**
  * Deleting a report deletes every evaluation that read it (the `labs.on_report_deletion` hook, and FK cascade on
    the link table).
  * Withdrawing `lab_report_processing` or `health_data_storage` deletes all evaluations, and so does account
    erasure.
  * `rotate-encryption` re-encrypts evaluation records.
  * A change to observations or rules makes the fingerprint differ, so the stale evaluation is superseded on the
    next read.
* **Demonstration evaluations** are not shown when the application runs in production, even if the rows exist.

## 6. Safety ordering

* **Emergency first.** The chatbot's emergency detection (112, Tele-MANAS 14416) is unchanged and runs before any
  other processing.
* **Critical results first.** `/risks` collects **critical notices** first: results where an approved PR 4
  critical-value rule matched, or the laboratory printed a critical flag. When notices exist the response says
  `priority: "critical_notices_first"` with text that mentions 112. The UI renders the notice block above every
  risk card. A risk flag never replaces, downgrades or delays it.
* **Wording.**
  * A rule's `flag_label` is checked against diagnostic wording ("diagnosis", "you have", "confirmed",
    "definitely", "disease present").
  * The UI says "Flagged for follow-up", never a disease name.
  * A non-match says "Conditions not met", in neutral grey, never green "healthy", and is explicitly "not evidence
    that you have no health risk".
  * Follow-up guidance is shown only as written in the approved rule. The engine adds no intervals, tests,
    medicines or treatments.
* **External services.** Nothing from this engine is sent to an external language model.

## 7. API

All patient endpoints need sign-in, both lab consents (`health_data_storage`, `lab_report_processing`) and ownership.
Another user's evaluation returns 404 and is audited.

| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/api/v1/risks` | patient | Evaluate (or return current) and show all categories |
| GET | `/api/v1/risks/history` | patient | Evaluations, oldest first, with per-rule state changes (no assessment) |
| GET | `/api/v1/risks/readiness` | signed in | Per-category rule availability, catalogue gaps, terminology status |
| GET | `/api/v1/risks/<id>` | owner | A stored evaluation |
| GET | `/api/v1/risks/<id>/reproduce` | owner | Re-run and compare |
| GET / POST | `/api/v1/admin/risk/rules` | admin or clinician / admin | List (synthetic hidden in production) / submit a draft |
| POST | `/api/v1/admin/risk/rules/<rule_id>/versions/<v>/review` | clinician, not the submitter | `{"decision","approver_name","attestation":true,"note"?}` |
| POST | `/api/v1/admin/risk/rules/<rule_id>/versions/<v>/retire` | clinician or admin | Retire |

## 8. Browser demonstration (measured, synthetic data only)

Driven with Playwright against three local servers, with the synthetic PDF uploaded twice (sample dates 2026-10-16
and 2026-12-05; HbA1c corrected to 6.8 % on the second):

* **Demo mode** (synthetic rules plus a synthetic critical-value rule on glucose):
  * The critical block shows first.
  * Prediabetes indicators: flagged for follow-up.
  * Dyslipidemia: one rule flagged and one "conditions not met" (two rules in one category, two matches in total).
  * Thyroid: "not enough information" (TSH missing).
  * The other five categories are listed as not evaluated.
  * The demonstration label appears at the top and bottom.
  * No console errors.
* **No rules:** "Risk insights unavailable … This says nothing about whether you have any health risk." No console
  errors.
* **Production with synthetic demo rows present:** the same unavailable view. Synthetic rules did not evaluate. No
  console errors.

## 9. Assumptions and open items

* **[CLINICAL]** No risk rule, threshold, LOINC code, unit conversion or follow-up text is provided. The synthetic
  fixture's numbers are arbitrary and labelled.
* **[CLINICAL]** Default missing-data policy `required_present`: any unusable required input gives
  `insufficient_data`. Choosing `three_valued` is a per-rule clinical decision.
* **[CLINICAL]** "Same-day conflicting results → unusable" and "newest result on or before the evaluation date"
  are conservative engineering defaults. They need clinical confirmation.
* **[SPEC]** Lab method capture, pregnancy status, and the extra observations in §2 are needed before many
  realistic rules can evaluate.
* **[SPEC]** How risk insights feed programs and VITA personalization (not implemented).
* **[LEGAL]** Whether the existing lab-processing notice covers risk-pattern evaluation, and retention of rule
  approval records.
* Not reviewed: no independent security review, clinical safety case or DPDP review has been done.
