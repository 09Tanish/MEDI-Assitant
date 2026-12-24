# Clinical safety case (Phase 9B, draft; updated in Phases 10, 11, 13, 18 to 21, 23 and 24, and in audit package 4)

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Status key: **[VERIFIED]** checked here · **[PROPOSED]** argument not yet supported by evidence · **[PENDING]**
decision owed · **[UNAVAILABLE]** evidence absent · **[CLINICAL]/[LEGAL]**.

> A safety case is a structured argument, supported by evidence, that a system is acceptably safe for a given use.
> This draft lays out the argument and states honestly which parts are supported. **It does not conclude that the
> product is acceptably safe**: that conclusion belongs to a named clinical safety officer **[PENDING]**, and the
> hazard register has no estimated probabilities or accepted residual risks yet. The structure follows the
> ISO 14971 risk-management process (identify → estimate → evaluate → control → residual risk → monitor) without
> claiming conformity.

## 1. Top claim

**G0.** For its draft intended use (`INTENDED_USE.md`), PreventVital's live functions do not introduce
unacceptable clinical risk, and functions whose risk is not yet assessed cannot run in production.

## 2. Argument

| Sub-claim | Argument | Evidence | State |
|---|---|---|---|
| **G1** Unassessed clinical functions cannot run | Every personalised clinical capability is behind runtime release gates that require recorded human decisions by the right role; prohibited capabilities are always refused; synthetic configurations are refused in production | `preventvital/assurance/gates.py`; `tests/assurance/test_release_gates.py`; `tests/score`, `tests/risk`, `tests/programs`, `tests/interpretation` production-rejection tests | **[VERIFIED]** technically |
| **G2** Emergencies are signposted before any other processing | Emergency detection runs before RAG/LLM on both entry points; crisis is never downgraded | `EMERGENCY_VALIDATION.md`; `tests/assurance/test_emergency_eval.py`; `tests/knowledge/test_pr8_emergency.py` | **[VERIFIED]** on developer-authored sets only; clinical adjudication **[UNAVAILABLE]** |
| **G3** Answers do not misstate their sources | Sentence-level support + semantic checks; approved sources only; refusal when unsupported | `SEMANTIC_CLAIM_VERIFICATION.md`, `LLM_COMPARISON.md` | **[VERIFIED]** partly (hold-out 20/21) |
| **G4** Extracted lab values are copied faithfully or refused | Parser fixes, user confirmation, no silent overwrite | `LAB_ANALYTICAL_VALIDATION_PLAN.md` (synthetic: 32/32 critical-error-free after fix, not independent) | partly; real reports **[UNAVAILABLE]** |
| **G5** No diagnosis, dosing or medication change | Query classifiers block these intents; prohibited claims scanned | `tests/knowledge/test_answer.py`, `tests/knowledge/test_pr8b.py`, `tests/assurance/test_registry.py` | **[VERIFIED]** technically |
| **G6** Personal health information is protected | Encryption at rest, role separation, consent, erasure, no report logging | `docs/security/PRIVACY_IMPACT_ASSESSMENT.md`, `SECURITY_VALIDATION_PLAN.md` | partly; external review **[UNAVAILABLE]** |
| **G7** Problems in use are detected and acted on | Incident reporting with triage, hazard links, change control with regression | `docs/safety/INCIDENT_RESPONSE.md`, `docs/quality/CHANGE_CONTROL.md`; `tests/assurance/test_incidents.py`, `test_change_control.py` | **[VERIFIED]** mechanism; process owner **[PENDING]** |
| **G8** Users understand the limits | Disclaimers, source labels, emergency wording | Usability study P-04 | **[UNAVAILABLE]** |
| **G9** (Phase 10) VITA explains only the user's own authorised records, without judgement | Server-verified authorisation (approval context can no longer be forged); consent plus a per-message switch; extractive only (no generative model approved); values as recorded with provenance; missing never normal; emergency first; personal answers gated in production | `docs/security/VITA_CONTEXT_AUTHORIZATION.md`, `docs/evaluation/VITA_PERSONALIZATION_EVALUATION.md`; `tests/vita`, `tests/health/test_integration.py`; HAZ-024 to HAZ-028 | **[VERIFIED]** technically on synthetic data; clinical and usability review **[UNAVAILABLE]** |
| **G10** (Phase 11) Tools and models cannot widen access or change what VITA states as fact | 14 read-only tools reuse existing services and authorise every call on the server (session user, consents, per-message switch, release gates, approved configurations, audit). The model never decides authorisation. Model drafts run only in research or testing configurations (refused in production; synthetic-data attestation required) and are shown only after sentence verification, next to the deterministic answer, never replacing it. Any failure falls back to the extractive answer | `docs/security/VITA_TOOL_AUTHORIZATION.md`, `docs/evaluation/PHASE11_LLM_EVALUATION.md`; `tests/vita/test_tools.py`, `tests/vita/test_orchestrator.py`; HAZ-029 to HAZ-034 | **[VERIFIED]** technically on synthetic data; model drafts **not approved** for any user-facing use; clinical review **[UNAVAILABLE]** |
| **G11** (Phase 13) A deployment cannot silently run unapproved functions, lose records or hide failures | Production refuses every model provider, research mode, Ollama, remote vector stores and relative storage paths, and does not serve unreviewed illustrations; readiness fails on a wiped or replaced report volume, missing files, a wrong data key, a database at the wrong revision or unreachable; storage and database failures give a plain message with 112 and save nothing; backups are encrypted with a separate key and restores are validated | `docs/architecture/PHASE13_INTEGRATION_DEPLOYMENT.md`, `docs/operations/`, `docs/security/RELEASE_SECURITY_REVIEW.md`; `tests/integration`; HAZ-036 to HAZ-040 | **[VERIFIED]** technically on synthetic data, locally and in a container; live hosting **[UNAVAILABLE]**; independent security review **[PENDING]** |

