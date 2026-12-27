# Two applications: PreventVital and MediBot

This repository holds **two separate applications**. Today one program still starts both; they are being separated step by step ([study](docs/architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md)).

| | PreventVital | MediBot |
|---|---|---|
| What it is | Platform for preventive health and a person's own records | Medical chatbot for general health information |
| Assistant | **VITA AI**, its only assistant | Itself |
| Account | Needed for one's own records | None |
| Open it | <http://127.0.0.1:5000/overview> | <http://127.0.0.1:5000/> |
| Documents | [Handover](docs/HANDOVER.md), [demonstration](docs/DEMONSTRATION.md), [plan for 2.0](docs/product/PREVENTVITAL_2_MASTER_PLAN.md) | [docs/medibot](docs/medibot/README.md) |

Both run **entirely on your own machine**. By default no OpenAI, Gemini, Claude or other cloud AI is used and no API key is needed. Once installed, they work without an internet connection. (PreventVital has an *optional* hosted LLM provider for the knowledge Q&A. It is off by default, and is used only for signed-in users who give `third_party_ai_processing` consent.)

> Both give general health information and educational assistance. They are not a substitute for professional medical advice, diagnosis, or treatment.

> **Project status (2026-12-27): research prototypes with synthetic data. Not for patients.** The work is a stack of open, unreviewed pull requests; nothing has been merged or deployed. **No clinician has reviewed any medical source, rule, score or program**, so production answers no general medical question and shows no score. Up-to-date counts: `docs/ROADMAP_STATUS.md`. What is known to be missing: `docs/quality/KNOWN_LIMITATIONS.md`.

---

## Features of PreventVital

| Area | What it does |
|---|---|
| **Privacy: accounts (new, opt-in)** | If you create an account, health information is stored **only after you give explicit consent** for that purpose (nothing is pre-selected). It is **encrypted** in the database. You can withdraw consent at any time (the covered data is then deleted) or delete your whole account. |
| **Accounts and security (new)** | Registration with a confirmed e-mail address, sign-in, password change and recovery, a mandatory second factor for staff, Argon2id password hashing, server-side revocable sessions, CSRF protection, rate limits that survive a restart, roles (patient, clinician, administrator), append-only audit log, security headers, HTTPS enforcement in production. See `docs/security/ACCOUNT_SECURITY.md`. |
| **Lab reports (new, sign-in + consent)** | Upload a PDF or PNG report (≤ 20 MB) at **/labs**. **Photos (JPG, HEIC) are not supported since Phase 10**: OCR on simulated photos lost decimal points, so they are refused (see `docs/clinical/LAB_PHOTO_INVESTIGATION.md`). Text is extracted **on the server** (PyMuPDF text and tables; Tesseract OCR for scans); nothing is sent to external AI services. Results are mapped to a 13-test catalogue, units are recognised and converted with documented factors, and structural problems (missing values or units, unreadable numbers, duplicates, conflicts, low confidence, missing sample date) are flagged. **You** compare with the original, correct, and confirm; only confirmed results are kept as history. The lab's own printed flag is shown as printed; the app never decides whether a value is normal. Files and extracted values are encrypted. |
| **Knowledge Q&A with sources (new, anonymous OK)** | At **/knowledge**, ask a general health question. The answer is built only from indexed reference documents, **every sentence links to its source** (document, version, section, page), and you can open the cited excerpt. If the sources don't cover the question, you get an "I won't guess" response. Emergency detection and all safety refusals run first. Only clinician-**approved** sources are used in production. Unreviewed sources (currently all of them) are used only in development, under a DEVELOPMENT ONLY label. Questions are not stored and are never combined with your profile or lab results. |
| **Lab result explanations and trends (new, PR 4)** | On **/labs**, each confirmed result gets an explanation card: your value and original unit, the range printed by the lab, the lab's own flag, and a deterministic comparison ("above the range printed by the laboratory"). This is **arithmetic, not a diagnosis**: a value inside the range does not mean you are healthy. Borderline and critical-value interpretation run only from **clinician-approved, cited, versioned rules**. **None ship with this software**, so the page says plainly that critical-value screening is unavailable. General education about what a test measures comes with citations, in production from approved sources only, and never includes your values. Trends list your confirmed values over time; the change shown is arithmetic only, never "improving" or "worsening". No language model is involved. |
| **Vital Score framework (PR 5)** | At **/vital-score**, a versioned, auditable score framework over your confirmed lab results: domains, parameter contributions, input coverage, history and a plain explanation. **No clinically approved scoring methodology ships**, so the page normally says **"Vital Score unavailable"** and shows no number. A score appears only with a configuration a clinician has approved. A synthetic formula exists for development and demonstrations only, is labelled "DEMONSTRATION ONLY — Synthetic score, not medically validated.", and is refused in production. Missing results are never counted as poor results, and a change in score is never called improvement or deterioration. |
| **Health risk insights (PR 6)** | At **/risks**, a deterministic, explainable rule engine for eight supported categories (prediabetes risk indicators, dyslipidemia, fatty liver patterns, anemia indicators, vitamin D and B12 deficiency, kidney function changes, thyroid imbalance). Supported categories are names, not diagnoses. **No clinical risk rules ship**, so the page normally says **"Risk insights unavailable"**. A rule runs only after a clinician approves a cited, versioned configuration. Each flag shows the results used, dates, conditions met, missing information, sources, limitations and the rule's own follow-up text. A rule that does not match is never shown as "healthy", and missing data is never treated as normal. Critical lab results are shown before any risk insight. Synthetic rules are labelled "DEMONSTRATION ONLY — Synthetic risk rules, not medically validated." and are refused in production. |
| **Preventive programs (new, PR 7)** | At **/programs**, a governed catalogue of preventive education programs (diabetes prevention, heart health, nutrition, weight management, vitamin deficiency education; more via configuration). **No clinical programs ship**, so the page normally says **"Preventive programs are not available"**. Once a clinician approves a cited, versioned program, signed-in users with lab consents see a deterministic eligibility state (eligible, not eligible, insufficient information, not applicable, or general education with no claim), the verified results and rule behind it, missing information, sources and limitations. An approved prioritization policy may mark one primary program; otherwise the list is unranked. Users join only by their own choice (never automatically), and can pause, resume, leave, track activities and goal check-ins, and delete their participation. Progress counts completed activities only, never a health improvement. Critical lab results are shown first. Synthetic programs are labelled "DEMONSTRATION ONLY — Synthetic program criteria, not medically validated." and are refused in production. |
| **VITA AI (Phase 10, sign-in)** | At **/vita**, a new React interface. VITA answers general questions with citations: in production only from sources a clinician has approved (none so far, so it says that it cannot answer), in development also from unreviewed ones, labelled. With your consent and the "Use my records" switch on, it shows and explains **your own records**: lab values exactly as confirmed, dated blood pressure history with simple arithmetic changes, missing profile items, and why an assessment is unavailable. It **never** says whether a value is normal, high or low, never diagnoses or advises on medication, and handles emergencies first (112; Tele-MANAS 14416). No generative model is approved, so answers are extractive. Conversations are saved only with the "Save my VITA conversations" consent: encrypted, kept for 90 days, deletable, and deleted when you withdraw consent. New **/overview** and **/settings** pages; all other pages are unchanged. |

