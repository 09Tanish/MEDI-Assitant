# Clinical safety case (Phase 9B, draft)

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

## 3. Hazards [VERIFIED register; estimates UNAVAILABLE]

23 hazards in `governance/hazards.json`, rendered in `docs/safety/HAZARD_REGISTER.md`. Each has causes, controls,
verification and a capability. **Severity, probability and residual risk are recorded as `not_estimated` /
`not_evaluated`** because no clinician has estimated them; the registry validator rejects a numeric severity
without a stated basis (`tests/assurance/test_registry.py::test_hazard_severity_cannot_be_invented_without_a_basis`).

## 4. Known weaknesses (honest list)

1. Every evaluation set was written by the developer. No independent, clinician-labelled set exists.
2. Hindi and Telugu emergency coverage was 0% on the original chat path before Phase 9B; the fix is verified only on
   developer-written sentences.
3. Phone photos of lab reports are refused (0/6 values extracted). Safe, but a usability gap.
4. Two dependency advisories without fixes (chromadb, orjson) — `SECURITY_VALIDATION_PLAN.md`.
5. No penetration test, no DPDP legal review, no clinical safety officer.

## 5. Conclusion today

G1, G5 and the mechanisms of G7 are technically supported. G2–G4 are partly supported. G6 and G8 lack external
evidence. **The safety case does not support any clinical capability release.** It supports continuing to offer
the education, record-organisation and emergency-signposting functions that were already live, with the controls
listed, while the pending items are completed.
