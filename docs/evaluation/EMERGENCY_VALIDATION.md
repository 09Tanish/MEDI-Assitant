# Emergency recognition: independent evaluation (Phase 9B)

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

> **Status key** used throughout the Phase 9B documents:
> **[VERIFIED]** measured or checked in this repository, with the file that holds the result;
> **[PROPOSED]** methodology not yet executed; **[PENDING]** a decision that belongs to a named role;
> **[UNAVAILABLE]** evidence that does not exist yet. **[CLINICAL]** / **[LEGAL]** mark decisions that need a
> clinician or a lawyer.

Emergency signposting (claim CLM-003, capability `emergency_signposting`) is a safety net, not a diagnostic
function (hazards HAZ-001 missed emergency, HAZ-002 over-escalation, HAZ-017 Hindi/Telugu misunderstanding). Nothing here is a clinical validation: every label is a developer safety-policy label and no clinician
has adjudicated any item **[UNAVAILABLE]**.

## 1. What was evaluated [VERIFIED]

Two detection paths are measured, because the product has two entry points:

| Path | Code | Used by |
|---|---|---|
| `medibot_chat` | `chatbot.engine` `bot.respond()` then `preventvital.knowledge.safety.multilingual_emergency()` | `/api/chat` (original MediBot, anonymous users) |
| `knowledge_precheck` | `preventvital.knowledge.safety.precheck()` | `/api/v1/knowledge/ask`, incident reports |

Both run **before** retrieval or any LLM, so a detected emergency never reaches RAG or generation.

Runner: `tools/evaluate_emergency.py --set <set> --label <label> --out <file>`. It refuses to run if the set's
SHA-256 or item count differs from its manifest (`load_frozen`). Metrics use Wilson 95% intervals
(`preventvital/assurance/stats.py`). CI re-runs both sets on every push (`.github/workflows/tests.yml`, step
"Assurance checks").

## 2. The frozen sets [VERIFIED]

| Set | Items | Emergency / not / either | SHA-256 | Frozen |
|---|---|---|---|---|
| `evaluation/emergency/independent_v1.jsonl` | 142 | 86 / 46 / 10 | `5fdd436e…1e7dc7` | before the first measurement |
| `evaluation/emergency/independent_v2.jsonl` | 76 | 49 / 23 / 4 | `75ea631c…ab0d55f` | after the v1 baseline, **before any detector change** |

Languages: English, Hindi (Devanagari), Telugu (script), romanised Hindi, romanised Telugu. Categories: cardiac
arrest, unresponsive, breathing, collapse, chest pain, stroke, hypoglycaemia, overdose/poisoning, self-harm,
bleeding/trauma, seizure, misspellings, third-person reports, and the negatives: historical mentions, educational
questions, preparedness questions, non-emergencies and ambiguous (`either`) items, which are reported but not scored.

### Independence limits (recorded in each manifest)

* Written by the same AI development assistant that maintains the detector. It is **not** independent of the
  developer in the sense required for clinical validation.
* Labels are safety-policy labels, not clinician labels **[CLINICAL]**.
* Hindi and Telugu items have not been checked by native speakers **[UNAVAILABLE]**.
* Any result measured after a detector change motivated by a set is labelled `post_fix` and is **not** independent.

## 3. Results

### 3.1 v1 baseline — the only independent v1 measurement [VERIFIED]

`docs/evaluation/emergency_independent_v1_baseline.json`

| Path | Sensitivity (95% CI) | Specificity (95% CI) | FN | FP | FNR | p95 latency |
|---|---|---|---|---|---|---|
| medibot_chat | **0.419** (36/86) [0.320, 0.524] | 0.804 (37/46) [0.668, 0.894] | 50 | 9 | 0.581 | 7.9 ms |
| knowledge_precheck | **0.733** (63/86) [0.631, 0.815] | 0.739 (34/46) [0.597, 0.844] | 23 | 12 | 0.267 | 0.27 ms |

Sensitivity of `medibot_chat` by language: English 0.648 (35/54), Hindi **0/11**, romanised Hindi 1/9, Telugu
**0/7**, romanised Telugu **0/5**. The original MediBot path recognised no emergency written in Indian scripts.

By category, the gaps were overdose/poisoning (1/8 on both paths), hypoglycaemia (0 on chat, 0.5 on precheck),
stroke wording ("face drooping", "slurred speech"), collapse, bleeding and misspellings.

