# Preventive program eligibility methodology (PR 7)

> **Status: method only. No approved programs, criteria, exclusions, durations, intervals or prioritization policies
> exist.** This document describes how the software evaluates an organization-supplied, clinician-approved program
> configuration. It contains no clinical content. Every number in the synthetic fixtures is arbitrary and is labelled
> "DEMONSTRATION ONLY — Synthetic program criteria, not medically validated."

Governance (drafts, clinician approval, immutability, production refusal of synthetic configurations) is shared with
PR 4–6 and described in `docs/clinical/CLINICAL_RULE_GOVERNANCE.md`. The condition language is the PR 6 language in
`docs/clinical/RISK_RULE_METHODOLOGY.md`, plus two leaves described below.

## 1. What eligibility means here

**"Eligible"** means only this: the program's approved criteria matched the user's verified information, and no
approved exclusion applied. It is:

* not a diagnosis;
* not a statement that the user is unwell;
* not a promise of any outcome;
* never a reason to enroll the user automatically.

**"Not eligible"** means the criteria were not met by the available information. It is not an assessment of the
user's health.

## 2. States

| State | When |
|---|---|
| `configuration_unavailable` | The program has no approved `eligibility` block. It may be browsed as general education. The user receives **no personalized claim**. |
| `not_applicable` | The program's population (age range, sex, pregnancy) excludes the user's recorded profile. |
| `insufficient_information` | Any of the following: <ul><li>a population fact is unknown;</li><li>required evidence is missing, outdated, has an unverified unit or terminology, or cannot be read;</li><li>a required risk rule or Vital Score is unavailable or not approved;</li><li>the criteria tree evaluates to *unknown*;</li><li>an exclusion evaluates to *unknown*.</li></ul> |
| `not_eligible` | The criteria evaluate to *false*, or an approved exclusion evaluates to *true* (`exclusion_applies`). |
| `eligible` | The criteria evaluate to *true* and no exclusion evaluates to *true* or *unknown*. |

The engine applies these checks in a fixed order:

1. criteria configuration;
2. population;
3. required evidence present;
4. criteria false;
5. criteria unknown;
6. exclusion true;
7. exclusion unknown;
8. eligible.

**Missing data is never treated as normal and never as a negative result.** An incomplete evaluation is
`insufficient_information`, never `not_eligible`. Each missing item is listed with its reason.

## 3. Evidence and condition leaves

Observation evidence is declared exactly as for PR 6 risk rules. The following PR 6 leaves are reused unchanged,
evaluated by the PR 6 code, with three-valued logic (true, false, unknown) and Decimal arithmetic:

* `compare`
* `between`
* `interpretation`
* `repeated`

The `all` and `any` combinators are also reused. Two leaves are new.

* **`risk_flag` (`{"ref": ...}`)** reads a PR 6 risk evaluation for a rule the program declares under
  `risk_rules`. The rule can optionally be pinned to a version.

  | PR 6 rule result | Leaf value |
  |---|---|
  | `rule_matched` | true |
  | `rule_not_matched`, `not_applicable` | false |
  | anything else (insufficient data, rule unavailable, version mismatch) | unknown |

  For a real (approved) program, demonstration risk results are refused (`risk_evaluation_not_approved`), so the
  leaf is unknown.
* **`vital_score` (`{"op": ..., "value": "decimal string"}`)** compares the current Vital Score. This leaf is
  allowed only when the program declares `vital_score` evidence. An approved program uses only a score calculated by
  an approved scoring methodology. A demonstration score, or "scoring configuration unavailable", is unknown with
  `vital_score_not_approved` or `vital_score_unavailable`.

  No program needs a Vital Score unless its approved criteria say so.

Validation rejects:

* evidence that is declared but not used, or used but not declared;
* duplicate references;
* trees deeper than 6 levels or with more than 40 leaves;
* floats (values must be decimal strings);
* expression or code keys (`FORBIDDEN_KEYS`).

No expression is ever executed.

## 4. Exclusions

`exclusions` is an optional condition tree with the same leaves.

* An exclusion that is *true* makes the program `not_eligible` with `exclusion_applies`, and enrollment is refused.
* An exclusion that is *unknown* makes the result `insufficient_information`, because an undetermined exclusion is
  never assumed absent.

## 5. Stated interest is not eligibility

A user can pass interest topics, for example `?interests=blood_sugar`. A program whose `interest_topics` overlap is
marked `interest_match: true` and the UI highlights it.

