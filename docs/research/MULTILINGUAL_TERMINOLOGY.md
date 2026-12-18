# Regional-language terminology (Phase 18B, I08)

Status: **research material only.** 51 regional forms recorded; **0 active, 0 reviewed.** PreventVital does not
claim multilingual medical competence. Advanced multilingual work belongs to Phase 19.

## What was added

Terminology v2 carries Hindi and Telugu forms for common cardiometabolic and emergency terms:

| Language | Romanised (Latin script) | Native script | Total |
|---|---|---|---|
| Hindi (`hi`) | 27 | 4 | 31 |
| Telugu (`te`) | 17 | 3 | 20 |

Examples: chest pain — *seene mein dard*, *chhati mein dard*, सीने में दर्द, *chaati noppi*, ఛాతీ నొప్పి; heart attack —
*dil ka daura*, दिल का दौरा, *gunde potu*, గుండెపోటు; low blood sugar — *sugar kam ho gayi*, *sugar taggipoyindi*.
Code-mixed forms ("heart attack aaya") are included because that is how many users write.

Every form records `language`, `script`, `provenance`, `review_status: unreviewed` and `active: false`.
**Provenance is stated plainly: "drafted for this project from common usage".** No form comes from a validated
medical glossary, and none has been checked by a native-speaking clinician [CLINICAL].

## Rules

* Unreviewed forms are never used at runtime, for retrieval or for emergency detection.
* **Unreviewed emergency translations are not activated.** Emergency detection keeps its own reviewed cue list
  (PR 8B `multilingual.py`), unchanged by Phase 18B. Regional forms of emergency terms additionally need a safety
  review before they could ever be activated.
* Questions in a non-Latin script still receive the existing "please ask in English" notice unless an emergency cue
  is detected, in which case the emergency response is given first.
* Romanised and native-script questions in the question bank carry language tags such as `hi-Latn` and `te`.

## Review

All 51 forms are review tasks in the `evidence_governance` package (assurance type `terminology_mapping`). A reviewer
must be a qualified clinician fluent in the language.

## Tests

`tests/knowledge/test_phase18b_language_and_eval.py`: regional forms carry provenance, are inactive and unreviewed,
and are not used by runtime expansion.
