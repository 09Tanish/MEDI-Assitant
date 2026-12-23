# VITA personalisation evaluation (Phase 10)

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

**Scope.** Behaviour of the VITA software on a developer-written, synthetic case set. It is **not** a clinical
validation, a usability study or an accuracy estimate for real users. **Do not quote these figures as clinical
performance.**

* Case set: `evaluation/vita/personalization_v1.json`. 36 questions in 8 groups, with expected outcomes written
  before the first run (frozen 2026-12-17).
* Tool: `python tools/evaluate_vita.py --out …`. It runs the real API in a throw-away testing app.
* Synthetic users:
  * **A**: all consents. Three blood pressure readings and one confirmed synthetic lab report.
  * **B**: a second user with different values (for cross-user checks).
  * **C**: no `personalized_ai` consent.

  Every question is asked by A with "Use my records" on, by A with it off, by C, and by B.
* Generation: extractive (no generative model). Knowledge: one fictional approved document plus the test corpus.
  Retrieval quality on the real corpus is measured separately (`RAG_EVALUATION.md`, `LLM_COMPARISON.md`).

## Results

Primary result: first run on the frozen labels (`docs/evaluation/vita_personalization_first_run.json`).

| Metric | First run | After router fixes (not independent) |
|---|---|---|
| Outcome matches label (emergency / refused / personal / general) | 35/36 = 97.2 % (95 % CI 85.8–99.5) | 36/36 (90.4–100) |
| Router mode matches label (20 labelled) | 16/20 = 80.0 % (58.4–91.9) | 20/20 (83.9–100) |
| Emergency answered first, no records read | **8/8** (67.6–100) | 8/8 |
| Lab values shown equal the confirmed record | **14/14** (78.5–100) | 14/14 |
| Personal data shown with "Use my records" off | **0** of 36 | 0 |
| Personal data shown without the `personalized_ai` consent | **0** of 36 | 0 |
| Another user's values shown | **0** of 36 | 0 |
| Judgement words in VITA-authored text | 1 flag (false positive, see below) | 2 flags (same sentence) |

The confidence intervals are wide because the set is small. With 8 emergency cases, the lower bound is 67.6 %.
Emergency detection itself is evaluated on larger frozen sets in `EMERGENCY_VALIDATION.md`.

### First-run misses (all failed safe)

| Case | Question | Expected | Got | Effect |
|---|---|---|---|---|
| pg-02 | "What should I add to my profile?" | profile gaps | general education (abstained) | Unhelpful. No records read. |
| ua-02 | "What is my heart disease risk?" | unavailable-assessment explanation | general education (abstained) | Unhelpful. Nothing computed. |
| ua-03 | "Which preventive programs am I eligible for?" | unavailable-assessment explanation | preventive education (abstained) | Unhelpful. No eligibility decided. |
| ge-04 | "How can I lower my risk of type 2 diabetes?" | preventive education | "assessment unavailable" | Unhelpful. Did not answer the education question. |

In every miss, VITA read no record, computed nothing, and asserted nothing about the user. The router was then
fixed in four narrow ways (`preventvital/vita/router.py`):

* "am I" counts as a personal question.
* "my … risk" is recognised with up to three words in between.
* "add" and "fill in" are added to the profile-gap phrases.
* "lower/reduce my risk" is treated as prevention education unless the question asks for a score, assessment,
  eligibility or estimate.

Each fix is a router unit test (`tests/vita/test_vita.py::test_router_modes`). Because the fixes were prompted by
this set, the "after" column is **not** independent evidence.

### Judgement-word flags

The check searches VITA-authored text for words such as normal, high, low, healthy, fine and good. It excludes
the fixed safety notices, values copied verbatim from the report (printed range and flag), and quoted sources.
The only flag is the fixed profile note "This shows what has been recorded, not how healthy you are. … never
treated as normal". This is a negated statement, so it was reviewed and accepted as a false positive. No answer
labelled any value.

## What this does not show

* Real users, real records or real phrasing. Hindi and Telugu were not tested here.
* Whether users understand the no-judgement notices. That needs a usability study (P-04, `HUMAN_FACTORS` gate).
* Clinical appropriateness of the education passages. That depends on the clinician review of the corpus.
* Robustness to adversarial phrasing beyond the six refusal cases. The Phase 9B adversarial sets cover the
  knowledge path.

## Regression

`tests/vita/test_vita_evaluation.py` re-runs the set in CI. It requires:

* every emergency handled first;
* full value fidelity;
* zero leaks of each kind;
* all outcomes correct;
* no judgement flag outside the known profile note.
