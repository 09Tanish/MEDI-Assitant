# Vital signs, lifestyle and personal history data (PR 9)

This document records what PreventVital lets a user record, how each item is stored, and what the system
deliberately does **not** do with it.

It contains no clinical thresholds, and none are activated by this PR. Items that need a decision are marked
[CLINICAL], [LEGAL] or [SPEC].

## Principles

1. **Recorded as reported.**
   * Every value is stored exactly as the user entered it (value and unit), next to a canonical value converted with
     exact factors.
   * Self-reported and device-imported values are labelled "not independently verified".
   * User-reported medical history is labelled "Reported by you. Not verified by PreventVital or a clinician."
2. **No classification.**
   * Nothing is labelled normal, abnormal, high, low, healthy or at risk.
   * The page uses neutral colours only.
   * There are no lifestyle scores.
   * No disease is inferred from any answer.
3. **No judgement of change.** Trends show the arithmetic difference between the first and latest value, with the
   note that it is not an assessment of improvement or worsening.
4. **Missing means unknown.** Missing information is reported as missing. It is never treated as normal, never
   treated as a problem, and never filled with a default.
5. **Emergency first.**
   * Free text the user types is checked by the existing MediBot emergency detector first. If it fires, the
     emergency card (112) is shown above everything else.
   * Numbers are not checked against thresholds, because no threshold is approved.
   * The page says plainly that entering numbers does not check for an emergency.
6. **Voluntary.** Every field except the value itself is optional. Each section can be left empty, and every entry
   can be deleted.

## Vital signs

| Kind | Components | Units accepted (canonical first) | Methods | Context recorded |
|---|---|---|---|---|
| Blood pressure | systolic, diastolic | mmHg, kPa (× 760/101.325) | automated upper arm, automated wrist, manual auscultatory, unknown | position, arm, minutes rested, setting |
| Resting heart rate | value | /min | BP monitor, pulse oximeter, wearable, manual pulse count, unknown | position, minutes rested, setting |
| Respiratory rate | value | /min | manual count, device, unknown | setting |
| Oxygen saturation | value | % | fingertip pulse oximeter, wearable, unknown | setting, on supplemental oxygen |
| Body temperature | value | °C, °F ((F − 32) × 5/9) | oral, axillary, tympanic, forehead, unknown | setting |
| Height | value | cm, m (× 100), in (× 2.54) | measured, self-estimate, unknown | setting |
| Weight | value | kg, lb (× 0.45359237) | scale, self-estimate, unknown | setting, clothing |
| Waist circumference | value | cm, in (× 2.54) | tape measure, unknown | setting |

### Stored for every observation

* measurement type;
* the canonical value and unit;
* the value and unit as entered;
* the date and time of measurement. A time zone is required, the value is stored in UTC, and it may not be in the
  future;
* the method;
* the context;
* an optional note;
* the source kind: self-reported, device-imported or clinician-recorded;
* the confirmation status;
* current or superseded status, with the version it replaced;
* the time the record was created and by whom;
* provenance events: created, imported, confirmed, corrected, superseded.

### Entry limits

Entry limits exist only to catch typing errors. They are **not** clinical thresholds: nothing happens when a value is
near a limit, and nothing is labelled. A value outside them is refused with "check for a typing error".

| Component | Entry limit (canonical unit) |
|---|---|
| Systolic | 40–300 mmHg |
| Diastolic | 20–200 mmHg |
| Systolic vs diastolic | Systolic must be greater than diastolic |
| Heart rate | 20–300 /min |
| Respiratory rate | 4–80 /min |
| SpO2 | 50–100 % |
| Temperature | 30–45 °C |
| Height | 40–250 cm |
| Weight | 2–400 kg |
| Waist | 30–250 cm |

The limits were chosen by the developer to be wide. They have not been clinically reviewed **[CLINICAL]**. A rare
real value outside them, such as a body weight above 400 kg, cannot be entered.

### Sources

| Source | How it is created | Used by trends, BMI and integration |
|---|---|---|
| Self-reported | Typed by the user on the page or through the API | Yes (it is confirmed on entry) |
| Device-imported | A JSON export (`{"device": {"name", "model", "app"}, "readings": [...]}`, at most 200 readings, all validated before any is saved) | Only after the user confirms each reading |
| Clinician-recorded | Not creatable in this release. It needs a verified clinician–patient relationship **[SPEC]** | — |

PreventVital does not verify devices, calibration, cuff size or measurement technique.

## Deterministic calculation: BMI

BMI is weight (kg) divided by height (m) squared, rounded half-up to one decimal place. It is formula version
`bmi-1.0.0`, unit kg/m².

* **Height used.** For each weight, BMI uses the latest height measured on or before it. If there is none, it uses
  the earliest later height.
* **What is stored.** The formula, the version, both inputs with their dates and sources, the days between them,
  whether a self-estimate was used, the calculation time and these limitations:
  * BMI does not measure body fat or show where fat is carried.
  * No category or cut-off is applied, because none is approved. This includes population-specific cut-offs
    **[CLINICAL]**.
  * For children and teenagers BMI needs age- and sex-specific growth references, which PreventVital does not apply.
  * BMI is not meaningful in the usual way during pregnancy.
  * The height may come from a different day.
  * Self-estimates make the result less reliable.
* **Recalculation.** BMI is recalculated whenever a height or weight changes. Calculations that used a deleted value
  are removed.

No other calculation is implemented. Waist-to-height ratio, mean arterial pressure and similar values are
mathematically defined, but they were left out to avoid implying an interpretation.

## Lifestyle (voluntary questionnaires)

Each answer set is stored for one domain and one date, as the user answered it.

