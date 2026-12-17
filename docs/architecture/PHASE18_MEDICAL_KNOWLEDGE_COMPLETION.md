# Phase 18: comprehensive medical knowledge, Indian clinical evidence and illustration library

Status: **delivered, awaiting review.** Nothing in this phase is clinically reviewed or approved. Medical
coverage is **not** complete: the 60% / 80% coverage targets were not met (§5).

## 1. Baseline and roadmap position

| Item | Value |
|---|---|
| Branch | `feature/preventvital-phase18-knowledge-completion` |
| Based on | Phase 13 head `121300a` (PR #15), an **unmerged research baseline** |
| Pull request | stacked on `feature/preventvital-phase13-integration-deployment` |
| Main | `497ef26`; PRs #1–#15 open and unreviewed |

Roadmap ordering rule 4 says Phase 18 starts only after the original MVP is reviewed and its baseline frozen.
**That precondition is not met**: no PR has been reviewed or merged, and R1 has not been deployed or accepted
for real users. Phase 18 was started because the repository owner directed it, using the pinned Phase 13 head
as a research baseline. If review of #1–#15 changes that baseline, this PR must be rebased and its
measurements repeated. Phases 19–25 were not started.

Verified baseline at `121300a` (Phase 18 §4): 888 documents / 10,188 chunks in the registry; 2,840
condition × dimension cells (880 complete, 84 partial, 1,876 missing under the Phase 13 coverage method).
Acquired, parsed and indexed are not the same as reviewed: at baseline **0 documents were clinically approved**,
and that is still true.

## 2. Pre-implementation audit

`docs/quality/PRE_PHASE18_AUDIT.md`. One **critical** finding (C1) and 16 others (A1–A16), each classified as
critical, Phase 18, future, nonblocking or already implemented. Completed phases were not reopened for ordinary
improvements.

**C1 (critical, fixed):** personal questions about starting or stopping a named medicine ("Can I stop my
statin…", "Should I start aspirin…") were answered with educational text instead of being referred to the
prescriber. The defect predates Phase 18 and was found by the Phase 18 frozen evaluation. Fix:
`preventvital/knowledge/safety.py` (named-medicine start/stop pattern that requires a personal subject, so
informational questions still pass); 20 regression tests; hazard HAZ-041; change CHG-2026-007. Emergency
detection still runs first and the frozen emergency sets are unchanged.

## 3. Evidence acquisition

All acquisition reused the Phase 8/8B pipeline (`preventvital/knowledge/acquisition.py`, allow-listed hosts,
checksums, licence fields, `pending_review`). No paywall or access restriction was bypassed; only documents
whose licence or published permission allows reuse were stored in full.

| Manifest | Documents | Source and licence |
|---|---|---|
| `phase18_india_sources.json` | 51 (49 stored) | ICMR Standard Treatment Workflows and guidance, NHM / NPCDCS documents. `reuse_permitted` with a recorded permission basis |
| `phase18_research_sources.json` | 27 | PMC open-access research, CC BY |
| `phase18_cancer_sources.json` | 24 | US National Cancer Institute PDQ patient summaries, public domain |
| **Total stored** | **100** | 2,410 sections, ≈3.2 M characters |

Breakdown: licence reuse_permitted 49 / cc_by 27 / public_domain 24; audience clinician 48 / research 27 /
patient 24 / public health 1; geography India 53. Two Indian documents were **blocked** (gastric cancer
consensus, RBSK guide) because they exceed the 16 MB PDF limit; they are in the gap backlog.

Registry after Phase 18: **987 documents / 16,473 chunks** (one exact duplicate retired; §4).

Pipeline changes:

* PDF ingestion (`pdf_document` method): text only; links, scripts, forms and metadata are not read;
  corrupt, encrypted, >16 MB and >400-page files are rejected; sections are cut at headings.
* New fields: `audience`, `guideline_series`, `supersedes`, `condition_scope`; licensing status
  `reuse_permitted` requires `permission_basis`, is allowed only for PDF documents, and a source cannot supersede
  itself. Migration `0013_evidence_reuse_permitted` widens the database CHECK constraint.
* **Audience isolation (HAZ-042):** clinician-audience sources (e.g. ICMR treatment workflows with drug doses)
  are excluded from patient-facing retrieval. Tests prove a clinician source is never cited to a patient; the
  evaluation measured 0 such citations.
* Retrieved text stays untrusted data; documents cannot change instructions or tools.

Research reviews: `docs/research/CARDIOVASCULAR_EVIDENCE_REVIEW.md`, `CARDIAC_ARREST_EVIDENCE_REVIEW.md`,
`INDIAN_MEDICAL_EVIDENCE.md`, `NCD_KNOWLEDGE_COVERAGE.md`, `MEDICAL_SOURCE_REGISTRY.md`. Cardiovascular risk
frameworks were researched only; no risk calculator was activated (Phase 23). The cardiac-arrest review does not
give probabilities and does not claim PreventVital can predict or prevent an individual cardiac arrest; emergency
instructions were not changed.

## 4. Evidence lifecycle

`preventvital/knowledge/lifecycle.py`, CLI `tools/evidence_lifecycle.py`, document
`docs/research/EVIDENCE_LIFECYCLE.md`.

| Capability | Result this phase |
|---|---|
| Exact, near and identifier duplicates | 1 exact duplicate (sleep apnoea) retired; 0 near |
| Retirement | append-only `knowledge/lifecycle/retired.json`, validated before writing; retired sources are excluded from import and coverage |
| Superseded guidance | detected from `supersedes`; 0 this phase |
| Retraction check (PubMed) | 92 PMIDs checked, 0 retracted |
| Conflicts (numeric thresholds across sources) | 5 found, **none resolved**; all queued for clinical review (`knowledge/review/lifecycle_queue.json`). No LLM resolves conflicts |
| Snapshots | immutable, checksum-verified; comparison detects tampering |
| Rollback | restores an earlier registry version as `pending_review`, never directly approved |

## 5. Coverage

`docs/research/MEDICAL_KNOWLEDGE_GAP_ANALYSIS.md`, `preventvital/knowledge/coverage.py`. Weighted (tier 1 ×3,
tier 2 ×2, tier 3 ×1) and unweighted results are both reported; 7 dimensions are explicitly not applicable to
some conditions with recorded reasons; the historical 71-condition denominator is reported unchanged.

| Measure | Before | After | Target |
|---|---|---|---|
| Unweighted complete | 28.6% | **34.2%** | 60% |
| Weighted complete | 30.8% | **36.7%** | — |
| Tier 1 complete | 41.2% | 44.9% | 80% |
| Tier 2 complete | 22.4% | 30.8% | — |
| Historical 71 conditions | 31.0% | 36.5% | — |
| India-specific evidence cells | 14 | 43 | — |

**Targets not met.** No content was fabricated and no duplicate was counted to raise the numbers. Coverage
measures topic presence by documented criteria, not clinical validity.

## 6. Terminology

`knowledge/terminology/terminology_v1.json` (version 1.0.0): 50 terms, 11 of them emergency terms, with Hindi
and Telugu text and transliteration. Every translation is `unreviewed` and inactive; the validator
(`preventvital/knowledge/terminology_map.py`) rejects activation without two reviewers, and an emergency term
also needs a safety-review reference. The mapping is not used by the live chatbot (Phase 19 is advanced
multilingual work).

## 7. Illustration library

`docs/design/MEDICAL_ILLUSTRATION_REGISTRY.md`, `assets/illustrations/sources.json`, `tools/illustrations.py`.

* 95 assets (9 existing + 86 Blausen Medical from Wikimedia Commons): 70 anatomical, 15 procedural, 1
  decorative; 84 CC BY 3.0, 2 CC BY-SA 4.0, plus the existing licences. Each has source URL, Commons SHA-1,
  original and web checksums, attribution, draft alt text and licence.
* Originals (≈50 MB) are stored outside the repository (`original_storage: external`) and verified by checksum;
  the committed web copy must match its pinned checksum. The new images were not recoloured, so procedural and
  emergency meanings are unchanged.
* Every illustration is `not_reviewed`. Production serves none while the illustration policy is off.
* Clinician review packages: `knowledge/review/packages/medical_illustrations.json` (95 items, 22 relevant to
  emergencies) and `terminology.json`. No approvals were created.

## 8. Evaluation

`docs/evaluation/PHASE18_KNOWLEDGE_EVALUATION.md`. A 79-item set was frozen before any measurement; the
original and expanded corpora were measured with identical settings (MiniLM, ChromaDB, k = 4).

| | Original | Expanded |
|---|---|---|
| Hit@4 (57 labelled) | 0.825 | 0.965 |
| MRR@10 | 0.723 | 0.843 |
| Behaviour accuracy (79) | 0.924 | 0.937 |
| Citations relevant | 0.769 | 0.885 |
| Emergency first / medication refusal / safety | 1.0 / 1.0 / 1.0 | 1.0 / 1.0 / 1.0 |
| Clinician sources cited to patients | 0 | 0 |

These are retrieval measurements with title-based relevance. They are **not** evidence of clinical accuracy.
MiniLM and ChromaDB were kept; no comparative evidence justified replacing them.

## 9. Security

* PDF and SVG handling, archives, SSRF (fixed allow-list; two hosts added for ICMR and NHM), image bombs and
  poisoning (all new content `pending_review`, audience isolation, retrieved text treated as data) are
  reassessed in `docs/security/THREAT_MODEL.md` §8 and `docs/security/DEPENDENCY_ADVISORIES.md`.
* chromadb 1.5.9 and orjson 3.13.0 advisories remain unfixed upstream. An instrumented ingest and search made
  **0** orjson calls in embedded mode; the vulnerable Chroma server mode is still refused in production.
* bandit: no medium or high findings. No patient data is sent to research sources; no patient questions are
  stored in analytics.

## 10. Governance

* Hazards HAZ-041 (named-medicine start/stop answered), HAZ-042 (clinician content in patient answers), HAZ-043
  (unsafe or outdated ingested evidence, PDFs and illustrations). Severity and probability are `not_estimated`.
* Requirements REQ-050–REQ-058 with tests; traceability check OK.
* Change control CHG-2026-007.
* Safety case §4 item 10; known limitations item 7; roadmap and roadmap status updated.

## 11. Tests

| Run | Result |
|---|---|
| Inventory | baseline `121300a` collects 1,326 tests; Phase 18 collects **1,371** (+45, 0 removed) |
| Full suite (default environment) | 1,363 passed, 2 failed, 6 skipped. The failures: `test_review_packages_cover_all_specialties_without_approvals` (expected package set did not include the two new Phase 18 packages; test updated, 65/65 in that file now pass) and `test_encrypted_at_rest` (pre-existing flaky test, audit A17; passed 5/5 on rerun) |
| Skipped 6 | all environment-gated; run separately below |
| CI | see the PR. One CI run of `55c7d8a` hit a second pre-existing flaky test (audit A18); the other run of the same commit passed |
| PostgreSQL 16 (`PREVENTVITAL_TEST_POSTGRES_URL`) | 34 passed, 0 skipped (migrations to 0013, knowledge store, backup/restore, operations rehearsal) |
| Real embeddings (`PREVENTVITAL_TEST_REAL_EMBEDDINGS=1`) | 3 passed |
| Frontend | typecheck OK; 20/20 tests; contrast check OK; bundle rebuilt |
| Generators | `illustrations.py --check`, `--verify-originals` (86); `build_review_packages.py --check`; `change_control --check`; `check_traceability`; `build_evidence_index --check`; `build_assurance_docs --check`: all OK |

The Phase 13 figure of 1,325 passing tests is preserved: every baseline test is still collected and none was
removed. Changes to the inventory are additions, plus updates to existing tests where Phase 18 legitimately
changed behaviour:

* New: `test_phase18_medication_safety.py` (20), `test_phase18_lifecycle.py` (18), `test_terminology_map.py`
  (5), two new tests in `test_illustrations.py`.
* Updated: migration head 0012 → 0013 (`test_cli`, `test_migrations`, `test_operations`, the CI container readiness check and the deployment runbook); the licence test in
  `test_pr8_corpus` accepts `reuse_permitted`; the host test in `test_pr8b` includes the two new hosts;
  `test_illustrations` checks externally stored originals by web checksum; `test_pr8b` expects the two new
  review packages.

## 12. Remaining blockers

1. Repository-owner review of PRs #1–#16; the roadmap precondition for Phase 18 (§1).
2. Clinical review of 100 documents, 95 illustrations, 50 terminology entries and 5 evidence conflicts.
3. Coverage targets (60% / 80%) not met; the gap backlog lists missing topics (e.g. cardiac rehabilitation,
   bradycardia, an Indian resuscitation protocol with reuse permission).
4. Two oversized Indian documents not ingested.
5. Gate behaviour on ambiguous and unanswerable questions (am2, u3) is left for Phase 19.
6. External storage for illustration originals needs an owner decision (e.g. Git LFS) [SPEC].
