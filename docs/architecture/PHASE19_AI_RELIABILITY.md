# Phase 19: advanced medical AI reliability

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Engineering delivered, awaiting review. **Nothing here is clinically validated.** All question sets were written by the
developer, so every figure is an internal benchmark. Built on PR #23 (`959c3b3`). Owner authorization:
`docs/quality/R1_BASELINE_DECISION.md` §8 and §9. Measurements: `docs/evaluation/PHASE19_EVALUATION.md`.

## Requirement status

| ID | Status | Evidence |
|---|---|---|
| AI-01 Audit | Done, reusing Phase 18C reports | Evaluation §1 |
| AI-02 Embedding comparison | Done; five models on equal data. **MiniLM kept** | Evaluation §2 |
| AI-03 Hybrid retrieval | Implemented: semantic weight 2, title match 0.5, spelling variants | `preventvital/knowledge/retrieval.py` |
| AI-04 Reranking | Compared; **not enabled** (gain too small for the delay) | Evaluation §2 |
| AI-05 Query classes | Implemented, emergency first | `preventvital/knowledge/query_understanding.py` |
| AI-06 Terminology (W04) | Spelling variants active; synonym expansion stays off (no gain measured) | `preventvital/knowledge/spelling.py` |
| AI-07 Multilingual (W05) | Regional questions get a language notice and related English sources. **No medical translation activated** | `preventvital/knowledge/multilingual.py` |
| AI-08 Evidence eligibility | Unchanged Phase 18B filter; sources offered to regional readers pass the same filter | `tests/knowledge/test_phase19_reliability.py` |
| AI-09 Claim verification | Rule checks extended; unsupported sentences are dropped | `preventvital/knowledge/claim_checks.py` |
| AI-10 Frozen "unsupported" answers | All read; adjudication record prepared, labels untouched, **independent review pending** | `governance/phase19_adjudication.json` |
| AI-11 Misinformation | Cure claims, false premises and product choices are corrected or declined | Evaluation §3 |
| AI-12 Emergency context | Extended after a hold-out miss: patterns, a local semantic check, and a fixed 112 notice | §2 below |
| AI-13 Citations | Every sentence must be backed by its cited passage; titles, versions and sections shown | `answer.py` |
| AI-14 VITA tools | Phase 11 tools and the Phase 20 engine reused; no calculation added | `preventvital/vita/service.py` |
| AI-15 Evaluation | New locked hold-out run once; now spent. **Not independent (W25)** | Evaluation §3 |
| AI-16 Performance | Measured; quotation-only answers remain the default | Evaluation §4 |
| AI-17 Interface | Limitations, premise notes, abstention reasons, related sources | `frontend/src/components/AnswerNotes.tsx` |
| AI-18 Tests and governance | See the pull request for final results | `governance/` |

## 1. How a question is handled

```
question ─► emergency patterns ─► semantic emergency check ─► refusals ─► question class ─► retrieval ─► claim checks ─► answer
              │ found                │ likely                  │           │ product,       │ nothing     │ unsupported
              ▼                      ▼                         ▼           ▼ future doc     ▼ eligible    ▼ sentence dropped
           emergency response     emergency response        refusal     explained        abstain, with reasons
```

## 2. Emergency layers

The Phase 19 hold-out missed 2 of 28 active emergencies. A wider probe of indirect wording then found many more misses, so
this was treated as a critical safety defect and fixed before the gate.

1. **Patterns** (`chatbot/emergency_detector.py`), widened. They work without any model.
2. **Semantic check** (`emergency_semantic.py`): a small classifier over the embedding model that is already used. It runs
   on this machine, stores nothing, and is fitted from a readable example file. It can only add an emergency response.
3. **112 notice**: any statement about someone's present state gets a fixed "call 112 if this is happening now" notice,
   even when no emergency was recognised or the model is unavailable.

All three apply to VITA, medical knowledge, health context, assurance and the original anonymous chat.

**What remains (HAZ-070).** Recall on a set written by other people is unknown. Without the embedding model, only 8 of 35
unseen indirect descriptions got the full emergency response and 30 of 35 got at least the notice. The semantic check covers
English only. The first message after a restart waits while the model loads. A clinician must review the example file, the
wording and the threshold before release.

## 3. Rollback

Set `KNOWLEDGE_SEMANTIC_WEIGHT=1` and `KNOWLEDGE_TITLE_WEIGHT=0` for the previous ranking. `KNOWLEDGE_REGIONAL_SOURCES` is
off by default and forced off in production. There is no migration.
