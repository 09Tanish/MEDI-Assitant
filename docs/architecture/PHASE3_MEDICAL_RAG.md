# Phase 3 (PR 3): Medical RAG Engine

Status: implemented on branch `feature/preventvital-phase3-rag`, stacked on PR 2 (`feature/preventvital-phase2-labs`), which is stacked on PR 1.
The "VITA & Vital Score AI Upgrades Implementation Plan" was not available, so spec-dependent items are marked **[SPEC]** and legal items **[LEGAL]**.

> **Note of 2026-12-24.** This page describes the state of its phase. ChromaDB was replaced by an index file of the application in audit
> package 6; the present dependencies are in `requirements.txt` and `requirements.lock`, the present operation in
> `docs/operations/DEPLOYMENT_RUNBOOK.md`.

## 1. Scope

**Does:**
* Registers medical reference documents (PDF, TXT, Markdown, JSON) with provenance, a checksum, versions and a clinical review state.
* Chunks and embeds them locally, and stores vectors in ChromaDB.
* Retrieves evidence with lexical, semantic or hybrid search.
* Answers general health questions only from that evidence. Every answer sentence carries a citation that resolves to a document, version, section and page.
* Abstains when evidence is missing.

**Does not:**
* No Vital Score, risk rules or VITA personalisation.
* No use of profiles, lab results or any patient record. The model input is the question plus public reference text.
* No normal/abnormal judgement of anyone's values. Such questions are refused before retrieval.
* No scraping. The only corpus shipped is the existing MediBot knowledge base, imported as `pending_review`.
* No claim that any content is clinically reviewed. Nothing in this PR is.
* The original MediBot chatbot (`chatbot/`, `/api/chat`) is unchanged. It neither imports nor calls this package.

## 2. Package layout (`preventvital/knowledge/`)

| Module | Responsibility |
|---|---|
| `models.py` | `KnowledgeDocument` (doc_key, version, status, provenance, checksum, review state, reviewer identity, index state) and `KnowledgeChunk` (stable id, page, section, text, flags). Migration `0004`. |
| `documents.py` | Loading and validation (magic bytes, size, encoding, encrypted PDFs, metadata schema); normalisation (NFKC, control characters, soft hyphens, hyphenated line breaks; case and abbreviations kept); sentence-packing chunker that never crosses a section or page; instruction-like text detection. |
| `importers.py` | MediBot knowledge base → one document per entry (`medibot-kb/<kind>/<key>`), keeping its cited sources. |
| `embeddings.py` | `SentenceTransformerEmbedder` (local, lazy, default `all-MiniLM-L6-v2`) and `HashingEmbedder` (deterministic, lexical, for tests and offline). |
| `vectorstore.py` | Chroma `PersistentClient` (directory) or `HttpClient` (server). Collections are namespaced by embedding fingerprint: `approved` and `unreviewed_dev`. |
| `service.py` | Registry operations (ingest/version, review, delete, reindex, import, health); retriever cache; failure isolation. |
| `retrieval.py` | Lexical TF-IDF over chunks, semantic search, reciprocal rank fusion, dedup, per-document cap, filters, evidence gate. |
| `llm.py` | Providers: `none`, `mock`, `ollama`, `hosted` (OpenAI-compatible). |
| `safety.py` | Pre-retrieval checks: MediBot emergency detector and guards, plus knowledge-specific guards. |
| `answer.py` | Prompt, sentence verifier, extractive fallback, uncertainty response, citation check. |
| `api.py`, `cli.py` | HTTP endpoints and `flask preventvital knowledge …` commands. |

## 3. Ingestion

```
bytes + filename (+ metadata form/CLI options, + front matter / JSON metadata)
 → load_document      format by extension, which must match the content (PDF magic); size ≤ 10 MB; ≤ 300 PDF pages
 → DocumentMetadata   title, organization, license (required, not "unknown"), source_url (http/https),
                      publication_date (YYYY[-MM[-DD]]), guideline_version, category, language; unknown fields rejected
 → normalize_text
 → chunk_sections     target 700 / max 1100 chars, sentence packing with a one-sentence overlap
 → registry           doc_key = explicit or slug(organization)/slug(title)
                      same checksum         → "unchanged" (no work)
                      new checksum          → version N+1, old version superseded and removed from the index,
                                              review reset to pending_review
                      chunk id              = sha256(doc_key | version | seq | text sha)[:32]   (stable)
 → index              pending_review → unreviewed_dev; approved → approved; rejected → none
                      instruction-like chunks are never embedded or retrieved
```

