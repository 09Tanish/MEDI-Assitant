# PreventVital — Completion audit for Phases 18, 20 and 21 (Stage 1)

Date: 2026-12-19. Auditor: engineering (Claude Code session). This is not a clinical, legal or independent review.
This is a read-only audit: no code, data or governance record was changed to produce it.

The three work packages (18C, 20B, 21B) are subdivisions of Phases 18, 20 and 21. They are not new major phases,
and the 28-milestone denominator of Master Roadmap V3.1 does not change.

## 0. Repository state verified

| Check | Result |
|---|---|
| Branch / HEAD | `feature/preventvital-phase21-document-intelligence` @ `c3169a1`, same as origin and PR #19 head |
| `main` | `497ef26`, unchanged. PRs #1–#19 are all open and unmerged. |
| Working tree | Clean |
| CI on c3169a1 | 12/12 check runs passed |
| Migration chain | Linear, ending at `0016` (Phase 21). Upgrade/downgrade is tested on SQLite and PostgreSQL 16. |
| Local full suite (PG enabled) | 1,668 passed, 1 skipped (last Phase 21 run) |
| Dependency audit (re-run today) | 9 findings in 2 packages: chromadb 1.5.9 (PYSEC-2026-311 ×2, -3813, -3814, -3815), orjson 3.13.0 (PYSEC-2026-4403..4406). None has a fixed release. Same as W08. |
| bandit (-lll) | Clean (Phase 21 run) |

## 1. Baselines re-verified from artefacts (not from reports)

| Claim in reports | Re-computed / re-read | Verified? |
|---|---|---|
| Knowledge coverage: 35.3% unweighted, 38.1% weighted | Re-computed today with `coverage_report(coverage_matrix(condition_profiles()))`: 1,243 complete, 118 partial, 2,159 missing of 3,520 cells (88 × 40). 7 cells not applicable. Applicable rate 35.3%. | Yes |
| Tier 1 coverage 47.8% | 574 / 1,200. Tier 2 is 31.0%. Historical 71-condition grid: 37.1%. | Yes |
| Unsupported frozen answers 8/57 | `docs/evaluation/phase18b_results.json`. no_relevant_citation: cv4, cv9, cv11, n5, b2, in6. answered_when_not_acceptable: am2, u3. | Yes |
| Locked hold-out Hit@4 75.5% | 18B doc §4, run 2. Relevance is matched by heading, not clinically adjudicated. | Yes (as recorded) |
| 6 unresolved conflicts | 18B §2 I03. CONF-2fe53151 holds 3 candidate disagreements. | Yes |
| Question bank 1,141; 95 illustrations; 0 reviewers; 353 review tasks | 18B §2 I09, I11, I12 | Yes |
| Phase 20: 116/118 benchmark cases | `docs/evaluation/phase20_results.json`: validation 26/26, conversion 20/22, detection 17/17, compatibility 16/16, missing/freshness 16/16, readiness 14/14, end-to-end 7/7. Total 116/118. | Yes |
| The 2 Phase 20 failures | C06 (expected `arbitrary_unit`, got `arbitrary_unit_not_convertible`) and C11 (expected `incompatible`, got `incompatible_dimension`). The conversion was refused in both, and 0 unsafe conversions were performed. These are label-vocabulary mismatches in the frozen file, not unsafe behaviour. | Yes |
| 13 unverified LOINC candidates | `preventvital/dataquality/loinc_mappings.json`: 13 entries in category `candidate`. Each has `verified_against_release: null`, `verifier: null`, and source "author knowledge". | Yes |
| SNOMED CT | `governance/snomed_licence_record.json` SNOMED-LIC-001: decision **blocked**; not used or ingested. REQ-093 `blocked_external_licence`. | Yes |
| Phase 21 hold-out recall 78.9%, whole-report 50.5%, 0/254 wrong unhighlighted | `docs/evaluation/PHASE21_OCR_BENCHMARK.md` lines 40–46: 0.789 (1071/1357; 95% CI 0.767–0.810), 0.505 (98/194), 0/254 (CI 0–0.015) | Yes |
| Phase 21: photos restricted, no real-report evaluation, synchronous processing | REQ-098 `implemented_restricted_pending_real_data`. W21 and W23 open. W22 open (extraction runs inside the upload request). | Yes |
| Retraction monitor is not scheduled | `evidence_dashboard.py:44` says "no scheduler is configured or verified" | Yes |

