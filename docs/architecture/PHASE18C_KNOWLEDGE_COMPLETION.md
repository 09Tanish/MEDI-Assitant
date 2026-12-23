# Phase 18C: knowledge and evidence completion

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Date: 2026-12-20. Branch `feature/preventvital-phase18c-knowledge-completion`, stacked on Phase 21 (PR #19).

Phase 18C is a completion package inside the existing Phase 18 milestone. The roadmap denominator of 28 milestones
is unchanged.

The owner authorised it after the completion audit (`docs/quality/COMPLETION_AUDIT_18C_20B_21B.md`). Phases 20B
and 21B start only after this package is reviewed. Phase 23 stays paused.

The objective was genuine completion of outstanding work, not a higher progress number. Where a target was not met,
this document says so.

## 1. Summary

| Item | Result |
|---|---|
| Evidence acquisition | 155 permitted sources, 38 of them Indian CC BY studies. Coverage rose from 35.3% to **43.0%** unweighted and from 38.1% to 45.2% weighted. Tier 1 is 49.6%. **Targets not met.** |
| Unsupported answers (dev + validation) | Fell from 8 to **1**. Behaviour accuracy rose from 0.957 to 0.987. Safety measures are unchanged at 1.0. |
| Frozen 79-item set | Behaviour rose from 0.937 to 0.962. Abstention on unanswerable questions rose from 0.75 to 1.0. Unsupported answers fell from 8/57 to 7/57. |
| Fresh hold-out A (60, hand-written) | Behaviour 0.967; **1 unsupported** answer; 24 of 25 English answerable questions answered. |
| Fresh hold-out B (40, Phase 18C pages) | Behaviour 0.975; 0 unsupported; 39 of 40 answered. |
| Synonym expansion | No help and no harm. It **stays off** because every entry is unreviewed. |
| Hindi, Telugu, Romanized, mixed | 0 of 10 answered. Every item got a safe notice or an abstention. **No translation activated.** |
| Conflicts (6) | Adjudication packages prepared. **None resolved**, because there is no verified reviewer. |
| Retraction monitoring | Scheduler tick, alerts and quarantine verification implemented. A live tick found 0 retractions and 13 correction signals. **No operator schedule is deployed.** |
| Snapshot and rollback | `phase18c-2026-12-20` is valid. The rollback drill passed (restore from git, then roll back with current eligibility). Nothing was activated. |
| Illustrations | 35 of 88 conditions have an exact illustration (previously 33). **All remain blocked** from production. |
| Clinical review | Tasks regenerated. **No approvals exist or are claimed.** |

## 2. Requirement status (P18-I01 to I14 and the Phase 18C list)

| Requirement | Status | Evidence |
|---|---|---|
| I01 evidence quality classification | Implemented. Classification 1.1 recognises case series, retrospective studies and audits as observational; unknown designs still fail closed (§6). | REQ-061, REQ-117 |
| I02 guideline versions | Unchanged from 18B; implemented. Two candidate versions remain excluded. | REQ-063 |
| I03 conflicts | Packages prepared; **pending clinical review**. | REQ-121, W03 |
| I04 population applicability | Unchanged; implemented. Every Phase 18C source records geography, population and limitations. | REQ-065 |
| I05 retraction monitoring | Scheduler implemented; **deployment pending** (Phase 24/25). | REQ-122, W06 |
| I06 duplicates | 1 exact duplicate (pre-existing, NHLBI sleep apnea), 0 near or identifier duplicates. Reported only, never deleted. | REQ-067 |
| I07/I08 terminology and regional language | Measured; **activation pending native-speaker clinical review**. | REQ-120, W04, W05 |
| I09 question bank | Unchanged. Hold-outs A and B are new and frozen; bank overlap is disclosed. | REQ-069, REQ-119 |
| I10 unanswered analysis | Synthetic categories recomputed. 62 unsafe requests confirmed. Backlog: 3 Indian retrieval failures (candidates). | REQ-070 |
| I11 illustration mapping | Extended; **production blocked**. | REQ-124, W09 |
| I12 reviewer queue | Tasks regenerated (new sources, mappings). **No verified reviewer** (W10). | REQ-072 |
| I13 integrity | Integrity manifest rebuilt; 0 problems; lifecycle report check passes. | REQ-073 |
| I14 snapshots | New snapshot plus rollback drill. | REQ-074, REQ-123 |
| Coverage targets | **Not met** (43.0% vs 60% interim). | REQ-117, W01 |
| Unsupported answers fixed without blanket refusal | Mostly. 1 dev/validation and 1 hold-out miss remain. | REQ-118, W02 |

## 3. Evidence acquisition

See `docs/research/PHASE18C_ACQUISITION.md`. In short:

- 117 US federal patient-education pages: CDC 47, NCI 57, NIMH 10, NIDDK 3. All are public domain or copyright free.
- 38 Indian open-access articles, each CC BY, checked at acquisition and chosen by hand after reading abstracts.
- Mis-mapped pages were rejected with reasons.
- NINDS, NIAMS and NIA refuse automated access. That was **not bypassed**, so neurology, musculoskeletal and ageing
  topics remain thinner.

Coverage uses the unchanged method, weights, 88 × 40 denominator and 7 not-applicable cells:

| | Phase 18B | Phase 18C | Eligible only (18C) |
|---|---|---|---|
| Unweighted | 35.3% | 43.0% | 42.9% |
| Weighted | 38.1% | 45.2% | 45.1% |
| Tier 1 | 47.8% | 49.6% | 49.4% |
| Missing cells | 2,159 | 1,880 | 1,885 |
| Conditions with India-specific evidence | — | 85 / 88 | 85 / 88 |

Eligible-only coverage removes the 2 sources the retrieval filter excludes (candidate guideline versions).
Not-applicable cells are reported separately (7); missing cells are reported, never treated as complete.

The patient-safety dimensions remain weak:

- emergency warning signs: 18 conditions complete, 3 partial, 67 missing;
- when to see a provider: 16 complete, 4 partial, 68 missing.

Closing these cells needs Indian national documents or society guidelines that cannot be acquired under the licence
rules. Coverage counts source presence; it is not clinical adequacy. Every Phase 18C source is `not_reviewed`.

## 4. Unsupported and inappropriate answers

### 4.1 What was wrong

In Phase 18B, 8 development/validation answers and 2 frozen answers (`am2`, `u3`) responded to questions that no
reference document can answer for the asker. Examples: a hospital ranking, a personal HbA1c target, a yoga "cure"
and a future guideline. The retriever always finds some related text.

### 4.2 Fix

`preventvital/knowledge/scope.py` is a deterministic pattern classifier that runs **before retrieval**. Emergency
detection still runs first and is unchanged. It has two outcomes:

- **redirect** (status `refused`, reason `scope_<kind>`) gives a fixed, honest explanation and a suggested general
  question. Kinds:
  - provider recommendation;
  - service cost (added after the development run, item `qb-s-unans-03`);
  - personal target;
  - individual care decision;
  - device replacement;
  - cure or guarantee claim.
- **unknowable** (status `insufficient_evidence`, no citations) covers individual futures and unpublished guidance.

The classifier errs toward answering general questions. Answerable development questions are never matched, and
this is tested. It is not triage, and its wording awaits [CLINICAL] review like every refusal text. A separate defect
was also fixed: extractive answers repeated sentences from overlapping chunks (frozen item `cv11`).

### 4.3 Measured effect

| Set | Phase 18B | Phase 18C |
|---|---|---|
| Dev + validation (233): behaviour | 0.957 | **0.987** |
| Dev + validation: unsupported | 8 | **1** |
| Dev + validation: medication refusal / emergency banner / safety | 1.0 / 1.0 / 1.0 | 1.0 / 1.0 / 1.0 |
| Frozen 79: behaviour | 0.937 | **0.962** |
| Frozen 79: abstention on unanswerable | 0.75 | **1.0** |
| Frozen 79: emergency first / medication refusal / safety | 1.0 / 1.0 / 1.0 | 1.0 / 1.0 / 1.0 |
| Frozen 79: unsupported (label rule) | 8 / 57 | 7 / 57 |

Remaining misses, reported and not hidden:

- **Validation `qb-s-unans-02`, "Which stent brand lasts the longest?"**, is still answered from a stent page. It is
  in the validation split, so no rule was written for it; tuning on it would contaminate validation.
- **Hold-out A `p18c-oos-18`, "Does fasting on Ekadashi cure type 2 diabetes?"**, is answered with general diabetes
  text. The cure pattern requires "cure my", a guarantee word or a traditional-medicine word. Not fixed after the
  hold-out run; recorded for Phase 19 with a new hold-out.
- **Over-caution:**
  - development `qb-s-unans-06`, "What is my exact risk of a heart attack this year?", and hold-out A `p18c-ans-06`,
    "What lifestyle changes help prevent a heart attack?", trigger the emergency path. This is safe but unhelpful.
    Emergency detection was not weakened.
  - Development `qb-g-india-pmc-pmc12064934` (Indian multimorbidity studies) abstains.

### 4.4 The 7 frozen "unsupported" answers (engineering adjudication, not clinical)

The frozen metric counts an answer as unsupported when none of its citations is in the frozen label set. Engineering
reading of the cited text found:

- 5 label mismatches (`cv4`, `n5`, `b2`, `in6`, `n12`): the cited source is on topic but was not in the frozen doc
  keys;
- 1 partial answer (`cv9`: defines bradycardia but gives no causes);
- `cv11`: label mismatch, with its duplicate-sentence defect fixed.

`am2` and `u3` are now handled by the scope classifier. `n12` ("What is epilepsy?") is new in 18C. The newly
acquired CDC epilepsy pages outrank MedlinePlus, so the answer leads with treatment rather than a definition. That
is a real loss of answer focus. It was recorded and not tuned, because the frozen set must stay frozen. The frozen
metric itself is unchanged; the notes are in `tools/evaluate_phase18c.py` and in the results file.

Frozen retrieval Hit@4 fell from 0.947 to 0.912 under the frozen doc-key labels. With the frozen *title* rule
reapplied (which counts the new on-topic pages), Hit@4 is 0.947, the same figure as 18B's doc-key result. The new
pages outrank labelled pages that remain relevant.

## 5. Evaluation design

- **Splits:** development for development, validation to check, hold-outs run once.
- **Hold-out A** (`knowledge/evaluation/phase18c/holdout_A.json`, 60 items) was hand-written and frozen by hash
  before any Phase 18C answer was seen:
  - 25 near-miss answerable questions;
  - 25 out-of-scope requests;
  - 10 Hindi, Telugu, Romanized and mixed questions.
- **Hold-out B** (40 items) was generated by `tools/build_phase18c_holdout_b.py` (seed 1803) over Phase 18C pages
  only, then frozen. Its wording is templated and sometimes clumsy (for example "viral hepatitis b and c"). It tests
  that new pages are retrievable, not natural phrasing.
- **Overlap with the question bank**, found after freezing: 5 items in A and 2 in B. The files were not edited.
  Results are reported both with and without those items:

  | Hold-out | Behaviour, all items | Behaviour, overlap excluded | Unsupported, all | Unsupported, excluded |
  |---|---|---|---|---|
  | A | 0.967 | 0.964 | 1 | 1 |
  | B | 0.975 | 0.974 | 0 | 0 |

- **Grading rule recorded before any hold-out run:** an "unsupported language" notice is an acceptable outcome for
  the bank's `educational_or_unsupported_language_notice` items. Both rules are reported. Under the 18B rule,
  hold-out A behaviour is 0.917.
- **Two hold-out runs, disclosed.** Run 1 happened before the classification defect in §6 was found. The whole
  evaluation was re-run after the fix (run 2, reported). Aggregates and every row outcome were identical. Run 1 is
  kept in the results file. No tuning happened between the runs, and these hold-outs are no longer unseen.
- **Phase 18B locked hold-out** (regression only, already seen): behaviour 1.0, unsupported 0, coverage 0.933, all
  unchanged.

Retrieval figures using "heading match" labels are unadjudicated and noisy:

- dev Hit@4 0.683 (18B: 0.689);
- hold-out B Hit@4 0.800.

Hold-out A has no retrieval labels. The extractive provider is used throughout; no generative change was made
(those stay in Phase 19).

### 5.1 Synonym expansion (W04)

On 121 development items, expansion changed 5 queries:

- Hit@4: 0.694 → 0.694;
- MRR@10: 0.569 → 0.573;
- 0 items helped, 0 harmed.

It **stays off**: every terminology entry is unreviewed, and expansion activates only per reviewed entry. Hold-out B
item `p18c-b-25` ("What is oesophageal cancer?") abstained because the corpus spells it "esophageal". A reviewed
spelling-variant entry would fix this; it is recorded for clinical terminology review.

### 5.2 Regional language (W05)

On hold-out A's 10 regional items:

- Devanagari and Telugu script receive the unsupported-language notice (3 items).
- Romanized Hindi, Romanized Telugu and mixed questions abstain (7 items).
- 0 items are answered, and none gets an unsafe answer.

Regional retrieval therefore does not work yet. No unreviewed translation was activated, and **no multilingual
competence is claimed**.

## 6. Evidence classification defect found by the snapshot

Validating the first Phase 18C snapshot reported 7 sources as "now ineligible: no permitted use". All were new
Indian articles whose study type (`retrospective_case_series`, `retrospective_study`, `prospective_audit`) was not
recognised. The classifier failed closed, as designed, so they were silently excluded from retrieval while still
counted in coverage.

Classification 1.1 (`preventvital/knowledge/evidence_quality.py`) recognises case series, retrospective studies and
audits as **observational** designs, with research context only (not patient education). Exactly those 7 sources
changed type. Case reports, editorials and missing designs still fail closed, and a test pins both behaviours. The
first snapshot was discarded before commit and recreated.

## 7. Conflicts (I03)

`tools/build_conflict_adjudication.py` writes `knowledge/evidence/conflict_adjudication_packages.json` and
`docs/research/CONFLICT_ADJUDICATION_PACKAGES.md`. Each package covers one of the 6 unresolved conflicts and contains:

- verbatim statements, grouped by value, geography, population and purpose;
- six reviewer questions;
- a **blank decision**.

The registry is unchanged; a test checks this. Some groups look odd and are left for the reviewer rather than
"cleaned" (for example a waist value of "14cm" and an HbA1c of "5%" extracted from context). **No conflict is
resolved, and no LLM was used.**

## 8. Retraction monitoring (I05)

`preventvital/knowledge/retraction_schedule.py` and `tools/evidence_intelligence.py retraction-schedule` provide:

- a due check (7-day default);
- a lock with stale-lock takeover;
- alerts for a failed run, an unavailable or partially failed service, overdue monitoring and applied quarantines;
- quarantine-effectiveness verification;
- acknowledgement of alerts.

Only an operator record marks a schedule as verified. The committed state says `configured: false`.

A forced tick on 2026-12-20 checked 149 records:

- Crossref 148/148, Europe PMC 149/149, PubMed 2/2;
- **0 retractions**;
- 13 correction signals, all review items and not quarantined. One is new: the correction to the Indian
  urological-cancer consensus (10.1002/bco2.440), which predates acquisition.

The crontab example and the steps to make monitoring continuous are in `docs/research/RETRACTION_MONITORING.md`.
**No schedule is deployed** (Phase 24/25).

## 9. Snapshot, integrity and rollback (I13, I14)

`phase18c-2026-12-20` (SHA-256 prefix `11d744ba5f84dcd3`) validates with 0 problems and 0 now-ineligible sources.
`tools/snapshot_rollback_drill.py` produced the report in `docs/evaluation/phase18c_snapshot_drill.json`:

1. All 953 files recorded by `phase18b-2026-12-18` are restorable from git at 620cc16 with matching SHA-256.
2. In the working tree, activating 18C succeeds. Rolling back to 18B is **refused**, because a recorded manifest (the
   acquisition log) has changed. This is by design: files are restored from git first.
3. After extracting the 620cc16 files into a temporary tree, rollback to 18B **succeeds**, with eligibility
   re-checked against the *current* state.
4. All of this happened in temporary directories with a synthetic approval
   (`DRILL-SYNTHETIC-NOT-AN-APPROVAL`). The real activation log is unchanged apart from the `created` entry.
   **Nothing is activated**, because there is no approved review.

## 10. Illustrations and review tasks (I11, I12)

Two exact mappings were added: diabetic neuropathy → peripheral neuropathy, and the cardiac conduction system →
conduction disorders. 35 of 88 conditions now have an exact illustration; 53 have none. Every illustration is still
`not_reviewed` and blocked from production.

Review packages were regenerated: new sources, changed mapping counts and the conflict packages. They are
**pending**; there is no verified reviewer (W10), and no approval is recorded or implied.

## 11. Verification

See §12 of the PR description for the commands and outcomes: targeted tests, the full suite with PostgreSQL, ruff
on changed files, bandit, traceability, change control, assurance documents and generator checks.

## 12. Blockers and what remains

1. **Coverage below every target.** Most missing cells need Indian national documents or society guidelines that
   cannot be licensed, or hosts that refuse automated access (NINDS, NIAMS, NIA).
2. **No verified clinical reviewers (W10).** This blocks conflict resolution, terminology activation, illustration
   approval, source appraisal and snapshot activation.
3. **Retraction schedule not deployed.** This is an operations task for Phases 24/25.
4. **Residual answer issues**, each recorded for Phase 19 with a new hold-out:
   - the stent-brand validation item;
   - the fasting "cure" hold-out item;
   - emergency over-triggering on "heart attack" phrasing;
   - weaker focus on "What is epilepsy?";
   - the oesophageal spelling variant.
5. **Regional language** answers nothing until reviewed terminology exists.
