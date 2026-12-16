# Model and knowledge change control (Phase 9B)

Status key: **[VERIFIED]** implemented and tested · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]**.

## 1. Why

Safety behaviour lives in a small number of files: emergency patterns, claim checks, prompts, lab parsing, clinical
governance, release gates and the governance registries. A silent edit to any of them can reintroduce a hazard
(HAZ-019). PreventVital has **no automatic retraining, no online learning and no self-modification**; every change
is a human code change that must be visible and backed by regression evidence.

## 2. Mechanism [VERIFIED]

`tools/change_control.py`, tested in `tests/assurance/test_change_control.py`.

* `TRACKED` lists the safety-critical artifacts (emergency detector, MediBot response generator, knowledge safety /
  emergency / multilingual / answer / claim checks / LLM / cardiac-arrest / retrieval / embeddings modules, config,
  lab parser / normaliser / catalogue, clinical governance and service, assurance gates and registry, health
  catalogue and calculations, every `governance/*.json` registry and every frozen evaluation manifest).
* `governance/change_control_baseline.json` stores the SHA-256 of each tracked artifact and an append-only list of
  change records.
* `python tools/change_control.py --check` exits 1 if any tracked artifact differs from the baseline without a
  record. **CI runs it on every push** ("Assurance checks" step), so an unrecorded change fails the build.
* `--record CHG-YYYY-NNN --summary … --rationale … --regression "tests/…; docs/evaluation/…" --hazards HAZ-…`
  accepts the current fingerprints and appends a record with, for each changed artifact, the previous and new
  fingerprints. The record cannot be created without regression evidence.
* Each record starts `approval_status: pending_review`, `approved_by: null`. Only an accountable reviewer changes it
  **[PENDING: reviewer role]**; the tool never approves.

## 3. Versioning [VERIFIED]

| Component | Version identifier |
|---|---|
| Claim checks | `claim-checks-1.0.0` (`preventvital/knowledge/claim_checks.py`) |
| Lab challenge | `lab-challenge-1.0.0` |
| Vital Score engine | `vital-score-1.0.0` |
| Intended use | `intended-use-0.1.0-draft` |
| Clinical configurations | `formula_id`/`rule_id` + `version` + SHA-256 (PR 4–7) |
| Knowledge sources | document version + content hash (PR 3/8) |
| Frozen eval sets | SHA-256 in each manifest |
| Release-gate decisions | capability fingerprint (stale on change) |

## 4. Regression requirements per change type [PROPOSED policy, VERIFIED tooling]

| Change touches | Must re-run and attach |
|---|---|
| Emergency patterns, safety, multilingual | `tools/evaluate_emergency.py` on v1 and v2 (no new FN allowed); `tests/knowledge/test_pr8_emergency.py`; `tests/assurance/test_emergency_eval.py` |
| Answer verification, claim checks, prompts, LLM | `tools/evaluate_claim_verification.py` (dev + hold-out); `tools/evaluate_phase8b.py` answer metrics; `tests/knowledge` |
| Lab parser, normaliser, catalogue | `tools/evaluate_lab_challenge.py` (no critical errors); `tests/labs` |
| Clinical governance, gates, registries | `tests/assurance`, `tests/interpretation`, `tests/score`, `tests/risk`, `tests/programs`; `tools/check_traceability.py`; `tools/build_assurance_docs.py --check` |
| Frozen set manifests | Not allowed except to add a new set; an edited set is refused by the evaluators |

## 5. Rollback [VERIFIED procedure]

Revert the commit that changed the artifacts; the change record shows the previous fingerprints, so `--check`
confirms the rollback restored them. Re-run the listed regression evidence. Release-gate decisions made against
the newer definition become stale automatically and must be re-recorded if still valid.

## 6. Records in this phase

`CHG-2026-001` establishes the baseline at the end of Phase 9B. It lists every tracked artifact as changed from
"none" and names the Phase 9B regression evidence. Status: `pending_review`.

`CHG-2026-002` is the first real use of the process. After the baseline, the full test suite caught a regression:
the new Phase 9B "not responding" pattern escalated *"My father is not responding to treatment for TB"* to an
emergency. The pattern now excludes "to treatment / therapy / medicines …" (the same exclusion PR 8B already
applies on the knowledge path). `--check` reported the unrecorded change to `chatbot/emergency_detector.py`
until the record was made. Both frozen emergency sets gave unchanged results. Status: `pending_review`.
