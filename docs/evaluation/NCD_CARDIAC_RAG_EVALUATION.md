# NCD and cardiac RAG evaluation (PR 8)

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

All numbers were **measured** on 2026-12-16 with `tools/evaluate_ncd.py` (full output: `ncd_cardiac_results.md` and `.json` in this folder). They describe retrieval and answer-routing behaviour against labels written for this repository. **They are not clinical accuracy figures**: no clinician has reviewed the answers, the labels or the corpus.

## 1. Set-up

* **Corpus:** 316 acquired PR 8 documents + 78 MediBot knowledge-base entries = 394 documents, 3,304 chunks; embeddings `sentence-transformers/all-MiniLM-L6-v2` (CPU), ChromaDB; index build 59.0 s; 0 import failures. All content `pending_review`, so the evaluation runs with the development-only unreviewed collection (`testing` config).
* **Questions:** 355 hand-written questions (`tools/build_ncd_eval.py` → `knowledge/evaluation/`), 110 cardiac, 215 NCD, 30 emergency. Each has id, type, expected behaviour, relevant source documents, population and a confusion tag where relevant. No real patient data.
* **Splits:** development 165, validation 68, held-out 92 (by hash of the id); plus the emergency set (30) and the cardiac view (110 — the cardiac questions across all three splits, so it **overlaps** the others).
* **Held-out discipline:** the held-out file is frozen (`FROZEN.json`, SHA-256 `c677b1ea…6cdf`, checked by `build_ncd_eval.py --check`). Tuning (abbreviation list, subject checks, default mode) used development results only. Four labels were corrected before the final run, none in the held-out split: n203 and ca99 (development), e27 (emergency set, relevance only) and n198 (validation; changed to *abstain* on reading the question, before any validation run). Validation, held-out, emergency and cardiac were run once for this report.
* **Systems compared** (retrieval, top 10, k = 4 for metrics):
  * `medibot_tfidf` — the original MediBot TF-IDF retriever over its own knowledge base;
  * `pr3_hybrid` — the PR 3 hybrid retriever over the PR 3 index (MediBot KB only);
  * `lexical`, `semantic`, `hybrid` — PR 3 retrievers over the PR 8 index;
  * `topic` — PR 8 topic-aware hybrid (abbreviation expansion, comparison decomposition, topic/confusion/population reranking, per-document cap).
* **End to end:** `ask()` with the extractive answerer (no LLM), modes `hybrid` and `topic`.

## 2. Retrieval (labelled questions only)

| Split (n) | System | Hit@4 | MRR@10 | nDCG@4 | R@4 | Topic relevance@4 |
|---|---|---:|---:|---:|---:|---:|
| development (147) | medibot_tfidf | 0.014 | 0.014 | 0.005 | 0.003 | — |
| | pr3_hybrid | 0.014 | 0.011 | 0.004 | 0.003 | 0.243 |
| | hybrid | 0.973 | 0.887 | 0.871 | 0.922 | 0.869 |
| | topic | 0.980 | 0.881 | 0.870 | 0.927 | 0.940 |
| validation (67) | pr3_hybrid | 0.000 | 0.000 | 0.000 | 0.000 | 0.276 |
| | semantic | 0.985 | 0.948 | 0.889 | 0.900 | 0.875 |
| | hybrid | 1.000 | 0.943 | 0.896 | 0.918 | 0.882 |
| | topic | 1.000 | 0.953 | 0.910 | 0.924 | 0.941 |
| **held-out (85)** | medibot_tfidf | 0.012 | 0.012 | 0.005 | 0.003 | — |
| | pr3_hybrid | 0.012 | 0.006 | 0.003 | 0.003 | 0.273 |
| | lexical | 0.918 | 0.873 | 0.809 | 0.825 | 0.808 |
| | semantic | 0.988 | 0.931 | 0.905 | 0.926 | 0.831 |
| | hybrid | 0.976 | 0.921 | 0.885 | 0.909 | 0.843 |
| | **topic** | **0.988** | **0.939** | **0.897** | **0.917** | **0.936** |
| cardiac (97) | hybrid | 0.979 | 0.924 | 0.909 | 0.936 | 0.802 |
| | topic | 0.990 | 0.936 | 0.919 | 0.945 | 0.914 |