## 3. Hazards [VERIFIED register; estimates UNAVAILABLE]

<!--count:hazards-->83<!--/count--> hazards in `governance/hazards.json` (HAZ-001 to <!--count:hazards_last-->HAZ-083<!--/count-->), rendered in `docs/safety/HAZARD_REGISTER.md`. <!--count:hazards_open-->83<!--/count--> are open and
<!--count:hazards_evaluated-->0<!--/count--> have a formal evaluation of the residual risk. Each has causes, controls, verification, a capability and the reason why it is
open. The numbers in this section, in item 4 below and in item 18 are written by `tools/build_assurance_docs.py` and checked in CI (AUD-00-002).
Numbers in the dated items describe the date of the item. **Severity, probability and residual risk are recorded as `not_estimated` /
`not_evaluated`** because no clinician has estimated them; the registry validator rejects a numeric severity
without a stated basis (`tests/assurance/test_registry.py::test_hazard_severity_cannot_be_invented_without_a_basis`).

## 4. Known weaknesses (honest list)

1. Every evaluation set was written by the developer. No independent, clinician-labelled set exists.
2. Hindi and Telugu emergency coverage was 0% on the original chat path before Phase 9B; the fix is verified only on
   developer-written sentences.
3. Phone photos of lab reports are not supported. Phase 10 investigation (`LAB_PHOTO_INVESTIGATION.md`): a denoise
   fix doubled recall on held-out simulated photos but tripled tenfold errors (lost decimal points), so it was
   rejected and photo uploads were disabled. This is a usability gap and a release limitation.
4. <!--count:advisories-->9<!--/count--> dependency advisories without fixes (<!--count:advisories_by_package-->chromadb 4, orjson 4, pillow 1<!--/count-->): `docs/security/DEPENDENCY_ADVISORIES.md`. The
   vulnerable Chroma server mode is refused in production.
6. (Phase 10) The new interface and VITA have had no usability or human-factors study.
5. No penetration test, no DPDP legal review, no clinical safety officer.
7. (Phase 11) The tool-fact verifier is lexical: a sentence without numbers that cites a fact is accepted if it
   contains no judgement or diagnosis words, even when it describes the fact loosely. The judgement-word list is
   English-only. External model evaluation covered only Google-hosted models (OpenAI account without credit;
   Anthropic key not configurable in the build environment), on 40 developer-written synthetic cases. Models
   copy UTC timestamps from tool results, so a research preview can show a time, or near midnight a date, that
   differs from the user's own entry (production answers show dates through code, not the model). The reasoning
   filter (HAZ-034) is pattern-based and was validated by replaying stored outputs, not by a new live run.
8. (Phase 13) The R1 candidate has not been deployed on real infrastructure; backups and restores were tested on
   synthetic data only; no screen-reader or assistive-technology testing; none of PRs #1–#15 has been reviewed.
   The release decision is **conditional** (`docs/quality/R1_RELEASE_ACCEPTANCE.md`); limitations are listed in
   `docs/quality/KNOWN_LIMITATIONS.md`.
