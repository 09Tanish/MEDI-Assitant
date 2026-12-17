# Lab report photos: investigation and release limitation (Phase 10, §20)

**Decision: photo uploads (JPG, HEIC) are disabled.** They are refused in production in all cases, and refused by
default in development (`LAB_PHOTO_UPLOADS`, `preventvital/config.py`). PDF reports, including scanned PDFs, and
PNG images remain supported. Every extracted value still requires the user's confirmation before it is saved.
All data below is synthetic: fictional people, laboratories and values, with *simulated* photo degradations. **No
real photographs were tested. Nothing here estimates real-world accuracy.**

## Starting point

The Phase 9B challenge set extracted 0 of 6 values from its two synthetic photo reports. Both were rejected as
`text_unrecoverable`, so nothing wrong was saved, but nothing useful was extracted either.

## Root cause

Diagnosis on those two images (`tools/evaluate_lab_challenge.py` photos, Tesseract 5.3.4, `--psm 6`):

| Factor examined | Finding |
|---|---|
| Orientation | Not the cause: the images were rotated 1.2°, and EXIF orientation is already applied (`ImageOps.exif_transpose`). |
| Resolution | The pipeline upscales images narrower than 1500 px. **Upscaling enlarged the speckle noise**, so mean word confidence fell to 0.27–0.32. |
| Contrast / thresholding | A fixed threshold after denoising did not help (mean confidence 0.80–0.84, versus 0.89–0.92 without it). |
| Deskew | An oracle deskew (using the known angle) did not change the result (0.89–0.91). Skew was not the limiting factor. |
| Perspective | Not present in those two images. It was tested in the held-out probe below. |
| OCR timeout | Not reached (60 s limit). |
| Table detection | Not applicable: image OCR reads lines, not PDF tables. |
| Quality rejection | Correct behaviour: mean confidence was below the 0.40 floor, so the report was rejected rather than guessed. |

A 3 × 3 median filter applied **before** upscaling raised mean confidence to about 0.90, and all 6 values were
found. A candidate fix followed from this: when the first OCR pass has mean confidence below 0.60, retry on a
median-filtered copy and keep the stronger pass. On the two development photos it recovered 5 of 6 values with no
critical errors.

## Held-out probe

The candidate was developed on those two images, so they were no longer independent evidence. A separate probe
(`tools/evaluate_lab_photos.py`, results in `docs/evaluation/lab_photo_probe.json`) was run on four *new*
synthetic reports × eight degradations (32 images, 96 values). The degradations were fixed before the first run.
"Critical" means a wrong numeric value, or a wrong unit for a correct value. Either one could mislead by a factor.

| Degradation | Production: values correct | Unreadable files | Critical errors | With denoise retry: values correct | Unreadable | Critical |
|---|---|---|---|---|---|---|
| clean photo | 12/12 | 0/4 | 2 | 12/12 | 0/4 | 2 |
| rotated 3° | 0/12 | 4/4 | 0 | 7/12 | 0/4 | 2 |
| heavy speckle | 0/12 | 4/4 | 0 | 8/12 | 0/4 | 3 |
| low resolution | 11/12 | 0/4 | 1 | 11/12 | 0/4 | 1 |
| uneven light | 0/12 | 4/4 | 0 | 0/12 | 4/4 | 0 |
| perspective (keystone) | 1/12 | 0/4 | 3 | 7/12 | 0/4 | 4 |
| low contrast | 0/12 | 4/4 | 0 | 8/12 | 0/4 | 6 |
| rotated 90° (no EXIF) | 0/12 | 0/4 | 0 | 0/12 | 1/4 | 0 |
| **Total** | **24/96 = 25.0 % (95 % CI 17.4–34.5)** | | **6** | **53/96 = 55.2 % (45.3–64.8)** | | **18** |

Critical-error-free values were 90/96 (93.8 %) in production and 78/96 (81.3 %) with the retry.

**The retry was rejected.** It doubled recall but tripled critical errors. Most of the new errors were **lost
decimal points** (TSH 3.1 → 31, creatinine 0.8 → 8, HbA1c 6.1 → 64): the median filter removes the small dot. A
tenfold error that a user might confirm without noticing is worse than a rejected upload. The retry remains in the
probe tool only (as `retry_on`), so this negative result can be reproduced. Production OCR is unchanged.

The production pipeline also produced critical errors on simulated photos without any retry: "uIU/mL" read as
"ulU/mL", a lost "x10^5" multiplier, and perspective digit errors such as 112 → 442. Photos are therefore not safe
to offer, with or without the retry.

## What changed

* `LAB_PHOTO_UPLOADS = False` by default. The production configuration forces it to False. In development it can
  be enabled for evaluation with `PREVENTVITAL_LAB_PHOTO_UPLOADS=1`. The test configuration enables it, because the
  existing extraction tests exercise the photo code path.
* `inspect_upload` refuses JPG and HEIC with `photo_not_supported` (HTTP 415). The message asks for the
  laboratory's PDF or a PNG scan.
* `/labs` no longer offers JPG or HEIC in the file picker when photos are disabled, and it explains why.
* `tools/evaluate_lab_challenge.py` now seeds photo noise with `zlib.crc32`. Python's per-process `hash()` had made
  photo results irreproducible between runs. The recorded results are otherwise identical.
* Tests: `tests/foundation/test_phase10_hardening.py`.

## Release limitation

> PreventVital cannot read photographs of laboratory reports. Users must upload the PDF from their laboratory, or a
> PNG scan. Scanned and PNG reports are read by OCR and have been tested only on synthetic, clean renderings.

Limitations of this conclusion:

* PNG uploads can still be photos, because a PNG cannot reliably be told apart from a scan. They remain subject to
  the existing low-confidence rejection and to user confirmation. **[CLINICAL]** A reviewer should decide whether
  PNG should also be restricted before release.
* Re-enabling photos needs: real-photo validation under the protocol in `LAB_ANALYTICAL_VALIDATION_PLAN.md`, a
  decimal-preserving preprocessing method, perspective correction, orientation detection (Tesseract OSD), and a
  safety assessment of tenfold errors (hazard HAZ-005).
