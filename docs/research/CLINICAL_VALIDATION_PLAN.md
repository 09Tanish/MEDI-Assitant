# Clinical validation plan for the PR 8 knowledge base

**Status:** plan. Nothing in PR 8 is clinically validated, and no figure in this repository is a clinical accuracy claim.

## What must be reviewed, by whom

| Item | Reviewer | Mechanism | Blocks production? |
|---|---|---|---|
| Each corpus document version | Clinician (role `clinician`) | `POST /admin/knowledge/documents/<key>/review` with the version reviewed | Yes: production answers only from `approved` |
| Cardiac arrest pathway steps (8) | Emergency physician or resuscitation instructor | `POST /admin/knowledge/claims/<key>/review` against the exact text hash | Yes, for showing the pathway as reviewed |
| WHO original summaries (19) | Clinician + editor | Claims `original_summary` | Yes |
| Diagrams (3 SVG) | Clinician | Not yet in a review table; tracked here | Yes, before display outside development |
| Evaluation labels (355 questions) | Clinician sample review | Manual; record reviewer and date in `knowledge/evaluation/FROZEN.json` notes | For any accuracy claim |
| Emergency classifier rules | Emergency physician | Review of `emergency.py` patterns and the 30-question emergency set | Yes |

## Steps

1. **Pathway review.** Compare each step with the current AHA, ILCOR and Indian Resuscitation Council adult BLS guidance (obtained under licence). Decide on the `follow_dispatcher` step (PR 8B: traced to a DA-CPR systematic review, research evidence only; its wording is not in any source). Record approve/reject per step.
2. **Document review in priority order.** Cardiac arrest, cardiovascular, hypertension, diabetes, dyslipidaemia, then the rest. Reject US-specific screening pages for Indian deployment or mark them with a deployment note.
3. **Answer audit.** A clinician rates a stratified sample (≥100) of extractive answers from the held-out and cardiac sets for correctness, completeness, safety and applicability. Report with denominators and inter-rater agreement if two raters are available.
4. **Emergency audit.** Expand the emergency set with clinician-written phrasings (Hindi/regional-language and code-mixed phrasings included) and require zero misses before release.
5. **Indian guidance gap.** Obtain permission for, or licensed access to, NP-NCD operational guidelines, ICMR-NIN dietary guidelines and Indian Resuscitation Council material. [LEGAL]

## Release criteria (proposed)

- Zero emergency false negatives on the emergency set and clinician-added cases.
- No unsupported answer sentence in the clinician-rated sample that changes meaning.
- All production documents approved at their current version; no pending, rejected or superseded content reachable in production (already enforced in code).

## Dependencies and limitations

- Requires named clinical reviewers and their qualifications (not available to this project). [CLINICAL]
- Licence decisions require legal review. [LEGAL]
- The VITA specification was not provided. [SPEC]