## Features of MediBot

| Area | What it does |
|---|---|
| **Chat** | Answers questions about common conditions, symptoms, medical terms, first aid, medicines (information only), prevention, nutrition and lifestyle. Understands paraphrases and typos through TF-IDF + cosine similarity (word and character n-grams), synonyms, lemmatisation and an ML intent classifier. |
| **Symptom checker** | Extracts symptoms from free text (with synonyms, negation like "no fever" and typo tolerance) or from a pick-list. It shows knowledge-base conditions that commonly include those symptoms, with **no probabilities and no diagnosis**, and always recommends medical evaluation. |
| **Emergency detection** | Rule-based red-flag detection runs **before anything else** on every message: chest pain, severe breathing difficulty, choking, stroke signs, loss of consciousness, anaphylaxis, uncontrolled bleeding, seizures, poisoning and mental-health crisis. It shows a red banner and **112** at once, with no follow-up questions, plus first-aid steps where relevant. |
| **Conversation memory** | Remembers symptoms across a conversation ("I also have a headache"), handles follow-ups ("how is it treated?") and lets you clear symptoms or the whole history. |
| **Privacy: anonymous chat** | No account is needed. Chats and the anonymous health profile are kept for six hours after the last use, encrypted with a key that only this browser holds, so that a chat survives a restart; they are not part of a backup. Chats are kept longer **only** if you switch on *Save chats on this device*. Deleting chats also deletes any saved copies. |
| **User profile** | Optional: age, sex, allergies, conditions and medications. These are used only for general notes, such as an allergy warning on a medicine page or a note that older adults are at higher risk from flu. |
| **Extras** | Medical FAQ, first-aid guide, medication lookup, health tips, conversation export (.txt), dark mode, voice input and read-aloud. |
| **Optional local LLM** | Ollama can rephrase knowledge-base answers. It is off by default and safety-filtered. The app works fully without it. |

### Safety rules of both, enforced in code (and covered by tests)
- Never gives a definitive diagnosis or says a condition is ruled out
- Never prescribes, never chooses or recommends a medicine for you ("which antibiotic should I take" is refused; PR 5), never gives doses, and never advises stopping a prescribed medicine
- Never gives false reassurance ("should I be worried?" gets a redirect to a professional)
- Emergency guidance always takes priority over normal answers

---

## Quick start

Needs **Python 3.12** (the version of the release image; 3.13 also works), Git and about 1 GB of disk. Scanned reports also need Tesseract. Tested on Linux and, for the demonstration, on Windows in CI; macOS was not tested. **To show it with invented data, on Windows too:** [docs/DEMONSTRATION.md](docs/DEMONSTRATION.md). **Overview of the project:** [docs/HANDOVER.md](docs/HANDOVER.md). **For research with invented data only: never enter real health data.**

<!-- clean install: start -->
```bash
git clone -b feature/preventvital-final-corrections https://github.com/09Tanish/MEDI-Assitant.git
```
```bash
cd MEDI-Assitant
```
```bash
python3.12 -m venv .venv
```

Switch the environment on (Windows PowerShell: `.venv\Scripts\Activate.ps1`):

```bash
source .venv/bin/activate
```

Install exactly the tested versions. Every file is checked against its SHA-256 value. `requirements.txt` only names the direct dependencies; do not install from it.

```bash
pip install --require-hashes -r requirements.lock
```

Download the emergency model (90 MB). The command accepts only the two files with the recorded SHA-256 values (`preventvital/knowledge/emergency_model.json`):

```bash
python tools/fetch_emergency_model.py
```

Check that the files are right and that the model really runs:

```bash
python tools/fetch_emergency_model.py --check
```
```bash
python -m preventvital.knowledge.emergency_model
```
<!-- clean install: end -->

Start both together:

```bash
python app.py
```

Open **http://127.0.0.1:5000** (MediBot) or **http://127.0.0.1:5000/overview** (PreventVital). Each also starts alone, and both may run at the same time:

```bash
python run_preventvital.py
```
```bash
python run_medibot.py
```

PreventVital is then at **http://127.0.0.1:5000** and MediBot at **http://127.0.0.1:5001**, with separate cookies, keys and [settings](docs/medibot/README.md#settings-of-medibot-on-its-own). `python setup_offline_data.py` is optional: NLTK WordNet data for better lemmatisation.

**If the emergency model is missing or cannot run**, only known emergency phrases are recognised. In development the terminal and every page then show "Emergency recognition is reduced on this server". In production the container refuses to start, and a server started another way reports "not ready". `tools/check_clean_install.py` runs the steps above in a new environment and checks all of this; CI does it for every change.

`python app.py` and the two other start commands choose development mode by themselves, on this computer only. Every other way to start, including the `flask` commands below, needs `PREVENTVITAL_ENV` (for example `export PREVENTVITAL_ENV=development`); without it the application refuses to start.

In development the database (SQLite, `database/medibot.db`) is migrated automatically at start-up and a local encryption key is created in `database/.data_key` (git-ignored). Existing MediBot databases are upgraded in place; saved chats are kept.

