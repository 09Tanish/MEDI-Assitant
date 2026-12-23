# Implementation status against the master roadmap

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

The **Master Roadmap is at revision V3.1** (2026-12-18), a controlled improvement update of the frozen V3.0 that preserves every phase, the implementation history, the clinical release gates and the execution sequence. The phases supplied in the specifications are recorded, without additions or
reordering, in `docs/architecture/MASTER_PROJECT_ROADMAP.md` (Phase 13; it supersedes `docs/MASTER_ROADMAP_RECORD.md`). This file only records the implementation status of each delivered phase so reviewers can trace it. It does not change the roadmap's scope,
order or wording.

| Phase | Pull request (stacked) | Status | Main record |
|---|---|---|---|
| 0–1 Foundation | PR 1 | Delivered | `docs/architecture/PHASE0_AUDIT.md`, `PHASE1_FOUNDATION.md` |
| 2 Lab report intelligence | PR 2 | Delivered | `docs/architecture/PHASE2_LAB_INTELLIGENCE.md` |
| 3 Medical RAG | PR 3 | Delivered | `docs/architecture/PHASE3_MEDICAL_RAG.md` |
| 4 Lab interpretation | PR 4 | Delivered (rules require clinical approval) | `docs/architecture/PHASE4_LAB_INTERPRETATION.md` |
| 5 Vital Score | PR 5 | Delivered (no approved configuration) | `docs/architecture/PHASE5_VITAL_SCORE.md` |
| 6 Health risk engine | PR 6 | Delivered (no approved rules) | `docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md` |
| 7 Preventive programs | PR 7 | Delivered (no approved programs) | `docs/architecture/PHASE7_PREVENTIVE_PROGRAMS.md` |
| 8 / 8B Medical knowledge | PR 8 / PR 8B | Delivered | `docs/architecture/PHASE8_NCD_CARDIAC_KNOWLEDGE.md`, `PHASE8B_KNOWLEDGE_EXPANSION.md` |
| 9 Health intelligence | PR 9 | Delivered | `docs/architecture/PHASE9_HEALTH_INTELLIGENCE.md` |
| 9B Clinical validation | PR 9B | Delivered (assurance package; no clinical approvals) | `docs/architecture/PHASE9B_CLINICAL_VALIDATION.md` |
| 10 Personalised VITA and design system | #12 | Delivered | `docs/architecture/PHASE10_PERSONALIZED_VITA.md` |
| 11 VITA backend tools and LLM integration | #13 | Delivered, awaiting review. Tools active; model-assisted answers research-only and not approved | `docs/architecture/PHASE11_VITA_TOOLS.md`, `docs/evaluation/PHASE11_LLM_EVALUATION.md` |
| 12 Patient-friendly UI/UX redesign | #14 | Delivered, awaiting review. No new clinical logic; illustrations not clinically reviewed; usability study defined, not run | `docs/architecture/PHASE12_UI_UX_REDESIGN.md`, `docs/design/` |
| 13 Integration, security, deployment, R1 candidate | #15 (this phase) | Delivered as **conditional** R1 candidate 0.13.0 R1-rc.1; final verification complete (2026-12-17). Not deployed live; no PR reviewed or merged; no clinical approvals | `docs/architecture/PHASE13_INTEGRATION_DEPLOYMENT.md`, `docs/quality/R1_RELEASE_ACCEPTANCE.md` |
| 14–17 Independent clinical research (validation, governed pilot, regulatory assessment, controlled deployment) | — | **Not started.** Needs independent clinicians, ethics and regulatory bodies | `docs/architecture/MASTER_PROJECT_ROADMAP.md` |
| 18 Comprehensive medical knowledge and illustration library | #16, #17 | **Phase 18A** (#16) and **Phase 18B** (#17) delivered and **conditionally accepted for engineering progression** (V3.1 owner instruction), with unresolved requirements W01–W10. **Not clinically complete.** 121 new documents and 86 new illustrations, all pending clinical review; 0 verified reviewers, 353 review tasks pending; coverage 35.3% unweighted, 38.1% weighted (targets 60% / 80% not met). Started under the recorded R1 exception. **Phase 18C completion package** (stacked on #19, 2026-12-20, awaiting review): 155 permitted sources, coverage 43.0% unweighted / 45.2% weighted (targets still not met), scope classifier (dev/validation inappropriate answers 8 → 1), fresh hold-outs, conflict adjudication packages, retraction scheduler (not deployed), snapshot rollback drill; no clinical approvals. **Owner review 2026-12-20: 18C engineering conditionally accepted; Phase 18 NOT complete** (coverage, unsupported answers, multilingual, independent evaluation and clinical approval outstanding; `governance/phase18_acceptance.json`, W24, W25). The combined acceptance gate remains mandatory | `docs/architecture/PHASE18_MEDICAL_KNOWLEDGE_COMPLETION.md`, `docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md`, `docs/architecture/PHASE18C_KNOWLEDGE_COMPLETION.md`, `docs/quality/WEAKNESS_REMEDIATION_REGISTER.md` |
| 20 Health Data Quality Engine | #18 (stacked on #17) | **Engineering delivered, awaiting review.** Validation statuses, normalised view preserving originals, versioned UCUM registry, unverified LOINC candidates, provenance, duplicates/conflicts with patient review, missing states, compatibility, freshness, corrections, readiness, synthetic FHIR R4 prototype, dashboard. DQ-15 SNOMED CT **blocked** (licence unverified, W07 in progress). Frozen synthetic benchmark (118 cases). Not clinically validated; no clinical approvals | `docs/architecture/PHASE20_HEALTH_DATA_QUALITY.md`, `docs/evaluation/PHASE20_DATA_QUALITY_EVALUATION.md` |
| 20B Data-quality completion | #21 (stacked on #20) | **Conditionally accepted for engineering progression** (owner, 2026-12-22; combined record). Not complete. Implemented:
  - LOINC 2.83 release check of all 13 mappings, with the LDL correction;
  - cited analyte conversions (annotate-only);
  - LOINC-driven method requirements;
  - freshness research with no limits approved;
  - v2 regression set and fresh frozen evaluation;
  - official HL7 validator: R4 core 0 errors, ABDM 28 errors (not conformant; decision DR-20B-ABDM-1);
  - cross-module readiness verified, programme progress annotated;
  - review-decision race fixed;
  - correction, concurrency and backup/restore verified on PostgreSQL;
  - automated accessibility pass with one focus fix.

  No weakness closed. W15 and W19 are remediated pending verification. W07, W13, W14, W16, W17, W18 and W20 are in progress. **Phase 18 remains not complete** | `docs/architecture/PHASE20B_DATA_QUALITY_COMPLETION.md` |
