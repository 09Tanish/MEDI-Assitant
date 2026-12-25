# Phase 9B: clinical evidence, validation, safety and release control — architecture

Status key: **[VERIFIED]** built and tested · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[CLINICAL]/[LEGAL]**.

> Phase 9B builds the **mechanisms** that stop unvalidated clinical functions from running, measures the
> highest-risk functions honestly, and prepares the evidence a clinician, an ethics committee and a regulator
> would ask for. **It does not validate any clinical function, does not activate any score, risk, interpretation or
> program, and makes no regulatory or certification claim.** VITA personalisation was not started.

## 1. Components [VERIFIED]

```
governance/                      machine-readable registries (JSON, validated on load and in CI)
  intended_use.json              draft intended use
  capabilities.json              13 capabilities, enforcement class, required gates
  gates.json                     11 gates, decider role, independence constraints
  claims.json                    CLM-001..010 + prohibited CLM-P01..P05 with forbidden phrases
  hazards.json                   HAZ-001..023 (estimates not invented)
  datasets.json                  13 research datasets, access terms, never downloaded
  requirements.json              REQ-001..021 → implementation → test
  change_control_baseline.json   artifact fingerprints + change records

preventvital/assurance/
  registry.py     load + cross-validate registries; capability fingerprint
  gates.py        capability_status / release_problem / record_decision
  models.py       release_gate_decisions, incident_reports, review_items, review_decisions (migration 0011)
  service.py      incidents (encrypted, erasure hook), review portal (versioned, checksummed, COI, consensus)
  dashboard.py    measured results from committed files + five status levels
  stats.py        Wilson CI, binary metrics, percentiles, Cohen's kappa
  api.py          /api/v1/assurance/* and /api/v1/admin/assurance/*

pages: /validation (public research dashboard + incident form), /review (clinician/admin portal)

tools/
  evaluate_emergency.py            frozen-set emergency evaluation (both entry points)
  evaluate_claim_verification.py   adversarial claim-verification evaluation
  evaluate_lab_challenge.py        synthetic lab-extraction challenge
  change_control.py                --check (CI) / --record
  check_traceability.py            requirements, claims, evidence links (CI)
  build_assurance_docs.py          regenerates the four registry documents (--check in CI)

evaluation/emergency/, evaluation/claim_verification/   frozen sets + SHA-256 manifests
```

## 2. Release-gate enforcement [VERIFIED]

Each capability has an enforcement class:

| Class | Meaning | Capabilities |
|---|---|---|
| `release_checklist` | Live; gates are documentation of readiness, not a runtime switch | MediBot chat, knowledge answers, lab extraction, health tracking. **No longer used:** all moved to a runtime gate (audit package 1; `CHG-2026-046`, 2026-12-25) |
| `always_on_safety_net` | Live and cannot be switched off by a gate | emergency signposting |
| `runtime_release_gate` | **Refused in production** unless every required gate's latest decision is `passed`, by the right role, independent where required, and not stale | lab interpretation rules, Vital Score, risk rules, program matching |
| `not_implemented` | Always refused | WHO CVD risk, VITA personalisation |
| `prohibited` | Always refused; no decision can enable it | diagnostic output, medication advice |

The check is wired into every clinical configuration loader: `clinical/service.active_rules` (after the existing
synthetic-configuration refusal), `score/service.active_config`, `risk/service.active_rules`,
`programs/service.active_programs` and `active_policy`. In development and tests, synthetic configurations keep
working so the mechanisms remain testable; in production they are refused twice (synthetic and gate).

No code path records a gate decision automatically (tested by scanning the source); tests passing never pass a
gate. A decision is stale when the capability's fingerprint (its definition, gates and the intended-use version)
changes.

## 3. Data model — migration 0011 [VERIFIED]

| Table | Key columns | Notes |
|---|---|---|
| `release_gate_decisions` | capability_id, gate_id, decision (passed/failed/revoked), decided_by, decider_role, decider_name, attested, evidence_ref, rationale, capability_fingerprint, created_at | Append-only; latest wins |
| `incident_reports` | reporter_user_id (FK, SET NULL), capability_id, category, reported_severity, status, description (**encrypted**), triage (**encrypted JSON** history), triaged_by | Erased/anonymised with the account |
| `review_items` | item_type, ref, version, title, content (JSON, no patient data), content_checksum, required_reviewers, status, created_by | Unique (item_type, ref, version) |
| `review_decisions` | item_id, reviewer_user_id, decision, reviewer_name, qualification, comments, coi_declared, coi_details, content_checksum | Unique (item, reviewer) |

Encrypted columns are included in key rotation. Revision 0011 revises 0010; upgrade/downgrade tested on SQLite and
PostgreSQL.

## 4. Safety changes to live behaviour [VERIFIED]

All additive; measured in `docs/evaluation/EMERGENCY_VALIDATION.md` and `SEMANTIC_CLAIM_VERIFICATION.md`.

* Emergency detection: new patterns, hypoglycaemia escalation, one-edit misspelling tolerance, Hindi/Telugu
  stroke/overdose/self-harm cues, historical-mention downgrade on the knowledge path (crisis never downgraded), and
  the original `/api/chat` route now also runs the multilingual check.
* Claim verification: ten semantic rejection codes after the lexical check.
* Lab parser: `x10^n` multiplier preserved in units; warning for different patient names across pages.

## 5. Evidence levels on the dashboard [VERIFIED]

`/validation` shows, per capability: implemented, technically verified, clinically reviewed (an `evidence_review`
gate passed), clinically validated (`independent_clinical_validation` passed), authorised (`authorization`
passed). Today every capability shows *not* clinically reviewed, validated or authorised. Numbers come only from
committed result files; a missing file shows `not measured`.

## 6. Interoperability: FHIR and ABDM [PROPOSED architecture only]

Nothing is implemented; no ABHA number is collected; no external system is contacted.

| PreventVital data | FHIR R4 resource (proposed) | Notes |
|---|---|---|
| Confirmed lab result | `Observation` (category `laboratory`), `DiagnosticReport` for the report | `code` only from a reviewed LOINC mapping; until then local codes with `text` |
| Vital sign (BP, weight, height, pulse) | `Observation` with the FHIR vital-signs profile | Units as UCUM |
| Lifestyle (tobacco, activity, sleep) | `Observation` (social-history category) | Coding to be reviewed |
| Health profile conditions / medications (self-reported) | `Condition` / `MedicationStatement` with `verificationStatus = unconfirmed` | Self-report must stay marked as such |
| Consent | `Consent` | Mirrors PreventVital purposes |
| Uploaded report file | `DocumentReference` | Encrypted at rest |

ABDM: PreventVital could act as a Personal Health Record application linking to ABHA and receiving records via
consent-manager flows. That requires registration with the National Health Authority, ABDM sandbox certification,
and its own security and privacy assessment **[LEGAL]/[PENDING]**. Data received from ABDM would pass through the
same consent, encryption and "no interpretation without gates" rules.

## 7. Timebox and handover to the MVP track

Phase 9B engineering was limited to mechanisms, measurements and documents so that the January 4, 2027 MVP work
(personalised VITA, unified dashboard) can continue. VITA must register as a capability (`vita_personalization`,
currently `not_implemented`) and pass its gates before any personalised clinical output; its educational and
organisational parts can use the existing release-checklist path.
