# Performance backlog

Open performance work found after the audit. Nothing here is authorized. An entry stays until its acceptance is measured.

## PO-06: import of the library with the search model (P3, effort M, open)

**Deferred by the repository owner on 2026-12-24** when the other corrections were authorized.

| Measured on 2026-12-24 | Result |
|---|---|
| `knowledge import-corpus` without the search model | 13 seconds |
| The same with the search model, SQLite, 4 busy CPU cores | stopped by the developer after 19 minutes, not finished |
| Progress shown | none |
| Other requests during the import | the SQLite database stays locked until the end |
| First question after an import, while the word index was built | one report page failed twice, then took about 20 seconds |

Production loads the index before it takes requests and uses PostgreSQL, so the last two rows were seen in development only.

**Acceptance:** progress is shown; other requests are answered during the import; no failed request at the first question.

**Measured by the developer on 2026-12-28 (AI-03), SQLite, 21,534 passages, one shared machine with 4 cores** ([data](../evaluation/ai03_import.json)): progress is shown; every write of another
request during the import succeeded, the longest waited 3.8 seconds; the first eight questions after a start were all answered in less than 0.7 seconds. The import takes 19.8 minutes with the model, or 51 seconds
with vectors made before. **The entry stays** until somebody else has checked it, also with PostgreSQL. How to import: [KNOWLEDGE_IMPORT.md](../operations/KNOWLEDGE_IMPORT.md).

**Before AI-03:** import before the server starts, or without the search model as in the demonstration instructions.

Source: `FINAL_POST_OPTIMIZATION_EVALUATION.md`, section 7.
