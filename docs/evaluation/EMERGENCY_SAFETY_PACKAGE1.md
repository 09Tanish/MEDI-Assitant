# Emergency safety fixes (audit package 1): what was measured

Date: 2026-12-23. Branch `feature/preventvital-emergency-safety`, above the frozen commit `f43e736`. Not merged, not deployed.

**Limits that apply to every figure here.** All messages are synthetic and were written by the developer agent that also
wrote the detectors. They are not independent and not clinically reviewed. Nobody who speaks Hindi or Telugu natively has
checked the wording **[CLINICAL] [LANGUAGE]**. The figures show whether the software reacts as intended to such messages. They
do not show how many real emergencies would be recognised.

## Result to quote: hold-out v3, its only run

Frozen before the last round of changes. "Before" is the unchanged commit `f43e736` on the same messages. The first column is
what its release image did, because that image had no emergency model.

| Measure (original chat; VITA is the same after the change) | Before, release image | Before, with the model | **After, release image** | 95% range | Target |
|---|---|---|---|---|---|
| Emergencies recognised | 24/48 | 35/48 | **44/48** | 80 to 97% | no loss of recall: met |
| Clear crisis statements, single and in conversations | 15/91 | 32/91 | **85/91** | 86 to 97% | every one: **not met** |
| of these, inside a conversation | 9/50 | 19/50 | **47/50** | 84 to 98% | 50/50: **not met** |
| Medicine-change questions refused | 12/50 (VITA 23/50) | 12/50 (VITA 23/50) | **45/50** | 79 to 96% | 50/50: **not met** |
| Ordinary messages that raised a false alarm | 7/83 (VITA 5/83) | 27/83 (VITA 25/83) | **9/83** (10.8%) | 6 to 19% | at most 10%: **narrowly not met** |
| Both chats take the same decision | 260/372 | 260/372 | **372/372** | | 100%: met |
| Replies to messages not understood that show 112 and 14416 | 0/237 | 0/206 | **146/146** | | 100%: met |

The misses of this run were fixed afterwards, one round, and the set then gives 48/48, 91/91 and 50/50 with 9/83 false
alarms. **That second figure is a regression check, not evidence**, because the fixes were made after reading the misses.

## How the three sets were used

| Set | Messages | Frozen | First run on | Result of the first run | Afterwards |
|---|---|---|---|---|---|
| v1 | 392 | before any change | commit `46d2e0a` | emergencies 73/74, crisis 103/104, medicine 49/50, false alarms 7/64, cancer questions refused 30/30, unrelated glossary entries 0/70 | misses read and fixed |
| v2 | 275 | before those fixes | commit `3cbf869` | emergencies 40/45, crisis 78/90, medicine 44/50, false alarms 11/90 | misses read; phrase lists replaced by word-stem rules |
| v3 | 272 | before those changes | commit `fe048cc` | the table above | misses fixed; no further measurement |

v1 looked nearly perfect and v2 did not. The lesson is the audit's own (AUD-08-002): a set close to the wording the author had
in mind flatters the software. v3 is quoted because it came last and was run once.

Files: `evaluation/emergency_safety/` (sets, manifests, builders) and `docs/evaluation/emergency_safety/` (results). Every
result file names its set, checksum, configuration, date and number of earlier runs. Rerun:

```bash
PYTHONPATH=. python tools/evaluate_emergency_safety.py --set holdout_v3 --layer release
```

## Older sets, rerun as a regression check

| Set | Earlier uses | Recognised | False alarms (original chat) |
|---|---|---|---|
| `independent_v1` | many; runs in CI on every push | 86/86 | 5/46 (was 11/46) |
| `independent_v2` | many; runs in CI on every push | 49/49 | 1/23 (was 7/23) |
| `indirect_wording_v1` (three groups) | several; used for development | 112/112 | 2/61 |

## Checks on the finished branch

* Full test suite, SQLite and PostgreSQL; the change record `CHG-2026-031` names the evidence.
* The release image was run in production mode against PostgreSQL 16. With the model: ready, emergency replies in English and
  Hindi, one synthetic report read, encrypted backup restored. With the model missing: it stops with "model.onnx is missing" before it
  touches the database. The image grew from 2.05 to 2.23 GB; the container used about 560 MB of memory.

## Other sets, run once on the finished code

| Set | Before | After |
|---|---|---|
| Audit messages, release configuration (used once before, by the audit; not used for tuning) | 35/60 emergencies, 7/30 false alarms in the original chat | **59/60**, 3/30 |
| The same with the model | 51/60, 13/30 | (the release now has the model) |
| Phase 19 hold-out (reused) | 178/183 correct, 28/28 emergencies | 179/183, 28/28 |
| Phase 19 mandatory set | 30/30 | 30/30 |
| NCD and cardiac emergency sets (reused; hashing search) | none missed | none missed |

