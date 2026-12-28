# MediBot

A medical chatbot for general health information. **A separate application** in this repository, not a part of PreventVital. It has its own page, look, content, tests and [roadmap](../architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md#start-of-medibots-own-roadmap).

> **Research prototype. Not for patients.** No clinician has reviewed its 78 entries, its symptom checker or its emergency rules. In production it withholds medical content until entries are approved; emergency help always works.

| | |
|---|---|
| Open | `python run_medibot.py`, then <http://127.0.0.1:5001/>; no account ([demonstration](DEMONSTRATION.md)). Together with PreventVital: `python app.py`, port 5000 |
| Page | `templates/index.html`, `static/js/chat.js`, `static/css/style.css` |
| Server | `medibot_app.py` (start and addresses), `chatbot/`; stored chats in `preventvital/chatmemory/` |
| Content | `database/medical_knowledge.json` |
| Settings | `MEDIBOT_*`, read by `medibot_settings.py`; list below |
| Tests | `tests/test_chatbot.py`, `tests/test_symptoms.py`, `tests/integration/test_chat_memory.py`, `tools/browser/medibot_check.js` |
| Owner of each file | [`governance/applications.json`](../../governance/applications.json) |

**Shared with PreventVital:** the [decision about emergencies and refusals](../architecture/MEDICAL_SAFETY_INTERFACE.md), limits, encryption, deletion after a restore, review of content. MediBot must never start without the shared emergency decision.

**Help that needs no recognition:** 112 and Tele-MANAS 14416 stand beside the message box, whatever is typed. After an emergency reply, or a message that got no answer, they stay prominent until a new chat starts; nobody can close them. Some crisis messages are still not recognised (RB-1).

**Not known:** how correct its answers are, how well the symptom checker works, how people use it. Emergency figures: [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md), always the line of MediBot.

## Settings of MediBot on its own

| Name | Needed in production | Purpose |
|---|---|---|
| `MEDIBOT_ENV` | yes (or `PREVENTVITAL_ENV`) | `development`, `testing`, `production`; `run_medibot.py` uses development |
| `MEDIBOT_HOST`, `MEDIBOT_PORT`, `MEDIBOT_DEBUG` | no | `127.0.0.1`, `5001`, off. Outside production this computer only |
| `MEDIBOT_SECRET_KEY` | yes | Signs the cookie `medibot_session`; at least 32 characters, not PreventVital's key |
| `MEDIBOT_DATA_KEYS` | yes | Encrypts chats, newest key first. Until all old chats have ended, also give PreventVital's keys: they are used for reading only |
| `MEDIBOT_DATABASE_URL`* | yes | The same database as PreventVital, **with MediBot's own role** ([how](../operations/DEPLOYMENT_RUNBOOK.md#1-what-runs)). With PreventVital's role production does not start. Development without it: `database/medibot_alone.db` |
| `MEDIBOT_SAFEKEEPING_DIR`* | yes | List of deletions outside the database; the same directory as PreventVital, without the reports |
| `MEDIBOT_EMERGENCY_MODEL_DIR`* | yes (set in the image) | Without the model production does not start |
| `MEDIBOT_SERVICE_SUSPENDED`*, `MEDIBOT_TRUSTED_PROXY_COUNT`*, `MEDIBOT_DB_STATEMENT_TIMEOUT_MS`*, `MEDIBOT_CLINICAL_APPROVAL_MAX_AGE_DAYS`*, `MEDIBOT_ALLOW_SQLITE`* | no | As for PreventVital |
| `MEDIBOT_METRICS_TOKEN` | no | Opens `/api/metrics` |

\* Also read as `PREVENTVITAL_…`; the start then says so. Mail, report files, library and models for answers do not exist here.

```bash
flask --app medibot_app medibot rotate-encryption
```

encrypts old chats with MediBot's own key. Without it they end by themselves: unsaved ones after six hours, saved ones after 365 days.

**Still together with PreventVital:** one database (with a role of its own and [few rights](../../governance/database_access.json)), one backup. Service stop, release gates, image and version are MediBot's own since SEP-5 and SEP-6.
