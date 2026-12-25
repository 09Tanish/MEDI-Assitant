# Cardiovascular and preventive health validation protocol (CV-07, P-07, P-08)

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Joins the existing plans: [cohort protocol](../CVD_CLINICAL_VALIDATION_PROTOCOL.md), [models](../CVD_MODEL_VALIDATION_PLAN.md),
[Vital Score](../VITAL_SCORE_VALIDATION_PLAN.md), [programs](../PREVENTIVE_PROGRAM_VALIDATION.md). **No score, risk or program is active in
production, and nothing here activates one.** Prediction of cardiac arrest stays prohibited and is not studied.

## 1. The first question is whether, not how

For each of the 19 methods and 3 engines the committee first answers: *is this needed for the first release?* (form `methods.csv`). "No" ends the work on it.
A "yes" needs a clinical owner, a sentence saying what the person does with the result, and a decision which of 23 health inputs it may read and how old they may be.
**Without "yes" no data are requested.**

## 2. What must be shown

| Function | Kind of evidence | Not enough |
|---|---|---|
| Cardiovascular models | Correct arithmetic; external validation in Indian adults; benefit for a decision | Reference tests (done); studies from other countries |
| Vital Score as a **measure** of heart health (option A) | Two clinicians accept each part and its weight; related to known measures as expected; stable when repeated; understood (P-04) | A plausible number |
| Vital Score as a **forecast** (option B) | Everything asked of a risk model | Option A |
| Risk Insights (rules) | Each rule from an approved guideline; same result as two clinicians; then share of true and false notices in a cohort | Synthetic cases |
| Preventive Programs | Rule equals the program's text; clinicians agree that it suits; people benefit | Synthetic cases |

## 3. P-07 Models in Indian adults

Population, outcome, handling of missing data and competing deaths: [cohort protocol](../CVD_CLINICAL_VALIDATION_PROTOCOL.md). Added here:

| Measure | Pass (proposed; statistician and cardiologist decide) |
|---|---|
| Observed to expected events | Whole 95% range between 0.80 and 1.25, for women and men each |
| Calibration slope | Range includes 1 and lies between 0.8 and 1.2 |
| Calibration curve | Shown with its band; no systematic error near the limits where a decision changes |
| Discrimination (Harrell's C) | Reported with range; compared with age and sex alone. **No fixed pass mark:** a good C does not repair poor calibration |
| Benefit for decisions | Better than "treat all" and "treat none" at limits the committee sets beforehand |
| Groups | Sex, age band, region, town and country, diabetes, smokeless tobacco, income group: each reported; any with observed/expected outside 0.67 to 1.5 is shut out of use |
| Illogical results | A worse value giving a lower risk: 756 of 16,416 comparisons of the 2013 equations and 61 of 1,260 of Globorisk. Accepted with wording, limited, or withheld |

**Size.** The arithmetic example of the cohort protocol gives about 1,010 people with 91 events for observed/expected alone, with a range of ±20%. For the narrower
question "between 0.80 and 1.25" in women *and* men it is at least twice that; the statistician computes slope, C and groups by the
method of Riley, and the largest number counts. Ten-year outcomes cannot be collected inside a project of normal length: **an existing cohort is needed.**

**Bias.** For each group: who is missing from the cohort, how blood pressure was measured, treatment begun during follow-up, causes of death by
verbal autopsy, inputs that people report themselves. PROBAST+AI by two persons alone. A model corrected with these data is a new model and
needs other data.

## 4. Risk Insights and Preventive Programs without a cohort first

1. **Rule card** for each rule: guideline, page, population, exclusions, unit, age of the value, action, owner. Two clinicians approve it.
2. **Cases:** at least 200 written by clinicians outside the project (proposed), at least 20 for each rule, half of them just beside a limit; each exclusion
   at least 5 times.
3. Two clinicians decide each case alone from the rule card, then the software. Pass (proposed): the software agrees with the settled decision in
   every case with an exclusion, and in at least 189 of 200 overall. Each difference is explained.
4. **Eligibility:** adults only; pregnancy, known heart disease, cancer treatment, kidney failure and end-of-life care lead to "ask your doctor",
   not to a program, unless the card says otherwise. **Missing answer = no result**, never "no".
5. **Use:** a study with people belongs to Phase 15.

## 5. Showing uncertainty

Tested in P-04 before any release: frequency in words and numbers ("about 8 of 100 people like you"), the range, missing inputs, "made from data
of other countries" where true, and what it does **not** say. A person who has symptoms gets emergency or doctor advice, never a score.

## 6. Stop

Unapproved configuration found active; outcome data opened before the equations were locked; a limit changed after data were seen: the study ends and its result is not
used for approval.