**Finding:** two Phase 21 fixes were made after the hold-out was scored: per-row upload warnings (§5a) and the ×10^n multiplier (§5b). They were verified on dev/validation and by regression tests only. The hold-out figures therefore describe the pre-fix code. 21B needs a fresh locked hold-out.

## 2. Classification key

1 = Fully implemented and verified · 2 = Implemented but externally blocked (clinical, legal, licence or network) ·
3 = Partially implemented · 4 = Missing · 5 = Regression or defect · 6 = Requires independent evaluation.
An item can carry a secondary class.

## 3. Unified completion traceability matrix

### 3.1 Phase 18 — evidence intelligence (P18-I01..I14) and coverage

| Item | Class | Evidence | Outstanding work | Package |
|---|---|---|---|---|
| Coverage (P18 §21) | 3 | 35.3% / 38.1% / T1 47.8%. emergency_warning_signs complete for 16/88 conditions; when_to_see_provider 12/88. | Acquire permitted evidence for the weakest dimensions and Tier 1 conditions. Re-measure with unchanged definitions. | 18C |
| Unsupported answers (W02) | 5 | 8/57 frozen; 8 dev/validation abstain-type | Analyse each failure; fix through retrieval, evidence or abstention without blanket refusal. Measure coverage and safety together. | 18C |
| I01 Source quality | 1 + 2 | Classification verified; `appraisal: null` everywhere | Appraisal packages for reviewers [CLINICAL] | 18C (prep) |
| I02 Guideline versions | 1 + 2 | 49 current_unreviewed, 2 candidate, 0 active | Version and currency re-check for each guideline; reviewer tasks | 18C |
| I03 Conflicts | 1 + 2 | 6 unresolved | Adjudication package per conflict with sources, exact text and a populations diff; no automatic resolution | 18C |
| I04 Applicability | 1 + 2 | Population criteria unreviewed | Extract the stated population per source for review | 18C |
| I05 Retractions | 3 | Manual only (2 runs); no scheduler, failure alert or quarantine-verification job | Scheduled job (opt-in config), failure alerting, quarantine verification, tests | 18C |
| I06 Duplicates | 1 | Detection verified; human review pending | Re-run after new acquisition | 18C |
| I07 Terminology | 3 | Expansion off: harmed 1, helped 0. MeSH hosts blocked. SNOMED unusable. | Re-evaluate expansion on the fresh split; keep it off if harmful | 18C |
| I08 Regional language | 3 + 2 | Hindi/Telugu forms inactive (unreviewed) | Measure Hindi, Telugu, Romanized and mixed retrieval. Do not activate unreviewed translations. | 18C |
| I09 Question bank | 1 + 6 | 1,141 items; relevance labels by heading | Fresh independent hold-out (new hash), leaving the frozen splits untouched | 18C |
| I10 Unanswered analysis | 1 | Heuristic categories | None beyond re-run | — |
| I11 Illustrations | 1 + 2 | 95 pending review; blocked in production | Improve mappings for new coverage; prepare review tasks. No activation. | 18C |
| I12 Review workflow | 1 + 2 | 0 verified reviewers; 353 tasks | Enqueue new tasks; no fabricated approvals | 18C |
| I13 Integrity | 1 + 2 | 931 ok. chromadb/orjson advisories have no fix. | Re-pin manifest after acquisition; verify integrity, versions, duplicates | 18C |
| I14 Snapshots | 3 | Snapshot `phase18b-2026-12-18` is `created` only; rollback never exercised end to end | New snapshot, a rollback drill test, and a verified restore | 18C |

### 3.2 Phase 20 — health data quality (DQ-01..DQ-18 = REQ-079..REQ-096)

