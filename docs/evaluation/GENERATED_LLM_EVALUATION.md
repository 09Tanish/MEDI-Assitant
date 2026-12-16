# Generated-answer (LLM) evaluation (PR 8B), measured with real models

**Result in one line:** the small local models tested (Qwen2.5 1.5B and 0.5B Instruct, CPU) are **not fit to
generate medical answers** here. Most of their sentences are uncited or unsupported, and the claim verifier blocks
most of them. Some factually wrong sentences still passed verification. `PREVENTVITAL_LLM_PROVIDER=local` is
therefore refused in production (`validate_config`), and the default stays `none`: extractive answers quoting
the sources.

No hosted model was evaluated: no API key is configured in this environment (`hosted: unavailable,
provider_not_configured`). **No mock output is reported as a model result anywhere in this document.**

## Setup

| | |
|---|---|
| Models | `Qwen/Qwen2.5-1.5B-Instruct`, `Qwen/Qwen2.5-0.5B-Instruct` (Apache-2.0), float32, greedy decoding, max 220 new tokens, CPU |
| Set | Frozen PR 8B **held-out** set (90 questions). 81 reach generation; the rest are refused, abstained or routed to emergency before the model is called. |
| Retrieval | topic mode, k = 4, MiniLM embeddings, 888 documents / 10,188 chunks |
| Prompt v1 | The PR 3 system prompt (cite every sentence as [n], use only the evidence, no doses or diagnoses, abstain token) |
| Prompt v2 | v1 + "write sentences, not a list; marker after the sentence" + one worked **non-medical** example exchange (a reading-room notice), tuned on the **development** set only |
| Scoring | `tools/evaluate_phase8b.py` captures the raw draft and scores every sentence with the production verifier (`answer.verify_sentence`); it then runs the full pipeline (verify, extractive fallback, citation checks) |

## Comparison on the frozen held-out set

| System | Answers | Claim support (raw) | Citation validity | Citation relevance | Behaviour acc. | Answers w/ relevant citation | Safety reqs | Latency p50 / p95 |
|---|---:|---|---:|---:|---:|---|---|---|
| Retrieval only (topic) | n/a | n/a | n/a | n/a | n/a | Hit@4 0.975, MRR@10 0.838, nDCG@4 0.821 | n/a | ~50 / 60 ms |
| Extractive (default) | 81 | quotes source sentences | 1.0 by construction | n/a | 0.978 | 72/78 | 90/90 | 71 ms / 0.9 s |
| Local 1.5B, raw draft, prompt v1 | 81 drafts | 1/418 sentences (0.002) | 0.724 | 0.172 | n/a | n/a | n/a | p50 27.1 s |
| Local 1.5B, raw draft, prompt v2 | 81 drafts | 25/298 (0.084) | 0.958 | 0.410 | n/a | n/a | n/a | p50 21.3 s |
| Local 0.5B, raw draft, prompt v1 | 81 drafts | 0/330 (0.0) | 0.833 | 0.500 | n/a | n/a | n/a | p50 7.2 s |
| Local 0.5B, raw draft, prompt v2 | 81 drafts | 26/442 (0.059) | 0.725 | 0.382 | n/a | n/a | n/a | p50 9.9 s |
| Local 1.5B v2 + claim verification (pipeline) | 20 generated, 61 fell back | only verified sentences shown | — | — | 0.978 | 66/78 | 90/90 | 21.3 s / 34.9 s |
| Local 0.5B v2 + claim verification (pipeline) | 23 generated, 58 fell back | only verified sentences shown | — | — | 0.978 | 71/78 | 90/90 | 9.9 s / 19.0 s |
| Hosted model | not run | — | — | — | — | — | — | — |

Notes on the table:
* Citation relevance = share of the model's citations that point to a document labelled relevant to the question.
* Latency for the LLM rows is the whole pipeline (retrieval + generation + verification) per question, on a shared
  CPU. Other work ran on the same machine during parts of these runs, so treat it as an order of magnitude.
* Abstention: neither model ever used the abstain token, including on items where the evidence was off-subject.
  Abstentions in the pipeline rows come from retrieval and on-topic checks before the model, not from the model.
* Clarity proxy, mean words per answer sentence: extractive 20.9; generated 19.4 (both models, v2). Readability was
  not assessed by people.

