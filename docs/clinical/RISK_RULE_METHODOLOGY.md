# Health risk rule methodology (PR 6)

> **Status: no approved risk rules exist.** This document defines how a rule is written, governed and evaluated. It
> contains **no clinical criteria**. Every threshold, test combination, population, recency window and follow-up
> text must come from a clinical source the organization chooses, and a clinician must approve it. Until then
> PreventVital reports `clinical_configuration_unavailable` for every category.

## 1. What a rule is, and what it is not

A rule is a **versioned, declarative description of a pattern** in a person's confirmed laboratory results that a
clinician has decided should be flagged for follow-up. It produces one of five states. It never produces a
diagnosis, a probability, a risk percentage, a treatment, a medicine, a dose or a follow-up interval of its own.

| State | Meaning | What it does **not** mean |
|---|---|---|
| `rule_matched` | All the rule's conditions were met by usable inputs | A diagnosis, or that disease is present |
| `rule_not_matched` | The conditions were evaluated with usable inputs and were not met | That the person has no risk, or is healthy |
| `insufficient_data` | A required input was missing or unusable, or the logic could not be decided | That the result is normal or negative |
| `not_applicable` | The person's recorded age or sex is outside the rule's population | Anything about their health |
| `clinical_configuration_unavailable` | No usable approved rule for the category | Anything about their health |

## 2. Rule format (`preventvital/risk/config.py`)

Strict schema: unknown fields are rejected, and so are approval fields and `checksum` in an imported file.

| Field | Rule |
|---|---|
| `rule_id`, `version` | Lower-case id; integer version ≥ 1. A changed rule is a new version. |
| `category` | One of the eight supported categories (`docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md` §2) |
| `title`, `flag_label` | `flag_label` is shown when matched. Diagnostic wording ("diagnosis", "you have", "confirmed", "definitely", "disease present") is rejected. |
| `synthetic` | True only for test and demo rules; their id must start with `synthetic-`. Synthetic rules cannot be approved. |
| `population` | PR 4 `Population`: description, optional sex, age range, pregnancy. Unknown profile facts → `insufficient_data`. |
| `observations[]` | `ref`, catalogue `test_id`, `unit` (must be the catalogue's canonical unit or one the catalogue already converts), `required`, `max_age_days`, `method` (required lab method), `loinc` (must equal the observation's code if given), `require_verified_terminology` |
| `condition` | A tree of nodes (§3) |
| `missing_data.policy` | `required_present` (default) or `three_valued` (§4) |
| `clinical_references[]` | At least one (title, organization, optional URL, edition, section) |
| `limitations[]` | At least one |
| `follow_up_guidance[]` | Shown verbatim when matched. May be empty. The engine never invents guidance. |
| `effective_date`, `expiry_date` | Not run before effective or after expiry |
| `notes` | Free text, not shown to users |

Structural checks:
* refs are unique;
* every condition uses a declared ref, and every declared ref is used;
* at least one observation is required;
* nesting is at most 6 levels deep, with at most 40 leaves.

Thresholds are decimal strings (no floats).

No expression language, `eval`, template or code is accepted. The tree is data, interpreted by a fixed set of node
types.

## 3. Condition nodes

