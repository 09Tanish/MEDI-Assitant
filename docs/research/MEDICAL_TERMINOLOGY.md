# Medical terminology and controlled query expansion (Phase 18B, I07)

Status: **implemented and technically verified.** Every terminology entry is **unreviewed and inactive**, so the
production query path is unchanged.

## Terminology v2

`knowledge/terminology/terminology_v2.json` (version 2.0.0, built by `tools/build_terminology_v2.py`, `--check` in
CI) extends the Phase 18 v1 file (103 terms). v2 separates what v1 mixed:

| Field | Expanded at query time? |
|---|---|
| synonyms (equivalent wording) | yes, once the entry is reviewed and active |
| patient terms, spelling variants | yes, once reviewed and active |
| abbreviations | only when unambiguous; ambiguous ones (CA, CR, MS, ICD, PE, CHD, …) never resolve to one meaning |
| narrower, broader | **never** (hierarchy, not equivalence) |
| related_not_equivalent | **never** (tests vs conditions, TIA vs stroke, …) |
| previous names | yes (NAFLD → MASLD), once reviewed |
| regional forms | see MULTILINGUAL_TERMINOLOGY.md |

A global `non_equivalences` list holds pairs that may never be expanded into each other. **Cardiac arrest and
myocardial infarction are the first entry**, and the check runs again at expansion time, not only at build time.

## Controlled expansion

`preventvital/knowledge/terminology_service.expand(query)`:

* never rewrites the user's words: it returns the original query plus the added terms, each with the entry and
  relation that produced it, and the terms it refused to add;
* does not expand negated mentions ("no chest pain", "without high BP", "nahi"), so expansion cannot turn a negated
  symptom into a positive query;
* at runtime uses only entries with `review_status: reviewed` and `active: true` (none). `include_unreviewed=True`
  exists only for the offline experiment below and is never enabled by configuration.

## Evaluation of expansion

`tools/evaluate_phase18b.py` (`terminology_expansion`) compares the original and the expanded query on the
question-bank development split (heading-match labels, unadjudicated). Results are in
`docs/evaluation/phase18b_results.json` and docs/architecture/PHASE18B_EVIDENCE_INTELLIGENCE.md §7. Expansion changed
5 of 121 queries and did not improve retrieval, so runtime expansion stays off. Activation would be per reviewed entry.

## Code systems and licensing

| System | Status | Reason |
|---|---|---|
| MeSH | descriptor UI verified for 94 of 103 terms via NCBI E-utilities (db=mesh); 8 no unique match, 1 lookup failed | MeSH is free to use under NLM terms; lookups cached with date |
| UMLS | not mapped | requires a UMLS licence (UTS account) |
| SNOMED CT | not mapped; blocked (Phase 20, W07) | requires a SNOMED licence; India's membership and the NRCeS terms were not verified from this environment; see `docs/standards/SNOMED_LICENSING.md` [LEGAL] |
| LOINC | unverified candidates only (Phase 20) | free licence with terms of use; candidate mappings in `preventvital/dataquality/loinc_mappings.json` are not verified against a release and are not used in exchange or decisions |
| ICD-10 / ICD-11 | not mapped | WHO licence terms; icd.who.int is not reachable from this environment |
| MedlinePlus Connect | not used | connect.medlineplus.gov is not reachable from this environment |

No code is guessed. Unverified systems are recorded as `not_mapped` with the reason.

## Tests

`tests/knowledge/test_phase18b_language_and_eval.py`: cardiac arrest ≠ MI, runtime uses reviewed entries only,
original query preserved and negation respected, ambiguous abbreviations, MeSH status, generator `--check`.

## Review

The 50 highest-priority terms (emergency terms first) are review tasks in the `evidence_governance` package
(assurance item type `terminology_mapping`).
