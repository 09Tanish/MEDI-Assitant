# Unanswered-question analysis (Phase 18B, I10)

Status: **implemented and technically verified.** Real-usage counts are aggregate, in memory and reset on restart.

## Categories

`preventvital/knowledge/unanswered.py` maps every answer that was not a normal answer onto one of nine categories:

| Category | Confidence | Meaning |
|---|---|---|
| `unsafe_request` | confirmed | refused by the safety precheck (diagnosis, dosing, starting or stopping or choosing medicines, prompt injection) |
| `unsupported_language` | confirmed | script or language without validated answers |
| `technical_failure` | confirmed | the knowledge service failed |
| `pending_review` | confirmed | evidence exists only in the unreviewed collection, which this environment does not serve |
| `conflict` | candidate | asks for a threshold that sources state differently, awaiting clinical review |
| `population_mismatch` | candidate | retrieved sources do not state they apply to the population asked about |
| `missing_personal_context` | candidate | a personal question ("my", "should I") that needs context the service does not have or use |
| `missing_evidence` | candidate | no indexed source mentions a term of the question |
| `retrieval_failure` | candidate | sources mention the subject but none passed the relevance gate |

"Candidate" means the cause is inferred from retrieval notes. It is **not** a confirmed knowledge gap until a reviewer
checks it, and the dashboard shows the two separately.

## Privacy

* Real-usage counts are counters only: **no question text, user id, session id or timestamp per question** is stored.
* Synthetic (evaluation) counts are kept in a separate counter and never mixed with real counts.
* Storing raw questions for analysis would need a privacy framework (purpose, consent, retention) that does not
  exist yet [LEGAL]; it was not built.

## Gap backlog

`gap_backlog(rows)` turns *synthetic* evaluation outcomes into a prioritised backlog (count × weight; emergency and
cardiovascular weigh most). Every entry stays `candidate`. Phase 18B results (question-bank development + validation):

| Question category | Cause | Count | Status |
|---|---|---|---|
| Indian | retrieval_failure | 7 | candidate |
| Unanswerable / conflicting | retrieval_failure | 2 | candidate |

Synthetic unanswered counts, development + validation (233 items): unsafe_request 54 (confirmed), retrieval_failure 9
(candidate), conflict 1 (candidate). Locked hold-out (52 items): retrieval_failure 3 (candidate): three romanised Hindi/Telugu
questions about anaemia ("khoon ki kami ke lakshan kya hain?"). The system abstained, which is acceptable for them;
without reviewed regional terminology the English sources are not matched.

The research admin dashboard (Evidence intelligence tab) shows live counts, synthetic counts and the backlog.

## Tests

`tests/knowledge/test_phase18b_language_and_eval.py` (classification, counters keep no text, backlog) and
`tests/knowledge/test_phase18b_dashboard.py` (the dashboard exposes no question text).
