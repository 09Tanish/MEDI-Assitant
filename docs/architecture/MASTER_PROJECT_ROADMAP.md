# Master Project Roadmap (V3.0, as supplied) and its implementation status

**What this is.** The Master Roadmap V3.0 document itself has never been supplied to this repository. This file
records only what the phase specifications supplied so far state about it: phase names, groups, release
milestones and ordering rules. Where a specification did not state something, this file says **"not supplied"**.
Nothing here adds requirements, renames phases or changes their order. It supersedes the shorter
`docs/MASTER_ROADMAP_RECORD.md` (kept for history) and is the reference for `docs/ROADMAP_STATUS.md`.

Last updated: 2026-12-17 (Phase 13 final verification). The Phase 13 final-completion specification (§17) supplied the
names of Phases 14–25 and the execution order of the advanced improvement phases; they are recorded below as
supplied. Earlier wording from the Phase 12 and Phase 13 specifications is kept in the "Earlier wording" column.

## 1. Phases

| Phase | Group (as supplied) | Name or scope (as supplied) | Source |
|---|---|---|---|
| 0–1 | Original | Audit and foundation: accounts, consent, encryption, roles | Phase 0–1 specification |
| 2 | Original | Lab report intelligence: upload, extraction, review, confirmation | Phase 2 specification |
| 3 | Original | Medical RAG | Phase 3 specification |
| 4 | Original | Lab interpretation | Phase 4 specification |
| 5 | Original | Vital Score | Phase 5 specification |
| 6 | Original | Health Risk Engine | Phase 6 specification |
| 7 | Original | Preventive programs | Phase 7 specification |
| 8 | Original | NCD and cardiovascular knowledge | Phase 8 specification |
| 8B | Intermediate | Medical knowledge expansion | Phase 8B specification |
| 9 | Original | Health intelligence: personal health profile | Phase 9 specification |
| 9B | Intermediate | Clinical validation and assurance | Phase 9B specification |
| 10 | Original | Personalised VITA and design system | Phase 10 specification |
| 11 | Original | VITA backend tools and LLM integration | Phase 11 specification |
| 12 | Original | Healthcare UI/UX redesign, medical illustrations, visual health analytics | Phase 12 specification |
| 13 | Original | Integration, security, deployment and original research MVP | Phase 13 specification |
| 14 | Independent clinical research | Independent clinical validation | Final-completion §17 |
| 15 | Independent clinical research | Governed clinical pilot | Final-completion §17 |
| 16 | Independent clinical research | Regulatory assessment and authorization | Final-completion §17 |
| 17 | Independent clinical research | Controlled clinical deployment | Final-completion §17 |
| 18 | Advanced improvement | Comprehensive medical knowledge and illustration library. Earlier wording: "medical knowledge completion", including new medical evidence acquisition and clinical review of medical illustrations | Final-completion §17; Phase 12 §9; Phase 13 §18 |
| 19 | Advanced improvement | Advanced medical AI reliability | Final-completion §17; Phase 13 §18 |
| 20 | Advanced improvement | Health Data Quality Engine | Final-completion §17; Phase 13 §18 |
| 21 | Advanced improvement | Advanced lab document intelligence. Earlier wording: "advanced OCR" | Final-completion §17; Phase 13 §18 |
| 22 | Advanced improvement | Patient experience and visual analytics. Earlier wording: interactive body explorer, advanced analytics and consultation workflows. Phase 12 also placed here: advanced multi-report analytics, Personal Health Timeline, doctor consultation preparation, visual report PDF export, secure clinician sharing, regional-language interface, patient learning centre, audio explanations, advanced follow-up workflows, and the My Body, My Journey and My Doctor workflows | Phase 12 §10, §22; Phase 13 §18 |
| 23 | Advanced improvement | Clinical research and cardiovascular methodology. Earlier wording: "clinical methodology" | Final-completion §17; Phase 13 §18 |
| 24 | Advanced improvement | Advanced medical safety and security. Earlier wording: "comprehensive advanced safety qualification" | Final-completion §17; Phase 13 §18 |
| 25 | Advanced improvement | Final integration and release qualification. Earlier wording: "advanced release qualification" | Final-completion §17; Phase 13 §18 |
| After 25 | — | Not supplied | — |

## 2. Release milestones

| Milestone | As supplied | Source |
|---|---|---|
| R1 | Versioned research MVP release candidate, prepared at the end of Phase 13 only when the twelve conditions of Phase 13 §16 hold; otherwise reported as blocked or conditional. Target date for Phase 13: 2027-01-04 | Phase 13 §16 and final instruction |
| R2 | Named in the list "R1–R4". Content and timing: **not supplied** | Phase 13 §4 |
| R3 | Same: **not supplied** | Phase 13 §4 |
| R4 | Same: **not supplied** | Phase 13 §4 |

## 3. Ordering rules (dependency-aware execution order)

Only rules stated in the specifications are listed.

