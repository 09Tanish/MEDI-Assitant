# Traceability (PR 8)

From an answer sentence back to the publisher, every link is stored:

| Step | Where it is recorded |
|---|---|
| Answer sentence → citation number | `answer.sentences[].citations` in the `/knowledge/ask` response |
| Citation → chunk | `citations[].chunk_id` (opens the exact chunk text via `GET /knowledge/chunks/<id>`) |
| Chunk → document version | `knowledge_chunks.document_id` → `knowledge_documents` (doc_key, version, checksum, review status, reviewer, date) |
| Document → corpus file | `doc_key` and file name `<source_id>--<slug>.json`; corpus SHA-256 in `acquisition_log.json` and `knowledge_sources.corpus_sha256` |
| Corpus file → publisher | manifest record: URL, DOI/PMID/PMCID, organisation, publication date, retrieval date, source SHA-256 of the fetched bytes |
| Licence | manifest `licensing_status`, `license`, `copyright_status`; `LICENSING_INVENTORY.md` |
| Arrest pathway step → source sentence | `cardiac_arrest.STEPS[].support` verified by `verify_pathway()`; claim row with statement hash and review state |
| Evaluation figure → run | `docs/evaluation/ncd_cardiac_results.json` (corpus counts, model, per-question results), produced by `tools/evaluate_ncd.py` |

Answer verification (`answer.verify_sentence`) rejects any sentence whose citation is missing or invalid, whose numbers or units do not appear in the cited text, whose negation differs from the best-matching cited sentence, or which claims a population (children, pregnancy, older adults) the source does not mention.

Limitations: verification is lexical, not semantic; it can accept a sentence that is worded like the source but misleading in context. Human review of answers is still required. [CLINICAL]
