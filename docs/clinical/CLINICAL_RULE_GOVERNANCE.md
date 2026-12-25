# Clinical rule governance (PR 4)

**No clinical rules ship with this software.** Every borderline band and critical-value threshold must come from a
cited, approved clinical source. A clinician must review it, and the review is recorded under that clinician's own
account. Until that happens, the platform says plainly that the interpretation is unavailable. It does not guess.

Code: `preventvital/clinical/` (schema, registry model, service, API, CLI). Table: `clinical_rule_configs`
(migration 0005).

## 1. What a rule configuration contains

`preventvital/clinical/schema.py` validates every configuration. Unknown fields are rejected.

| Field | Meaning |
|---|---|
| `rule_id` | Unique id, `^[a-z0-9][a-z0-9._-]{2,79}$`. Synthetic test rules must start with `synthetic-`. |
| `version` | Integer ≥ 1. `(rule_id, version)` is unique and a stored version is never edited. |
| `kind` | `critical_value` (`critical_low` / `critical_high` thresholds) or `borderline` (labelled `bands`) |
| `test_id` | Catalogue test the rule applies to; must exist in `preventvital/labs/catalogue.json` |
| `unit` | The unit the thresholds are written in; must be the catalogue's canonical unit or a unit listed for that test |
| `method` | Optional laboratory method. A rule with a method is **not applied** while results carry no method. |
| `population` | `description` (required); `sex` any/male/female; `age_min_years` / `age_max_years`; `pregnancy` any/pregnant_only/not_pregnant |
| thresholds / bands | **Decimal strings** (e.g. `"7.0"`) with explicit `*_inclusive` flags. Floats are rejected. |
| `source_references` | At least one: title, organisation, URL, section, publication date, version |
| `limitations` | At least one plain-language limitation shown with every result the rule touches |
| `effective_date` | The rule is not used before this date |
| `synthetic` | `true` only for test fixtures; it must agree with the `synthetic-` prefix |

**Approval identity cannot be imported.** If a configuration carries `review_status`, `status`, `approver`,
`approved_by`, `approver_name`, `approval_date`, `reviewer` or `approved`, it is rejected.

## 2. Lifecycle

```
             create (admin API / CLI)             review (clinician API only)
  [config] ─────────────────────────────▶ draft ──────────────┬──▶ approved ──retire──▶ retired
                                                               └──▶ rejected
  approving version N+1 automatically retires the approved version N of the same rule_id
```

* **Draft.** An administrator creates it (`POST /api/v1/admin/clinical/rules`), or an operator uses
  `flask preventvital clinical import FILE`. Drafts are **never** used.
* **Review.** Only an account with the **clinician** role can review (`POST .../rules/<rule_id>/versions/<v>/review`),
  and it needs `decision`, `approver_name` (the clinician's name and qualification) and, to approve,
  `"attestation": true`. The server records the clinician's user id, the name entered and the time. A clinician cannot
  review a draft they submitted themselves (separation of duties). Before approval the stored configuration is
  validated again and its checksum is checked.
* **Retire.** A clinician or an administrator can retire a rule. Retired and rejected rules are never used.
* **No CLI approval.** This is deliberate: every approval belongs to an authenticated account.
* **Audit.** Every create, review and retire is audited (`clinical.rule.*`, with rule id, version and decision only).

## 3. When an approved rule is still refused

`clinical.service.active_rules()` returns only rules that are usable at the time of the request. It skips, and
reports a code for, any rule that is:

| Code | Reason |
|---|---|
| `synthetic_rule_refused_in_production` | `ENV_NAME=production` never uses a synthetic rule, even one approved in a copied database |
| `approval_record_incomplete` | The approver name, approver id or approval date is missing |
| `rule_not_yet_effective` | `effective_date` is in the future |
| `checksum_mismatch` | The stored configuration was edited outside the workflow |
| `invalid_configuration` | The stored configuration no longer validates (e.g. a catalogue unit was removed) |

Production also refuses to **create** or **approve** synthetic configurations (`synthetic_rejected`).

## 4. How rules are applied (deterministic, no language model)

Code: `preventvital/interpretation/engine.py`.

* **Population.** Age and sex come from the user's encrypted profile, and only when a rule needs them. Pregnancy status
  is **never recorded** in this phase, so pregnancy-specific rules are always reported as `rule_population_unknown`. A
  rule for another sex or age range is `rule_population_not_applicable`.
* **Units.** The rule's unit must match the result's unit or its catalogue canonical value. Otherwise the rule is
  `rule_unit_incompatible` and is not applied. Values in different units are never compared.
* **Censored values** (`<0.5`, `>1000`) are treated as intervals. A rule matches only if the whole interval lies inside
  the band. Otherwise the result is `insufficient_information`.
* **Precedence of `result_state`:** an approved critical match, then an approved borderline match, then the arithmetic
  comparison with the printed range. The comparison is always kept separately, with `basis` saying which one decided.
* **Critical screening is honest.** With no approved critical rule, the result is
  `clinical_configuration_unavailable`, with the message "This result has not been safety-screened by this software".
  A checked rule that does not match is explicitly **not** a safety clearance. The laboratory's printed flag (e.g.
  `HH`, `CRIT`) is always shown as printed, and the emergency text detector (112, Tele-MANAS 14416) stays in front of
  every chat and knowledge question.

## 5. Readiness

`GET /api/v1/clinical/readiness` (any signed-in user) and `flask preventvital clinical readiness` list, for each
catalogue test, whether critical-value screening and borderline interpretation are `available` or
`clinical_configuration_unavailable`. They also list refused rule codes. In this repository every test reports
`clinical_configuration_unavailable`.

## 6. Missing clinical inputs (blocking real interpretation) **[SPEC] [CLINICAL]**

| Needed | Why it is missing here |
|---|---|
| Critical-value lists per test, unit, population and method | Laboratories and hospitals set these locally. None was provided, and inventing them is prohibited. |
| Borderline / risk bands (e.g. for HbA1c, fasting glucose, lipids, vitamin D) | They depend on the chosen guideline (e.g. ICMR / RSSDI / ADA / ESC) and the target population. The VITA specification was not provided. |
| Two independent reviewers for every configuration (needed by production since 2026-12-25, [rules](../quality/CLINICAL_GOVERNANCE_CORRECTION.md)) | None exists |
| The approving clinicians and their qualifications | An organisational decision; accounts with the clinician role must be created by an administrator |
| Pregnancy status capture and its consent wording | No profile field or consent purpose exists. **[LEGAL]** |
| Laboratory method capture | Reports rarely print it, and extraction does not read it |
| Policy for laboratory-printed critical flags (who is notified, how fast) | It needs a clinical escalation process. Today the flag is only displayed, with a contact-your-doctor / 112 message. |
| Rules for trends (meaningful change, direction) | None exist, so trends show values and arithmetic differences only |

## 7. Test fixtures

`tests/interpretation/conftest.py` defines `synthetic-test-glucose-critical` and `synthetic-test-hba1c-band`. Their
numbers are **arbitrary test values, not clinical thresholds**. They exist only to exercise the framework, they are
marked synthetic, and production refuses them.
