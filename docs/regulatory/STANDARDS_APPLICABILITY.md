# Standards and reporting frameworks — applicability (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[LEGAL]**.

> PreventVital claims **conformity with none** of the standards below and holds **no certification**. Standards
> texts (ISO, IEC) are copyrighted and were not obtained; the descriptions are high-level summaries of their
> purpose only. Using a standard's structure is not conformity with it.

> **Newer gap assessment:** [Phase 16](phase16/STANDARDS_GAP.md), 2026-12-25; sources read since then: [Indian rules](phase16/INDIAN_REQUIREMENTS.md).

## 1. Quality and lifecycle standards

| Standard | Purpose | Applicability (preliminary) | What exists today [VERIFIED] | Gap |
|---|---|---|---|---|
| ISO 13485 (medical device QMS) | Quality management for device manufacturers | Applies if any function is a regulated device | Lightweight QMS plan (`docs/quality/QUALITY_MANAGEMENT_PLAN.md`), document control via git, traceability, change control | Formal QMS, audits, supplier control, management review |
| IEC 62304 (medical device software lifecycle) | Software development and maintenance processes, safety classes | Same | Requirements → implementation → test traceability (`REQUIREMENTS_TRACEABILITY.md`), CI, change control with regression evidence, SOUP list (dependencies in `requirements*.txt` with audit) | Software safety classification, architecture docs to IEC level, formal problem resolution |
| ISO 14971 (risk management) | Hazard identification, risk estimation and control | Same; good practice regardless | Hazard register with controls and verification (`docs/safety/HAZARD_REGISTER.md`), safety case draft | Risk estimation, acceptability criteria, residual-risk evaluation by a qualified person |
| IEC 62366-1 (usability engineering) | Use-related risk, formative and summative evaluation | Same | Usability protocols P-03 – P-05 | Any study |
| IEC 82304-1 (health software product safety) | Product-level requirements for health software | Possibly, even for non-device health apps | Intended-use spec, release gates | Assessment |
| ISO/IEC 27001 | Information security management | Good practice | Security validation plan, scans | ISMS |

## 2. Reporting frameworks for AI evaluation [VERIFIED citations where marked]

| Framework | Use in PreventVital | Citation |
|---|---|---|
| TRIPOD+AI | Reporting any prediction model (CVD risk, risk rules) | Collins GS et al., *BMJ* 2024; PMID 38626948 [VERIFIED] |
| PROBAST+AI | Risk-of-bias appraisal of candidate models | Citation not verified in this phase **[PENDING]** |
| DECIDE-AI | Early live clinical evaluation of decision support | Vasey B et al., *Nat Med* 2022; PMID 35585198 [VERIFIED] |
| SPIRIT-AI | Trial protocols (P-08) | *Nat Med* 2020; PMID 32908284 [VERIFIED] |
| CONSORT-AI | Trial reports (P-08) | *Nat Med* 2020; PMID 32908283 [VERIFIED] |
| STARD-AI | Diagnostic-accuracy reports (P-01, P-06) | Citation not verified in this phase **[PENDING]** |
| IMDRF SaMD documents | Risk categorisation and clinical evaluation of SaMD | IMDRF website not consulted **[PENDING]** |
| ICMR ethical guidelines; ICMR guidance on AI in healthcare | Ethics and responsible-AI principles for Indian studies | ICMR site blocked from the environment **[PENDING]** |

## 3. Data protection and interoperability

| Item | Applicability | Status |
|---|---|---|
| Digital Personal Data Protection Act 2023 (and Rules when in force) | Applies: PreventVital processes personal data, including health data | PIA draft (`docs/security/PRIVACY_IMPACT_ASSESSMENT.md`); no compliance claim **[LEGAL]** |
| HL7 FHIR R4 | Future interoperability | Architecture only (`docs/architecture/PHASE9B_CLINICAL_VALIDATION.md` §6) |
| ABDM (Ayushman Bharat Digital Mission) | Future linking of health records | Architecture only; no integration, no ABHA handling |
| LOINC / SNOMED CT | Lab and condition coding | Phase 20: LOINC candidate mappings recorded as **unverified** and not used in exchange or decisions (`docs/standards/LOINC_MAPPING.md`); SNOMED CT **blocked** pending licence evidence (`docs/standards/SNOMED_LICENSING.md`) **[LEGAL]** |
| UCUM / HL7 FHIR R4 | Units; data exchange | Phase 20: versioned UCUM-based unit registry checked against the UCUM essence file; FHIR R4 (4.0.1) prototype on synthetic data only, no conformance claimed (`docs/standards/FHIR_INTEROPERABILITY.md`) |
