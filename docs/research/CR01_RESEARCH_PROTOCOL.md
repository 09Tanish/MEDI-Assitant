# Phase 23 research protocol (CR-01)

Version 1.0, 2026-12-22. This is a targeted review by one engineering team. It is not a systematic review, and no
second reviewer screened the sources.

## Questions

1. Which published models could estimate cardiovascular risk for adults in India, and has any been tested there
   against real outcomes?
2. Which of them can be implemented exactly, legally, and with an authoritative check?
3. Is there a published method behind which a Vital Score could stand?
4. Can cardiac arrest be predicted for an individual?
5. What do the sources say about unit conversions, how old an input may be, and the six recorded guideline conflicts?

## Three kinds of statement, never mixed

| Kind | Meaning | Where it lives |
|---|---|---|
| Published evidence | A finding from a cited source | Registry `validation_evidence`, with a PMID or repository commit |
| Engineering decision | A choice made here for safety or feasibility | Architecture record and code |
| Clinical approval | A decision by a named, verified clinician | Approval records only. **There are none.** |

## Sources and selection

- **Order of preference:** the model's own paper or its authors' code, then guidelines and official bodies, then peer-reviewed
  external validation, then secondary sources (marked as such).
- **Searched:** PubMed and Europe PMC on 2026-12-22, the project's existing corpus, and official code repositories.
- **Included:** models named in the Phase 23 specification, plus any with outcome-based evidence in India.
- **Excluded:** calculators without a published equation, blog posts, and coefficients seen only in third-party code.
- **Access:** paywalls and bot checks were not bypassed. If only an abstract could be read, the registry says so.

## Quality and applicability

- Outcome-based validation outranks agreement between models, which outranks prevalence of a risk category.
- Calibration (are the percentages right?) is recorded separately from discrimination (is the ranking right?).
- Population, setting, follow-up, outcome definition and number of events are recorded for each study when stated.
- No formal PROBAST+AI rating is given. That needs the full texts and two trained reviewers.

## Licences

Coefficients are facts and are transcribed with a citation. Code is reused only under a clear licence (Globorisk: MIT,
notice kept). Journal text and tables are not copied. Unclear terms are marked [LEGAL].

## Reproducibility

- Every implemented equation has reference cases: `flask preventvital cardio reference`.
- Extraction and comparison scripts are committed: `tools/extract_globorisk.py`, `tools/globorisk_reference_grid.R`.
- Parameter files and registry entries are hashed. An approval is void if either changes.

## Limitations

Abstract-only reading for several key studies, including the Rishi Valley cohort; English-language sources only; possible
missed studies; no independent double extraction.
