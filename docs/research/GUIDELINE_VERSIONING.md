# Guideline version management (Phase 18B, I02)

Status: **implemented and technically verified.** No guideline version is clinically approved; none is `active`.

## Registry

`knowledge/evidence/guideline_registry.json` (built by `tools/evidence_intelligence.py build`, code in
`preventvital/knowledge/guidelines.py`) holds guideline *families* (one guideline across its editions). Each
version records organisation, version label, publication and effective dates, previous and replacement links,
status, the review reference that approved it, and, if retired or withdrawn, the reason. Every transition is
appended to the family's `history` with actor and time.

| State | Retrievable | Meaning |
|---|---|---|
| `current_unreviewed` | development collection only, as before | already in the corpus before Phase 18B; never presented as approved |
| `candidate` | **no** | newly detected version |
| `under_review` | **no** | sent to the review queue |
| `active` | yes | approved through the clinical review workflow |
| `superseded` | no | replaced by an approved newer version |
| `withdrawn` | **no, at once** | withdrawn or invalidated, even when no replacement is approved |
| `retired`, `rejected` | no | |

Rules enforced in code and tests:

* A new version never becomes active automatically. `candidate → under_review → active` is the only path to
  `active`, and the activation call needs an approval object that names an approved review item; the actor who
  activates cannot be one of the reviewers.
* Activation re-checks current eligibility (a quarantined or retracted source cannot be activated).
* Withdrawal is effective immediately and needs a reason; withdrawn guidance is excluded even if its replacement
  has not been approved, so users may get *less* guidance, never stale guidance.
* A state change alters the eligibility signature, which is part of the retriever cache key, so cached retrievers
  are invalidated at once (tested).

## Current state

51 families, 51 versions: 49 `current_unreviewed`, 2 `candidate` (RBSK *Diabetes in children* 2026 and the ICMR
gastric-cancer consensus, both acquired in Phase 18B and excluded from retrieval until approved). Active: 0.

## Tests

`tests/knowledge/test_phase18b_governance.py`: candidate not retrievable; approval required; reviewer/activator
separation; supersede; withdrawal without replacement; committed registry has no active versions; audit history.

## Limitation

Version detection relies on register metadata (titles, dates, `supersedes`). A new edition published by an
organisation is found only when it is acquired; there is no automatic watch of publisher websites.