### Database migrations

Migrations use Alembic (`migrations/`). In production they are **not** applied automatically:

```bash
flask --app app preventvital migrate      # apply migrations (stamps old MediBot databases first)
flask --app app preventvital revision     # show the current revision
```

### Operator commands

```bash
flask --app app preventvital create-admin --email admin@example.org   # password is prompted; prints a setup code for the authenticator app
flask --app app preventvital reset-second-factor --email staff@example.org   # lost app: new setup code
flask --app app preventvital generate-key                             # new data encryption key
flask --app app preventvital rotate-encryption                        # re-encrypt with the newest key
flask --app app preventvital process-deletions                        # run due account deletions
flask --app app preventvital process-lab-reports                      # extract queued reports (if not processed inline)
```

### Knowledge index (RAG)

```bash
pip install -r requirements-rag.txt          # optional: local semantic embedding model (PyTorch); see the file for CPU-only torch
flask --app app preventvital knowledge import-medibot          # register the bundled KB entries (pending_review)
flask --app app preventvital knowledge ingest file.pdf --organization "…" --title "…" --license "…" [--source-url …]
flask --app app preventvital knowledge list [--status pending_review]
flask --app app preventvital knowledge review <doc_key> --decision approved --reviewer-email <clinician> --reviewer-name "…" --version N
flask --app app preventvital knowledge reindex [--missing-only]  # rebuild vectors from the registry (never automatic)
flask --app app preventvital knowledge health
flask --app app preventvital knowledge search "query" --mode hybrid
python tools/evaluate_rag.py --markdown      # retrieval and safety evaluation (add --embedding-backend sentence-transformers)
```

Sources must be licensed for this use, and become usable for production answers only after a clinician approves the exact version. See `docs/knowledge/SOURCE_GOVERNANCE.md`. Without `sentence-transformers` installed, retrieval falls back to keyword search. The vector index is a table of the application database; after an update from a version with ChromaDB run `knowledge reindex` once.

`rotate-encryption` also re-encrypts lab report columns and stored lab files.

### NCD and cardiac knowledge corpus (PR 8)

```bash
flask --app app preventvital knowledge verify-sources       # committed corpus vs manifests and checksums (offline)
flask --app app preventvital knowledge import-corpus        # register + claims + incremental import (pending_review)
flask --app app preventvital knowledge corpus-status
flask --app app preventvital knowledge coverage --format markdown
flask --app app preventvital knowledge search "heart attack vs cardiac arrest" --mode topic
flask --app app preventvital knowledge acquire --only <source_id>   # re-fetch a manifest source (allowlisted hosts only)
PYTHONPATH=. python tools/evaluate_ncd.py --sets development        # measured evaluation (held-out set is frozen)
PYTHONPATH=. python tools/build_knowledge_docs.py                   # regenerate register / licensing / coverage docs
```

The repository ships 1,086 acquired documents (MedlinePlus federal text, CDC, NCI, NHLBI, NIDDK, CC BY PubMed Central articles,
and original summaries of WHO fact sheets) from 1,127 investigated sources (`knowledge corpus-status`; Phase 8 started with 316
of 356). All are **pending clinical review**; production
answers use none of them until a clinician approves each version. Cardiac arrest questions get a fixed, source-traced
adult pathway (call 112, CPR, AED) before any retrieval. `/knowledge` adds topic navigation and diagrams;
`/knowledge/admin` is the admin/clinician dashboard. See `docs/architecture/PHASE8_NCD_CARDIAC_KNOWLEDGE.md`,
`docs/research/` and `docs/evaluation/NCD_CARDIAC_RAG_EVALUATION.md`.

### Knowledge expansion and RAG validation (PR 8B)

```bash
PYTHONPATH=. python tools/build_gap_backlog.py --check       # coverage grid, before/after snapshots, prioritised backlog
PYTHONPATH=. python tools/build_review_packages.py --check   # 11 specialty review packages (all pending_review)
PYTHONPATH=. python tools/build_phase8b_eval.py --check      # frozen PR 8B evaluation sets (checksums)
PYTHONPATH=. python tools/evaluate_phase8b.py --workdir /tmp/pv8b --out run.json \
    --sets development,heldout,safety,multilingual,fresh \
    [--llm local:Qwen/Qwen2.5-1.5B-Instruct]                  # optional generated-answer evaluation (CPU, slow)
```

PR 8B adds NHLBI (283 pages) and NIDDK (84) patient education, 47 MedlinePlus lab-test pages, 43 MedlinePlus
topics and Genetics summaries, and 37 CC BY PubMed Central articles, mostly Indian epidemiology and
dispatcher-assisted CPR. That makes 810 acquired documents from 851 investigated sources (888 registry documents,
10,188 chunks), all **pending clinical review**.

It also adds:
* knowledge-layer safety additions: hypoglycaemia and stroke escalation, "not responding", personal-probability,
  medicine-choice and reassurance refusals;
* Hindi/Telugu/romanised emergency-cue recognition (emergency only, never multilingual answers);
* an optional in-process local LLM provider (`PREVENTVITAL_LLM_PROVIDER=local`);
* an admin/clinician Expansion dashboard tab and an admin document-upload form.

ICMR and MoHFW material could not be acquired; see `docs/research/SOURCE_ACCESS_AND_LICENSING.md`. Measured results
are in `docs/evaluation/ADVANCED_MEDICAL_RAG_EVALUATION.md` and `docs/evaluation/GENERATED_LLM_EVALUATION.md`.
Architecture: `docs/architecture/PHASE8B_KNOWLEDGE_EXPANSION.md`.

### Clinical rules and interpretation (PR 4)

```bash
flask --app app preventvital clinical import rules.json   # submit configurations as DRAFTS (never approves)
flask --app app preventvital clinical list
flask --app app preventvital clinical readiness           # which tests have approved critical / borderline rules
python tools/evaluate_rag.py --set heldout --markdown     # held-out retrieval evaluation (never tune on it)
```

Rules are approved only through the API by a **clinician** account (not the submitter), with an attestation. See
`docs/clinical/CLINICAL_RULE_GOVERNANCE.md` and `docs/architecture/PHASE4_LAB_INTERPRETATION.md`.

