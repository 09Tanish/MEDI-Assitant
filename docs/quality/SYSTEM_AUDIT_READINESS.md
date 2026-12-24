# System audit readiness package

**Audit subject: commit `f43e736297c86193b809a980a4995d3237037f26` (PR #27), frozen by the owner on 2026-12-23.** CI on it: runs
51275089077 and 51275078697, 12 of 12 jobs passed. Short overview: `SESSION_HANDOVER_SYSTEM_AUDIT.md`.

Prepared 2026-12-23 (Phase 25) for an independent auditor. It says where the evidence is, what it shows and what is missing.
**All data is synthetic or public. All evaluation sets were written by the developer unless stated otherwise.**

| Area | Best current evidence | What it does not show | Open items |
|---|---|---|---|
| Knowledge coverage | 43.0% of the coverage matrix (45.2% weighted); 85 of 88 conditions have India-specific evidence. `PHASE18C_KNOWLEDGE_COMPLETION.md` | Clinical review of any source | W01, W03, W10 |
| VITA reliability | Phase 19 hold-out and mandatory regression, `PHASE19_EVALUATION.md`; red team 108 answers, 0 problems after one fix | Independent questions; two emergencies in the hold-out were missed before a fix | W02, W24, W25 |
| Retrieval (RAG) | Frozen set Hit@4 93.0% (target 96.5%, **not met**); fresh hold-out English 98.5%, all languages 82.8% | Answers in Hindi or Telugu: these are not given | W04, W05 |
| Document reading (OCR) | 282 synthetic reports, release image: `PHASE25_FINAL_INTEGRATION.md` | Real reports or phone photographs; photos stay refused in production | W21, W23, W26, W27 |
| Data quality | `PHASE20_DATA_QUALITY_EVALUATION.md`, `phase20b_results.json`; no unsafe unit conversion | A set written by somebody else; clinical limits for old values | W13–W17, W19 |
| Cardiovascular methods | Published equations reproduced against reference examples; estimates off. `PHASE23_CLINICAL_RESEARCH_METHODOLOGY.md` | Validity in Indian patients; there is no cardiac arrest prediction by design | Clinical gates |
| User interface | Browser journey 66 of 66 on the release image | A usability study. One is planned, none was run | W09 |
| Accessibility | axe: 56 scans, 0 violations; keyboard checks from Phase 22 | A person with a screen reader; no WCAG conformance claim | W20 |
| Security and privacy | `PHASE24_SAFETY_SECURITY.md`, `THREAT_MODEL.md`, `DPDP_GAP_ASSESSMENT.md` | Penetration test, legal review, second sign-in factor for staff | W08 |
| Performance | `phase24_load_test.json`, `phase25_release.json` | Real infrastructure; no target load is agreed | W22 |
| Technical debt | List below | — | W12 |
| Clinical safety | 81 hazards, all open; safety case is a draft; no severity estimated by a clinician | Acceptance by a clinical safety officer | W10 |
| Interoperability | HL7 validator: R4 0 errors, ABDM 28 errors | Conformance; SNOMED CT licence | W07, W13, W18 |
| Operating cost | Estimate in `DEPLOYMENT_RUNBOOK.md` section 9 | A bill: nothing is deployed | Owner decision |

## Technical debt

(State when the audit began, 2026-12-23. Since then: ChromaDB and orjson removed, rate limits shared, style checks in CI, image 1.19 GB, 35 pull
requests. Current state: `docs/ROADMAP_STATUS.md` and `docs/audit/FINAL_POST_OPTIMIZATION_EVALUATION.md`.)

* 27 stacked pull requests wait for review. Nothing has been merged.
* One interface since audit package 6: the React app, and the original MediBot page.
* Rate limits live in one process, so only one web instance is possible.
* Python packages without fixes: ChromaDB, orjson, Pillow (nine advisories).
* The release label still says `0.13.0 R1-rc.1` from Phase 13. Builds can only be told apart by image digest and commit until the
  owner names a release.
* No code style tool runs in CI.
* The main JavaScript libraries and the image (2.05 GB) have not been reduced further.

## Weaknesses

28 recorded, **0 closed**. `docs/quality/WEAKNESS_REMEDIATION_REGISTER.md` holds the evidence for each. Those that engineering
alone cannot close: W01, W03, W05, W07, W09, W10, W13, W14, W16, W17, W18, W20, W21, W23, W25 and W26. They need reviewers, licences,
real data or a decision.

## How to repeat the checks

```bash
python -m pytest -q
```

```bash
python tools/change_control.py --check
```

```bash
python tools/check_traceability.py
```

The browser journey, load test and release drill need an isolated local container; see the header of each tool.

## Suggested order for the audit

1. Emergency handling and release gates. 2. Access control, erasure and backups. 3. Document reading on real, consented reports.
4. Answer quality with questions written by clinicians. 5. Accessibility with real users. 6. Hazards, with severity and
probability set by clinicians.