| DQ | REQ | Class | Evidence / gap | Package |
|---|---|---|---|---|
| DQ-01 Validation | 079 | 1 | 26/26; 0 valid values falsely rejected | — |
| DQ-02 Normalised view | 080 | 1 | Tests | — |
| DQ-03 Units (UCUM) | 081 | 3 | The registry has no analyte-specific conversions (mg/dL↔mmol/L needs molar mass per analyte), so these are refused. W14. | 20B |
| DQ-04 LOINC | 082 | 1 + 2 | The framework is verified. 13 candidates are not checked against a release: the loinc.org download returned 403 from this environment, and use needs an account and licence acceptance. W13. | 20B |
| DQ-05 Provenance | 083 | 1 | Tests | — |
| DQ-06 Duplicates | 084 | 1 | 7/7 tp, 0 fp | — |
| DQ-07 Conflicts | 085 | 1 | 5/5 | — |
| DQ-08 Missing data | 086 | 1 | 16/16 | — |
| DQ-09 Comparison readiness | 087 | 1 | 16/16; 0 unsafe verdicts | — |
| DQ-10 Dates / freshness | 088 | 1 + 2 | No approved clinical freshness windows exist. W16 [CLINICAL]. | 20B (research only; nothing invented) |
| DQ-11 Corrections | 089 | 1 | Tests | — |
| DQ-12 Method/context | 090 | 3 | Fields are preserved. Phase 21 now captures printed method and specimen, but they are not linked to the DQ compatibility rules. W15. | 20B |
| DQ-13 Readiness | 091 | 1 + 6 | 14/14; consuming modules tested only through the interface | 20B (consumer tests) |
| DQ-14 FHIR | 092 | 3 | Internal prototype on synthetic data; no conformance validation. ABDM/NRCeS not documented. W18. | 20B |
| DQ-15 SNOMED | 093 | 2 | Licence blocked; W07 | 20B (records only) |
| DQ-16 Dashboard | 094 | 1 + 3 | Authenticated manual accessibility testing incomplete. W20. | 20B |
| DQ-17 Integration | 095 | 1 | Tests | — |
| DQ-18 Security/privacy | 096 | 1 + 6 | Engineering tests only; no independent security review | Phase 24 |
| Benchmark | — | 6 | 116/118 on the authors' own synthetic set. W17 (no independent set), W19 (2 label mismatches). | 20B |

### 3.3 Phase 21 — document intelligence (OCR-01..OCR-20 = REQ-097..REQ-116)

| OCR | REQ | Recorded status | Class | Outstanding | Package |
|---|---|---|---|---|---|
| 01 Classification | 097 | verified | 1 | Non-lab rejection hardening | 21B |
| 02 Photo quality | 098 | restricted pending real data | 2 + 6 | Mobile preprocessing (low light, shadow, perspective); needs real photos. W21. | 21B |
| 03 Preprocessing | 099 | verified | 1 | Rotation/perspective additions | 21B |
| 04 Engine comparison | 100 | partial, external blockers | 3 + 2 | PaddleOCR and OpenCV hosts blocked; doctr/docling GitHub 403. Comparison must use the same data and hardware. | 21B |
| 05 Tables | 101 | verified | 1 | Harder layouts | 21B |
| 06 Multi-page / mixed patient | 102 | verified | 1 | Duplicate-page detection | 21B |
| 07 Indian layouts | 103 | synthetic only | 6 | Consented, de-identified or licensed real reports | 21B |
| 08 Identity classes | 104 | verified | 1 | — | — |
| 09 Numbers | 105 | verified | 1 + 5 | The ×10^n multiplier defect is fixed but not measured on the hold-out. Scientific notation and inequalities need more cases. | 21B |
| 10 Units / intervals | 106 | verified | 1 | — | — |
| 11 Method/specimen | 107 | verified | 1 | Link to DQ-12 | 20B/21B |
| 12 Confidence | 108 | synthetic only | 6 | Calibration on real data | 21B |
| 13 Provenance | 109 | verified | 1 | — | — |
| 14 Verification UI | 110 | verified | 1 + 3 | Authenticated accessibility (W20) | 20B/21B |
| 15 DQ integration | 111 | verified | 1 | — | — |
| 16 LOINC method linkage | 112 | prepared, pending review | 2 | Biochemist/terminology reviewer | — |
| 17 Benchmark | 113 | synthetic only | 6 + 5 | Fresh locked hold-out that covers the post-hold-out fixes (W23) | 21B |
| 18 Document security | 114 | verified | 1 | Limits for async jobs | 21B |
| 19 Performance | 115 | verified | 1 + 4 | Extraction is synchronous; there is no bounded async queue (W22) | 21B |
| 20 Regression | 116 | verified | 1 | — | — |

