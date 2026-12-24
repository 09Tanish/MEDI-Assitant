# Medical report experience (Phase 12, §12–§13)

Page: `/labs` (`frontend/src/pages/LabsPage.tsx`). The earlier page was removed in audit package 6.

## Workflow preserved

Upload (PDF / text-layer documents), extraction, review, per-value correction and confirmation use the same Phase 2
endpoints as before. Nothing is inferred from an unconfirmed report: unconfirmed reports show "Waiting for your
review" and are excluded from every count, chart and summary. Corrections replace the value in the same observation
row (never a second row), so nothing is counted twice. The value read from the report is kept next to the
correction and shown during review ("read as …"), and the original file stays available ("Never silently
overwrite original report values"). Mobile-photo extraction stays disabled: the page reads the
server's `data-photo-uploads` flag, which is off, and the upload accepts documents only.

## "Understand Your Report in 2 Minutes"

Shown for each confirmed report. Data: `GET /api/v1/labs/reports/<id>/summary` (`interpretation.service.report_summary`).
The summary is a count over the **existing** deterministic result cards. It adds no clinical calculation.

| Block | Content | Source |
|---|---|---|
| Header | Laboratory name, sample date, confirmation date, "Confirmed by you" | Report metadata |
| Counts | Total confirmed results; within / below / above the printed range; differs from printed expected result; comparison unavailable | Deterministic comparison state of each card |
| Distribution chart | `ReportDistributionDonut` with a full table alternative | Same counts |
| Laboratory flags | Results the laboratory flagged; "Lab marked critical" in red first, with the 112 link | Printed flag on the report |
| Outside the printed range | Names, values, ranges, each with a status badge | Deterministic comparison |
| Missing information | Missing sample date, units, ranges and laboratory name; each unavailable comparison with its reason | Report and card fields |
| Compatible historical changes | Previous compatible result and the numerical difference, or why there is none ("No earlier result", "Different unit") | Existing trend history (same test, same unit, plotted values only) |
| Discussion points | Neutral, templated questions to discuss with a doctor for flagged, outside-range and unavailable results | Fixed templates; no generated text |

## Biomarker cards (§13)

`BiomarkerEducationCard`, one per confirmed observation: test name (and the name as printed), original value with
its comparator, unit, printed range, laboratory flag, arithmetic comparison (`StatusBadge`), sample date,
provenance (report, laboratory, confirmed), previous compatible result and numerical change, illustration (where a
registered asset matches the test, labelled "Illustration only: not clinically reviewed"), education with
citations (approved-source education from the Phase 4 engine; "No reviewed explanation is available" otherwise),
and contextual Ask VITA actions.

Three explanation levels (tabs):

1. **What does this test measure?** Catalogue education with citations.
2. **What does my recorded result mean?** The deterministic comparison sentence: value, printed range, inclusive or
   exclusive bound, and the explicit "not a diagnosis / not proof of good health" line.
3. **What should I discuss with my doctor?** Templated, neutral questions. No diagnosis, no medication advice.

## Statistical integrity (§15)

Enforced by the server and covered by tests (`tests/interpretation/test_report_summary.py` and the Phase 4 suites):
one-sided and two-sided ranges, inclusive and exclusive bounds, qualitative results, censored values ("<0.5" is never
plotted as 0.5), unit incompatibility (never mixed), no interpolation, each historical value keeps the range printed
on its own report, and no improvement or deterioration labels (`assessment: null`).

Fix made in Phase 12 (HAZ-035): `labs.service.confirm_report` stored only part of a printed reference range in some
cases. It now stores the full printed range text, so the summary and the cards show the range exactly as printed.
