# Privacy impact assessment — DPDP-oriented draft (Phase 9B)

Status key: **[VERIFIED]** implemented and tested · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[LEGAL]**.

> **Draft by the development team; not a legal opinion; no compliance claim.** PreventVital does not claim
> compliance with the Digital Personal Data Protection Act 2023 (DPDP Act) or any rules made under it. This
> assessment organises the facts a data-protection professional needs **[LEGAL: review required]**. The data
> inventory and consent model are in `docs/security/DATA_PRIVACY.md`; this document assesses risk across them.

> **Continued on 2026-12-25** in the [Phase 16 privacy papers](../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md): keeping, breach plan, processors, transfer, risks P13 to P19.

## 1. Processing overview [VERIFIED]

| Processing | Personal data | Basis (proposed) | Where |
|---|---|---|---|
| Anonymous MediBot chat | Message text and the optional profile, for six hours after the last use; longer only when the visitor chooses to save | To be decided, because it is stored since audit package 6 **[LEGAL]** | DB, encrypted with a key that only the browser's cookie holds; not in backups |
| Account | Email, password hash, profile | Contract / necessary for the service requested | DB |
| Health profile, labs, vitals, lifestyle (PR 1–9) | Health data | Separate, specific, not-preselected consents per purpose | DB, encrypted (Fernet, `pv1:` prefix) |
| Knowledge Q&A history | Questions | Consent `conversation_memory` | DB, encrypted |
| Clinical outputs (scores, risks, matches) | Derived health data | Gated; not produced in production today | — |
| Safety incident reports (Phase 9B) | Free-text description, possibly health data | Legitimate safety purpose + user action **[LEGAL]** | DB, encrypted; erased with account |
| Review portal (Phase 9B) | Reviewer identity, qualifications, decisions | Contract with reviewers **[LEGAL]** | DB; **no patient data permitted** (enforced) |
| Audit log | Ids, actions, HMAC of IP | Security | DB, no content |

## 2. Risk assessment

| # | Risk | Likelihood / impact | Controls in place [VERIFIED] | Residual / gaps |
|---|---|---|---|---|
| P1 | Unauthorised access to another user's health data | — | Per-user ownership checks on every route; tests for cross-user access; clinicians/admins have no patient-record endpoints (`tests/assurance/test_access_control.py`) | No penetration test **[UNAVAILABLE]** |
| P2 | Staff role misuse | — | Staff roles only via CLI grant, never via registration (tested); every staff action audited | Access review process **[PENDING]** |
| P3 | Database or backup disclosure | — | Field-level encryption of health data; key from environment; key rotation command (covers Phase 9B tables) | Key management service, backup encryption are infrastructure tasks **[PENDING]** |
| P4 | Health data sent to third parties / AI services | — | No external AI calls; local models only; `third_party_ai_processing` consent required before any future call; raw reports never sent | — |
| P5 | Logs containing health content | — | Report contents, chat text, incident text never logged; audit `details` keys allow-listed | Infrastructure log review **[PENDING]** |
| P6 | Re-identification via research datasets | — | No patient-level research data in the repo or the RAG index; dataset registry enforces it (`tests/assurance/test_datasets.py`) | Data-use agreements for future studies |
| P7 | Patient data leaking into governance artefacts | — | Review items refuse identifier keys, emails and Indian phone numbers | Free-text names cannot be detected reliably **[gap]** |
| P8 | Consent not freely given / bundled | — | Separate purposes, not pre-selected, withdrawal as easy as granting, dependent purposes withdrawn | Notice texts are drafts; translations **[LEGAL]** |
| P9 | Children's data | — | Personalised output out of scope for minors | Age gating and verifiable guardian consent not implemented **[LEGAL]** |
| P10 | Excessive retention | — | Erasure endpoints; incident text erased with the account | Retention periods for consent/audit/incident records **[LEGAL]** |
| P11 | Employer/insurer access | — | Employer sharing purpose cannot be enabled | — |
| P12 | Cross-border transfer | — | None performed | Hosting location decision **[PENDING]** |

Likelihood and impact are left blank on purpose: estimating them is the data-protection lead's task.

## 3. Data-principal rights [VERIFIED where implemented]

Access, correction, consent withdrawal, erasure of reports/profile/account are implemented (`DATA_PRIVACY.md` §4).
**Not implemented:** grievance redressal contact and process, nomination **[PENDING]**. Data export: in the API since 2026-12-25, legal check open.

**Pilot records (off):** an invitation keeps a digest of the address and of the code; a participant is a study number, state and versions. Answers to screening questions are never stored.

## 4. Actions before production [PENDING]

1. Legal review of this PIA and all consent notices (and their translations).
2. Appoint a grievance officer / contact; publish a privacy notice.
3. Decide retention periods; implement scheduled deletion.
4. Age gating and guardian consent, or an adult-only registration statement.
5. Breach-response procedure tied to `docs/safety/INCIDENT_RESPONSE.md`.
6. Independent security assessment (`SECURITY_VALIDATION_PLAN.md`).
