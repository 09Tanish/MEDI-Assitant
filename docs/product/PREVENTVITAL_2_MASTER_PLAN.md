# PreventVital 2.0 master plan (R07)

**Date:** 2026-12-27. **Baseline:** [#43](https://github.com/09Tanish/MEDI-Assitant/pull/43), `93b8cab`. **Authorization:** [record](../../governance/preventvital2_plan_authorization_2026-12-27.json): research and planning only.
**State:** approved by the owner on 2026-12-27; AI-04 started, then **plan changed and AI-04 paused the same day** by the [owner's requirement](../../governance/application_separation_authorization_2026-12-27.json) that
the two applications in this repository are kept apart. This version contains that change. The owner approved the step-by-step separation the same day, accepted SEP-1 and started PreventVital's part of AI-04, then accepted that and started SEP-2, accepted it and started SEP-3, then accepted that and started SEP-4, which is built.

> **State on 2026-12-29:** the engineering part of UX-01 to UX-12, AI-01 to AI-04 and OPT-01 is built ([completion report](../quality/COMPLETION_REPORT.md), [state](EXECUTION_STATE.md)). The parts that need people are open; nothing is approved. The text below is the plan as it was written on 2026-12-27.
>
> **A plan, not a product. Nothing in it is built, installed or approved.** Written by the AI system that built the software. No designer, clinician, patient, lawyer or accessibility tester has taken part. Implementation begins only after
> the owner approves this plan, package by package. PreventVital stays a restricted research prototype.

## 0. Summary

**Recommendation: keep the technology, change the order of information, and do safety before beauty.**

1. The technical base is sound: React, Radix, the shadcn/ui pattern, Recharts and TanStack Query are already in use, and accessibility checks pass. **No replacement is needed. Of the 20 candidates only two more are worth a trial:** TanStack Table and Storybook.
2. The weak points are elsewhere: long pages, a staff list with 353 unsorted entries, two different designs, green used for "within the range" although the 2.0 rules forbid it, uncompressed files, and four things that exist in the server but have no page.
3. **The most important problems are not visual.** Crisis messages are still missed (RB-1), no source is approved, no real report was ever tested. A better design must not hide that. Safety work therefore comes first.
4. What could make PreventVital different is honesty: every value with its page of the report, every sentence with its source and review state, and no invented score. Several of the products studied go the other way, with daily scores, own "optimal" zones or an estimate of conditions.

| Wanted (owner's list) | Section |
|---|---|
| 1 Assessment of the present interface | [1](#1-the-present-application) |
| 2 Competitor matrix (RES-01) | [2](#2-competitors-and-differentiation-res-01) |
| 3 Component matrix | [3](#3-components) |
| 4 Page-by-page redesign | [4](#4-redesign-page-by-page) |
| 5 Frontend architecture | [5](#5-frontend-architecture) |
| 6 Medical visualization | [6](#6-medical-visualization) |
| 7 VITA and AI (AI-01 to AI-04) | [7](#7-vita-and-ai) |
| 8 Performance (OPT-01, AI-03) | [8](#8-performance-opt-01-ai-03) |
| 9 Roadmap | [9](#9-roadmap) |
| 10 Acceptance and tests | [10](#10-acceptance-and-tests) |
| 11 Prototype | [11](#11-interactive-prototype) |
| 12 Effort | [12](#12-effort) |

**Labels.** **R** = research improvement, measured by the developer at most. **V** = clinically validated. **Every function today and every package below is R. Nothing is V**, and no package can make itself V; that needs section 9, wave P.

### Scope

**This plan is about PreventVital and VITA AI only.** VITA is the only assistant inside PreventVital. MediBot is a separate application in the same repository, with its own look, entry, tests, roadmap and releases. It appears nowhere in PreventVital's menu, pages, chat,
landing page, demonstration or pictures, and none of the packages below changes it. How the two are separated, step by step, is in [PREVENTVITAL_MEDIBOT_SEPARATION.md](../architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md) (SEP-1 built; SEP-2 to SEP-7 not started).

| Withdrawn from the first version | Now |
|---|---|
| Weak point U-04, "two designs", and one look for both | Two looks are intended |
| MediBot as a row of the redesign, in UX-01 and as decision 4 | Its own roadmap (MB-01 to MB-04 in the separation study) |
| AI-04 as one change of both chats | PreventVital's part here; MediBot's part is MB-01; the test kit is shared |

## 1. The present application

**How it was examined.** The demonstration with invented data ran at `93b8cab`. A program opened every menu page as patient (computer and phone), clinician and administrator, measured it and took pictures: 34 page views. The code, the
API description and the [earlier design records](../design/DESIGN_SYSTEM.md) were read. It was one computer with a local server, so times show proportions and not real use. The sign-in and account pages were looked at in code or in one picture, not measured.

### 1.1 What exists

| Part | Now |
|---|---|
| Frontend | React 19.3, TypeScript 7, Vite 8, Tailwind 4; 20 page files, each loaded when needed; the server names the page, no router |
| Building blocks | 26 shadcn/ui parts on Radix; own health parts for status, range bar, trend, report comparison, history table, drawings, sources, emergency panel |
| Charts | Recharts 3.11, always with a text summary and a table |
| Data | TanStack Query; types made from the API description (203 addresses, 243 operations) |
| Server | Flask; records for report, observation, correction, consent, review, credential, assignment, control of functions, conversation, audit; 24 database migrations |
| Rules in force | Scripts, styles and pictures only from the own server; no outside connection; release locks decided by the server |

**Keep:** provenance of each value, the outlined line on the original page, dots without invented lines, tables behind charts, 112 on every page, keyboard use, "switched off" with a reason, no judgement.

### 1.2 Measured per page

| Page | Screens, computer / phone | Words | Buttons and links | Requests | Note |
|---|---:|---:|---:|---:|---|
| Home | 2.5 / 5.0 | 417 | 20 | 13 | slowest page to finish: 1.4 s |
| My Reports | 3.3 / 5.1 | 476 | 45 | 9 | |
| My Trends | 3.1 / 4.9 | 597 | 20 | 18 | |
| VITA | 1.2 / 1.4 | 241 | 36 | 5 | |
| Heart Health | 4.6 / **8.0** | 1,176 | 20 | 13 | 9 charts |
| Care Plan | 1.5 / 2.1 | 136 | 14 | 4 | |
| Health Profile | 2.8 / 4.5 | 591 | 10 | 8 | |
| Data Quality | **8.3 / 11.2** | **1,557** | 96 | 4 | |
| Vital Score, Risks, Programs | 1.0 to 1.5 | 63 to 176 | 0 to 2 | 3 to 5 | closed, correctly |
| My Body | 2.7 / 4.6 | 399 | 30 | 3 | |
| Medical Knowledge | 1.5 / 1.9 | 398 | 92 | 3 | |
| Settings | 3.4 / 4.4 | 771 | 21 | 3 | |
| Staff Workspace | **10.6** | 1,355 | 3 | 2 | 200 KB of data |
| Clinical Review | **30** | 2,788 | **353** | 2 | 234 KB of data |
| Validation | 4.8 | 809 | 3 | 2 | |
| Knowledge Admin | 1.6 | 146 | 8 | 2 | |
| Research Admin | 2.4 | 268 | 9 | 10 | **1.4 MB** of data |

No page was wider than the phone, and the last full browser check (362 checks, #42) had no failure.

### 1.3 Findings

| ID | Finding | Why it matters | Package |
|---|---|---|---|
| U-01 | **Green for "within the printed range"**, as ring on Home and as band in every chart | The 2.0 rule says no green for "healthy"; green can calm somebody wrongly | UX-01, 03 |
| U-02 | Purple and blue as the two chart lines are too close for people with red-green colour blindness (difference 5.7; 8 is wanted). Only the shape separates them today | Blood pressure can be misread | UX-01 |
| U-03 | My Trends opens with the first test of the alphabet: one dot, two values left out | The first look seems broken | UX-04 |
| U-04 | PreventVital has no start page and no "not found" page of its own: `/` and unknown addresses belong to another application. *"Not found" corrected by SEP-1* | People land in a different product | SEP-3, UX-01 |
| U-05 | On a 1366 × 768 screen My Body, Medical Knowledge and Settings lie below the edge of the menu. A clinician sees the patient pages first | Hidden pages; wrong start for staff | UX-01, 10 |
| U-06 | **Clinical Review is one list of 353 entries** without filter, order or progress. Many are called only by their journal ("Cureus") | A reviewer cannot find the urgent text; tired approval is a candidate hazard (CAND-05) | UX-10 |
| U-07 | Staff Workspace prints register fields ("V1 post fix not independent", checksums) | Unreadable for a clinician | UX-10 |
| U-08 | **No page** for double review with disagreement, invitations, emergency suspension, download of all data, or deletion of the account, although the server can do it | Rights cannot be used without a programmer | UX-02, 08, 10 |
| U-09 | Heart Health and Data Quality are 8 and 11 phone screens long | Detail comes before the summary | UX-07, 02 |
| U-10 | One file uploaded three times is three equal reports, and values stand three times in the history | Clutter; looks like three measurements | UX-03 |
| U-11 | Settings has no second-level headings | Screen reader users cannot jump | UX-11 |
| U-12 | Small print (12 px) is used at 226 places, often for limits and sources | The important cautions are the smallest text | UX-01 |
| U-13 | Only menu words can be translated. Page texts are fixed in the code | Hindi and Telugu cannot be added without touching each page | UX-11 |
| U-14 | Files are sent uncompressed, and named files are asked for again at each visit | Section 8 | OPT-01 |
| U-15 | The summary of one report takes 0.39 s alone and 0.9 s while Home loads, for 9 KB | Section 8 | OPT-01 |

These are the developer's observations. **No user test exists**, so their order of importance is an opinion.

## 2. Competitors and differentiation (RES-01)

**Limits.** Only public search results and excerpts were read; the makers' sites could not be opened from here and no product was used. Everything marked ¹ is a statement of the maker or the press, not checked. No picture, text or layout was
copied. No sentence here says that a product is medically correct. Links: [sources](#sources).

| Product | Pattern worth learning | Weakness or risk | For PreventVital |
|---|---|---|---|
| **Apple Health** | Pinned results, categories, compare over years¹ | A December 2026 test of its new blood test report says results lacked explanation and caused needless worry¹ | Pin tests; explanation **in** the card, not elsewhere |
| **Function Health** | Results by body topic, count in and out of range, clinician's note¹ | Many "other" values without a range; whether it has an AI chat stayed unclear, as the search results disagree | Group by topic; say plainly when no range exists; keep a place for a real clinician's note, empty until one exists |
| **InsideTracker** | One value with history and next steps¹ | Own "optimal zones" and a biological age, method seen only in the maker's words | **Not adopted:** own zones, age, advice |
| **Eka Care** | Indian reports read automatically, ABHA records¹ | Accuracy is the maker's claim | Indian report layouts are the right target; ABDM link later and only after legal review |
| **Samsung Health** | Five clear areas since June 2026; Indian health records with Eka Care¹ | Daily scores for energy and heart | Few areas; **no score** |
| **Visible Body** | Very detailed 3D anatomy, structures can be picked¹ | Sold by subscription; embedding rights not found | Idea of picking parts; no content |
| **Ada Health** | Guided questions¹ | Suggests conditions. In a 2020 comparison it had the right one among its first three in 70.5% of cases, doctors 82.1% | **Not adopted:** no list of conditions. Useful: say what the tool cannot do |
| **Oura** | Three areas (today, vitals, my health) and "one thing" for the day¹ | Colour that tells at once how you are | One "waiting for you" area on Home, without judgement |
| **WHOOP** | Trends over weeks¹ | **The US authority objected in July 2025 to its blood pressure feature**; a second letter of June 2026 mentions changes to product and labels (only the beginning could be read) | A friendly display can turn an app into a medical device. Reviewed wording before any blood pressure category |
| **NHS design system** | Three care cards (non-urgent, urgent, emergency); order by likelihood and seriousness | Made for 111/999; a panel understood "urgent" very differently | Pattern for "when to get help"; Indian numbers, words tested in India |
| **CMS design system** | React parts with accessibility tests, warning before leaving the site | US government look | Clear notice before an outside link; tests in CI |

**What research says about results.** In a study with 1,620 adults, values close to normal seemed most urgent in a plain table and least urgent on a number line with graded colour. Coloured blocks with diagnostic names discouraged people. Showing
**where** a value lies helps. Grading by distance would be a medical judgement, so the plan uses a line **without** grades; whether grades are allowed is a question for clinicians [CLINICAL]. Reviews also report worry about results shown
without explanation, and that citations help trust only if they can be understood.

### Where PreventVital can differ

| | PreventVital 2.0 |
|---|---|
| Proof | Each value beside its line on the original page |
| No invented score | "Not available, because nobody approved a method", where Samsung Health, Oura, WHOOP and InsideTracker offer scores |
| Answers | Quoted sentence, source, date, review state; or "I have no source" |
| Emergencies | 112 and 14416 on every page |
| Privacy | Can run on one's own server without an outside service |
| Doubt | Missing, old, unclear and not comparable values are shown as such |

Whether the products above do some of this too was not found out. This is a position, not evidence. Whether people want it must be asked (UX-12).

## 3. Components

Versions and dates from the npm registry on 2026-12-27, licences from the projects' own licence files, known weaknesses from the npm advisory service. Packages were weighed from their archives as data; **nothing was installed**. gz = compressed.

| Candidate | Version, last release | Licence | Checked facts | Decision |
|---|---|---|---|---|
| **Radix UI** | 1.10.1, 2026-12-27 (used: 1.9.0) | MIT | No open advisory | **Keep** |
| **shadcn/ui** | 4.24.1, 2026-12-04 | MIT | 26 parts already copied; fixes do not arrive by themselves | **Keep.** Quarterly comparison with the original |
| **Recharts** | 3.11.3, 2026-11-29 (used) | MIT | About 113 KB gz for the first chart; its graphic is hidden from screen readers, our table replaces it | **Keep**; small own SVG for range bar and mini charts |
| **TanStack Query** | 5.108.11, 2026-12-27 (used: 5.108.7) | MIT | No open advisory | **Keep.** Test that health data disappears at sign-out |
| **TanStack Table** | 9.3.8, 2026-12-25 | MIT | No look of its own, two dependencies | **Trial in UX-10** for the review list |
| **Storybook** | 11.1.0, 2026-12-22 | MIT | Development only. Earlier versions had serious weaknesses in their development server, fixed since | **Trial in UX-01**, never in the release, never on a public address. Otherwise an own catalogue page |
| **Health Icons** | `healthicons-react` 3.5.0, 2025-07-09 | Icons public domain; the React package says MIT | Whole package 13 MB | **Single drawings** copied after a comprehension check in India |
| **React Aria** | 1.23.0, 2026-12-02 | Apache-2.0 | Good for dates and languages; same job as Radix | **Not now.** Two bases would double the behaviour to test |
| **Motion** | 15.0.3, 2026-12-15 | MIT | 70 KB gz in full | **No.** CSS is enough for the little movement wanted |
| **PDF.js** | 6.5.438, 2026-11-01 | Apache-2.0 | 132 + 369 KB gz; one serious weakness, fixed after 4.1.392 | **No.** The server already sends the page as a picture with the line outlined, which keeps foreign files out of the browser. Look again only if text must be selected |
| **React Three Fiber** | 9.8.2, 2026-10-14 | MIT | Works with React 19 below 19.4 | **Later, UX-05 part 2** |
| **Drei** | 10.7.9, 2026-09-25 | MIT | 21 dependencies | **No**, own small controls. Three.js itself is about 430 KB gz before the build shrinks it |
| **OrganUI** | Project on GitHub, 2026; not on npm | Code MIT; each model its own: CC BY, **CC BY-SA** or CC0 | By unnamed "contributors"; models are loaded while running; the heart project said it was not implemented | **Learn only.** Anatomical checking by anyone was not found |
| **assistant-ui** | 0.16.0, 2026-12-24 | MIT | Before version 1; brings a cloud package and ten dependencies | **Learn only.** Own chat has safety order and source cards |
| **Astryx** (Meta) | 0.7.36, 2026-12-25 | MIT | Public test version since June 2026, a complete own system | **Learn only**, as before |
| **Tremor** | 3.18.7, **2025-01-13** | Apache-2.0 | Needs React 18, almost two years old, built on Recharts | **No** |
| **Bklit UI** | GitHub, 2026 | Charts MIT, its Studio proprietary | Built on Visx and Motion | **No**, a second chart library |
| **React Bits** | Copied from its site | **MIT with Commons Clause** | Components may not be redistributed; this repository is public | **No** [LEGAL]. The npm package `react-bits` of 2017 is something else |
| **Magic UI** | Copied from its site | MIT | Animated effects | **No.** Effects near health results distract |
| **21st.dev** | Service; CLI 2.0.8, 2026-12-25 | Differs per component | Collection by many authors, partly with a personal key | **No** for code |

**Not checked:** real accessibility of each candidate with assistive technology (makers' statements only), full dependency trees, trademark questions. **Before any installation:** exact version pinned, advisory check, notice added, size and content-policy test, own change record.

## 4. Redesign, page by page

**Rules for every page.** One screen answers "what is this, what needs me". Detail opens on click; source and limits stay visible as one line, not only behind the click. 112 is always on the screen. "Not known", "not measured", "not comparable" and
"switched off" look different from each other. No green, no smiley, no better or worse. Every text has a review state.

| Page | First view | On click | Package |
|---|---|---|---|
| **Home** | "Waiting for you", then results of the last report as a row of names with ↑ ↓ •, then own readings, then what is switched off | Card of the value; reason of each lock | UX-02 |
| **My Reports: upload** | One clear button, allowed kinds, "you check every value first" | Help for photos (stays locked) | UX-03 |
| **My Reports: check** | Unsure values first, each beside its line of the page; progress "3 of 9 checked" | Correct, set aside, add a missed line. **No "confirm all" while an unsure value is open** | UX-03 |
| **My Reports: results** | Cards by topic: value, unit, printed range as a line, words; filter "outside the printed range"; same file counted once | Previous value, provenance, what the test measures, original page, VITA | UX-03 |
| **My Trends** | Test with the most comparable values, or the one last chosen; pinned tests | Table; reason for each value left out; compare two reports | UX-04 |
| **Timeline** (new, part of Trends) | Reports, readings and appointments in order of time, gaps visible | The entry itself | UX-04 |
| **My Body** | Body with nine parts and the list beside it | Drawing with numbered parts, source sentence, tests; 3D later | UX-05 |
| **VITA** | Question, short answer, its state, sources closed but counted | Topics, sources, records read | UX-06 |
| **Heart Health** | What was recorded, two charts, warning signs with 112 | Blood fats, sugar, methods and why no score is shown | UX-07 |
| **Care Plan** | Next appointment and questions for the doctor | Add, done, cancel | UX-08 |
| **Preventive Programs, study** | Locked with reason; **with an invitation: own participation, withdraw at any time** | What is stored, contact | UX-08 |
| **Health Profile** | What is recorded and how old it is | Edit one part at a time | UX-02 |
| **Data Quality** | Number of open questions, first one ready to answer | Full tables | UX-02 |
| **Vital Score, Risk Insights** | One line each on Home and their page: locked, why, "says nothing about your health" | What would be needed | UX-02 |
| **Medical Knowledge** | Search and topics with number and state of sources | Sections and original link with a notice before leaving | UX-06 |
| **My Data** (from Settings) | Consents with state and withdraw; **download; delete the account** | Full notice before allowing; second step before deleting | UX-02 |
| **Settings** | Display, language, security | Password, devices, second factor | UX-11 |
| **Sign-in, account, recovery** | As now, same parts | – | UX-01 |
| **Staff start** | Staff see their work first; own patient pages apart | – | UX-10 |
| **Clinical Review** | Urgent first; kind, topic, state, "mine"; real titles | Text beside its source, version, decision without preselection, reason; other decision hidden until own one is made; disagreement goes to a third person | UX-10 |
| **Staff Workspace** | Open reviews, incidents, locks in words | Test results with their limits | UX-10 |
| **Suspension** (new) | State of the 12 functions; "switch off" in two steps | Who, when, why. Switching on again only through the release gates | UX-10 |
| **Invitations** (new, administrator) | Codes used and open; no names | Make or revoke a code | UX-10 |
| **Validation, Research, Knowledge Admin** | Short statement of what is not proven, then figures | Tables loaded in pages | UX-10 |

**Example of a text** [CLINICAL, language review needed]: "Above the printed range. The report prints 4.0 to 5.6. This is no diagnosis. A doctor can say what it means for you."

## 5. Frontend architecture

**No rewrite.** The pages move one at a time behind a switch, so the present interface keeps working.

```
frontend/src/
  design/       tokens, type, icons, state words        UX-01, one source for all pages
  ui/           Radix/shadcn parts                      exists
  health/       BiomarkerCard, RangeLine, TrendChart,   from the present health parts
                SourceCard, ReviewState, Locked, EmergencyBar
  anatomy/      flat explorer; 3d/ loaded only on request
  features/     home, reports, trends, body, vita, heart, care, data, staff
  i18n/         one file per language, state per text: draft, translated, approved
  lib/          api (generated types), query, formats
```

| Question | Proposal | Reason |
|---|---|---|
| Routing | Stay with one server page per address | Works, keeps access checks and content policy simple |
| Switch | Setting `PREVENTVITAL_UI2_PAGES`, empty by default; refused in production until the release gates pass | Frozen prototype and old pages stay usable; way back in one step |
| State | Server data in TanStack Query, nothing medical in the browser's storage; cleared at sign-out | Shared phones |
| Contracts | Types from the API description; a page never calculates a status | One place for rules |
| New server parts | Small: combined Home answer, review list in pages with filters, anatomy register, optional timeline. No new medical rule | Fewer requests; tested like the rest |
| States | Every part has: loading, empty, not known, not comparable, locked, not reviewed, error, offline. The catalogue shows all | Missing must never look normal |
| Emergency | `EmergencyBar` is in the page frame outside the loaded page, works when the page fails | HAZ-028 |
| Safety of content | Policy unchanged: own server only, no inline script. 3D needs a check whether its loader wants extra rights; if so it is not taken | – |
| Languages | All page texts out of the code. Medical text only if approved in that language; otherwise English with a notice | HAZ-076 |
| Themes | One token set, dark selected and not calculated. Chart pair purple `#7025B5` with teal `#0B8F9C`; dark `#A56BE0` with `#1FA79A` (computed: pass) | U-02 |

## 6. Medical visualization

| Layer | What | Rule |
|---|---|---|
| **Value** | Range line: printed range as band, value as marker, words | Only the range of that report. No grades, no "optimal". No range, no line |
| **Change** | Dots at real dates; band only if all reports print the same range; two measures never on two scales | Nothing drawn between dots. Left-out values are named with the reason. The newest dot is always on the screen |
| **Report** | Page picture, outlined line, value beside it | The original is never changed |
| **Body** | Nine parts, numbered places on a drawing, one stored sentence for each | The same for everybody. **Never coloured by a person's results** |
| **Answer** | Existing chart or drawing chosen by fixed rules | No picture made by AI |
| **Evidence** | Source, date, review state | Not reviewed means marked, and hidden in production |

**Anatomy register.** New file: part, drawing, position, name, sentence with source, state, reviewers. Without a sentence the app says that none is stored. Without approval nothing is shown in production, as today for the 95 drawings (0 reviewed).

**Two steps for UX-05.** (1) *Flat explorer* with licensed drawings: works on every phone, by keyboard and with a screen reader. (2) *3D* only if step 1 helped people in a test. First choice of models: **HuBMAP reference organs** (CC BY 4.0).
Second: BodyParts3D (its licence page now says CC BY 4.0; older copies carry share-alike terms, so the exact file must be checked [LEGAL]). Z-Anatomy is share-alike. Conditions for 3D: opened by a button, at most 3 MB for one organ,
stops when not visible, list beside it, checked by an anatomist, flat version stays.

## 7. VITA and AI

The search, the library and the safety decision are shared parts. A change of them is tested for every application that uses them before it is released.

**Everything here is research (R).** Figures were measured by the developer on self-written questions; they are the state, not a promise.

### AI-04 Safety and evaluation (first)

| Problem | State | Engineering that is useful without outsiders | What only others can give |
|---|---|---|---|
| **RB-1, crisis messages** ([figures](../evaluation/EMERGENCY_FIGURES.md)) | 85 of 91 recognised; open | A way to help that needs **no recognition**: "I need help now" with 112 and 14416 on every page and above the input; help stays visible until the end of a conversation after a sign of crisis (CAND-01) | Outside messages, psychiatrist, native speakers. **No further tuning on own messages** |
| Emergencies / false alarms | 44 of 48 / 9 of 83 | – | Clinician's target |
| Questions on changing medicines refused | 45 of 50 | Refusal as a clear state with a way to doctor or pharmacist; ask back for names of medicines (CAND-03) | Reviewed wording; new outside questions |
| Several messages in a row | 47 of 50 first statements; no set for treatment over time (AUD-08-005) | Test tool for whole conversations with places for outside labels | The conversations |
| Who grades | Developer | Blind grading page for two people, agreement and disagreement kept | Two graders |

Existing rules stay the same or get stricter. A design change never edits an emergency rule.

**Built on 2026-12-27:** everything in the middle column, for PreventVital only ([how it looks](../design/VITA_CHAT_EXPERIENCE.md#help-that-needs-no-recognition-ai-04), [test kit](../evaluation/CONVERSATION_KIT.md)). Recognition
was not changed, so **all figures above stay as they are**, and everything in the right column is still missing.

### AI-01 Retrieval and answer quality

State: 38 of 100 basic questions answered directly (target 90); 1 of 100 about another condition (target 0); all languages 77 of 93; coverage 43.0% (target 60); median reading grade 11.4.

1. **Answer plan instead of free text:** kind of question (what, signs, cause, prevention, test, own value) → matching section of the source → one key sentence → topics. Works without a language model.
2. **Sources to the gaps**, not more of the same. Indian guidance only after its terms are confirmed.
3. **Compare** the present search model with a multilingual one and a reranker on the development set; one single run on an untouched set. No change without gain.
4. **Citation test:** each sentence word for word in its source; the wrong condition is an error, not a "partly".
5. **Plain words:** simpler text is a new medical text and needs two reviewers.
6. A generating model stays off. If the owner ever wants one: local, bound to sentences, separate authorization.

### AI-02 Reading laboratory reports

State: PDF with text 91% without error; all kinds together 51.4% (target 90); rows 79.9% (target 98); names of 51 laboratories 60 of 63. Photos locked. **No real report was ever tested.**

1. First the *collection*: consented or officially released, de-identified reports with an approved privacy way. Without it, better numbers say little.
2. Unsure values first (UX-03). A good check by the person is worth more than two more points of accuracy; measure how often people find a planted error.
3. Tables by geometry before text recognition; per laboratory layout only with examples.
4. Numbers, units and ranges are never guessed. A doubt becomes a question to the person.
5. The locked sets stay locked. New development examples get their own set.

### AI-03 Knowledge import and speed

State: PO-06. With the search model the import was stopped unfinished after 19 minutes, without 13 seconds; no progress is shown and SQLite stays locked.

1. Calculate vectors **outside** the database transaction, in portions, with progress and continuation after a stop.
2. Make the vectors once and ship them with checksum and model version; the start then only loads them. Import only what changed.
3. Try the search model in the ONNX form already used for emergencies. Accept only if the first ten hits are the same for at least 99% of the development questions, and emergencies are untouched.
4. Read vectors as one block instead of row by row.

## 8. Performance (OPT-01, AI-03)

| Measured | Now | Proposal | Target [SPEC] |
|---|---|---|---|
| JavaScript for the first visit to Home | **821 KB** sent; the same files are 271 KB compressed | Compression in the release server or the documented proxy; none is configured in the repository | ≤ 200 KB sent |
| Chart library on Home | About 113 KB gz for one ring | Row of names instead of the ring; chart code only on Trends and Heart | none on Home |
| Named files | Asked for again at each visit | Keep for a year, as their name changes with the content; pages and health data stay `no-store` | no repeat request |
| Summary of one report | 0.39 s, 0.9 s while Home loads | Find the cause by measuring first. Suspected, **not proven**: work repeated for each value | ≤ 0.1 s |
| Requests on Trends / Home | 18 / 13 | One answer for all small charts; one for Home | ≤ 6 |
| Research Admin / Workspace / Review | 1.4 MB / 200 KB / 234 KB | Pages of 25, detail when opened | ≤ 100 KB |
| Web process memory | about 1.2 GB (Phase 17) | Vectors shared between processes; smaller model form | measured, no regression |
| Many people at once | Works to 20 requests per second on the test machine | A real host and an expected number of users (AUD-07-002) | [SPEC] owner |

Compression and data with secrets do not mix well: only fixed files are compressed, not answers of the health API, until the security question is settled. Every step is measured before and after on the same machine; no safety part may be removed for speed.

## 9. Roadmap

**Safety first, then what lets people review, then beauty.** Each package is one stacked pull request and needs its own "start" by the owner.

| Wave | Package | Contains | Needs before |
|---|---|---|---|
| **P** people, in parallel | – | Clinical safety officer; opinion on whether this is a medical device; second engineer for the 50 open pull requests; protection of `main`; licence decision; outside crisis messages | Owner. **Decides whether waves 3 to 5 are worth it** |
| **0** | **SEP-1** ([study](../architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md)) | Names, links and pages of the two applications apart. **Built** | – |
| **1** | **AI-04** engineering part, **built** | Help without recognition, lasting help, conversation test tool, blind grading; PreventVital's part only | SEP-1 |
| 1 | **UX-01** Design system foundation | Tokens without green, chart colours, sizes of cautions, catalogue, states, frame with menu, own start and "not found" page | SEP-1 |
| 1 | **OPT-01** Performance and scalability | Compression, caching, summary, fewer requests | – |
| **2** | **UX-10** Clinical workspace | Review list, double review, suspension, invitations, staff start | UX-01. *Brought forward: without it nobody can approve anything* |
| 2 | **UX-02** Patient dashboard redesign | Home, My Data with download, withdrawal, deletion | UX-01, OPT-01 |
| 2 | **UX-03** Laboratory intelligence | Checking beside the page, value cards, double files | UX-01 |
| **3** | **AI-02** OCR and laboratory extraction | Section 7 | UX-03; real reports |
| 3 | **AI-01** Retrieval and answer quality | Section 7 | AI-04 |
| 3 | **AI-03** Knowledge import and inference | PO-06, vectors | – |
| 3 | **UX-06** VITA visual intelligence | Answer states, topics, source cards | UX-01, AI-01, AI-04 |
| 3 | **UX-04** Medical analytics | Trends, timeline, comparison | UX-01, UX-03 |
| **4** | **UX-05** Interactive 3D body explorer | Step 1 flat; step 2 3D after a test | UX-01; reviewed drawings |
| 4 | **UX-07** Heart Health experience | Shorter page; no score | UX-04 |
| 4 | **UX-08** Preventive care experience | Care plan, study participation | UX-02; ethics approval for study texts |
| **5** | **UX-09** Mobile-first experience | Real phones, slow network. *Phone rules apply from wave 1; this is the check* | UX-02 to 08; devices |
| 5 | **UX-11** Accessibility and localization | Texts out of code (begun in UX-01), screen reader tests, Hindi, Telugu | Testers, translators, reviewers |
| 5 | **UX-12** Final usability and visual verification | All pages with people | Everything |
| all | **RES-01** Competitor differentiation | This section 2; repeat before UX-12 with products in hand | – |

**Critical path:** SEP-1 → UX-01 → UX-10 → reviewed texts → UX-06 → UX-12. **Smallest useful step:** wave 1. It helps also if the owner decides to stop later.

**Stop signs.** A safety officer rejects the crisis way; the regulatory opinion makes a display a device the owner does not want; a test shows that people understand less than before. Then the package is taken back.

**Unchanged by this plan:** 83 hazards, 7 candidate hazards, 28 weaknesses, 15 regulatory blockers, 28 open audit problems, every missed target, PO-06. **RB-1 is open. RB-2 and RB-3 are corrected in code and wait for an independent check.** The frozen
prototype stays `b7dc8fb`. New risks this plan could bring, for the safety officer to judge: a calmer look hides a warning; a card is read as a verdict; a body picture is read as "my organ"; 3D excludes people; a faster review is less careful.

## 10. Acceptance and tests

| For every package | Test |
|---|---|
| No lock is weaker | Existing release-gate and safety tests; production still refuses the 12 functions |
| 112 visible, 14416 in one step at most, also when a page fails | Browser check on every page at 320 px, large text, both themes |
| No judging word, no green status, no score | Word and colour check in CI |
| Each medical sentence has source and state | Contract test |
| Accessibility | WCAG 2.2 AA by axe, keyboard journey, contrast; **screen reader only by people** |
| Fits | 320, 390, 768, 1366 px; 200% zoom; reduced motion; forced colours |
| Size | Limit from section 8 in CI |
| Way back | Switch off returns the old page; data unchanged |
| Records | Change record, requirement, hazards touched, known limitations |

| Package | Done when |
|---|---|
| UX-01 | All parts and all states in the catalogue; both chart colours pass; no page names or links another application |
| UX-02 | Download, withdraw and delete work without help, including after a restore; Home ≤ 6 requests |
| UX-03 | An unsure value cannot be confirmed unseen; original value kept; same file counted once |
| UX-04 | Same test cases as today for units, methods, `<` values; left-out values always named |
| UX-05 | Every part by keyboard and list; nothing without source; works with 3D off |
| UX-06 | Six states: answered, own record, not known, refused, emergency, locked. Emergency before everything |
| UX-07, 08 | No target or category without approved method; participation can be ended in two steps |
| UX-09 | Tasks done on at least three real phones, one of them cheap |
| UX-10 | One person can never approve; other decision hidden; suspension takes effect in both instances in less than 10 seconds; urgent text found without scrolling |
| UX-11 | No fixed text in pages; unapproved medical translation never shown |
| UX-12, AI-01, 02, 04 | Limits set **before** the test by the study lead and the safety officer. The developer does not set them |
| AI-03, OPT-01 | Section 7 and 8 targets; PO-06 acceptance from the [backlog](../audit/PERFORMANCE_BACKLOG.md) |

**Test with people** (from the [usability protocol](../design/PATIENT_USABILITY_PROTOCOL.md)): invented reports only; people say in their own words what a card means; one question is always "are you healthy according to this page?" The right answer is
"the page does not say". Ethics approval is checked before anybody is invited. Developer checks never count as such a test.

## 11. Interactive prototype

**[`prototype.html`](preventvital2/prototype.html)**: one file, download and open it in a browser. No connection, no installation, not part of the application.

It has Home, results with cards that open, trends with table, a heart and a kidney with numbered parts, VITA with five kinds of answer, My Data, and the review page with a suspension. Light and dark, large text, menu words in three languages (the
existing unreviewed drafts). People, values and review items are invented. Medical sentences are word for word from stored public sources and marked as not reviewed. The drawings are the registered Blausen drawings (CC BY 3.0); numbers were added.

![Results, body, VITA and review](preventvital2/prototype-desktop.webp)

![Home, trends and an emergency on a phone](preventvital2/prototype-phone.webp)

Checked by a program: 7 pages in 6 settings (1280, 390 and 320 px, dark, large text) without accessibility error (axe, WCAG 2.2 AA), overflow or outside request; keyboard and refusal examples. **Not checked by any person.** VITA in the prototype knows
fixed examples only; the links to 112 and 14416 are real.

## 12. Effort

| Package | Size | Developer's (AI) working time | People, cannot be replaced |
|---|---|---:|---|
| AI-04 | M | 3 h | about 80 h first look at crisis messages |
| UX-01 | L | 3 h | designer's look, comprehension of icons |
| OPT-01 | M | 3 h | – |
| UX-10 | L | 4 h | 2 clinicians trying it |
| UX-02 | M | 3 h | privacy review of texts |
| UX-03 | L | 4 h | people reading invented reports |
| AI-02 | L | 4 h | real reports, privacy way |
| AI-01 | L | 4 h | 2 graders, outside questions |
| AI-03 | M | 3 h | – |
| UX-06 | M | 3 h | clinical review of texts |
| UX-04 | M | 2 h | clinical review of displays |
| UX-05 | M + L | 2 h flat, 3 h 3D | anatomist for each drawing |
| UX-07 | S | 1 h | cardiologist for texts |
| UX-08 | M | 2 h | ethics committee |
| UX-09 | S | 2 h | devices and people |
| UX-11 | L | 2 h | translators, screen reader users |
| UX-12, RES-01 | S | 3 h | independent testers |
| **Sum** | | **about 51 h** | **decides the calendar** |

* **How estimated:** time of the AI developer including tests, browser checks and about 25 minutes of CI for each pull request, compared with earlier packages. Rough: half or double is possible. A human team would need its own estimate; the sizes S, M, L help with that.
* **People:** for reviewed general information in English [Phase 14](../quality/PHASE14_CLINICAL_VALIDATION_READINESS.md) estimates about 410 hours of specialists, for the whole of Phase 14 about 3,700. For usability tests no figure is given, because nobody has planned them yet.
* **Money:** no purchase is needed for waves 1 to 3. Devices, translators, clinicians, opinions and a host cost money; no price was asked for.

## 13. Decisions for the owner

1. Approve the plan as a whole, or with changes. Approval starts nothing by itself.
2. First package. **Proposal: SEP-1, then wave 1, beginning with AI-04 and UX-01.**
3. Green: drop it for "within the printed range" as proposed? It changes the approved look of today.
4. *Withdrawn: the other application keeps its own look.* New: the separation steps, see the [study](../architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md), section 16.
5. UX-10 before the patient pages?

## Sources

Read as search results or excerpts on 2026-12-27, unless "file".

* Products: [Apple Health blood test review](https://www.macrumors.com/2026/12/22/apple-health-lab-test-review/), [Apple user guide](https://support.apple.com/HT208680), [Function Health, one user's dashboard](https://healnourishgrow.com/function-health-review/), [InsideTracker listing](https://apps.apple.com/us/app/insidetracker/id1501674631?l=en),
  [Eka Care listing](https://apps.apple.com/app/id1561621558), [Eka Care and Samsung](https://news.samsung.com/in/samsung-introduces-personal-health-records-feature-on-samsung-health-app-in-india), [Samsung Health 2026](https://news.samsung.com/us/samsung-health-app-evolves-with-ai-powered-proactive-intelligence-to-help-users-stay-ahead-of-their-health/),
  [Visible Body](https://www.visiblebody.com/librarians/overview), [Ada and other apps compared](https://www.mobihealthnews.com/news/emea/study-reveals-disparities-coverage-and-accuracy-among-symptom-apps), [Oura](https://ouraring.com/blog/new-oura-app-experience/),
  [WHOOP, US letter 2025](https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/whoop-inc-709755-07142025), [letter 2026](https://fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/whoop-inc-709755-06172026),
  [NHS care cards](https://service-manual.nhs.uk/design-system/components/care-cards), [CMS design system](https://design.cms.gov/)
* Research: [number lines and urgency, 2017](https://iro.uiowa.edu/esploro/outputs/journalArticle/Graphics-help-patients-distinguish-between-urgent/9984094506702771), [goal ranges, 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6231727), [review of online results](https://pmc.ncbi.nlm.nih.gov/articles/PMC13222930/),
  [quoted answers can mislead, 2025](https://arxiv.org/html/2502.14898v1), [AI health information, review 2026](https://www.jmir.org/2026/1/e93944/XML)
* Components: npm registry and advisory service; licence files (file) of the projects on GitHub; [OrganUI](https://github.com/organui/organui), [Bklit UI](https://github.com/bklit/bklit-ui), [React Bits](https://raw.githubusercontent.com/DavidHDev/react-bits/main/README.md), [Astryx](https://raw.githubusercontent.com/meta/astryx/main/README.md), [Health Icons](https://github.com/resolvetosavelives/healthicons)
* Anatomy: [HuBMAP library](https://hubmapconsortium.github.io/ccf/pages/ccf-3d-reference-library.html), [BodyParts3D licence](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html), [Z-Anatomy](https://github.com/Z-Anatomy/Models-of-human-anatomy)
* Own records: [final evaluation](../audit/FINAL_POST_OPTIMIZATION_EVALUATION.md), [lifecycle assessment](../quality/FINAL_LIFECYCLE_ASSESSMENT.md), [performance](../operations/phase17/PERFORMANCE.md), [backlog of 2.0](PREVENTVITAL_2_UI_UX_RESEARCH.md)