| 21 Advanced lab document intelligence | #19 (stacked on #18) | **Engineering delivered, awaiting review** (2026-12-18), started on the unreviewed Phase 20 head under the owner's recorded authorization (`docs/quality/R1_BASELINE_DECISION.md` §6). Document classification, recorded preprocessing, table/identity/value extraction without correction or inference, printed methods into Phase 20, field-level mandatory checks, provenance with private source viewing, verification UI, research dashboard. Frozen synthetic benchmark (120 base reports, 486 documents), holdout run once. OCR-04 partially blocked (engines unreachable); OCR-02 photos refused in production (W21); OCR-16 preparation only (W13). Synthetic evidence only (W23); no clinical approvals | `docs/architecture/PHASE21_LAB_DOCUMENT_INTELLIGENCE.md`, `docs/evaluation/PHASE21_OCR_BENCHMARK.md` |
| 21B OCR completion | #22 (stacked on #21) | **Conditionally accepted for engineering progression** (owner, 2026-12-22, combined with 18C and 20B; `governance/remediation_acceptance_2026-12-22.json`). Not complete. Bounded queued extraction worker (W22 remediated pending load test); PaddleOCR PP-OCRv5, docTR and Docling compared on the same data (Surya excluded on licence); PaddleOCR added as an optional local engine, Tesseract stays default; engine-aware mandatory checks; fresh locked v2 hold-out run once (default 0.799 recall / 0.514 whole-report, PaddleOCR 0.905 / 0.710; targets 0.98 / 0.90 not met; 0 wrong without highlight, 12 without mandatory check, duplicate-page cause fixed post-hold-out). Synthetic only; no real reports available (W21, W23, W26); photos still refused in production | `docs/architecture/PHASE21B_OCR_COMPLETION.md`, `docs/evaluation/PHASE21B_OCR_EVALUATION.md` |
| 23 Clinical research and cardiovascular methodology | #23 (stacked on #22) | **Conditionally accepted for engineering progression** (owner, 2026-12-22; `governance/overnight_engineering_authorization_2026-12-22.json`). Not complete. Model registry (16 entries), calculators for Globorisk, PCE, Framingham BMI and LE8, eligibility states, approval gate, review packages for W03, W14 and W16, validation protocol, heart-health panel. **No model, score, conversion or program approved; no estimate shown to users.** | `docs/architecture/PHASE23_CLINICAL_RESEARCH_METHODOLOGY.md` |
| 19 Advanced medical AI reliability | PR 24 | **Conditionally accepted for engineering progression** (owner, 2026-12-23), not complete. Better ranking, question classes, claim checks, clear abstentions and three emergency layers. MiniLM kept after comparing five models. Frozen Hit@4 93.0% (target 96.5% not met); hold-out behaviour 171/183 with 2 of 28 emergencies missed, fixed afterwards. Developer-written evidence only | `docs/architecture/PHASE19_AI_RELIABILITY.md`, `docs/evaluation/PHASE19_EVALUATION.md` |
| 22 Advanced patient experience | #25 (stacked on #24) | **Conditionally accepted for engineering progression** (owner, 2026-12-23), not complete. Body explorer, heart dashboard, report comparison, care notes, PDF export, input readiness, draft Hindi/Telugu menus, staff workspace. No clinical score or risk activated; no illustration or translation approved | `docs/architecture/PHASE22_PATIENT_EXPERIENCE.md` |
| 24 Safety and security | #26 (stacked on #25) | **Conditionally accepted for engineering progression** (owner, 2026-12-23), not complete. Missed overdose wording fixed, supervised report worker, encrypted saved chats, erasure after restore, audit seals, monitoring, locked dependencies, load test, red team. No independent security review; no legal compliance claimed | `docs/architecture/PHASE24_SAFETY_SECURITY.md` |
| 25 Final integration | #27 (stacked on #26) | **Conditionally accepted for engineering progression** (owner, 2026-12-23), not complete. Full journey, release drill, accessibility and performance checked on the release image; all 25 lower pull requests merge cleanly in a trial. **Not independently validated and not clinically ready.** No weakness closed. Next in V3.1: 14 → 15 → 16 → 17, which need separate decisions and are not started | `docs/architecture/PHASE25_FINAL_INTEGRATION.md`, `docs/quality/SYSTEM_AUDIT_READINESS.md` |
| Audit package 1, emergency safety (not a roadmap phase) | #28 (stacked on #27) | **Engineering delivered, awaiting review** (2026-12-23; authorized by the owner after the system audit). One safety decision for both chats, emergency model in the release image, wider crisis and medicine wording. Five of nine findings meet their acceptance on developer-written messages, four do not. Production withholds medical content without a clinical approval and passed release gates, in both assistants (AUD-02-003); none of the 78 entries has been reviewed. **Not independently validated and not clinically reviewed.** Packages 2 to 7 not started | `docs/evaluation/EMERGENCY_SAFETY_PACKAGE1.md` |

Milestone counts (denominator of 28 preserved; each measure is separate):

| Measure | Status |
|---|---|
| Engineering phases delivered | original **16 / 16**, expanded **24 / 24**, long-term **24 / 28** (engineering only; Phase 21 had been left out of this count since 2026-12-18, corrected here) |
| Conditionally accepted for engineering progression | **8 / 28** (Phases 18 to 25, each with unresolved requirements; `governance/phase22_24_25_acceptance_2026-12-23.json`) |
| Implementation freeze | **Frozen at `f43e736`** (PR #27). The only authorized change above it is audit package 1, on its own branch |
| Reviewed and merged | **0 / 28** (27 pull requests open) |
| Baseline decision before Phase 20 | **Recorded 2026-12-18**: conditional engineering baseline `ac7b82e` for Phase 20 research engineering only (W11 pending owner confirmation; not R1 release acceptance) |
| Clinical approvals | **0** |
| Deployment | **Not deployed** |
| Weakness remediation | **0 / 28 closed** (4 remediated pending verification, 17 in progress, 7 open; `docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`) |