* Interests never change the eligibility state, the primary selection or the stored evaluation.
* Interests are not stored.
* A user may self-select any available program. The enrollment is then recorded with basis `self_selected`, not
  `eligible`.

## 6. Prioritization policy

```json
{"policy_id": "...", "version": 1, "title": "...", "rationale": "...",
 "order": [{"program_id": "..."}, {"category": "..."}],
 "tie_break": "program_id_then_version",
 "references": [...], "limitations": [...], "effective_date": "YYYY-MM-DD"}
```

* Only `eligible` programs can become primary. At most one is chosen: the program with the earliest matching
  position in `order`. Ties are broken by `program_id`, then `version`, ascending.
* There are no weights, severity scores or hidden ordering.
* With no approved policy there is no primary, and the list is returned unranked.
* A policy needs clinician approval like any program. Exactly one may be active.

## 7. Activities, durations and follow-up

* **Activity kinds:**
  * `general_health_education`
  * `nutrition_awareness`
  * `physical_activity_education`
  * `health_monitoring_reminder`
  * `follow_up_lab_test_reminder`
  * `goal_check_in`
* **Intervals.** `repeat_interval_days` is configurable. For `health_monitoring_reminder` and
  `follow_up_lab_test_reminder` it requires an `interval_source` citing approved guidance. An interval source without
  an interval is rejected.
* **Duration.** `duration` (weeks) requires a `source`. Without one, no duration is shown.
* **Follow-up guidance** is approved text from the configuration. It is shown only when the program is `eligible`,
  and it is accepted only when the program has eligibility criteria.
* **Wording guard.** Names, descriptions, goals, activities, follow-up text and limitations are rejected if they
  contain promise or diagnostic wording, such as "guarantee", "cure", "reverse", "will prevent", "diagnosis", "you
  have", "risk-free" or "100%". This guard is a safety net, not a substitute for clinical review.
* **No personalization.** The software never generates personalized exercise prescriptions, dietary restrictions,
  medication advice or treatment plans. Activity text is whatever the approved configuration says, shown the same
  way to every participant.

## 8. Progress

Progress is the number of activities completed at least once out of the total, the count of completions, the user's
goal check-ins (`not_started`, `in_progress`, `achieved`, `not_achieved`) and next reminder dates.

It does not measure or claim any medical improvement. Lab history may be shown for reference, with the statement that
changes are not attributed to the program.

## 9. Synthetic fixtures: expected states (tested)

These use the synthetic report (HbA1c 6.1 %, glucose 104, total cholesterol 212, HDL 44, LDL 138, triglycerides 168
mg/dL; no vitamin D) and the synthetic risk rules.

| Program | Synthetic criteria (arbitrary) | Result |
|---|---|---|
| `synthetic-demo-diabetes-prevention` | Glycaemic risk flag and HbA1c < 7.45; exclusion: glucose ≥ 180.5 | eligible, **primary** |
| `synthetic-demo-heart-health` | LDL ≥ 137.5, or the optional lipid risk flag | eligible |
| `synthetic-demo-weight-management` | Triglycerides ≥ 299.5 | not_eligible |
| `synthetic-demo-vitamin-education` | Vitamin D < 20.5 | insufficient_information (vitamin D missing) |
| `synthetic-demo-nutrition-basics` | none | configuration_unavailable (general education) |

The synthetic policy `synthetic-demo-priority` orders `diabetes_prevention` before `heart_health`. The tests also
cover:

* the exclusion path;
* the not-applicable path;
* a configuration with no policy (no primary);
* a policy that names no eligible program.

## 10. Needed before production [CLINICAL] [SPEC] [LEGAL]

1. **Program configurations** written by the organization, with:
   * cited references;
   * population;
   * criteria and exclusions using verified LOINC codes and units;
   * activity content;
   * durations and reminder intervals with sources;
   * follow-up text;
   * limitations.
2. **Clinician approval** of each configuration through the review endpoint, by a clinician who is not the submitter.
3. **Approved PR 6 risk rules and terminology verification**, if criteria read risk flags.
4. **An approved Vital Score methodology**, if criteria read the score.
5. **An approved prioritization policy**, if a primary program should be shown.
6. **Content review** of all user-facing texts in `preventvital/programs/schemas.py`.
7. **[SPEC]** Reminder delivery, program completion and integration with VITA and the dashboard.
8. **[LEGAL]** A review of the consent basis and notice for program participation. DPDP review.
