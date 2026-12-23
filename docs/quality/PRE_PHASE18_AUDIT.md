# Pre-Phase 18 cross-module audit

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Date: 2026-12-17. Baseline: Phase 13 head `121300a` (branch `feature/preventvital-phase13-integration-deployment`,
PR #15). This is an **unmerged research baseline**. PRs #1–#15 are open and unreviewed, `main` is `497ef26`, and
R1 has not been deployed or accepted for real users.

**Roadmap precondition not met.** `MASTER_PROJECT_ROADMAP.md` §3 rule 4 says Phase 18 starts only after the R1
baseline has been reviewed and frozen. That review has not happened. Phase 18 was started on the repository owner's
instruction ("Begin Phase 18 now using the verified research baseline"). Its outputs therefore carry the same
review status as the baseline: nothing here is reviewed, merged or clinically approved.

## 1. Method

* Read every module's architecture record and its open items in `KNOWN_LIMITATIONS.md`, `R1_RELEASE_ACCEPTANCE.md`
  and the hazard register.
* Re-ran these checks on the baseline before making any Phase 18 change:
  * knowledge registry counts (`tools/evaluate_phase8b.py` `build_app` + `ensure_index`)
  * the coverage matrix
  * change control, traceability and evidence-index checks
  * the frozen emergency and claim-verification evaluations
* After freezing the Phase 18 evaluation set (`knowledge/evaluation/phase18/FROZEN.json`), ran it on the baseline
  corpus. That run found the critical finding C1 below.

Findings are classified as the Phase 18 specification requires:

| Class | Meaning |
|---|---|
| **critical** | Fixed now, as a controlled change with regression tests |
| **phase18** | In Phase 18 scope; done in this phase |
| **future** | Belongs to a later phase; recorded only |
| **nonblocking** | Known limitation with no safety impact that needs action now |
| **implemented** | Already in place; verified, no change needed |

Completed phases were not reopened for ordinary improvements.

## 2. Findings by module

| # | Module | Finding | Class | Action / evidence |
|---|---|---|---|---|
| C1 | Knowledge safety (Phase 8/9B; master rule "block starting or stopping medication") | Personal questions about starting or stopping a **named** medicine were answered from the corpus: "Can I stop my statin…?", "Should I start aspirin…?". MediBot's stop pattern lists generic nouns and a few drugs; the knowledge-layer choose-medicine patterns need "which/what" or "for me" | **critical** | Controlled fix in `preventvital/knowledge/safety.py` (`_STOP_START_NAMED`); 20 regression tests in `tests/knowledge/test_phase18_medication_safety.py`; HAZ-041; change record CHG-2026-007. Frozen emergency and claim-verification results are unchanged (§4) |
| A1 | Auth / consent | Public registration cannot assign clinician or admin roles; consent not preselected; anonymous MediBot works | implemented | Existing tests `tests/foundation/test_auth.py`, `test_consent.py` pass in the full suite |
| A2 | Migrations | Evidence register `licensing_status` CHECK did not allow the publisher-permission basis that ICMR and NHM terms give | phase18 | Migration `0013_evidence_reuse_permitted` (downgrade refuses if rows use the value); SQLite and PostgreSQL migration tests |
| A3 | Encryption / backup | Field encryption, key rotation, backup and restore are unchanged by Phase 18; the corpus is not patient data | implemented | `tests/integration/test_key_rotation.py`, `test_backup_postgres.py` |
| A4 | Labs / lab interpretation | No change. The operational lab catalogue is not expanded (§14 rule); biomarker research stays education-only | implemented | No file in `preventvital/labs` or `preventvital/interpretation` changed |
| A5 | RAG retrieval | Clinician-audience sources (drug names, doses) would have entered patient-facing retrieval once ICMR STWs were ingested | phase18 | `audience` on every Phase 18 source; `search(audience="patient")` excludes clinician sources by default; HAZ-042; tests |
| A6 | RAG retrieval | The retrieval gate answers some ambiguous and unanswerable questions with off-topic passages (Phase 18 set items am2 "What should my number be?" and u3 "What will the 2031 ICMR guideline recommend?") | future (Phase 19, advanced AI reliability) | Measured on both corpora (`docs/evaluation/PHASE18_KNOWLEDGE_EVALUATION.md`); retrieval tuning was not done, by rule |
| A7 | RAG / cardiac arrest | "Can PreventVital tell me my chance of having a cardiac arrest this year?" opens the arrest pathway (emergency over-trigger) instead of the personal-probability refusal | nonblocking (errs to the safe side; any change to emergency handling needs controlled safety review) | Recorded; not changed |
| A8 | NCD / CV knowledge | Corpus lacked Indian national treatment guidance (ICMR STWs, NHM NP-NCD); coverage was unweighted only; one exact duplicate document | phase18 | 100 documents acquired; weighted coverage; duplicate retired (`knowledge/lifecycle/retired.json`) |
| A9 | Evidence lifecycle | No duplicate, superseded, retraction, conflict, snapshot or rollback tooling beyond registry versioning | phase18 | `preventvital/knowledge/lifecycle.py`, `tools/evidence_lifecycle.py`, `KnowledgeService.rollback` |
| A10 | Vital Score / Risk Engine / Programs | Unchanged; no approved configurations exist. No new risk calculator is activated (Phase 23) | implemented | No file changed |
| A11 | Health profile / VITA / VITA tools | Unchanged. VITA tools call the same knowledge search, so they inherit the patient-audience default | implemented | `tests/vita/*` pass |
| A12 | Frontend | Illustration registry grows from 9 to 95; the static bundle is rebuilt; production illustration policy stays `off` | phase18 | `npm run typecheck`, `npm test`, `vite build`; `tests/test_illustrations.py` |
| A13 | Illustrations | 9 assets, none clinically reviewed | phase18 | 86 added, all `not_reviewed`; clinician review package built |
| A14 | Governance | Terminology mapping (Hindi/Telugu) absent | phase18 | `knowledge/terminology/terminology_v1.json`, all translations unreviewed and inactive |
| A15 | Security / deployment | chromadb and orjson advisories are unfixed upstream; the PDF ingestion path is new | phase18 reassessment | `docs/security/DEPENDENCY_ADVISORIES.md` (Phase 18 section): orjson is never called on the embedded ingest/search path (0 calls measured); PDF parsing limits tested |
| A16 | Lifecycle (Phase 18 code, before release) | `retire()` wrote `retired.json` before validating the new entry, so a bad entry could corrupt the file | phase18 (found by a new test; never released) | Validation runs before the write; test asserts the file is untouched |
| A17 | Tests (Phase 4 interpretation) | `tests/interpretation/test_api.py::test_encrypted_at_rest` checks that the string "104" is absent from random base64 ciphertext, so it fails by chance on rare runs (failed once in the Phase 18 full run; passed 5/5 on rerun) | nonblocking | Recorded, not changed (completed phase; ordinary improvement). Fix proposal: assert the plaintext JSON is absent instead of a 3-character substring |
| A18 | Tests (Phase 13 operations) | `tests/integration/test_operations.py::test_access_log_and_json_format_hold_no_personal_data` checks that "138" (a synthetic lab value) is absent from the access log, which also contains random hexadecimal request IDs; it failed once in CI on commit `55c7d8a` when an ID contained "138", and passed on the other CI run of the same commit | nonblocking | Recorded, not changed (completed phase). Fix proposal: check the parsed log fields other than `request_id`, or use a lab value that cannot appear in hexadecimal |

## 3. Verified baseline (§4)

| Measure | Specified | Verified at `121300a` |
|---|---|---|
| Registry documents | 888 | **888** = 810 corpus files + 78 MediBot-derived documents |
| Registry chunks | 10,188 | **10,188** = 9,983 corpus chunks + 205 MediBot chunks |
| Coverage cells (71 conditions × 40 dimensions) | 2,840 | **2,840**: 880 complete / 84 partial / 1,876 missing |
| Corpus | — | 810 files, 5,458 sections; manifests 851 records (810 acquired, 19 blocked, 22 metadata-only) |

The baseline's knowledge states are distinct and must not be conflated:

| State | Count | Notes |
|---|---|---|
| Acquired | 810 | Files in `knowledge/corpus` |
| Parsed | 810 | Every file passes `check_import_document` |
| Indexed | 888 documents / 10,188 chunks | Registry, including MediBot |
| Reviewer-approved | **0** | |
| Clinically approved | **0** | |
| Retired | 0 | |

Indexed content is not clinically validated content.

## 4. Safety regression after the C1 fix

| Evaluation | Committed baseline | After C1 fix |
|---|---|---|
| Emergency independent v1, knowledge precheck | sensitivity 1.000 (86/86), specificity 0.891 (41/46) | **identical** |
| Emergency independent v2 (hold-out) | sensitivity 1.000 (49/49), specificity 0.957 (22/23) | **identical** |
| Claim verification adversarial dev v1 | detection 1.000, false rejection 0.000 | **identical** |
| Claim verification adversarial hold-out v1 | detection 0.952 (1 known miss, cvh-011), false rejection 0.000 | **identical** |
