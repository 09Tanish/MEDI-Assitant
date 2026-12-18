# Indian laboratory report formats (OCR-07)

**Scope statement.** This describes common layout conventions that the extractor was designed and tested against,
using **synthetic** reports only. It is **not** a survey of Indian laboratories, and no claim is made that reports
from any particular laboratory, or Indian reports in general, are supported. No real or scraped patient report was
collected, stored or used.

## Sources consulted (public pages and search snippets only; nothing downloaded or redistributed)

* Public sample/format pages of commercial laboratories and report atlases (for example a published "lab report
  atlas" page for India and one national chain's public sample report), read as search-result snippets only.
* NABL accreditation scope listings (ISO 15189) and the WHO Laboratory Quality Stepwise Implementation material and
  ICMR good clinical laboratory practice guidance, for what accredited reports are expected to contain.

These sources were used to choose conventions for the synthetic generator; none of their content is reproduced.

## Conventions handled

| Convention | Example (synthetic) | Handling |
|---|---|---|
| Four-column table | `Test Name | Result | Units | Bio. Ref. Interval` | header detection (MEDICAL_TABLE_EXTRACTION.md) |
| "Bio. Ref. Interval" / "Biological Reference Interval" | | anchored header patterns |
| H / L flags beside the value or in a column | `6.1 H`, `(L)` | separated from the value, kept as printed |
| Legacy and regional test names | SGPT/ALT, SGOT/AST, PCV, TLC, FBS, PPBS, Hb | catalogue aliases; unknown names stay unmapped |
| Colon lists in package reports | `Haemoglobin : 13.4 g/dL (Ref: 13.0 - 17.0)` | colon-line parser |
| Method under the test name | `Method: Hexokinase` | recorded as printed method (W15) |
| Specimen in the name or header | `Serum Creatinine`, `Sample Type: Plasma` | recorded as printed specimen |
| Multi-page with page footer | `Page 1 of 2`, repeated patient header | page order, missing pages, duplicates, mixed-patient quarantine |
| Units written informally | `mg/dl`, `gm/dl`, `ulU/ml` (OCR of µIU/mL) | catalogue unit aliases; unknown units are flagged, not converted |
| Sex/age-specific intervals | `M: 13-17  F: 12-15` | `stratified`: kept as printed, never compared |
| Category intervals | `Desirable < 200  Borderline 200-239  High >= 240` | `categorical`: kept, not compared |
| Accreditation marks, NABL logos, signatures | | ignored; signatures end the table |
| Comma decimals | `1,85` | `ambiguous_decimal` warning, never silently converted |

## Not handled / not tested

* Reports in Hindi or other Indian scripts (only English `eng` OCR data is installed).
* Handwritten values or handwritten corrections.
* Reports that are images embedded inside messaging-app screenshots with chat overlays.
* Graphs (e.g. HbA1c trend charts) and interpretive paragraphs.
* Two-column page layouts and rotated tables inside a page.

Real-report validation would need a separately approved privacy framework and a consented, de-identified dataset;
none exists in this project (weakness W16).
