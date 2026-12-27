# MediBot

A medical chatbot for general health information. **A separate application** in this repository, not a part of PreventVital. It has its own page, look, content, tests and [roadmap](../architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md#start-of-medibots-own-roadmap).

> **Research prototype. Not for patients.** No clinician has reviewed its 78 entries, its symptom checker or its emergency rules. In production it withholds medical content until entries are approved; emergency help always works.

| | |
|---|---|
| Open | <http://127.0.0.1:5000/>, no account ([demonstration](DEMONSTRATION.md)) |
| Page | `templates/index.html`, `static/js/chat.js`, `static/css/style.css` |
| Server | `chatbot/`, routes in `app.py`; stored chats in `preventvital/chatmemory/` |
| Content | `database/medical_knowledge.json` |
| Settings | `MEDIBOT_*` in the [README](../../README.md#configuration-environment-variables) |
| Tests | `tests/test_chatbot.py`, `tests/test_symptoms.py`, `tests/integration/test_chat_memory.py`, `tools/browser/medibot_check.js` |
| Owner of each file | [`governance/applications.json`](../../governance/applications.json) |

**Shared with PreventVital:** the [decision about emergencies and refusals](../architecture/MEDICAL_SAFETY_INTERFACE.md), limits, encryption, deletion after a restore, review of content. MediBot must never start without the shared emergency decision.

**Not known:** how correct its answers are, how well the symptom checker works, how people use it. Emergency figures: [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md), always the line of MediBot.

**Still together:** both applications run in one program with one database, cookie, key and version (steps SEP-3 to SEP-6).
