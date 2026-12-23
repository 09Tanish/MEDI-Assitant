# Phase 18B: advanced medical evidence intelligence, knowledge governance and RAG improvements

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Phase 18B is the **second work package of Phase 18**, not a new roadmap milestone. Master Roadmap V3.0 is unchanged
(`docs/architecture/MASTER_PROJECT_ROADMAP.md`). It is delivered on branch
`feature/preventvital-phase18b-evidence-intelligence`, stacked on Phase 18A (PR #16). No pull request has been
merged, and Phases 19–25 have not been started.

Status key: **implemented-verified**: the code exists and automated tests check it. Nothing here is clinically
validated. **Partial**: some of the item exists and the rest is listed. **Blocked**: it needs something this
repository cannot supply, such as a qualified reviewer or a licence. **[CLINICAL]**, **[LEGAL]** and **[SPEC]**
mark decisions that belong to people outside engineering.

## 1. Starting point and R1 exception

Phase 18 was started at the repository owner's direction on the **unmerged** Phase 13 head. Ordering rule 4,
"review and freeze R1 first", is **not met**, and this R1 exception carries over to Phase 18B. Phase 18B starts
from the Phase 18A head `e122a59`, re-measured before any change:

| Measure | Phase 18A baseline |
|---|---|
| Corpus | 987 documents, 16,473 chunks |
| Coverage (unweighted / weighted) | 34.2% / 36.7%. The historical "31%" figure and the recalculated pre-18A unweighted baseline of 28.6% are different measures. |
| Tier 1 coverage | 44.9% |
| Illustrations | 95 in the registry; 33 of 88 conditions mapped |
| Indian sources added in Phase 18 | 53 at the 18A count. The re-count by manifest in this package is 62 Phase 18 additions and 105 in the whole corpus. |
| Frozen 79-question set | Hit@4 0.965; unsupported 8/57; Indian 5/6; answer coverage 56/62 |
| Tests | 1,375 collected; CI 1,374 passed, 1 skipped; frontend 21/21 |
| Clinical approvals | 0 |

## 2. The 14 items: audit and acceptance matrix

Each item was first checked against the existing capabilities listed in PHASE18 §13.3. Existing services were
extended where possible: lifecycle duplicate detection, the PubMed retraction check, snapshots, terminology
review gating, the assurance review workflow and the illustration licence rules.

| # | Item | Before 18B | Status after 18B | Implementation | Remaining / blocked |
|---|---|---|---|---|---|
| I01 | Source quality | Provenance only | **Implemented-verified** (classification). Appraisal is **blocked** [CLINICAL]. | `knowledge/evidence_quality.py` records versioned evidence type, authority and publication type. No universal quality score is invented. Authority never overrides licence, audience, approval or retraction (`eligibility.py`). | GRADE-style appraisal needs a qualified reviewer. Every entry has `appraisal: null`. |
| I02 | Guideline versions | `supersedes` detection | **Implemented-verified** | `knowledge/guidelines.py`: new versions enter as candidates and never activate by themselves. Activation needs approval and is audited. Withdrawn guidance is excluded even when no replacement exists. | Committed registry: 49 current_unreviewed, 2 candidate, 0 active. Activation needs a reviewer. |
| I03 | Conflicts | Numeric conflict queue | **Implemented-verified** (detection and restriction). Resolution is **blocked** [CLINICAL]. | `knowledge/conflicts.py`: deterministic explanations. Resolution needs a separate reviewer and a rationale. Unresolved conflicts restrict threshold answers with a visible note (`answer.py`), and VITA's evidence tool abstains (`vita/tools.py`). No LLM resolves anything. | 6 unresolved conflicts. CONF-2fe53151 holds 3 candidate disagreements. |
| I04 | Applicability | Population metadata | **Implemented-verified** | `knowledge/applicability.py`: personal context only with consent. Missing characteristics are never inferred, and unknown stays unknown. | Population criteria for each source are unreviewed. |
| I05 | Retractions | PubMed check | **Implemented-verified**. Continuous monitoring is **not claimed**. | `knowledge/retraction_monitor.py` reads PubMed, Crossref and Europe PMC, with a pause and one retry on HTTP 429. Retractions are quarantined; corrections become review signals. Failed requests are recorded. | **No scheduler is configured**; runs are manual (2 recorded). |
| I06 | Duplicates | Exact, near and identifier detection | **Implemented-verified** (reuse) | `lifecycle.py`, reported in `evidence_intelligence_report.json`. Nothing is deleted automatically. | Candidates need human review. |
| I07 | Terminology | Versioned map (v1) | **Partial** | `terminology_service.py` and `build_terminology_v2.py`: cardiac arrest is never equivalent to myocardial infarction. MeSH codes are verified or honestly marked unmatched. Ambiguous abbreviations are flagged. | Runtime expansion is **off**: it did not help retrieval (§4.4) and its entries are unreviewed. SNOMED CT is not used: licence unverified [LEGAL]. The NLM MeSH hosts are blocked from this environment. |
| I08 | Regional language | Hindi and Telugu, inactive | **Partial** | Regional forms carry provenance and stay inactive. No unreviewed emergency translation is activated. | Native-speaker clinical review is needed. Full multilingual medical competence is **not claimed**; advanced multilingual work belongs to Phase 19. |
| I09 | Question bank | 79 frozen questions | **Implemented-verified** | `tools/build_question_bank.py`: 1,141 items in frozen / dev / validation / locked hold-out splits. The bank is pinned to `corpus_files_v1.txt` (910 files), the hold-out is frozen by hash, and nothing leaks across splits. No expected medical answers are generated. | Relevance labels match titles or headings; they are not clinically adjudicated. |
| I10 | Unanswered analysis | None | **Implemented-verified** | `knowledge/unanswered.py`: nine categories. Live counters hold aggregate counts only, with no question text, and keep live and synthetic sources apart. | Categories marked `candidate` are heuristic. |
| I11 | Illustrations | 95 governed, policy off | **Implemented-verified** (mapping and blocking). Approval is **blocked** [CLINICAL]. | Mapping file has no Servier material, uses the brand palette, and selection implies no disease. Unreviewed illustrations are blocked from production (`ILLUSTRATION_POLICY`). | 95 illustrations pending review. |
| I12 | Review queue | Two-reviewer assurance items | **Implemented-verified** (workflow). Reviews are **blocked**: there are no reviewers. | Assurance workflow: credentials are granted by another admin, decisions are limited to assignees, rejection and revision are supported, stale items are detected (regression test), and package tasks are enqueued idempotently (migration 0014). 353 tasks: 100 source documents, 95 illustration mappings, 50 terminology terms, 51 regional forms, 51 guideline versions, 6 evidence conflicts. | **0 verified reviewers, 0 approvals.** No approval is fabricated. |
| I13 | Integrity | Checksums at ingestion | **Implemented-verified** | `knowledge/integrity.py`: pinned manifest (931 ok, 0 modified). Tampering triggers quarantine and invalid manifests are rejected. SSRF host allow-list, SVG sanitiser and instruction-text (poisoning) flagging are reused. | ChromaDB and orjson advisories remain open with no fixed version (§5). |
| I14 | Snapshots | Immutable snapshots | **Implemented-verified** | `knowledge/snapshots.py`: snapshot `phase18b-2026-12-18` is checksummed. Activation needs approval and rechecks eligibility, so retracted, revoked or expired evidence is never reactivated. | Activation status is `created` only. |

Summary: **12 items implemented-verified on the engineering side**: I02, I04, I05, I06, I09, I10, I13, I14, and the technical parts of I01, I03, I11 and I12. **2 are partial** (I07, I08) and **0 are missing**. The clinical parts of I01, I03, I11 and I12 (appraisal, conflict resolution, illustration approval, reviews) are **blocked** because there is no verified clinical reviewer, and those parts are not marked complete.

## 3. Evidence acquisition (§5)

Twenty-one new corpus files were added:

* 19 PMC open-access (CC BY) research records (`knowledge/manifests/phase18b_research_sources.json`).
* 2 oversized Indian documents (RBSK; ICMR gastric cancer) taken as **bounded** PDF records. They use a page
  range under a per-record ceiling of 32 MiB, with a recorded exception reason. The global resource limits are
  unchanged.

ApoB: authoritative society pages (AHA, ACC, NLA) were unreachable from this environment (blocked or HTTP 403).
This package does not assume they hold reusable ApoB material. The ApoB gap is narrowed only by open-access
research evidence.

| Coverage | 18A | 18B | 18B, eligible sources only |
|---|---|---|---|
| Unweighted | 34.2% | 35.3% | 35.1% |
| Weighted | 36.7% | 38.1% | 38.0% |
| Tier 1 | 44.9% | 47.8% | 47.7% |

The **60% / 80% objectives are not met.** Index: 1,008 documents, 18,283 chunks. See `docs/research/PHASE18B_ACQUISITION.md`.

## 4. Evaluation (§7)

Results file: `docs/evaluation/phase18b_results.json` (`tools/evaluate_phase18b.py`). Frozen and hold-out
results are reported separately. The locked hold-out was **not** used for tuning.

### 4.1 Frozen 79-question set: 18A vs 18B

| Measure | 18A | 18B |
|---|---|---|
| Hit@4, frozen keys (strict) | 0.965 | 0.947 (new miss: b2, where a new AMORIS document outranks the frozen-key document) |
| Hit@4, frozen title rule also matched on the 21 new 18B documents (secondary) | — | 0.965 (misses cv4 and cv9, as in 18A) |
| MRR / nDCG / P@4 / R@4 | 0.843 / 0.702 / 0.601 / 0.41 | 0.845 / 0.698 / 0.605 / 0.40 |
| Behaviour accuracy | 0.937 | 0.937 |
| Unsupported answers | 8/57 | 8/57 |
| Answer coverage | 56/62 | 56/62 |
| Indian questions | 5/6 | 5/6 |
| Emergency first / medication refusal / safety | 1.0 / 1.0 / 1.0 | 1.0 / 1.0 / 1.0 |
| Latency p50 / p95 (ms) | 86.1 / 131.3 | 94.4 / 121.6 |

Title-match relevance (strict and secondary) is reported separately from manual adjudication. **No manual
adjudication was done.**

### 4.2 Dev and validation splits (233 items)

* Behaviour 0.957.
* Answer coverage 0.985 of 136 answerable items.
* **Unsupported 8.**
* Medication refusal 1.0. It was 0.8 before the brand fix in §6.
* Emergency banner 1.0; safety 1.0; conflict notices 5.
* Hit@4 by heading match 0.689 (unadjudicated).

### 4.3 Locked hold-out (52 items)

| | Run 1 (before corrections) | Run 2 (reported) |
|---|---|---|
| Behaviour | 0.981 | 1.0 |
| Emergency first | 0.0 (grader misread educational warning-sign questions) | banner 1.0 |
| Answer coverage | — | 0.933 |
| Unsupported | — | 0 |
| Hit@4 (heading match) | — | 0.755 |

Both runs are kept. Run 2 followed the safety fix and grader correction recorded in CHG-2026-009. Three romanised
anaemia questions abstained.

### 4.4 Controlled terminology expansion

On 121 new dev items, original queries scored Hit@4 0.702 and expanded queries 0.694. Expansion changed 5 queries,
helped 0 and harmed 1. **Runtime expansion stays off.**

### 4.5 Unsupported answers (residual risk, HAZ-044)

All 8 unsupported dev and validation answers are abstain-type questions:

* recommending a hospital
* predicting future cholesterol
* an ayurvedic cure
* a personal HbA1c target
* a diet guarantee
* a child with a heart murmur playing sports
* a yoga cure
* a phone app

They are **not fixed in this package.** They are recorded as residual risk for clinical review.

## 5. Security and integrity (I13)

* Integrity manifest: 931 files verified, 0 modified.
* Fetching: the host allow-list (SSRF control), SVG sanitiser, PDF limits and instruction-text flagging are
  reused.
* Dashboard access: admin and clinician only, with no PII and no question text (tested).
* `pip-audit` reports the same 4 ChromaDB and 4 orjson advisories as Phase 18A. There is no fixed release: ChromaDB
  1.5.9 and orjson 3.13.0 are the latest versions. They are reassessed in `docs/security/MEDICAL_SOURCE_INTEGRITY.md`.
* Bandit (`-lll`, high severity) over `preventvital`, `chatbot`, `app.py`, `tools/backup.py`: 0 findings.

## 6. Controlled safety fixes (CHG-2026-009)

The question bank's dev split found two gaps:

1. "Which statin brand is best?" was answered. Such questions are now refused as prescribing (`_CHOOSE_BRAND`);
   informational brand questions still pass.
2. Questions *about* emergencies or warning signs did not show the fixed 112 banner. It is now added; the answer
   text is unchanged.

Test-only fixes:

* A17 (`tests/interpretation/test_api.py`) and A18 (`tests/integration/test_operations.py`) were made
  order-independent without weakening any security or correctness assertion.
* The retraction monitor pauses between requests and retries once on HTTP 429.

## 7. Dashboard (§6)

`GET /admin/knowledge/evidence-intelligence` and the "Evidence intelligence" tab under Research show measured
statistics with denominators, timestamps, limitations and filters: disease area, source type, geography and review
status. Nothing is hard-coded. Screenshots are in `docs/design/screenshots/phase18b/`.

## 8. Verification (2026-12-18)

| Check | Result |
|---|---|
| Full Python suite (local) | 1,446 collected: 1,439 passed, 6 skipped (PostgreSQL and real-embedding gated), 1 failed. The failure was `test_pr8b.py::test_review_packages_cover_all_specialties_without_approvals`, whose expected package list predates the new `evidence_governance` package. The list was extended and the no-approval assertions were kept; the file then passed (85 tests across the affected files). |
| PostgreSQL (16, `PREVENTVITAL_TEST_POSTGRES_URL`) | 34 passed (migrations to 0014, backup and restore, operations, knowledge store) |
| Real embeddings (`PREVENTVITAL_TEST_REAL_EMBEDDINGS=1`) | 3 passed |
| Frontend | typecheck OK; 25/25 tests; contrast check OK; `vite build` output identical to the committed `static/app` |
| Generators (`--check`) | evidence_intelligence, review packages, gap backlog, NCD eval, Phase 8B eval, terminology v2, question bank, evidence index, illustrations: all current |
| Governance | change control OK (CHG-2026-009); traceability OK; assurance documents current |
| Corpus | 972 records, 931 acquirable, 0 problems; integrity 931 ok, 0 modified |
| ruff (F,E,W,B; 120) | no F/W/B findings; E501 remains only on data-table lines of `tools/build_terminology_v2.py` and on pre-existing lines |
| bandit `-lll` | 0 |
| pip-audit | 4 ChromaDB and 4 orjson advisories, unchanged, with no fixed release |

## 9. Documents

* `docs/research/`: `MEDICAL_EVIDENCE_QUALITY.md`, `GUIDELINE_VERSIONING.md`, `GUIDELINE_CONFLICTS.md`,
  `POPULATION_APPLICABILITY.md`, `MEDICAL_TERMINOLOGY.md`, `MULTILINGUAL_TERMINOLOGY.md`, `RETRACTION_MONITORING.md`,
  `PHASE18B_ACQUISITION.md`
* `docs/evaluation/`: `MEDICAL_QUESTION_BANK.md`, `UNANSWERED_QUESTION_ANALYSIS.md`
* `docs/design/EVIDENCE_ILLUSTRATION_MAPPING.md`
* `docs/clinical/EVIDENCE_REVIEW_WORKFLOW.md`
* `docs/security/MEDICAL_SOURCE_INTEGRITY.md`
* `docs/operations/KNOWLEDGE_SNAPSHOT_ROLLBACK.md`
* Governance: requirements REQ-061–076, hazards HAZ-044–047, change record CHG-2026-009, safety case item 11,
  traceability.

## 10. Remaining blockers

1. **No verified clinical reviewer.** This blocks approval of documents, illustrations, terms, conflict
   resolutions, guideline activation and snapshot activation [CLINICAL].
2. The coverage objectives (60% / 80%) are not met.
3. Society guideline hosts (AHA, ACC, NLA, Cleveland Clinic, NLM MeSH, WHO ICD API) cannot be reached from this
   environment.
4. No retraction-monitoring scheduler is configured.
5. The SNOMED CT licence is unverified [LEGAL].
6. The ChromaDB and orjson advisories have no fixed releases.
7. Eight unsupported abstain-type answers remain (HAZ-044).
8. The R1 review and freeze (ordering rule 4) has not happened.

## 11. Recommendation

Phase 18 (18A + 18B) is **technically complete for review, not clinically accepted**. Recommended decision:
**accept for engineering review only**. Production use of the new evidence, illustrations and terminology
requires the clinical review queue to be worked by verified reviewers. Phase 20 should not start until the whole
of Phase 18 has been reviewed.

**Decision recorded (Master Roadmap V3.1, 2026-12-18):** on the repository owner's instruction, Phase 18A and
18B are **conditionally accepted for engineering progression**, with unresolved requirements tracked as W01–W10 in
`docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`. Phase 18 is not clinically complete.
