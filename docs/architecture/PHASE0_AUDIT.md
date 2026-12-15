# Phase 0: Repository audit, PreventVital VITA and Vital Score upgrade

**Repository:** `09Tanish/MEDI-Assitant` at commit `497ef26` ("Initial commit: MediBot offline medical information chatbot")
**Audit date:** 2026-12-15
**Status:** Audit only. No product code was changed.

> **Important limitation.** The brief names the *VITA & Vital Score AI Upgrades Implementation Plan* as the primary product specification. That document was **not available** during this audit: it is not in the repository and was not attached to the session. This audit is therefore based on the master requirements brief and on the code itself. Every section that depends on the specification is marked **[SPEC]** and must be checked against it before implementation.

---

## 1. Existing architecture (as found)

Everything below was verified by reading the code and running the test suite. Nothing is assumed.

### 1.1 Overview

MediBot is a single-process Flask application. It answers general health questions offline, using a local JSON knowledge base and classical NLP. It has **no user accounts, no lab-report handling, no scoring and no persistent health data.**

```
Browser (templates/index.html + static/js/chat.js, Bootstrap 5 bundled)
   │  JSON over fetch()
   ▼
app.py  ── Flask app factory create_app(), 18 routes, no blueprints
   │
   ├── chatbot/engine.py            MediBot.respond(): the pipeline orchestrator
   │     1. emergency_detector.py   regex red flags, run FIRST, short-circuit
   │     2. engine._safety_guard    regex refusals: dose, stop-medicine, prescribe, diagnose, reassure
   │     3. symptom_checker.py      lexicon + synonyms + negation + fuzzy match
   │     4. intent_classifier.py    TF-IDF + logistic regression trained at start-up, plus rules
   │     5. knowledge_retriever.py  TF-IDF (word + char n-grams), cosine similarity
   │     6. response_generator.py   structured "blocks" response
   │     7. llm_adapter.py          OPTIONAL Ollama rephrasing, regex output filter
   │
   └── chatbot/storage.py           in-memory SessionStore + opt-in SQLite persistence of chats
database/medical_knowledge.json     knowledge base (2,190 lines)
```

### 1.2 Routes (`app.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/` | Single-page UI |
| GET | `/api/health` | Status, NLP backend, Ollama flag |
| POST | `/api/chat` | Main chat |
| GET | `/api/symptoms`, POST `/api/symptoms/check` | Symptom checker |
| GET/POST/DELETE | `/api/conversations`, `/api/conversations/<id>` | Conversation history |
| GET | `/api/conversations/<id>/export` | Plain-text export |
| GET/POST/DELETE | `/api/profile` | Health profile, **held in memory only** |
| POST | `/api/settings` | `persist` toggle for chat saving |
| GET | `/api/content/<section>` | FAQ, first aid, medicines, tips, conditions |

`MAX_CONTENT_LENGTH` is **64 KB**, so file upload is impossible today.

### 1.3 Identity, sessions and authentication

- **No authentication, no users and no roles.** Identity is an anonymous random `medibot_device` cookie plus a Flask session id.
- Session state (conversations and profile) lives in a **Python dict in process memory** with a 6-hour TTL. The README requires a **single gunicorn worker** for this reason.
- Cookies are `HttpOnly` and `SameSite=Lax`, and `Secure` on Render. There are no CSRF tokens; the app relies on SameSite and JSON bodies. There is no rate limiting.

### 1.4 Data storage

- SQLite at `database/medibot.db`, with tables `conversations` and `messages` only. The schema is created with `CREATE TABLE IF NOT EXISTS`, so there is **no migration tooling**.
- Chats are written to disk **only** when the user turns on "Save chats on this device".
- The health profile (age, sex, allergies, conditions, medications) is **deliberately never written to disk.** The README states this as a privacy promise.
- There is no encryption at rest and no audit log.

### 1.5 AI and knowledge

- **No LLM is required.** Ollama (`llama3.2:3b`) is optional, off by default, and only rephrases already-retrieved knowledge-base text. Its output passes a regex filter for doses, diagnoses and stop-medicine wording.
- Retrieval is TF-IDF over one JSON file: 14 conditions, 11 medicines, 10 first-aid topics, 23 glossary terms, 12 FAQs and 8 health tips. There are no embeddings, no vector database and no PDF ingestion.
- Knowledge-base sources are MedlinePlus, CDC, WHO and NHS. There is **no Indian guidance** (ICMR, RSSDI, ESI).
- `metadata.clinical_review` is `{reviewed_by: null, review_date: null}`: **the content is not clinically reviewed.**

