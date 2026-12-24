"""Packages do not import each other in circles (audit package 6, AUD-01-006). CI runs the same check."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_circular_imports():
    r = subprocess.run([sys.executable, "tools/check_dependencies.py"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout
    assert " 0 circular" in r.stdout