### Vital Score (PR 5)

```bash
flask --app app preventvital score import formula.json     # submit a scoring configuration as a DRAFT (never approves)
flask --app app preventvital score list
flask --app app preventvital score readiness               # is a usable configuration available?
# Development / demonstration only (refused in production):
flask --app app preventvital score import preventvital/score/fixtures/synthetic_demo_config.json
flask --app app preventvital score demo-activate synthetic-demo-vital-score 1
```

The production scoring methodology is **unavailable until clinically approved**. See
`docs/clinical/VITAL_SCORE_METHODOLOGY.md` and `docs/architecture/PHASE5_VITAL_SCORE.md`.

### Health risk rules (PR 6)

```bash
flask --app app preventvital risk import rules.json      # submit risk rules as DRAFTS (never approves)
flask --app app preventvital risk list
flask --app app preventvital risk readiness              # per category: approved rules and catalogue gaps
# Development / demonstration only (refused in production):
flask --app app preventvital risk import preventvital/risk/fixtures/synthetic_demo_rules.json
flask --app app preventvital risk demo-activate synthetic-demo-glycaemic-pattern 1   # repeat per rule
flask --app app preventvital risk demo-deactivate synthetic-demo-glycaemic-pattern 1
```

No clinical risk rules ship. Rules are approved only through the API by a **clinician** (not the submitter), with
an attestation. See `docs/clinical/RISK_RULE_METHODOLOGY.md` and `docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md`.

### Preventive programs (PR 7)

```bash
flask --app app preventvital programs import programs.json   # submit programs or a policy as DRAFTS (never approves)
flask --app app preventvital programs list
flask --app app preventvital programs readiness
# Development / demonstration only (refused in production):
flask --app app preventvital programs import preventvital/programs/fixtures/synthetic_demo_programs.json
flask --app app preventvital programs import preventvital/programs/fixtures/synthetic_demo_policy.json
flask --app app preventvital programs demo-activate program synthetic-demo-diabetes-prevention 1   # repeat per program
flask --app app preventvital programs demo-activate policy synthetic-demo-priority 1
flask --app app preventvital programs demo-deactivate program synthetic-demo-diabetes-prevention 1
```

No clinical programs or policies ship. They are approved only through the API by a **clinician** (not the submitter),
with an attestation. See `docs/clinical/PROGRAM_ELIGIBILITY_METHODOLOGY.md` and
`docs/architecture/PHASE7_PREVENTIVE_PROGRAMS.md`.

### Personal health profile (PR 9)

Open `/health-profile` (signed in). Users can record the following:

* Blood pressure, heart rate, breathing rate, SpO2, temperature, height, weight and waist. Each value keeps its unit,
  method, context and provenance. Device exports wait for the user's confirmation, and corrections never overwrite
  the original.
* Lifestyle answers about activity, sitting, sleep, diet, smoked and smokeless tobacco, alcohol and stress.
* User-reported medical and family history.
* Personal goals.

The page shows history, trend charts and a BMI with its formula, inputs and limitations.

What it never does:

* label a value normal or abnormal;
* score lifestyle;
* diagnose;
* estimate risk.

Two new consents cover this data: `health_tracking` and `medical_history_storage`. Both require `health_data_storage`,
both start unticked, and withdrawing either one deletes the data it covers.

Future approved engines read the data only through `preventvital/health/integration.py`. See
`docs/architecture/PHASE9_HEALTH_INTELLIGENCE.md`, `docs/clinical/VITAL_SIGNS_AND_LIFESTYLE_DATA.md` and
`docs/clinical/CVD_INPUT_READINESS.md`.

### Clinical assurance and release gates (Phase 9B)

PreventVital ships with a clinical-assurance layer. It governs what may run, but it does **not** validate anything.

* `/validation` is a public research dashboard. For each capability it shows the evidence level reached
  (implementation, technical verification, clinical review, clinical validation, authorisation), using only
  measured results committed under `docs/evaluation`. Signed-in users can report a safety incident there.
* `/review` is the clinician/administrator review portal. It holds versioned, checksummed governance items (never
  patient data), with conflict-of-interest declarations, consensus and reviewer agreement.
* Personalised clinical capabilities (lab interpretation rules, Vital Score, risk rules, program matching) are
  refused in production unless every release gate in `governance/gates.json` has a current human decision by the
  right role. No gate has been passed: **no clinical capability is validated, approved or authorised.**
* Frozen evaluations:

```bash
python tools/evaluate_emergency.py --set independent_v2 --label check --out /tmp/em.json
python tools/evaluate_claim_verification.py --set adversarial_holdout_v1 --label check --out /tmp/cv.json
python tools/evaluate_lab_challenge.py --out /tmp/lab.json
python tools/change_control.py --check        # safety-critical files changed without a change record?
python tools/check_traceability.py            # requirements, claims and evidence links
```

See `docs/architecture/PHASE9B_CLINICAL_VALIDATION.md`, `docs/clinical/INTENDED_USE.md`,
`docs/evaluation/EMERGENCY_VALIDATION.md` and `docs/clinical/CLINICAL_SAFETY_CASE.md`.

### VITA AI and the new interface (Phase 10)

The React/TypeScript interface lives in `frontend/`, and its built bundle is committed in `static/app/`, so the
server needs no Node toolchain. To rebuild after changing the frontend:

```bash
cd frontend && npm ci && npm run typecheck && npm test && npm run contrast && npm run build
```

Schedule the retention purge daily:

```bash
flask --app app preventvital purge-vita-conversations
```

Further reading:

* `docs/architecture/PHASE10_PERSONALIZED_VITA.md`
* `docs/architecture/FRONTEND_ARCHITECTURE.md`
* `docs/design/DESIGN_SYSTEM.md`
* `docs/security/VITA_CONTEXT_AUTHORIZATION.md`
* `docs/evaluation/VITA_PERSONALIZATION_EVALUATION.md`

The supplied PreventVital heart-and-DNA logo is installed (`frontend/public/brand/`), with the original file kept unchanged. See `docs/design/BRAND_GUIDELINES.md`.