### 3.4 Weakness register W01–W23

| W | Title | Status | Class | Package |
|---|---|---|---|---|
| W01 | Coverage 35.3% | open | 3 | 18C |
| W02 | Unsupported answers | open | 5 | 18C |
| W03 | Six unresolved conflicts | open | 2 | 18C (packages only) |
| W04 | Synonym expansion harmful | open | 3 | 18C |
| W05 | Hindi/Telugu inactive | open | 2 | 18C (measure only) |
| W06 | No retraction scheduler | open | 4 | 18C |
| W07 | SNOMED licence | in_progress | 2 | 20B (records) |
| W08 | chromadb/orjson advisories | open | 2 | Re-check each package; Phase 24 |
| W09 | No approved illustrations | open | 2 | 18C (prep) |
| W10 | No verified reviewers | open | 2 | Owner action |
| W11 | R1 baseline not formally accepted | remediated_pending_verification | 2 | Owner action |
| W12 | PRs unmerged | in_progress | 2 | Owner action |
| W13 | Unverified LOINC candidates | open | 2 | 20B |
| W14 | No analyte-specific conversions | open | 3 | 20B |
| W15 | Methods not recorded | open | 3 | 20B |
| W16 | No clinical freshness requirements | open | 2 | 20B |
| W17 | No independent DQ benchmark | open | 6 | 20B |
| W18 | FHIR/ABDM conformance | open | 3 | 20B |
| W19 | Two frozen label mismatches | open | 6 | 20B |
| W20 | Authenticated accessibility | open | 3 | 20B / 21B |
| W21 | Photos not validated on real photos | open | 2 + 6 | 21B |
| W22 | Synchronous extraction | open | 4 | 21B |
| W23 | OCR evidence synthetic only | open | 6 | 21B |

### 3.5 Hazards, release gates and licences

- **Hazards:** 62 recorded (HAZ-001..HAZ-062), all `open`. Residual risk is `not_evaluated` for 54. The other 8 (Phase 21) carry an engineering statement, not an accepted residual-risk decision. Class 2 [CLINICAL]: risk acceptability needs a clinical safety assessment.
- **Release gates:** 11 gates (intended use through monitoring readiness) for 15 capabilities. No `passed` gate decision is recorded in the repository. Production enforcement returns `release_gate_not_passed`. Emergency signposting is the always-on safety net. Nothing in this program changes gate state.
- **Licences:** PyMuPDF is AGPL; the deployment implications are recorded and need legal review [LEGAL]. SNOMED CT is blocked. LOINC use needs licence acceptance, and the files could not be downloaded here (403). NICE content reuse is restricted; check its terms per item. Cochrane and ACC sites are blocked by network policy from this environment.
- **Source reachability (probed in Stage 1):**
  - Reachable (200): ICMR, MoHFW, WHO, ESC, ILCOR, KDIGO, GINA, GOLD, NICE, PubMed, PMC, UCUM, snomed.org, HL7 FHIR, NRCeS.
  - heart.org redirected (302).
  - Refused with 403: loinc.org, abdm.gov.in, GitHub releases for doctr and docling.
  - Blocked by network policy: www.acc.org, diabetes.org, www.cochranelibrary.com, paddleocr.bj.bcebos.com, opencv.org.
  - Europe PMC REST (www.ebi.ac.uk) returned no response.

## 4. Proposed completion backlog

Targets are research targets. Every figure will be reported as measured, with the denominator unchanged.

### Phase 18C — Medical knowledge and evidence completion (first; stop for review)

Branch: `feature/preventvital-phase18c-knowledge-completion`, stacked on Phase 21 (`c3169a1`).

