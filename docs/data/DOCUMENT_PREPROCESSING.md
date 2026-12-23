# Document preprocessing (OCR-03)

Implementation: `preventvital/labs/docintel/preprocess.py` (version `labs-preprocess-1.1.0`).

## Rules

1. **The original is preserved.** The uploaded bytes are stored once, encrypted, and never rewritten. Each
   preprocessing step returns a new array.
2. **Every transform is recorded.** `Transform.steps` lists each step with its parameters. Geometric steps record a
   3×3 matrix, and the accumulated `original_to_processed` matrix is stored in `lab_reports.analysis` for every
   OCR page. Boxes found on the processed image are mapped back with the inverse (`Transform.to_original`).
3. **Small marks survive.** No erosion or opening is applied to text. The only morphological operation removes
   *long thin lines* (table rules): horizontal kernel ≥ 1/15 of the page width; vertical kernel 2.2 × the median
   glyph height. A decimal point, minus sign, `<` or `>` cannot match either kernel. If no glyph height can be
   measured, vertical rules are left alone. Tests:
   `test_remove_rules_keeps_decimal_points_and_minus_signs`, `test_original_document_is_not_modified`.
4. **Bounded.** Output size is capped by `LAB_MAX_IMAGE_PIXELS`. Skew search is a fixed grid. Every OCR call has a
   timeout, and the whole document has a deadline.
5. **Binarisation only where measured.** A binarising profile is the default only because, on the dev split, it
   did not reduce numeric accuracy compared with greyscale (OCR_TECHNOLOGY_COMPARISON.md §2).

## Steps

| Step | What it does | Geometry recorded |
|---|---|---|
| `orientation` | Tesseract OSD proposes 90/180/270°; the rotation is applied only if a quick read of the rotated page finds more confident words than the unrotated one (stops false upside-down flips) | yes |
| `document_boundary` | finds the page quadrilateral in a photo; accepted only if opposite sides differ by less than 40%, every side away from the picture border shows a real step in brightness, and at most 3% of the print lies outside. This keeps a shadow edge from being taken for a page edge. Perspective warp to a rectangle | yes |
| `deskew` | projection-profile search ±5° (0.25° then 0.05° steps); applied if ≥ 0.25° | yes |
| `flatten_illumination` | divides by a large-kernel background estimate (shadows, vignetting) | no |
| `upscale` | to ~2200 px width when smaller, capped by the pixel limit | yes |
| `denoise_binarize` | 3×3 Gaussian, then one global Otsu threshold | no |
| `remove_rules` | paints table rules and box borders with background | no |

Profiles: `scan_otsu` = orientation, deskew, upscale, denoise_binarize, remove_rules.
`photo_otsu` = orientation, document_boundary, flatten_illumination, deskew, upscale, denoise_binarize,
remove_rules. Other profiles (`none`, `scan`, `photo`, `photo_contrast`, `photo_threshold`) remain for comparison.

## Effect (dev subset, Tesseract)

| Profile family | Complete recall | Numeric | CER |
|---|---|---|---|
| none | 0.427 | 0.916 | 0.340 |
| greyscale (`scan` / `photo`) | 0.700 | 0.921 | 0.307 |
| Otsu (`scan_otsu` / `photo_otsu`) | 0.718 (PSM 6) / 0.740 (PSM 4) | 0.962 / 0.957 | 0.256 / 0.226 |

## Known failure modes

* Strong motion blur cannot be repaired; such photos are refused before OCR (`image_too_blurry`).
* Very small text (≈9 px) still reads poorly after upscaling; the user is warned to move closer.
* A page photographed on a background of similar brightness may not yield a page boundary; the photo is then
  processed without perspective correction and a message asks for a darker plain surface.
* Print on the desk beside the page also stops the page from being cut out; the whole picture is then read.
* A scan with a strong shadow counts as a photo since version 1.1.0 and is refused where photos are off (production).
