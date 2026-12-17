# PreventVital design system (Phase 10, updated in Phase 12)

Implementation: `frontend/src/styles/tokens.css` (tokens), `frontend/src/styles/index.css` (Tailwind v4 theme
mapping and utilities), `frontend/src/components/ui/` (shadcn/ui components) and `frontend/src/components/health/`
(PreventVital health components). shadcn/ui is the primary implementation. AstryX (`astryx.atmeta.com/components`)
is a pattern reference for the application shell, AI conversation and evidence presentation. Its source is
MIT-licensed (checked 2026-12-17); no code or assets were taken from it (`frontend/THIRD_PARTY_NOTICES.md`).
NHS, Apple HIG, Material 3, Carbon Charts and WCAG 2.2 are research references only; none is a dependency.

## Brand (unchanged from Phase 10)

The official heart-and-DNA logo and the side-by-side symbol-and-wordmark arrangement are reused as installed
(`static/brand/`, `frontend/src/brand/Logo.tsx`), including their proportions and the white tile in dark mode.
Palette: purple #7025B5, royal blue #075BD5, magenta #EC289C, cyan #00BDE8, pale lavender #F0E9FC, pale blue
#EAF6FF, navy #101828 and white. Brand colours are used for identity, navigation, buttons and illustration
backgrounds. **They never carry clinical meaning.**

## Tokens

| Token | Light | Dark | Use |
|---|---|---|---|
| `--background` | #F8F9FC | #101828 | Page |
| `--foreground` | #101828 | #F8F9FC | Body text |
| `--card` | #FFFFFF | #172033 | Cards and panels |
| `--primary` | #7025B5 | #C4A1F0 | Primary button, links, selected state, non-clinical "done/recorded" |
| `--brand-lavender` / `--brand-pale-blue` | #F0E9FC / #EAF6FF | #241A3A / #0F2347 | Hero, icon tiles, illustration backgrounds |
| `--muted-foreground` | #475467 | #98A2B3 | Secondary text |
| `--border` / `--border-strong` | #E2E8F0 / #7A8699 | — / #5B6B85 | Decorative / functional (3:1) boundaries |
| `--ring` | #7025B5 | #C4A1F0 | Focus ring |
| `--emergency*` | #B42318 … | … | Emergency panel and call buttons only |

### Clinical status tokens (Phase 12, §20)

These are separate from the brand palette. They are defined once in `tokens.css` and used through one component
(`components/health/status.tsx`).

| Status | Meaning (exact words used) | Text / soft / chart fill (light) | Dark |
|---|---|---|---|
| `status-within` (green) | "Within the printed range". Not proof of good health | #067647 / #ECFDF3 / #079455 | #75E0A7 / #0B2E1D / #17B26A |
| `status-outside` (amber) | "Above/Below the printed range", "Differs from the printed expected result", approved caution notices, and "Flagged for follow-up" (risk rules) | #93370D / #FFFAEB / #B54708 | #FEC84B / #2A1E08 / #F79009 |
| `status-critical` (red) | "Lab marked critical" (the laboratory's own flag) and approved urgent guidance only | #B42318 / #FEF3F2 | #FDA29B / #3A1210 |
| `status-info` (blue) | Educational information | #1849A9 / #EFF6FF / #075BD5 | #7DB4FF / #0F2347 / #528BFF |
| `status-missing` (grey) | "Comparison unavailable", "Not recorded", unknown | #475467 / #F2F4F7 / #667085 | #98A2B3 / #1E293B / #85888E |

Rules:

1. Colour is never the only cue. Each status has an icon **and** words (`StatusBadge`, `ToneNote`).
2. "Above" and "below" share one amber style. There is no gradient of severity by distance from the range.
3. Red appears only for the laboratory's critical flag or approved urgent guidance. Emergency signposting (112,
   Tele-MANAS 14416) has its own tokens and always comes first.
4. Non-clinical success ("Recorded", "Confirmed", "Saved", "Yes") uses `primary`, never green, so green keeps one
   meaning.

## Contrast (measured)

`npm run contrast` checks **80 token pairs** (light and dark), including every status text, badge and chart fill.
**All 80 pass** WCAG 2.2 AA (4.5:1 text, 3:1 non-text). The lowest values are the light within-range chart fill at
3.91:1 (non-text) and the dark missing-data fill at 4.58:1. CI runs the check.

## Typography, spacing, density

* Inter variable, self-hosted. Body 16 px (15 px in dense tables). Large-text mode (Settings) scales the root size
  to 118.75% (`.pv-large-text`).
* Cards `rounded-2xl`, subtle 1 px borders, one restrained shadow level. Generous padding (`p-5`/`p-6`).
* Touch targets of at least 44 × 44 px (`min-h-11`, `size-11`).

## Views

Simple (default) and Detailed, stored per device (`lib/prefs.tsx`). Both views hold the same information. Detailed
opens the tables, provenance and limitations by default; Simple keeps them one click away (§16).

## Components

shadcn/ui (26 components): accordion, alert, avatar, badge, button, card, checkbox, collapsible, dialog,
dropdown-menu, input, label, popover, progress, radio-group, select, separator, sheet, skeleton, switch, table, tabs,
textarea, toggle, toggle-group and tooltip. Provenance and changes are listed in `frontend/THIRD_PARTY_NOTICES.md`.

PreventVital components: see `CHART_COMPONENT_INVENTORY.md` (health and chart components), plus the shell
(`AppShell`, grouped role-aware sidebar, breadcrumbs, bottom navigation, account menu) and page primitives
(`components/page.tsx`: `PageHeader`, `Panel`, `EmptyState`, `ErrorState`, `ConsentGate`).

## Rules for clinical content

1. Statuses come from the server (deterministic engine). The interface computes no clinical status.
2. Show provenance next to every personal value: source, date and confirmation status.
3. Charts plot recorded values only. No interpolation, no trend verdicts. A reference band is drawn only from the
   range printed with that same result.
4. Emergency content uses the emergency tokens, is always expanded, and appears first.
5. Retrieval similarity or confidence percentages are never shown as medical confidence.