### 1.6 Safety (this is the strongest existing asset)

- `EmergencyDetector` covers 10 categories: cardiac, breathing, choking, stroke, unconscious, anaphylaxis, bleeding, seizure, poisoning and crisis. It runs **before** everything else and gives **112** and **Tele-MANAS 14416**. Negation suppression is never applied to the crisis category.
- Safety guards refuse dosage advice, stop-medicine advice, prescribing, diagnosis and false reassurance.
- All of this is covered by tests.

### 1.7 Tests, dependencies and deployment

- **67 tests, all passing** (Python 3.13, fresh virtualenv). Files: `test_emergency.py`, `test_symptoms.py` and `test_chatbot.py`. There is no CI configuration.
- Dependencies: Flask, scikit-learn, NLTK, pytest and gunicorn, with spaCy optional.
- `render.yaml` targets the Render **free plan**, which has an **ephemeral disk**, 1 worker, and no Tesseract or Ollama.

### 1.8 Answers to the Phase 0 questions

| Question | Finding |
|---|---|
| Existing VITA functionality? | **None.** The assistant is called "MediBot". The words VITA and PreventVital do not appear anywhere. |
| Does Vital Score exist? | **No.** There is no scoring code, data or UI. Phase 4 therefore follows the "none exists" branch: a configurable framework with **no invented weights**. |
| Authentication and user profiles? | No authentication. An anonymous, memory-only profile with 5 fields. |
| Health and lab data models? | **None.** There are no lab, result, unit or reference-range structures. |
| Emergency detection? | **Yes.** Mature and tested, for text only. There is no lab critical-value detection. |
| Integrations? | Optional Ollama only. There is no booking, teleconsult, LIS, ABDM or payment integration. |

---

## 2. Feature gap analysis

Key: ✅ exists, 🟡 partial, ❌ missing, 🔒 blocked on clinical or specification input.

| Phase | Requirement | Today | Gap |
|---|---|---|---|
| 1 | Secure upload, up to 20 MB, PDF/JPG/PNG/HEIC | ❌ | Upload endpoint, MIME and magic-byte checks, encrypted storage, size limit (only on upload routes) |
| 1 | PDF text and table extraction, OCR, image understanding | ❌ | pdfplumber, Tesseract OCR, pillow-heif, optional vision model |
| 1 | Fixed extraction schema and confidence | ❌ | Pydantic schema, per-field confidence |
| 1 | LOINC mapping and synonyms | ❌ | Test catalogue. LOINC codes are factual terminology, but the mapping table still needs review. |
| 1 | Unit validation and normalization | ❌ | Unit registry and conversion. Conversion factors are chemistry, but they must be checked. |
| 1 | Plausibility checks | ❌ | Structural checks are possible now. 🔒 Physiological limits need clinical sign-off. |
| 1 | User confirmation and correction | ❌ | Review workflow, correction history |
| 2 | RAG: ChromaDB, embeddings, citations, fallback | 🟡 | TF-IDF retrieval exists and the existing code returns "not found". No PDF ingestion, chunking, vectors or citations at chunk level. 🔒 Vetted Indian content (ICMR, RSSDI, ESI) must be **supplied and licence-cleared**. |
| 3 | Deterministic interpretation | ❌ | Engine framework is possible now. 🔒 Default ranges, age and sex adjustments, clinical bands and critical values are clinical content. |
| 3 | Explanation cards | ❌ | Card model and UI. 🔒 Card text must be clinician-reviewed. |
| 4 | Vital Score | ❌ | Versioned, auditable engine framework. 🔒 Domains, parameter mapping, weights, recency decay and confidence formula **[SPEC]**. |
| 5 | Risk flags (8 categories) | ❌ | Rule engine framework. 🔒 Every rule threshold. |
| 6 | Program matching | ❌ | Eligibility engine, enrolment, progress, reminders. 🔒 Program catalogue and criteria **[SPEC]**. |
| 7 | Context pack, user-controlled memory | 🟡 | A profile exists but in memory only. Needs a persistent, consented profile and a memory store with view, edit and delete. |
| 8 | VITA tools | ❌ | `get_lab_history`, `explain_result` and `get_vital_score_breakdown` can be built on our own data. `book_test` and `request_doctor_consult` have **no connected service**, so they will return "not available" and never a fake confirmation. |
| 9 | Dashboard (10 sections) | 🟡 | Chat, history and settings exist. All other sections are missing. |
| 10 | Emergency before RAG and LLM | ✅ | Keep it. Extend it to lab critical values and to the new chat path. |
| 10 | Block diagnoses, doses and stop-medicine advice | ✅ | Keep it. Add a check for fabricated numbers on LLM output, comparing against tool data. |
| 10 | Consent, withdrawal, deletion | 🟡 | Only chat deletion exists. Needs purpose-based consent records, withdrawal and full erasure. |
| 10 | Encryption, RBAC, audit logs | ❌ | All missing |
| 10 | Employer aggregation (k-anonymity) | ❌ | Missing. 🔒 Minimum group size is a policy and legal decision. |
| 11 | Test suites and evaluation metrics | 🟡 | 67 unit and API tests. No extraction, RAG or safety evaluation sets, and no consented report dataset. |

