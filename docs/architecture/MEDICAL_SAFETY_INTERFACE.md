# The shared medical safety part

**Since:** separation step SEP-2, 2026-12-27. **Used by:** PreventVital (VITA, notes, care plan, incidents) and MediBot, two separate applications.
**State:** engineering only. No rule, text or threshold was reviewed by a clinician; RB-1 (recognition of crisis messages) is open.

## The one call

```python
decision = app.extensions["medical_safety"].decide(text)
```

| Field | Meaning |
|---|---|
| `status` | `emergency`, `refused` or `ok` |
| `reason` | which rule: `emergency`, `cardiac_arrest`, `safety_guard`, … |
| `response` | the finished reply with 112 or 14416, or the refusal; empty when `ok` |
| `emergency_context` | `active`, `preparedness`, `educational` or `none` |

An application asks **before** it searches, calculates or calls a language model, and shows `response` unchanged unless `status` is `ok`.
If the decision layers are not connected, `decide` raises: phrase patterns alone recognise far fewer emergencies, so nobody may continue with them by mistake.

## What is where

| File | Content |
|---|---|
| `medical_safety/emergency_rules.py` | Phrase rules, 112, Tele-MANAS 14416 |
| `medical_safety/text.py` | Spelling and word forms, read by every rule |
| `medical_safety/refusals.py` | Dose, stopping or choosing a medicine, diagnosis, "am I okay?" |
| `medical_safety/replies.py` | Texts of these replies; what generated text must never contain |
| `medical_safety/topics.py` | Finds names of medicines and conditions, and first aid, in the entries |
| `medical_safety/part.py` | `SafetyPart`: the object above; first-aid choice; view of released entries |
| `preventvital/knowledge/safety.py` | The order of all layers (`precheck`): rules, refusals, Hindi and Telugu, meaning model, further refusals |
| `preventvital/knowledge/emergency*.py`, `multilingual.py`, `regional_cues.py`, `cardiac_arrest.py` | The further layers |
| `preventvital/knowledge/content_policy.py` | Production: takes out text that is not reviewed and released. The decision never depends on it |

The last three rows lie in PreventVital's folder but are owned as shared or joint (`governance/applications.json`). Moving folders is SEP-7 and not decided.

## Rules

1. The shared part imports neither application. PreventVital's own code does not import MediBot's. MediBot's code does not import PreventVital's. A test reads every import (`tests/assurance/test_applications.py`).
2. **One change reaches both applications.** Whoever changes a file above records it in change control, names the hazards, and compares both with `tools/safety_snapshot.py`.
3. Data, not code: names and first-aid steps come from `database/medical_knowledge.json`, which MediBot looks after. A changed entry can change what a refusal names, for both.
4. The emergency model and the release state belong to this part, not to a chatbot.

**Old names stay:** `chatbot.emergency_detector`, `chatbot.nlp_processor`, `chatbot.knowledge_retriever`, the reply functions in `chatbot.response_generator`, and `MediBot.emergency`,
`.semantic_emergency`, `.content_release`. They are the same objects, not copies. `precheck` accepts the part or an object that carries it.
