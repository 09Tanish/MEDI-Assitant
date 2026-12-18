# OCR technology comparison (OCR-04)

All candidates were evaluated for **local, offline** use only. No report, page or crop was sent to any external
OCR or AI service, and none would be without a separately approved privacy framework.

Machine: 4 vCPU, 15 GB RAM, no GPU (development container). Dataset: the frozen synthetic benchmark
(`evaluation/ocr/manifest_v1.json`, see `docs/evaluation/PHASE21_OCR_BENCHMARK.md`). The engine comparison used a
36-document stratified **dev** subset (`10 scanned, 4 screenshots, 2 HEIC, 2 per photo condition`); validation and
holdout were not used for selection.

## 1. Candidates

| Engine | Licence | Model size | Offline | Status here |
|---|---|---|---|---|
| Tesseract 5.3.4 (LSTM, `eng`) via pytesseract | Apache-2.0 | ~4 MB `eng.traineddata` (system package) | yes | **evaluated** (PSM 6 and PSM 4) |
| RapidOCR 1.2.3 (PaddleOCR PP-OCRv3 det/rec/cls, ONNX Runtime) | Apache-2.0 | 2.4 + 10.7 + 0.6 MB, inside the wheel | yes | **evaluated** |
| PaddleOCR (Paddle runtime) | Apache-2.0 | — | yes | **blocked**: the model host `paddleocr.bj.bcebos.com` was refused by the network proxy (HTTP 403). RapidOCR runs the same PP-OCRv3 models through ONNX instead. |
| docTR (Mindee) | Apache-2.0 (code) | — | yes | **blocked**: model weights on GitHub release assets returned HTTP 403 |
| Surya | GPL-3.0 code; model weights under a restricted licence (commercial-use limits) | — | yes | **blocked**: Hugging Face weights returned HTTP 401; licence also unsuitable without legal review |
| EasyOCR | Apache-2.0 | — | yes | not attempted: needs PyTorch weights from a GitHub release host (same block as docTR) |
| Cloud OCR (Google, Azure, AWS, …) | commercial | — | **no** | excluded: would send patient documents to an external provider |
| OpenCV (preprocessing, not OCR) | Apache-2.0 | — | yes | used; `opencv.org` downloads were also refused, the PyPI wheel was used |

Network blockers are recorded exactly as observed on 2026-12-18. Unblocking `paddleocr.bj.bcebos.com` and
`opencv.org` was proposed as an environment change; neither is needed for the selected configuration.

## 2. Measurements (dev subset, 36 documents)

Complete observation = name, value, unit and reference interval all correct. Accuracy figures are over matched
observations; recall and precision are over ground-truth and predicted observations. Latency was measured while
other jobs shared the machine (see §4).

| Config (engine, preprocessing) | Complete recall | Precision | Numeric | Unit | Interval | Whole report | CER | Scanned recall | Photo JPEG recall | Peak RSS MB | Median s (scan / photo) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Tesseract PSM 6, no preprocessing | 0.427 | 0.622 | 0.916 | 0.893 | 0.801 | 0.278 | 0.340 | 0.657 | 0.210 | 257 | 2.07 / 1.06 |
| Tesseract PSM 6, greyscale profiles | 0.700 | 0.743 | 0.921 | 0.921 | 0.785 | 0.472 | 0.307 | 0.657 | 0.645 | 254 | 3.40 / 2.79 |
| Tesseract PSM 6, Otsu profiles | 0.718 | 0.765 | 0.962 | 0.872 | 0.900 | 0.361 | 0.256 | 0.881 | 0.597 | 291 | 3.83 / 3.91 |
| **Tesseract PSM 4, Otsu profiles** | **0.740** | **0.781** | 0.957 | 0.881 | **0.929** | **0.500** | **0.226** | 0.881 | 0.629 | 289 | 2.17 / 1.81 |
| RapidOCR, greyscale profiles | 0.740 | 0.774 | 1.000 | 0.919 | 0.837 | 0.417 | 0.270 | 0.761 | 0.669 | 1943 | 6.41 / 4.54 |
| RapidOCR, Otsu profiles | 0.648 | 0.656 | 0.985 | 0.788 | 0.916 | 0.194 | 0.225 | 0.776 | 0.540 | 1995 | 3.55 / 3.10 |

Raw results: produced by `tools/evaluate_phase21.py --cases <subset> --config <json>`; the per-configuration JSON
summaries are in `docs/evaluation/phase21_ocr_results.json` (`engine_comparison`).

Caveats:
* 36 documents; differences of a few points are within noise. The RapidOCR greyscale run finished after two
  small parser guards were added (date-shaped values, unmapped rows without unit or interval), which can only
  reduce spurious rows; the other rows predate them.
* RapidOCR returns no per-word confidence comparable to Tesseract's, so its results were all held for review.
* Tesseract + RapidOCR cross-checking (`LAB_OCR_CROSSCHECK=rapidocr`): see §3.

## 3. Decision

Default: **Tesseract PSM 4 with the Otsu preprocessing profiles** (`LAB_OCR_ENGINE=tesseract_psm4`,
`LAB_PREPROCESS_SCAN=scan_otsu`, `LAB_PREPROCESS_PHOTO=photo_otsu`). It had the best complete recall, precision,
interval accuracy, whole-report rate and CER in this comparison, at about 290 MB peak memory against about 2 GB for
RapidOCR. Binarisation did not reduce numeric accuracy against the greyscale profile (0.957 vs 0.921), which was
the condition for adopting a binarising profile (`docs/data/DOCUMENT_PREPROCESSING.md`).

RapidOCR stays available as an optional engine and cross-check (`requirements-ocr.txt`). Its numeric reading was
the most accurate on matched values (1.000), so it is a candidate second opinion on value cells where memory allows.
The cross-check run on the same subset is reported in `docs/evaluation/PHASE21_OCR_BENCHMARK.md` §6; it is not
enabled by default.

## 4. Operational notes

* Tesseract uses OpenMP threads; under concurrent load single pages occasionally took more than 60 s, which is
  why per-call and whole-document timeouts exist. Dedicated performance figures: `PHASE21_OCR_BENCHMARK.md` §7.
* Deployment requirements: `docs/operations/OCR_DEPLOYMENT_REQUIREMENTS.md`.