| Domain | Questions |
|---|---|
| Physical activity | Moderate minutes per week, vigorous minutes per week, muscle-strengthening days per week, activity types, steps per day, note |
| Sedentary time | Sitting hours per day, screen hours per day, note |
| Sleep | Duration (hours), quality (very good / fairly good / fairly bad / very bad / prefer not to say), note |
| Diet | Eating pattern (vegetarian, eggetarian, non-vegetarian, vegan, other), fruit and vegetable servings per day, fried or packaged snacks per week, sugary drinks per week, adding salt at the table, meals from outside per week, note |
| Tobacco (smoked) | Status (never / former / current / prefer not to say), products (cigarette, bidi, hookah, cigar, e-cigarette, other), amount per day, quit year |
| Smokeless tobacco | Status, products (gutkha, khaini, paan with tobacco, zarda, mawa, mishri, snuff, other), times per day, quit year |
| Alcohol | Status, drinking days per week, drinks per drinking day (as the user counts a drink; never converted to standard units) |
| Stress | Self-described level (none, low, moderate, high, very high, prefer not to say), main sources, note |

### Consistency checks

These checks are logical, not clinical:

* Amounts and a quit year cannot be given with a status of "never" or "prefer not to say".
* A quit year cannot be given with current use.

### What is not done

* No lifestyle score.
* No "healthy" or "unhealthy" label.
* No inference of a disease, addiction or mental-health condition.
* No recommendation.

Smokeless tobacco is recorded separately from smoking because it is common in India. The published WHO risk models
use smoking status only (see `CVD_INPUT_READINESS.md`).

## Medical history (optional, separate consent)

| Category | Fields |
|---|---|
| Condition | Name, diagnosed by a clinician (yes / no / unsure), year, current / past / unsure, note |
| Cardiovascular history | Same fields as Condition |
| Hypertension | Same fields as Condition, without the name |
| Diabetes | Same fields as Condition, without the name, plus type (type 1, type 2, gestational, other, unsure) |
| Medication | Name, reason, prescribed by a clinician, still taking, note. **No dose is collected.** PreventVital never advises starting, stopping or changing a medicine |
| Previous cardiac event | Type (heart attack, cardiac arrest, stroke, TIA, heart-failure admission, heart-rhythm problem, stent or bypass, other), year, note |
| Allergy | Substance, reaction, severity as the user describes it, note |

* **Nothing to report.** For any category the user can record "nothing to report". This is stored as an explicit
  user answer. It is different from not answering, and different from a verified absence.
* **Labelling.** Every entry is labelled user-reported and not verified. PreventVital does not confirm diagnoses.

## Family history (optional, separate consent)

* **Who.** The relationship is a category only: parent, sibling, child, maternal or paternal grandparent, aunt or
  uncle, or other. There is no name field, and unknown fields are refused.
* **Condition.** Coronary heart disease or heart attack, stroke, sudden cardiac death, inherited heart condition, high
  blood pressure, diabetes, high cholesterol, kidney disease, cancer, or other (described in a short text field).
* **Other fields.** Age at onset, whether a clinician diagnosed it, and a note.
* **Premature cardiovascular disease.** The user answers one direct question: "Has a parent, brother or sister been
  told by a doctor that they had heart disease or a stroke at a young age?" (yes / no / unsure / prefer not to say).
  * PreventVital does **not** decide what counts as "premature". Published definitions use sex-specific age cut-offs.
    No cut-off is applied to the recorded ages **[CLINICAL]**.

## Goals

Goals are user-defined. Each has:

* a title;
* a category;
* an optional tracked metric with the user's own target and a direction (at least / at most);
* a status;
* check-ins with the user's own assessment.

Metrics that can be tracked:

* weight;
* waist;
* sleep duration;
* moderate or vigorous minutes per week;
* steps per day;
* sitting hours;
* readings logged per week.

Targets for blood pressure, heart rate and oxygen saturation are **not offered**: treatment targets are a decision for
the user's clinician.

Progress is a comparison with the user's own target. It is labelled "Reaching a target you set is not a medical
assessment."

## Retention, deletion and security

* **Encryption.** All values are encrypted at rest (Fernet, AES-128-CBC + HMAC-SHA256) and included in key rotation.
* **Access.** Every record is owner-isolated and every action is audited. Audit events hold ids, kinds and counts
  only. Logs hold no values or notes (tested).
* **Deletion.**
  * The user can delete any single entry.
  * Deleting a measurement removes its corrections and any BMI that used it.
  * Withdrawing a purpose deletes everything that purpose covered.
  * Account erasure deletes everything.
* **Not reviewed.** How long audit and consent records are kept after erasure is a [LEGAL] decision, already
  documented in `docs/security/DATA_PRIVACY.md`. These measures have not been independently reviewed, and no claim
  of DPDP compliance is made.

## Clinical dependencies (not done in this PR)

| Item | Needed before use |
|---|---|
| Any classification of BP, heart rate, SpO2, temperature or BMI | Approved, sourced thresholds through the existing clinical rule governance **[CLINICAL]** |
| Alerting on dangerous numeric values (for example a very low SpO2) | Clinically approved criteria and an escalation pathway. Until then only free-text emergency detection applies **[CLINICAL]** |
| Using vital signs in Vital Score, risk or program configurations | Configuration-schema extension plus approval of each configuration **[CLINICAL]** |
| "Premature" family history definition | An approved definition **[CLINICAL]** |
| Clinician-recorded measurements | A care-relationship model and clinician identity verification **[SPEC]** |
| Device integrations | Vendor agreements, device validation and data-sharing terms **[SPEC] [LEGAL]** |
| Translated forms and notices | Translation and review **[SPEC]** |