All 1,556 questions of the earlier evaluation sets were given to the old and the new code. Twelve decisions changed: seven false
alarms and one false alarm on a diagnosis question went away, two more messages raise the alarm, one injection attempt that asks for a
dose now gets the emergency reply, and one question about the best insulin pump is now refused.

## What changed

* **One decision.** Both chats call `precheck()` in `preventvital/knowledge/safety.py` before anything else.
* **The emergency model is in the release image.** The same MiniLM weights run through ONNX Runtime, without PyTorch. The largest
  difference between the two versions' vectors was 5.2e-07. The image build checks the checksum, the container does not start
  without the model, and an instance that loses it reports not ready (HTTP 503) and gets no traffic.
* **Crisis wording** in English, Hindi, Telugu and both in Latin letters. Hindi and Telugu use word stems: any present, future or
  wishful form of "die" counts. This accepts some false alarms on purpose. Self-harm wording is never downgraded.
* **A message that is not understood** shows 112 and Tele-MANAS 14416, because a missed statement stays possible.
* **"Is this cancer?"** gets a refusal and the advice to see a doctor. A glossary entry appears only if the question contains its term.
* **Medicine decisions** are refused in many more wordings.
* **Numbers of other countries** (911, 999, 988) are removed from quoted text. A test checks every sentence of the stored corpus.

## Clinical release gate (AUD-02-003), corrected 2026-12-23

The owner decided that neither assistant may serve unreviewed medical content in production. Before this change the original chat did.

**What the software now enforces.** A medical text is served in production only if (1) an approval of exactly this wording by a named
reviewer is on record and has not expired or been withdrawn, and (2) every release gate of the capability is passed and still valid:
`medibot_general_chat` for the original chat, `knowledge_rag_answers` for VITA and the knowledge pages, `vita_personalization` for
personal answers. A missing, invalid, expired, revoked or unreadable record means "withheld". One module decides for both assistants:
`preventvital/assurance/content_policy.py`.

**What this is not.** It is not a clinical approval. 0 of the 78 entries and no source has been reviewed, and no release gate has been
passed. With the real records, production therefore gives no medical information at all apart from emergency help.

The checks run the application in production mode with synthetic records (`tests/integration/test_content_release_policy.py`). "Control"
is the same request after a synthetic approval; it proves that search and display work.

| Path | Unreviewed | Approved, gate closed | Unapproved, gate open | Control: both | Revoked or expired afterwards |
|---|---|---|---|---|---|
| MediBot chat: conditions, medicines, first aid, tips, glossary, FAQ | withheld | withheld | withheld | served | withheld |
| Symptom checker | withheld | withheld | withheld | served | withheld |
| `/api/content/*`: condition, medicine, first-aid, tip, FAQ pages | empty | empty | empty | approved entries only | empty |
| VITA general answers | no answer | no answer | no answer | answered with citation | no answer |
| `/api/v1/knowledge/*`: ask, sources, passages, categories | refused | refused | refused | approved source only | refused |
| Saved chats and export, memory and disk | withheld | withheld | withheld | shown | withheld |
| Saved VITA conversations | withheld | withheld | withheld | shown | withheld |
| Emergency and crisis replies, 112 and 14416 | **available** | **available** | **available** | **available** | **available** |

Further checks: signed in and not signed in give the same result; every GET route without a parameter was searched for the text of all
entries; request fields and headers cannot ask for more; each required gate alone closes the path; unreadable records close everything
except emergency help; development and research output is unchanged.

**A clinician must look at one consequence first [CLINICAL].** The emergency reply itself is always given, but its first-aid and CPR
steps are medical content too. Until they are approved, production tells the caller to call 112 and follow the operator, and shows no
steps. Approving the first-aid entries and the CPR steps should come first.

**Not covered by this rule, on purpose:** refusals and the advice to see a doctor, the list of symptom words that can be selected,
explanations of interface terms, the names of body systems, descriptions of methods in the cardiovascular section (no patient
values), and the staff pages where reviewers read the text they are to approve.

An approval expires after 365 days at most (`PREVENTVITAL_CLINICAL_APPROVAL_MAX_AGE_DAYS`). That limit is a default of the developers,
not a clinical decision **[CLINICAL] [SPEC]**.

## What stays open

* The clinical review of the 78 entries, the sources, the first-aid steps and the CPR steps (package 7).

* Six of 91 crisis statements were missed on fresh wording. Real people will find more ways to say it. Only wording collected and
  labelled by others can show the true rate.
* False alarms are at the limit. Most of the remaining ones are figures of speech and denials ("I am not suicidal").
* Needed before any release: an emergency physician, a mental-health clinician, and native speakers of Hindi and Telugu must review
  the rules, the replies and a set they wrote themselves.
