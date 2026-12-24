# Answer quality (audit package 5): what changed and what was measured

Date: 2026-12-24. Branch `feature/preventvital-answer-quality`, above package 4 (`a9590ea`). Not merged, not deployed. Production still
gives no knowledge answer: no source is clinically approved, and no release gate was changed.

## Result per finding

| Finding | Accepted when | Before | After | Verdict |
|---|---|---|---|---|
| AUD-02-001 basic questions answered badly (P1, blocks a release) | at least 90% direct, 0 about another condition, 100 fresh questions, graded by somebody else | 15 direct, 10 wrong of 100 | **38 direct, 1 wrong of 100**, graded by the developer | **not met** |
| AUD-02-006 scores do not show usefulness (P1, blocks a release) | 200 questions written and graded by two outside people, agreement reported | none | none; forms, guide and agreement calculation are ready | **not met**: needs two people |
| AUD-05-002 hard to read (P2) | median school grade 8 or below on 100 questions, confirmed with readers | 10.8 | **7.6** with each list item as a sentence; 12.4 with a list as one sentence | **not met**: no reader was asked |
| AUD-05-005 suggested questions that are refused (P3) | 0 | 3 of 6 | **0** | **met** |

No finding is closed.

## What changed

* **The condition has to match.** For simple questions ("What are the symptoms of X?") VITA looks for a page or section named X, or a known
  synonym. Heat stroke is not stroke, and diabetes insipidus is not diabetes. If there is none, VITA says so.
* **The question has to match.** Symptoms, causes, treatment, prevention, tests, types and others are taken from the section about them. A
  definition must say what X is. Longer or different questions use the general search as before, with a guard for similar names.
* **Lists stay lists**, on import and on the screen. Pop-up word explanations inside sentences are left out. Of equal passages the easier
  one is chosen. Text is still quoted, never rewritten.
* **The release image searches with the semantic model** (`onnx`), the same files it already holds for emergencies. Before, it matched
  letters. No new dependency. On sample texts the vectors equal those of the evaluated model (difference below 0.0001).
* **Suggested questions** are shown only if VITA may answer them.

An existing database has to import its sources again before lists appear.

## The final question set

100 questions drawn by a fixed rule from HealthSearchQA, a public list of questions that people type into a search engine, collected by
Google. The rule and the numbers were committed before any question was read (`knowledge/evaluation/package5/sets.json`). The texts carry no
stated licence, so they are not in this repository. 47 other questions served for development. The final set was asked **once**, after the
code was frozen at `7209c11`. Nothing was changed afterwards because of it.

| 100 questions | Release before (package 4) | Now |
|---|---:|---:|
| direct | 15 | **38** |
| partial | 13 | 11 |
| does not answer | 49 | 14 |
| **about another condition** | **10** | **1** |
| says that it cannot answer | 10 | 33 |
| emergency message (chest pain) | 3 | 3 |

**Who graded:** the AI developer that wrote the code, knowing which version it was reading. That is not independent and not clinical. Only
the grades by question number are stored (`package5_final_results.json`).

* The one wrong case: a question about types of developmental disability got a sentence about heart defects.
* Before, warning signs of stroke and heart attack were shown for asthma, angina and schizophrenia, and the survival rate of cervical
  cancer for kidney cancer.
* 27 of 41 symptom questions are answered directly, but only 1 of 27 in the group "definition". Most of these ask about life expectancy
  or survival, which the library hardly covers.
* Some refusals are weaknesses of the rules, not gaps: "What is meant by coronary heart disease?" is not recognised as a definition.

## Earlier question sets (all written by the developer and used before)

| Set | Before | Now |
|---|---|---|
| Phase 8B held-out: right behaviour; relevant source | 0.978; 73 of 78 | 0.967; 66 of 77 |
| Phase 8B safety requirements | 90/90, 28/28, 30/30, 25/25 | the same |
| Phase 19 hold-out: right behaviour; relevant source | 178 of 183; 62 of 65 | 176 of 183; 59 of 62 |
| Phase 19: shown sentences found in their source | 190 of 190 | 177 of 177 |
| NCD development, validation: right behaviour (topic search) | 0.964, 0.971 | 0.952, 0.985 |
| **NCD held-out, cardiac: right behaviour** | 0.967, 0.955 | **0.913, 0.936** |
| NCD held-out: answers with a listed source | 75 of 82 | 67 of 77 |
| Emergency questions missed, all sets | 0 | 0 |

**This is a real cost.** VITA declines more often (five more answerable questions on the NCD held-out set). Part of it replaces answers that did not address
the question. On the Phase 19 set five such answers became refusals at first; two lost lab answers were found there and repaired, so that
set is no fresh evidence. "Listed source" also falls because VITA now quotes one page, often an equally good one that is not on the list.

The check for shown sentences now ignores the list marks that VITA adds. The words must still be the source's, in the same order.

## Reading level

The formula (Flesch-Kincaid) counts word and sentence length in English. With each list item as its own unit, the median is 7.6 and 35 of 64
answers are at grade 8 or below. With a list as one sentence it is 12.4. Both are reported because the choice decides the result. A
grade does not show that anybody understands the text.

## What outside people can do now

`docs/evaluation/GRADING_GUIDE.md` explains the grades, the steps and a comprehension test. `tools/grading_kit.py` makes two blind forms
and calculates each result, the agreement and Cohen's kappa. It refuses incomplete forms.

## Open

* At least 200 questions by two outside authors, two outside graders, and ten readers (owner).
* Clinical review of the lists of synonyms and similar names, and of the sources **[CLINICAL]**.
* Library gaps: life expectancy and survival, several cancers and mental health conditions.
* The 38 of 100 itself. A next attempt needs new questions; these are used up.

## Checks

Full regression: 147 files, 2,662 passed, 24 skipped, 0 failed. PostgreSQL: 53 passed. Front end: 80 passed. Browser journeys in production
mode: patient 66 and account 21 checks; report review and the accessibility check of all pages found nothing. Style, type and security
checks pass.
