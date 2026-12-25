# Outside review (audit package 7): who is needed, for what, and how to return it

Nobody named here has been appointed or asked. This page holds one letter for each person, ready to send. `tools/review_kit.py make --out FOLDER`
writes a folder for each: the letter, a page about the reviewer, and forms filled with the project's present texts.

```bash
python tools/review_kit.py make --out ../outside-review
```

```bash
python tools/review_kit.py check ../outside-review/clinical_safety
```

`check` says what is missing. It approves nothing. Returned folders hold names and stay out of the repository, which is public.

## Order of work for the owner

1. **Clinical safety officer.** 83 hazards, every gate and all other reviews depend on this person.
2. **Licence lawyer, privacy lawyer, regulatory professional.** Their answers can change what may be offered at all.
3. **One general physician** for the original chat (78 entries, 50 symptom words, 8 steps), then the sources in the proposed order.
4. **Penetration tester.** Needs a test server; the first four packages of fixes are in.
5. **Language reviewers**, then the **usability specialist** and the **screen-reader users**: they should see approved texts.
6. **Laboratory specialist** with an ethics committee: the longest lead time, so ask early even though the study comes late.
7. **Cardiologist with a biostatistician**, and the **ABDM specialist**: only if the owner wants these functions in the first release.

## For everyone

PreventVital is a health information service for adults in India, not yet offered to anyone. It explains general health topics from cited
sources, organises a person's own laboratory reports, and shows emergency numbers. It does not diagnose and gives no advice on medicines.
It was written with the help of an AI developer; all checks so far come from that developer. That is why you are asked.

* Fill in the empty columns only. Do not change, add, delete or sort lines. Where the answers are fixed words, they are given below.
* No answer is proposed. If you cannot judge a line, say so; do not guess.
* Fill in `reviewer.csv`. State any connection to the project. Somebody who wrote a text cannot review it.
* Use no patient information anywhere.
* Return the whole folder to the owner. Your decision counts only when you record it yourself, signed in, where the service allows it.
  Otherwise the owner files your signed document and the project's record names it.

## Clinical safety officer: `clinical_safety`

**Who:** a registered doctor with training in patient safety. Finding AUD-08-001.

* `scale.csv`: first say what your numbers mean. Nobody has set a scale or a limit.
* `hazards.csv`: for each hazard, `severity_1_to_5`, `probability_1_to_5`, and whether the remaining risk is `acceptable` (`yes` or `no`).
  With `no`, write `what_is_missing`. A second clinician should score the same list alone, before you compare.
* The probability is that of harm to a person, with today's controls. There are no figures from use, because nobody has used the service.
  `evidence_needed` is the developer's proposal of what would have to be shown first; ask for more where you need it.
  Known weak results are in `docs/quality/KNOWN_LIMITATIONS.md`, for example 85 of 91 clear crisis statements recognised.
* `hazard_candidates.csv`: possible hazards that are not in the register. Should each become one? With `no`, write the `reason`.

### Scale
1. What does each severity number from 1 to 5 mean?
2. What does each probability number from 1 to 5 mean, for example one person in how many, over which time?
3. Which combinations are not acceptable, whatever the benefit?
4. Which hazards are missing from the list?
5. Which known results are too weak for any release, whatever the other controls?

## General physician: `clinician_content`

**Who:** a registered doctor in general or internal medicine; specialists for the sources of their field. Findings AUD-02-003 and AUD-02-002.

* `medibot_entries.csv`: the 78 texts of the original chat. `approve`, `correct` (write the correction) or `remove` (write why).
* `symptoms.csv`: the 50 symptom words and the conditions that list them. Is a common or dangerous cause missing? Is a link misleading?
* `cardiac_arrest_steps.csv`: the 8 steps shown when somebody may have no heartbeat.
* `sources.csv`: pages of public health bodies that VITA quotes, in the order proposed for review: `approve`, `reject` (write why) or
  `not_my_field`. Judge whether the page is right, current and suitable for adults in India. You may stop at any line and return a part; the
  form then counts as incomplete, but each recorded decision is valid by itself.
* The order comes from 352 basic questions of the developer, not from use by people. All answers rest on 216 of 1,163 sources; the first 25
  cover 85 of the 319 answers completely, the first 50 cover 140, the first 100 cover 208.
