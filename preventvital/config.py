"""
Environment-based configuration for the PreventVital foundation.

Select a configuration with PREVENTVITAL_ENV = development | testing | production.
There is no default: development opens unreviewed content for demonstration, so a
forgotten setting stops the start instead of choosing it (audit finding AUD-06-005).
The start commands on this computer select development by themselves. Secrets are only ever
read from environment variables in production; development may fall back to locally
generated, git-ignored key files.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from urllib.parse import urlsplit

from .core.errors import ConfigError
from .core.keystore import KeyFile, KeyStoreError, open_wrapper, private_text, secret

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_VAR = "PREVENTVITAL_ENV"
BOTH, PREVENTVITAL, MEDIBOT = "both", "preventvital", "medibot"      # which application a server runs (server.py)
log = logging.getLogger(__name__)


class BaseConfig:
    ENV_NAME = "base"
    TESTING = False

    # Database. DATABASE_URL (Render/Heroku convention) or PREVENTVITAL_DATABASE_URL.
    DATABASE_URL: str | None = None
    AUTO_MIGRATE = False            # apply Alembic migrations at start-up
    ALLOW_SQLITE = True

    # Auth sessions (server-side, revocable). Security defaults, not clinical values.
    SESSION_IDLE_TIMEOUT_SECONDS = 30 * 60
    SESSION_ABSOLUTE_TIMEOUT_SECONDS = 12 * 60 * 60
    PASSWORD_RESET_TTL_SECONDS = 30 * 60
    REGISTRATION_TTL_SECONDS = 24 * 60 * 60
    SIGN_IN_PENDING_SECONDS = 10 * 60           # staff: time between password and second factor
    STEP_UP_SECONDS = 15 * 60                   # staff: role and second-factor changes need a code this recent
    SECOND_FACTOR_SETUP_TTL_SECONDS = 72 * 60 * 60   # setup code handed over by an administrator [SPEC]
    PASSWORD_MIN_LENGTH = 12
    PASSWORD_MAX_LENGTH = 128

    # Argon2id parameters (argon2-cffi defaults = RFC 9106 low-memory profile).
    ARGON2_TIME_COST = 3
    ARGON2_MEMORY_COST = 65536      # KiB
    ARGON2_PARALLELISM = 4

    # Rate limits: name -> (max attempts, window seconds). Shared by all processes and kept across restarts, except
    # medibot_write and knowledge_ask (core/ratelimit.py). [SPEC] engineering defaults.
    RATE_LIMITS = {
        "login_account": (10, 15 * 60),
        # NIST SP 800-63B-4, 3.2.2: at most 100 failed attempts in a row. A sign-in or a password reset starts again.
        "login_account_total": (100, 30 * 24 * 60 * 60),
        "login_ip": (50, 15 * 60),
        "second_factor": (5, 15 * 60),           # wrong codes per staff member
        "second_factor_total": (50, 30 * 24 * 60 * 60),   # in a row; then an administrator restarts the factor
        "second_factor_ip": (50, 15 * 60),
        "register_ip": (10, 60 * 60),
        "register_address": (3, 60 * 60),        # mails to one address
        "reset_request": (5, 60 * 60),
        "reset_confirm_ip": (20, 60 * 60),
        "reauth_account": (10, 15 * 60),
        "lab_upload": (20, 60 * 60),
        "lab_source_view": (600, 60 * 60),       # per user: page previews and source-region crops (Phase 21)
        "knowledge_ask": (30, 60),               # per client IP (anonymous access allowed)
        "knowledge_admin": (60, 60 * 60),        # per administrator
        "clinical_admin": (60, 60 * 60),         # per administrator or clinician
        "lab_interpret": (300, 60 * 60),         # per user: interpretations, cards, trends
        "vital_score": (300, 60 * 60),           # per user: score, history, domains, reproduce
        "risk": (300, 60 * 60),                  # per user: risk insights, history, reproduce
        "programs": (600, 60 * 60),              # per user: recommendations, enrollments, activities, progress
        "programs_public": (120, 60),            # per client IP: public program catalogue
        "health": (1200, 60 * 60),               # per user: vital signs, lifestyle, history, goals (PR 9)
        "incident_report": (20, 60 * 60),        # per user: safety incident reports (Phase 9B)
        "vita": (240, 60 * 60),                  # per user: VITA messages, context and conversations (Phase 10)
        "data_quality": (600, 60 * 60),          # per user: data-quality summary, review, amendments (Phase 20)
        "medibot_write": (120, 60),              # per client IP: original chatbot requests that do work (Phase 24)
        "report_export": (30, 60 * 60),          # per user: PDF export of a confirmed report (Phase 22)
    }

    # Account deletion grace period. 0 = erase immediately. [LEGAL] decision.
    DELETION_GRACE_SECONDS = 0

    # HTTPS / proxies
    FORCE_HTTPS = False
    HSTS_SECONDS = 0
    TRUSTED_PROXY_COUNT = 0

    # Laboratory reports (PR 2). Engineering limits, not clinical values.
    LAB_STORAGE_DIR: str | None = None          # encrypted report files; None = labs disabled (production)
    LAB_FILE_STORE = "disk"                     # disk | database: database when several instances share the reports
    SAFEKEEPING_DIR: str | None = None          # deletions and copies of audit seals, on another volume than the database
    LAB_STORAGE_MIN_FREE_BYTES = 256 * 1024 * 1024   # Phase 13: refuse uploads (503) and fail readiness below this
    # Phase 13: unreviewed medical illustrations. "research_labelled" shows them with the "not clinically reviewed"
    # label (research / demonstration builds); "off" hides them. Production defaults to off.
    ILLUSTRATION_POLICY = "research_labelled"
    # Phase 22: Hindi and Telugu interface text is a draft that no qualified translator has reviewed. "draft_labelled"
    # offers it with a label; "off" (production) serves English only. Medical content is never translated here.
    UI_TRANSLATION_POLICY = "draft_labelled"
    DB_STATEMENT_TIMEOUT_MS = 0                 # PostgreSQL only; 0 = no limit (Phase 24)
    MEDIBOT_SAVED_CHAT_DAYS = 365               # equals the device cookie lifetime: older chats are unreachable
    AUTH_RECORD_RETENTION_DAYS = 30             # ended sessions and used reset codes [LEGAL]
    AUDIT_KEY: str | None = None                # seals the audit log; default: derived from the session key
    ACCESS_LOG = False   # Phase 13: one non-sensitive line per request (method, route pattern, status, duration)
    LAB_MAX_UPLOAD_BYTES = 20 * 1024 * 1024
    LAB_MAX_PDF_PAGES = 20
    LAB_MAX_IMAGE_PIXELS = 40_000_000           # decompression-bomb guard for images and rendered pages
    LAB_MIN_IMAGE_SIDE = 200
    LAB_OCR_DPI = 300
    LAB_OCR_TIMEOUT_SECONDS = 60
    LAB_LOW_CONFIDENCE = 0.80                   # extraction confidence below this needs attention
    LAB_MAX_REPORTS_PER_USER = 500
    # Phase 10 (§20, docs/clinical/LAB_PHOTO_INVESTIGATION.md): camera-photo formats (JPG, HEIC) are not supported
    # for release. On synthetic simulated photos OCR lost decimal points and misread digits (tenfold errors), so
    # photo uploads are refused unless explicitly enabled for evaluation outside production. PDF and PNG remain.
    LAB_PHOTO_UPLOADS = False
    LAB_PROCESS_INLINE = True                   # extract during the upload request (False: queue for lab-worker)
    # Phase 21B asynchronous extraction (preventvital/labs/jobs.py). Engineering limits, not clinical values.
    LAB_QUEUE_MAX_PER_USER = 3                  # active (queued or running) jobs per user; more uploads get 429
    LAB_QUEUE_MAX_TOTAL = 200                   # active jobs overall; more uploads get 503
    LAB_MAX_ATTEMPTS = 3                        # attempts per report, including automatic recovery after a crash
    LAB_WORK_DIR: str | None = None             # worker temporary files; default <LAB_STORAGE_DIR>/.work
    LAB_WORKER_HARD_KILL = False                # set by the supervised worker process only (Phase 24)
    LAB_WORKER_MEMORY_MB = 0                    # worker address-space cap (Linux RLIMIT_AS); 0 = no cap
    # Phase 21 document intelligence (docs/architecture/PHASE21_LAB_DOCUMENT_INTELLIGENCE.md). Engine and
    # preprocessing profiles were selected by measurement on the dev split (docs/research/OCR_TECHNOLOGY_COMPARISON.md)
    LAB_EXTRACTOR = "docintel"                  # docintel | legacy (the pre-Phase-21 extractor, kept for rollback)
    LAB_OCR_ENGINE = "tesseract_psm4"           # tesseract | tesseract_psm4 | rapidocr | paddleocr  (all local)
    LAB_OCR_CROSSCHECK: str | None = None       # optional second local engine compared on value cells
    # Phase 21B optional engine (docs/research/OCR_TECHNOLOGY_COMPARISON.md section 5). Models are loaded only from
    # this directory (PP-OCRv5_mobile_det/ and PP-OCRv5_mobile_rec/); nothing is downloaded at run time.
    LAB_PADDLE_MODEL_DIR: str | None = None
    LAB_PADDLE_DET_MAX_SIDE = 1100              # detection input size, chosen on the dev subset (speed and memory)
    LAB_PREPROCESS_SCAN = "scan_otsu"
    LAB_PREPROCESS_PHOTO = "photo_otsu"
    LAB_PROCESS_DEADLINE_SECONDS = 240          # whole-document wall-clock limit for one extraction

    # AUD-00-007: local model of the semantic emergency layer (knowledge/emergency_semantic.py). auto | onnx | off.
    # Production always uses onnx and is not ready without it.
    EMERGENCY_MODEL = "auto"
    EMERGENCY_MODEL_DIR: str | None = None      # None = models/emergency in the application folder

    # Medical knowledge retrieval (PR 3). Retrieval/engineering settings only, not clinical values.
    KNOWLEDGE_DIR: str | None = None            # set = semantic search on. The index itself is in the database.
    KNOWLEDGE_VECTOR_STORE = "database"         # the only one: ChromaDB was removed in audit package 6
    KNOWLEDGE_EMBEDDING_BACKEND = "sentence-transformers"   # sentence-transformers | onnx (release image) | hashing (tests)
    KNOWLEDGE_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
    KNOWLEDGE_EMBEDDING_DEVICE = "cpu"
    # Unreviewed (pending_review) documents live in a separate development-only collection.
    # Production NEVER answers from it, whatever this says (enforced in load_config).
    KNOWLEDGE_ALLOW_UNREVIEWED = False
    # Audit package 1 (AUD-02-003): in production a content review or a release-gate decision older than this no longer
    # counts (knowledge/content_policy.py, assurance/gates.py). [CLINICAL][SPEC] an engineering default, not a reviewed
    # interval. PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS can shorten it; the limit itself cannot be switched off.
    CLINICAL_APPROVAL_MAX_AGE_DAYS = 365
    # PR 8: topic-aware hybrid, chosen on the development split only (end-to-end behaviour accuracy 0.982 vs 0.964;
    # docs/evaluation/NCD_CARDIAC_RAG_EVALUATION.md). One of hybrid | lexical | semantic | topic.
    KNOWLEDGE_DEFAULT_MODE = "topic"
    KNOWLEDGE_TOP_K = 4                         # evidence chunks given to the answer step
    KNOWLEDGE_CANDIDATES = 20                   # candidates per retriever before fusion
    KNOWLEDGE_RRF_K = 60                        # reciprocal-rank-fusion constant
    KNOWLEDGE_MAX_CHUNKS_PER_DOC = 2
    # PR 8B: NHLBI/NIDDK topics are split into many subpages; without a cap one topic's subpages can fill the whole
    # top-k and crowd out other organisations. At most this many documents per source family (0 = no cap).
    # Off by default: on development sets a cap of 2 helped PR 8's set (Hit@4 0.918 -> 0.939) and hurt PR 8B's
    # (0.933 -> 0.917), so no benefit was measured (docs/evaluation/ADVANCED_MEDICAL_RAG_EVALUATION.md).
    KNOWLEDGE_MAX_DOCS_PER_FAMILY = 0
    # Retrieval-quality floors (NOT clinical confidence): below both, the answer abstains.
    KNOWLEDGE_MIN_LEXICAL_SCORE = 0.12
    KNOWLEDGE_MIN_SEMANTIC_SCORE = 0.45
    KNOWLEDGE_MIN_TERM_COVERAGE = 0.5            # IDF-weighted share of question terms a lexical hit must contain
    KNOWLEDGE_CHUNK_TARGET_CHARS = 700
    KNOWLEDGE_CHUNK_MAX_CHARS = 1100
    KNOWLEDGE_MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
    KNOWLEDGE_MAX_QUESTION_CHARS = 1000
    # Answer generation: none (extractive, retrieval-only) | mock | ollama | hosted
    # Phase 19: name English sources for Hindi/Telugu/romanised questions, using the UNREVIEWED term list (W05).
    # Never an answer or a translation; ignored in production whatever its value.
    KNOWLEDGE_REGIONAL_SOURCES = False

    # Phase 19 (AI-03): fusion settings chosen on development sets only (docs/architecture/PHASE19_AI_RELIABILITY.md)
    KNOWLEDGE_SEMANTIC_WEIGHT = 2.0     # weight of the dense ranking in reciprocal rank fusion (keyword ranking = 1)
    KNOWLEDGE_TITLE_WEIGHT = 0.5        # ordering bonus for a document title that matches the question's words

    KNOWLEDGE_LLM_PROVIDER = "none"
    KNOWLEDGE_LLM_MODEL = "llama3.2:3b"
    KNOWLEDGE_OLLAMA_URL = "http://localhost:11434"
    KNOWLEDGE_HOSTED_API_BASE: str | None = None    # OpenAI-compatible endpoint (key via env only)
    KNOWLEDGE_LLM_TIMEOUT_SECONDS = 30
    KNOWLEDGE_LLM_MAX_NEW_TOKENS = 220              # PR 8B: local provider output cap

    # VITA (Phase 10). Stored conversations are deleted this many days after their last message. Engineering /
    # privacy default, not a legal decision [LEGAL]. Generation is extractive unless a model is listed as approved
    # in governance/vita_generation.json (none is).
    VITA_CONVERSATION_RETENTION_DAYS = 90
    VITA_MAX_MESSAGE_CHARS = 1000
    # VITA tools + LLM orchestration (Phase 11). OFF by default: VITA answers with deterministic tools and
    # extractive evidence. "research" runs a model-driven tool loop for evaluation on SYNTHETIC data only, outside
    # production, and still shows the verified, labelled draft next to the deterministic answer. "testing" is the
    # test configuration's scripted provider. Production refuses both unless the model is approved in
    # governance/vita_generation.json (none is).
    VITA_LLM_MODE = "off"                    # off | research | testing
    VITA_LLM_PROVIDER = "none"               # none | openai | gemini | anthropic | ollama | openai_compatible
    VITA_LLM_MODEL: str | None = None
    VITA_LLM_API_BASE: str | None = None
    VITA_LLM_TIMEOUT_SECONDS = 30
    VITA_LLM_MAX_TOOL_CALLS = 4
    VITA_LLM_MAX_ROUNDS = 3
    VITA_LLM_TURN_BUDGET_SECONDS = 60
    VITA_RESEARCH_SYNTHETIC_DATA_ONLY = False  # operator attestation required for research mode [LEGAL]

    # Pilot controls (preventvital/pilot/service.py): off | synthetic. There is no value for real participants.
    PILOT_MODE = "off"
    PILOT_CAPABILITIES: tuple[str, ...] = ()    # what a pilot may use; it never opens a release gate
    PILOT_CONTACT = ""              # whom a participant can contact, as the operator words it; shown to participants only
    SERVICE_SUSPENDED = False       # the emergency stop at the server itself; only emergency help and own records stay

    # Mail transport for account messages: none | console | memory | smtp (production: smtp)
    MAIL_TRANSPORT = "none"
    ACCOUNT_TASKS_INLINE = False    # True (tests): account mail inside the request, so its answer time shows an account
    PUBLIC_BASE_URL = "http://127.0.0.1:5000"


class DevelopmentConfig(BaseConfig):
    ENV_NAME = "development"
    AUTO_MIGRATE = True
    MAIL_TRANSPORT = "console"
    KNOWLEDGE_ALLOW_UNREVIEWED = True   # development-only collection, labelled UNREVIEWED in every answer
    KNOWLEDGE_REGIONAL_SOURCES = True   # development only, like the unreviewed collection (Phase 19)


class TestingConfig(BaseConfig):
    ENV_NAME = "testing"
    TESTING = True
    AUTO_MIGRATE = True
    MAIL_TRANSPORT = "memory"
    ACCOUNT_TASKS_INLINE = True
    # Cheap hashing so the suite stays fast. Never use these values in production.
    ARGON2_TIME_COST = 1
    ARGON2_MEMORY_COST = 1024
    ARGON2_PARALLELISM = 1
    EMERGENCY_MODEL = "with-retrieval"   # on when a real retrieval model is configured; see emergency_semantic.attach
    # Deterministic, offline embeddings for the test suite (not semantic; see knowledge/embeddings.py).
    KNOWLEDGE_EMBEDDING_BACKEND = "hashing"
    KNOWLEDGE_ALLOW_UNREVIEWED = False   # tests opt in explicitly
    LAB_PHOTO_UPLOADS = True             # the extraction tests exercise the photo path; production refuses it


class ProductionConfig(BaseConfig):
    ENV_NAME = "production"
    EMERGENCY_MODEL = "onnx"
    DB_STATEMENT_TIMEOUT_MS = 30_000
    LAB_WORKER_MEMORY_MB = 4096
    LAB_PROCESS_INLINE = False      # Phase 21B: uploads are queued; run `deploy/entrypoint.sh worker` (W22)
    AUTO_MIGRATE = False            # run `flask --app app preventvital migrate` explicitly
    ALLOW_SQLITE = False
    FORCE_HTTPS = True
    HSTS_SECONDS = 31536000
    TRUSTED_PROXY_COUNT = 1         # Render / most PaaS terminate TLS at one proxy
    MAIL_TRANSPORT = "smtp"         # registration and password recovery depend on it
    ILLUSTRATION_POLICY = "off"
    UI_TRANSLATION_POLICY = "off"
    ACCESS_LOG = True


CONFIGS = {c.ENV_NAME: c for c in (DevelopmentConfig, TestingConfig, ProductionConfig)}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc


def normalize_database_url(url: str) -> str:
    """Use the psycopg 3 driver for PostgreSQL URLs (postgres:// is a legacy alias)."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


# Each of these may be given as <NAME>_FILE: a file that the platform mounts, in place of a readable variable.
SECRETS = ("MEDIBOT_SECRET_KEY", "MEDIBOT_DATA_KEYS", "MEDIBOT_DATABASE_URL",
           "MEDIBOT_METRICS_TOKEN", "PREVENTVITAL_SECRET_KEY", "PREVENTVITAL_AUDIT_KEY", "PREVENTVITAL_DATA_KEYS", "PREVENTVITAL_DATABASE_URL",
           "PREVENTVITAL_SMTP_PASSWORD", "PREVENTVITAL_METRICS_TOKEN", "PREVENTVITAL_ALERT_WEBHOOK_TOKEN")


def read_secret_files() -> None:
    for name in SECRETS:
        path = os.environ.get(name + "_FILE")
        if path:
            os.environ[name] = private_text(path, name + "_FILE")


def signing_key(application: str = BOTH) -> tuple[str, str]:
    """(name, value) of the key that signs the session cookie. MEDIBOT_SECRET_KEY was the name for both applications before
    SEP-3; it stays valid for PreventVital, whose stored fingerprints depend on the value, until its own name is set."""
    own = os.environ.get("PREVENTVITAL_SECRET_KEY", "")
    if application != MEDIBOT and own:
        return "PREVENTVITAL_SECRET_KEY", own
    earlier = os.environ.get("MEDIBOT_SECRET_KEY", "")
    if application == PREVENTVITAL and earlier:
        log.warning("MEDIBOT_SECRET_KEY is the earlier name: give PreventVital the same value as PREVENTVITAL_SECRET_KEY, "
                    "and MediBot a new one")
    return "MEDIBOT_SECRET_KEY", earlier


def listed_keys(name: str) -> list[str]:
    return [k.strip() for k in os.environ.get(name, "").split(",") if k.strip()]


def data_keys(cfg: dict) -> list[str]:
    """The keys for health data, the one that encrypts first: from the key file, else from the environment."""
    path, listed = os.environ.get("PREVENTVITAL_KEY_FILE"), os.environ.get("PREVENTVITAL_DATA_KEYS", "")
    if not path:
        return listed_keys("PREVENTVITAL_DATA_KEYS")
    if listed:
        raise ConfigError("Set PREVENTVITAL_KEY_FILE or PREVENTVITAL_DATA_KEYS, not both")
    cfg["KEY_FILE"] = path
    try:
        wrapper = open_wrapper(os.environ.get("PREVENTVITAL_KEY_WRAPPER", ""),
                               os.environ.get("PREVENTVITAL_KEY_WRAPPER_TOKEN_FILE"))
        return KeyFile(path).material(wrapper)
    except KeyStoreError as exc:
        raise ConfigError(f"The data keys cannot be opened: {exc}. See docs/operations/KEY_MANAGEMENT.md") from exc


def resolve_environment(env_name: str | None = None) -> str:
    env_name = (env_name or os.environ.get(ENV_VAR) or "").strip().lower()
    if not env_name:
        raise ConfigError(f"{ENV_VAR} is not set. Set it to production on a server. For work on this computer use "
                          "development (or start with: python app.py)")
    if env_name not in CONFIGS:
        raise ConfigError(f"{ENV_VAR} must be one of {sorted(CONFIGS)}")
    return env_name


def default_file(application: str, folder: Path | None = None) -> Path:
    """Development without a database address: one SQLite file for each application (SEP-4). The joint start keeps the file it
    always had. Nothing is moved: what was saved there stays there and is named once."""
    folder = folder or BASE_DIR / "database"
    common, own = folder / "medibot.db", folder / {PREVENTVITAL: "preventvital.db", MEDIBOT: "medibot_alone.db"}.get(application, "medibot.db")
    if own != common and common.exists() and not own.exists():
        log.warning("A new, empty database/%s is used. What was saved with the joint start stays in database/%s; nothing was moved. "
                    "To go on with it, set %s_DATABASE_URL to that file.", own.name, common.name, application.upper())
    return own


def load_config(env_name: str | None = None, db_path: str | None = None,
                overrides: dict | None = None, *, application: str = BOTH) -> dict:
    """Build the settings of PreventVital, or of both applications in one server. MediBot alone: medibot_settings.py.

    `db_path` is the legacy MediBot SQLite path passed to create_app(); when no
    DATABASE_URL is configured the foundation tables live in that same file, so
    existing tests and local installs keep a single database.
    """
    cls = CONFIGS[resolve_environment(env_name)]
    cfg = {k: getattr(cls, k) for k in dir(cls) if k.isupper()}
    cfg["RATE_LIMITS"] = dict(cfg["RATE_LIMITS"])
    cfg["APPLICATION"] = application

    url = os.environ.get("PREVENTVITAL_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        url = f"sqlite:///{Path(db_path) if db_path else default_file(application)}"
    cfg["DATABASE_URL"] = normalize_database_url(url)
    read_secret_files()
    cfg["DATA_KEYS"] = data_keys(cfg)
    # The way back: chats that MediBot encrypted on its own stay readable when both run in one server again.
    cfg["READ_KEYS"] = [k for k in listed_keys("MEDIBOT_DATA_KEYS") if k not in cfg["DATA_KEYS"]] if application == BOTH else []
    cfg["DEMO"] = os.environ.get("PREVENTVITAL_DEMO") == "1"      # tools/demo.py: every page says that the data is invented
    cfg["METRICS_TOKEN"] = os.environ.get("PREVENTVITAL_METRICS_TOKEN") or None
    cfg["AUDIT_KEY"] = os.environ.get("PREVENTVITAL_AUDIT_KEY") or None
    cfg["DB_STATEMENT_TIMEOUT_MS"] = _env_int("PREVENTVITAL_DB_STATEMENT_TIMEOUT_MS", cfg["DB_STATEMENT_TIMEOUT_MS"])
    cfg["MAIL_TRANSPORT"] = os.environ.get("PREVENTVITAL_MAIL_TRANSPORT", cfg["MAIL_TRANSPORT"])
    cfg["PUBLIC_BASE_URL"] = os.environ.get("PREVENTVITAL_PUBLIC_BASE_URL", cfg["PUBLIC_BASE_URL"]).rstrip("/")
    cfg["TRUSTED_PROXY_COUNT"] = _env_int("PREVENTVITAL_TRUSTED_PROXY_COUNT", cfg["TRUSTED_PROXY_COUNT"])
    cfg["DELETION_GRACE_SECONDS"] = _env_int("PREVENTVITAL_DELETION_GRACE_SECONDS", cfg["DELETION_GRACE_SECONDS"])
    if os.environ.get("PREVENTVITAL_ALLOW_SQLITE") == "1":
        cfg["ALLOW_SQLITE"] = True
    lab_dir = os.environ.get("PREVENTVITAL_LAB_STORAGE_DIR")
    if lab_dir:
        cfg["LAB_STORAGE_DIR"] = lab_dir
    elif cfg["ENV_NAME"] != "production":
        # Development/testing: next to the database file (git-ignored). Production must opt in explicitly.
        base = Path(db_path).parent if db_path else BASE_DIR / "database"
        cfg["LAB_STORAGE_DIR"] = str(base / "lab_files")
    for key in ("LAB_FILE_STORE", "SAFEKEEPING_DIR"):
        if os.environ.get("PREVENTVITAL_" + key):
            cfg[key] = os.environ["PREVENTVITAL_" + key].strip()
    if cfg["LAB_FILE_STORE"] not in ("disk", "database"):
        raise ConfigError("PREVENTVITAL_LAB_FILE_STORE must be disk or database")
    cfg["LAB_STORAGE_MIN_FREE_BYTES"] = _env_int("PREVENTVITAL_LAB_STORAGE_MIN_FREE_BYTES",
                                                 cfg["LAB_STORAGE_MIN_FREE_BYTES"])
    if os.environ.get("PREVENTVITAL_UI_TRANSLATION_POLICY"):
        cfg["UI_TRANSLATION_POLICY"] = os.environ["PREVENTVITAL_UI_TRANSLATION_POLICY"].strip()
    if cfg["UI_TRANSLATION_POLICY"] not in ("off", "draft_labelled"):
        raise ConfigError("PREVENTVITAL_UI_TRANSLATION_POLICY must be off or draft_labelled")
    if os.environ.get("PREVENTVITAL_ILLUSTRATION_POLICY"):
        cfg["ILLUSTRATION_POLICY"] = os.environ["PREVENTVITAL_ILLUSTRATION_POLICY"].strip()
    if cfg["ILLUSTRATION_POLICY"] not in ("off", "research_labelled"):
        raise ConfigError("PREVENTVITAL_ILLUSTRATION_POLICY must be off or research_labelled")
    for key in ("LAB_EXTRACTOR", "LAB_OCR_ENGINE", "LAB_OCR_CROSSCHECK", "LAB_PREPROCESS_SCAN",
                "LAB_PREPROCESS_PHOTO"):
        if os.environ.get("PREVENTVITAL_" + key):
            cfg[key] = os.environ["PREVENTVITAL_" + key].strip() or None
    if os.environ.get("PREVENTVITAL_LAB_OCR_CROSSCHECK") == "none":
        cfg["LAB_OCR_CROSSCHECK"] = None
    if os.environ.get("PREVENTVITAL_LAB_PROCESS_INLINE") in ("0", "1"):
        cfg["LAB_PROCESS_INLINE"] = os.environ["PREVENTVITAL_LAB_PROCESS_INLINE"] == "1"
    for key in ("LAB_QUEUE_MAX_PER_USER", "LAB_QUEUE_MAX_TOTAL", "LAB_MAX_ATTEMPTS", "LAB_WORKER_MEMORY_MB"):
        cfg[key] = _env_int("PREVENTVITAL_" + key, cfg[key])
    if os.environ.get("PREVENTVITAL_LAB_WORK_DIR"):
        cfg["LAB_WORK_DIR"] = os.environ["PREVENTVITAL_LAB_WORK_DIR"]
    if os.environ.get("PREVENTVITAL_LAB_PADDLE_MODEL_DIR"):
        cfg["LAB_PADDLE_MODEL_DIR"] = os.environ["PREVENTVITAL_LAB_PADDLE_MODEL_DIR"]
    cfg["LAB_PADDLE_DET_MAX_SIDE"] = _env_int("PREVENTVITAL_LAB_PADDLE_DET_MAX_SIDE", cfg["LAB_PADDLE_DET_MAX_SIDE"])
    if os.environ.get("PREVENTVITAL_LAB_PHOTO_UPLOADS") in ("0", "1"):
        cfg["LAB_PHOTO_UPLOADS"] = os.environ["PREVENTVITAL_LAB_PHOTO_UPLOADS"] == "1"
    cfg["PILOT_MODE"] = (os.environ.get("PREVENTVITAL_PILOT_MODE") or cfg["PILOT_MODE"]).strip()
    listed = os.environ.get("PREVENTVITAL_PILOT_CAPABILITIES", "")
    cfg["PILOT_CAPABILITIES"] = tuple(c.strip() for c in listed.split(",") if c.strip()) or cfg["PILOT_CAPABILITIES"]
    cfg["PILOT_CONTACT"] = os.environ.get("PREVENTVITAL_PILOT_CONTACT", cfg["PILOT_CONTACT"]).strip()
    # Anything that is not a clear "no" stops the service: a typing error must not leave it running.
    cfg["SERVICE_SUSPENDED"] = os.environ.get("PREVENTVITAL_SERVICE_SUSPENDED", "0").strip().lower() not in ("", "0", "false", "no")
    _knowledge_config(cfg, db_path)
    if overrides:
        overrides = dict(overrides)
        if "RATE_LIMITS" in overrides:  # merge, so tests can override one limit
            cfg["RATE_LIMITS"].update(overrides.pop("RATE_LIMITS"))
        cfg.update(overrides)
    production_limits(cfg)
    if not 1 <= int(cfg["CLINICAL_APPROVAL_MAX_AGE_DAYS"]) <= 365:
        raise ConfigError("PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS must be between 1 and 365")
    _validate_pilot(cfg)
    _validate_lab_extraction(cfg)
    validate_config(cfg)
    return cfg


def production_limits(cfg: dict) -> None:
    """What no setting can switch on in production, for either application."""
    if cfg["ENV_NAME"] == "production":
        cfg["KNOWLEDGE_ALLOW_UNREVIEWED"] = False   # unreviewed content never reaches production answers
        cfg["KNOWLEDGE_REGIONAL_SOURCES"] = False   # reads the unreviewed term list (W05)
        cfg["UI_TRANSLATION_POLICY"] = "off"        # unreviewed interface translations (W05)
        cfg["ILLUSTRATION_POLICY"] = "off"          # no illustration has a clinical review; no setting may show one (RB-3)
        cfg["LAB_PHOTO_UPLOADS"] = False            # photo extraction is a documented release limitation


def _validate_pilot(cfg: dict) -> None:
    """A pilot with real people needs approvals that do not exist; no setting can stand in for them."""
    if cfg["PILOT_MODE"] not in ("off", "synthetic"):
        raise ConfigError("PREVENTVITAL_PILOT_MODE must be off or synthetic. A pilot with real participants is not available in "
                          "this release (docs/clinical/phase15/ELIGIBILITY_MATRIX.md)")
    if cfg["ENV_NAME"] == "production" and cfg["PILOT_MODE"] != "off":
        raise ConfigError("PREVENTVITAL_PILOT_MODE must be off in production")
    if len(cfg["PILOT_CONTACT"]) > 200 or not cfg["PILOT_CONTACT"].isprintable():
        raise ConfigError("PREVENTVITAL_PILOT_CONTACT must be one line of at most 200 characters")
    from .assurance.registry import get
    caps = get().capabilities
    for c in cfg["PILOT_CAPABILITIES"]:
        if c not in caps or caps[c]["enforcement"] != "runtime_release_gate":
            raise ConfigError(f"PREVENTVITAL_PILOT_CAPABILITIES: {c} is unknown, prohibited or not part of a pilot")


LAB_ENGINES = ("tesseract", "tesseract_psm4", "rapidocr", "paddleocr")


def _validate_lab_extraction(cfg: dict) -> None:
    """Every environment: an unknown extractor, engine or profile is a configuration error, never a silent fallback."""
    from .labs.docintel.preprocess import PROFILES
    if cfg.get("LAB_EXTRACTOR", "docintel") not in ("docintel", "legacy"):
        raise ConfigError("PREVENTVITAL_LAB_EXTRACTOR must be docintel or legacy")
    if cfg.get("LAB_OCR_ENGINE", "tesseract") not in LAB_ENGINES:
        raise ConfigError("PREVENTVITAL_LAB_OCR_ENGINE must be one of " + ", ".join(LAB_ENGINES))
    if cfg.get("LAB_OCR_CROSSCHECK") not in (None, *LAB_ENGINES):
        raise ConfigError("PREVENTVITAL_LAB_OCR_CROSSCHECK must be none or one of " + ", ".join(LAB_ENGINES))
    if "paddleocr" in (cfg.get("LAB_OCR_ENGINE"), cfg.get("LAB_OCR_CROSSCHECK")) and not cfg.get("LAB_PADDLE_MODEL_DIR"):
        # without an explicit local model directory PaddleOCR would try to download models at run time
        raise ConfigError("PREVENTVITAL_LAB_PADDLE_MODEL_DIR is required when PaddleOCR is selected")
    if not 320 <= int(cfg.get("LAB_PADDLE_DET_MAX_SIDE", 1100)) <= 4000:
        raise ConfigError("PREVENTVITAL_LAB_PADDLE_DET_MAX_SIDE must be between 320 and 4000")
    for key in ("LAB_PREPROCESS_SCAN", "LAB_PREPROCESS_PHOTO"):
        if cfg.get(key, "none") not in PROFILES:
            raise ConfigError(f"PREVENTVITAL_{key} must be one of " + ", ".join(PROFILES))
    for key, lo, hi in (("LAB_QUEUE_MAX_PER_USER", 1, 50), ("LAB_QUEUE_MAX_TOTAL", 1, 100_000),
                        ("LAB_MAX_ATTEMPTS", 1, 10), ("LAB_WORKER_MEMORY_MB", 0, 1_000_000)):
        if not lo <= int(cfg.get(key, lo)) <= hi:
            raise ConfigError(f"PREVENTVITAL_{key} must be between {lo} and {hi}")


def _knowledge_config(cfg: dict, db_path: str | None) -> None:
    env = os.environ.get
    if env("PREVENTVITAL_EMERGENCY_MODEL_DIR"):
        cfg["EMERGENCY_MODEL_DIR"] = env("PREVENTVITAL_EMERGENCY_MODEL_DIR")
    kdir = env("PREVENTVITAL_KNOWLEDGE_DIR")
    if kdir:
        cfg["KNOWLEDGE_DIR"] = kdir
    elif cfg["ENV_NAME"] != "production":
        base = Path(db_path).parent if db_path else BASE_DIR / "database"
        cfg["KNOWLEDGE_DIR"] = str(base / "knowledge_index")
    for key, var in (("KNOWLEDGE_VECTOR_STORE", "PREVENTVITAL_KNOWLEDGE_VECTOR_STORE"),
                     ("KNOWLEDGE_EMBEDDING_BACKEND", "PREVENTVITAL_EMBEDDING_BACKEND"),
                     ("KNOWLEDGE_EMBEDDING_MODEL", "PREVENTVITAL_EMBEDDING_MODEL"),
                     ("KNOWLEDGE_EMBEDDING_DEVICE", "PREVENTVITAL_EMBEDDING_DEVICE"),
                     ("KNOWLEDGE_LLM_PROVIDER", "PREVENTVITAL_LLM_PROVIDER"),
                     ("KNOWLEDGE_LLM_MODEL", "PREVENTVITAL_LLM_MODEL"),
                     ("KNOWLEDGE_OLLAMA_URL", "MEDIBOT_OLLAMA_URL"),      # the earlier name
                     ("KNOWLEDGE_OLLAMA_URL", "PREVENTVITAL_OLLAMA_URL"),
                     ("KNOWLEDGE_HOSTED_API_BASE", "PREVENTVITAL_LLM_API_BASE")):
        if env(var):
            cfg[key] = env(var)
    for key, var in (("VITA_LLM_MODE", "PREVENTVITAL_VITA_LLM_MODE"),
                     ("VITA_LLM_PROVIDER", "PREVENTVITAL_VITA_LLM_PROVIDER"),
                     ("VITA_LLM_MODEL", "PREVENTVITAL_VITA_LLM_MODEL"),
                     ("VITA_LLM_API_BASE", "PREVENTVITAL_VITA_LLM_API_BASE")):
        if env(var):
            cfg[key] = env(var)
    if env("PREVENTVITAL_VITA_RESEARCH_SYNTHETIC_DATA_ONLY") in ("0", "1"):
        cfg["VITA_RESEARCH_SYNTHETIC_DATA_ONLY"] = env("PREVENTVITAL_VITA_RESEARCH_SYNTHETIC_DATA_ONLY") == "1"
    if cfg.get("VITA_LLM_MODE", "off") not in ("off", "research", "testing"):
        raise ConfigError("PREVENTVITAL_VITA_LLM_MODE must be off, research or testing")
    cfg["KNOWLEDGE_TOP_K"] = _env_int("PREVENTVITAL_KNOWLEDGE_TOP_K", cfg["KNOWLEDGE_TOP_K"])
    cfg["KNOWLEDGE_LLM_MAX_NEW_TOKENS"] = _env_int(
        "PREVENTVITAL_KNOWLEDGE_LLM_MAX_NEW_TOKENS", cfg["KNOWLEDGE_LLM_MAX_NEW_TOKENS"])
    mode = env("PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE")
    if mode:
        if mode not in ("hybrid", "lexical", "semantic", "topic"):
            raise ConfigError("PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE must be hybrid, lexical, semantic or topic")
        cfg["KNOWLEDGE_DEFAULT_MODE"] = mode
    cfg["CLINICAL_APPROVAL_MAX_AGE_DAYS"] = _env_int("PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS",
                                                     cfg["CLINICAL_APPROVAL_MAX_AGE_DAYS"])
    if env("PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED") in ("0", "1"):
        cfg["KNOWLEDGE_ALLOW_UNREVIEWED"] = env("PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED") == "1"


def guessable(secret: str) -> bool:
    return len(secret) < 32 or len(set(secret)) < 8


def _account_security_problems(cfg: dict) -> list[str]:
    """Settings that sign-in, recovery and encryption depend on. Messages name a setting and never show its value."""
    from .accounts.mailer import smtp_problems
    env, problems = os.environ.get, []
    name, session_key = signing_key(cfg.get("APPLICATION", BOTH))
    problems += key_problems(name, [session_key] if session_key else [], "session signing key")
    problems += key_problems("PREVENTVITAL_DATA_KEYS", cfg["DATA_KEYS"], "encryption key for health data")
    keys = [(name, session_key), ("MEDIBOT_SECRET_KEY", env("MEDIBOT_SECRET_KEY", "")), ("PREVENTVITAL_BACKUP_KEY", secret("PREVENTVITAL_BACKUP_KEY") or ""),
            ("PREVENTVITAL_LEDGER_KEY", secret("PREVENTVITAL_LEDGER_KEY") or ""),
            ("PREVENTVITAL_AUDIT_KEY", cfg.get("AUDIT_KEY") or ""), *(("PREVENTVITAL_DATA_KEYS", k) for k in cfg["DATA_KEYS"])]
    problems += equal_keys(keys)
    if cfg.get("DEMO"):
        problems.append("PREVENTVITAL_DEMO is for the local research demonstration only")
    if cfg["MAIL_TRANSPORT"] != "smtp":
        problems.append("PREVENTVITAL_MAIL_TRANSPORT must be smtp: without mail nobody can register or recover an account")
    else:
        problems += smtp_problems()
    url = urlsplit(cfg["PUBLIC_BASE_URL"])
    if url.scheme != "https" or not url.hostname or url.path or url.query or url.username:
        problems.append("PREVENTVITAL_PUBLIC_BASE_URL must be the public https:// address without a path; links in account "
                        "mail start with it")
    return problems


def key_problems(name: str, keys: list[str], purpose: str) -> list[str]:
    if not keys:
        return [f"{name} must be set ({purpose})"]
    return [f"{name}: every key must be a random value of at least 32 characters"] if any(guessable(k) for k in keys) else []


def equal_keys(keys: list[tuple[str, str]]) -> list[str]:
    """One secret must not do the work of two. `keys`: (name of the setting, value)."""
    seen: dict[str, str] = {}
    return [f"{name} and {seen[value]} must be different keys" for name, value in keys
            if value and seen.setdefault(value, name) != name]


def server_problems(cfg: dict) -> list[str]:
    """What stops a production server of either application."""
    problems = []
    if cfg["DATABASE_URL"].startswith("sqlite") and not cfg["ALLOW_SQLITE"]:
        problems.append("DATABASE_URL must point to PostgreSQL in production "
                        "(set PREVENTVITAL_ALLOW_SQLITE=1 only for a single-machine trial)")
    if cfg.get("EMERGENCY_MODEL", "onnx") != "onnx":
        problems.append("EMERGENCY_MODEL must be onnx in production: the emergency layers may not be switched off")
    if os.environ.get("MEDIBOT_USE_OLLAMA", "0") == "1":
        # Phase 13: the original chatbot's optional rephrasing model is not reviewed either.
        problems.append("MEDIBOT_USE_OLLAMA must be off in production: the rephrasing model is not approved")
    if not 0 <= cfg["TRUSTED_PROXY_COUNT"] <= 5:
        problems.append("PREVENTVITAL_TRUSTED_PROXY_COUNT must be the number of proxies in front of this server (0 to 5)")
    if "1" in [os.environ.get(k) for k in ("MEDIBOT_DEBUG", "PREVENTVITAL_DEBUG", "FLASK_DEBUG")]:
        problems.append("MEDIBOT_DEBUG, PREVENTVITAL_DEBUG and FLASK_DEBUG must be off: the debugger runs code sent by visitors")
    if cfg.get("SAFEKEEPING_DIR") and not Path(cfg["SAFEKEEPING_DIR"]).is_absolute():
        problems.append("PREVENTVITAL_SAFEKEEPING_DIR must be an absolute path outside the database server")
    if cfg.get("METRICS_TOKEN") and guessable(cfg["METRICS_TOKEN"]):
        problems.append("PREVENTVITAL_METRICS_TOKEN must be a random value of at least 32 characters")
    return problems


def validate_config(cfg: dict) -> None:
    if cfg["ENV_NAME"] != "production":
        from . import local_only
        if unsafe := local_only.serving_problems(cfg["ENV_NAME"], local_only.addresses_asked_for(), local_only.debug_asked_for(),
                                                 bool(cfg.get("DEMO"))):
            raise ConfigError("Unsafe development configuration: " + "; ".join(unsafe))
        return
    problems = _account_security_problems(cfg) + server_problems(cfg)
    if cfg.get("KNOWLEDGE_LLM_PROVIDER") == "local":
        # PR 8B: measured on the frozen sets, small local models produced mostly unsupported drafts and at least one
        # wrong claim that passed lexical verification. Evaluation/development only until a model is reviewed.
        problems.append("PREVENTVITAL_LLM_PROVIDER=local is for evaluation only and is refused in production")
    elif cfg.get("KNOWLEDGE_LLM_PROVIDER", "none") != "none":
        # Phase 13 release review: no generative model is approved for knowledge answers either (hosted, ollama and
        # mock were still accepted). Production answers stay extractive until a model passes review.
        problems.append("PREVENTVITAL_LLM_PROVIDER must be none in production: no model is approved")
    if cfg.get("VITA_LLM_MODE", "off") != "off":
        # Phase 11: model-driven VITA answers are a research configuration (synthetic data, no approval).
        problems.append("PREVENTVITAL_VITA_LLM_MODE must be off in production: no model is approved for VITA")
    if cfg.get("KNOWLEDGE_VECTOR_STORE", "database") != "database":
        # Phase 10 refused the Chroma server because of unfixed advisories; audit package 6 removed ChromaDB.
        problems.append("PREVENTVITAL_KNOWLEDGE_VECTOR_STORE must be database: ChromaDB (chroma-persistent, "
                        "chroma-http) is no longer part of PreventVital")
    if cfg.get("LAB_STORAGE_DIR") and not Path(cfg["LAB_STORAGE_DIR"]).is_absolute():
        # Phase 13: report files must live on a mounted persistent volume, never a path relative to the code.
        problems.append("PREVENTVITAL_LAB_STORAGE_DIR must be an absolute path on a persistent volume")
    if cfg.get("LAB_FILE_STORE") == "database" and not str(cfg.get("DATABASE_URL", "")).startswith("postgresql"):
        problems.append("PREVENTVITAL_LAB_FILE_STORE=database needs PostgreSQL")
    if cfg.get("LAB_FILE_STORE") == "database" and not cfg.get("SAFEKEEPING_DIR"):
        problems.append("PREVENTVITAL_SAFEKEEPING_DIR must be set when reports are kept in the database: deletions are "
                        "recorded there, so that a restored backup does not bring them back")
    if problems:
        raise ConfigError("Unsafe production configuration: " + "; ".join(problems))
