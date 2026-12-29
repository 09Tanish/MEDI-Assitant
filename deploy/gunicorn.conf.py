"""Gunicorn settings for PreventVital (Phase 13). Values are operational defaults, overridable by environment."""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
# One worker process: each holds the emergency model and the search index in memory (about 340 MB). Conversations, limits and
# reports are shared through the database since audit package 6, so further instances or processes can be added. Threads give concurrency inside that process.
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# Lab extraction (OCR) runs inside the upload request in this release; 120 s covers a 20-page scanned PDF at the
# configured OCR timeout. Requests that need longer fail safely and the report stays "failed", never half-saved.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
keepalive = 5
control_socket_disable = True      # nobody manages the server through a socket, and the program may not write in its folder
# A new worker now and then bounds memory growth. While it starts, this instance makes its visitors wait for some seconds.
max_requests = int(os.environ.get("GUNICORN_MAX_REQUESTS", "10000"))
max_requests_jitter = max_requests // 10
WARM_SECONDS = 60


def post_worker_init(worker):
    """Load the knowledge search before the first visitor, not while somebody waits. A failure never stops the start: the
    first question tries again, and the emergency check does not need it."""
    import threading

    def warm():
        try:
            app = worker.app.wsgi()
            if app.extensions["preventvital"].cfg["APPLICATION"] == "medibot":      # it answers without the library
                app.extensions["medical_safety"].semantic_emergency.ready()
                return
            from preventvital.knowledge.service import get_service
            get_service(app).warm()
        except Exception as exc:  # noqa: BLE001
            worker.log.warning("knowledge search not loaded in advance: %s", type(exc).__name__)

    t = threading.Thread(target=warm, daemon=True)
    t.start()
    t.join(WARM_SECONDS)


accesslog = None               # the application writes its own non-sensitive access log (preventvital.ops)
errorlog = "-"
loglevel = "info"
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1")
