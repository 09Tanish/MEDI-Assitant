# Medical table extraction (OCR-05)

Implementation: `preventvital/labs/docintel/layout.py`, `pipeline.py`.

## Approach

Laboratory reports are tables more often than not, but rules, cell borders and spacing vary widely, and on
photographs the rules are partial or curved. The extractor therefore works from **words with boxes**, for both
native PDF text layers (PyMuPDF words) and OCR output, and not from drawn rules.

1. **Rows.** Words are grouped into rows by vertical centre (within 0.45 of the median word height), after
   preprocessing has straightened the page. Within a row, words are joined left to right; a gap wider than
   1.1 word heights separates phrases.
2. **Header detection.** A row is a header if its phrases can be segmented (dynamic programming over consecutive
   words) into at least three distinct known labels, including a test-name label and a result label. Labels:
   name (`Test`, `Test Name`, `Investigation`, `Parameter`…), result (`Result`, `Observed Value`, `Value`…), unit
   (`Unit(s)`, `UOM`), range (`Bio. Ref. Interval`, `Biological Reference Interval`, `Reference Range`, `Normal
   Range`…), flag, method. Patterns are anchored, so free text containing "reference" is not a header. Rows with
   more than 16 words are never headers.
3. **Column assignment.** Each label's x-position becomes a column boundary. Words below the header go to the
   column whose span contains their centre.
4. **Continuations.** A row with a name but no result directly under a result row is treated as a name
   continuation. A `Method: …` line under a row becomes that row's method. Section titles (a lone name with no
   value, e.g. "LIPID PROFILE") set the section and are not results.
5. **End of table.** `End of report`, `Page n of m`, signatures and pathologist lines end the table.
6. **Fallbacks for rows outside a detected table.**
   * Colon lists, common in Indian package reports: `Haemoglobin : 13.4 g/dL (Ref: 13.0 - 17.0) [L]`.
   * The legacy line parser (`labs.parser`), applied line by line.

   Fallback rows are marked `association: line_pattern`, and on OCR pages their row is a mandatory check.
   Metadata lines are never results: patient/sample/report labels, contact details, "Reported:" and
   "Collected:" lines, and any date-shaped value.
7. **Guard shared with the legacy parser.** A row whose name is not in the catalogue and has neither a unit nor a
   printed interval is not treated as a result.

## What is not done

* No value is moved between columns to "fix" alignment. A value that cannot be attributed reliably is flagged
  (`table_association_uncertain`), not guessed.
* Multi-column page layouts (two tables side by side) are not reconstructed; such pages fall back to line parsing
  and are flagged for review.
* Rotated tables inside an upright page and tables that continue across pages with a repeated header are handled
  only page by page.

## Measured

See `docs/evaluation/PHASE21_OCR_BENCHMARK.md` (row association is part of complete-observation accuracy; the
benchmark scores name, value, unit and interval together).