### VITA tools and language-model research mode (Phase 11)

VITA reads your records only through 14 fixed, read-only **tools**. Each tool is authorised on the server: it uses
your session, your consents, the per-message switch and the release gates, and every use is audited without values.
Answers now show **"Records used for this answer"**, and the context panel shows **what VITA can access** (see
`GET /api/v1/vita/tools`).

Production behaviour is unchanged: deterministic and extractive, and no model writes medical answers.
A **research mode** is available, for synthetic data in development or testing only. In it, a model (OpenAI,
Gemini/Gemma, Anthropic, Ollama or any OpenAI-compatible endpoint) may call the authorised tools. Its draft is
checked sentence by sentence and shown as a labelled research preview beside the deterministic answer. Production
refuses this mode.

```bash
pip install -r requirements-llm.txt           # only for the Anthropic adapter
export PREVENTVITAL_VITA_LLM_MODE=research PREVENTVITAL_VITA_RESEARCH_SYNTHETIC_DATA_ONLY=1
export PREVENTVITAL_VITA_LLM_PROVIDER=gemini PREVENTVITAL_VITA_LLM_MODEL=gemini-3.5-flash-lite
export PREVENTVITAL_GEMINI_API_KEY=...       # never commit keys
python tools/evaluate_vita_tools.py --provider gemini --model gemini-3.5-flash-lite --configs llm_rag_tools --out run.json
```

Further reading: `docs/architecture/PHASE11_VITA_TOOLS.md`, `docs/architecture/VITA_TOOL_REGISTRY.md`,
`docs/security/VITA_TOOL_AUTHORIZATION.md`, `docs/evaluation/PHASE11_LLM_EVALUATION.md`.

### Lab reports: system requirements

OCR of scanned PDFs and PNG images needs the **Tesseract** engine (`apt install tesseract-ocr`, `brew install tesseract`, or the Windows installer). Text PDFs work without it; image uploads then fail with a clear `ocr_unavailable` message. Uploaded files are stored encrypted in `PREVENTVITAL_LAB_STORAGE_DIR` (default `database/lab_files/` in development). In production, lab uploads are disabled (HTTP 503) until that variable points at persistent storage.

Synthetic sample reports and their labels are in `samples/lab_reports/` (regenerate with `python tools/lab_samples.py samples/lab_reports`). Field-level extraction metrics on them:

```bash
python tools/evaluate_lab_extraction.py
```

These samples are synthetic and cleanly rendered: the metrics are **not** an estimate of real-world accuracy.

Administrator and clinician roles can only be assigned this way or by an administrator, never through public registration.

Run the tests:

`python ci/local.py ci-full` runs the checks of GitHub with throwaway databases ([how it works](docs/quality/LOCAL_TESTING.md)). By hand:

```bash
python -m pytest -q
# Optional: also test migrations on a disposable PostgreSQL database
PREVENTVITAL_TEST_POSTGRES_URL=postgresql://user:pass@localhost:5432/scratch python -m pytest -q tests/foundation/test_migrations.py tests/knowledge/test_postgres.py
# Optional: real embedding-model test (needs requirements-rag.txt and the model download)
PREVENTVITAL_TEST_REAL_EMBEDDINGS=1 python -m pytest -q tests/knowledge/test_evaluation.py
```

Knowledge tests use the offline hashing embedder, and synthetic documents about fictional terms.

Tests use synthetic data only.

### Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `PREVENTVITAL_ENV` | none: **must be set** (`python app.py` uses development) | `development`, `testing` or `production` |
| `DATABASE_URL` (or `PREVENTVITAL_DATABASE_URL`) | SQLite `database/medibot.db` | PostgreSQL URL in production (required there) |
| `PREVENTVITAL_DATA_KEYS` | dev: generated file | Comma-separated health-data encryption keys, newest first (required in production) |
| `PREVENTVITAL_MAIL_TRANSPORT` | `console` (dev) / `smtp` (prod, required) | Account e-mail: `none`, `console`, `smtp` |
| `PREVENTVITAL_SMTP_HOST` / `_PORT` / `_USER` / `_PASSWORD` / `_FROM` | port `587` | Mail service (host and sender required in production) |
| `PREVENTVITAL_SMTP_SECURITY` | `starttls` | `starttls`, `tls`, or `local` for a test mailbox on this machine (`tools/local_mailbox.py`) |
| `PREVENTVITAL_PUBLIC_BASE_URL` | `http://127.0.0.1:5000`; production: required, `https://` | Start of the links in account e-mails |
| `PREVENTVITAL_TRUSTED_PROXY_COUNT` | `0` (prod: `1`) | Reverse proxies trusted for `X-Forwarded-*` |
| `PREVENTVITAL_DELETION_GRACE_SECONDS` | `0` | Delay before account erasure |
| `PREVENTVITAL_LAB_STORAGE_DIR` | dev/test: `database/lab_files`; prod: unset (labs off) | Encrypted lab report files |
| `PREVENTVITAL_KNOWLEDGE_DIR` | dev/test: `database/knowledge_index`; prod: unset (keyword retrieval only) | Set = semantic search on. Holds the word index, which is made again when it is missing |
| `PREVENTVITAL_LAB_FILE_STORE` | `disk` | `database` (PostgreSQL) when several instances share the reports |
| `PREVENTVITAL_SAFEKEEPING_DIR` | unset | List of deletions and copies of the audit seals, outside the database server |
| `PREVENTVITAL_KEY_FILE`, `PREVENTVITAL_KEY_WRAPPER` | unset | Wrapped data keys instead of `PREVENTVITAL_DATA_KEYS` (`docs/operations/KEY_MANAGEMENT.md`). Any secret can also come from a file: `<NAME>_FILE` |
| `PREVENTVITAL_METRICS_TOKEN` | unset (no metrics) | Access to `/api/metrics`; settings of the watcher: `docs/operations/MONITORING.md` |
| `PREVENTVITAL_LAB_PHOTO_UPLOADS` | `0` | `1` accepts JPG/HEIC photos for evaluation outside production. **Always off in production** |
| `PREVENTVITAL_EMBEDDING_BACKEND` / `_MODEL` | `sentence-transformers` / `all-MiniLM-L6-v2` (release image: `onnx`, the same model without PyTorch; tests: `hashing`) | Local embedding model |
| `PREVENTVITAL_KNOWLEDGE_DEFAULT_MODE` | `topic` | Retrieval mode for `/knowledge/ask`: `topic`, `hybrid`, `lexical`, `semantic` |
| `PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED` | dev `1`, otherwise `0`; **always off in production** | Use pending_review sources (labelled) |
| `PREVENTVITAL_LLM_PROVIDER` | `none` (extractive answers) | `none`, `mock`, `ollama`, `hosted` (+ `PREVENTVITAL_LLM_MODEL`, `PREVENTVITAL_LLM_API_BASE`, key in `PREVENTVITAL_LLM_API_KEY`) |
| `MEDIBOT_HOST` / `MEDIBOT_PORT` | `127.0.0.1` / `5000` | Server address. Outside production only this computer is accepted: another address stops the start |
| `MEDIBOT_SECRET_KEY` | auto-generated in `database/.secret_key` | Flask session signing key (required in production) |
| `MEDIBOT_DEBUG` | `0` | Set to `1` for automatic restarts and error pages; accepted only with `PREVENTVITAL_ENV=development` and never in the demonstration. The console that runs code in the browser is always off |
| `MEDIBOT_USE_OLLAMA` | `0` | Set to `1` to enable the optional local LLM |
| `MEDIBOT_OLLAMA_MODEL` | `llama3.2:3b` | Any model you have pulled in Ollama |
| `MEDIBOT_OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |

### Optional: local LLM with Ollama

```bash
ollama pull llama3.2:3b
MEDIBOT_USE_OLLAMA=1 python app.py      # Windows PowerShell: $env:MEDIBOT_USE_OLLAMA=1; python app.py
```

The LLM is only used to reword condition descriptions and FAQ answers that were already retrieved from the knowledge base. It never handles emergencies, symptom matching, medicines or safety refusals. Any output containing doses, diagnoses or "stop your medication" language is discarded, and MediBot falls back to the rule-based answer. If Ollama is not running, MediBot silently uses the offline engine.

### Optional: spaCy

```bash
pip install spacy && python -m spacy download en_core_web_sm
```

MediBot detects spaCy automatically. Without it, MediBot uses NLTK's WordNet lemmatiser, and without that, a built-in normaliser. `/api/health` shows which backend is active.

### Deploy a live link on Render

**Not released for this:** no clinician has approved the content, and the project may not be offered to patients. This section describes the technique only.

1. Push the `medibot` folder to a GitHub repository (the included `.gitignore` keeps the database and secret key out).
2. In Render, choose **New → Blueprint**, select the repository, and Render reads `render.yaml`.
   (Or **New → Web Service** with build command `pip install --require-hashes -r requirements.lock && python tools/fetch_emergency_model.py && python setup_offline_data.py`
   and start command `gunicorn "app:create_app()" --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT`.)
3. You get a URL like `https://medibot-xxxx.onrender.com`.

Several processes or instances may run since audit package 6: chats, limits and sessions are in the database. Reports need `PREVENTVITAL_LAB_FILE_STORE=database` for more than one instance (`docs/operations/DEPLOYMENT_RUNBOOK.md`).

Render asks for a mail service (`PREVENTVITAL_SMTP_*`) and the public `https://` address. The server does not start without them, because nobody could register or recover an account.

The blueprint now runs in `production` mode. It creates a Render PostgreSQL database for accounts, generates `MEDIBOT_SECRET_KEY` and `PREVENTVITAL_DATA_KEYS`, and runs migrations before start-up. **Back up `PREVENTVITAL_DATA_KEYS` outside Render**: without it, encrypted health data cannot be recovered. This blueprint has not been tested against a live Render deployment.

On the free plan, the service sleeps after 15 minutes without traffic and the first visit after that takes up to about a minute. The web service disk is temporary, so anonymous saved chats (local SQLite) are wiped on every restart or redeploy. Ollama is not available on Render, so the app uses its offline engine.

---

## Architecture

How MediBot answers:

```
User input
  → Text preprocessing          (nlp_processor.py: normalise, contractions, typos, lemmatise)
  → Symptom & keyword extraction (symptom_checker.py: lexicon + synonyms + negation + fuzzy)
  → Emergency detection          (emergency_detector.py: runs FIRST, short-circuits)
  → Safety guards                (engine.py: dose / stop-medicine / prescribe / diagnose / reassurance)
  → Intent classification        (intent_classifier.py: TF-IDF + logistic regression + rules)
  → Knowledge retrieval          (knowledge_retriever.py: TF-IDF word+char n-grams, cosine similarity)
  → Rule-based response          (response_generator.py: structured blocks)
  → [optional] local LLM rewording (llm_adapter.py)
  → Display                      (templates/index.html, static/js/chat.js)
```

