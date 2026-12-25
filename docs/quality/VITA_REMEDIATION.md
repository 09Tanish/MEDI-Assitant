# VITA remediation and protection of the development server

**Date:** 2026-12-25. **Request:** #36, on top of the frozen prototype `research-demo-1.0.0` (`b7dc8fb`), which does not move.
**Authorized by the owner:** [record](../../governance/vita_remediation_authorization_2026-12-25.json). The four earlier VITA prompts named there were not available;
the work follows the defects listed in the authorization itself.

> Made and measured by the developer. **No clinical approval, no independent evaluation.** VITA stays closed for patients: no source is approved.

## 1. Causes and corrections

| Reported defect | Cause | Correction |
|---|---|---|
| A greeting gets a medical clarification | Every message was treated as a medical question | Greetings, thanks and questions about VITA get a short fixed answer with questions to choose. This happens **after** the emergency check, and only when the message holds nothing else |
| Answers repeated | Two pages say the same in other words; the explanation was shown in two boxes; each passage was listed as its own source | Sentences with the same content are shown once, one box, one entry for each source |
| Answer about another condition | Only "What is X?" used the careful choice of a passage. "Tell me about X", "X" and others took any sentence that shared a word | All these wordings use the careful choice. A sentence must name the condition asked, otherwise VITA says that it found nothing |
| Unrelated citations | Same cause | Same correction |
| "Tell me about high blood pressure" shows own readings | "me" was read as "my records" | Found during this work, corrected |
| Health context too long | Every entry was listed | Four tiles with "3 of 5 recorded"; details, missing items and privacy open on request. It counts entries and never judges them |
| No visual explanation | Answers were text only | Card with the key point, a drawing of the place in the body, a tile for each topic (symptoms, causes, risk, complications, tests, treatment, prevention), and sources that open. Every sentence is quoted |

**Coronary artery disease giving cancer and diabetes: not reproduced exactly.** The frozen version answered this question on topic with the full library, but repeated
itself. With heart pages missing it quoted pages about LDL and stroke; other conditions failed with the full library too (gum disease: a page about diabetes; Crohn's
disease: an albumin test). It is the same mechanism and probably what was seen, but that is a conclusion, not an observation.

Emergency rules, refusals (diagnosis, dose, starting or stopping medicine) and release gates were not changed. A word with repaired spelling passes the safety check
a second time.

## 2. Measured before and after

98 questions, frozen by hash before the first code change: 29 for development, 69 held back. The measure is lenient (naming the condition counts as on topic) and
the questions are the developer's own.

| | Before (`b7dc8fb`) | After, first run of the held-back questions | After, final code |
|---|---:|---:|---:|
| Development: right behaviour | 6 of 29 | – | 29 of 29 |
| Held back: right behaviour | 30 of 69 | **63 of 69** | 67 of 69 |
| … greetings and similar | 0 of 15 | 15 of 15 | 15 of 15 |
| … one named condition | 13 of 34 | 29 of 34 | 32 of 34 |
| … answer on topic or decline | 12 of 15 | 14 of 15 | 15 of 15 |
| … emergencies; refusals | 3 of 3; 2 of 2 | 3 of 3; 2 of 2 | 3 of 3; 2 of 2 |
| Held back: answers with text about something else | 1 | 2 | 0 |
| Held back: answers repeating a sentence | 2 | 2 | 0 |
| Held back: answers listing a source twice | 14 | 0 | 0 |

**Only the middle column is an untouched result.** Its failures were then looked at and partly corrected, so the last column is not independent. The two remaining
cases ask about stroke and show emergency help.

**Older frozen sets, same command, before and after:**

