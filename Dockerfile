# syntax=docker/dockerfile:1
# PreventVital research MVP image (Phase 13). The built React bundle is committed in static/app, so no Node here.
# Ubuntu 24.04 LTS: Python 3.12 (the CI version), tesseract-ocr for lab reports, and the PostgreSQL 16 client whose
# pg_dump/pg_restore match the PostgreSQL 16 database used in CI and in render.yaml (tools/backup.py).
FROM ubuntu:24.04
LABEL org.opencontainers.image.title="PreventVital research MVP" org.opencontainers.image.version="0.13.0-R1-rc.1" org.opencontainers.image.description="Research MVP release candidate. Not a clinical service."

ARG WITH_SEMANTIC_EMBEDDINGS=0
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PREVENTVITAL_ENV=production \
    PREVENTVITAL_LOG_FORMAT=json \
    HF_HUB_OFFLINE=1 \
    MEDIBOT_DB_PATH=/data/medibot_chat.db \
    PREVENTVITAL_EMERGENCY_MODEL_DIR=/opt/models/emergency \
    PREVENTVITAL_EMBEDDING_BACKEND=onnx \
    DEBIAN_FRONTEND=noninteractive \
    PATH=/opt/venv/bin:$PATH

# apt verifies every package against Ubuntu's signing keys, so the default mirrors are used as they are. Builds
# behind an inspecting HTTPS-only proxy pass the proxy's CA as the BuildKit secret "build_ca": apt then switches to
# HTTPS and trusts that CA for this step only; the CA is never written into the image.
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then sed -i 's|http://|https://|g' /etc/apt/sources.list.d/ubuntu.sources \
      && install -m 0644 /run/secrets/build_ca /tmp/build_ca.pem \
      && echo 'Acquire::https::CAInfo "/tmp/build_ca.pem";' > /etc/apt/apt.conf.d/99build-ca; fi \
 && apt-get update \
 && apt-get install -y --no-install-recommends python3.12 python3.12-venv ca-certificates \
      tesseract-ocr tesseract-ocr-eng postgresql-client-16 \
 && rm -f /etc/apt/apt.conf.d/99build-ca /tmp/build_ca.pem && rm -rf /var/lib/apt/lists/* \
 && python3.12 -m venv /opt/venv

WORKDIR /app
COPY requirements.txt requirements.lock requirements-rag.txt ./
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi \
 && pip install --upgrade pip && pip install --require-hashes -r requirements.lock \
 && if [ "$WITH_SEMANTIC_EMBEDDINGS" = "1" ]; then \
      pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-rag.txt; \
    fi

# AUD-00-007: the emergency model (90 MB, no PyTorch) is part of every image; the build fails if a checksum differs.
COPY preventvital/knowledge/emergency_model.json preventvital/knowledge/
COPY tools/fetch_emergency_model.py tools/
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export SSL_CERT_FILE=/run/secrets/build_ca; fi \
 && python tools/fetch_emergency_model.py /opt/models/emergency

COPY . .
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export SSL_CERT_FILE=/run/secrets/build_ca; fi \
 && (python setup_offline_data.py || echo "NLTK data not downloaded: MediBot uses its built-in normaliser") \
 && useradd --system --uid 10001 --home /app preventvital \
 && mkdir -p /data && chown preventvital /data && chmod 700 /data

USER preventvital
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=4)"
# AUD-07-005: which commit this image was built from (docker build --build-arg GIT_COMMIT=$(git rev-parse HEAD) .).
# Last, so that a new commit does not rebuild the layers above.
ARG GIT_COMMIT=unknown
ENV PREVENTVITAL_COMMIT=$GIT_COMMIT
LABEL org.opencontainers.image.revision=$GIT_COMMIT
ENTRYPOINT ["deploy/entrypoint.sh"]