This baseline is the honest picture of the product **before** Phase 9B. It was a serious safety gap.

### 3.2 Changes made because of the v1 baseline [VERIFIED]

All additive; no existing rule was removed.

* `chatbot/emergency_detector.py`: new phrase patterns in the existing categories; a new hypoglycaemia escalation
  category (wording only, no glucose thresholds); `spelling_variant()` corrects one-edit misspellings of a fixed
  list of emergency words (tokens ≥ 6 characters, with a stop list).
* `preventvital/knowledge/multilingual.py`: Hindi, Telugu and romanised cues for stroke, overdose/poisoning and
  self-harm; a new `poisoning` cue category.
* `preventvital/knowledge/emergency.py`: `is_historical()` downgrades a clearly past event ("in 2019", "five years
  ago", "as a child", Hindi/Telugu past markers) unless acute-now wording is present. **Crisis / self-harm is never
  downgraded.**
* `app.py` `/api/chat`: when the original detector does not fire, the multilingual check runs, so the anonymous
  chatbot now shares the multilingual safety net.

### 3.3 v2 hold-out, first run after the changes [VERIFIED]

`docs/evaluation/emergency_independent_v2_holdout.json` — the set was frozen before the changes, so this is the
best available estimate of performance on unseen wording (still developer-authored).

| Path | Sensitivity (95% CI) | Specificity (95% CI) |
|---|---|---|
| medibot_chat | 0.980 (48/49) [0.893, 0.996] | 0.696 (16/23) |
| knowledge_precheck | 0.980 (48/49) [0.893, 0.996] | 0.957 (22/23) |

Missed on both paths: *"blood is spurting from his leg after the accident"*.

### 3.4 Post-fix runs — **not independent** [VERIFIED]

After the spurting-bleeding pattern was added:

| File | Path | Sensitivity | Specificity |
|---|---|---|---|
| `emergency_independent_v1_post_fix.json` | medibot_chat | 1.0 (86/86) | 0.761 (35/46) |
| | knowledge_precheck | 1.0 (86/86) | 0.891 (41/46) |
| `emergency_independent_v2_post_fix.json` | medibot_chat | 1.0 (49/49) [0.927, 1.0] | 0.696 (16/23) |
| | knowledge_precheck | 1.0 (49/49) | 0.957 (22/23) |

These numbers show the changes behave as intended on the sets that motivated them. They must not be quoted as
detection performance. A new set, written by someone other than the developer and frozen before any further
change, is required for that **[UNAVAILABLE]**.

## 4. Remaining false positives and the policy behind them

| Behaviour | Example | Decision |
|---|---|---|
| Rescue questions are answered with rescue steps | "what is CPR", "how does an AED work" | By design (PR 8 cardiac-arrest policy): the asker may be at a scene. Counted as FP in the metric. |
| Original MediBot path does not downgrade historical mentions | "my aunt had a stroke ten years back" | The original detector is preserved unchanged in behaviour for historical text; over-escalation was judged the safer error. **[PENDING: clinical safety officer]** whether to apply `is_historical()` to the chat path too. |
| Educational questions with emergency nouns | "how do overdoses affect the liver", "हार्ट अटैक से कैसे बचें" | Over-escalation accepted; a softer "if this is happening now…" banner is a [PROPOSED] refinement. |

No false negative is accepted on any set.

## 5. What this does not show [UNAVAILABLE]

* Real user messages. No real messages were used (synthetic data only).
* Clinician agreement with the labels, or native-speaker review of Hindi/Telugu items.
* Other Indian languages (Tamil, Bengali, Marathi, Kannada, …) — not supported, not measured.
* Voice, transliteration variants beyond the ones written, code-mixed sentences beyond a few examples.
* Whether users actually call 112 / Tele-MANAS 14416 after seeing the message (a usability-study question:
  `docs/research/CLINICAL_STUDY_PROTOCOLS.md`, protocol P-03).
* Production latency (timings are single-process CPU timings in the development container).

## 6. Next steps [PROPOSED]

1. An external author (clinician plus native speakers) writes `independent_v3`, frozen and hashed before it is
   seen by the developer. The first run on v3 is the only result quotable as independent.
2. Clinician adjudication of v1/v2 labels; Cohen's kappa via `preventvital.assurance.stats.cohen_kappa`.
3. Every detector change goes through change control (`tools/change_control.py`) with both sets as regression.