```
MEDI-Assitant/
├── app.py                      starts both applications together
├── preventvital_app.py, run_preventvital.py   PreventVital alone
├── medibot_app.py, medibot_settings.py, run_medibot.py   MediBot alone
├── requirements.txt
├── setup_offline_data.py       one-time NLTK data download
├── database/
│   ├── medical_knowledge.json  knowledge base (conditions, symptoms, medicines, first aid, FAQ, glossary, tips)
│   └── medibot.db              created on first run (only filled when saving is enabled)
├── chatbot/
│   ├── engine.py               pipeline orchestration (MediBot class)
│   ├── symptom_checker.py
│   ├── intent_classifier.py
│   ├── (emergency_detector, nlp_processor, knowledge_retriever: old names of files in medical_safety/)
│   ├── response_generator.py
│   ├── llm_adapter.py          optional Ollama integration
│   └── storage.py              session memory + SQLite persistence
├── medical_safety/             shared by both applications: emergency rules, refusals, texts (docs/architecture/MEDICAL_SAFETY_INTERFACE.md)
├── templates/index.html
├── static/css/style.css, static/js/chat.js
├── static/vendor/              Bootstrap 5 + Bootstrap Icons (bundled, so no CDN is needed)
├── preventvital/               NEW account foundation (accounts, consent, privacy, security)
│   ├── config.py               development / testing / production settings
│   ├── models.py               SQLAlchemy models
│   ├── migrate.py, cli.py      migrations runner and operator commands
│   ├── core/                   db, crypto, audit, authz, security headers + CSRF, rate limiting, log redaction
│   ├── accounts/               passwords, sessions, reset, mail
│   ├── consent/                consent purposes and ledger
│   ├── privacy/                erasure and account deletion
│   ├── labs/                   lab reports: files, textract (PDF/OCR), parser, catalogue, normalize, service, api
│   ├── knowledge/              RAG: documents, importers, embeddings, vectorstore, retrieval, safety, llm, answer, service, api, cli
│   └── api/                    /api/v1 endpoints
├── templates/spa.html, frontend/   every other page (React; built into static/app)
├── docs/api/openapi.json           description of the API (tools/api_contract.py)
├── knowledge/                  PR 8/8B evidence register (manifests/), acquired corpus (corpus/), evaluation sets
│                               (evaluation/), gap backlog (backlog/), clinical review packages (review/)
├── static/diagrams/            original heart diagrams (CC0, pending clinical review)
├── samples/rag_eval/           synthetic RAG evaluation questions
├── samples/lab_reports/        synthetic sample reports + labels
├── tools/                      lab_samples.py (generator), evaluate_lab_extraction.py, evaluate_rag.py
├── migrations/                 Alembic migrations (0001 chat tables, 0002 foundation, 0003 lab reports, 0004 knowledge registry)
├── docs/                       architecture, security, privacy and schema documentation
└── tests/                      chatbot tests, tests/foundation/ (accounts, consent, security, migrations), tests/labs/, tests/knowledge/
```

See `.env.example` for a complete template. Never commit real secrets.

### REST API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/chat` | `{message, conversation_id?}` → structured response |
| GET | `/api/symptoms` | Symptom pick-list |
| POST | `/api/symptoms/check` | `{symptoms: [...], conversation_id?}` |
| GET / POST / DELETE | `/api/conversations` | List, create or delete all conversations |
| GET / DELETE | `/api/conversations/<id>` | Open or delete one conversation |
| GET | `/api/conversations/<id>/export` | Download as .txt |
| GET / POST / DELETE | `/api/profile` | Session-only health profile |
| POST | `/api/settings` | `{persist: true/false}` |
| GET | `/api/content/<faq\|first-aid\|medications\|tips\|conditions>` | Reference library |
| GET | `/api/health` | Status and active NLP backend |

