"""Run another audit script with the settings the application ships with.

    PYTHONPATH=<code tree> python docs/audit/scripts/package3_app_settings.py SCRIPT.py [its arguments]

Found during package 3: `tools/evaluate_phase21.py` and the scripts built on it read pictures with the library defaults
(profiles `scan` and `photo`), while the application uses `scan_otsu` and `photo_otsu` (preventvital/config.py). Files
measured through this runner have `_app` in their name; the earlier ones are kept as they are.
"""
import runpy
import sys

sys.path[:0] = ["."]
from preventvital.config import BaseConfig  # noqa: E402
from preventvital.labs.docintel import pipeline  # noqa: E402

APP = {k: getattr(BaseConfig, k) for k in ("LAB_OCR_ENGINE", "LAB_PREPROCESS_SCAN", "LAB_PREPROCESS_PHOTO")}
_read = pipeline.analyse_document
pipeline.analyse_document = lambda data, kind, cfg, *a, **k: _read(data, kind, {**cfg, **APP}, *a, **k)

if __name__ == "__main__":
    print("application settings:", APP)
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