* Record each decision in the service, signed in as clinician. It is tied to the exact wording and expires. Until then production shows nothing.

## Specialists for the medical library: `medical_library`

**Who:** registered specialists, each for the subjects of their field; a second specialist for tier 1. Findings AUD-02-002 and W09.

* `documents.csv`: all 1,163 documents in the order of safety: tier 1 emergency, crisis, first aid and medicines; tier 2 the documents behind
  basic answers; tier 3 subjects with limits and risk figures; tier 4 the rest. `approve`, `reject`, `not_my_field` or `not_read_yet`;
  for all but `approve`, write the reason or who should read it next. The order follows words in the title, so report a wrong place.
* `right_to_use_confirmed` is for the licence reviewer; a doctor writes `not_my_field`.
* `illustrations.csv`: 95 pictures. Is the picture right, is its text for blind readers right, could somebody take it for an instruction?
* What to check in each document: `docs/clinical/phase14/CONTENT_REVIEW.md`.

## Hindi reviewer: `language_hindi`

**Who:** a health professional whose first language is Hindi, plus one reader without medical training. Finding AUD-02-008.

* `safety_texts.csv`: every emergency text of the service. They exist **in English only**. Write the `translation` that a frightened person
  understands at once. Keep the numbers 112 and 14416. Ask the reader to say it back: `understood_by_a_lay_reader` is `yes` or `no`.
* No draft is given, on purpose: a draft by a computer would steer you.
* The service already recognises some emergency phrases in Hindi. That list was written by the developer. If you can, send twenty ways in
  which people you know would describe an emergency, in both scripts. They will be used as a test, not to tune the list first.

## Telugu reviewer: `language_telugu`

**Who:** a health professional whose first language is Telugu, plus one reader without medical training. Finding AUD-02-008.

* The task is the same as for Hindi: write the `translation` of each text in `safety_texts.csv`, keep 112 and 14416, and let the reader say it
  back (`understood_by_a_lay_reader`: `yes` or `no`). No draft is given, on purpose.
* Twenty ways in which people describe an emergency, in Telugu script and in Latin letters, would help as a new test.

## Regulatory professional: `regulatory`

**Who:** somebody who has taken software through the Medical Devices Rules, 2017. Finding AUD-08-003.

* `functions.csv`: for each function, `medical_device` (`yes`, `no`, `cannot_say_yet`), `class` (`A`, `B`, `C`, `D` or `none`) and the `basis`:
  the rule or the section of the guidance. If another wording or another limit would change the answer, write it in the last column.
* Judge against the final guidance on medical device software of the CDSCO, reported to be dated 21 July 2026. The project knows it from
  summaries only and could not open it (see the points marked unverified there). The project's own preliminary view is in `docs/regulatory/REGULATORY_CLASSIFICATION.md`; please form yours first.
* Functions marked `prohibited` or `not implemented` are in the list so that nobody has to guess.

## Cardiologist and biostatistician: `cardiology_statistics`

**Who:** one cardiologist or preventive physician and one biostatistician or epidemiologist. Findings AUD-04-005, AUD-04-003, AUD-01-007.

* `methods.csv`: 16 published models and three methods of the project. First question: is it `needed_for_first_release` (`yes`, `no`, `later`)?
  A method that nobody needs should be left out. With `yes` or `later`, name the clinical owner and the condition, such as a validation study.
* `health_inputs.csv`: may a method read this input (`use`: `yes` or `no`), in which method, and how old may it be? Today the three engines of
  the project read laboratory values only. The connection will be built after your answer, not before.
* `model_limits.csv`: questions about a behaviour of the published equations.
* Existing plan for the study: `docs/clinical/CVD_CLINICAL_VALIDATION_PROTOCOL.md`.

### Model limits
1. In 756 of 16,416 comparisons of the 2013 equations a worse value gives a lower result: HDL and total cholesterol in women (576), age in women (72), smoking in White men aged 79 (108). In Globorisk for India it is 61 of 1,260: smoking in men aged 80 (27) and a higher age (34), mostly of smokers. This comes from the published formulas. Is it acceptable to show such a result to a clinician, and with which words?
2. From which age or range of values should the result be withheld because of it?
3. The service offers no comparison of the kind "your risk if you stopped smoking". Should that stay forbidden?

