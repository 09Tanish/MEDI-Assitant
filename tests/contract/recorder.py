"""
Compares every JSON answer in the test suite with docs/api/openapi.json, or records the form of the answers when
PREVENTVITAL_RECORD_CONTRACT names a folder (tools/api_contract.py). Names and types only, never values.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from pathlib import Path

from flask import request, request_finished

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import api_contract as contract  # noqa: E402

FOLDER = os.environ.get("PREVENTVITAL_RECORD_CONTRACT")
seen: dict[str, dict] = {}
found: list[str] = []
_lock = threading.Lock()
_spec: dict = {}


def _described() -> dict:
    if not _spec and contract.SPEC.exists():
        _spec.update(json.loads(contract.SPEC.read_text())["paths"])
    return _spec


@request_finished.connect
def _answer(_app, response, **_):
    rule = request.url_rule
    if rule is None or not rule.rule.startswith("/api") or request.method in ("HEAD", "OPTIONS") or response.status_code >= 500:
        return
    path = re.sub(r"<(?:[^:<>]+:)?(\w+)>", r"{\1}", rule.rule)
    kind = response.mimetype if response.status_code != 204 else ""
    value = response.get_json(silent=True) if kind == "application/json" else None
    if FOLDER:
        key = f"{request.method} {path} {response.status_code}"
        new = contract.shape(value) if kind == "application/json" else {}
        with _lock:
            old = seen.get(key)
            seen[key] = {"type": kind, "shape": contract.merge(old["shape"], new) if old else new}
        return
    op = _described().get(path, {}).get(request.method.lower())
    if op is None or response.status_code >= 400:
        return                                  # test-only routes; refusals all have one form (tests/contract)
    r = op["responses"].get(str(response.status_code))
    if r is None:
        found.append(f"{request.method} {path}: status {response.status_code} is not described")
    elif kind == "application/json":
        found.extend(f"{request.method} {path}: {p}" for p in
                     contract.problems(value, r.get("content", {}).get(kind, {}).get("schema", {}))[:5])


def finish() -> None:
    if FOLDER and seen:
        os.makedirs(FOLDER, exist_ok=True)
        Path(FOLDER, f"{os.getpid()}.json").write_text(json.dumps(seen))
