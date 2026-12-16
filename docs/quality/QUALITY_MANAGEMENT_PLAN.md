# Quality management plan — lightweight (Phase 9B)

Status key: **[VERIFIED]** in place · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]**.

> This is a lightweight plan that borrows the *structure* of ISO 13485 and IEC 62304 so that the evidence a
> regulated QMS would need is being produced from the start. **PreventVital has no certified QMS and claims no
> conformity** with either standard (`docs/regulatory/STANDARDS_APPLICABILITY.md`).

## 1. Scope

All PreventVital and MediBot code, governance registries, knowledge sources, evaluation sets and documentation in
this repository.

## 2. Roles [PENDING appointments]

| Role | Responsibility | Today |
|---|---|---|
| Product owner | Intended use, release decisions with the committee | Repository owner |
| Clinical safety officer | Hazards, safety case, `safety_assessment` gates | **Not appointed** |
| Clinical reviewers | Content, configurations, labels | **Not appointed** |
| Quality / regulatory lead | This plan, change-record approval, `regulatory_assessment` | **Not appointed** |
| Developers | Implementation, tests, evidence | Development team (AI-assisted) |

## 3. Processes and their evidence

| Process | How it is done | Evidence [VERIFIED unless marked] |
|---|---|---|
| Document control | Git history; every doc in `docs/`; generated registers rebuilt from JSON and checked in CI (`tools/build_assurance_docs.py --check`) | CI logs |
| Requirements | `governance/requirements.json` (REQ-001…REQ-021) | `docs/quality/REQUIREMENTS_TRACEABILITY.md` |
| Traceability | Requirement → implementation → test; claim → evidence; `tools/check_traceability.py` fails CI on a broken link | CI |
| Design verification | Unit/integration tests (pytest), PostgreSQL migration tests, browser E2E demos | `.github/workflows/tests.yml` |
| Risk management | Hazard register, safety case | `docs/safety/HAZARD_REGISTER.md`, `docs/clinical/CLINICAL_SAFETY_CASE.md`; estimates **[PENDING]** |
| Change control | Fingerprints + records + CI check | `docs/quality/CHANGE_CONTROL.md` |
| Release | Capability gates with role-based decisions | `governance/gates.json`, `/validation` |
| SOUP / dependencies | Pinned requirements; `pip-audit` and `bandit` in CI | `docs/security/scan_results_phase9b.json` |
| Problem resolution / CAPA | Incident reporting and triage linked to hazards; fixes via change control | `docs/safety/INCIDENT_RESPONSE.md` |
| Post-market surveillance | Incidents, consented aggregate monitoring, no automatic retraining | Protocol P-10 **[PROPOSED]** |
| Supplier control | Knowledge sources: licence + provenance register; model weights: recorded model ids | `docs/research/SOURCE_ACCESS_AND_LICENSING.md`; HF revision pinning **[gap]** |
| Training | — | **[UNAVAILABLE]** |
| Internal audit / management review | — | **[UNAVAILABLE]** |

## 4. Software lifecycle (IEC 62304-inspired) [PROPOSED]

1. Each feature starts with requirement ids and hazards it affects.
2. Implementation on a branch; one stacked PR per phase.
3. Verification: tests named in the requirement; evaluation runs for safety-critical changes.
4. Change record when a tracked artifact changes.
5. Release only through gates; documentation updated in the same PR.

Software safety classification (A/B/C in IEC 62304 terms) is **not assigned** — it depends on the regulatory
classification **[PENDING]**.
