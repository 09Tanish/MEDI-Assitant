# Master Project Roadmap (revision V3.1) and its implementation status

**What this is.** The Master Roadmap V3.0 document itself has never been supplied to this repository. This file
records only what the phase specifications supplied so far state about it: phase names, groups, release
milestones and ordering rules. Where a specification did not state something, this file says **"not supplied"**.
Nothing here adds requirements, renames phases or changes their order. It supersedes the shorter
`docs/MASTER_ROADMAP_RECORD.md` (kept for history) and is the reference for `docs/ROADMAP_STATUS.md`.

**Revision V3.1 (2026-12-18)** is a controlled improvement update of V3.0, made on the repository owner's instruction. It preserves every phase, the implementation history, the clinical release gates and the agreed execution sequence; it adds the complete execution sequence including Phases 14–17, records Phase 18A and 18B as conditionally accepted for engineering progression, and adds the weakness remediation register (`docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`, generated from `governance/weaknesses.json`). No new numbered phase was created. See §7 for the revision history.

Previously updated: 2026-12-17 (Phase 13 final verification). The Phase 13 final-completion specification (§17) supplied the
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

Added in V3.1 (rules 1–9 above are unchanged; rule 8's "not supplied" timing is now supplied by rule 10):

10. **Execution sequence after Phase 18 (V3.1):**
    **Phase 20 → Phase 21 → Phase 23 → Phase 19 → Phase 22 → Phase 24 → Phase 25 → Phase 14 → Phase 15 → Phase 16 → Phase 17.**
    This continues rule 7 (18 → 20 → 21 → 23 → 19 → 22 → 24 → 25) and places the independent clinical research
    phases after Phase 25.
11. **Parallel activities.** Clinical collaboration (recruiting and verifying reviewers, W10), licensing (W07),
    security assessment (W08) and repository-owner review (W11, W12) may proceed in parallel with the sequence where
    appropriate. Parallel preparation does not complete a phase and does not grant any clinical approval.
12. **Gate before Phase 20.** Phase 20 does not start until (a) the repository owner has reviewed the R1 baseline and
    an explicit baseline decision is recorded in the repository (W11), and (b) an integration plan for the unmerged
    pull requests has been prepared for the owner's authorization (W12). Final integration verification happens in
    Phase 25.
13. **Weakness closure.** A weakness in the register is closed only on recorded evidence that meets its acceptance
    criteria; completing the assigned phase does not close it (enforced by `tools/check_traceability.py`).
14. **Clinical release gates are unchanged.** Conditional engineering acceptance does not satisfy any clinical
    release gate; production gating of unapproved clinical capabilities stays in place.

## 4. Actual status (2026-12-18, Master Roadmap V3.1)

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
| 18 | #16 (stacked on #15), #17 (stacked on #16) | **Phase 18A** (#16) and **Phase 18B** (#17) delivered. **Conditionally accepted for engineering progression** by the repository owner's V3.1 instruction (2026-12-18), with unresolved requirements (§4.1). **Not clinically complete**: no new content is clinically reviewed, the coverage targets are not met, and the PRs are not reviewed or merged. Phase 18B is the second work package of Phase 18, not a new milestone. Started on the unmerged Phase 13 head `121300a` under the recorded R1 exception (ordering rule 4 not met; W11) |
| 20 | #18 (stacked on #17) | **Engineering delivered, awaiting review** (2026-12-18). Health Data Quality Engine: 17 of 18 requirements technically verified on synthetic data; DQ-15 (SNOMED CT) **blocked** by an unverified licence (W07 in progress, not closed). Not clinically validated; LOINC mappings are unverified candidates; started on pinned commit `111ab61` under Decision 5 |
| 21 | #19 (stacked on #18) | **Engineering delivered, awaiting review** (2026-12-18). Advanced lab document intelligence: OCR-01..20 traced as REQ-097..116; OCR-04 partially blocked by unreachable engines, OCR-02 restricted (photos refused in production), OCR-16 preparation only; synthetic benchmark only. Started on the unreviewed Phase 20 head under the owner's recorded authorization |
| 19, 22–25 | — | Not started. Next in sequence: Phase 23, after Phase 21 review |

### 4.1 Phase 18 unresolved requirements (conditional acceptance)

| Unresolved requirement | Weakness |
|---|---|
| Coverage 35.3% unweighted / 38.1% weighted against 60% / 80% objectives | W01 |
| 8 unsupported frozen answers; 8 inappropriate dev/validation answers | W02 |
| 6 unresolved guideline conflicts | W03 |
| Terminology expansion harms retrieval; kept off | W04 |
| Hindi and Telugu terminology inactive | W05 |
| No automatic retraction scheduler | W06 |
| SNOMED CT licence unverified | W07 |
| ChromaDB / orjson advisories without fixes | W08 |
| No clinically approved illustrations | W09 |
| No verified clinical reviewers (353 review tasks pending) | W10 |

### 4.2 Milestone counts (the 28-milestone denominator is preserved)

Each row is a different kind of progress; none implies another.

| Measure | Count | Notes |
|---|---|---|
| Original engineering roadmap delivered (0–13 with 8B and 9B; 0 and 1 counted separately) | 16 / 16 | Unchanged |
| Expanded roadmap delivered (original + 18–25) | 18 / 24 | Phases 18 and 20 delivered (engineering) |
| **Long-term roadmap delivered (expanded + 14–17)** | **18 / 28** | Engineering delivery only |
| Conditionally accepted for engineering progression | 1 / 28 (Phase 18) | V3.1 instruction; with unresolved requirements |
| Reviewed and merged into `main` | 0 / 28 | 18 pull requests open (W12) |
| Baseline decision before Phase 20 (W11) | **Recorded 2026-12-18**: conditional engineering baseline `ac7b82e` for Phase 20 research engineering only | `docs/quality/R1_BASELINE_DECISION.md`. Not R1 release acceptance; W11 pending owner confirmation |
| Clinical approvals (rules, scores, risk rules, programs, evidence, illustrations, models) | 0 | No verified reviewer (W10) |
| Deployment | Not deployed | No hosting account or credentials |
| Weakness remediation | 0 / 12 closed (9 open, W07 and W12 in progress, W11 remediated pending verification) | `docs/quality/WEAKNESS_REMEDIATION_REGISTER.md` |

## 5. Outstanding blockers (summary)

The full list, with owners, is in `docs/quality/R1_RELEASE_ACCEPTANCE.md` and `docs/quality/KNOWN_LIMITATIONS.md`.

* Phase 20 gate (rule 12): baseline decision recorded 2026-12-18 (W11, `docs/quality/R1_BASELINE_DECISION.md`) and integration plan authorized with conditions (W12, `docs/quality/INTEGRATION_PLAN.md`). No merge is authorized yet: each stage needs separate authorization, branch protection must be in place before stage A, and PR #12's CI condition must be met before stage E.
* No live deployment: hosting account, paid plan and credentials are not available to this work.
* No clinical approvals exist for interpretation rules, Vital Score, risk rules, programs, illustrations or models.
* Security reviewer sign-off on the unfixed chromadb/orjson advisories, and an independent security review.
* No usability study and no assistive-technology (screen reader) testing.
* No verified clinical reviewers (W10); this blocks every clinical approval, conflict adjudication (W03) and
  illustration approval (W09).

## 6. Weakness assignments by phase (V3.1)

| Phase / gate (in execution order) | Weakness work assigned |
|---|---|
| Gate before Phase 20 | W11 R1 baseline decision (owner); W12 authorized integration plan |
| 20 Health Data Quality Engine | W07 SNOMED CT licensing verification and terminology interoperability |
| 21 Advanced lab document intelligence | W13 LOINC verification preparation; W15 printed methods (both remain open); new: W21 real photographs, W22 background queue, W23 synthetic-only OCR evidence |
| 23 Clinical research and cardiovascular methodology | W01 targeted evidence acquisition; W03 evidence investigation of conflicts |
| 19 Advanced medical AI reliability | W01 coverage-driven retrieval work; W02 semantic verification, query classification, abstention; W04 controlled expansion with comparative evaluation; W05 regional retrieval evaluation |
| 22 Patient experience and visual analytics | W05 reviewed regional-language integration; W09 governed illustration integration |
| 24 Advanced medical safety and security | W06 retraction scheduler; W08 comprehensive security assessment |
| 25 Final integration and release qualification | W06 operational verification; W12 final integration verification |
| 14 Independent clinical validation | W03 clinical adjudication; W09 qualified illustration review; W10 reviewer recruitment, credential verification, independent assessment |
| 15–17 | — |
| Parallel, as appropriate | W10 arranging clinical collaborators early; W07 licensing; W08 pre-exposure investigation of unacceptable risk; W11/W12 owner review |

## 7. Revision history

| Revision | Date | Change |
|---|---|---|
| V3.0 | as supplied | Phases, groups, milestones and ordering rules 1–9 recorded from the specifications (Phases 12, 13 and final completion) |
| V3.0 (status updates) | 2026-12-17 / 2026-12-18 | Phase 13 final verification; Phase 18A and 18B delivery recorded |
| **V3.1** | 2026-12-18 | Controlled improvement update: execution sequence including 14–17 (rule 10), parallel activities (11), gate before Phase 20 (12), weakness closure rule (13), unchanged clinical gates (14); Phase 18 conditionally accepted for engineering progression; weakness register W01–W12; milestone measures separated (§4.2). No phase added, removed, renamed or reordered |
