# Unit conversion registry (Phase 20, DQ-03)

Files: `preventvital/dataquality/unit_registry.json` (v1.0.0, status `engineering_registry_not_clinically_approved`),
`preventvital/dataquality/units.py`, verifier `tools/verify_unit_registry.py`.

## Source

UCUM essence 2.3 (revision date 2026-12-08), SHA-256 `950c302a…0784`, retrieved 2026-12-18 from the UCUM GitHub
repository. The file is not redistributed. `python -I tools/verify_unit_registry.py ucum-essence.xml` checks the
7 SI prefixes, 7 customary definitions ([gr], [lb_av], [in_i], [ft_i], m[Hg], U, kat), that [IU] is arbitrary and
Cel / [degF] are special, and 8 registry ratios: **OK** on 2026-12-18. CI repeats the ratio checks without the file
(`test_registry_ratios_match_the_ucum_definitions_recorded_in_the_verifier`). UCUM terms of use: [LEGAL] review.

## Content

44 units in 16 dimensions, 81 aliases. Each unit records its UCUM code, dimension, exact factor to the dimension
base (a fraction) and its derivation. Both the display spelling (`mmHg`, `lb`) and the UCUM code (`mm[Hg]`,
`[lb_av]`) resolve.

## Rules

* Decimal input only; binary floats are refused (`invalid_value`).
* Exact power-of-ten factors move the decimal point: `1.20 g/dL → 12.0 g/L`, precision kept.
* Other factors (lb, in, mmHg→kPa, °C↔°F) keep the exact result (`unrounded`) and display input significant digits
  + 1, ROUND_HALF_EVEN (`dq-round-1`).
* **Never performed:** mass↔substance concentration (molar mass), % ↔ mmol/mol (HbA1c assay standardisation),
  mEq ↔ mmol (valence), catalytic ↔ mass, any [IU] ↔ non-[IU]. These return
  `requires_clinical_verification` or `arbitrary_unit_not_convertible`. There is no universal mg/dL↔mmol/L factor.
* The catalogue's analyte factors (for example glucose 18.016) are shown only as unverified references; the review
  worksheet lists all 9 for a clinical biochemist (`docs/standards/LOINC_REVIEW_WORKSHEET.md`).
* Never-equivalent pairs: IU/L vs U/L, % vs mmol/mol, mEq/L vs mmol/L.

## Known differences with existing code (documented, unchanged)

* The lab catalogue aliases `iu/l` to `U/L`. The registry treats them as never equivalent.
* The health catalogue's kPa→mmHg factor (760/101.325) differs from UCUM (133.3220 Pa) by about 3 ppm.

## Tests

`tests/dataquality/test_units.py` (58), benchmark conversion set (22 cases).

## Where the analyte factors live (audit package 3)

The analyte factors (for example cholesterol 38.6664 mg/dL per mmol/L) are stored once, in
`preventvital/dataquality/analyte_conversions.json`, and read through `preventvital/dataquality/constants.py`. A test
(`tests/labs/test_names_and_factors.py`) fails when a second copy appears in the code. They are still unapproved **[CLINICAL]**.
