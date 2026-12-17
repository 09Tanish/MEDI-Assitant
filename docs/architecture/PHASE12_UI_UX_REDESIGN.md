# Phase 12: Patient-friendly UI/UX redesign

Status: **delivered, awaiting review** (stacked PR on top of Phase 11). Phase 13 has not been started.

This phase replaces the interface, not the clinical logic. Every page is now part of the React interface (React,
TypeScript, Vite, Tailwind, shadcn/ui, Lucide, TanStack Query, Recharts) served by the same Flask app. All data still
comes from the existing authenticated APIs, behind the same session cookie, CSRF header, consent checks and
authorization rules. The earlier server-rendered pages stay available, unchanged, at `/classic/<page>` until their
replacements have been accepted in review (§7: "retain functionality until replacements pass regression tests").

The design rationale is recorded in `docs/design/` (research, competitive review, design system, report UX, data
visualisation, chart inventory, comprehension design, accessibility, illustration registry, usability protocol). The
roadmap as supplied is in `docs/MASTER_ROADMAP_RECORD.md`.

## 1. What changed

### Interface

| Area | Result |
|---|---|
| Shell | One application shell: sidebar on desktop (collapsible), bottom bar of at most 5 items on mobile, breadcrumbs, a persistent "Emergency 112" link, text-size and theme controls. Sections: Home, My Reports, My Trends, VITA AI, Health Profile, Prevention (Vital Score, Risk Insights, Preventive Programs), Medical Knowledge, Settings. Clinician and administrator destinations (Clinical Review, Validation Status, Research Admin, Knowledge Admin) appear only for those roles. My Body, My Journey and My Doctor are **not** present; they belong to Phase 22. |
| Branding | The official heart + DNA logo, its arrangement, and the white tile in dark mode are reused as supplied. Brand palette as specified (#7025B5, #075BD5, #EC289C, #00BDE8, #F0E9FC, #EAF6FF, #101828, white). Clinical status colours are a separate token set. |
| Pages migrated | Home (`/overview`), My Reports (`/labs`), My Trends (`/trends`), VITA AI (`/vita`), Health Profile, Vital Score, Risk Insights, Preventive Programs, Medical Knowledge, Settings, Clinical Review, Validation Status, Research Admin (new), Knowledge Admin, and the sign-in / registration screen. |
| Report understanding | "Understand Your Report in 2 Minutes" on each confirmed report: counts of results within, outside and without a printed interval, a distribution donut, then one card per result with its value placed against **the interval printed on that report**, three explanation levels (simple, detailed, the source text), glossary terms, and "Questions for your doctor". The upload → extraction → correction → confirmation workflow is unchanged. Mobile-photo extraction stays disabled. |
| Trends | Small multiples per test (one unit per chart), per-test history with the printed interval of *each* report shown as that report printed it, a laboratory history matrix, blood-pressure and heart-rate charts from the health profile, and a data table for every chart. |
| Views | Simple and Detailed views carry the same information; Detailed adds tables and "Method and limits". |
| VITA | Contextual "Ask VITA" actions on reports, trends and knowledge pages open VITA with a pre-filled question. The 14 tools, deterministic answers and production restrictions from Phases 10–11 are untouched. |
| Research Admin | Admin-only dashboard of measured engineering evidence (knowledge coverage, evaluations, release gates, reviews, security scans, evidence files), each with its denominator, source file and date, and a statement that none of it is clinical validation. |
| Illustrations | 9 licensed anatomical illustrations, stored locally, each with a registry record and shown with the badge "Illustration only: not clinically reviewed", the creator, licence and source links. |

### Backend (no new clinical logic)

* `GET /labs/reports/<id>/summary` (`interpretation/service.py::report_summary`) groups a confirmed report's results
  by comparison with the printed interval using the **existing** range parser and comparison from Phase 4. No new
  thresholds, no severity from distance, no scores.
* **Fix (HAZ-035):** `labs/service.py::confirm_report` now stores the full printed `reference_range_text`. Before,
  it could be truncated, so a one-sided range such as "< 200" could be shown incompletely.
* `GET /admin/assurance/research-overview` (admin only) reads the existing evaluation, release-gate, review and
  security records. `tools/build_evidence_index.py` writes `docs/evaluation/evidence_index.json` from files already in
  the repository; `--check` fails when it is out of date.
* Flask routes for the React pages and `/classic/*`; `templates/spa.html` with a per-response CSP style nonce.

### Illustration pipeline

`tools/illustrations.py` and `assets/illustrations/sources.json`:

* Only these licences are accepted: Public domain, CC0, CC BY 3.0/4.0, CC BY-SA 3.0/4.0. NC and ND licences are
  rejected. Source URLs must be https.
* SVGs are sanitized: DOCTYPE/ENTITY and non-svg roots are rejected; script, foreignObject, animation, metadata,
  foreign namespaces, event attributes, external references and unsafe CSS are removed.
* Recolouring only targets listed element ids, only maps to palette colours, and fails if an id is missing. The one
  recoloured asset changes only its black labels and leader lines to #101828; the coloured blood layers are kept
  (checked by a test).
* Originals are kept under `assets/illustrations/originals/` with SHA-1/SHA-256 checksums; web copies are WebP at
  most 720 px wide.
* `clinical_review_status` is `not_reviewed` for every asset. `approved` is refused unless a clinical review record is
  given. Clinical review is planned for Phase 18.

| Id | Source | Licence | Linked to |
|---|---|---|---|
| red-blood-cells | Blausen Medical (Wikimedia Commons) | CC BY 3.0 | haemoglobin |
| pancreas | Blausen Medical | CC BY 3.0 | HbA1c, fasting glucose |
| artery-wall | Blausen Medical | CC BY 3.0 | lipid panel |
| kidney | Blausen Medical | CC BY 3.0 | creatinine |
| liver | Blausen Medical | CC BY 3.0 | ALT, AST |
| heart | Blausen Medical | CC BY 3.0 | blood pressure, heart rate |
| thyroid | NCI SEER Training | Public domain | TSH |
| bone | NCI SEER Training | Public domain | vitamin D |
| blood-components | MesserWoland (Commons, SVG) | CC BY-SA 3.0 | vitamin B12 |

Not used: **Servier Medical Art** — its terms forbid automated download, so nothing was fetched; a person may add
images by hand through the registry. **OpenStax Anatomy & Physiology 2e** — CC BY-NC-SA 4.0, rejected as
non-commercial [LEGAL].

### Governance

* Hazards: HAZ-035 (printed range truncated; fixed), HAZ-036 (illustration presented as reviewed education).
* Requirements: REQ-041 (report summary), REQ-042 (illustration governance), REQ-043 (status colours never alone).
* Change control: CHG-2026-005; `tools/change_control.py` now also tracks `labs/service.py`,
  `interpretation/service.py` and `tools/illustrations.py`.

## 2. Status colours (§20)

| Colour | Meaning shown in words | Icon |
|---|---|---|
| Green | Within the printed interval — "not proof of good health" | check |
| Amber | Outside the printed interval, or approved caution | triangle |
| Red | Lab-flagged critical, or approved urgent guidance | octagon |
| Blue | Educational | info |
| Grey | Missing / no printed interval | dash |

Colour is never the only signal: every badge has a word and an icon. No severity is derived from distance to the
interval. Emergency content is shown before everything else. Contrast: 80 of 80 checked foreground/background pairs
pass WCAG 2.2 AA in light and dark (`npm run contrast`).

## 3. Statistical integrity (§15)

Each chart plots one test in one unit; a result in another unit is listed, not converted or plotted. Points are
not interpolated or smoothed. Each report keeps its own printed interval; a newer interval is never applied to older
results. Charts do not label a change as improvement or deterioration. There are no organ or body-system scores.
Each report and result is counted once. Missing values are shown as missing — neither normal nor abnormal.

## 4. Verification

| Check | Result |
|---|---|
| Python test suite (SQLite) | 1268 passed, 3 skipped, 1 failed on the first run (`test_pages_render` expected the old page markup at `/knowledge`); updated to check the React page and `/classic/knowledge`, then that file: 22 passed |
| PostgreSQL suite | 6 passed (`tests/knowledge/test_postgres.py`, `tests/foundation/test_migrations.py`, PostgreSQL 16) |
| Real-embedding retrieval evaluation | 3 passed (`tests/knowledge/test_evaluation.py` with `PREVENTVITAL_TEST_REAL_EMBEDDINGS=1`) |
| vitest (frontend) | 18 passed |
| TypeScript typecheck + Vite build | clean; `static/app` matches the build |
| Contrast check | 80/80 pairs pass |
| axe-core 4.14.1 (WCAG 2.2 A/AA rules) | 0 violations: 11 patient pages at 1440 px light, 8 at 1440 dark, 4 at 390 dark, 4 at 320; admin research, review, knowledge admin; anonymous sign-in and knowledge |
| Layout (Playwright, Chromium) | no horizontal overflow and no console errors at 320, 375, 390, 768, 1024, 1440 and 1920 px |
| ruff (changed files), bandit `-lll` | clean |
| Change control, traceability, evidence index | up to date |

Screenshots (synthetic data only) are in `docs/design/screenshots/phase12/` and were reviewed by eye: 16 pages at
1440 px light, 6 at 390 px, 3 at 1440 px dark.

## 5. Limitations

* **No usability study has been run.** `docs/design/PATIENT_USABILITY_PROTOCOL.md` defines one; the "2 minutes"
  target is a design goal, not a measured result.
* **No assistive-technology testing** (screen readers, switch access, voice control). axe-core finds only part of
  the WCAG failures that a manual audit would find.
* **No illustration is clinically reviewed.** All are labelled as such. Review is a Phase 18 activity.
* The research sources in §5 were reviewed from their public abstracts and pages; paywalled full texts were not
  read. The competitive review describes patterns only; no proprietary branding, interface or scoring was copied.
* Brand colours are used for navigation and decoration only; clinical meaning uses the separate status tokens.
* Vital Score, risk and program content still depends on configurations that have no clinical approval; the
  synthetic demo configuration is shown with a "Demonstration only" banner.
* The classic pages remain until the review accepts the new ones; removing them is a later change.
* No new clinical calculations were introduced (§22). My Body, My Journey and My Doctor are left for Phase 22.
