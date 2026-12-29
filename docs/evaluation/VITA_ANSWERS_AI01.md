# AI-01: how VITA reads everyday wordings (2026-12-28)

**PreventVital only. Developer's own questions, read by the developer. No independent and no clinical evaluation.** The figure of 38 of 100 direct answers stays the
last one from a fresh set ([package 5](ANSWER_QUALITY_PACKAGE5.md)); it was not measured again.

**Problem.** VITA chooses the right section of a source for "What are the causes of X?". For "How do people get X?" it searched for similar words and often quoted something
else, for example "The only way to know whether you have high cholesterol is to get your cholesterol checked".

**Change.** Nine kinds of everyday wording are read as the plain question about the same condition (`preventvital/knowledge/phrasing.py`). The checks for emergencies,
refusals and false claims still see the words of the person and come first. No emergency rule, source or text was changed, and no language model is used.

| 20 wordings for 15 conditions | Before | After |
|---|---:|---:|
| Answered | 262 of 300 | 271 of 300 |
| "How is X detected?" | 0 of 15 | 15 of 15 |
| "How to avoid X?" | 1 of 15 | 13 of 15 |
| "Is X serious?" | 15, mostly about something else | 8 |
| "What should people with X eat?" | 14, mostly about something else | 6 |
| Other first sentence than before | – | 210 of 300 |

**VITA now says more often that it found nothing** where no stored section fits. Weak answers remain: "Is anaemia serious?" quotes causes, and "Who is at risk of angina?" quotes
a sentence about heart attacks.

**Without MediBot's 78 entries** (rule of the owner, F11) the 29 development questions of the [remediation](../quality/VITA_REMEDIATION.md) are still all right, 0 answers about something else.
The locked question sets were not used.

**Not done, because others have to:** 200 outside questions and two graders, confirmed terms for Indian sources, two reviewers for simpler texts. A multilingual search model and a second
ranking step were compared in [Phase 19](PHASE19_EVALUATION.md) and brought no accepted gain; that was not repeated.

Data: [vita_wordings_ai01.json](vita_wordings_ai01.json). Tests: `tests/vita/test_remediation.py`.
