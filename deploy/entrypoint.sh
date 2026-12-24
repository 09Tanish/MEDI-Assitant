#!/bin/sh
# PreventVital container entrypoint (Phase 13). Applies migrations, checks the configuration, starts gunicorn.
set -eu

# AUD-00-007: no chat without every emergency layer. A missing or changed model stops the container here, before the database is touched.
if [ "${1:-web}" = "web" ]; then
  python tools/fetch_emergency_model.py --check "${PREVENTVITAL_EMERGENCY_MODEL_DIR:-models/emergency}"
  python -m preventvital.knowledge.emergency_model "${PREVENTVITAL_EMERGENCY_MODEL_DIR:-models/emergency}"   # PO-02: and it really runs
fi
umask 077
if [ -n "${PREVENTVITAL_LAB_STORAGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_LAB_STORAGE_DIR" && chmod 700 "$PREVENTVITAL_LAB_STORAGE_DIR"
fi
if [ -n "${PREVENTVITAL_KNOWLEDGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_KNOWLEDGE_DIR" && chmod 700 "$PREVENTVITAL_KNOWLEDGE_DIR"
fi
if [ "${PREVENTVITAL_SKIP_MIGRATE:-0}" != "1" ] && [ "${1:-web}" = "web" ]; then
  flask --app app preventvital migrate
fi
EVERY="${PREVENTVITAL_MAINTENANCE_SECONDS:-3600}"
# Phase 24: supervised, so a crash or hang while reading one document does not stop report reading.
worker() { exec python deploy/supervise.py -- flask --app app preventvital lab-worker --hard-deadline; }
maintenance() { exec python deploy/supervise.py --every "$EVERY" -- flask --app app preventvital maintenance; }
# Phase 21B: asynchronous lab extraction. Needs the same database, key and LAB_STORAGE_DIR volume as the web service;
# run one or more of these next to it. Migrations are left to the web service.
if [ "${1:-web}" = "worker" ]; then worker; fi
if [ "${1:-web}" = "maintenance" ]; then maintenance; fi
# Audit package 6: tells a person when something is wrong. Best run on another computer than the service (deploy/watch.py).
watch() { exec python deploy/supervise.py -- python deploy/watch.py; }
if [ "${1:-web}" = "watch" ]; then watch; fi
if [ "${PREVENTVITAL_EMBEDDED_WORKER:-0}" != "1" ]; then
  exec gunicorn "app:create_app()" --config deploy/gunicorn.conf.py
fi
# Phase 24: one container runs everything. Needed where the report disk attaches to a single instance (render.yaml):
# production queues uploads, so without a worker beside the web server no report would ever be read.
worker & WORKER=$!
maintenance & UPKEEP=$!
watch & WATCH=$!
gunicorn "app:create_app()" --config deploy/gunicorn.conf.py & WEB=$!
trap 'kill -TERM "$WEB" "$WORKER" "$UPKEEP" "$WATCH" 2>/dev/null || true' TERM INT
CODE=0
wait "$WEB" || CODE=$?
while kill -0 "$WEB" 2>/dev/null; do wait "$WEB" && CODE=0 || CODE=$?; done   # wait returns early on a signal
kill -TERM "$WORKER" "$UPKEEP" "$WATCH" 2>/dev/null || true
wait || true
exit "$CODE"