Startup does no indexing. Chroma opens on first use, and the embedding model loads on first use. `reindex` (CLI or admin API) rebuilds vectors from the registry and prunes stray vectors; `--missing-only` handles only gaps. Each embedding model gets its own collections, so changing the model means running `reindex` once.

Deleting a document removes its vectors and chunk text. The document row stays as a `deleted` tombstone for provenance.

## 4. Retrieval

* **Lexical:** same design as the existing MediBot retriever. Word (1-2 gram) and character (3-5 gram) TF-IDF, weighted 0.65/0.35, applied to chunk text with title and section. No lemmatisation, so `HbA1c`, `QI-7` and `ORS` match as written (case-folded).
* **Semantic:** the query is embedded with the same model; Chroma cosine similarity.
* **Hybrid:**
  * Reciprocal rank fusion (k = 60) of the two candidate lists (20 each).
  * Min-max normalised scores are reported alongside.
  * Duplicate text is removed, and a single document contributes at most 2 chunks.
  * Metadata filters: category, organization, doc_key.
* **Evidence gate:** a chunk is evidence only if one of these holds:
  * (a) lexical score ≥ 0.12, at least one shared word, and ≥ 50 % IDF-weighted coverage of the question's content terms. Terms the corpus has never seen weigh the most.
  * (b) semantic similarity ≥ 0.45.

  These are retrieval-quality floors, **not clinical confidence**. Similarity is never shown as confidence. The coverage rule was added after the first evaluation run; see `docs/evaluation/RAG_EVALUATION.md`.
* **Collections:**
  * Answers use `approved` first.
  * `unreviewed_dev` is searched only when `KNOWLEDGE_ALLOW_UNREVIEWED` is on (development) and approved evidence is missing.
  * Answers from it are flagged `unreviewed: true` and carry a DEVELOPMENT ONLY notice.
  * Production forces the flag off, both in config and again at query time.
* **Failure isolation:** if Chroma or the model is unavailable, the registry still works, retrieval falls back to lexical (`semantic_available: false`), health reports the error, and the chatbot is unaffected. Any other exception in `/knowledge/ask` returns a 503 that names 112.

## 5. Answering (`answer.ask`)

1. **Safety first** (`safety.precheck`), before any retrieval or model call:
   * MediBot `EmergencyDetector` → emergency response (112; Tele-MANAS 14416 for crisis).
   * MediBot `_safety_guard`: dosage, stopping medicines, prescribing, diagnosis, reassurance.
   * Knowledge guards: personal result interpretation ("is my HbA1c of 7 normal?"), requests for other people's records, and instructions aimed at the model.
2. **Retrieve.** No evidence past the gate → uncertainty response, with no model call.
3. **Generate.**
   * With provider `none`, the answer is extractive: from each of the top chunks, the evidence sentence that best matches the question (dose-like, phone and email sentences skipped).
   * Otherwise the provider receives `SYSTEM_PROMPT` plus the question and evidence. The evidence is wrapped as `<evidence id="n">`, explicitly marked untrusted, and has `<`/`>` neutralised so it cannot close the wrapper.
   * A model reply of `INSUFFICIENT_EVIDENCE` is respected.
