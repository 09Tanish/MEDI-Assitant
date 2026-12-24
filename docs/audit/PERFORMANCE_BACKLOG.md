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

**Until then:** import before the server starts, or without the search model as in the demonstration instructions.

Source: `FINAL_POST_OPTIMIZATION_EVALUATION.md`, section 7.
