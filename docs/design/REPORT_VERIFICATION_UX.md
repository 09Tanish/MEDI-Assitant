# Report verification UX (OCR-14)

Implementation: `frontend/src/components/labs/SourceVerification.tsx`, integrated into the review step of
`frontend/src/pages/LabsPage.tsx`. Tests: `frontend/src/test/phase21.test.tsx`.

## Principles

1. **The original is the reference.** The page the result came from is shown next to the extracted values
   (side by side from the `lg` breakpoint, stacked on phones). The row is outlined; fields that need checking are
   outlined in a second colour. Highlights are positioned as percentages of the page, so they stay aligned at any
   zoom or text size.
2. **Nothing is preselected or pre-verified.** Each uncertain field has its own "Matches report" button and a
   "Correct" button. Verifying sends exactly one field (`PATCH … {"verified_fields": ["value"]}`) and never changes
   the value. Confirming the whole report is a separate, explicit action, as before.
3. **Not colour alone.** Every uncertain field shows an icon and a text badge ("Must check" for mandatory checks,
   "Check" for highlighted ones), plus screen-reader text ("must be checked before confirming").
4. **Original vs corrected.** Each field shows "Read as: …"; after a correction it also shows "Your correction: …".
   The raw value is never overwritten.
5. **Progress.** A live status line counts included results that are ready and those that still need a fix or a
   check. Excluded results do not count.
6. **Quality feedback in words.** Photo quality findings are shown as plain sentences ("There is a bright
   reflection on the page. Tilt the page or turn off the flash."). A retake is suggested when results may be
   misread. Pages that may belong to another patient are named, and their results are set aside.
7. **Honest absence.** Results with no recorded position say so instead of drawing a guessed box. If the preview
   cannot load, an alert says so; the "Open the original file" link remains.

## Accessibility

* All actions are buttons whose accessible names start with their visible text and add the field ("Matches report:
  Value", "Source: where ... was read"; WCAG 2.5.3 label in name); 44 px minimum touch targets (`min-h-11`).
* Each result row lays itself out from its own width (CSS container queries), not the viewport, so it stays
  readable when the source panel takes half the screen; warnings sit on their own full-width line.
* The page preview has alt text; highlight boxes are decorative (`aria-hidden`) and the same information is given
  in text.
* Progress uses `role="status"` with `aria-live="polite"`; errors use `role="alert"`.
* Keyboard: every control is reachable in DOM order; the source panel follows the list. "Source" buttons expose
  `aria-pressed`.
* Dark mode and large text use the existing design tokens; the page image keeps a white background so the
  document stays legible. Contrast is checked by `npm run contrast`. axe-core (WCAG 2.0/2.1/2.2 A and AA rules) on synthetic data: 0
  violations on `/labs?report=...` (scanned PDF and phone photo) at 1280 px light and dark and at 390 px, and on the
  `/research` "Lab documents" tab in light and dark. The first axe run found a label-in-name mismatch, which was fixed.

## Screenshots (synthetic reports only)

`docs/design/screenshots/phase21/`: `review-scan-1280.png`, `review-scan-1280-dark.png`,
`review-scan-1280-largetext.png` (root font 1.5x), `review-scan-390.png`, `review-photo-1280.png` and
`research-docintel-1280.png`. The first screenshot run exposed two defects that were fixed before these were taken:
result rows collapsed when the source panel was open, and every row of a new upload showed the last row's warnings
(see `docs/evaluation/PHASE21_OCR_BENCHMARK.md` §5a).

## Mobile upload

Photo upload remains disabled in production (`docs/design/MOBILE_REPORT_SCANNING.md`). In development builds the
same review screen is used for photos, with the quality findings shown first.
