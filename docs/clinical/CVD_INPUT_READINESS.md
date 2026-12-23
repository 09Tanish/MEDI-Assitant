# Cardiovascular risk assessment: input readiness (PR 9)

**No cardiovascular risk calculator is implemented or activated.**

This document lists the inputs that the published WHO cardiovascular risk models use, how PreventVital can now hold
each one, and what still blocks a clinically approved assessment. `GET /api/v1/health/cvd-input-readiness` reports
which inputs a user has recorded. Its `risk_estimate` is always `null`.

## Source

* **Publication.** WHO CVD Risk Chart Working Group, "World Health Organization cardiovascular disease risk charts:
  revised models to estimate risk in 21 global regions", *Lancet Global Health* 2019.
* **Location in the knowledge base.** Evidence id `pubmed_31488387`. The full text is in
  `knowledge/corpus/risk_models/`, licensed CC BY.
* **What the source states.**
  * There are two model types:
    * a **laboratory-based** model, using age, smoking status, systolic blood pressure, history of diabetes and total
      cholesterol;
    * a **non-laboratory-based** model, using age, smoking status, systolic blood pressure and BMI.
  * The models are sex-specific.
  * They were derived in participants **aged 40–80 years without a known baseline history of cardiovascular
    disease**.
  * They were recalibrated to 21 global regions, including South Asia.
* **Not available to PreventVital.**
  * The regional coefficients and the WHO/ISH South-East Asia chart PDF are not in the repository. The chart PDF is
    recorded as blocked (WHO copyright) in `docs/research/CVD_RISK_MODELS.md`.
  * Validation of the models in Indian cohorts is a separate clinical question **[CLINICAL]**.

## Input mapping

| Model input | PreventVital source | Status after PR 9 | Gaps |
|---|---|---|---|
| Age | `UserProfile.health_data.age` (PR 1 profile, self-reported) | Available if entered | Self-reported. No date of birth is stored, so age is not updated over time **[SPEC]** |
| Age, since audit package 3 | the same field with `age_recorded_on` | Available for 365 days after it was given | Replaces "age is not updated over time" above: an older age, or one without a date, is not used until the person gives it again |
| Sex | `UserProfile.health_data.sex` (self-reported) | Available if entered | The models are sex-specific. How non-binary or unspecified answers would be handled is undecided **[CLINICAL]** |
| Smoking status | `health_lifestyle_records` domain `tobacco`, field `status` (never / former / current / prefer not to say) | Recordable | The model definition of "current smoker" (for example, how recently someone quit) is not mapped **[CLINICAL]**. Smokeless tobacco is recorded separately and is not a model input |
| Systolic blood pressure | `health_observations` kind `blood_pressure` | Recordable, with method, position, rest time and source | Which readings to use (single reading, mean of several, home versus clinic) is not decided **[CLINICAL]**. Self-reported home readings are not clinic measurements |
| History of diabetes | `health_history_entries` category `diabetes` (user-reported, with "diagnosed by a clinician"), or an explicit "nothing to report" | Recordable | User-reported, not verified. Whether lab results (for example HbA1c) could stand in needs an approved rule **[CLINICAL]** |
| Total cholesterol | Confirmed lab results (PR 2, test id `cholesterol_total`, LOINC 2093-3) | Available if a confirmed lab report contains it and lab consent is given | Unit handling exists. A recency rule is not defined **[CLINICAL]** |
| BMI | `health_calculations` kind `bmi` (formula `bmi-1.0.0`) | Calculated from recorded height and weight | Self-estimated inputs are flagged. The height and weight may come from different days |

### Applicability notes the readiness view shows

These are facts about the models, not an assessment of the user:

* The models were derived in people without known cardiovascular disease. If the user has reported cardiovascular
  history or a previous cardiac event, the view says so.
* Self-reported values are not clinically verified.
* Smokeless tobacco is recorded but is not a model input.

The readiness view **does not decide** whether the models apply to a user. It does not check age against 40–80,
because applying an eligibility rule is a clinical decision **[CLINICAL]**.

## Interface a future, approved implementation would use

```text
integration.engine_inputs(session, cfg, user_id,
    ClinicalRequest("who_cvd_south_asia", configuration_id=<id>, configuration_version=n, configuration_checksum=<sha256>),
    ["vital.systolic_bp", "derived.bmi", "lifestyle.tobacco_status", "history.diabetes", "history.cardiovascular",
     "history.cardiac_event"],
    as_of=...)
```

* Today the call is always refused (`capability_not_implemented`). Since Phase 10 the caller cannot assert approval:
  the server resolves the named configuration in the consumer's own registry and verifies approval, integrity, the
  active version, the checksum, release gates and the inputs the configuration declares
  (`docs/security/VITA_CONTEXT_AUTHORIZATION.md`). Production is read from server configuration, not from the caller.
* Each input comes back as `available` (with value, unit, timestamp, source kind, method and verification flag) or as
  `missing`, `no_consent`, `pending_confirmation_only`, `declined`, `unsure`, `reported_present` or
  `reported_absent`.
* The caller must not replace a missing input with a default.
* Age, sex and cholesterol come from the existing profile and lab services, not from this interface.

## What is required before any risk estimate is shown

1. **Model source.** A licensed source of the South Asia regional model (coefficients or chart values), recorded in
   the evidence register with checksums **[LEGAL] [CLINICAL]**.
2. **Clinical decisions.** A clinician decides:
   * the input definitions: current smoking, which BP readings, diabetes history, cholesterol recency;
   * the applicable population: age range, people with known CVD, pregnancy;
   * how missing inputs are handled. Missing inputs must result in no estimate.
3. **Governance.** A versioned configuration through the existing clinical rule governance: draft, then review by a
   clinician who is not the submitter, with an attestation, then approved. Synthetic demonstration configurations
   are never used in production.
4. **Presentation and action.** A decision on how a risk category is presented and what follows from it: counselling,
   referral, or nothing. The output must not be presented as a diagnosis and must not claim to predict cardiac arrest
   **[CLINICAL]**.
5. **Validation.**
   * Reproduce published worked examples, or chart cells, exactly.
   * Test against synthetic profiles.
   * Review local validity in Indian populations **[CLINICAL]**.
6. **Privacy.** Consent wording that covers risk estimation **[LEGAL]**. Either `health_tracking` is updated or a new
   purpose is added.

Until all six are complete, PreventVital shows only which inputs have been recorded.

## Accepted input values (audit package 3)

Every cardiovascular model checks its inputs against one table, `preventvital/cardio/limits.py`. A value outside it is refused and
never changed. Blood pressure, BMI and total cholesterol follow the Globorisk package, the Framingham ages (30 to 74) the abstract of
the 2008 paper (PMID 18212285). The other limits are the developer's proposal and need a clinician **[CLINICAL]**. A range cannot find
a wrong unit when the number stays inside it.