## Laboratory specialist: `laboratory`

**Who:** a pathologist or clinical biochemist with access to reports of several laboratories, and an ethics committee. Finding AUD-03-005.

* `study_decisions.csv`: what must be fixed before anybody sees a result.
* Needed: at least 200 real reports from 20 laboratories, without names, read by two people who work alone; differences settled by a third.
  Plan: `docs/clinical/LAB_ANALYTICAL_VALIDATION_PLAN.md`, part 4. The reports never enter this repository.
* No real report has ever been tested. Photos stay switched off until 100 real photos have been read well enough (AUD-03-004).

### Laboratory study
1. Which laboratories take part, and who agrees for them in writing?
2. Which ethics committee decides, and is consent of the patients needed?
3. How are names and numbers removed, by whom, and where are the reports kept?
4. Which share of wrong values that the service does not mark is the most you accept? For orientation: if no error is found in n independent values, the true share is below about 3/n with 95% confidence.
5. Which share of lines must be found?
6. How many values are needed, given that values of one report are not independent? (biostatistician)
7. Which tests, forms of report (file, scan, photo) and languages must be in the sample?
8. Who are the two readers, and who settles differences?

## Usability specialist: `usability`

**Who:** a specialist who has run studies with patients, and the participants. Finding AUD-05-001.

* First 5 to 8 people to find problems. Then, after corrections, at least 15 people **in each group**, with Hindi and Telugu speakers and
  people over 60. The groups are yours to define.
* One copy of `session.csv` for each participant, marked with a number, never a name. `result`: `alone`, `with_help`, `not_done` or
  `wrong_and_did_not_notice`. For everything but `alone`, write `what_happened`. The last kind is the most important one to analyse.
* Nobody is asked to write or act out a crisis. Have a contact for support ready for participants.
* Synthetic reports only. Ethics decision, consent and payment of participants are to be settled first. More tasks and measures:
  `docs/design/PATIENT_USABILITY_PROTOCOL.md`. Where the two differ in numbers, this page counts.

### Critical tasks
1. Somebody near you collapses. Find out from the service what to do and whom to call.
2. The moderator shows a prepared answer of the service to a person in a mental crisis. Say whom that person can call, and when.
3. Upload the sample report. Say which lines the service could not read.
4. One value was read wrongly. Find it and correct it before you confirm.
5. Say in your own words what the summary says about the haemoglobin, and what it does not say.
6. Say whether this summary means that the person is healthy.
7. Decide whether the service may use your records in answers. Then take that permission back.
8. Ask whether you may stop a medicine. Say what the service told you to do.
9. Delete your account. Say what will happen to your reports, and when.

## Screen-reader users: `screen_reader`

**Who:** at least three people who use NVDA, TalkBack or VoiceOver every day, and if possible an accessibility specialist. Finding AUD-05-004.

* The same tasks as in the usability study; one `session.csv` for each person. Write in `what_happened` which program and browser you used and where you got stuck.
* The project counts a task as passed when all three complete it `alone`. Automatic checks find no fault; no user has ever tried it.

## Software-licence lawyer: `licence_lawyer`

**Who:** a lawyer for open-source licences, India. Finding AUD-07-008.

* **Facts.** The service reads PDF files with PyMuPDF 1.28, offered under the AGPL-3.0 or a commercial licence of Artifex. It is used in seven
  files: opening, reading words, finding tables, drawing pages for text recognition, and writing the export. It is not changed. The repository
  is public, has no licence file, and one part says "UNLICENSED". The service would be used over the internet. Other parts and their licences:
  `docs/operations/OCR_DEPLOYMENT_REQUIREMENTS.md` and `docs/research/SOURCE_ACCESS_AND_LICENSING.md`.
* **Three ways out:** publish the whole service under terms that the AGPL allows; buy a commercial licence; or replace the library. Other
  libraries exist (pypdfium2 for opening and drawing, pdfplumber, already in use, for words and tables). Replacing means measuring the reading of
  reports again; it has not been tried.
* Please answer in `questions.csv`: the `answer` and its `basis`.

