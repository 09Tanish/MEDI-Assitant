# syntax=docker/dockerfile:1
# PreventVital research MVP image (Phase 13). The built React bundle is committed in static/app, so no Node here.
# Ubuntu 24.04 LTS: Python 3.12 (the CI version), tesseract-ocr for lab reports, and the PostgreSQL 16 client whose
# pg_dump/pg_restore match the PostgreSQL 16 database used in CI and in render.yaml (tools/backup.py).
#
# SEP-6: one image for each application. Nothing here is released.
#   docker build --target preventvital --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t preventvital .
#   docker build --target medibot      --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t medibot .
# Without --target: both on one server, as before (development, research demonstration).
# Fixed by its checksum. To renew it: docker buildx imagetools inspect ubuntu:24.04. The newest updates are installed below anyway.
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS base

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
# Audit package 6: only pg_dump and pg_restore are taken from the PostgreSQL client package (apt still verifies it); the
# package itself would bring Perl. They are not in the package list of the image: rebuild it for PostgreSQL updates.
# Phase 17: security updates that came out after the base image are installed too; CI fails when one is missing.
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then sed -i 's|http://|https://|g' /etc/apt/sources.list.d/ubuntu.sources \
      && install -m 0644 /run/secrets/build_ca /tmp/build_ca.pem \
      && echo 'Acquire::https::CAInfo "/tmp/build_ca.pem";' > /etc/apt/apt.conf.d/99build-ca; fi \
 && apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends python3.12 python3.12-venv ca-certificates \
      tesseract-ocr tesseract-ocr-eng libpq5 liblz4-1 libzstd1 zlib1g \
 && cd /tmp && apt-get download postgresql-client-16 && dpkg-deb -x postgresql-client-16_*.deb pg \
 && install -m 0755 pg/usr/lib/postgresql/16/bin/pg_dump pg/usr/lib/postgresql/16/bin/pg_restore /usr/local/bin/ \
 && rm -rf /tmp/pg /tmp/postgresql-client-16_*.deb && cd / \
 && rm -f /etc/apt/apt.conf.d/99build-ca /tmp/build_ca.pem && rm -rf /var/lib/apt/lists/* \
 && python3.12 -m venv /opt/venv

WORKDIR /app
# Audit package 6: test files, C headers, the test tool and pip are removed in the same step, so they are in no layer. The
# last line fails the build if one of them was needed. Compiled Python files stay: without them the start takes twice as long.
COPY requirements.txt requirements.lock requirements-rag.txt ./
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi \
 && pip install --require-hashes -r requirements.lock \
 && if [ "$WITH_SEMANTIC_EMBEDDINGS" = "1" ]; then \
      pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-rag.txt; \
    fi \
 && pip uninstall -y -q pytest pygments iniconfig pluggy hf-xet \
 && find /opt/venv/lib/python3.12/site-packages -type d -name tests -prune -exec rm -rf {} + \
 && rm -rf /opt/venv/lib/python3.12/site-packages/pymupdf/mupdf-devel \
      /opt/venv/lib/python3.12/site-packages/pip* \
 && python -c "import pymupdf, cv2, sklearn, scipy.sparse, onnxruntime, tokenizers; pymupdf.open().new_page().find_tables()"

# AUD-00-007: the emergency model (90 MB, no PyTorch) is part of every image; the build fails if a checksum differs.
COPY preventvital/knowledge/emergency_model.json preventvital/knowledge/
COPY tools/fetch_emergency_model.py tools/
RUN --mount=type=secret,id=build_ca,required=false \
    if [ -f /run/secrets/build_ca ]; then export SSL_CERT_FILE=/run/secrets/build_ca; fi \
 && python tools/fetch_emergency_model.py /opt/models/emergency

# The NLTK word lists are no longer downloaded: they lay in the home folder of root, where the application cannot read, so
# MediBot has always used its built-in normaliser here (audit package 6; about 170 MB).
# No code is in this stage, so a change of the code does not rebuild it.
RUN useradd --system --uid 10001 --home /app preventvital \
 && mkdir -p /data && chown preventvital /data && chmod 700 /data
USER preventvital
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=4)"
ENTRYPOINT ["deploy/entrypoint.sh"]

# The files of one application: tools/one_application.py removes what belongs to the other (governance/applications.json).
FROM base AS files-both
USER 0
COPY . .
RUN python -m compileall -q *.py medical_safety preventvital chatbot migrations
FROM files-both AS files-preventvital
RUN python tools/one_application.py preventvital
FROM files-both AS files-medibot
RUN python tools/one_application.py medibot

# AUD-07-005: which commit an image was built from. Last, so that a new commit does not rebuild the layers above.
FROM base AS medibot
COPY --from=files-medibot /app /app
ENV START_APPLICATION=medibot IMAGE_APPLICATION=medibot
LABEL org.opencontainers.image.title="MediBot research prototype" org.opencontainers.image.version="0.13.0-R1-rc.1" org.opencontainers.image.description="Research prototype. Not a clinical service."
ARG GIT_COMMIT=unknown
ENV PREVENTVITAL_COMMIT=$GIT_COMMIT
LABEL org.opencontainers.image.revision=$GIT_COMMIT

FROM base AS preventvital
COPY --from=files-preventvital /app /app
ENV START_APPLICATION=preventvital IMAGE_APPLICATION=preventvital
LABEL org.opencontainers.image.title="PreventVital research MVP" org.opencontainers.image.version="0.13.0-R1-rc.1" org.opencontainers.image.description="Research MVP release candidate. Not a clinical service."
ARG GIT_COMMIT=unknown
ENV PREVENTVITAL_COMMIT=$GIT_COMMIT
LABEL org.opencontainers.image.revision=$GIT_COMMIT

FROM base AS both
COPY --from=files-both /app /app
LABEL org.opencontainers.image.title="PreventVital research MVP" org.opencontainers.image.version="0.13.0-R1-rc.1" org.opencontainers.image.description="Joint development server of two applications. Never a release."
ARG GIT_COMMIT=unknown
ENV PREVENTVITAL_COMMIT=$GIT_COMMIT
LABEL org.opencontainers.image.revision=$GIT_COMMIT