---

## 3. Conflicts with the current design (decisions needed)

1. **"The profile is never written to disk."** Lab reports, scores and memory *must* be stored. **Proposal:** keep anonymous chat exactly as it is today. Lab, score, program and memory features require an account and explicit, purpose-specific consent. Update the README promise accordingly.
2. **"No cloud AI, fully offline."** The brief allows "Ollama or a hosted LLM". **Proposal:** Ollama stays the default. A hosted LLM or vision model is opt-in through configuration, receives only minimised and pseudonymised context, and is never sent raw report images without separate consent, because that is a cross-border transfer under DPDP.
3. **Single worker with in-memory sessions.** This is incompatible with OCR jobs and a growing user base. **Proposal:** move session state to the database and run OCR and extraction in a background worker.
4. **Render free plan.** The ephemeral disk would delete medical records. **Proposal:** use PostgreSQL plus encrypted object storage for production. SQLite and a local encrypted folder are for development only.
5. **Naming.** Rebrand MediBot to VITA in the UI, but keep the `chatbot/` package and all existing routes so nothing breaks.

---

## 4. Proposed architecture

```
                       ┌───────────────────────── Flask app (create_app) ─────────────────────────┐
 Browser (SPA +        │  existing routes (unchanged)   new blueprints: /api/v1/...                │
 dashboard) ──HTTPS──► │  auth · consent · labs · results · score · risks · programs · vita · me  │
                       └──────┬───────────────────────────────────────────────────────────────────┘
                              │
   ┌──────────────── preventvital/ (new package; chatbot/ is preserved) ───────────────────────┐
   │ core/       config, db (SQLAlchemy 2), crypto (field and file encryption), audit, rbac      │
   │ accounts/   users, roles (user, clinician, admin, employer_viewer), consent ledger          │
   │ labs/       upload → store(encrypted) → extract (pdf | ocr | vision) → parse → normalize   │
   │             → validate (unit, range, plausibility) → confidence → review queue             │
   │ catalogue/  canonical tests, LOINC codes, synonyms, units, approved_for_scoring flag        │
   │ clinical/   VERSIONED CLINICAL PACKS (YAML) with status draft|approved, approver, date      │
   │ rules/      interpretation engine: lab range → approved default → status (5 values)        │
   │ score/      Vital Score engine: domains, weights, recency, confidence (all from packs)      │
   │ risk/       risk-flag rules (from packs), evidence snapshot, rule version                   │
   │ programs/   eligibility (from packs), at most 1 primary program, progress, reminders        │
   │ knowledge/  ingestion → chunk → embed → Chroma; retriever interface with TF-IDF fallback   │
   │ vita/       safety pre-check → intent → tools → context pack (≤1.5k tokens) → LLM →        │
   │             output safety (number grounding, dose, diagnosis) → response with citations   │
   │ safety/     wraps chatbot.emergency_detector, adds lab critical-value escalation           │
   │ privacy/    erasure, export, consent withdrawal, employer k-anonymous aggregates           │
   └───────────────────────────────────────────────────────────────────────────────────────────┘
        │                    │                         │                       │
   PostgreSQL/SQLite   Encrypted report store    ChromaDB (optional)    LLM provider (Ollama default,
   (Alembic)           (local dev / S3 prod)     + sentence-transformers  hosted opt-in)
```

### Main design principles

