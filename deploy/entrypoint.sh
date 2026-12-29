#!/bin/sh
# PreventVital container entrypoint (Phase 13). Applies migrations, checks the configuration, starts gunicorn.
set -eu

MODEL_DIR="${PREVENTVITAL_EMERGENCY_MODEL_DIR:-models/emergency}"
# SEP-3: which application this container runs. both (as before) | preventvital | medibot
# SEP-6: an image made for one application holds only its files and never starts the other.
if [ -n "${IMAGE_APPLICATION:-}" ] && [ "${START_APPLICATION:-both}" != "$IMAGE_APPLICATION" ]; then
  echo "This image holds $IMAGE_APPLICATION only: START_APPLICATION=${START_APPLICATION:-both} is refused" >&2; exit 2
fi
case "${START_APPLICATION:-both}" in
  both) MODULE=app; COMMANDS=preventvital ;;
  preventvital) MODULE=preventvital_app; COMMANDS=preventvital ;;
  medibot) MODULE=medibot_app; COMMANDS=medibot; MODEL_DIR="${MEDIBOT_EMERGENCY_MODEL_DIR:-$MODEL_DIR}"
    case "${1:-web}" in web|maintenance) ;; *) echo "MediBot has no $1 process" >&2; exit 2 ;; esac
    if [ "${PREVENTVITAL_EMBEDDED_WORKER:-0}" = "1" ]; then echo "MediBot has no report worker: unset PREVENTVITAL_EMBEDDED_WORKER" >&2; exit 2; fi ;;
  *) echo "START_APPLICATION must be both, preventvital or medibot" >&2; exit 2 ;;
esac

# AUD-00-007: no chat without every emergency layer. A missing or changed model stops the container here, before the database is touched.
if [ "${1:-web}" = "web" ]; then
  python tools/fetch_emergency_model.py --check "$MODEL_DIR"
  python -m preventvital.knowledge.emergency_model "$MODEL_DIR"   # PO-02: and it really runs
fi
umask 077
if [ -n "${PREVENTVITAL_LAB_STORAGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_LAB_STORAGE_DIR" && chmod 700 "$PREVENTVITAL_LAB_STORAGE_DIR"
fi
if [ -n "${PREVENTVITAL_KNOWLEDGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_KNOWLEDGE_DIR" && chmod 700 "$PREVENTVITAL_KNOWLEDGE_DIR"
fi
if [ "${PREVENTVITAL_SKIP_MIGRATE:-0}" != "1" ] && [ "${1:-web}" = "web" ]; then
  flask --app "$MODULE" "$COMMANDS" migrate
fi
EVERY="${PREVENTVITAL_MAINTENANCE_SECONDS:-3600}"
# Phase 24: supervised, so a crash or hang while reading one document does not stop report reading.
worker() { exec python deploy/supervise.py -- flask --app "$MODULE" preventvital lab-worker --hard-deadline; }
maintenance() { exec python deploy/supervise.py --every "$EVERY" -- flask --app "$MODULE" "$COMMANDS" maintenance; }
# Phase 21B: asynchronous lab extraction. Needs the same database, key and LAB_STORAGE_DIR volume as the web service;
# run one or more of these next to it. Migrations are left to the web service.
if [ "${1:-web}" = "worker" ]; then worker; fi
if [ "${1:-web}" = "maintenance" ]; then maintenance; fi
# Audit package 6: tells a person when something is wrong. Best run on another computer than the service (deploy/watch.py).
watch() { exec python deploy/supervise.py -- python deploy/watch.py; }
if [ "${1:-web}" = "watch" ]; then watch; fi
if [ "${PREVENTVITAL_EMBEDDED_WORKER:-0}" != "1" ]; then
  exec gunicorn "$MODULE:create_app()" --config deploy/gunicorn.conf.py
fi
# Phase 24: one container runs everything. Needed where the report disk attaches to a single instance (render.yaml):
# production queues uploads, so without a worker beside the web server no report would ever be read.
worker & WORKER=$!
maintenance & UPKEEP=$!
watch & WATCH=$!
gunicorn "$MODULE:create_app()" --config deploy/gunicorn.conf.py & WEB=$!
trap 'kill -TERM "$WEB" "$WORKER" "$UPKEEP" "$WATCH" 2>/dev/null || true' TERM INT
CODE=0
wait "$WEB" || CODE=$?
while kill -0 "$WEB" 2>/dev/null; do wait "$WEB" && CODE=0 || CODE=$?; done   # wait returns early on a signal
kill -TERM "$WORKER" "$UPKEEP" "$WATCH" 2>/dev/null || true
wait || true
exit "$CODE"
