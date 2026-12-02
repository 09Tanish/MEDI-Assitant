# MediBot – Offline Medical Information Chatbot

MediBot is an educational health-information assistant that runs **entirely on your own machine**. It uses no OpenAI, Gemini, Claude or other cloud AI APIs and needs no API keys. Once installed, it works without an internet connection.

> MediBot provides general health information and educational assistance. It is not a substitute for professional medical advice, diagnosis, or treatment.

---

## Features

| Area | What it does |
|---|---|
| **Chat** | Answers questions about common conditions, symptoms, medical terms, first aid, medicines (information only), prevention, nutrition and lifestyle. Understands paraphrases and typos through TF-IDF + cosine similarity (word and character n-grams), synonyms, lemmatisation and an ML intent classifier. |
| **Symptom checker** | Extracts symptoms from free text (with synonyms, negation like "no fever" and typo tolerance) or from a pick-list. It shows knowledge-base conditions that commonly include those symptoms, with **no probabilities and no diagnosis**, and always recommends medical evaluation. |
| **Emergency detection** | Rule-based red-flag detection runs **before anything else** on every message: chest pain, severe breathing difficulty, choking, stroke signs, loss of consciousness, anaphylaxis, uncontrolled bleeding, seizures, poisoning and mental-health crisis. It shows a red banner and **112** at once, with no follow-up questions, plus first-aid steps where relevant. |
| **Conversation memory** | Remembers symptoms across a conversation ("I also have a headache"), handles follow-ups ("how is it treated?") and lets you clear symptoms or the whole history. |
| **Privacy** | Chats are kept in memory only. They are written to SQLite **only** if you switch on *Save chats on this device*. The health profile is **never** written to disk. Deleting chats also deletes any saved copies. |
| **User profile** | Optional: age, sex, allergies, conditions and medications. These are used only for general notes, such as an allergy warning on a medicine page or a note that older adults are at higher risk from flu. |
| **Extras** | Medical FAQ, first-aid guide, medication lookup, health tips, conversation export (.txt), dark mode, voice input and read-aloud. |
| **Optional local LLM** | Ollama can rephrase knowledge-base answers. It is off by default and safety-filtered. The app works fully without it. |

### Safety rules enforced in code (and covered by tests)
- Never gives a definitive diagnosis or says a condition is ruled out
- Never prescribes, never gives doses, and never advises stopping a prescribed medicine
- Never gives false reassurance ("should I be worried?" gets a redirect to a professional)
- Emergency guidance always takes priority over normal answers

---

## Quick start

Requires **Python 3.10+**.

```bash
cd medibot
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python setup_offline_data.py      # optional, one-time: NLTK WordNet data for better lemmatisation
python app.py
```

Open **http://127.0.0.1:5000**.

Run the tests:

```bash
python -m pytest -q
```

### Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `MEDIBOT_HOST` / `MEDIBOT_PORT` | `127.0.0.1` / `5000` | Server address |
| `MEDIBOT_SECRET_KEY` | auto-generated in `database/.secret_key` | Flask session signing key |
| `MEDIBOT_DEBUG` | `0` | Set to `1` for Flask debug mode (development only) |
| `MEDIBOT_USE_OLLAMA` | `0` | Set to `1` to enable the optional local LLM |
| `MEDIBOT_OLLAMA_MODEL` | `llama3.2:3b` | Any model you have pulled in Ollama |
| `MEDIBOT_OLLAMA_URL` | `http://localhost:11434` | Ollama endpoint |

### Optional: local LLM with Ollama

```bash
ollama pull llama3.2:3b
MEDIBOT_USE_OLLAMA=1 python app.py      # Windows PowerShell: $env:MEDIBOT_USE_OLLAMA=1; python app.py
```

The LLM is only used to reword condition descriptions and FAQ answers that were already retrieved from the knowledge base. It never handles emergencies, symptom matching, medicines or safety refusals. Any output containing doses, diagnoses or "stop your medication" language is discarded, and MediBot falls back to the rule-based answer. If Ollama is not running, MediBot silently uses the offline engine.

### Optional: spaCy

```bash
pip install spacy && python -m spacy download en_core_web_sm
```

MediBot detects spaCy automatically. Without it, MediBot uses NLTK's WordNet lemmatiser, and without that, a built-in normaliser. `/api/health` shows which backend is active.

### Deploy a live link on Render

1. Push the `medibot` folder to a GitHub repository (the included `.gitignore` keeps the database and secret key out).
2. In Render, choose **New → Blueprint**, select the repository, and Render reads `render.yaml`.
   (Or **New → Web Service** with build command `pip install -r requirements.txt && python setup_offline_data.py`
   and start command `gunicorn "app:create_app()" --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT`.)