| # | Work item | Definition of done |
|---|---|---|
| C1 | Gap-driven acquisition, prioritising Indian/South Asian sources. Start with the weakest dimensions (emergency warning signs, when to see a provider, risk tools, cost/access, public health programmes) and Tier 1 conditions (RHD, hypoglycaemia, hypotension, FH, conduction disorders, pericarditis, pulmonary hypertension, …). Use only permitted sources (licence and version recorded per source), with no paywall bypass and no full copyrighted text without permission. | Each new source has a licence record, version, checksum and provenance. Ingested through the existing RAG pipeline. |
| C2 | Re-measure coverage with unchanged definitions; report missing vs not applicable separately | Interim target ≥ 60% unweighted. Reported honestly if not reached, with a per-dimension gap list. |
| C3 | Root-cause and fix the 8 frozen unsupported answers and the 8 dev/validation answers | Target 0 known unsupported answers. Answered-rate and safety metrics are reported side by side, with no blanket refusal. |
| C4 | Fresh independent locked hold-out (new hash), leaving the frozen and old hold-out sets untouched | Single run, reported once |
| C5 | Re-evaluate synonym expansion and Hindi/Telugu/Romanized/mixed retrieval | Expansion stays off unless it helps without harm. No unreviewed translation is activated. |
| C6 | Six conflict adjudication packages | One package per conflict (sources, verbatim statements, populations, dates), queued for two reviewers. No resolution is made. |
| C7 | Retraction monitoring: scheduler (opt-in config), failure alert, quarantine verification | Tests cover schedule, failure, alert and quarantine re-check. The scheduler stays off unless configured. |
| C8 | Integrity, versions, duplicates, applicability re-check; new snapshot and a rollback drill | Manifest re-pinned. Rollback test passes on SQLite and PG. |
| C9 | Illustration mapping for new coverage; review tasks enqueued | No activation |
| C10 | Governance: requirements for P18-I items (REQ-117+), change record, weaknesses updated with evidence and date only, docs, full regression, stacked PR | CI green |

### Phase 20B — Health data quality completion (after 18C approval)

| # | Work item |
|---|---|
| B1 | LOINC: attempt release verification of the 13 candidates. If the release cannot be legitimately obtained, prepare a verification worksheet and keep them `candidate` (no fabricated verification). |
| B2 | Analyte-specific conversions, added only with a cited molar mass or factor and tests; others stay refused |
| B3 | Specimen/method metadata linked from Phase 21 capture into the DQ compatibility rules (no inference) |
| B4 | Freshness: research evidence-based retest intervals; record as research only, with no invented expiry |
| B5 | C06/C11: keep the frozen file unchanged. Document both mismatches, add new regression cases in a v2 set, and run a fresh independent DQ evaluation set. |
| B6 | FHIR prototype extension (synthetic data, validated against the published R4 profiles available offline); ABDM/NRCeS documentation with no conformance claim |
| B7 | Consumer-module tests (VITA, Vital Score, Risk, lab interpretation, programmes, analytics) and authenticated accessibility pass |

### Phase 21B — Advanced laboratory intelligence completion (after 20B approval)

| # | Work item |
|---|---|
| O1 | Comparative OCR research on the same data and hardware, with licences verified. Engines whose hosts are blocked are reported as not evaluated unless network access is approved; the network is never bypassed. |
| O2 | Extraction improvements: scientific notation, inequalities, multipage and duplicate pages, mixed patient, non-lab rejection, rotation/perspective, low light and shadow |
| O3 | Bounded async extraction: status, retries, cancellation, idempotency, limits, crash recovery, temp-file cleanup, consent withdrawal and deletion during processing |
| O4 | Fresh locked hold-out covering the post-hold-out fixes, with the full metric list. Real reports only if consented, de-identified or licensed material exists. Photo extraction stays restricted without real-photo evidence. |

## 5. External dependencies the owner should know about now

1. **No verified clinical reviewers (W10).** Every [CLINICAL] item stays blocked: appraisal, conflict resolution, illustration and translation approval, freshness windows, hazard acceptability. 18C can only prepare packages.
2. **Network:** 18C research benefits from www.acc.org, diabetes.org and www.cochranelibrary.com. 21B needs paddleocr.bj.bcebos.com and opencv.org. Access will be requested through the environment approval prompt when each package starts, and only for that package's hosts.
3. **LOINC release files** need a LOINC account and licence acceptance by the owner. Downloads return 403 here.
4. **Real laboratory reports** for 21B need consent, de-identification or a licence arranged by the owner. None will be scraped.
5. **Realistic expectation for coverage:** reaching 60% means about 869 more complete cells. Each cell needs a permitted source section of the required length that matches the condition and dimension. That target may not be reachable in one package; the measured value will be reported either way.
