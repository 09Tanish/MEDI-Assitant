#!/bin/sh
# PreventVital container entrypoint (Phase 13). Applies migrations, checks the configuration, starts gunicorn.
set -eu
umask 077
if [ -n "${PREVENTVITAL_LAB_STORAGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_LAB_STORAGE_DIR" && chmod 700 "$PREVENTVITAL_LAB_STORAGE_DIR"
fi
if [ -n "${PREVENTVITAL_KNOWLEDGE_DIR:-}" ]; then
  mkdir -p "$PREVENTVITAL_KNOWLEDGE_DIR" && chmod 700 "$PREVENTVITAL_KNOWLEDGE_DIR"
fi
if [ "${PREVENTVITAL_SKIP_MIGRATE:-0}" != "1" ]; then
  flask --app app preventvital migrate
fi
exec gunicorn "app:create_app()" --config deploy/gunicorn.conf.py