9. (Phase 13 final verification) The browser patient journey found a dosage question ("how many milligrams of …
   should I take") that the deterministic dosage pattern missed; the answer abstained without giving a dose. The
   pattern was widened and regression tests added (HAZ-016, S13-12), but pattern-based refusal cannot be shown to
   cover every phrasing. The frozen emergency sets still show 0 misses (developer-written; this is **not** evidence
   of perfect emergency detection).

10. (Phase 18) A frozen Phase 18 set found that personal questions about starting or stopping a named medicine
   ("Can I stop my statin…", "Should I start aspirin…") were answered with educational text instead of being
   referred to the prescriber (HAZ-041, present since before Phase 13). It was fixed as a controlled change
   (CHG-2026-007, 20 regression tests). As with item 9, pattern-based refusal cannot be shown to cover every
   phrasing. Phase 18 added 100 evidence documents (48 written for clinicians) and 86 illustrations; **none is
   clinically reviewed**. Clinician-audience sources are withheld from patient answers (HAZ-042) and all new
   material is `pending_review`, so approved-only production retrieval does not return it (HAZ-043). Hindi and
   Telugu terminology (50 terms, 11 emergency terms) is unreviewed and inactive.
11. (Phase 18B) The 1,141-item question bank found two more gaps, fixed as controlled changes (CHG-2026-009):
   "which statin brand is best" was answered rather than referred (now refused as prescribing), and questions
   *about* emergencies or warning signs did not show the fixed 112 banner (now added; the answer text is
   unchanged). On the dev and validation splits, 8 of 233 abstain-type questions (personal targets, cure claims,
   product or hospital recommendations) still received an answer the evidence does not support (HAZ-044); these
   are **not fixed** and are listed as residual risk. Six guideline conflicts are unresolved and restrict threshold
   answers (HAZ-045). Synonym expansion and regional-language terms stay off because they are unreviewed and did
   not improve retrieval (HAZ-046). Snapshot rollback rechecks eligibility so withdrawn or retracted evidence is
   not reactivated (HAZ-047). There are still **0 verified clinical reviewers and 0 approvals**; 353 review tasks
   are pending.
12. (Master Roadmap V3.1, 2026-12-18) Phase 18A and 18B are recorded as **conditionally accepted for engineering
   progression only**. This is not clinical acceptance and changes no argument or gate in this safety case. Open
   weaknesses W01–W12 (`docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`) are linked to hazards; two hazards were
   added: HAZ-048 (a dependency advisory exploited after external exposure; W08) and HAZ-049 (progression and
   integration on an unaccepted baseline; W11, W12). Phase 20 waits for a recorded R1 baseline decision.
13. (Phase 20, 2026-12-18) The Health Data Quality Engine adds controls, not clinical capability: originals are
   never overwritten (corrections are amendments that invalidate derived results, HAZ-052); duplicates count once
   and conflicts are never averaged or auto-resolved (HAZ-053, HAZ-054); trends join only compatible histories
   (HAZ-050); the engine performs no analyte-specific conversion (HAZ-051). Readiness never overrides consent,
   clinical approval or release gates and never filters emergency or critical notices. Evidence: synthetic
   benchmark only (`docs/evaluation/PHASE20_DATA_QUALITY_EVALUATION.md`). SNOMED CT is blocked (W07). No argument
   or gate in this case is changed.
14. (Phase 21, 2026-12-18) Laboratory document intelligence adds extraction capability, bounded by controls: every
   extracted value still requires patient confirmation; OCR findings become mandatory field checks that block
   confirmation until corrected or explicitly verified (HAZ-055); values, units, intervals and methods are taken
   only as printed and never corrected or inferred (HAZ-059); pages naming another patient are quarantined
   (HAZ-058); source images are owner-only and audited (HAZ-060); camera photographs stay refused in production
   (HAZ-056, W21); non-laboratory lines found offered as results on the holdout were fixed afterwards (HAZ-062).
   Evidence is a synthetic benchmark only (`docs/evaluation/PHASE21_OCR_BENCHMARK.md`, W23); the
   real-world misread rate is unknown. No argument or gate in this case is changed.
15. (Phase 23, 2026-12-22) Cardiovascular models are implemented for research, but none is approved and no estimate is shown.
   New hazards: a model that is wrong for Indian users (HAZ-066), confusion with cardiac arrest (HAZ-067), missing or
   mapped inputs (HAZ-068), and a number stated by a language model (HAZ-069). Reference tests show the arithmetic is right;
   they say nothing about accuracy in India. No argument or gate in this case is changed.
16. (Phase 19, 2026-12-22) A hold-out found that indirectly worded emergencies could be missed. Wider patterns, a local
   semantic check and a fixed 112 notice were added, for the original chat as well. New hazards: a missed indirect emergency
   (HAZ-070), over-escalation (HAZ-071) and a partial answer read as complete (HAZ-072). The evidence is developer-written
   and needs clinical review. No argument or gate in this case is changed.
17. (Phase 24, 2026-12-23) A red team found that an overdose told with counts in words was not recognised on any route. It is
   fixed and tested (HAZ-077). New hazards: a report that is never read (HAZ-078), erased data returning from a backup (HAZ-079),
   an unnoticed change of the audit log (HAZ-080) and limits that delay a person in need (HAZ-081). No independent security
   review exists. No argument or gate in this case is changed.
18. (Audit package 4, 2026-12-24) The register now keeps the formal evaluation apart from the notes of the engineer: 27 notes stood
   in the field of the evaluation. New hazards: a wrong risk flag (HAZ-082) and an unsuitable program (HAZ-083). Both functions are
   closed in production. A clinician must review the wording [CLINICAL]. <!--count:weaknesses-->28<!--/count--> weaknesses are recorded, <!--count:weaknesses_closed-->0<!--/count--> are closed.
   No argument or gate in this case is changed.

## 5. Conclusion today

G1, G5, the mechanisms of G7 and (Phase 13) G11 are technically supported. G2–G4 are partly supported. G6 and G8 lack external
evidence. **The safety case does not support any clinical capability release.** It supports continuing to offer
the education, record-organisation and emergency-signposting functions that were already live, with the controls
listed, while the pending items are completed.
