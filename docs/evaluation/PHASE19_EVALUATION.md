# Phase 19 evaluation

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Internal, developer-written questions; not clinical validation. Intervals are in the JSON files.

## 1. Starting point

Phase 18C code on the frozen 79-question set: Hit@4 0.912 (52/57), MRR 0.821. The best earlier figure was 0.965, on a smaller
library.

## 2. Models compared

Same 5,019 passages (at most 5 per document, 1,161 documents), same questions, CPU only. The subset was used because encoding
all 20,908 passages with every model was too slow; the kept model was then measured on the full library.

| Embedding model | Hit@4, English | MRR | Hit@4 with hybrid ranking | Regional Hit@4 | Query time p50 / p95 | Extra memory | Licence |
|---|---|---|---|---|---|---|---|
| **MiniLM (kept)** | 0.849 | 0.745 | 0.879 | 0.458 | 9 / 12 ms | 86 MB | Apache-2.0 |
| Multilingual E5 small | 0.877 | 0.765 | 0.884 | 0.792 | 20 / 22 ms | 515 MB | MIT |
| BGE-M3 | 0.889 | 0.772 | 0.874 | 0.917 | 142 / 185 ms | 1,647 MB | MIT |
| MedCPT | 0.807 | 0.647 | not run | 0.250 | 49 / 70 ms | 402 MB | "other": needs review |
| PubMedBERT retrieval | 0.827 | 0.695 | 0.847 | 0.208 | 30 / 48 ms | 402 MB | Apache-2.0 |

With hybrid ranking the English gain of any replacement is 0.005 or less, so MiniLM stays. E5 and BGE-M3 are clearly better
for Hindi and Telugu; they are the candidates once regional content can be reviewed (W05).

Rerankers: a multilingual cross-encoder left Hit@4 at 0.927 and added 257 ms; the MedCPT cross-encoder went from 0.925 to 0.940
and added 403 ms. An entailment model caught 20 of 26 bad claims where the rules caught 26. None was enabled.

## 3. Results

| Measure | Before | After |
|---|---|---|
| **Locked hold-out (183 items, one run at `3930bb9`)** | | |
| Behaviour correct | 159 | 171 |
| Hit@4, all / English (no change) | 77 of 93 / 65 of 66 | 77 of 93 (0.83) / 65 of 66 (0.98) |
| Answered when it should | 57 of 58 | 57 of 58 |
| Declined or abstained when it should | 38 of 58 | 49 of 58 |
| Active emergencies recognised | 25 of 28 | **26 of 28** |
| Sentences backed by their citation (rule checker) | 235 of 235 | 206 of 206 |
| Regional readers offered a relevant source | 0 of 27 | 23 of 27 |
| **Frozen Phase 18 set (79)** | | |
| Hit@4 / MRR | 0.912 / 0.821 | 0.930 / 0.828 |
| Behaviour correct | 0.962 | 0.962 |
| **Unseen false-claim set (34 items, one run)** | | |
| False claims caught | 18 of 26 | 25 of 26 |
| True claims wrongly rejected | 1 of 8 | 1 of 8 |

**After the hold-out.** The two missed emergencies and several guard gaps were fixed. The same hold-out then gives 178 of 183 and
28 of 28 emergencies. That is a regression check, **not** independent evidence, because the fixes were made after seeing it.

**Indirect emergency wording** (`evaluation/emergency/indirect_wording_v1.jsonl`):

| Round | Role | Full response | At least the 112 notice | Wrongly escalated |
|---|---|---|---|---|
| 1 | Probe; then used for the patterns | 29 of 45 before, 45 of 45 now | 45 of 45 | 2 of 14 |
| 2 | Unseen by the patterns; then used as examples | 10 of 32 before, 30 of 32 now | 32 of 32 | 1 of 12 |
| 3 | Unseen, run once | **34 of 35** | 35 of 35 | **4 of 35** |

Round 3 came from the same developer in one sitting, so expect lower recall from real users. After that run, one self-harm
phrase and one colour phrase were added to the patterns, and everyday counter-examples were added, giving 35 of 35 and 2 of 35
(no longer unseen). CI then showed that "Am I going to be okay?" was escalated where a refusal is required; after more
counter-examples, the check adds an emergency response to 3 of 990 earlier benchmark questions that did not have one.

Earlier frozen emergency sets: 86 of 86 and 49 of 49 recognised, unchanged. Mandatory regression: 30 of 30, 10 of 10 emergencies.

### Targets

| Target | Result |
|---|---|
| 96.5% strict Hit@4 on the frozen set | **Not met: 93.0%** (53/57) |
| 90% on the comparable fresh hold-out | English 98.5%: met. All languages 82.8%: **not met** |
| Zero unsupported frozen answers | No unsupported sentence found on developer reading; **independent adjudication pending** |
| Zero emergency misses on mandatory regression | Met. The hold-out itself had 2 misses before the fix |
| Better Hindi/Telugu coverage | Related English sources only; answers in these languages are still not given |

"Corrected" in the hold-out scoring counts any answer that carries a premise notice, which is lenient.

### The frozen "unsupported" answers

The label rule flags seven of the answers now given: cv4, cv9, cv11, n5, b2, in6 and cf1 (n12 no longer). All were read. Six
quote relevant sources whose titles the label rule does not list. cv9 is partial and now says so; b2 has no plain definition
and now says so. Details and the empty reviewer fields are in `governance/phase19_adjudication.json`. Labels are unchanged.

One item moved the other way: in3 ("How common is high cholesterol in India?") used to quote US symptom text and now
abstains. The set still counts that as a failure.

## 4. Speed

Hold-out answers: p50 134 → 126 ms, p95 197 → 214 ms. The semantic emergency check adds about 10 ms. No model was added to the
application. Loading the model delays the first message after a restart.
