# Phase 22: patient experience, body explorer and visual health analytics

Engineering delivery of 2026-12-23 under the owner's overnight gate. It is not clinical approval. No score, risk estimate,
program, illustration or medical translation was activated.

## Audit (UX-01)

Earlier audits were reused (`docs/design/HEALTHCARE_UX_RESEARCH.md`, `COMPETITIVE_UI_REVIEW.md`, `ACCESSIBILITY.md`). The React
app from Phases 10 to 12 already had the design system, report view, two-minute summary, charts with tables and mobile upload.
The gaps found were: no way to compare two chosen reports, no period or laboratory filter, no anatomy education, no single
cardiovascular page, no place for appointments, no export, English-only menus, no staff overview, and no page-level error
handling. Review also found a **defect present since Phase 12**: the Home page labelled every out-of-range result "Above
range", including low ones, and showed an internal id. The report page and the server were correct. It is fixed (HAZ-074).

## Status of the 20 requirements

| Id | Status | What exists |
|---|---|---|
| UX-01 | Done | Audit above |
| UX-02 | Done | Home: latest report, counts, unconfirmed items, readiness (labelled as completeness, not health), upcoming entries |
| UX-03 | Done | Printed range, flag, previous value, absolute and percentage change, source, table for every chart |
| UX-04 | Done earlier | Deterministic two-minute summary (Phase 12), re-verified |
| UX-05 | Done | Period, laboratory and source filters; compare two reports; reasons for exclusions in words |
| UX-06 | Done, content not clinically reviewed | Nine body parts, usable by list and keyboard |
| UX-07 | Done | Heart Health: confirmed measurements only; no risk estimate, no cardiac arrest gauge |
| UX-08 | Done | Eight inputs with status; no score; no invented questionnaire |
| UX-09 | Done | Input and approval status on Vital Score and Risk Insights |
| UX-10 | Partly done | Existing registry reused; no new images; no clinical review (W09) |
| UX-11 | Done | Built in Phases 10 to 19; opening questions from the body explorer added |
| UX-12 | Partly done | Draft menus in Hindi and Telugu, off in production; medical text not translated (W05) |
| UX-13 | Done earlier | Phase 21B flow kept; photographs still refused in production (W21) |
| UX-14 | Done earlier | Phase 20 dashboard kept |
| UX-15 | Done | Care Plan notes; personalized clinical programs stay disabled |
| UX-16 | Partly done | PDF export for the owner. **Blocked:** clinician sharing |
| UX-17 | Done | Staff workspace with small counts hidden |
| UX-18 | Partly done | Automated and scripted checks pass; no human assistive-technology test (W20) |
| UX-19 | Done | Pages load separately, requests are cancelled on leaving, error boundary, smaller illustration list |
| UX-20 | Done | Browser flows below; full regression and CI are reported in the pull request |

**Why clinician sharing is blocked.** It needs verified clinician identities, a grant that the patient can revoke, an access
log the patient can read and a legal basis. None exists. A link containing medical information was not used as a substitute.

## Architecture

* `preventvital/experience/`: body systems, comparison, Life's Essential 8 inputs, care notes, PDF export and staff overview.
  It calls existing services and holds no clinical rule of its own.
* Migration `0019` adds `care_items` (title, place and notes encrypted; consent purpose `care_planning`; erased on withdrawal).
* Frontend: four pages (`/body`, `/heart`, `/care-plan`, `/workspace`), `lib/i18n.tsx`, `lib/trends.ts` and an error boundary.
* `PREVENTVITAL_UI_TRANSLATION_POLICY` controls draft menus. Production forces it off.

## Illustrations

95 registered images: 90 CC BY 3.0, 2 public domain, 2 CC BY-SA 4.0, 1 CC BY-SA 3.0. Source, licence, attribution, changes
and alt text are stored in the registry. **None has been clinically reviewed**, so production shows none.

## Checks

| Check | Result |
|---|---|
| axe (automated), 16 patient pages in 4 combinations plus the staff page in 2 | 66 scans, 0 violations |
| Scripted browser checks: keyboard, focus, 320 px with large text, target size, export refused without sign-in, emergency card, filters | 22 of 22 |
| Token contrast, light and dark | Pass |
| Component tests | 58 passed |
| Human screen-reader test | **Not done** |

One target below 24 px (the breadcrumb link) was found and fixed. Automated checks cannot show full WCAG conformance.

Speed is in `docs/evaluation/phase22_performance.json`: one development machine, one user, not a load test. Comparing two
reports took 225 ms (median) and a PDF 136 ms; the other new requests took under 40 ms. JavaScript for the shared shell grew
from 132 to 135 KB compressed; the Reports, Trends and Medical Knowledge pages became smaller.

Screenshots with synthetic data: `docs/design/screenshots/phase22/`.