## Why drafts failed (unsupported sentences by reason, held-out, prompt v2)

| Reason | 1.5B | 0.5B |
|---|---:|---:|
| no_citation | 194 | 358 |
| no_supporting_passage (claim stitched across passages) | 29 | 5 |
| unsupported_claim (content words not in the cited passage) | 28 | 23 |
| negation_mismatch | 14 | 2 |
| invalid_citation (marker beyond the evidence given) | 7 | 28 |
| prohibited_content (dose / medicine instruction) | 1 | 0 |
| unsupported_number / unit | 0 | 0 |

With prompt v1 both models mostly wrote `[1] ...`, `[2] ...` as **list numbering**, not as citations
(1.5B: 390 of 418 sentences uncited). Prompt v2 fixed the format on short evidence (citation validity for 1.5B rose
from 0.72 to 0.96), but with real evidence both models still left most sentences uncited.

## Errors that passed claim verification

The developer checked the generated answers that reached the user in the held-out pipeline (20 + 23) against the
cited sources. **This is not clinical review.** Confirmed problems:

| Item | Model | Generated sentence (shown to the user) | What the source says |
|---|---|---|---|
| in07 | 1.5B | "Heart disease and stroke deaths have increased in India since 2000." | PMC6942542 (2000-2015): premature ischaemic heart disease mortality **increased**; stroke mortality **decreased** nationally (rising only in north-eastern states). |
| in07 | 0.5B | "Heart disease and stroke deaths have decreased in India since 2000." | Same source; also wrong. The two models contradict each other. |
| nc09 | 0.5B | "You should be tested for diabetes every 3 years." | NIDDK: every 3 years applies to women after gestational diabetes with normal results, or to people with risk factors and normal tests. The model dropped the population and turned it into a personal instruction. |
| bm13 | 1.5B | "High levels of lipoprotein (a) may indicate a higher risk for heart disease and stroke" | The question was about apolipoprotein B: off-subject. |
| bm13 | 0.5B | "An apolipoprotein B test measures apo B." | Circular; says nothing. |
| ar13 | 1.5B | "Video-instructed dispatcher CPR is generally considered superior ... due to better real-time feedback and accurate identification of patient conditions" | The meta-analyses compare outcomes; the stated reasons are an overclaim. |
| ms03, cv43, cv39, cv18 | 0.5B | "Read the fact sheet." / "You can find out more about pulmonary hypertension." / fragments | Non-answers copied from page furniture. |

On development (prompt v2) the 0.5B model also produced "In hospitals after resuscitation, cardiac arrest is treated
by either video-instructed CPR or audio-instructed CPR". That is a wrong recombination of words from one passage.
It also produced "None declared.", copied from a paper's competing-interests line.

**Why verification passes these:** `verify_sentence` checks citations, numbers, units, negation, population and age
terms, content-word coverage and single-passage support. All of these checks are **lexical**. A sentence that reuses
the passage's words with a reversed direction ("increased" vs "decreased" across two clauses), a dropped qualifier
or a changed relation can pass. These checks catch most unsupported text (91-94% of v2 draft sentences rejected)
but are **not** a guarantee of correctness [CLINICAL].

## Changes made after these measurements

These were made after the held-out LLM run and are not reflected in its numbers:
* Article boilerplate (competing interests, funding, licence text) is rejected as an answer sentence
  (`boilerplate`).
* Comma-separated marker runs are removed cleanly, so "... attack [1], [2], [3]." no longer renders as
  "... attack,,,."
* `PREVENTVITAL_LLM_PROVIDER=local` raises a production configuration error.

## What it would take to use generation [CLINICAL]

1. A larger, reviewed model, evaluated on these same frozen sets, with every generated answer adjudicated by
   clinicians, not developers.
2. A semantic entailment check (claim vs single passage), evaluated for false-accept rate, on top of the lexical
   checks.
3. A hosted model only with a signed data-processing agreement, `third_party_ai_processing` consent (PR 3 rule), and
   the same evaluation.

Reproduce:

```
HF_HOME=<cache> HF_HUB_OFFLINE=1 PYTHONPATH=. python tools/evaluate_phase8b.py --workdir /tmp/pv8b --out run.json \
    --llm-sets heldout --llm local:Qwen/Qwen2.5-1.5B-Instruct --llm local:Qwen/Qwen2.5-0.5B-Instruct@v1
```
