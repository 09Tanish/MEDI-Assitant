# PreventVital design system (Phase 10)

Implementation: `frontend/src/styles/tokens.css` (tokens), `frontend/src/styles/index.css` (Tailwind v4 theme
mapping and utilities) and `frontend/src/components/ui/` (shadcn/ui components). References: shadcn/ui is the
primary implementation. AstryX (`astryx.atmeta.com/components`) is a pattern reference only. Its licence could not
be verified because the site was unreachable from the build environment, and no code or assets were taken from it
(`frontend/THIRD_PARTY_NOTICES.md`).

## Tokens

Semantic tokens follow the shadcn naming, so components work unchanged. Brand colours map onto them as shown.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--background` | #F8F9FC | #101828 | Page |
| `--foreground` | #101828 | #F8F9FC | Body text |
| `--card` | #FFFFFF | #172033 | Cards, composer, panels |
| `--primary` | #7025B5 | #C4A1F0 | Primary button, links, selected state |
| `--muted-foreground` | #475467 | #98A2B3 | Secondary text |
| `--border` / `--border-strong` | #E2E8F0 / #7A8699 | — / #5B6B85 | Decorative / functional (3:1) boundaries |
| `--ring` | #7025B5 | #C4A1F0 | Focus ring |
| `--emergency`, `--emergency-strong`, `--emergency-soft` | #B42318, #B42318, #FEF3F2 | #B42318, #FDA29B, #3A1210 | Emergency panel and call buttons only |
| `--caution`, `--caution-foreground` | #FEF0C7, #7A2E0E | #2A1E08, #FEC84B | "Not judged", "needs confirmation" notices |
| `--info`, `--info-foreground` | #EFF6FF, #1849A9 | #0F2347, #7DB4FF | Neutral information |

## Contrast (measured)

`npm run contrast` checks 40 token pairs (20 light, 20 dark) against WCAG 2.2 AA: 4.5:1 for text and 3:1 for
non-text boundaries and focus rings. **All 40 pass.** Lowest results: dark `--border-strong` on card 3.01:1
(non-text), light `--border-strong` 3.69:1, light magenta text 5.72:1. Raw brand colours as text, for reference:
purple 8.01:1 and blue 6.06:1 on white (usable). Magenta 3.93:1 and cyan 2.22:1 on white are **not usable as
text**, which is why `--brand-magenta-text` exists and cyan is decoration only. CI runs the check.

## Typography and spacing

* Inter variable, self-hosted. Body 14–16 px. Headings `font-semibold`/`font-bold`. `leading-relaxed` for answers.
* Radius `0.75rem` (cards `rounded-xl`). Tailwind spacing scale.
* Touch targets are at least 44 × 44 px on mobile: icon buttons are `size-11`, and the personal-records switch is
  wrapped in a 44 px label.

## Themes

Light, dark and "system" (`localStorage['pv-theme']`). The theme is applied before first paint, so there is no
flash. Every component is checked in both themes (screenshots in the PR).

## Focus and motion

* `:focus-visible` shows a 2 px ring in `--ring`, offset from the element. Focus is never removed.
* `prefers-reduced-motion` disables transitions and animations globally.
* The emergency panel never animates.

## Components

shadcn/ui: button, card, badge, textarea, separator, sheet, dropdown-menu, tooltip, switch, collapsible, alert,
skeleton, dialog, label, avatar, input. PreventVital components built on them:

* Shell: `AppShell`, sidebar, header with breadcrumbs, mobile drawer, bottom nav.
* VITA: `EmergencyPanel`, `AssistantMessage`, `CitationCard`/`CiteMark`, `Composer`, `ConversationList`,
  `ContextPanel`, `HistoryChart`.

## Rules for clinical content

1. Never encode a clinical judgement in colour, icon or position. There are no red or green values and no arrows
   implying better or worse.
2. Show provenance next to every personal value: source, date, verification status.
3. Charts show recorded values only: no target bands, reference shading or trend verdicts.
4. Emergency content uses the emergency tokens, is always expanded, and appears first.
5. Never show retrieval similarity or a confidence percentage as medical confidence.
