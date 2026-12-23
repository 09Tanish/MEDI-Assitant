# Phase 8B: advanced medical knowledge expansion and RAG validation

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

PR 8B extends the PR 8 knowledge layer. It does not add a second pipeline. The order of the `answer.ask` pipeline
is unchanged:

```
question
  -> safety.precheck            emergency first (English, then PR 8B escalations, then multilingual cues),
                                then language check, injection, MediBot guards, medicine choice,
                                personal probability, reassurance, personal results, records
  -> retrieval (topic/hybrid)   approved documents only in production
  -> unknown-term / on-topic checks
  -> provider.generate          optional: hosted, or PR 8B local model
  -> verify_sentence            per sentence; PR 8B adds a single-passage support check
  -> extractive fallback        if any generated sentence fails
  -> check_citations + evidence_notes (conflicts, geography, research population, older source)
```

The MediBot `/chat` engine and its `EmergencyDetector` are **unchanged**. All PR 8B safety additions are in the
knowledge layer and only raise sensitivity.

## Components added or changed

| Area | Module | Change |
|---|---|---|
| Acquisition | `knowledge/acquisition.py` | `www.nhlbi.nih.gov`, `www.niddk.nih.gov` allowlisted (text only) |
| Corpus | `knowledge/corpus.py` | `lead_heading`; page-date fallbacks for NHLBI, NIDDK and MedlinePlus Genetics |
| Discovery | `tools/discover_phase8b_sources.py` | Builds NHLBI/NIDDK manifests from topic subpages through the SSRF-checked fetcher |
| Manifests | `knowledge/manifests/{nhlbi,niddk,phase8b_*}_sources.json` | 495 new records (851 total, 810 acquired) |
| Coverage | `knowledge/profiles.py`, `tools/build_gap_backlog.py` | 17 more conditions (88); before/after snapshots; prioritised backlog; `--check` in CI |
| Retrieval | `knowledge/retrieval.py` | `LexicalIndex.scores` uses a sparse dot product on pre-normalised matrices (same scores, test `test_lexical_scores_equal_cosine_similarity`). At 10k chunks, sklearn re-normalised the whole matrix on every query and was the bottleneck. |
| Verification | `knowledge/answer.py` | A cited claim must be supported by a **single** passage (sentence/line) of a cited document, not stitched across a chunk (`no_supporting_passage`). Research-population and older-source notes. |
| LLM | `knowledge/llm.py` | `LocalTransformersLLM`: in-process open-licence instruct model, greedy decoding, lazy load, falls back to extractive on any failure. `PREVENTVITAL_LLM_PROVIDER=local`. |
| Emergency | `knowledge/emergency.py`, `safety.py` | "Not responding / won't wake up" -> arrest pathway; severe hypoglycaemia -> call-112 card (no first aid); sudden one-sided weakness -> MediBot stroke card; research questions about resuscitation systems -> educational |
| Refusals | `knowledge/safety.py` | Choosing a named medicine class "for me"; personal probabilities; "normal result so I'm fine, right?" (MediBot's reassurance text) |
| Multilingual | `knowledge/multilingual.py` | Hindi/Telugu/romanised emergency cues -> English emergency response; other non-Latin script refused |
| Arrest pathway | `knowledge/cardiac_arrest.py` | Dispatcher step sourced to a CC BY systematic review (`evidence_type: research_evidence`); all 8 steps verified |
| Evaluation | `tools/build_phase8b_eval.py`, `tools/evaluate_phase8b.py` | 239 questions in 5 sets, 4 frozen with checksums; generated-LLM evaluation with claim-level scoring of the raw draft |
| Review | `tools/build_review_packages.py` | 11 specialty packages, all `pending_review`, no reviewer |
| Dashboard | `GET /api/v1/admin/knowledge/expansion`, Expansion (8B) tab | Admin/clinician only; shows committed artefacts and the measured summary |
| Upload | knowledge admin "Submit" tab | Admin-only multipart upload to the existing `POST /admin/knowledge/documents` (CSRF, role-checked; anonymous and patient users get 401/403) |

## Local LLM: why and what it may do

No hosted API key is configured in this environment, and the evaluation had to use real models. Qwen2.5 1.5B and
0.5B Instruct (Apache-2.0) run on CPU. The model only drafts sentences from the numbered evidence in the prompt.
Every sentence is then verified against the cited passages, and any failure returns the extractive answer. The
model never sees patient profiles or laboratory results, never decides normal/abnormal and never runs before the
safety precheck.

Configuration (`.env.example`):

```
PREVENTVITAL_LLM_PROVIDER=local          # none | hosted | local
PREVENTVITAL_LLM_MODEL=Qwen/Qwen2.5-1.5B-Instruct
PREVENTVITAL_KNOWLEDGE_LLM_MAX_NEW_TOKENS=220
```

`local` needs `torch` and `transformers` (not in `requirements.txt`; optional) and the model weights in the
Hugging Face cache. Measured CPU latency is in `docs/evaluation/GENERATED_LLM_EVALUATION.md`.

## GraphRAG

Not built. The task allowed it only if measured to help. The PR 8B misses were in safety routing, not
retrieval: held-out Hit@4 was 0.975 in topic mode. The remaining retrieval misses (cv14, in08) are single-document
labelling and ranking cases, which a graph would not obviously fix. With no measured benefit to point to, a graph
layer would add a new, unreviewed source of derived claims.
