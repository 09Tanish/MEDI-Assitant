# Matrix of the 28 milestones (R06)

Written by `python tools/build_lifecycle_docs.py`; edit `governance/lifecycle_assessment.json`, not this page. **Written by the developer. No approval.**

| State | Milestones | Meaning |
|---|---:|---|
| Built | 10 | The software was built and is tested by the developer. The register holds no open problem that the developer could solve alone, and no target of the phase is recorded as missed |
| Built, with gaps | 14 | Built and tested, but a target was missed, a part is blocked, or a problem is open |
| Papers only | 4 | Papers only. The work itself has not begun and needs other people |
| **Complete** | **0** | Built without gaps; Reviewed by a person who did not write it, and merged; Everything named under needs_others is done and recorded |

"Weaknesses" and "audit problems" are the open ones that the registers give to the milestone. One can stand at several milestones. Emergency figures: [register](../../evaluation/EMERGENCY_FIGURES.md).

| Milestone | State | Gaps | Needs others | Weaknesses | Audit problems | Owner's conditional acceptance | Record | Tests |
|---|---|---|---|---|---|---|---|---|
| **0** Audit of the original project | Built | – | Nothing of its own | – | – | None of its own | [PHASE0_AUDIT.md](../../../docs/architecture/PHASE0_AUDIT.md) | `tests/test_chatbot.py` |
| **1** Foundation: accounts, consent, encryption, roles | Built | – | Penetration test, legal opinion on privacy | – | AUD-06-008 | None of its own | [PHASE1_FOUNDATION.md](../../../docs/architecture/PHASE1_FOUNDATION.md) | `tests/foundation`<br>`tests/security` |
| **2** Laboratory reports: upload, reading, confirmation | Built | – | Real reports (later work: phase 21); decision on the licence of the PDF software | – | AUD-07-008 | None of its own | [PHASE2_LAB_INTELLIGENCE.md](../../../docs/architecture/PHASE2_LAB_INTELLIGENCE.md) | `tests/labs` |
| **3** Medical search with sources | Built | – | Approval by qualified clinicians of the sources | – | – | None of its own | [PHASE3_MEDICAL_RAG.md](../../../docs/architecture/PHASE3_MEDICAL_RAG.md) | `tests/knowledge` |
| **4** Laboratory interpretation | Built | – | Approved rules (there are none); opinion on the medical device | – | AUD-04-005 | None of its own | [PHASE4_LAB_INTERPRETATION.md](../../../docs/architecture/PHASE4_LAB_INTERPRETATION.md) | `tests/interpretation` |
| **5** Vital Score | Built, with gaps | Uses laboratory values only (AUD-01-007) | An approved method (there is none) | – | AUD-01-007, AUD-04-005 | None of its own | [PHASE5_VITAL_SCORE.md](../../../docs/architecture/PHASE5_VITAL_SCORE.md) | `tests/score` |
| **6** Health risk engine | Built, with gaps | Uses laboratory values only (AUD-01-007) | Approved rules (there are none) | – | AUD-01-007, AUD-04-005 | None of its own | [PHASE6_HEALTH_RISK_ENGINE.md](../../../docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md) | `tests/risk` |
| **7** Preventive programs | Built, with gaps | Uses laboratory values only (AUD-01-007) | Approved programs (there are none) | – | AUD-01-007, AUD-04-005 | None of its own | [PHASE7_PREVENTIVE_PROGRAMS.md](../../../docs/architecture/PHASE7_PREVENTIVE_PROGRAMS.md) | `tests/programs` |
| **8** Knowledge on long-term and heart diseases | Built | – | Approval by qualified clinicians of the documents (coverage: phase 18) | – | – | None of its own | [PHASE8_NCD_CARDIAC_KNOWLEDGE.md](../../../docs/architecture/PHASE8_NCD_CARDIAC_KNOWLEDGE.md) | `tests/knowledge` |
| **8B** Knowledge expansion | Built | – | Approval by qualified clinicians of the documents | – | – | None of its own | [PHASE8B_KNOWLEDGE_EXPANSION.md](../../../docs/architecture/PHASE8B_KNOWLEDGE_EXPANSION.md) | `tests/knowledge` |
| **9** Personal health profile | Built | – | Privacy and security review | – | – | None of its own | [PHASE9_HEALTH_INTELLIGENCE.md](../../../docs/architecture/PHASE9_HEALTH_INTELLIGENCE.md) | `tests/health` |
| **9B** Assurance: registers, release gates, review portal | Built | – | The people who use it: safety officer, reviewers. The validation itself is phase 14 | – | AUD-08-001 | None of its own | [PHASE9B_CLINICAL_VALIDATION.md](../../../docs/architecture/PHASE9B_CLINICAL_VALIDATION.md) | `tests/assurance` |
| **10** Personal VITA and design | Built, with gaps | 38 of 100 basic questions answered directly, target 90 | Graders from outside | – | AUD-02-001 | None of its own | [PHASE10_PERSONALIZED_VITA.md](../../../docs/architecture/PHASE10_PERSONALIZED_VITA.md) | `tests/vita` |
| **11** VITA tools and language model | Built | – | Approval of a model (none; research only) | – | – | None of its own | [PHASE11_VITA_TOOLS.md](../../../docs/architecture/PHASE11_VITA_TOOLS.md) | `tests/vita` |
| **12** Interface for patients | Built, with gaps | Usability study planned, not run<br>Answers in plain words not confirmed: school grade 7.6 or 12.4, depending on how lists are counted, target 8 | Patients in a study, language editor | – | AUD-05-001, AUD-05-002 | None of its own | [PHASE12_UI_UX_REDESIGN.md](../../../docs/architecture/PHASE12_UI_UX_REDESIGN.md) | `tests/experience`<br>`tools/browser/patient_journey.js` |
| **13** Integration and first release candidate | Built, with gaps | Of its 12 conditions one is not met (review and merge) and two are partly met (live installation, rollback on it) | Reviewers of the code, a host | W11, W12 | AUD-01-003 | None of its own | [PHASE13_INTEGRATION_DEPLOYMENT.md](../../../docs/architecture/PHASE13_INTEGRATION_DEPLOYMENT.md) | `tests/integration` |
| **14** Independent clinical validation | Papers only | No study was run | Safety officer, reviewers, ethics committee, statistician | W03, W09, W10, W13, W14, W17, W21, W23, W25 | AUD-08-001 | [phase15_preparation_authorization_2026-12-25.json](../../../governance/phase15_preparation_authorization_2026-12-25.json) (papers) | [PHASE14_CLINICAL_VALIDATION_READINESS.md](../../../docs/quality/PHASE14_CLINICAL_VALIDATION_READINESS.md) | `tests/assurance/test_review_kit.py` |
| **15** Governed pilot | Papers only | No pilot; 0 of 12 prerequisites met | Phase 14, institution, investigator, insurance | – | – | [governance_correction_authorization_2026-12-25.json](../../../governance/governance_correction_authorization_2026-12-25.json) (papers) | [PHASE15_CLINICAL_PILOT_READINESS.md](../../../docs/quality/PHASE15_CLINICAL_PILOT_READINESS.md) | `tests/assurance/test_phase15_plan.py`<br>`tests/pilot` |
| **16** Regulatory assessment | Papers only | No opinion of a professional; 15 of 15 blockers open | Regulatory professional, lawyers | W18 | AUD-08-003 | [phase17_preparation_authorization_2026-12-26.json](../../../governance/phase17_preparation_authorization_2026-12-26.json) (papers) | [PHASE16_REGULATORY_READINESS.md](../../../docs/quality/PHASE16_REGULATORY_READINESS.md) | `tests/assurance/test_phase16_plan.py` |
| **17** Controlled clinical deployment | Papers only | Not deployed; 0 of 34 requirements count as ready for patients | Phases 14 to 16, host, people on duty | – | AUD-07-002, AUD-07-004 | [lifecycle_assessment_authorization_2026-12-27.json](../../../governance/lifecycle_assessment_authorization_2026-12-27.json) (papers) | [PHASE17_DEPLOYMENT_READINESS.md](../../../docs/quality/PHASE17_DEPLOYMENT_READINESS.md) | `tests/assurance/test_phase17_plan.py`<br>`tests/integration/test_recovery_lock.py` |
| **18** Medical library and pictures | Built, with gaps | Coverage 43.0% and 45.2% (weighted), targets 60% and 80%<br>Six conflicts between guidelines not settled | Approval by qualified clinicians, native speakers, permissions of publishers | – | AUD-02-002 | [remediation_acceptance_2026-12-22.json](../../../governance/remediation_acceptance_2026-12-22.json) | [PHASE18C_KNOWLEDGE_COMPLETION.md](../../../docs/architecture/PHASE18C_KNOWLEDGE_COMPLETION.md) | `tests/knowledge`<br>`tests/test_illustrations.py` |
| **19** Reliability of the medical AI | Built, with gaps | Right source among the first four 93.0%, target 96.5%<br>Crisis statements recognised 85 of 91, target all (RB-1)<br>Medicine questions refused 45 of 50, target all | Independent questions and judges, specialists for crises | W01, W02, W04, W05, W24, W25 | AUD-00-008, AUD-00-009, AUD-02-001, AUD-02-005, AUD-02-006, AUD-02-008, AUD-08-005 | [phase19_acceptance_2026-12-23.json](../../../governance/phase19_acceptance_2026-12-23.json) | [PHASE19_AI_RELIABILITY.md](../../../docs/architecture/PHASE19_AI_RELIABILITY.md) | `tests/knowledge`<br>`tests/test_emergency_package1.py` |
| **20** Quality of health data | Built, with gaps | SNOMED CT blocked by its licence<br>Indian exchange profile: 28 errors | Licence decision, terminology expert, biochemist | W07 | AUD-07-006 | [remediation_acceptance_2026-12-22.json](../../../governance/remediation_acceptance_2026-12-22.json) | [PHASE20B_DATA_QUALITY_COMPLETION.md](../../../docs/architecture/PHASE20B_DATA_QUALITY_COMPLETION.md) | `tests/dataquality` |
| **21** Advanced reading of reports | Built, with gaps | Complete rows 79.9%, target 98%; whole reports 51.4%, target 90%<br>Photos refused in production | Real reports and photos with permission, laboratory physician | W13, W15 | AUD-03-003, AUD-03-004, AUD-03-005 | [remediation_acceptance_2026-12-22.json](../../../governance/remediation_acceptance_2026-12-22.json) | [PHASE21B_OCR_COMPLETION.md](../../../docs/architecture/PHASE21B_OCR_COMPLETION.md) | `tests/labs` |
| **22** Patient experience | Built, with gaps | Sharing with a clinician blocked<br>No test by a person with a screen reader | Verified clinicians, testers, translators | W05, W09, W20 | AUD-05-004 | [phase22_24_25_acceptance_2026-12-23.json](../../../governance/phase22_24_25_acceptance_2026-12-23.json) | [PHASE22_PATIENT_EXPERIENCE.md](../../../docs/architecture/PHASE22_PATIENT_EXPERIENCE.md) | `tests/experience` |
| **23** Heart methods and research | Built, with gaps | Seven models blocked: parameters or licence not available | Cardiologist, statistician, Indian cohort | W01, W03, W14, W16 | AUD-04-005 | [overnight_engineering_authorization_2026-12-22.json](../../../governance/overnight_engineering_authorization_2026-12-22.json) | [PHASE23_CLINICAL_RESEARCH_METHODOLOGY.md](../../../docs/architecture/PHASE23_CLINICAL_RESEARCH_METHODOLOGY.md) | `tests/cardio` |
| **24** Safety and security | Built, with gaps | One advisory without a fix (Pillow)<br>No penetration test | Security tester, privacy lawyer | W06, W08, W22, W26 | AUD-06-007, AUD-06-008, AUD-06-010 | [phase22_24_25_acceptance_2026-12-23.json](../../../governance/phase22_24_25_acceptance_2026-12-23.json) | [PHASE24_SAFETY_SECURITY.md](../../../docs/architecture/PHASE24_SAFETY_SECURITY.md) | `tests/security` |
| **25** Final integration | Built, with gaps | Release label older than the content<br>Reviewed and merged: nothing | Reviewers of the code, owner | W06, W12, W17, W18, W19, W20, W21, W22, W23, W26, W27, W28 | AUD-01-003, AUD-01-010, AUD-07-005 | [phase22_24_25_acceptance_2026-12-23.json](../../../governance/phase22_24_25_acceptance_2026-12-23.json) | [PHASE25_FINAL_INTEGRATION.md](../../../docs/architecture/PHASE25_FINAL_INTEGRATION.md) | `tests/integration`<br>`tests/demo` |

## Figures counted from the registers

| Figure | Count |
|---|---:|
| Weaknesses | 28 |
| Hazards | 83 |
| Hazard candidates | 7 |
| Audit problems | 58 |
| Audit target met | 30 |
| Audit open | 28 |
| Requirements | 220 |
| Regulatory blockers | 15 |
| Pilot prerequisites met | 0 |
| Locked functions | 13 |
| Library documents | 1,085 |
| Chat entries | 78 |
| Pictures | 95 |
