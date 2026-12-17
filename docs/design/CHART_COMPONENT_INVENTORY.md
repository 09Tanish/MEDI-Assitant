# Chart and health component inventory (Phase 12, §14)

All files are in `frontend/src/components/health/`. They are built on shadcn/ui primitives and Recharts and take
server responses as props. **None computes a clinical status.** Statuses go through `status.tsx`.

| Component | Purpose | Data | Accessibility | Used on |
|---|---|---|---|---|
| `ReportSummaryCards` | Counts for one confirmed report: total, within, below, above, differs, unavailable | `/labs/reports/<id>/summary` totals | Each count is text with an icon and label | My Reports |
| `ReportDistributionDonut` | Share of results by comparison state | Summary `distribution` | `AccessibleChartTable` with a count and share table; legend lists zeros | My Reports, Home |
| `BiomarkerRangeIndicator` | Horizontal bar of the **printed** range with the value marker; handles one-sided ranges and open ends | `range_used` + confirmed value | `role="img"` with a sentence giving the value and range; the value and range are also printed as text | Result cards |
| `HistoricalTrendChart` | Dot plot over real time, no lines; a range band only when every report printed the same range | `/labs/trends/<test>` | Table of every point, including excluded points and their reasons | My Trends |
| `BloodPressureChart` | Systolic (circles) and diastolic (triangles) dot plot, no target band | `/health/trends?kind=blood_pressure` | Table; shapes and words distinguish the series | My Trends |
| `ReportComparisonCard` | Previous compatible result and the arithmetic difference, or why there is none | Summary `previous_compatible` | Text only; "not judged" note | Result cards |
| `BiomarkerSparkline` | Small dot strip for one test | Trend points | `role="img"` with a sentence describing the points; the card also gives the count and latest value in text | Small multiples |
| `SmallMultipleCharts` | One card per test: latest value, count, sparkline, last change as a number | `/labs/trends` (+ per test) | Each card is a button that selects the test | My Trends |
| `LaboratoryHistoryMatrix` | Every confirmed value, newest first, with the laboratory's flags | `/labs/observations` | Responsive table with a caption; scrolls horizontally on narrow screens | My Trends |
| `HealthCategoryCard` | Category tile: value, date, footnote, link | Any recorded value | Whole card is one link with a clear name | Home, Health Profile |
| `MedicalIllustration` | Registered, licensed illustration with credit and review label | `illustrations/registry.json` | Descriptive alt text; decorative images have empty alt | My Reports, My Trends |
| `MedicalInfographic` | "How to read one result line": no numbers or thresholds | Static | Ordered list; the diagram row is `aria-hidden` | My Reports |
| `BiomarkerEducationCard` | One observation: value, unit, range, flag, comparison, date, provenance, previous result, change, illustration, education with citations, three explanation levels, Ask VITA | Summary observation + result card | Tabs are keyboard-operable (Radix); 44 px targets | My Reports |
| `MedicalGlossaryTooltip` | Plain-language definition of a term (printed range, lab flag, confirmed, censored value, compatible result, numerical change, unit, comparison unavailable) | `lib/glossary.ts` (fixed text) | Popover opened by a button, not hover-only | My Reports |
| `EvidenceSourcePanel` | Numbered citations with source, organisation and link | Education citations | List with link text naming the source | Result cards |
| `AccessibleChartTable` | Wrapper: summary sentence, `role="img"` chart, and "Show as a table" toggle | Any chart's rows | `aria-expanded`/`aria-controls`; open by default in Detailed view | All charts |
| `AskVitaActions` | Six contextual VITA questions | Test name only (no values in the URL) | Dropdown menu, keyboard-operable | Result cards, My Trends, Risk Insights |
| `status.tsx` | `StatusBadge`, `ToneNote`, `BUCKET`, date and value formatting | — | Icon + words for every status | Everywhere |

Component tests: `frontend/src/test/phase12.test.tsx` (status vocabulary, ranges, censored and missing values, the
chart table, the consent gate) and `components.test.tsx` (navigation, emergency panel, composer, theme, logo).
