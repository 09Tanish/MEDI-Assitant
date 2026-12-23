# Phase 18A: comprehensive medical knowledge, Indian clinical evidence and illustration library

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Status: **delivered, awaiting review.** Nothing in this phase is clinically reviewed or approved. Medical
coverage is **not** complete: the 60% / 80% coverage targets were not met (§5).

**Designation.** This is the implementation of the original Phase 18 master specification, designated
**Phase 18A** by the repository owner. The separate *Advanced Medical Evidence Intelligence Addendum* (Phase 18B)
is **not** implemented here; see §13. Phase 20 was not started.

## 1. Baseline and roadmap position

| Item | Value |
|---|---|
| Branch | `feature/preventvital-phase18-knowledge-completion` |
| Based on | Phase 13 head `121300a` (PR #15), an **unmerged research baseline** |
| Pull request | [#16](https://github.com/09Tanish/MEDI-Assitant/pull/16), stacked on `feature/preventvital-phase13-integration-deployment` |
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
* Requirements REQ-050–REQ-060 with tests (REQ-059 and REQ-060 added in the Phase 18A pass); traceability check OK.
* Change control CHG-2026-007 (safety fix, audience isolation, illustration storage) and CHG-2026-008 (Phase 18A requirements).
* Safety case §4 item 10; known limitations item 7; roadmap and roadmap status updated.

## 11. Tests

| Run | Result |
|---|---|
| Inventory | baseline `121300a` collects 1,326 tests; first Phase 18 commit 1,371 (+45); after the Phase 18A pass **1,375** (+49 in total, 0 removed) |
| Full suite after the Phase 18A pass | **1,369 passed, 0 failed, 6 skipped** (6 environment-gated; PostgreSQL and real-embedding runs: 37 passed) |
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
  (5), `test_phase18_evaluation.py` (3, Phase 18A), three new tests in `test_illustrations.py` (one in Phase 18A);
  frontend: one new test (21 in total).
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

## 13. Phase 18A completion check and the advanced improvements

### 13.1 Items completed in the Phase 18A pass

A section-by-section check of the original specification found four items that were incomplete in the first
Phase 18 commit. They were completed without new clinical logic:

| § | Gap found | Completed |
|---|---|---|
| 14 | No per-biomarker check against the §14 list | Table in `docs/research/MEDICAL_BIOMARKER_EXPANSION.md`: 17 of 18 groups have patient-level sources; **ApoB** has research only (MedlinePlus has no ApoB page) and stays a gap |
| 16 | Registry document contradicted itself on Servier (terms forbid automated download) and OpenStax (CC BY-NC-SA) | Corrected; Servier discovery links not resolved by tool, permitted alternative used, owner action recorded |
| 19 | Condition education pages did not show illustrations; illustration tags used different names from condition ids | Topic detail shows the governed illustration; 15 naming-equivalence tags added; 24 → 33 of 88 conditions reachable |
| 21 | Answer coverage, unsupported answer rate, evidence applicability and source types not reported | `derived_metrics` in `tools/evaluate_phase18.py`; results in the evaluation document §3a |

### 13.2 Specification compliance

| § | Requirement | Status |
|---|---|---|
| 3 | Cross-module audit | Done: `docs/quality/PRE_PHASE18_AUDIT.md` (C1, A1–A18) |
| 4 | Verify baseline; distinguish acquired / indexed / reviewed / approved / retired | Done (§1) |
| 5 | Gap matrix, weighted and unweighted, historical denominator | Done (§5) |
| 6–8 | Tiered research; cardiovascular; cardiac arrest without probabilities or calculators | Done (research documents; no calculator activated) |
| 9 | Indian evidence with applicability | Done (53 Indian documents; applicability fields) |
| 10–11 | International sources and research databases; titles, dates, versions, permissions | Done for sources acquired; sources not acquired are listed with reasons in `MEDICAL_SOURCE_REGISTRY.md` |
| 12 | Per-source structured record in the existing registry | Done (corpus metadata and manifests; no new governance service) |
| 13 | Lifecycle: versions, duplicates, superseded, retraction, conflicts, integrity, retirement, snapshots, rollback | Done (§4) |
| 14 | Biomarker knowledge without new thresholds; catalogue unchanged | Done, ApoB patient education gap |
| 15 | Versioned terminology, Hindi and Telugu, unreviewed and inactive | Done (§6) |
| 16–17 | Illustrations acquired, governed, sanitised, licensed; none active unreviewed | Done (§7); Servier blocked by its terms |
| 18 | RAG ingestion reusing MiniLM and ChromaDB; untrusted content; retired exclusion | Done (§3) |
| 19 | Patient education mapped to illustrations, no Phase 22 explorer | Done (§13.1) |
| 20 | Coverage targets 60% / 80% | **Not met**: 34.2% unweighted, 36.7% weighted; reported, not fabricated |
| 21 | Frozen set; identical settings; all listed measures | Done (evaluation document §2, §3, §3a) |
| 22 | Security review of the new ingestion path | Done (`THREAT_MODEL.md` §8, `DEPENDENCY_ADVISORIES.md`) |
| 23 | Review queues with reviewer identity, role, version, decision, limitations, date; no artificial approvals | Done: review packages; the existing assurance `review_decisions` table records reviewer id, name, qualification, decision, comments (limitations), conflict of interest, content checksum and date for each item version; reviewers must hold the clinician role |
| 24 | Tests and CI | Done (§11); final counts in the PR |
| 25 | Documents | Done |
| 26 | Acceptance criteria | Met as engineering criteria, **except** the coverage objective (a research objective, reported as not met) and clinical review (needs clinicians) |

### 13.3 The 14 advanced improvements (Phase 18B)

> **Update (Phase 18B, 2026-12-18).** The addendum was supplied afterwards and implemented as the second work
> package of Phase 18. Its 14 items (I01–I14), their mapping to the table below and their statuses are recorded in
> `docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md`. The text that follows is kept as written for Phase 18A.

The owner's Phase 18A instruction asks which of "the 14 advanced improvements" are already supported. **The
Advanced Medical Evidence Intelligence Addendum that lists them has not been supplied to this work**, so the 14
items cannot be named or mapped here without inventing them. Nothing from that addendum was implemented.

When the addendum is supplied, each of its items can be mapped against the evidence-intelligence capabilities
that already exist (all technically verified, none clinically validated):

| Existing capability | Where |
|---|---|
| Structured per-source provenance (identity, licence, permission basis, audience, population, geography, checksums, review status) | `preventvital/knowledge/corpus.py`, manifests |
| Version management and registry rollback to `pending_review` | `preventvital/knowledge/service.py` |
| Exact, near and identifier duplicate detection; retirement | `preventvital/knowledge/lifecycle.py` |
| Superseded-guideline detection (`supersedes`) | `lifecycle.py` |
| Retraction monitoring (PubMed) | `lifecycle.py`, `tools/evidence_lifecycle.py` |
| Numeric conflict detection with a clinical review queue (never auto-resolved) | `lifecycle.py`, `knowledge/review/lifecycle_queue.json` |
| Immutable, checksum-verified snapshots and comparison | `lifecycle.py` |
| Audience isolation (clinician content withheld from patients) | `service.py`, `retrieval.py` |
| Reviewed / unreviewed separation and production gate | `retrieval.py`, `config.py` |
| Claim-level verification of answers against cited evidence | Phase 9B claim verification |
| Weighted coverage and gap backlog | `preventvital/knowledge/coverage.py`, `knowledge/backlog/` |
| Frozen evaluations with derived §21 measures | `tools/evaluate_phase18.py` |
| Versioned terminology with review gating | `preventvital/knowledge/terminology_map.py` |
| Two-reviewer assurance review items and release gates | `preventvital/assurance/` |

