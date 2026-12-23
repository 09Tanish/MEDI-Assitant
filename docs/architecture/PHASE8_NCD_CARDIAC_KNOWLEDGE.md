# Phase 8 — NCD and cardiac knowledge intelligence

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

**Status:** implemented on `feature/preventvital-phase8-ncd-cardiac-knowledge` (stacked on PR 7). Content is **pending clinical review**; nothing is approved. No clinical rule, risk calculator or threshold was added or activated.

## 1. What PR 8 adds to the PR 3 knowledge stack

| Layer | PR 3 (unchanged) | PR 8 addition |
|---|---|---|
| Sources | Upload / MediBot KB import | Evidence register (356 manifest records), controlled acquisition, 316-document corpus in the repository |
| Registry | `knowledge_documents`, `knowledge_chunks` (versioned, review state) | `knowledge_sources`, `knowledge_claims`, `knowledge_ingestion_errors` (migration 0009) |
| Index | ChromaDB `approved` / `unreviewed_dev`, MiniLM embeddings | Topic, population, geography, date and content-kind metadata per chunk |
| Retrieval | lexical (BM25-style TF-IDF), semantic, hybrid RRF | `topic` mode: abbreviation expansion, comparison decomposition, topic/confusion/population reranking, per-doc cap (now the default) |
| Answers | Extractive or LLM draft, per-sentence verification, abstention | Unit, negation and population checks; subject and unknown-term abstention; evidence notes (disagreement, geography, population); topic notices |
| Safety | MediBot emergency detector and guards before retrieval | Emergency classifier (active / preparedness / educational), fixed adult cardiac arrest pathway, educational emergency banner |
| UI | `/knowledge` Q&A | Topic navigation with coverage and provenance, diagrams, `/knowledge/admin` dashboard |

MediBot (`/`, `/chat`) is untouched and still needs no account.

## 2. Data flow

```
knowledge/manifests/*.json ──(knowledge acquire: allowlist, SSRF checks, limits, safe parsing)──▶ knowledge/corpus/<category>/*.json
        │                                                                                         │ checksums → acquisition_log.json
        └──(sync_register)──▶ knowledge_sources                                                   │
                                                          (import-corpus: check no approval keys) ▼
                                     knowledge_documents v1 pending_review ──▶ chunks ──▶ Chroma `unreviewed_dev`
                                                          clinician approves exact version ──▶ Chroma `approved`
question ──▶ safety.precheck ──(active/preparedness arrest)──▶ fixed pathway (no retrieval)
                 │ ok (+ educational context)
                 ▼
          topic retrieval ──▶ subject / unknown-term checks ──▶ extractive answer ──▶ verify_sentence ──▶ citations + notes
```

## 3. Components

* `knowledge/acquisition.py` — URL validation (https, allowlist, no credentials/ports/IP literals, private-address DNS refusal), manual redirects (≤3), 5 MiB / 25 s limits, HTML extraction with boilerplate and reference-marker removal, injection flagging.
* `knowledge/corpus.py` — `SourceRecord` schema (rejects approval fields), per-method acquirers (MedlinePlus topics, HTML pages, PMC JATS for CC BY articles, WHO original summaries, PubMed metadata), `verify_corpus`.
* `knowledge/corpus_import.py` — register sync, claims sync, incremental import into the PR 3 service, ingestion error records, status counts.
* `knowledge/terminology.py` — ~100 abbreviations (ambiguous ones keep every meaning), topic and population patterns, confusion pairs, comparison decomposition.
* `knowledge/retrieval.py` — `topic` mode on top of the PR 3 hybrid retriever.
* `knowledge/emergency.py`, `knowledge/cardiac_arrest.py`, `knowledge/safety.py` — see `docs/research/CARDIAC_ARREST_SAFETY.md`.
* `knowledge/answer.py` — verification extensions, subject checks, evidence notes, topic notices.
* `knowledge/profiles.py` — 71 condition profiles × 40 dimensions, 71 biomarker profiles × 12 fields, coverage matrix (measured from headings, never filled in).
* `knowledge/api.py` — public topics endpoints; admin/clinician read endpoints; clinician claim review; admin import, manifest dry-run and URL candidates (not fetched).
* `knowledge/cli.py` — `acquire`, `verify-sources`, `import-corpus`, `corpus-status`, `coverage`, `evaluate-ncd`, and `search --mode topic`.
* Frontend — `templates/knowledge.html` + `static/js/knowledge.js` (topic navigation, provenance, notes; similarity scores are never shown), `templates/knowledge_admin.html` + `static/js/knowledge_admin.js`, `static/diagrams/*.svg`.

## 4. API (all under `/api/v1`)

| Endpoint | Access |
|---|---|
| `GET /knowledge/topics`, `GET /knowledge/topics/<condition_id>` | public |
| `GET /admin/knowledge/{corpus,register,coverage,duplicates,errors,gaps,claims,evaluation}`, `GET /admin/knowledge/profiles/<kind>/<id>` | admin or clinician |
| `POST /admin/knowledge/claims/<key>/review` | clinician only (statement hash required; 409 if changed) |
| `POST /admin/knowledge/corpus/import`, `POST /admin/knowledge/manifests/validate`, `POST /admin/knowledge/source-candidates` | admin only |

## 5. Configuration

`KNOWLEDGE_DEFAULT_MODE` (`topic` by default; `hybrid`, `lexical`, `semantic`). Production still refuses `KNOWLEDGE_ALLOW_UNREVIEWED`. The acquisition allowlist is code (`ALLOWED_HOSTS`) and must match the deployment's egress policy. No new secrets.

## 6. Measured results

See `docs/evaluation/NCD_CARDIAC_RAG_EVALUATION.md`. Held-out (92 questions): topic-mode behaviour accuracy 0.989, Hit@4 0.988, emergency sensitivity 5/5; emergency set 25/25 with no false positives.

## 7. Limitations and dependencies

* All content pending clinical review; the arrest pathway is verified against MedlinePlus only (AHA/ILCOR/IRC texts not obtainable under licence). [CLINICAL] [LEGAL]
* Corpus is mostly US patient education; Indian programme documents are blocked. [LEGAL]
* Coverage matrix: 509 complete, 56 partial, 2,275 missing of 2,840 cells.
* GraphRAG not implemented (no measured benefit). No LLM was evaluated.
* [SPEC] VITA specification not provided.
