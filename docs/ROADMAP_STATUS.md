# Implementation status against the master roadmap

The **Master Roadmap V3.0 is frozen.** The phases supplied in the specifications are recorded, without additions or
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
| 18 Comprehensive medical knowledge and illustration library | #16, #17 | **Phase 18A** (#16) and **Phase 18B** (#17, advanced evidence intelligence; second work package of Phase 18, not a new milestone) delivered, awaiting review. Started at the owner's direction on the unmerged Phase 13 head (ordering rule 4 not met; R1 exception). 121 new documents and 86 new illustrations, all pending clinical review; 0 verified reviewers, 353 review tasks pending; coverage 35.3% unweighted, 38.1% weighted (targets 60% / 80% not met) | `docs/architecture/PHASE18_MEDICAL_KNOWLEDGE_COMPLETION.md`, `docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md`, `docs/evaluation/PHASE18_KNOWLEDGE_EVALUATION.md` |
| 19–25 Advanced improvement, remaining order 20, 21, 23, 19, 22, 24, 25 | — | **Not started** | `docs/architecture/MASTER_PROJECT_ROADMAP.md` |

Milestone counts (engineering phases delivered; not review, merge, deployment or clinical readiness): original
engineering roadmap **16 / 16**, expanded roadmap **17 / 24**, long-term roadmap **17 / 28** (Phase 18 delivered, unreviewed).