**Account API (`/api/v1`, new).** Every request other than GET must send `X-CSRF-Token` (from `GET /api/v1/auth/csrf`).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/auth/csrf` | CSRF token for this browser session |
| POST | `/api/v1/auth/register` · `/register/confirm` | Send the link to an address; create the account with the link and a password |
| POST | `/api/v1/auth/login` · `/logout` · `/sessions/revoke-others` | Session |
| GET / POST | `/api/v1/auth/second-factor`, `/verify`, `/setup`, `/setup/confirm`, `/recovery-codes` | Second factor of staff |
| GET | `/api/v1/auth/me` | Who is signed in |
| POST | `/api/v1/auth/password/change` · `/password/reset-request` · `/password/reset` | Passwords |
| GET / PUT / DELETE | `/api/v1/me/profile` | Own profile (health fields need consent; encrypted) |
| GET | `/api/v1/consents/purposes` | Consent purposes and notice versions |
| GET / POST | `/api/v1/me/consents`, GET `/api/v1/me/consents/<id>` | Own consents; grant with `{"purpose","notice_version","granted":true}` |
| POST | `/api/v1/me/consents/<purpose>/withdraw` | Withdraw (also withdraws dependent purposes and deletes covered data) |
| POST / GET | `/api/v1/me/deletion-requests`, `/api/v1/me/deletion-requests/<id>`, `/<id>/cancel` | Delete account |
| GET | `/api/v1/me/audit-events` | Own account activity |
| GET | `/api/v1/admin/users`, `/api/v1/admin/audit-events` | Administrators only |
| PUT / DELETE | `/api/v1/admin/users/<id>/roles/<role>` | Administrators only, with a recent code |
| POST | `/api/v1/admin/users/<id>/second-factor/reset` | Administrators only: a colleague lost the app |

**Lab API (`/api/v1/labs`, new).** Requires sign-in and both `health_data_storage` and `lab_report_processing` consent (except DELETE).

| Method | Path | Purpose |
|---|---|---|
| GET | `/labs/catalogue` | Supported tests, units, LOINC (where mapped) |
| POST | `/labs/reports` | Upload one file (`multipart/form-data`, field `file`); extracted at once |
| GET | `/labs/reports`, `/labs/reports/<id>`, `/labs/reports/<id>/status` | List, details, status |
| GET | `/labs/reports/<id>/file` | The original file, to compare with the extracted values |
| GET | `/labs/reports/<id>/observations`, `/labs/reports/<id>/revisions` | Extracted results; correction history |
| PATCH | `/labs/reports/<id>/observations/<obs_id>` | Correct `test_id`, `printed_name`, `value`, `unit`, `reference_range` |
| PATCH | `/labs/reports/<id>/metadata` | Correct `sample_date` (YYYY-MM-DD), `lab_name` |
| POST | `/labs/reports/<id>/confirm` | `{"exclude": [obs_id, ...]}`; fails while required fixes remain |
| DELETE | `/labs/reports/<id>` | Delete file, results and history |
| GET | `/labs/observations/<id>/interpretation`, `/labs/observations/<id>/interpretations` | Stored deterministic interpretation (confirmed results only); all versions |
| GET | `/labs/observations/<id>/interpretations/<iid>/reproduce` | Re-run the engine on a stored record and compare |
| GET | `/labs/observations/<id>/card`, `/labs/reports/<id>/cards` | Explanation cards |
| GET | `/labs/trends`, `/labs/trends/<test_id>` | Tests with history; chronological series (no trend assessment) |

**Preventive programs API (new, PR 7).** `GET /api/v1/programs` (public catalogue, no personal data); `GET /programs/readiness` (signed in); `GET /programs/recommendations[?interests=]`, `/programs/evaluations/<id>/reproduce` (signed in, both lab consents, own data only); `GET/POST /programs/enrollments`, `PATCH/DELETE /programs/enrollments/<id>`, `GET .../<id>/progress`, `POST .../<id>/activities` (signed in, `health_data_storage`, own data only; enrollment needs `"confirm": true`). Governance: `GET/POST /api/v1/admin/programs/<configs|policies>`, `POST .../<key>/versions/<v>/review` (clinician, not the submitter), `.../retire`.

**Health risk API (PR 6).** `GET /api/v1/risks`, `/risks/history`, `/risks/<id>`, `/risks/<id>/reproduce` (signed in, both lab consents, own data only); `GET /api/v1/risks/readiness` (signed in). Governance: `GET/POST /api/v1/admin/risk/rules` (list: admin or clinician; create draft: admin), `POST .../<rule_id>/versions/<v>/review` (clinician, not the submitter, with attestation), `.../retire`.

**Vital Score API (PR 5).** `GET /api/v1/vital-score`, `/vital-score/history`, `/vital-score/domains`, `/vital-score/snapshots/<id>/reproduce` (signed in, both lab consents, own data only); `GET /api/v1/vital-score/readiness` (signed in). Governance: `GET/POST /api/v1/admin/score/configs` (list: admin or clinician; create draft: admin), `POST .../<formula_id>/versions/<v>/review` (clinician, not the submitter, with attestation), `.../retire`.

**Clinical rules API (new, PR 4).** `GET /api/v1/clinical/readiness` (signed in). `GET/POST /api/v1/admin/clinical/rules` (list: admin or clinician; create draft: admin). `POST /api/v1/admin/clinical/rules/<rule_id>/versions/<v>/review` (clinician only, `{"decision", "approver_name", "attestation": true}`), `.../retire` (clinician or admin).
| GET | `/labs/observations[?test_id=]` | Confirmed results only |

**Knowledge API (`/api/v1`, new).** Q&A and sources are public (anonymous allowed; POST needs the CSRF token). Index management needs an administrator; review decisions need a clinician.

| Method | Path | Purpose |
|---|---|---|
| POST | `/knowledge/ask` | `{"question", "mode"?, "category"?}` → cited answer, `insufficient_evidence`, `emergency` or `refused` |
| GET | `/knowledge/sources`, `/knowledge/sources/<doc_key>`, `/knowledge/chunks/<chunk_id>`, `/knowledge/categories` | Source references and cited excerpts |
| GET | `/knowledge/health`, `/knowledge/ready` | Index health; readiness (503 when not ready) |
| GET / POST / DELETE | `/admin/knowledge/documents[/<doc_key>]`, POST `/admin/knowledge/reindex`, `/admin/knowledge/import-medibot` | Administrators |
| POST | `/admin/knowledge/documents/<doc_key>/review` | Clinicians: `{"decision","reviewer_name","version","note"?}` |

Full details: `docs/architecture/PHASE1_FOUNDATION.md`, `docs/architecture/PHASE2_LAB_INTELLIGENCE.md` (including the full lab API), `docs/architecture/PHASE3_MEDICAL_RAG.md`, `docs/architecture/PHASE6_HEALTH_RISK_ENGINE.md`, `docs/clinical/RISK_RULE_METHODOLOGY.md`, `docs/architecture/PHASE7_PREVENTIVE_PROGRAMS.md`, `docs/clinical/PROGRAM_ELIGIBILITY_METHODOLOGY.md`, `docs/evaluation/RAG_EVALUATION.md`, `docs/knowledge/SOURCE_GOVERNANCE.md`, `docs/database/SCHEMA.md`, `docs/security/THREAT_MODEL.md`, `docs/security/DATA_PRIVACY.md`.

---

## Medical content: read before deploying

`database/medical_knowledge.json` contains plain-language summaries of public patient-education material from **MedlinePlus (U.S. National Library of Medicine), CDC, WHO and NHS**. Every entry lists its sources. MedlinePlus and CDC material is public domain. Text is paraphrased, not copied.

**This content has not been clinically reviewed.** Before MediBot is shown to real users:

1. Have a qualified clinician review every entry in `medical_knowledge.json`.
2. Record the reviewer and date in `metadata.clinical_review`.
3. Check the emergency rules in `medical_safety/emergency_rules.py` and the helpline numbers (112, Tele-MANAS 14416) against current official sources.
4. Set a review schedule, because medical guidance changes.

To add a condition, append an object to `conditions` with the same fields (`id`, `name`, `aliases`, `description`, `symptoms` as symptom-lexicon ids, `causes`, `risk_factors`, `prevention`, `management`, `when_to_seek_care`, `sources`). MediBot's own retrieval indexes rebuild automatically at start-up. For the PR 3 knowledge index, run `flask --app app preventvital knowledge import-medibot`: changed entries become new versions in `pending_review`.

## Notes and limitations
- **Voice input** uses the browser's Web Speech API. In Chrome this sends audio to Google's speech service, so it needs a connection. The button is disabled where the API is unavailable. Typed chat is always fully offline.
- **Read-aloud** uses the browser's speech synthesis and prefers on-device voices (`localService`), so it works offline on most systems.
- An unsaved chat ends six hours after the last use. While the database cannot be reached, a chat lives in the memory of one process and ends with it.
- The account foundation adds authentication, rate limiting, HTTPS enforcement and security headers, but it has **not** had an independent security review, penetration test or DPDP legal review. Do not describe it as production-grade or DPDP-compliant until those are done. Known gaps are listed in `docs/security/THREAT_MODEL.md`.
- Lab extraction has been measured **only on synthetic reports**. There is no evidence yet for its accuracy on real reports; it needs a representative, consented evaluation set. Users must check every value against the original before confirming.
- PyMuPDF is licensed under **AGPL-3.0** (or a commercial licence from Artifex). Offering it as a network service has licence obligations; get a licensing decision before production use. [LEGAL]
- Bootstrap 5.3.3 and Bootstrap Icons 1.11.3 are bundled under their MIT licences (`static/vendor/*/LICENSE`).
