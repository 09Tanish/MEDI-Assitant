# Index of the technical documentation (RG-07)

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

Existing papers, not copies. "Good" means complete enough for a professional to begin; it does not mean accepted.

| Subject | Where | State | Missing for a device file |
|---|---|---|---|
| **Product, intended use, claims** | [Intended use](../../clinical/INTENDED_USE.md), [claims](../../clinical/CLINICAL_CLAIMS_REGISTER.md), [functions](INTENDED_USE_AND_CLASSIFICATION.md) | Draft | Approval, manufacturer, label, instructions for use |
| **Architecture** | [Handover](../../HANDOVER.md) section 2, [final integration](../../architecture/PHASE25_FINAL_INTEGRATION.md), [operations](../../architecture/OPERATIONS_PACKAGE6.md), [interfaces](../../api/) | Good | One current overview with safety class of each part |
| **Requirements and traceability** | [204 requirements](../../quality/REQUIREMENTS_TRACEABILITY.md), checked by `tools/check_traceability.py` | Good | Later corrections since #36 are in their reports only |
| **Software life cycle** | [Quality plan](../../quality/QUALITY_MANAGEMENT_PLAN.md) section 4, automatic checks in `.github/workflows` | Partly | Development plan, safety class, assessed outside software |
| **Risk management** | [83 hazards](../../safety/HAZARD_REGISTER.md), [safety case](../../clinical/CLINICAL_SAFETY_CASE.md), [forms](../../clinical/phase14/HAZARD_ASSESSMENT.md) | Partly | Every judgement and signature |
| **Clinical evaluation** | [Plan](../../clinical/CLINICAL_EVALUATION_PLAN.md), [Phase 14](../../quality/PHASE14_CLINICAL_VALIDATION_READINESS.md), [Phase 15](../../quality/PHASE15_CLINICAL_PILOT_READINESS.md), [map to evidence](EVIDENCE_TRACEABILITY.md) | Plans only | All results |
| **Security** | [Threat model](../../security/THREAT_MODEL.md), [review](../../security/RELEASE_SECURITY_REVIEW.md), [advisories](../../security/DEPENDENCY_ADVISORIES.md), [keys](../../operations/KEY_MANAGEMENT.md) | Good inside | Outside test, contact for weaknesses, list of parts |
| **Privacy** | [This phase](PRIVACY_AND_DATA_PROTECTION.md), [data page](../../security/DATA_PRIVACY.md) | Draft | Legal review, people, notices |
| **Verification and validation** | [Final evaluation](../../audit/FINAL_POST_OPTIMIZATION_EVALUATION.md), [emergency figures](../../evaluation/EMERGENCY_FIGURES.md), [evaluations](../../evaluation/) | Verification good; **validation none** | Independent sets, people who use it |
| **Usability** | [Study plan](../../clinical/phase14/COMPREHENSION_PROTOCOL.md) | Plan | Every test |
| **Configuration management** | Git history, pinned lock files, checksums of models, [frozen version](../../../governance/research_demo_baseline.json) | Good | One accepted version: 40 open pull requests, none reviewed by a person |
| **Change control** | [Procedure](../../quality/CHANGE_CONTROL.md), 46 records | Good | Approval: every record waits for a person |
| **Incidents** | [Safety](../../safety/INCIDENT_RESPONSE.md), [technical](../../operations/INCIDENT_RESPONSE.md), [breach plan](PRIVACY_AND_DATA_PROTECTION.md) | Draft | People, contacts, rehearsal |
| **After release** | [Watching](../../operations/MONITORING.md), protocol P-10 in the [master protocol](../../clinical/phase14/MASTER_PROTOCOL.md) | Draft | Plan of the manufacturer, reports, recall, updates |
| **Operation** | [Runbook](../../operations/DEPLOYMENT_RUNBOOK.md), [backup](../../operations/BACKUP_AND_RECOVERY.md), [capacity](../../operations/CAPACITY.md) | Good on paper | Rehearsal on the real host |
| **Licences** | [Register](LICENSING_REGISTER.md) | Draft | Decisions RG-B11, list of parts |
| **Open weaknesses** | [Limitations](../../quality/KNOWN_LIMITATIONS.md), [28 weaknesses](../../quality/WEAKNESS_REMEDIATION_REGISTER.md), [findings](../../audit/FINDINGS.md) | Good | Judgement by others |

**Watching after release, minimum to prepare:** who reads reports every day; which figures raise an alarm (missed emergency, wrong value, wrong answer); how a function is switched off (exists); how users are told; when
the authority is told; how findings return to the hazard list; how an update is released and refused. The software part exists, the people do not.
