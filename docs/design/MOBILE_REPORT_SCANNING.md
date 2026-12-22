# Mobile report scanning (OCR-02)

**Decision for Phase 21: camera photographs (JPEG, HEIC) stay refused in production.**
`LAB_PHOTO_UPLOADS` is forced to `False` when `ENV_NAME=production` (`preventvital/config.py`), exactly as in
Phase 10. Development and evaluation environments can enable it with `PREVENTVITAL_LAB_PHOTO_UPLOADS=1`. PDF and
PNG (including phone screenshots and scans saved as PNG) are accepted everywhere.

The roadmap instruction is explicit: unrestricted photo extraction may not be enabled on synthetic results alone.
Phase 21 has only synthetic photographs: rendered reports with simulated perspective, shadow, glare, blur, low
light, low resolution, cropping and rotation (`tools/ocr_benchmark.py`). Simulated conditions are not
representative of real phone cameras, real paper or real lighting.

## What was built (and runs whenever photos are enabled)

1. **Quality gate before OCR** (`docintel/quality.py`). Measured, not guessed: blur (variance of Laplacian),
   lighting (paper brightness), glare (saturated fraction), shadow ratio, median text height in pixels, page
   boundary, perspective ratio, cropping (text touching the edge) and rotation. Thresholds were set on the **dev
   split only**. Blur is the only *refusing* issue: the photo is refused with `image_too_blurry` and a retake
   instruction, and nothing is extracted (on dev, blurred photos produced wrong digits more often than any other
   condition). Every other issue is processed but recorded as a report warning (`image_low_resolution`,
   `image_glare`, `image_poor_lighting`, `image_cropped`, `image_page_not_found`, …) with a plain-language
   message and a retake recommendation.
2. **Photo preprocessing** (`photo_otsu`): orientation, page boundary + perspective correction, deskew,
   illumination flattening, upscale, Otsu (see `docs/data/DOCUMENT_PREPROCESSING.md`). The original upload is
   kept unchanged and every geometric step is recorded so source boxes are drawn on the original photograph.
3. **Retake guidance in the UI** (`DocumentFindings` in `SourceVerification.tsx`): the quality messages are shown
   in plain language with what to change (light, distance, flat page, avoid flash), never as a score.
4. **Every OCR value is a mandatory check** unless it is high confidence with no warnings; photo values almost
   always carry at least one (`EXTRACTION_CONFIDENCE.md`).

## Measured on synthetic photos (dev split, Tesseract PSM 4 + Otsu)

Complete-observation recall (test, value, unit and interval all correct) by simulated condition:

| Condition | Recall | Notes |
|---|---|---|
| rotated | 0.914 | orientation + deskew recover it |
| cropped | 0.862 | rows cut by the crop are lost, not guessed |
| perspective + shadow | 0.853 | |
| low light | 0.824 | |
| clean | 0.788 | |
| shadow | 0.761 | |
| glare | 0.674 | values under the glare patch are lost |
| perspective | 0.673 | |
| low resolution | 0.412 | small text; "move closer" warning |
| motion blur | refused | blocked by the quality gate before OCR |

For comparison: native PDF 1.000, scanned 0.905, screenshot 0.920, HEIC 0.828. Validation and holdout figures
are in `docs/evaluation/PHASE21_OCR_BENCHMARK.md`.

Photographs produce most of the remaining OCR errors; none of them reached a user without a mandatory check on
the dev split (`no_mandatory_check` wrong = 0 after the OCR-required rule), but that is synthetic evidence only.

## Phase 21B update

The decision is unchanged: **photographs stay refused in production** (no real photographs were available; W21
stays open). What changed:

* With the optional PaddleOCR engine (greyscale profiles), simulated-photo recall on the dev split rose to 0.93–1.00
  for clean, cropped, rotated, glare, shadow, low-light and perspective photos and 0.82 for low resolution (Tesseract:
  0.35–0.91). Blurred photographs are still refused by the quality gate. Figures:
  `docs/research/OCR_TECHNOLOGY_COMPARISON.md` §5, hold-out: `docs/evaluation/PHASE21B_OCR_EVALUATION.md`.
* PaddleOCR's confidences are not calibrated, so every value, unit and interval it reads stays a mandatory check.
* These are synthetic photographs rendered by the project's own generator. They are not evidence about camera
  photographs of real reports and do not satisfy criterion 1 below.

## Acceptance criteria before photos may be enabled in production

All of the following, recorded as evidence and reviewed (W21 stays open until then):

1. **Real photographs.** A consented, de-identified set of real phone photographs of real Indian laboratory
   reports (at least 200 pages, at least 20 laboratories, at least 5 phone models, indoor and daylight), collected
   under an approved research protocol — not scraped and not redistributed [LEGAL][CLINICAL].
2. **Independent ground truth.** Double-entered by two people, disagreements adjudicated.
3. **Frozen split, holdout once.** The same rules as `evaluation/ocr/`: thresholds tuned on a dev part only.
4. **Safety metric, not average accuracy.** Upper 95% confidence bound of the wrong-value rate among
   observations shown *without* a mandatory check ≤ 0.5%, and zero tenfold (decimal) errors in that group.
5. **Refusal quality.** The quality gate refuses ≥ 90% of photographs whose extraction would have had a wrong
   value, and accepts ≥ 70% of photographs a reviewer judges readable.
6. **Usability.** The retake and verification flow tested with patients (`docs/design/PATIENT_USABILITY_PROTOCOL.md`),
   including older users and low-vision settings.
7. **Clinical safety sign-off** of the hazard entries for photographed reports (HAZ-055, HAZ-056).

Until then, the patient-facing message for a camera photo is the existing one: upload the PDF from the
laboratory, or a scan/screenshot saved as PNG.