- **The clinical-pack gate.** Every threshold, range, band, weight, risk rule and program criterion lives in a versioned clinical pack with `status`, `approved_by`, `approved_on` and `version`. In production the engines **refuse to run on a draft pack**: they show results as "awaiting clinical configuration" and never fall back to guessed values. This is how the brief's rule "never invent clinical rules" is enforced in code. Tests use clearly marked synthetic packs (`TEST ONLY`) that cannot be loaded in production.
- **The LLM never decides.** Status, score and risk come from deterministic engines. The LLM only rewords approved card text and tool output. An output check rejects any number that does not appear in the tool data.
- **Every derived result can be reproduced.** Each interpretation, score and flag stores the input result ids, the pack version and the engine version.
- **Heavy dependencies are optional extras.** `requirements.txt` stays light. `requirements-ocr.txt` and `requirements-rag.txt` hold Tesseract bindings, ChromaDB and sentence-transformers. sentence-transformers pulls in PyTorch, which is several GB.

---

## 5. Database migration plan

Adopt **SQLAlchemy 2 and Alembic**. Revision 0001 reproduces the current schema exactly, so existing `medibot.db` files are *stamped* rather than recreated, and no chat data is lost.

| Rev | Tables | Notes |
|---|---|---|
| 0001 | `conversations`, `messages` | Baseline, identical to the current schema |
| 0002 | `users`, `user_roles`, `user_profiles`(enc), `consents`, `audit_log` | Consent has: purpose, notice version, granted_at, withdrawn_at. The audit log is append-only. |
| 0003 | `conversations.user_id` (nullable) | Links chats to accounts. Anonymous chats keep working. |
| 0004 | `test_catalogue`, `test_synonyms`, `units` | Includes LOINC and the `approved_for_scoring` flag |
| 0005 | `lab_reports`, `lab_results`, `lab_result_revisions` | Reports have: file key, SHA-256, MIME type, status. Results have: raw text, value, unit, printed range, printed flag, sample date, lab name, confidence, review state. Revisions keep the original and every user correction. Patient name is stored encrypted and used only to warn about a mismatch. |
| 0006 | `clinical_packs`, `interpretations` | Each interpretation stores the pack version. |
| 0007 | `knowledge_sources`, `knowledge_chunks` | Review status, licence, citation metadata. Vectors live in Chroma. |
| 0008 | `vital_scores`, `vital_score_components` | Immutable rows: method version, confidence, inputs snapshot |
| 0009 | `risk_flags` | Category, evidence (result ids, values, dates), rule version, limitations, follow-up |
| 0010 | `programs`, `program_enrollments`, `program_progress`, `reminders` | |
| 0011 | `user_memory` | Source message, created_by (user or assistant-proposed), confirmed_at |
| 0012 | `organizations`, `org_memberships`, `employer_sharing_consents`, `aggregate_reports` | |

Each revision has a downgrade and a migration test (upgrade, then downgrade, then upgrade, on SQLite).

---

## 6. Implementation sequence (one pull request each)

| PR | Content | Clinical input needed? |
|---|---|---|
| **1. Foundation** | SQLAlchemy and Alembic (0001–0003), config, accounts (password hashing, login, roles), consent ledger, audit log, field and file encryption, DB-backed sessions, CI workflow. Existing tests stay green. | No |
| **2. Lab ingestion** | Upload API and UI (20 MB, magic bytes, encrypted storage), PDF text and tables, OCR, HEIC, structured schema, catalogue with LOINC and synonyms, unit registry, printed-range parser, structural plausibility, confidence, review and correction UI | Structural parts: no. LOINC map and unit factors: review recommended. |
| **3. Safety layer** | Unified safety pipeline for chat and labs. Lab critical-value escalation uses *printed* critical flags now and pack thresholds once approved. | Thresholds: yes |
| **4. Knowledge and RAG** | Ingestion, chunking, embeddings, Chroma, citations, retrieval-confidence fallback, retrieval tests | Content: yes |
| **5. Interpretation and cards** | Engine with lab range → approved default → status; card renderer; trend data | Defaults, bands, card text: yes |
| **6. Vital Score** | Versioned engine, confidence, change explanations, history | Weights and domains: yes **[SPEC]** |
| **7. Risk engine** | 8 rule families, evidence storage | Rules: yes |
| **8. Programs** | Eligibility, enrolment, progress, reminders | Criteria: yes **[SPEC]** |
| **9. VITA** | Context pack, memory with view, edit and delete, tools, LLM provider abstraction, number-grounding output check, regression tests | No |
| **10. Dashboard** | The 10 UI sections, responsive, in the existing Bootstrap style | No |
| **11. Privacy and employer** | Erasure, export, consent withdrawal, k-anonymous aggregates, DPDP documentation | Minimum group size: policy decision |
| **12. Evaluation harness** | Extraction accuracy, safety red-team set, RAG retrieval metrics, reporting | Consented dataset needed |

