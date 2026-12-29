# PreventVital and MediBot: two applications in one repository

**Date:** 2026-12-27. **Examined:** `f1cb468` ([#44](https://github.com/09Tanish/MEDI-Assitant/pull/44)). **Authorization:** [owner's requirement](../../governance/application_separation_authorization_2026-12-27.json), research and planning only.

> **State on 2026-12-28: way A approved by the owner; SEP-1 (section 17), SEP-2 (section 18), SEP-3 (section 19), SEP-4 (section 20), SEP-5 (section 21) and SEP-6 (section 22) built. SEP-7 waits until the pull requests are reviewed and merged.** Sections 1 to 16 describe the state before SEP-1.

> **A proposal. Nothing was moved, renamed or changed in either application** by the study itself. Written by the AI system that built the software; no second engineer has checked it. Both applications stay restricted research prototypes.

## 0. Result

1. **They are two products but one program.** One start file, one server, one database, one session cookie, one signing key, one version, one image and one release state serve both. PreventVital has 268 own code files, MediBot 14; 96 are shared and 12 do the work of both.
2. **The knot is the emergency safety part.** It lies in both code trees and calls inside the MediBot object. MediBot's own code without it gave the emergency reply for **19 of 84** development messages that the shared decision recognises (section 4). **So it must be shared, and MediBot must never start without it.**
3. **Recommendation: separate step by step where the files are now, and move folders last, if at all.** A full restructuring now would touch 254 Python modules, 44 unreviewed pull requests and 85 controlled files, and bring people nothing.
4. **No patient data has to be moved.** MediBot's four tables have no link to any other table.
5. **First useful step: SEP-1 and SEP-2** (names and links apart; the safety part behind one interface). Each step needs its own "start".

## 1. Identity

| | PreventVital | MediBot |
|---|---|---|
| Is | Platform for preventive health and one's own records | Medical chatbot |
| Assistant | **VITA AI, the only one** | Itself |
| Account | Needed, with consent for each purpose | None. Anonymous use stays |
| Health records | Yes, encrypted, per person | None. A chat, and a short profile for at most six hours |
| Entry today | `/overview`, `/vita` and 21 more pages | `/`, on the same address |
| Look | Purple, React | Teal, own page. **It keeps this look**; the earlier idea of one look for both is withdrawn |

## 2. Application ownership matrix

The full register is [`governance/applications.json`](../../governance/applications.json): every file, address, table and evaluation result has an owner, and a test keeps it true.

| Part | MediBot | PreventVital | Shared | Joint (to be divided) |
|---|---|---|---|---|
| Server code | `chatbot/engine, intent_classifier, knowledge_retriever, storage, symptom_checker`; `preventvital/chatmemory/`; `operations/anonymous.py`; `knowledge/importers.py` | `vita, labs, interpretation, score, risk, programs, health, dataquality, cardio, experience, measures, pilot, consent, dataexport, clinical, api` | `core, accounts, privacy, assurance, knowledge, operations`; `chatbot/emergency_detector, nlp_processor`; `knowledge/safety` | `app.py`; `preventvital/__init__, config, ops, cli`; `knowledge/content_policy`; `assurance/access`; `operations/maintenance, keys, metrics`; `chatbot/response_generator, llm_adapter` |
| Interface | `templates/index.html`, `static/js/chat.js`, `static/css`, `static/vendor` | `frontend/`, `templates/spa.html`, `static/app, brand, illustrations, diagrams` | – | `/static` as one folder |
| Addresses | `/`, `/api/chat`, `/api/conversations`, `/api/symptoms`, `/api/profile`, `/api/settings`, `/api/content` | 23 pages, 9 old addresses, most of `/api/v1` | `/api/v1/knowledge, assurance, admin` | `/api/health`, `/api/ready` |
| Tables | `conversations`, `messages`, `chat_sessions`, `chat_session_conversations` | 40 | 25: staff and accounts, audit, limits, gates, reviews, library | – |
| Medical content | `database/medical_knowledge.json`, 78 entries | drawings, statements for body pages | library of 1,086 documents | the 78 entries are also in the library (section 5) |
| Tests (173 files) | 4 | 67 | 99 | 3 |
| Files in the repository | 28 | 720 | 2,088, of these 1,086 library documents | 22 |

`preventvital/accounts` is listed as shared because staff of both use it to review content. MediBot's visitors never do.

## 3. Current architecture

```mermaid
flowchart TB
  V[Anonymous visitor] -->|"/ and /api/chat"| APP
  P[Person with account] -->|"/overview, /api/v1"| APP
  subgraph ONE["One process, one image, one version"]
    APP["app.py: starts everything"]
    APP --> MB["chatbot/: MediBot"]
    APP --> PV["preventvital/: VITA, reports, trends, staff"]
    PV -->|"5 files import chatbot"| MB
    APP -->|"safety decision, limits, storage"| PV
    SAFE["knowledge/safety.py"] -->|"bot.emergency, bot._safety_guard,<br/>bot._emergency_first_aid"| MB
    PV --> SAFE
    APP --> SAFE
  end
  ONE --> DB[("One database, one role")]
  ONE --> CK["One session cookie: chat number, form token, sign-in"]
```

**What was found.** Reading alone unless marked *run*.

| No. | Finding | Matters because |
|---|---|---|
| F1 | `create_app()` cannot build one application without the other | No independent start, update or stop |
| F2 | Five files of `preventvital/` import from `chatbot/`: `chatmemory/store`, `knowledge/answer`, `cardiac_arrest`, `content_policy`, `safety`. `chatbot/` imports nothing back; `app.py` joins both | VITA depends on MediBot's application code |
| F3 | The shared safety decision takes the MediBot **object** and calls two of its private methods; the emergency model is attached to that object | A change of MediBot can change VITA's emergencies |
| F4 | *Run:* an unknown address, also below `/labs`, shows the **MediBot page** (status 404) | Crossed identity |
| F5 | *Run:* one signed cookie holds the chat number of MediBot, the form token and the sign-in of PreventVital; one key signs all | Fault or leak of the key hits both |
| F6 | Both share one address, so a script fault in one page could act in the other | Only separate addresses are a real wall. Ports are not enough: cookies ignore them |
| F7 | One database role may read everything; MediBot's process holds the keys for health records | A break into the public chat reaches health records |
| F8 | One release gate, `vita_conversation_memory`, covers the saved chats of **both** | An approval for one would open the other |
| F9 | The safety stop stops both; one incident list has no field for the application | See section 8 |
| F10 | One version (`0.13.0`), one image, one health check (`/api/health` belongs to MediBot and tells whether the whole container lives) | No separate release |
| F11 | MediBot's 78 entries are in the library as "… (MediBot summary)", so VITA can cite MediBot, and their approval counts for both | Crossed content and review |
| F12 | MediBot's page links to `/labs` and `/knowledge`; PreventVital's sign-in page, `spa.html` and the demonstration point to MediBot | Crossed navigation |
| F13 | Names mislead: `MEDIBOT_SECRET_KEY`, `MEDIBOT_HOST` and `MEDIBOT_PORT` serve both; `MediBotBlocks` in the React code draws neutral text blocks | Settings of one change the other |
| F14 | The README, the [draft intended use](../../governance/intended_use.json) and the capability list describe one product: "PreventVital (with the original MediBot chatbot)" | The regulatory question was never asked for each product |

## 4. Clinical safety dependencies

`precheck()` in `knowledge/safety.py` decides for both, before anything else: emergency, crisis, refusal. It needs from MediBot's tree the phrase rules, the text normaliser, the fixed emergency and refusal texts and the choice of first-aid steps.

*Run on 2026-12-27:* the 193 messages of the development set `dev_v1`, meaning model not loaded. The shared decision said "emergency" 84 times. MediBot's own code, called directly, said it 19 times, all among the 84. **This is a comparison of two code paths on messages the developer wrote and
has used many times. It is no recognition rate**; figures to quote are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Nothing was tuned with it. The served MediBot uses the shared decision and is not affected.

**Rules for every step**

* One copy of the safety part. No second version, no fork, no "light" variant.
* Neither application starts in production without it, its model and its texts, as today.
* Moving code changes no rule: every message in the stored sets, the refusals and the texts must give **the same result, word for word**, before and after. A difference stops the step.
* Both applications keep 112 and 14416 also when the database, the library or the other application is down.

## 5. Shared dependency matrix

| Shared part | MediBot needs | PreventVital needs | Interface to write down | Difficulty |
|---|---|---|---|---|
| Emergency and refusal decision | yes | yes (VITA, notes, care plan, incidents) | `decide(text) -> decision` without a MediBot object; texts and first aid as data | **High**: F2, F3 |
| Release state of content | yes | yes | `released(application, entry)` read only | Medium: F8, F11 |
| Library and search | **no** (own small index of 78 entries) | yes | `search`, `ask` | Low |
| Limits, audit, encryption, logs | yes | yes | exist in `core/` | Low |
| Deletion list after a restore | yes (`chat`) | yes | exists in `privacy/ledger` | Low |
| Accounts, second factor | no | yes; staff who review for both | exists | Low |
| Reviews, credentials, gates | is reviewed through it | yes, holds the review workspace | "content of application X" in each review and gate | Medium |
| Local-only rule, production checks | yes | yes | `config` divided: common part and one part for each | Medium |
| Test tools, grading, change control | yes | yes | exist | Low |

MediBot's running code reaches 36 of 254 Python modules (57 with parts loaded later). It does not need reports, OCR, accounts for visitors or the large library, so **a MediBot of its own could be small**. Not measured yet.

**The 78 entries:** they stay MediBot's content. Proposal: VITA stops citing them, or cites the named public source instead. This changes which questions VITA can answer, so it needs a comparison before and after, and the owner's decision. The record keys stay, because reviews are tied to them.

## 6. Proposed architecture

### 6.1 Two ways compared

| | **A. Step by step, in place** | **B. Full monorepo now** |
|---|---|---|
| What | Borders, interfaces and two starts first; folders last | `apps/` and `packages/` at once |
| Files that move | none until SEP-7 | about 390 code files and 173 test files |
| References to old paths | corrected per step | 28 code files and 113 documents name `preventvital/`; 89 code files name `knowledge/`; 160 Python files work out paths from their own place |
| 44 open pull requests | reviewable as they are | every later diff is moved text; the prepared merge way no longer fits |
| Controlled safety files | few, each compared word for word | most of 85 at once, 50 records point to old paths |
| Evidence | paths and checksums stay valid | links from historical records break or must be rewritten, which is not allowed |
| Way back | each step alone | all or nothing |
| Gives the wall between data (F5 to F7)? | yes, SEP-3 and SEP-4 | **no.** Folders alone separate nothing |
| **Judgement** | **Recommended** | Not now |

### 6.2 Target

The owner's folder structure is a good final form, with two changes: safety rules and their texts together in one package, and governance as a package of its own, because both ask it for the release state.

```
apps/preventvital/   frontend, backend (vita, labs, ...), config, tests
apps/medibot/        frontend (index.html, chat.js, css), backend (engine, storage, ...), content, config, tests
packages/            medical_safety, medical_knowledge, governance, accounts, core
infrastructure/  migrations/  governance/  tools/  docs/{preventvital,medibot,shared}
```

```mermaid
flowchart TB
  V[Visitor] --> MBA["MediBot: own address, start, version"]
  P[Person] --> PVA["PreventVital with VITA: own address, start, version"]
  MBA --> S["medical_safety: one decision, one set of texts"]
  PVA --> S
  MBA --> G["governance: released or not, per application"]
  PVA --> G
  PVA --> K["medical_knowledge"]
  MBA --> C["core: limits, encryption, audit"]
  PVA --> C
  MBA -->|"role medibot: 4 tables"| D[("Database")]
  PVA -->|"role preventvital"| D
  MBA -.-x|"no import, no access"| PVA
```

**Rule of direction:** applications use packages; packages never use an application; applications never use each other. A test of imports enforces it.

## 7. Data isolation

| Question | Today | Proposal |
|---|---|---|
| Who may read which table | One role, all | Two roles in the **same** database. `medibot`: its four tables, limits, writing audit lines, reading release state. **No right on any health table** |
| Keys | One key ring for all | Own data key and signing key for MediBot. Old chats stay readable by keeping the old key as second one until they end |
| Conversations | Already apart: MediBot by a digest of a random number in the browser, VITA by account | Keep; add tests that neither application answers for the other's conversation numbers |
| Session | One cookie | One name per application. MediBot never reads a sign-in |
| Addresses | One | Two host names in operation, for example a subdomain each. On one computer: two ports **and** two cookie names |
| `/api/profile` of MediBot | Profile in a six-hour session, never linked with an account | Unchanged. No transfer to PreventVital |
| Consent | PreventVital: per purpose. MediBot: a switch "save chats", off at first | Unchanged; no shared consent |
| Deletion and restore | One list outside the backup covers both | Unchanged while the database is one. Two databases need two lists **before** the first split |
| Development (SQLite, no roles) | One file | One file for each application |

**No row is moved, copied or deleted by this plan.** A second database would be a data migration and needs its own approved plan: copy, count, compare, deletion list, backup, way back. It is only worth it if the applications run at different hosts.

**What a visitor may lose:** a new cookie name ends unsaved chats (they live six hours at most). Saved chats hang on the cookie `medibot_device`, which belongs to a host name. **If MediBot moves to another host name, people lose access to their saved chats.** So the name of that cookie stays,
and at a move MediBot keeps the present host name or people are warned and can export first. Nothing is deployed today, so nobody is affected yet.

## 8. Clinical and regulatory separation

* Every capability, gate, claim, incident and hazard gets the field "application". **Two gates replace the one for saved chats (F8); both begin closed.** No existing gate opens.
* The safety stop gets three choices: MediBot, PreventVital, both. "Both" stays the first choice and the only one of the server setting.
* An approval of content or of a gate counts for the application it names. The two independent reviews (RB-2) and the release locks (RB-3) stay as they are.
* Two intended uses, two regulatory questions. A platform with own results and a chatbot with symptom checker may be judged differently **[LEGAL]**. Neither has been judged by a qualified person; the present draft names one product.
* Hazards: 11 of the 83 name MediBot or its code, 18 name VITA, 1 both; 53 name neither. That is a word search, no assessment. The assignment belongs to the safety officer. **None is closed, divided or lowered here.**

## 9. Independent start

| | PreventVital | MediBot | Both together (as today) |
|---|---|---|---|
| Computer | `python run_preventvital.py`, port 5000 | `python run_medibot.py`, port 5001 | `python app.py` stays until the owner drops it |
| Server | `preventvital_app:create_app()` | `medibot_app:create_app()` | `app:create_app()` |
| Settings | `PREVENTVITAL_*` | `MEDIBOT_*` | Old names stay valid, with a notice |
| `/` | leads to `/overview` or sign-in | the chat | the chat |
| Unknown address | own page with 112 and 14416 | own page | as today |
| Needs | database, keys, library, safety part | safety part; database only for storage. Without it the chat still answers emergencies, as today | |
| Production | refuses without safety model, keys, release records | the same | the same |

These commands exist since SEP-3 (section 19).

## 10. Tests and CI

| Group | Runs when | Contains |
|---|---|---|
| MediBot | its files or a shared file changed | chat, symptoms, storage, page, own journey in the browser |
| PreventVital | its files or a shared file changed | all others, React, journeys |
| Shared | **always** | safety, both emergency sets **for each application**, gates, privacy, import rule, contracts |
| Joint | until SEP-7 | `app.py` with both |

* On `main` and before a release everything runs. The one required check stays, and a group left out counts only if the rule for it is tested. In doubt it runs.
* Development may skip a group; a pull request that touches a shared package may not.

### Which result belongs to whom

The register assigns every file in `docs/evaluation`. No result was changed.

| Application | Results |
|---|---|
| PreventVital | VITA answers (package 5), VITA tools and own records, report reading, data quality, patient experience |
| MediBot | **None of its own** except its line in the emergency sets and in the attack test |
| Both, measured separately | Emergency sets, attack test of Phase 24. Always quote the line of the application meant |
| Shared parts | Search, library, claim check. Valid for an application only where it uses the part. **MediBot does not use the library**, so these say nothing about it |
| Joint server | Speed, load, restore, release checks |

**Gaps of MediBot:** nobody has measured how correct its answers are, how its symptom checker behaves or how people use it. It needs its own questions, written and judged outside the project. No joint figure "for the product" may be formed.

## 11. Independent releases

| | Rule |
|---|---|
| Version | `preventvital-vX.Y.Z` and `medibot-vX.Y.Z`; shared packages have their own number, and each release lists them |
| Images | One for each, with only its own files; same base and checks |
| Eligibility | Own list for each: gates, intended use, regulatory answer, evaluation, privacy text. **A release of one never permits the other** |
| Change of the safety part | New check of **both** before either is released |
| Frozen prototype | `research-demo-1.0.0`, `b7dc8fb`, holds both and stays as it is. It is history, no pattern for later releases |

Today neither application may be released.

## 12. Migration roadmap

Each step is one pull request with its own "start", record and way back. After every step both applications work, also together.

| Step | Content | Done when | Size, AI working time |
|---|---|---|---|
| **SEP-1** Identity | Remove links and texts F4, F12, neutral name for the text blocks; own "not found" pages; README with two parts; demonstration of PreventVital without MediBot, own short one for MediBot | No page of one names the other; both test groups pass | S, 1 to 2 h |
| **SEP-2** Safety part | Rules, texts, normaliser and first-aid choice behind one interface; old import names stay as doors | Same result word for word on all stored sets; no import from `preventvital` to MediBot's code; change record names the hazards | L, 4 h |
| **SEP-3** Two starts | Section 9, own cookie names, keys, settings | Each runs alone; each refuses production without safety; joint start unchanged | M, 3 h |
| **SEP-4** Data border | Two roles, tests of refusal, SQLite files, restore exercise with both | MediBot's role cannot read a health table; deleted chats stay deleted after a restore | M, 3 h |
| **SEP-5** Governance | Field "application", gate divided, safety stop, two draft intended uses | Nothing opens; historical records unchanged | M, 2 to 3 h |
| **SEP-6** CI and releases | Groups, two images, two versions | A test release of one leaves the other locked | M, 3 h |
| **SEP-7** Folders | `apps/`, `packages/`, `docs/` | **Only after the open pull requests are reviewed and merged.** Moves only, no change of content; old paths listed in one table | L, 4 h |

Times are the AI developer's, compared with earlier packages; half or double is possible. Added is about 25 minutes of CI for each step. A human team needs its own estimate.

**Order with PreventVital 2.0:** SEP-1 before UX-01, so that the redesign starts without MediBot. SEP-2 before UX-06 and AI-01. SEP-3 to SEP-5 before anybody outside uses either application. SEP-7 may wait or never come.

**AI-04 (divided; PreventVital's part built on 2026-12-27).** It was half built when this requirement came: branch `feature/preventvital-ai04-safety`, unfinished and without pull request. It changes both applications in one step. Proposal: divide it into a part for PreventVital, a part for MediBot (`MB-01`) and the shared test kit, then finish them.
Help that needs no recognition is good for both, but each gets it as its own change.

### Start of MediBot's own roadmap

| Package | Content |
|---|---|
| MB-01 | Help always visible, and lasting after a sign of crisis (from AI-04) |
| MB-02 | Own documentation, limits and intended use |
| MB-03 | Own evaluation: answers, symptom checker, emergencies, people outside the project |
| MB-04 | Own interface improvements in its own look |

## 13. Documents to correct

| With step | Document |
|---|---|
| done here | [PreventVital 2.0 plan](../product/PREVENTVITAL_2_MASTER_PLAN.md) |
| SEP-1 | `README.md`, `docs/DEMONSTRATION.md`, `docs/HANDOVER.md`, `docs/architecture/FRONTEND_ARCHITECTURE.md`, `docs/design/BRAND_GUIDELINES.md`, `VITA_CHAT_EXPERIENCE.md` |
| SEP-3, 4 | `docs/operations/DEPLOYMENT_RUNBOOK.md`, `BACKUP_AND_RECOVERY.md`, `.env.example`, `render.yaml` |
| SEP-5 | `governance/intended_use.json`, `capabilities.json`, `gates.json`, registers for hazards and claims, `docs/regulatory/phase16/` (new version beside the old) |
| never | Phase reports, audits, evaluation results and acceptance records. They describe what was true then |

## 14. Risks

No probability is given. Clinical weight is for the safety officer.

| No. | Risk | Countermeasure | Stop when |
|---|---|---|---|
| R1 | An emergency is missed because the safety part changed while it moved | Word-for-word comparison, both applications, model on and off | any difference |
| R2 | The safety part drifts into two versions | One package, import rule, both applications tested at each change | a second copy appears |
| R3 | MediBot starts alone without the shared decision | Start refused, test for it | – |
| R4 | A divided gate opens something | New gates begin closed; the old decision counts for neither | any function newly reachable in production |
| R5 | Deleted chats return after a restore | Same list, restore exercise | one row returns |
| R6 | People lose saved chats | Cookie and host rule in section 7 | – |
| R7 | Two servers on one computer overwrite each other's cookies | Different names, test with both running | – |
| R8 | Reviews lose their object when texts or names move | Keys and checksums stay | one approval changes state |
| R9 | A CI group is left out wrongly | Shared changes run everything | – |
| R10 | More open pull requests, still no reviewer | Few small steps; SEP-7 only after merging | owner decides |
| R11 | Double work for operation, privacy texts and regulation | Accepted price of two products | – |
| R12 | Fewer VITA answers without the 78 entries | Measure before and after; owner decides | – |

## 15. Unchanged

83 hazards, 7 candidate hazards, 28 weaknesses, 15 regulatory blockers, 28 open audit problems, every missed target and PO-06. **RB-1 is open for both applications.** RB-2 and RB-3 are corrected in code and wait for an independent check. `main`, the frozen prototype and all earlier results are as they were.

## 16. Decisions for the owner

1. Way A, step by step. **Recommended.**
2. SEP-1 as first step, then the divided AI-04, then SEP-2. **Recommended:** SEP-1 is small and ends the crossed identity.
3. May VITA cite MediBot's 78 entries? **Proposal: no.** Measured in section 18: no answer is lost.
4. One review workspace for both applications, inside PreventVital's staff area? **Proposal: yes**, with the application named in each review; MediBot has no accounts. Can wait until SEP-5.

## 17. SEP-1 as built

Approved by the owner on 2026-12-27 ([record](../../governance/separation_step1_authorization_2026-12-27.json)).

| Finding | Now |
|---|---|
| F4, unknown address shows MediBot | Own small page (status 404) with 112 and 14416. Below an address of PreventVital it says PreventVital; elsewhere it names neither application, because nobody can know which was meant |
| F12, links to each other | Removed: two entries in MediBot's menu, the sentence on PreventVital's sign-in page, `spa.html`, demonstration and its start line |
| F13, names in the React code | `ResponseBlocks`, `SafetyResponse`. Settings keep their names until SEP-3 |
| **New: F15** | Every answer in PreventVital's Medical Knowledge ended with "**MediBot** provides general health information…". Now with its own name; the rest of the sentence is the same |
| **New: F16** | The red heading of MediBot's emergency reply had too little contrast (WCAG 2.2 AA). Corrected in light and dark. Found because MediBot now has a browser check of its own |
| Documents | README in two parts, `docs/medibot/`, demonstration of each |

**Still crossed, on purpose:** library entries called "… (MediBot summary)", which VITA could cite if they are imported (F11, SEP-2); names of capabilities on staff pages (SEP-5), where people review both applications; `/` belongs to MediBot until SEP-3, so PreventVital has no start address of its own yet.
No rule, emergency text, refusal or release lock was changed. Way back: undo one commit; there is no migration.

## 18. SEP-2 as built

Started by the owner on 2026-12-27 ([record](../../governance/separation_step2_authorization_2026-12-27.json)). Description for users of the part: [MEDICAL_SAFETY_INTERFACE.md](MEDICAL_SAFETY_INTERFACE.md).

| Finding | Now |
|---|---|
| F2, PreventVital imports MediBot | Rules, normaliser, refusals, texts and the name search lie in `medical_safety/`, which imports neither application. Four of the five crossings are gone |
| F3, the decision takes the MediBot object | `app.extensions["medical_safety"].decide(text)`. The emergency model and the release state belong to this part. If MediBot is absent, PreventVital still decides |
| Old names | Doors to the same objects. A value set through an old name reaches the shared part, so a tool cannot measure without the emergency model by mistake |

**The fifth crossing stays:** `preventvital/chatmemory/store.py` imports `chatbot.storage`. Both are MediBot's own; only the folder is wrong. It holds visitors' chats, so it is not moved before SEP-4. The aim "no import from `preventvital` to MediBot's code" is therefore **met for all shared code and all code of PreventVital, not for that folder**.
Also not moved: the order of the layers and the further layers in `preventvital/knowledge/` (shared by ownership; folders are SEP-7).

**Same result, word for word.** `tools/safety_snapshot.py` recorded the state before the first change and after the move: the decision, its reply, MediBot's reply with and without the shared decision, its memory, and its symptom checker.

| Mode | Texts | Emergency | Refused | Different |
|---|---|---|---|---|
| Phrase patterns only | 31,042 | 1,116 | 811 | **0** |
| With the emergency model | 31,042 | 1,321 | 792 | **0** |
| As in production, nothing released | 31,042 | 1,321 | 792 | **0** |
| As in production, everything released | 31,042 | 1,321 | 792 | **0** |

The texts are every sentence of up to 300 characters in the evaluation sets, the library files and the tests, many of them no questions. After the last small edits (the call `decide`, a field name) a sample of 597 was repeated, again without a difference; one word changed on purpose was found. This shows that nothing changed. **It says nothing about how well emergencies are recognised**; those figures stay as they were and RB-1 stays open.

**F11, may VITA cite MediBot's 78 entries?** Measured with the 98 stored VITA questions on a copy of the demonstration data (word search, no language model): with the entries 5 replies cite MediBot, without them none. **51 of 68 medical questions are answered either way.** The demonstration already runs without them. Nothing was changed; the decision is the owner's.

No rule, text, refusal or release lock was changed. Way back: undo one commit; there is no migration.

## 19. SEP-3 as built

Started by the owner on 2026-12-27 ([record](../../governance/separation_step3_authorization_2026-12-27.json)).

| | PreventVital | MediBot | Both (as before) |
|---|---|---|---|
| Start on a computer | `python run_preventvital.py` | `python run_medibot.py` | `python app.py` |
| Server | `preventvital_app:create_app()` | `medibot_app:create_app()` | `app:create_app()` |
| Container | `START_APPLICATION=preventvital` | `START_APPLICATION=medibot` | not set |
| Port on a computer | 5000 | 5001 | 5000 |
| `/` | leads to `/overview` | the chat | the chat |
| Session cookie | `preventvital_session` | `medibot_session` | `session` |
| Signing key | `PREVENTVITAL_SECRET_KEY`; the earlier `MEDIBOT_SECRET_KEY` still works, with a notice | `MEDIBOT_SECRET_KEY` | either |
| Data keys | `PREVENTVITAL_DATA_KEYS` or the key file | `MEDIBOT_DATA_KEYS`; PreventVital's, if given, only for reading old chats | both, so that going back works |
| Settings | `PREVENTVITAL_*` | `MEDIBOT_*`; eight for the common database also under the earlier name, with one notice | as before |
| Commands | `flask --app preventvital_app preventvital …` | `flask --app medibot_app medibot migrate`, `maintenance`, `rotate-encryption` | `flask --app app preventvital …` |
| Files below `/static/` | its own | its own | all |

| Finding | Now |
|---|---|
| F1, one start | Three starts. What they have in common is `preventvital/server.py`; neither application imports the other's start |
| F5, one cookie | One name each. MediBot has no sign-in address and never reads the cookie of a sign-in |
| F10, one set of keys (partly) | Own signing key, own data key. Production refuses equal ones. The backup, the list of deletions and the database are common until SEP-4 |
| F13, names of settings | Own names. The old ones stay valid |

**No start without the shared safety part.** Every start stops when `medical_safety` is missing. In production each of the two also stops without the emergency model, the layer for indirect wording, the release state or its keys. MediBot without a database still answers emergencies.

**Nothing was moved.** No table, row, file or key was copied, changed or deleted, and there is no new migration. **Way back:** start with `python app.py` (or leave `START_APPLICATION` unset) and keep `MEDIBOT_DATA_KEYS` set as long as chats written with it exist.

**What a change to separate starts costs:** everybody signs in once more, and open chats that were not saved end, because the cookies have new names. Saved chats stay, if MediBot keeps the same host name.

**Found and corrected on the way:** the rule that keeps unreviewed illustrations out of production looked at the address, not at the file. `/static/css/../illustrations/…` returned the picture in every version before this one, the frozen prototype included. The pictures are public domain or openly licensed and hold no personal data; no page linked them this way.

**Two starts at the same moment** on a new local database first failed in the online tests: both built the tables and one stopped. One now waits for the other, and both use the same local key.

**Measured on this change:** 597 stored sentences in two modes give the same decision and reply as before, word for word, with the joint start and with MediBot alone. In the browser: MediBot 42 of 42 checks together and 42 of 42 alone, while PreventVital ran alone beside it with 304 of 304; the joint demonstration 434 of 434. No person has used the separate starts.

**Still in common until SEP-4:** the database with one role, the backup, the service stop and the recovery lock. MediBot loads PreventVital's table definitions, and PreventVital loads the store of saved chats to count and end them. A MediBot with a database of its own is therefore not offered yet. Version and image are SEP-6.

## 20. SEP-4 as built

PreventVital and MediBot keep **one** PostgreSQL database. MediBot signs in to it with a role of its own, and the database refuses it everything that is not on a list.

| What MediBot's role may do | Tables |
|---|---|
| Read, write, delete | Its own four: `conversations`, `messages`, `chat_sessions`, `chat_session_conversations` |
| Add a line, read none | `audit_events` |
| See whether the service is stopped, locked or released | `service_controls`, `release_gate_decisions`, `alembic_version`; `recovery_locks`, where it may also close a database that is older than its records, but never open one |
| See whether a medical text was approved | `knowledge_documents`, `knowledge_claims`, `review_decisions`, `reviewer_credentials`; of `knowledge_chunks`, `review_items` and `audit_seals` only named columns |
| **Nothing** | Every other table: accounts, consents, reports, values, VITA's chats, the sign-in limits. A new table is closed until somebody puts it on the list |

The list with a reason for each entry is [`governance/database_access.json`](../../governance/database_access.json). It is shorter than section 7 planned: MediBot alone counts its limits in memory, so it needs no right on `rate_limits` and cannot clear PreventVital's sign-in limits.

* **Giving the rights:** `flask --app preventvital_app preventvital medibot-access --role medibot` takes everything from the role and gives the list, in one step. With `PREVENTVITAL_MEDIBOT_DATABASE_ROLE` set, `migrate` and the restore tool do it too. The person who runs the server creates the role and its password; the program stores neither.
* **MediBot checks itself.** In production it does not start with a role that can do more, also through one column, a view, another schema, ownership or membership in another role. With less it starts, answers emergencies, shows nothing else and is not ready (`/api/ready`).
* **MediBot no longer changes tables** in the common database. Its `migrate` says when PreventVital's has to run first.
* **Development with SQLite** has no roles, so without a database address each start has its own file: joint `medibot.db` as before, PreventVital `preventvital.db`, MediBot `medibot_alone.db`. **Nothing was moved or copied.** The start names the old file when there is one. In production MediBot refuses a file that holds accounts.
* **Restore exercise with both** (`tests/integration/test_data_border.py`): two people save chats in MediBot, a backup is made, one deletes the chat, the database is lost. After the restore MediBot is closed too and still answers emergencies; at the end the deleted chat is deleted again, the other one is there, and the wall stands. No right is in a backup, so the restore gives them again.
* **Chat numbers:** neither application answers for a conversation number of the other.

**What the wall does not do**

* PreventVital's role owns the tables. It must delete old chats and make the backup, so it can reach MediBot's rows. It cannot read their text when MediBot uses its own key.
* The **joint start** (`app.py`) is one program with one role. The wall exists only when each application runs alone.
* MediBot can add false lines to the audit log, and reads names and registrations of reviewers and the free-text reasons of releases and stops. None of this is about patients.
* The directory with the list of deletions is common. Whoever takes over MediBot's server could damage that list; the hourly encrypted copy (`tools/backup.py ledger-copy`) is the protection. Give MediBot only that directory, not the one with the reports.
* A MediBot with a **database of its own** is still not offered: that would move chats and needs its own approved plan (section 7).

**Way back:** give MediBot PreventVital's database address again only with the joint start (`START_APPLICATION=both`). `DROP OWNED BY medibot; DROP ROLE medibot;` removes the role; it owns no data. There is no migration to undo.

## 21. SEP-5 as built, and F11

**Every entry of the governance now names its application.** Nothing was approved, closed or removed.

| Entry | State |
|---|---|
| Capabilities, gates | Each capability belongs to PreventVital, MediBot or both. Saved MediBot chats have gates of their own (`medibot_conversation_memory`); before, one release opened the saved chats of both |
| Intended use | Two drafts: [PreventVital](../../governance/intended_use.json), [MediBot](../../governance/intended_use_medibot.json). A new version of one makes only the decisions of that application out of date, and of what both share |
| Claims | Each names its application |
| Hazards | All 83 stay open and say `not_assigned`. Dividing them is a safety officer's work |
| Emergency stop | Can be set for PreventVital, MediBot or both. Without a choice it means both, as before; so does the server setting. Entries from before count for both |
| Starting again | A second administrator, for each application on its own |
| Restore | Only while both are stopped |

* **Emergency help answers during every stop** and needs no gate, in both applications.
* All gate decisions made before this step are out of date, so everything stays closed. No real decision existed.
* **Way back:** migration 0025 can be undone. It refuses while only one application is stopped, because the old table could not say so.

**F11, decided by the owner:** PreventVital and VITA no longer search, list, open or cite the 78 entries of MediBot. They stay complete in the database for MediBot and for their clinical review. An answer VITA saved with such a source is withheld in production. The tools that measure the shared search still include the entries, so that older results stay comparable; production ignores that switch.

## 22. SEP-6 as built

**Each application now has its own image, version, tag and release list. Neither is released, and nobody has authorized a release.**

| | PreventVital | MediBot |
|---|---|---|
| Image | `docker build --target preventvital` | `docker build --target medibot` |
| Pages of the other application | not in the image | not in the image |
| Version today | `0.13.0-R1-rc.1` | the same number, from here on its own |
| Tag, once a release is authorized | `preventvital-v…` | `medibot-v…` |
| Release list | [release_eligibility.json](../../governance/release_eligibility.json): 8 open points | 8 open points |

* **An image of one application refuses to start the other.** Without `--target` the image holds both, for development; it can never carry a release tag.
* `python tools/release_check.py medibot --commit <sha>` says why an application may not be released. An authorization counts for one application, one version and one commit. The **test release** of one leaves the other locked (`tests/assurance/test_two_releases.py`).
* **Tests by group:** `python tools/split_tests.py --group medibot` (4 files), `preventvital`, `shared`, `joint`.
* **What a change runs:** everything, with one exception. A stacked request that changes nothing but MediBot's own files leaves out the tests that are PreventVital's alone. Every push, every request into `main` and every doubt runs everything. No required check was removed.

**Still in both images:** the Python packages `preventvital/` and `chatbot/`, because the two share one database description and one emergency decision, and the 78 entries, from which that decision reads names of medicines. Their addresses are not served.
