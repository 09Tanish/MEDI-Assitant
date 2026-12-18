# Data quality dashboard (Phase 20, DQ-16)

Route `/data-quality` (nav "Data Quality", icon DatabaseZap). Component `frontend/src/components/DataQuality.tsx`.
Built with the existing PreventVital shell, tokens and shadcn/ui components (Panel, Section, Button, Input, Label,
Textarea, ToneNote); light and dark themes; mobile layout.

## Content (all from `GET /api/v1/data-quality/summary`, `/review`, `/observations` for the signed-in user)

* A notice first: "This is not a health score".
* Stat tiles with numbers and words: confirmed results (of total), results needing a check, possible duplicates,
  conflicting records. No percentage score.
* Review queue: each group lists the values exactly as confirmed, whether each is used, and a form. **No answer is
  preselected**; Save is disabled until the patient chooses.
* Readiness table per feature (considered / usable / set aside with reasons).
* Histories that cannot be compared (unit conversion not verified).
* Record status and record source tables (captioned tables; no chart without a table alternative).
* Correct a confirmed result (reason required, sends `expected_version`) and history view.
* Vital signs: confirmed vs awaiting confirmation.
* Without lab consent: "Laboratory records are not available" (not empty counts).

No identifiers or values in URLs (group and observation ids only in API paths, not page URLs); nothing is sent to
analytics. No synthetic data is shown in the product; screenshots below use a synthetic account and are labelled.

## Verification

* Vitest `src/test/phase20.test.tsx` (4 tests): not-a-health-score notice, no preselection, review payload,
  correction requires reason and sends version, consent-missing state.
* axe-core 4.14.1 WCAG 2.2 A/AA: `/data-quality` and `/trends` at 1440 light, 1440 dark, 390 dark, 320 light:
  **0 violations**.
* No horizontal overflow at 1280 and 390, light and dark; no console errors.

Screenshots (synthetic account `synthetic.dq@example.test`, synthetic reports):
`docs/design/screenshots/phase20/data-quality-1280.png`, `data-quality-1280-dark.png`, `data-quality-390-dark.png`,
`trends-1280.png`.
