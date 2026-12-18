# Population applicability (Phase 18B, I04)

Status: **implemented and technically verified; not clinically validated.**

## Profiles

`preventvital/knowledge/applicability.py` builds an applicability profile for each source from its register
metadata only: population and geography tags, audience, content kind and the condition scope recorded at
acquisition. Nothing is inferred from the text. Dimensions: geography, age group, sex, pregnancy, comorbidity, renal
function, hepatic function, care setting. `knowledge/evidence/applicability_summary.json` counts which dimensions
sources state.

Of 930 unique acquired sources, all state a geography; 133 state an age group, 37 sex, 39 care setting, 12 children,
15 older adults, 6 pregnancy, 106 India or South Asia; **none** states renal function, hepatic function or
comorbidity. Those dimensions are therefore *unknown* for every source, not "applies to everyone".

## Assessment

`assess(profile, context, consented=...)` compares a source with a person's context per dimension:
`compatible`, `incompatible` (the source is limited to a group the person is not in), or `unknown`.

* Personal context is used only when the caller confirms an authorised, consented purpose; otherwise the result is
  `not_assessed`.
* Missing characteristics are never filled in: no age from a name, no sex from a pronoun, no pregnancy from sex.
* Overall: `incompatible` if any dimension is; `compatible` only if every assessed dimension is; else `unknown`.

## Use in answers

Answers already add the Phase 18 note when a cited source states no applicability for a population named in the
question ("No cited source states that it applies specifically to: … ask a clinician"). Phase 18B does not rank or
filter by personal context: that would need clinical rules for which mismatches matter, which do not exist yet
[CLINICAL].

## Tests

`tests/knowledge/test_phase18b_governance.py`: consent required, unknown stays unknown, incompatible detection.