| Node | Form | True when |
|---|---|---|
| `all` | `{"all": [node, ...]}` | every child is true |
| `any` | `{"any": [node, ...]}` | at least one child is true |
| `compare` | `{"compare": {"obs", "op": lt\|le\|gt\|ge\|eq, "value"}}` | value (in the rule's unit) `op` threshold |
| `between` | `{"between": {"obs", "low", "high", "low_inclusive", "high_inclusive"}}` | value within the interval, with explicit inclusivity |
| `interpretation` | `{"interpretation": {"obs", "states": [...]}}` | the PR 4 deterministic interpretation of that result is one of the listed states (for example an approved-range result state). No new interpretation is made here. |
| `repeated` | `{"repeated": {"obs", "op", "value", "min_count" ≥ 2, "within_days"}}` | at least `min_count` usable confirmed results within the window satisfy the comparison. Too few results → unknown. |

Value handling:
* The value is converted to the rule's unit only by the catalogue's existing conversion.
* A comparator (`<`, `>`) makes the value **censored** and unusable for a comparison.
* Non-numeric values are unusable, and so is a unit the catalogue cannot convert.

## 4. Missing, unusable and conflicting data

For each observation the engine selects the **newest confirmed result with a sample date on or before the
evaluation date**. The input is unusable, with the stated reason, when:

| Reason | Condition |
|---|---|
| `missing` | No confirmed result (unconfirmed and unknown tests never reach the engine) |
| `missing_sample_date`, `future_sample_date` | Date cannot support a recency check |
| `outside_recency_window` | Older than `max_age_days` |
| `conflicting_observations` | Two confirmed results on the newest sample date disagree |
| `terminology_mismatch` | The rule names a LOINC code and the result carries a different one |
| `terminology_mapping_unverified` | The rule requires verified terminology; the catalogue review is not approved |
| `method_not_recorded` | The rule requires a lab method; PreventVital does not record methods yet |
| `censored_value`, `not_numeric`, `unit_incompatible` | Value cannot be compared |
| `interpretation_unavailable` | An `interpretation` node's input has no PR 4 interpretation |
| `insufficient_history` | A `repeated` node has too few usable results |
| `population_fact_unknown` | Age, sex or pregnancy needed by the population is not recorded |

An unusable input makes every leaf that reads it **unknown**. Logic is Kleene three-valued:
* `all`: false if any child is false; otherwise unknown if any child is unknown; otherwise true.
* `any`: true if any child is true; otherwise unknown if any child is unknown; otherwise false.

Policies:
* **`required_present`** (default): if any *required* observation is unusable, the result is `insufficient_data`
  even if the logic could be decided. An unusable *optional* observation does not block the rule, but its leaves
  are unknown.
* **`three_valued`**: the tree decides. A rule can match on the inputs it has (for example an `any` with one true
  branch). An unknown root is `insufficient_data`.

Under both policies missing data is **never treated as normal**, and an incomplete evaluation is **never reported
as `rule_not_matched`**. Choosing `three_valued` for a rule is a clinical decision. **[CLINICAL]**

## 5. Governance summary

* **Approval.** Drafts are submitted by admins. Only a clinician approves, never the submitter and never by
  import, and approval needs an attestation.
* **Use-time checks.** Checksum, schema, metadata, effective and expiry dates and approval completeness are checked
  at every use. Approved versions are immutable.
* **Synthetic rules** never run in production. Full details: `docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md` §4 and
  `docs/clinical/CLINICAL_RULE_GOVERNANCE.md`.

## 6. Critical results come first

* PR 4 critical-value outcomes (an approved critical-value rule matched, or the laboratory printed a critical
  flag) are listed as **critical notices** before any risk insight, with advice to contact a doctor or the
  laboratory promptly and to call 112 in an emergency.
* A risk flag never overrides, softens or delays them.
* The chatbot's emergency detection runs before everything and is unchanged.

## 7. Synthetic demonstration rules

`preventvital/risk/fixtures/synthetic_demo_rules.json` contains four rules. All are labelled **"DEMONSTRATION ONLY
— Synthetic risk rules, not medically validated."**, use arbitrary numbers and cite no clinical source. With the
synthetic sample report (HbA1c 6.1 %, glucose 104, LDL 138, HDL 44, triglycerides 168 mg/dL, no TSH), the expected
states are:

| Rule | Category | Logic (arbitrary) | Expected |
|---|---|---|---|
| synthetic-demo-glycaemic-pattern | prediabetes_indicators | all(HbA1c ≥ 6.05 %, glucose in [103, 999) mg/dL) | `rule_matched` |
| synthetic-demo-lipid-pattern | dyslipidemia | any(LDL ≥ 137, optional TG > 167 mg/dL) | `rule_matched` |
| synthetic-demo-hdl-pattern | dyslipidemia | HDL < 41.5 mg/dL | `rule_not_matched` |
| synthetic-demo-thyroid-pattern | thyroid_imbalance | TSH > 9.99 µIU/mL | `insufficient_data` (no TSH) |

The other five categories show `clinical_configuration_unavailable`. Together these cover a match, a non-match,
insufficient data, configuration unavailable, and two simultaneous matches.

## 8. Needed before any real rule can run

1. **[CLINICAL]** Source guidelines per category, chosen by the organization, with edition and section.
2. **[CLINICAL]** For each rule:
   * the tests, thresholds, inclusivity and units;
   * the population;
   * the recency windows;
   * the missing-data policy;
   * follow-up text quoted from the source;
   * limitations.
3. **[CLINICAL]** Approval of the lab catalogue's LOINC mappings (currently `PENDING_REVIEW`) if rules require
   verified terminology.
4. **[SPEC]** Lab method capture; pregnancy status; and the missing observations listed per category (OGTT, non-HDL,
   ApoB, GGT, platelets, MCV, ferritin, folate, eGFR with an approved equation, urine ACR, free T4, and others).
5. **[CLINICAL]** Confirmation of the engineering defaults:
   * the newest result on or before the evaluation date is used;
   * disagreeing same-day results are treated as unusable.
6. **[LEGAL]** User notice wording for risk insights, and retention of evaluations and approval records.
7. A clinical safety case and testing on representative, consented data. No accuracy has been measured, because
   there are no real rules.
