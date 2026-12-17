# Accessibility (Phase 12, §21)

Target: WCAG 2.2 AA. This records what was **measured**. Automated checks find only part of the WCAG problems. No
assistive-technology user testing has been done, so the target is not claimed as met.

## Measured results (2026-12-17, synthetic accounts, local server)

| Check | Scope | Result |
|---|---|---|
| axe-core 4.14.1, tags wcag2a/2aa/21a/21aa/22aa (`tools/browser/axe_check.js`) | Patient: Home, My Reports (confirmed report), My Trends, VITA, Health Profile, Vital Score, Risk Insights, Programs, Medical Knowledge, Settings, Validation at 1440 px light. Home, Reports, Trends, Health Profile, Vital Score, Risks, Programs, Settings at 1440 px dark. Home, Reports, Trends, VITA at 390 px dark. Home, Reports, Trends, Health Profile at 320 px. Admin: Research, Clinical Review, Knowledge Admin. Anonymous: Sign-in, Medical Knowledge | **0 violations** after two fixes (below) |
| Token contrast (`npm run contrast`, CI) | 80 pairs, light and dark, including every clinical status text, badge and chart fill | **80/80 pass** (4.5:1 text, 3:1 non-text) |
| Horizontal overflow (`tools/browser/screenshots.js`) | Every major page at 320, 375, 390, 768, 1024, 1440 and 1920 px | 0 px overflow on every page and width measured; no console errors |
| Component tests (vitest) | Status words and icons, chart-table toggle, consent gate (nothing preselected) | Pass |

Fixed during Phase 12 from the axe run:

1. The header emergency link had the accessible name "Emergency: call 112" while it displays "Emergency 112"
   (2.5.3 Label in Name). It is now "Emergency 112 (call)".
2. Wide, horizontally scrolling tables could not be reached by keyboard (2.1.1). Every scroll container is now
   focusable and named (`role="region"` + `aria-label`), including the shadcn `Table`.

## Implemented

* **Text and zoom:** 16 px body text; a large-text mode (Settings, or the header display menu) scales the root size
  to 118.75%; layouts reflow down to 320 px without horizontal scrolling of the page.
* **Charts:** each chart has a one-sentence summary (`role="img"` + `aria-label`) and the same numbers as an HTML
  table with a caption and row headers. The table is open by default in Detailed view.
* **Colour:** never the only cue. Statuses carry an icon and words; blood-pressure series use shapes and words.
* **Keyboard:** skip link to `main`; Radix primitives (tabs, menus, dialogs, popovers, radio groups, checkboxes)
  give arrow-key and Escape behaviour; dialogs trap and restore focus; navigation links mark the current page with
  `aria-current`.
* **Focus:** a 2 px `--ring` outline on `:focus-visible` (3:1 checked in both themes). Focus is never removed.
* **Targets:** interactive elements are at least 44 × 44 px (`min-h-11`, `size-11`), which exceeds 2.5.8's 24 px.
* **Motion:** `prefers-reduced-motion` disables transitions and animation. Charts render with animation off.
  Emergency content never animates.
* **Screen readers:** landmarks (header, nav, main), breadcrumbs as `nav` with `aria-current`, `role="alert"` for form errors, polite live
  regions for VITA status and saved settings, `role="alert"` for laboratory-critical and emergency notices.
* **Forms:** every input has a visible label. Consent checkboxes are never preselected. Errors name the field.

## Known limitations

* No testing with NVDA, JAWS, VoiceOver or TalkBack, with switch access, or at 400% browser zoom on every page.
* Recharts SVG internals are hidden behind the summary. People who cannot see the chart rely on the table, which is
  complete.
* Illustrations from third parties contain small printed labels (in their original English) that may be hard to
  read on small screens. The alt text describes them.
* PDF reports uploaded by people are not made accessible by PreventVital. Their values are shown as accessible text
  after confirmation.
