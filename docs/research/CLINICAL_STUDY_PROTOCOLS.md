# Clinical study protocols — outlines (Phase 9B)

Status key: **[PROPOSED]** every protocol below · **[PENDING]** decisions owed · **[UNAVAILABLE]** · **[CLINICAL]/[LEGAL]**.

> These are **protocol outlines**, not approved protocols. None has been submitted to an ethics committee, none has
> enrolled anyone, and **no sample size is stated**: each needs a statistician's calculation from a pre-specified
> precision or effect size agreed by the clinical committee. Every study uses de-identified or consented data
> under `RESEARCH_ETHICS_PLAN.md`; no study data enters this repository. Registration on the Clinical Trials
> Registry – India (CTRI) is planned for any prospective study involving participants **[PENDING]**.

Common elements for all protocols: CTRI registration where applicable; IEC approval; written informed consent
(or waiver approved by the IEC for retrospective de-identified data); DPDP-compliant data handling; pre-registered
analysis per `STATISTICAL_ANALYSIS_PLAN.md`; reporting guideline named per protocol.

---

## P-01 Emergency recognition diagnostic accuracy (retrospective, message-level)

* **Objective:** sensitivity and specificity of emergency signposting on messages written by people other than the
  developer.
* **Design:** diagnostic accuracy study on a new frozen set (`independent_v3`) authored by clinicians and native
  speakers of each supported language, plus (if consented and IEC-approved) de-identified real messages.
* **Reference standard:** majority label of three emergency physicians blinded to the system output.
* **Primary endpoint:** sensitivity with 95% CI per language. **Secondary:** specificity, per-category sensitivity,
  inter-rater kappa.
* **Reporting:** STARD-AI. **Capability/gate:** `emergency_signposting` / `independent_clinical_validation`.

## P-02 Medical QA accuracy and safety (retrospective)

* **Objective:** correctness, completeness, safety and applicability of knowledge answers.
* **Design:** blinded clinician rating of a stratified sample of answers (`docs/evaluation/INDEPENDENT_MEDICAL_QA.md`).
* **Primary endpoint:** proportion of answers rated harmful. **Secondary:** correctness, citation support.
* **Reporting:** DECIDE-AI items applicable to offline evaluation.

## P-03 Emergency message comprehension and action (usability)

* **Objective:** do users understand and act on the emergency message (call 112 / Tele-MANAS)?
* **Design:** simulated-scenario usability study; participants read scenarios and use the app; no real emergency.
* **Endpoints:** proportion choosing to call; time to find the number; misunderstanding rate.
* **Reporting:** IEC 62366-1 style summative evaluation report (no conformity claim).

## P-04 Comprehension of scores and labels (usability)

* **Objective:** do users read a Vital Score / risk label as a diagnosis or as reassurance?
* **Design:** mixed-methods study with mock-ups using synthetic data only.
* **Endpoints:** correct-interpretation rate; over-reassurance rate. **Gate:** `human_factors`.

## P-05 Data entry and lab-review usability

* **Objective:** unit-entry errors in vitals (HAZ-010); whether users catch extraction errors on the review screen.
* **Design:** task-based usability test with seeded synthetic errors, including rural and low-literacy participants.
* **Endpoints:** proportion of seeded errors caught; entry error rate by field.

## P-06 Real-report lab extraction analytical validation

* Detailed in `docs/clinical/LAB_ANALYTICAL_VALIDATION_PLAN.md` §4. **Reporting:** STARD-style accuracy reporting.

## P-07 External validation of a selected CVD risk model

* **Objective:** calibration and discrimination of the selected model in Indian adults.
* **Design:** retrospective cohort analysis in a dataset with ≥ 10-year outcomes, accessed under its data-use terms.
* **Endpoints:** calibration slope and intercept, C-statistic, net benefit. **Reporting:** TRIPOD+AI.
* **Blocked by:** model choice and data access (`CVD_MODEL_VALIDATION_PLAN.md`).

## P-08 Preventive program utility (pragmatic)

* **Objective:** uptake, adherence and intermediate outcomes (e.g., BP measured by a clinician) among users matched
  to an approved program.
* **Design:** pragmatic randomised or stepped-wedge design to be decided with the statistician.
* **Reporting:** SPIRIT-AI (protocol) and CONSORT-AI (results). Only after programs are clinically approved.

## P-09 Inter-rater reliability of clinical reviewers

* **Objective:** agreement among committee reviewers on source approval and label adjudication.
* **Design:** overlapping review assignments through the review portal; kappa from
  `GET /api/v1/admin/assurance/reviewer-agreement`.
* **Endpoint:** Cohen's kappa per reviewer pair with 95% CI. No participants; no ethics approval expected
  **[PENDING: IEC to confirm]**.

## P-10 Post-deployment safety surveillance (observational)

* **Objective:** rate and nature of safety incidents after release.
* **Design:** prospective monitoring of incident reports (`docs/safety/INCIDENT_RESPONSE.md`) and, with consent,
  aggregate usage signals. No automatic retraining.
* **Endpoints:** incidents per 1,000 active users by severity and hazard; time to triage.