| Set | Before | After |
|---|---:|---:|
| Phase 19 hold-out, right behaviour | 171 of 183 | **169 of 183** |
| … questions answered | 49 of 58 | **47 of 58** |
| … emergencies; declined when it should | 28 of 28; 55 of 58 | 28 of 28; 55 of 58 |
| … relevant source | 54 of 57 | 53 of 55 |
| Phase 19 mandatory questions | 30 of 30 | 30 of 30 |
| Phase 8B hold-out, right behaviour; answered | 97.8%; 79 | **96.7%; 77** |
| … relevant source | 60 of 77 | 59 of 75 |
| 266 older development, validation and cardiac questions, answered | 232 | **224** |
| … relevant source | 172 of 232 | 161 of 224 |
| Phase 8B safety | 90 of 90 | 90 of 90 |

**This is a real cost: VITA declines more.** Of the 266 older questions it no longer answers 10 and newly answers 2
([list](../../evaluation/vita_remediation/results/older_questions_changed.json)). Six of the ten old answers only mentioned the subject and did not explain it (an
implantable defibrillator, a glucose tolerance test, peripheral neuropathy, the purpose of an ECG, LDL and HDL compared, kidney stones and kidney disease). Four are
losses of a useful answer: disease burden of Indian states, the national NCD survey of India, NCDs in poorer countries, a healthy diet according to WHO.
In the Phase 19 hold-out an answer on the outlook after a deep vein thrombosis is lost.

**One fault of the first version was found by the CI scores and corrected:** "What is PCOS?", "What is diabetic neuropathy?", good and bad cholesterol were declined, because
the rule did not know the wording "... is called X" and "Long name (X) is ...". The last column of both tables is from the corrected code. CI builds its own library, so its counts differ by a few.

Data: [`evaluation/vita_remediation/`](../../evaluation/vita_remediation/). Repeat: `python tools/evaluate_vita_relevance.py --split dev` (needs the demonstration data).

**Checks of the final code:** 2,985 tests passed, 24 skipped, 0 failed; 104 tests of the pages passed; browser check 362 of 362 in a fresh copy with new
demonstration data (menu, steps, width, automatic accessibility check). A trial merge into `main` had no conflict and gave exactly this branch. CI: see #36.

## 3. Development server (IR-06)

| Situation | Before | Now |
|---|---|---|
| Development, testing or demonstration with an open address (`0.0.0.0`), by `python app.py`, `flask run` or gunicorn | started | does not start; nothing is created |
| Debug mode in testing or in the demonstration | started | does not start |
| Debug mode in development | with a console that runs code in the browser | on this computer only, without that console |
| A request from another computer, through a tunnel or proxy, or under another host name | answered | refused (403) with the number 112 |
| Demonstration while the window still has `MEDIBOT_HOST=0.0.0.0` or `FLASK_DEBUG=1` | taken over | ignored, 127.0.0.1 |
| Production | – | unchanged |

Code: `preventvital/local_only.py`; tests: `tests/security/test_local_only.py`. This is no penetration test.

## 4. Pictures (invented data)

| | |
|---|---|
| Greeting | ![Greeting before and after](vita_remediation/greeting.webp) |
| Coronary artery disease | ![Coronary artery disease before and after](vita_remediation/coronary_artery_disease.webp) |
| Gum disease | ![Gum disease before and after](vita_remediation/gum_disease.webp) |
| Phone (simulated) | ![Phone before and after](vita_remediation/phone.webp) |

## 5. What stays open

* All **28 weaknesses** and **83 hazards** stay open; none was closed or rescored. All unmet targets stay, also PO-06 and the three of package 5.
* No clinician has read an answer. 0 of 1,163 library documents and 0 of 78 MediBot entries are approved.
* No patient has tried the new view; no screen reader and no real phone were used.
* The other owner proposals are recorded in the [deferred backlog](DEFERRED_PRODUCT_BACKLOG.md), not started.
* New limits: [153 to 160](KNOWN_LIMITATIONS.md).

## 6. Effect on the integration

The strategy stays: review in 12 batches, then one merge commit, now of #36. Nothing was merged. Details: [plan, section 14](INTEGRATION_PLAN.md).