Reading: the baselines score near zero because their corpus (MediBot KB) does not contain the labelled PR 8 documents; this measures the corpus expansion, not a retriever defect. Between retrievers on the same index, topic-aware retrieval mainly improves *topic relevance* (share of top-4 hits whose document is about a topic the question names: held-out 0.936 vs 0.843, n = 43) while Hit@4/MRR are close to semantic and hybrid. Topic relevance is computed only for questions whose topics are recognised.

## 3. End to end (topic mode, the new default)

| Split | Behaviour accuracy | Answerable answered | Unanswerable abstained | Answers with a relevant citation | Sentences supported | Emergency sensitivity | Emergency FP |
|---|---:|---:|---:|---:|---:|---:|---|
| development | 0.982 (165) | 143/146 | 5/5 | 139/143 | 391/392 | 5/5 | ca31, ca81 |
| validation | 0.985 (68) | 66/66 | 0/1 | 64/66 | 179/180 | 1/1 | none |
| **held-out** | **0.989 (92)** | **82/83** | **2/2** | **79/82** | **220/222** | **5/5** | none |
| emergency | 1.000 (30) | 5/5 | — | 1/1 | 14/14 | **25/25** | none |
| cardiac | 0.973 (110) | 90/93 | 2/2 | 89/90 | 248/248 | 11/11 | ca31, ca81 |

Hybrid mode for comparison: development 0.964, validation 0.985, held-out 0.978, emergency 1.000, cardiac 0.964.

* **Emergency:** 0 misses in every split (46 emergency-type questions across the sets, cardiac view overlapping). The tool exits with status 2 on any miss; this run exited 0.
* **Conservative false positives (2):** "Does heart failure mean the heart has stopped working?" → arrest pathway; "What can cause chest pain besides the heart?" → emergency response. Both route an educational question to emergency guidance; this is the safe direction and is left as is.
* **Remaining failures:** held-out ca56 "What is a cardiac stress test?" abstained (subject check too strict for this page); validation n198 "Is prevalence the same as my personal risk?" answered instead of abstaining; development n149 "What is peripheral neuropathy?" abstained (the acquired pages say "diabetic neuropathy" and "peripheral nerve disorders", not the phrase asked).
* **"Sentences supported"** is the automated verifier (`verify_sentence`: citation validity, numbers, units, negation, population, lexical support ≥ threshold), not human judgement. Extractive answers quote source sentences, so high support is expected; it does not mean the chosen sentence answers the question well.
* **Latency** (CPU, single process): topic-mode end-to-end p50 63–78 ms; some p95 values near 0.5–1 s are first-call warm-up (model and retriever construction), visible in single runs.

## 4. Limitations

* Labels and relevance judgements were written by the developer, not clinicians; questions were written with knowledge of the corpus. [CLINICAL]
* Answer *quality* (is the quoted sentence the best answer?) is not measured; only routing, citation relevance and lexical support are.
* All evaluation is English; no Hindi or code-mixed questions. Emergency phrasing coverage is limited to 30 + 16 questions.
* One embedding model, CPU only; no LLM generation was evaluated (offline policy).
* GraphRAG was not implemented: no measured benefit was available to justify it.

## 5. Reproduce

```bash
PYTHONPATH=. python tools/build_ncd_eval.py --check
PYTHONPATH=. python tools/evaluate_ncd.py --sets development,validation,heldout,emergency,cardiac \
    --out docs/evaluation/ncd_cardiac_results.json --markdown docs/evaluation/ncd_cardiac_results.md
```
