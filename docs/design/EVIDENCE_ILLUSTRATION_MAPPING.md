# Evidence-to-illustration mapping (Phase 18B, I11)

Status: **implemented and technically verified.** No illustration is clinically reviewed; 94 of 95 are blocked from
production display.

## Mapping

`knowledge/evidence/illustration_mapping.json` (built by `tools/evidence_intelligence.py build`, `--check` in CI)
links each of the 95 registered illustrations to knowledge concepts and to the evidence behind them.

| Field | Meaning |
|---|---|
| `concept_ids_exact` | the illustration's topic tag equals a condition id: may be used for that condition's education page |
| `concept_ids_broader` | shares a broader topic (for example "heart"): recorded, **never** used for automatic display |
| `biomarker_ids` | biomarker pages it may illustrate |
| `evidence_doc_keys_sample`, `evidence_doc_count` | corpus documents for the concept |
| `allowed_contexts` | `condition_education_topic`, `biomarker_education` |
| `forbidden_contexts` | `personal_result_flag`, `risk_or_score`, `diagnosis_suggestion` |
| `clinical_review_status`, `production_status` | review state and whether production may show it |
| licence, attribution, alt text | from the illustration registry |

Mappings are not forced: conditions without an exact illustration stay unmapped.

| Figure | Value |
|---|---|
| Illustrations | 95 (64 with an exact concept, 8 with a biomarker, 22 unmapped) |
| Conditions | 88, of which 33 have an exact illustration; 0 rely on a broader association only |
| Licences | CC BY 3.0 90, CC BY-SA 4.0 2, CC BY-SA 3.0 1, public domain 2 |
| Production status | 94 `blocked_not_clinically_reviewed`, 1 `decorative_allowed` (the non-anatomical brand graphic) |
| Servier Medical Art assets | 0 |

## Rules

* **No disease is implied by illustration choice.** Illustrations appear only beside general education about a
  topic the user chose to read, never beside a personal result, a risk or score, or a suggested diagnosis
  (`forbidden_contexts`).
* **Unreviewed medical illustrations stay blocked in production.** The Phase 13 server policy is unchanged:
  production serves them only when a reviewer approves; research and demo builds show them with the label
  "Illustration only: not clinically reviewed".
* **Servier Medical Art** (CC BY 4.0) was not used. Its licence allows reuse with attribution, but each image would
  need a clinical review for the context in which it is shown, and none was needed to complete this mapping.
* All 95 mappings are review tasks in the `evidence_governance` package (assurance type `illustration`).

## Palette

The PreventVital palette (#7025B5 purple, #075BD5 blue, #EC289C magenta, #00BDE8 cyan, #F0E9FC, #EAF6FF) is defined as
design tokens in the frontend CSS and checked by a test. Medical illustrations keep their original colours:
recolouring anatomical artwork to brand colours could change its meaning and would need its own review.

## Tests

`tests/knowledge/test_phase18b_language_and_eval.py`: exact vs broader mapping, forbidden contexts, blocked status,
no Servier assets, palette tokens present; `tools/illustrations.py --check / --verify-originals` in CI.
