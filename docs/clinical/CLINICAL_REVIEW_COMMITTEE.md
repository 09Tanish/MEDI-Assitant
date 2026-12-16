# Clinical review committee and review portal (Phase 9B)

Status key: **[VERIFIED]** built and tested here · **[PROPOSED]** · **[PENDING]** decision owed ·
**[UNAVAILABLE]** · **[CLINICAL]/[LEGAL]**.

> **No committee exists and no member has been appointed.** This document defines the roles and the software that
> supports them. Nobody's name, qualification or approval is invented anywhere in the repository; the software
> records only decisions actually made by signed-in clinician accounts.

## 1. Proposed composition [PENDING: CLINICAL]

| Role | Responsibility | Minimum qualification (proposed) |
|---|---|---|
| Clinical safety officer (chair) | Owns the hazard register and the safety case; decides `safety_assessment` gates | Registered medical practitioner with patient-safety training |
| Cardiologist / physician reviewers (≥ 2) | Content review of knowledge sources, rules and configurations; independent dual review | Registered specialists (cardiology, internal medicine, endocrinology, nephrology as needed) |
| Laboratory medicine reviewer | Lab extraction labels, catalogue, units, reference ranges | Pathologist / clinical biochemist |
| Public-health / epidemiology member | Indian population applicability, dataset choices | Epidemiologist |
| Statistician | Sample sizes, analysis plans, metric interpretation | Biostatistician |
| Patient / lay representative | Comprehension, language, harms that matter to users | Lay member |
| Data-protection lead (non-voting) | DPDP review, privacy gates | Privacy professional |

Quorum, conflict-of-interest declarations, terms and minutes are decided at the first meeting. Membership will be
recorded in this file only once people have actually agreed to serve.

## 2. Review portal [VERIFIED]

`/review` (clinicians and admins) and `/api/v1/admin/assurance/review-items[/<id>[/decisions]]`, `/api/v1/admin/assurance/reviewer-agreement`:

| Rule | Enforcement | Test |
|---|---|---|
| Review items contain no patient data | Item payload schema rejects person-level fields; items describe rules, sources, configurations, eval items | `tests/assurance/test_review_portal.py` |
| Each item is versioned and checksummed | A decision names the version and SHA-256 it reviewed; a stale checksum is refused | same |
| One decision per reviewer per item version | Unique constraint `(item, reviewer)` | same |
| No self-review | The author of an item cannot decide on it | same |
| Conflict of interest | A reviewer declaring a conflict cannot decide | same |
| Consensus | An item is `agreed` only when the required number of independent reviewers agree; disagreement is shown, not averaged away | same |
| Inter-reviewer agreement | `GET /api/v1/admin/assurance/reviewer-agreement` reports Cohen's kappa with the shared-item count; withheld below `min_shared` | same |
| Clinician role ≠ patient access | Clinicians cannot read users' labs, vitals or chats through any endpoint | `tests/assurance/test_access_control.py` |
| Roles cannot be self-assigned | Public registration rejects role fields | same |

## 3. Release-gate decisions [VERIFIED]

Gate decisions (`POST /api/v1/admin/assurance/gates`, with an attestation and the decider's stated name) are recorded with the user id, role,
the registry fingerprint they saw, a rationale and evidence references. Rules:

* the decider must hold the gate's `decider_role` (`governance/gates.json`);
* a person who decided a gate cannot decide a gate listed as `independent_of` it (e.g., whoever recorded
  `evidence_review` cannot record `independent_clinical_validation`);
* a decision is stale when the capability's registry fingerprint changes (any edit to the capability, its
  gates or the intended-use version), so evidence must be re-reviewed after changes;
* decisions can be revoked; the latest decision wins; everything is audited.

## 4. What a reviewer is asked to do [PROPOSED]

Review packages from PR 8B (`docs/research/CLINICAL_REVIEW_PACKAGES.md`) plus Phase 9B items:

1. Emergency evaluation sets v1/v2: label each item independently (for kappa) — these labels then replace the
   developer's policy labels.
2. Claim-verification adversarial items: confirm the supported/unsupported label.
3. Knowledge sources awaiting review (never auto-approved).
4. Any future score, rule or program configuration, with its synthetic case matrix.

## 5. Decisions that only this committee can make [PENDING]

Intended-use approval; whether any personalised output ships; acceptance criteria for every study; severity and
probability estimates for hazards; Life's Essential 8 adoption; CVD model choice.
