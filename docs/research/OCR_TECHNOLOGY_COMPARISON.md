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
| PaddleOCR 3.8.0 / PaddlePaddle 3.3.1, PP-OCRv5 mobile det + rec | Apache-2.0 (software); model cards state Apache-2.0 [LEGAL: confirm for the deployed copy] | 4.8 + 17 MB | yes | **evaluated in Phase 21B** (§5). Weights obtained from the official PaddlePaddle Hugging Face repositories after `paddleocr.bj.bcebos.com`, `modelscope.cn` and `aistudio.baidu.com` were refused; no restriction was bypassed. Optional application engine since Phase 21B. |
| docTR 1.2.0 (Mindee), db_resnet50 + crnn_vgg16_bn | Apache-2.0 (code); no separate weight licence found [LEGAL: confirm] | 102 + 63 MB | yes | **evaluated in Phase 21B** (§5) after `doctr-static.mindee.com` was approved as an environment host. Evaluation only. |
| Surya | GPL-3.0 code; weights CC-BY-NC-SA-4.0 (non-commercial) | — | yes | **excluded on licence** (Phase 21B): the weight licence forbids commercial use; nothing was downloaded |
| Docling 2.159.1 (layout Heron + TableFormer; OCR by local Tesseract) | MIT (code); models Apache-2.0 / CDLA-Permissive-2.0 | ~350 MB | yes | **evaluated in Phase 21B** as a table-structure alternative (§5). Evaluation only. |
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

## 5. Phase 21B comparison (previously blocked engines)

Same machine class, same frozen v1 benchmark, same scoring (`tools/evaluate_phase21.py`), same 36-document dev
subset for screening, then the full **dev** (185 documents) and **validation** (105) splits for the two finalists.
The v1 hold-out was not used. Each engine ran alone on the machine. Weights were loaded from local caches with
`HF_HUB_OFFLINE=1`; no document left the machine.

### 5.1 Screening (dev subset, 36 documents)

| Config | Complete recall | Precision | Numeric | Unit | Interval | Whole report | CER | Peak RSS MB | Median s (scan / photo) |
|---|---|---|---|---|---|---|---|---|---|
| Tesseract PSM 4, Otsu (default) | 0.740 | 0.792 | 0.957 | 0.881 | 0.929 | 0.500 | 0.226 | 301 | 2.7 / 2.2 |
| docTR, greyscale profiles | 0.670 | 0.714 | 0.981 | 0.928 | 0.809 | 0.250 | 0.232 | 1693 | 10.7 / 9.7 |
| docTR, Otsu profiles | 0.678 | 0.730 | 0.990 | 0.906 | 0.822 | 0.167 | 0.234 | 1742 | 10.1 / 8.8 |
| PaddleOCR PP-OCRv5, greyscale, library default size | **0.894** | **0.949** | 1.000 | 0.953 | 0.995 | **0.806** | 0.248 | 4092 | 21.3 / 16.5 |
| PaddleOCR, greyscale, detection side 1100 | 0.877 | 0.943 | 1.000 | 0.943 | 0.995 | 0.778 | 0.225 | 1817 | 8.6 / 6.6 |
| PaddleOCR, greyscale, detection side 1400 | 0.868 | 0.929 | 1.000 | 0.929 | 1.000 | 0.750 | 0.212 | 2021 | 8.2 / 7.7 |
| PaddleOCR, Otsu profiles | 0.758 | 0.839 | 0.990 | 0.939 | 0.944 | 0.444 | 0.248 | 4097 | 20.7 / 16.8 |
| Docling (TableFormer cells, Tesseract OCR) | 0.220 | 0.329 | 0.541 | 0.760 | 0.678 | 0.056 | 0.686 | 2255 | 5.8 / 6.3 |

Findings:
* **PaddleOCR with greyscale profiles** was clearly best. Binarisation hurts it (unlike Tesseract). Capping the
  detection input at 1100 px kept accuracy within noise of the default and cut memory by 55% and time by 60%.