1. Phases 0–12 were delivered in order as stacked pull requests, each based on the previous one (#1 … #14).
2. Each phase stops at its end and the next one waits for review ("Stop after Phase N").
3. Phase 13 integrates all earlier phases and prepares R1 (Phase 13 §2, §16).
4. **Phase 18 does not start until the original MVP has been reviewed and its baseline frozen** (Phase 13 final
   instruction). Phases 18–25 are not to be started during Phase 13 (§4, §18).
5. Work assigned to Phase 22 (body explorer, My Body, My Journey, My Doctor, and the other items above) is excluded
   from Phases 12 and 13.
6. Clinical review of medical illustrations happens in Phase 18 (Phase 12 §9).
7. **Advanced improvement execution order (as supplied):** 18 → 20 → 21 → 23 → 19 → 22 → 24 → 25. The numbers
   are identifiers, not the order of work.
8. The independent clinical research Phases 14–17 (validation, pilot, regulatory assessment, controlled deployment)
   are a separate track. Their timing relative to Phases 18–25 is **not supplied**; nothing in this repository can
   complete them, because they need independent clinicians, ethics and regulatory bodies.
9. Milestones R1–R4 are preserved as named. Only R1 has supplied content.

## 4. Actual status (2026-12-18, updated for Phase 18B)

No pull request has been merged into `main`: every phase is delivered on its branch and is **awaiting the
repository owner's review**. The stack is linear and every PR reports `mergeable: true` (see
`docs/architecture/PHASE13_INTEGRATION_DEPLOYMENT.md` §2 for hashes and CI results).

| Phase | Pull request | Status |
|---|---|---|
| 0–1 | [#1](https://github.com/09Tanish/MEDI-Assitant/pull/1) | Delivered, awaiting review |
| 2 | [#2](https://github.com/09Tanish/MEDI-Assitant/pull/2) | Delivered, awaiting review |
| 3 | [#3](https://github.com/09Tanish/MEDI-Assitant/pull/3) | Delivered, awaiting review |
| 4 | [#4](https://github.com/09Tanish/MEDI-Assitant/pull/4) | Delivered; rules need clinical approval |
| 5 | [#5](https://github.com/09Tanish/MEDI-Assitant/pull/5) | Delivered; no approved scoring configuration |
| 6 | [#6](https://github.com/09Tanish/MEDI-Assitant/pull/6) | Delivered; no approved risk rules |
| 7 | [#7](https://github.com/09Tanish/MEDI-Assitant/pull/7) | Delivered; no approved programs |
| 8 | [#8](https://github.com/09Tanish/MEDI-Assitant/pull/8) | Delivered, awaiting review |
| 8B | [#9](https://github.com/09Tanish/MEDI-Assitant/pull/9) | Delivered, awaiting review |
| 9 | [#10](https://github.com/09Tanish/MEDI-Assitant/pull/10) | Delivered, awaiting review |
| 9B | [#11](https://github.com/09Tanish/MEDI-Assitant/pull/11) | Delivered; assurance package, no clinical approvals |
| 10 | [#12](https://github.com/09Tanish/MEDI-Assitant/pull/12) | Delivered; head CI has one known flaky failure, fixed in #13 |
| 11 | [#13](https://github.com/09Tanish/MEDI-Assitant/pull/13) | Delivered; model-assisted answers research-only |
| 12 | [#14](https://github.com/09Tanish/MEDI-Assitant/pull/14) | Delivered, awaiting review |
| 13 | #15 (this phase) | Delivered as a **conditional** R1 candidate (see `docs/quality/R1_RELEASE_ACCEPTANCE.md`) |
| 14–17 | — | Not started (independent clinical research) |
| 18 | #16 (stacked on #15), #17 (stacked on #16) | **Phase 18A** (original Phase 18 specification, #16) and **Phase 18B** (Advanced Medical Evidence Intelligence Addendum, #17) delivered, awaiting review. Phase 18B is the second work package of Phase 18, not a new roadmap milestone. Started at the repository owner's direction on the **unmerged** Phase 13 head `121300a` (research baseline). Ordering rule 4 (review and freeze of R1 first) is **not** met; this R1 exception is recorded in `docs/architecture/PHASE18_MEDICAL_KNOWLEDGE_COMPLETION.md` §1 and `docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md` §1. No new content is clinically reviewed; coverage targets not met. Phases 19–25 not started |
| 19–25 | — | Not started |

### Milestone counts (engineering phases only)

These count delivered implementation phases. They say nothing about review, merge, deployment or clinical readiness.

| Roadmap view | Phases | Delivered |
|---|---|---|
| Original engineering roadmap: 0–13 with 8B and 9B (phases 0 and 1 counted separately) | 16 | 16 / 16 |
| Expanded roadmap: original + advanced improvement 18–25 | 24 | 17 / 24 (Phase 18 delivered, unreviewed) |
| Long-term roadmap: expanded + independent clinical research 14–17 | 28 | 17 / 28 |

## 5. Outstanding blockers (summary)

The full list, with owners, is in `docs/quality/R1_RELEASE_ACCEPTANCE.md` and `docs/quality/KNOWN_LIMITATIONS.md`.

* Repository-owner review and merge of PRs #1–#15 (only the owner may merge).
* No live deployment: hosting account, paid plan and credentials are not available to this work.
* No clinical approvals exist for interpretation rules, Vital Score, risk rules, programs, illustrations or models.
* Security reviewer sign-off on the unfixed chromadb/orjson advisories, and an independent security review.
* No usability study and no assistive-technology (screen reader) testing.