PRs 1, 2, 9 and 10 can be built fully now. PRs 3 to 8 deliver a **working engine plus an empty or draft clinical pack**. They become user-visible only once clinicians approve the packs.

---

## 7. Technical risks

| # | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | The product specification is not available | The plan may diverge from it | Get the document before PR 1 is merged |
| R2 | There is no approved clinical content (ranges, bands, weights, rules, criteria) | Phases 3–6 cannot go live | The clinical-pack gate plus the sign-off register in section 8 |
| R3 | Indian lab reports vary widely: layouts, units (mg/dL vs mmol/L), multi-column tables, Hindi or regional text | The 98% field-accuracy target is at risk | Lab-specific layout parsers for the top labs, mandatory user review for low confidence, a consented evaluation set |
| R4 | No consented test set of real reports exists | The 98% accuracy target cannot be measured | Collect one under consent, or use synthetic reports for development only. **No accuracy claims until measured.** |
| R5 | A hosted vision LLM would receive full reports, including name and identifiers | DPDP cross-border transfer, privacy exposure | Local OCR first. Hosted model only with separate consent and redaction. |
| R6 | Heavy dependencies (PyTorch, Tesseract) | Too large for the Render free plan, slow builds | Optional extras, a separate worker image, a hosted embedding option |
| R7 | Ephemeral hosting and single-worker sessions | Data loss, cannot scale | PostgreSQL, object storage, DB sessions, job queue |
| R8 | Existing knowledge base is unreviewed and from non-Indian sources | Inconsistent advice | Flag it as legacy, review it, and route lab questions only to vetted content |
| R9 | **Regulatory status:** risk flags and scores derived from lab values may count as Software as a Medical Device under India's Medical Device Rules 2017 (CDSCO) | Possible regulatory obligations | Legal and regulatory review before launch. Wording stays non-diagnostic. |
| R10 | LLM output could invent numbers or booking confirmations | Patient harm | Tools are the only source of facts, plus a number-grounding check. Booking and consult return "unavailable" until a real service is connected. |
| R11 | Patient name on a report may not match the account holder (for example, a family member's report) | Wrong person's data in the score | Mismatch warning and a "whose report is this?" confirmation |
| R12 | No CI and a single commit of history | Regressions | Add a GitHub Actions workflow in PR 1 |

---

## 8. Clinical and product sign-off register (inputs needed)

None of these will be invented in code. Each one is a file in `preventvital/clinical/` with an approver field.

1. Canonical test list for v1 (which parameters), with LOINC codes, confirmed by a lab or clinical reviewer.
2. Unit conversions per analyte (for example, glucose mg/dL ↔ mmol/L).
3. Physiological plausibility limits per analyte.
4. Default reference ranges for use when the lab gives none, with age and sex adjustments.
5. Clinical bands (for example, HbA1c, lipid and eGFR categories), citing the guideline source (ICMR, RSSDI, ESI and others).
6. Critical values and the clinician review service-level target.
7. Vital Score: domains, parameter-to-domain map, weights, recency function, confidence formula, display rules **[SPEC]**.
8. Risk rules for the 8 categories, with follow-up text.
9. Program catalogue, eligibility criteria and progress milestones **[SPEC]**.
10. Explanation-card content per parameter.
11. The vetted knowledge corpus, with licences.
12. Employer minimum group size, and the DPDP notice and consent text (legal).

---

## 9. Assumptions

- A1. Python 3.10+ (tested on 3.13), and Flask is kept.
- A2. Anonymous chat stays available without an account. All new health-data features require an account and consent.
- A3. Ollama stays the default LLM, and hosted providers are opt-in through environment variables.
- A4. English is the first UI language. The `language preference` field is stored for later localisation.
- A5. `book_test` and `request_doctor_consult` are stubs that honestly report "not connected" until a partner API is specified.
- A6. Production uses PostgreSQL and S3-compatible storage. Development uses SQLite and a local encrypted directory.