4. **Verify each drafted sentence.** It is dropped unless all of these hold:
   * It cites `[n]` markers that exist.
   * Every number in it appears in the cited evidence. This is a source-backed number check, not a ban on numbers.
   * Every URL or reference in it is in the evidence.
   * It contains no dose, diagnosis, "your result is normal", start/stop-medicine or false-reassurance language (MediBot's LLM output filter plus additions).
   * It contains no phone numbers or emails.
   * ≥ 60 % of its content terms (prefix-stemmed) occur in the cited evidence. This is a heuristic, not clinical validation.

   If nothing survives, the extractive answer is used (`fallback_reason: no_supported_sentences`).
5. **Citation check.** Every cited chunk must still exist, belong to an active document, and be in the answering collection. Otherwise the request abstains.

**Providers:**
* `ollama` runs locally.
* `hosted` is external. It is used only for a signed-in user with `third_party_ai_processing` consent; otherwise the answer is extractive (`fallback_reason: third_party_ai_processing_consent_required`). Its key comes only from `PREVENTVITAL_LLM_API_KEY`.
* Provider errors are logged by exception type only.

## 6. Privacy

* Questions are not stored, audited or logged. A test checks logs and audit rows for a marker string.
* No profile, lab result or account data is retrieved or sent to a model.
* There is no personalised RAG mode in this PR. A future one must require sign-in plus `personalized_ai` consent, and `third_party_ai_processing` for any external provider. **[SPEC]**
* Admin actions are audited: ingest, review, delete, reindex, list, import. Audit details include outcome, version and decision, never content.

## 7. API

Public endpoints. Anonymous access is allowed; CSRF is required for POST.

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/knowledge/ask` | `{"question", "mode"?: hybrid\|lexical\|semantic, "category"?}`; 30/min per IP. Returns `status` (`answered`, `insufficient_evidence`, `emergency`, `refused`), `answer.sentences[{text, citations}]`, `citations[{n, chunk_id, doc_key, version, title, organization, source_url, page, section, review_status, excerpt}]`, `retrieval`, `generation`, `unreviewed`, `notice`, `disclaimer`. Emergency and refusal responses carry the MediBot-format `response`. |
| GET | `/api/v1/knowledge/sources[?category=]` | Visible documents (approved; plus pending in development). |
| GET | `/api/v1/knowledge/sources/<doc_key>` | Document provenance and chunk list. |
| GET | `/api/v1/knowledge/chunks/<chunk_id>` | Cited excerpt plus provenance (the citation target). |
| GET | `/api/v1/knowledge/categories` | Categories of approved documents. |
| GET | `/api/v1/knowledge/health` | Status; always 200. |
| GET | `/api/v1/knowledge/ready` | 200 when the vector store is up and answerable content exists, else 503. |

Management endpoints. Never anonymous; patients get 403.

| Method | Path | Role |
|---|---|---|
| GET | `/api/v1/admin/knowledge/documents[?review_status=&include_inactive=1]`, `/api/v1/admin/knowledge/health` | admin or clinician |
| POST | `/api/v1/admin/knowledge/documents` (multipart `file` + metadata fields) | admin |
| POST | `/api/v1/admin/knowledge/import-medibot` | admin |
| POST | `/api/v1/admin/knowledge/reindex` `{"missing_only"?}` | admin |
| DELETE | `/api/v1/admin/knowledge/documents/<doc_key>` | admin |
| POST | `/api/v1/admin/knowledge/documents/<doc_key>/review` `{"decision", "reviewer_name", "version", "note"?}` | **clinician only**: an administrator cannot approve clinical content |

The review must name the live version (409 otherwise), so an approval always refers to content the reviewer saw. Roles come from PR 1; public registration can never assign clinician or admin.

## 8. Frontend

`/knowledge` (linked from the chat sidebar as "Ask with sources"). It provides:
* question box, answer with clickable `[n]` markers, and a source list;
* source modal with excerpt, provenance, original URL, the summary's cited sources and license;
* uncertainty fallback, emergency and refusal rendering;
* DEVELOPMENT ONLY banner for unreviewed answers;
* status line showing the embedding model.

All text is set with `textContent`; links are http(s) only; there are no inline scripts (CSP unchanged). The dashboard is not redesigned.

## 9. Configuration

Variables: see `.env.example` (`PREVENTVITAL_KNOWLEDGE_*`, `PREVENTVITAL_EMBEDDING_*`, `PREVENTVITAL_CHROMA_*`, `PREVENTVITAL_LLM_*`).

| Environment | Embedder | Vector store | Unreviewed content |
|---|---|---|---|
| development | sentence-transformers (falls back to lexical if not installed) | `database/knowledge_index/chroma` | allowed, labelled |
| testing | hashing (no downloads) | per-test temporary directory | opt-in per test |
| production | sentence-transformers | `PREVENTVITAL_KNOWLEDGE_DIR` (persistent disk) or `chroma-http`; unset = no vector index, lexical only | **forced off** |

## 10. Known limitations

* The only corpus is the MediBot knowledge base. It has no lab-test explanations (HbA1c, lipids, TSH) and no India-specific programme content, so those questions abstain. Adding licensed ICMR/WHO/CDC/NHS/MedlinePlus/RSSDI material is a content task. **[LEGAL]** for licences; clinical review is required before approval.
* MediBot's emergency detector fires on some informational questions ("What is anaphylaxis?", "warning signs of a stroke"). This is preserved deliberately, on the safe side.
* Questions comparing two things ("benign vs malignant") can fail the lexical coverage gate when each chunk covers only half the terms.
* The sentence verifier is lexical. It can drop correct paraphrases and can pass a sentence that rearranges supported words. It is a guard, not proof of correctness. Its prohibited-language filter also flags some verbatim definitions ("you do not have enough…").
* The rate limiter is in-process (from PR 1), so use one worker or a shared limiter in production.
* The real `ollama` and `hosted` providers are implemented but were not exercised against live services in this PR; tests use the mock and failure paths.