3. You get a URL like `https://medibot-xxxx.onrender.com`.

Keep **one worker**: chat sessions live in server memory, so all requests must reach the same process.

On the free plan, the service sleeps after 15 minutes without traffic and the first visit after that takes up to about a minute. The disk is temporary, so saved chats (SQLite) are wiped on every restart or redeploy. Ollama is not available on Render, so the app uses its offline engine.

---

## Architecture

```
User input
  → Text preprocessing          (nlp_processor.py: normalise, contractions, typos, lemmatise)
  → Symptom & keyword extraction (symptom_checker.py: lexicon + synonyms + negation + fuzzy)
  → Emergency detection          (emergency_detector.py: runs FIRST, short-circuits)
  → Safety guards                (engine.py: dose / stop-medicine / prescribe / diagnose / reassurance)
  → Intent classification        (intent_classifier.py: TF-IDF + logistic regression + rules)
  → Knowledge retrieval          (knowledge_retriever.py: TF-IDF word+char n-grams, cosine similarity)
  → Rule-based response          (response_generator.py: structured blocks)
  → [optional] local LLM rewording (llm_adapter.py)
  → Display                      (templates/index.html, static/js/chat.js)
```

```
medibot/
├── app.py                      Flask app + REST API
├── requirements.txt
├── setup_offline_data.py       one-time NLTK data download
├── database/
│   ├── medical_knowledge.json  knowledge base (conditions, symptoms, medicines, first aid, FAQ, glossary, tips)
│   └── medibot.db              created on first run (only filled when saving is enabled)
├── chatbot/
│   ├── engine.py               pipeline orchestration (MediBot class)
│   ├── nlp_processor.py
│   ├── symptom_checker.py
│   ├── emergency_detector.py
│   ├── intent_classifier.py
│   ├── knowledge_retriever.py
│   ├── response_generator.py
│   ├── llm_adapter.py          optional Ollama integration
│   └── storage.py              session memory + SQLite persistence
├── templates/index.html
├── static/css/style.css, static/js/chat.js
├── static/vendor/              Bootstrap 5 + Bootstrap Icons (bundled, so no CDN is needed)
└── tests/                      test_emergency.py, test_symptoms.py, test_chatbot.py
```

### REST API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/chat` | `{message, conversation_id?}` → structured response |
| GET | `/api/symptoms` | Symptom pick-list |
| POST | `/api/symptoms/check` | `{symptoms: [...], conversation_id?}` |
| GET / POST / DELETE | `/api/conversations` | List, create or delete all conversations |
| GET / DELETE | `/api/conversations/<id>` | Open or delete one conversation |
| GET | `/api/conversations/<id>/export` | Download as .txt |
| GET / POST / DELETE | `/api/profile` | Session-only health profile |
| POST | `/api/settings` | `{persist: true/false}` |
| GET | `/api/content/<faq\|first-aid\|medications\|tips\|conditions>` | Reference library |
| GET | `/api/health` | Status and active NLP backend |

---

## Medical content: read before deploying

`database/medical_knowledge.json` contains plain-language summaries of public patient-education material from **MedlinePlus (U.S. National Library of Medicine), CDC, WHO and NHS**. Every entry lists its sources. MedlinePlus and CDC material is public domain. Text is paraphrased, not copied.

**This content has not been clinically reviewed.** Before MediBot is shown to real users:

1. Have a qualified clinician review every entry in `medical_knowledge.json`.
2. Record the reviewer and date in `metadata.clinical_review`.
3. Check the emergency rules in `chatbot/emergency_detector.py` and the helpline numbers (112, Tele-MANAS 14416) against current official sources.
4. Set a review schedule, because medical guidance changes.

To add a condition, append an object to `conditions` with the same fields (`id`, `name`, `aliases`, `description`, `symptoms` as symptom-lexicon ids, `causes`, `risk_factors`, `prevention`, `management`, `when_to_seek_care`, `sources`). Retrieval indexes rebuild automatically at start-up.

## Notes and limitations
- **Voice input** uses the browser's Web Speech API. In Chrome this sends audio to Google's speech service, so it needs a connection. The button is disabled where the API is unavailable. Typed chat is always fully offline.
- **Read-aloud** uses the browser's speech synthesis and prefers on-device voices (`localService`), so it works offline on most systems.
- Sessions are held in server memory and reset when the server restarts, unless saving is enabled.
- MediBot is designed for a single local user or a small trusted network. For a public deployment, add HTTPS, authentication, rate limiting and a production WSGI server (for example `waitress` or `gunicorn`).
- Bootstrap 5.3.3 and Bootstrap Icons 1.11.3 are bundled under their MIT licences (`static/vendor/*/LICENSE`).
