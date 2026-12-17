# Competitive UI review (Phase 12)

Scope: publicly available descriptions of Apple Health, Oura, Function Health, MyChart and Ada Health, reviewed for
**interaction patterns only**. No proprietary branding, layouts, illustrations, copy or scoring methods were copied.
No product was signed into, and no screenshots of these products are stored in this repository.

Limitation: the vendor sites were not reachable from the build environment, and no hands-on review was possible.
The notes below are general, widely documented patterns. A designer should confirm them against the current products
before they are cited externally. [SPEC]

| Product | Publicly documented pattern | PreventVital decision |
|---|---|---|
| Apple Health | Category-based browsing; a per-metric detail view with a history chart; data-source attribution per record | Adopted generically: `HealthCategoryCard`, per-test history charts, provenance on every value. Apple's visual style and icons were not used |
| Oura | A single headline score per day with contributor breakdowns | **Not adopted.** No arbitrary health or organ scores (§15). The Vital Score page shows a configuration-driven score only when a clinician-approved configuration exists, with "Results used" and "Not used" lists |
| Function Health | Large biomarker panels grouped by body system, with in/out-of-range counts | Adopted generically: report distribution counts and grouping. Their optimal-range bands and scoring were not used; only the **printed** laboratory range is used |
| MyChart | Lab results with reference range, the laboratory's flag and a clinician comment field; a message-your-doctor action | Adopted: printed range plus printed flag shown separately from the arithmetic comparison. Messaging is not offered: secure clinician sharing is Phase 22 |
| Ada Health | Conversational symptom assessment with condition probabilities | **Not adopted.** PreventVital does not diagnose or rank conditions. VITA answers from deterministic tools, and emergency signposting runs first |

## Patterns rejected for safety

* Traffic-light colours as the only signal (we always pair colour with an icon and words).
* Severity shading by distance from the range.
* "Optimal" ranges that differ from the laboratory's printed range.
* Celebratory or alarming animation on results.
