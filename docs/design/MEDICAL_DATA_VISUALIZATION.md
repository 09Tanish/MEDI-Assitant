# Medical data visualisation (Phase 12, §14–§15)

Library: Recharts 3 (MIT), wrapped by PreventVital components. Every chart sits inside `AccessibleChartTable`, which
gives it a one-sentence summary (`role="img"` + `aria-label`) and the same numbers as a real HTML table (open by
default in Detailed view).

## Rules

| Rule | How it is enforced |
|---|---|
| Real records only | Every chart reads an authenticated API response. No fixture data ships in the bundle. Demonstration assessments are labelled "Demonstration only (synthetic)" |
| No interpolation | History charts are dot plots (`ScatterChart`) with real time spacing. Lines are not drawn between visits |
| Units never mixed | The server excludes incompatible units (`excluded_reason: unit_not_comparable`). The table lists excluded points with the reason |
| Censored values | "<0.5" is listed in the table and never plotted as a point |
| Ranges are per report | A shaded band is drawn only when every plotted report printed the same range text; otherwise "Reports printed different ranges" |
| No verdicts | Numerical change is shown as "+0.4 mmol/L", with "This change has not been judged". No arrows of better or worse, no "improved" or "worse" |
| No severity by distance | `BiomarkerRangeIndicator` draws the printed range and the marker. Out-of-range markers share one amber style however far outside they are |
| No organ or health scores | None created. Vital Score appears only from a clinician-approved configuration (Phase 5) |
| Colour plus text | Every status has an icon and words. Chart fills meet 3:1 against the card in both themes |
| Dates | Sample dates are calendar dates formatted without time-zone shifting (`fmtDate`). Timestamps use the viewer's locale |

## Blood pressure

`BloodPressureChart` plots systolic and diastolic readings as two series of dots (distinct shapes and labels), with
no target band, because no approved blood-pressure methodology exists in this phase.

## Distribution donut

One segment per comparison state with a count above zero. The legend is ordered and lists counts, including zeros.
The table shows counts and shares. A single-segment report is drawn as a full ring with no separator.