* **docTR** read numbers well on matched rows but missed more rows and split table cells badly; slower than
  Tesseract and not better on any summary metric.
* **Docling** reconstructed table grids on clean scans, but on this benchmark header mapping and merged cells lost
  most rows; it would need a dedicated adapter and is not pursued.
* PaddleOCR with the Otsu profile produced **one wrong observation with no mandatory check** under the Tesseract
  thresholds. The thresholds are engine-specific, so confidence 1.1.0 applies them only to the engines they were
  calibrated on; any other engine makes value, unit and interval mandatory checks on OCR pages.

### 5.2 Full dev and validation splits

| Split | Config | Complete recall | Precision | Numeric (all) | Unit | Interval | Whole report | Wrong among observations with no mandatory check | Wrong among highlighted | Peak RSS MB | Median s (scan / photo) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev (185) | Tesseract default | 0.848 | 0.895 | 0.968 | 0.945 | 0.967 | 0.587 | 0 / 289 | 122 / 967 | 539 | 2.1 / 1.8 |
| dev (185) | PaddleOCR, side 1100 | **0.929** | **0.973** | **0.998** | 0.975 | 0.997 | **0.864** | 0 / 277 | 33 / 987 | 1958 | 7.7 / 6.5 |
| validation (105) | Tesseract default | 0.821 | 0.870 | 0.975 | 0.953 | 0.971 | 0.529 | 0 / 207 | 15.9% | 482 | 2.2 / 1.8 |
| validation (105) | PaddleOCR, side 1100 | **0.932** | **0.974** | 0.995 | 0.980 | 1.000 | **0.846** | 0 / 204 | 3.2% | 1831 | 7.3 / 6.6 |

Environment note: these full-split runs loaded OpenCV 4.10 / NumPy 2.3.5 from the PaddleOCR package directory for
both engines. With the application's OpenCV 5.1 / NumPy 2.5.5 the Tesseract default measured dev 0.851 / 0.582 and
validation 0.814 / 0.490 (recall / whole report), with zero wrong observations lacking a mandatory check
(`docs/evaluation/PHASE21B_OCR_EVALUATION.md` §1).

Dev photographs, complete recall (Tesseract → PaddleOCR): clean 0.79 → 1.00, glare 0.74 → 0.93, shadow 0.76 →
0.93, low light 0.84 → 0.94, perspective 0.73 → 0.96, low resolution 0.35 → 0.82, cropped 0.83 → 1.00. Blurred
photographs are refused by the quality gate in both (recall 0 by design).

### 5.3 Decision (Phase 21B)

* **Default unchanged: Tesseract PSM 4 with Otsu profiles.** It is small (system package, ~0.5 GB peak), fast
  and its abstention thresholds are calibrated.
* **PaddleOCR PP-OCRv5 mobile becomes an optional application engine** (`LAB_OCR_ENGINE=paddleocr`,
  `requirements-ocr-paddle.txt`, greyscale profiles `scan`/`photo`, `LAB_PADDLE_DET_MAX_SIDE=1100`). Measured
  benefit: about +8 to +11 points complete recall and +28 to +32 points whole-report exact on dev and validation.
  Cost: about 2 GB peak memory and 3.5x latency, so it belongs in the queued worker. Models load only from
  `LAB_PADDLE_MODEL_DIR`; selecting it without that directory is a configuration error. Because its confidences
  are not calibrated, **every value, unit and interval it reads by OCR is a mandatory check**, so it reduces
  correction work (better pre-filled values) but not the number of fields to verify.
* Making PaddleOCR the default needs: legal confirmation of the weight licence, a container image that carries the
  models, a load test at release concurrency, and real-report evidence (W21, W23). Not done in Phase 21B.
* Hold-out confirmation: `docs/evaluation/PHASE21B_OCR_EVALUATION.md` (v2 locked hold-out, run once).