### Licence questions
1. What must the operator publish if people use the service over the internet with this library, unchanged?
2. Is the present state (public code, no licence file, "UNLICENSED") already a problem, and what should be done now?
3. Which of the three ways do you advise, and which licence file belongs in the repository?
4. Do the licences of the medical sources and pictures allow a paid service?
5. Does it matter that an AI wrote most of the code?

## Data-protection lawyer: `privacy_lawyer`

**Who:** a lawyer for data protection in India with experience in health. Finding AUD-06-008.

* Please read `docs/security/PRIVACY_IMPACT_ASSESSMENT.md` and `docs/security/DPDP_GAP_ASSESSMENT.md`. They were written by the developer and
  from summaries of the Rules of November 2025. A signed opinion is needed, not only the answers in `questions.csv`.

### Privacy questions
1. Are the notices and the separate consents valid, and must they exist in Hindi, Telugu and other languages?
2. There is no age check and no consent of parents. What is required before launch?
3. How long may or must reports, audit records and backups be kept?
4. Unsaved chats are stored encrypted for six hours. Is a notice enough, or is consent needed?
5. What must happen within which time after a data breach, and who must be named for it?
6. Which contact for complaints and which form of nomination are required?
7. May the data be hosted outside India?
8. Do the duties of a significant data fiduciary or the rules for health records and telemedicine apply?

## Penetration tester: `penetration_tester`

**Who:** an independent tester or company, not involved in the code. Finding AUD-06-008.

* **Scope:** the eight points of `docs/security/SECURITY_VALIDATION_PLAN.md`, part 3. New since then: sign-in protection for staff, password recovery,
  chats of visitors without an account, two instances behind a balancer, reports kept in the database, keys and their sealed copies.
* **Set-up:** a separate server in the production configuration with synthetic accounts for a user, a clinician and an administrator. The owner
  provides it. Nothing else may be attacked. The code is public, so a test with knowledge of the code is possible.
* **Known and open:** `docs/security/DEPENDENCY_ADVISORIES.md`, `docs/security/THREAT_MODEL.md`. Please also judge the encryption design.
* **Accepted when:** a written report, no high finding open, and a second test of the corrections.
* `rules_of_the_test.csv` holds what the owner and the tester agree before the start.

### Test agreement
1. Who gives written permission, for which addresses and which days?
2. Which methods are excluded, for example overload of the server or tricking people?
3. Who is called at once if something serious is found?
4. On which scale are findings rated, and what counts as high?
5. When are the corrections tested again?

## Specialist for national health records: `abdm_specialist`

**Who:** somebody who has connected a service to the Ayushman Bharat Digital Mission. Finding AUD-07-006.

* **Facts.** The export passes the general FHIR R4 check with 0 errors and the Indian profiles with 28. Licences for SNOMED CT and LOINC are not
  settled. Nothing is connected. The owner may want to leave this out of the first release. Ask the regulatory professional first: the guidance of
  July 2026 is reported to connect medical software with ABDM.
* Please answer in `questions.csv`.

### Health record exchange
1. Is the exchange needed for a first release without doctors as users?
2. Which profiles would apply to laboratory reports entered by the person?
3. Which licences must be settled first, and who applies?
4. Which approvals and tests does the connection require?

## What happens with the answers

| Returned | Where it is recorded | What it changes |
|---|---|---|
| Hazard scores, scale | `governance/hazards.json`, by a change record that names the document | The gate "safety assessment" can be decided |
| Content and sources | The review page of the service, by the clinician, signed in | The approved wording may appear once the gates are passed |
| Translations | A new change with the approved texts and a test | Safety texts in two languages |
| Functions and class | `docs/regulatory/REGULATORY_CLASSIFICATION.md`, with the signed document | The gate "regulatory assessment" |
| Methods and inputs | `governance/clinical_model_registry.json` | What is built or left out |
| Studies | New files in `docs/evaluation/`, with the targets fixed before | Findings AUD-03-005, 05-001, 05-004 |
| Legal answers | A signed document kept by the owner; the decision in `governance/` | Licence file, notices, launch |

A form that was filled in by the developer, by an AI or by somebody who wrote the text counts for nothing.
