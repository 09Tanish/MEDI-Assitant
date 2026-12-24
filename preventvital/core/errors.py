"""API errors and strict JSON input validation."""
from __future__ import annotations

import re

from flask import jsonify, request


class ConfigError(RuntimeError):
    """Raised when required production configuration is missing or unsafe."""


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: dict | None = None, **extra) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.headers = headers or {}
        self.extra = extra
        self.first_in_window = False        # rate limits: the first refusal of this window (api/__init__.py)

    def to_response(self):
        resp = jsonify({"error": self.message, "code": self.code, **self.extra})
        resp.status_code = self.status
        for k, v in self.headers.items():
            resp.headers[k] = v
        return resp


def json_body(allowed: set[str], required: set[str] = frozenset()) -> dict:
    """Parse a JSON object, rejecting unknown fields (blocks mass-assignment such as `roles`)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    unknown = set(data) - allowed
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown fields in request.", fields=sorted(unknown))
    missing = [k for k in required if data.get(k) in (None, "")]
    if missing:
        raise ApiError(400, "missing_fields", "Required fields are missing.", fields=sorted(missing))
    return data


_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")


def clean_email(value) -> str:
    if not isinstance(value, str):
        raise ApiError(400, "invalid_email", "Enter a valid email address.")
    email = value.strip().lower()
    if len(email) > 254 or not _EMAIL_RE.match(email):
        raise ApiError(400, "invalid_email", "Enter a valid email address.")
    return email


def require_str(data: dict, key: str, max_len: int) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value or len(value) > max_len:
        raise ApiError(400, "invalid_field", f"'{key}' must be text of at most {max_len} characters.", fields=[key])
    return value
