"""Gunicorn settings for PreventVital (Phase 13). Values are operational defaults, overridable by environment."""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
# One worker process: anonymous MediBot chat sessions live in process memory (docs/operations/DEPLOYMENT_RUNBOOK.md).
# Sign-in and other account limits are shared through the database since audit package 2. Threads give concurrency inside that process.
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# Lab extraction (OCR) runs inside the upload request in this release; 120 s covers a 20-page scanned PDF at the
# configured OCR timeout. Requests that need longer fail safely and the report stays "failed", never half-saved.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
keepalive = 5
max_requests = 1000            # recycle the worker to bound memory growth
max_requests_jitter = 100
accesslog = None               # the application writes its own non-sensitive access log (preventvital.ops)
errorlog = "-"
loglevel = "info"
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1")
