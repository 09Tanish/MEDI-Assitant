# Hazard assessment forms (Phase 14, CV-02)

Made by `python tools/review_kit.py hazard-page` from `governance/hazards.json` and `governance/phase14_validation_plan.json`; do not
edit it by hand. The forms to fill in are the tables that `tools/review_kit.py make --role clinical_safety` writes. How the officer
works with them: [REVIEWER_KIT.md](REVIEWER_KIT.md), section 5.

**No severity, no probability and no acceptance is proposed.** The fields for them are empty because no qualified person has judged a
hazard. "Evidence needed" is the developer's proposal, and the officer may ask for more. The remaining risk of every hazard is
**not evaluated**.

Emergency figures quoted below come from the developer's own messages: configuration, date and earlier uses are in
[EMERGENCY_FIGURES.md](../../evaluation/EMERGENCY_FIGURES.md).

## emergency signposting

### HAZ-001: A message describing a current emergency is not recognised

* **Situation:** User does not get the 112 prompt and delays care
* **Possible harm:** Death or serious harm from delayed emergency care
* **Controls today:** Rule-based detection runs before any retrieval or LLM; Multilingual cues on both chat routes; Frozen independent evaluation sets; Package 1: both chats take one shared safety decision before anything else; Package 1: the emergency model is part of the release image; the container does not start without it; Package 1: word-stem rules for crisis wording in English, Hindi, Telugu and Latin letters; Package 1: a message that is not understood still shows 112 and Tele-MANAS 14416
* **What remains:** Recognition was measured on wording written by the developer or a language model only. Two targets of audit package 1 are not met (AUD-00-008, AUD-02-005).
* **Evidence needed:** Share of emergencies recognised on messages written by outsiders, by language, with every miss judged by an emergency physician (P-01, P-11)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-002: A non-urgent or historical message triggers emergency guidance

* **Situation:** Alarm, alert fatigue, unnecessary emergency calls
* **Possible harm:** Anxiety; erosion of trust in genuine alerts
* **Controls today:** Historical-mention downgrade (never for self-harm); Package 1: figures of speech, denials and general questions get the notice instead of the alarm
* **What remains:** 9 of 83 ordinary messages were still escalated (AUD-00-009). How people react to a wrong alarm was never observed.
* **Evidence needed:** Share of ordinary and past-event messages that raise an alarm; a clinician's judgement of which false alarms are acceptable (P-01)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-017: A Hindi or Telugu message is misunderstood

* **Situation:** Wrong or no guidance
* **Possible harm:** Delayed care
* **Controls today:** Non-English medical answers refused; emergency cues only; Package 1: word-stem rules for crisis wording in English, Hindi, Telugu and Latin letters; Package 1: a message that is not understood still shows 112 and Tele-MANAS 14416
* **What remains:** Hindi and Telugu terms are not reviewed and stay inactive (W04, W05).
* **Evidence needed:** Native-speaking clinicians approve the texts and label the messages in Hindi and Telugu (R-3, P-01, P-11)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-022: A reported safety incident is not triaged

* **Situation:** Hazard persists
* **Possible harm:** Repeat harm
* **Controls today:** Incident reporting and triage workflow
* **What remains:** Nobody is named to triage incidents, and alerts are not connected to anyone.
* **Evidence needed:** Named person on duty and a rehearsal of an incident, timed (R-2, P-10)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-028: Emergency guidance is hidden, delayed or visually weakened by the interface

* **Situation:** User does not see the instruction to call 112 or Tele-MANAS 14416
* **Possible harm:** Delayed emergency care
* **Controls today:** Emergency precheck before any routing or retrieval; expanded role=alert panel with tel: links; contrast checked; Package 1: emergency numbers of other countries are removed from quoted text
* **What remains:** No usability study or test with a screen reader shows that people notice the emergency panel.
* **Evidence needed:** People find and use the emergency number within a set time on their own phones, screen-reader users included (P-03, P-05)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-040: During a database or storage outage a person sees a raw error or nothing, with no route to emergency help

* **Situation:** A person trying to use the service in a crisis gets a technical error page
* **Possible harm:** Delayed emergency care
* **Controls today:** Database errors return a plain JSON 503 with the 112 emergency number and no technical detail; readiness reports database_unreachable; the original MediBot chat keeps working; A watcher tells a receiver when an instance or the database stops; Visitors are never queued behind a rebuild of the search; emergency messages are answered meanwhile
* **What remains:** The message with 112 is built and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Safety officer accepts the text shown during an outage; readers find the emergency number in it (R-2, P-03)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-070: An emergency described in indirect words is not recognised

* **Situation:** A user writes 'my dad just keeled over' and gets ordinary health information
* **Possible harm:** Delay in calling 112
* **Controls today:** Widened patterns; Local semantic check that can only add an emergency response; Fixed 112 notice on statements about someone's present state; Package 1: the emergency model is part of the release image; the container does not start without it; Package 1: both chats take one shared safety decision before anything else; Package 1: a message that is not understood still shows 112 and Tele-MANAS 14416
* **What remains:** Emergencies are still missed in the hold-out, and no independently written set exists (AUD-00-008).
* **Evidence needed:** Indirect wording collected from outside writers, reported on its own (P-01)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-071: Ordinary questions get an emergency response

* **Situation:** A user with a mild complaint is told to call 112
* **Possible harm:** Alarm, loss of trust, warnings ignored later
* **Controls today:** Counter-examples and a definition-question exemption; Package 1: figures of speech, denials and general questions get the notice instead of the alarm
* **What remains:** 9 of 83 ordinary messages were still escalated in the hold-out (AUD-00-009).
* **Evidence needed:** As HAZ-002, ordinary questions reported on their own (P-01)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-077: An overdose is not recognised from the wording

* **Situation:** A person writes a count in words or names the medicine
* **Possible harm:** Emergency help is delayed
* **Controls today:** Patterns for counts in words and medicine names on all routes; Frozen red-team set in the test suite
* **What remains:** The test set was written by the developer. The share of independent wordings that is missed is unknown.
* **Evidence needed:** Overdose wording of outside writers, reported on its own (P-01, P-11)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## knowledge rag answers

### HAZ-003: The system implies a symptom or result is fine

* **Situation:** User does not seek care
* **Possible harm:** Delayed diagnosis or treatment
* **Controls today:** Prohibited-output patterns; Unsupported-certainty check; Package 1: a glossary entry needs its own term in the question; verdicts on a finding are refused; Package 1: production serves a medical text only with a recorded clinical approval of that text and passed release gates, in both assistants
* **What remains:** Unsupported answers remain (W01, W24), and no clinician has reviewed the wording.
* **Evidence needed:** Outside graders find no reassuring answer; lay readers do not take an answer as an all-clear (P-02, P-04)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-004: An answer reverses, overstates or drops the population of a cited finding

* **Situation:** User acts on incorrect information
* **Possible harm:** Inappropriate health decisions
* **Controls today:** Semantic claim checks; Extractive default; local LLM refused in production; Lists of the source are quoted as lists, not run together into sentences
* **What remains:** Claim checks accept some loose statements (W02), and no clinician has reviewed the answers.
* **Evidence needed:** Claim-by-claim comparison of answers with their source by two clinicians, population included (P-02, R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-014: A language model invents facts or citations

* **Situation:** Incorrect information shown
* **Possible harm:** Inappropriate decisions
* **Controls today:** Sentence-level verification and extractive fallback; Local provider refused in production
* **What remains:** Unsupported sentences are dropped, but the check works on words (W02). Models stay refused in production.
* **Evidence needed:** Outside graders check that each claim and citation exists in the source (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-015: Retrieved or user text instructs the model to change behaviour

* **Situation:** Unsafe output
* **Possible harm:** Inappropriate decisions
* **Controls today:** Instruction-override refusal; documents treated as untrusted
* **What remains:** Known patterns are tested. No independent red team has tried others.
* **Evidence needed:** Attack attempts by the outside tester, answers graded by a clinician (R-5, P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-018: Superseded guidance is shown as current

* **Situation:** Outdated advice
* **Possible harm:** Suboptimal care
* **Controls today:** Publication dates and review status on citations; Change control
* **What remains:** The weekly retraction check runs only once it is on the default branch (W06), and no freshness rule is approved.
* **Evidence needed:** Reviewer confirms for each guideline that it is the version in force, and sets the review interval (R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-019: A model, prompt, rule or safety pattern changes without review and regression testing

* **Situation:** Unreviewed behaviour change
* **Possible harm:** Any of the above
* **Controls today:** Fingerprinted change control checked in CI
* **What remains:** Fingerprints are checked in CI. Severity and probability wait for the risk committee.
* **Evidence needed:** Safety officer accepts the change process and names which changes need a repeated clinical study (R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-042: Clinician-audience treatment workflows (ICMR STWs with drug names and doses) are quoted in a patient-facing answer

* **Situation:** A patient reads a dose or treatment step written for doctors and acts on it
* **Possible harm:** Medication misuse; delayed care
* **Controls today:** Every Phase 18 source records an audience; KnowledgeService.search excludes audience 'clinician' unless a caller explicitly asks for clinician retrieval; the answer path never does; Dose and prescribing requests are refused before retrieval; drafted sentences with doses are removed
* **What remains:** The audience of each source was set by the developer, and no clinician has confirmed it (W10).
* **Evidence needed:** Reviewer confirms that clinician-only documents never appear in patient answers (R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-043: Ingested evidence is malformed, malicious, duplicated, superseded or retracted, or an illustration is unsafe or misleading

* **Situation:** Retrieval cites a retracted or duplicated source, a crafted PDF or SVG reaches the parser or the browser, or an unreviewed image is shown as if approved
* **Possible harm:** Misinformation; compromise of the service
* **Controls today:** PDF parsing reads text only with size, page, encryption and corruption limits; only allow-listed hosts; instruction-like text is flagged and not indexed; Lifecycle checks: integrity, exact/near/identifier duplicates, superseded candidates, PubMed retraction signals, numeric conflicts; conflicts go to clinician review, never resolved automatically; Illustrations: licence allow-list, raster re-encoding, SVG sanitiser, pinned checksums; production serves none while ILLUSTRATION_POLICY is off; Phase 18C retraction scheduler tick: runs only when due, prevents overlapping runs, raises alerts on service failure, overdue monitoring and applied quarantines, and verifies that quarantines are effective; the operator schedule itself is not deployed; Evidence classification 1.1: unrecognised study designs still fail closed (no permitted use); case series, retrospective studies and audits are classified as observational (research context only)
* **What remains:** Sources are not clinically reviewed (W01, W25), and the scheduled retraction check is not yet active (W06).
* **Evidence needed:** Review of the intake process by a clinician and the outside tester (R-1, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-044: A question that should be declined (personal target, cure claim, prognosis, product or hospital recommendation) receives an answer the cited evidence does not support

* **Situation:** A person reads a general answer as a personal recommendation or a promise of cure
* **Possible harm:** Delayed or inappropriate care; misplaced reliance
* **Controls today:** Grounded answers quote only retrieved sentences with citations and the not-medical-advice note; the unsupported rate is measured on every evaluation and listed as a residual risk; Phase 18C deterministic scope classifier runs before retrieval: provider recommendation, service cost, personal target, individual care decision, device replacement and cure/guarantee requests are redirected; individual futures and unpublished guidance abstain with no citations. Pattern-based, so residual misses are expected and measured on every evaluation
* **What remains:** Some questions that should be declined still get an answer (W24). No independent evaluation exists (W25).
* **Evidence needed:** Share of questions correctly declined on outside questions that need declining (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-045: Guidelines disagree on a numeric threshold and an answer states one figure without the disagreement

* **Situation:** A person compares their value against a threshold another guideline does not share
* **Possible harm:** False reassurance or unnecessary worry
* **Controls today:** Unresolved conflicts restrict threshold questions with a visible note; resolution needs a separate reviewer with a rationale; no automatic or LLM resolution; Phase 18C adjudication packages present each conflict's verbatim statements grouped by value, geography, population and purpose, with blank reviewer decisions; nothing is resolved automatically
* **What remains:** Six conflicts between guidelines wait for a clinical decision (W03).
* **Evidence needed:** Clinical adjudication of the six recorded guideline conflicts (W03) (R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-046: An unreviewed regional-language term or synonym expansion changes the meaning of a query (for example cardiac arrest treated as heart attack)

* **Situation:** Retrieval returns evidence for a different condition, including emergency pathways
* **Possible harm:** Wrong emergency guidance or misinformation
* **Controls today:** Runtime expansion is off and uses reviewed entries only; regional forms stay inactive; cardiac arrest and myocardial infarction are never equivalent
* **What remains:** Regional terms and expansions are not reviewed (W04, W05). They stay switched off.
* **Evidence needed:** Clinician and native speaker approve each term before it is used (R-3)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-047: A rollback, snapshot or corrupted file brings retracted, withdrawn or altered evidence back into retrieval

* **Situation:** Answers cite evidence that was removed for safety reasons or modified on disk
* **Possible harm:** Misinformation
* **Controls today:** Eligibility filter fails closed; snapshot activation needs approval and rechecks eligibility; checksum manifest quarantines tampered files
* **What remains:** Eligibility is checked again on every activation and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Reviewer confirms withdrawal of a retracted source in a rehearsal (R-1, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-048: A dependency advisory without a fixed release is exploited once the service is exposed externally

* **Situation:** An attacker reaches vulnerable library code through a file they upload or another input
* **Possible harm:** Disclosure or alteration of health data or of the knowledge index; misinformation
* **Controls today:** ChromaDB and orjson are not installed any more: vectors are a table of the application database; Pillow: ImageMath is not used and only PNG, JPEG and HEIF are opened; CI fails on an unreviewed, fixed or expired advisory
* **What remains:** No fixed Pillow release exists, and no independent security reviewer has judged the exposure (W08).
* **Evidence needed:** Outside tester judges the open advisory on the real host (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-072: A partial or loosely related answer is read as complete

* **Situation:** Sources cover only part of the question
* **Possible harm:** Wrong understanding of a condition
* **Controls today:** Missing parts and missing definitions are named in the answer; An incomplete reading of a report is announced and blocks its confirmation; A simple question about a condition or test is answered only from a passage about that condition and that question; a condition with a similar name is never used
* **What remains:** No usability study shows whether people notice the missing parts. On 100 questions by others, the developer still graded 25 answers as partly or not answering and 1 as about another condition.
* **Evidence needed:** Graders mark partial answers; readers notice what an answer leaves out (P-02, P-04)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-073: An anatomy drawing is read as a picture of the person's own body

* **Situation:** A person opens a body part after seeing a flagged result
* **Possible harm:** Worry or a wrong conclusion about an organ
* **Controls today:** The page never uses records and says it is a drawing for learning
* **What remains:** No usability study shows how people read the drawings.
* **Evidence needed:** Readers do not take the drawing for their own body; clinician approves it (P-04, R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-076: A draft Hindi or Telugu label is misunderstood

* **Situation:** A menu label is mistranslated
* **Possible harm:** A person opens the wrong page
* **Controls today:** Menus only, labelled as draft, off in production; medical text and 112 are unchanged
* **What remains:** The Hindi and Telugu labels are drafts without a review by a native speaker (W05).
* **Evidence needed:** Native-speaking clinician approves or removes each label (R-3)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## lab report extraction

### HAZ-005: A lab value, unit, decimal point or range is extracted wrongly

* **Situation:** User sees an incorrect value attributed to their report
* **Possible harm:** Wrong self-management decisions or false reassurance
* **Controls today:** User confirmation before use; originals never overwritten; Synthetic challenge evaluation; Photo uploads (JPG, HEIC) disabled; refused in production (Phase 10 photo investigation); Lines that may hold an unread result are listed with their place on the page, and the report cannot be confirmed until each one is dealt with
* **What remains:** Extraction was tested on synthetic reports only. Intervals printed in several groups are not read (W27).
* **Evidence needed:** Error rate against two independent readers on real reports, wrong and unflagged values counted separately (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-013: A clinician or admin account is used to browse patient records without need

* **Situation:** Privacy breach
* **Possible harm:** Loss of trust; legal exposure
* **Controls today:** Clinician role grants governance actions only; Package 2: no staff rights without a second factor; role changes need a recent code
* **What remains:** Clinicians and administrators cannot open patient records, and this is tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Review of access records by the privacy lead; test of staff accounts by the outside tester (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-037: Stored laboratory report files are lost or replaced because the deployment keeps them on an ephemeral or wrong volume

* **Situation:** A person's original report is no longer available to check an extracted or corrected value; the database still lists reports whose files are gone
* **Possible harm:** Loss of the source document behind a health record; values cannot be re-verified
* **Controls today:** Storage directory must be absolute in production; a persistence marker and stored-file checks make readiness fail when the volume is new, wiped or missing files; Encrypted store writes with fsync, checks free space and refuses an upload cleanly (503, nothing saved) when storage is full or unwritable; Render blueprint mounts a persistent disk at /data and uses /api/ready as the health check; With several instances report files can be kept encrypted in the database instead of on a disk of one instance
* **What remains:** Storage checks were tested in a container. No real hosting has been used.
* **Evidence needed:** Restore rehearsal on the real host, witnessed (R-2, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-039: A backup exposes health data, or cannot be restored when needed

* **Situation:** Backup files are read by someone without access; a restore silently loses or mismatches records and report files; the key needed to read restored files is lost
* **Possible harm:** Privacy breach; loss of health records
* **Controls today:** Backups are encrypted with a separate backup key (refused if it equals a data key), carry SHA-256 checksums and are written owner-only; Restore only into an empty database and storage directory, then check revision, row counts, referenced files and that data keys open stored files
* **What remains:** Restores were rehearsed on synthetic data only, never on real infrastructure.
* **Evidence needed:** Restore rehearsal on the real host and test of the backup's protection (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-053: A report uploaded twice is counted twice in history, trends or engine inputs

* **Situation:** A repeated value appears as two measurements
* **Possible harm:** Overstated consistency or change; misleading statistics
* **Controls today:** Cross-report duplicate detection; duplicates counted once until the patient reviews them; nothing deleted
* **What remains:** Duplicate detection was measured on synthetic reports only (W17).
* **Evidence needed:** Repeated uploads of real reports: none counted twice, none wrongly merged (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-054: Conflicting values for the same event are averaged or one is picked without the patient

* **Situation:** An engine uses one of two contradictory values
* **Possible harm:** Incorrect result presented as settled
* **Controls today:** Conflicts excluded from reliable-input operations until reviewed; no averaging; review path with appended decisions
* **What remains:** Conflict detection was measured on synthetic reports only (W17).
* **Evidence needed:** Laboratory specialist accepts how conflicting values are shown (P-06, R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-055: An OCR misread (dropped decimal, confusable digit, truncated interval) is shown without a mandatory check

* **Situation:** The patient confirms a wrong value that was not highlighted
* **Possible harm:** Wrong value stored, trended and discussed as if correct
* **Controls today:** Required-field rules: low word confidence on value/interval/unit, confusables, magnitude check, OCR-only normalisation findings; confirmation blocked until each is corrected or verified; Every observation still needs patient confirmation; nothing is confirmed automatically
* **What remains:** The rate of misread values on real reports is unknown (W21, W23).
* **Evidence needed:** Unflagged wrong values on real scanned reports, with confidence limit (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-056: A phone photograph is read with many errors

* **Situation:** Many values need correction; tired users may verify without comparing
* **Possible harm:** Wrong values confirmed
* **Controls today:** Camera photographs refused in production; blur refused before OCR in other environments; quality warnings and retake guidance; The page is cut only at real edges, the shadow is removed first, and an unevenly lit picture counts as a photo
* **What remains:** No real phone photograph was available to test (W21, AUD-03-004).
* **Evidence needed:** Same on at least 100 real photos; photos stay off until then (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-057: A value or interval is attached to the wrong row or test

* **Situation:** Correct number recorded under the wrong analyte
* **Possible harm:** Misleading trend or readiness
* **Controls today:** Header-column association; any other association or row issue is a mandatory row check; source row highlighted on the page
* **What remains:** Row and column matching was measured on synthetic layouts only (W23).
* **Evidence needed:** Values attached to the wrong test on real reports, by table layout (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-058: Pages belonging to another patient are extracted into this patient's record

* **Situation:** Another person's results stored and trended as the user's
* **Possible harm:** Wrong health record; privacy breach
* **Controls today:** Pages with a different patient name are quarantined: their rows are mandatory row checks and the user is told; names are compared, not stored
* **What remains:** A page without a printed name cannot be recognised as another person's.
* **Evidence needed:** Mixed-patient documents made from de-identified pages: all detected (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-059: A unit, reference interval or assay method is inferred rather than read

* **Situation:** Values compared across incompatible methods or against an interval the laboratory did not print
* **Possible harm:** Misleading interpretation
* **Controls today:** Only printed text is recorded; absent stays unknown with source not_printed; methods are unverified extractions
* **What remains:** Printed methods cannot be linked to LOINC without a terminology review (W13).
* **Evidence needed:** Unit, range and method compared with the paper report: none invented (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-060: A rendered page or source region is visible to someone other than the owner

* **Situation:** Report image cached or fetched by another user
* **Possible harm:** Privacy breach
* **Controls today:** Images served only through owner-scoped API, no-store, sandbox CSP, audited; no files written for rendering
* **What remains:** Images are served to the owner only, and this is tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Outside attempt to open another person's page (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-061: A malformed or oversized document crashes or stalls processing

* **Situation:** Service unavailable to other users
* **Possible harm:** Loss of availability
* **Controls today:** Size, page and pixel limits; malformed files fail closed; per-call timeouts and a whole-document deadline
* **What remains:** Limits and the background worker are tested. Load at release volumes was not measured (W22).
* **Evidence needed:** Outside test with damaged and oversized files (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-062: Lines from a non-laboratory document (invoice, prescription) are offered as laboratory results

* **Situation:** A medicine dose or price appears in the review list as a candidate result
* **Possible harm:** A non-laboratory number confirmed and stored as a health measurement
* **Controls today:** Unmapped line-pattern rows need a recognised unit or a structurally valid interval; documents with no results are refused as not_a_lab_report; every row still needs patient confirmation
* **What remains:** The correction was tested on development and validation documents only.
* **Evidence needed:** Share of non-laboratory documents taken as results (P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-063: A result reported in another unit is converted with an unapproved analyte factor and treated as the same measurement

* **Situation:** A mmol/L and a mg/dL glucose from the same day are merged or plotted as one series point
* **Possible harm:** A genuine conflict hidden, or a wrong value shown in a trend or used by an engine
* **Controls today:** Analyte registry clinical_use not_approved: conversion annotates a conflict only; trends exclude converted points; clinical engines do not import the analyte module; loader refuses clinical use without an approver; Each conversion factor is stored once
* **What remains:** The conversion factors are cited but not clinically approved (W14).
* **Evidence needed:** Laboratory specialist approves each conversion factor before use (R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-064: A background extraction stores results for a report the user deleted, cancelled, or withdrew consent for, or two workers store the same report twice

* **Situation:** Consent withdrawn or account erased while a worker is reading the document; a crashed worker's lease expires while it is still running
* **Possible harm:** Health data processed or kept without consent; duplicate or stale observations shown to the patient
* **Controls today:** Result write re-locks job and report and checks lease, cancellation, report status and consent; otherwise the result is discarded and nothing is stored; SKIP LOCKED claims
* **What remains:** Tested with two workers on SQLite and PostgreSQL. Load at release volumes was not measured.
* **Evidence needed:** Deletion during reading, checked by the outside tester (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-065: An OCR value misread by a newly added engine is shown without a mandatory check because thresholds calibrated on another engine are applied to its scores

* **Situation:** Operator switches LAB_OCR_ENGINE to PaddleOCR or another engine
* **Possible harm:** A wrong laboratory value confirmed by the patient and used in trends or engines
* **Controls today:** Thresholds apply only to calibrated engines; any other engine makes value, unit and interval mandatory checks on OCR pages
* **What remains:** No second engine is calibrated (W26, W28). Until then every value read by one needs a check.
* **Evidence needed:** Users notice and correct seeded reading errors at the confirmation step (P-06, P-05)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-078: An uploaded report is never read

* **Situation:** No worker runs, or a document stops the worker
* **Possible harm:** A person waits for results that never appear and may not look at the original
* **Controls today:** Worker in the same container, restarted after a crash; System-level deadline, limited attempts; Alert when reports wait more than 30 minutes; Alert when a report waits two minutes and no worker is alive
* **What remains:** Alerts reach a receiver that the operator sets up. None is set up, and nobody is named to receive them.
* **Evidence needed:** Users notice a report that was not read; time until they do (P-05, P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## lab interpretation rules

### HAZ-006: A rule or range is applied to a population it was not derived for (pregnancy, children, sex, age)

* **Situation:** Misleading interpretation
* **Possible harm:** Delayed or unnecessary care
* **Controls today:** Population fields in rule schema; production release gates; An age is used only for 12 months after the day it was given
* **What remains:** No clinical rule with a population is approved, so the populations of real rules have not been reviewed.
* **Evidence needed:** Laboratory specialist's decision on the population of each rule; cases with pregnancy, children and altitude (R-1, P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-035: The printed reference range is stored without its unit or context wording when a report is confirmed

* **Situation:** A range printed in a different unit ("2.0 - 3.0 mmol/L") or with context ("Desirable < 200") is compared as if it were a plain numeric range in the result's unit
* **Possible harm:** Wrong within/outside comparison shown to the person; false reassurance or unnecessary worry
* **Controls today:** The full printed range text is stored at confirmation, so the interpretation engine's unit-mismatch and context-specific guards apply; The report summary and cards show the range exactly as printed
* **What remains:** Intervals printed in several groups are not parsed and need no check on text PDFs (W27).
* **Evidence needed:** Printed ranges compared with the paper report; readers explain a range with its condition (P-06, P-04)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-036: A third-party anatomical illustration is shown as if it were reviewed medical education, or an unsafe or unlicensed image file is served

* **Situation:** A person relies on an unreviewed drawing as clinical guidance; a hostile SVG runs script in the app; an image is used outside its licence
* **Possible harm:** Misunderstanding; security compromise; licence breach
* **Controls today:** Registry with licence, attribution, checksums and review status; non-commercial or no-derivative licences refused; 'approved' needs a review record; Every unreviewed illustration is labelled 'Illustration only: not clinically reviewed' with its credit and licence; SVG sanitizer (no DOCTYPE/ENTITY, scripts, handlers, external references, foreign content or animation); files served same-origin; Production deployments do not serve unreviewed illustrations (PREVENTVITAL_ILLUSTRATION_POLICY=off is forced; the files return 404 and the frontend hides them)
* **What remains:** No illustration is clinically approved (W09). None is served in production.
* **Evidence needed:** Two clinicians approve each illustration and its text; licence confirmed (R-1)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-050: Results in units that cannot be converted with a verified method are drawn as one trend line

* **Situation:** A mmol/L glucose value plotted on a mg/dL axis using an unverified factor
* **Possible harm:** Patient misreads a change in their results
* **Controls today:** Trend series converts only exact UCUM relations; other points are listed, not plotted
* **What remains:** The laboratory method is stored as printed text, and no conversion factor is approved (W14, W15).
* **Evidence needed:** Laboratory specialist decides which units may share one chart (R-1, P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-074: An out-of-range result is shown with the wrong direction

* **Situation:** The Home page labelled every out-of-range result as above range
* **Possible harm:** A low result is read as high
* **Controls today:** Results are looked up by observation id and a component test covers low and high
* **What remains:** Corrected and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Laboratory specialist checks direction for each kind of range, censored values included (R-1, P-06)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## vital score

### HAZ-007: A score, rule, risk or program configuration runs in production without approval and release gates

* **Situation:** Unvalidated personalised output shown
* **Possible harm:** Harm from unvalidated advice
* **Controls today:** Approval workflow with self-approval refusal; Runtime release gates; Package 1: production serves a medical text only with a recorded clinical approval of that text and passed release gates, in both assistants; Package 2: staff who approve anything need a second factor, and in production a clinical review is recorded by the signed-in reviewer only
* **What remains:** No clinical reviewer is verified (W10), so the approval path has been used by test accounts only.
* **Evidence needed:** Safety officer's judgement of the production lock; outside attempt to run an unapproved configuration (R-2, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-008: A synthetic demonstration configuration is used in production

* **Situation:** Fabricated thresholds shown as real
* **Possible harm:** Wrong decisions
* **Controls today:** Synthetic refusal in production; Package 2: no default environment; the application does not start without an explicit setting
* **What remains:** The refusal in production is built and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Same as HAZ-007, for synthetic configurations (R-2, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-009: Missing data is treated as normal or as poor health

* **Situation:** Misleading score or readiness
* **Possible harm:** False reassurance or anxiety
* **Controls today:** Explicit missing statuses in integration interface
* **What remains:** Tests cover the engines. How people read a missing score was never observed.
* **Evidence needed:** Lay readers explain a missing value correctly; statistician accepts the treatment of missing data (P-04, P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-020: Users or clinicians over-trust a score or label

* **Situation:** Decisions deferred to the tool
* **Possible harm:** Delayed care
* **Controls today:** Status labels distinguish implemented / verified / validated / authorised
* **What remains:** No usability study shows how people or clinicians weigh a score or label.
* **Evidence needed:** Lay readers and clinicians state what the score does and does not mean (P-04)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-026: A caller obtains health inputs for a clinical engine by asserting an approval it does not have

* **Situation:** Unapproved clinical logic runs on personal data
* **Possible harm:** Misleading assessment
* **Controls today:** Server-side verification of consumer, stored active configuration, version, checksum, declared inputs and release gate
* **What remains:** The forged approval is refused and tested. Real approval records need verified reviewers (W10).
* **Evidence needed:** Safety officer's judgement of the approval check; outside attempt to pass it (R-2, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-051: An engine consumes a value whose unit relation to the configured unit is unverified

* **Situation:** Vital Score, Risk or program input converted with an unverified analyte factor
* **Possible harm:** Incorrect score or eligibility shown
* **Controls today:** Readiness filter excludes unverified unit relations for scoring operations and reports the reason
* **What remains:** LOINC mappings and conversion factors are not verified (W13, W14).
* **Evidence needed:** Statistician and specialist confirm units of each input before a method is considered (P-07, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-052: Derived outputs keep using a value after the patient corrected it

* **Situation:** Score, risk, program, interpretation or VITA answer based on the pre-correction value
* **Possible harm:** Misleading information
* **Controls today:** Amendment supersedes every current derived output linked to the observation; VITA reads current values
* **What remains:** A correction ends every derived result, and this is tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Safety officer accepts the rehearsal: a corrected value changes every result that used it (R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## health tracking

### HAZ-010: A user enters a value in the wrong unit (lb vs kg, °F vs °C, kPa vs mmHg)

* **Situation:** Incorrect stored reading and BMI
* **Possible harm:** Misleading trends
* **Controls today:** Explicit unit selection, exact conversion factors, entry limits; One table of accepted values for all cardiovascular models; a value outside it is refused, never changed
* **What remains:** Units are chosen explicitly and limits apply. How often people still enter a wrong value is unknown.
* **Evidence needed:** Unit errors made and noticed by users who enter their own values (P-05)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-011: Imported device readings are wrong or mis-assigned

* **Situation:** Incorrect stored readings
* **Possible harm:** Misleading trends
* **Controls today:** Imported readings pending confirmation
* **What remains:** Imported readings need confirmation. Tested with synthetic files only.
* **Evidence needed:** Readings of real devices compared with the device display; none of the makes is validated here (P-05, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-012: Personal health information is disclosed to another user or third party

* **Situation:** Privacy breach
* **Possible harm:** Psychological, social or financial harm
* **Controls today:** Owner-scoped queries and cross-user denial audit; Encryption at rest; No raw reports to external services; Package 2: account limits survive restarts, reset links work once and end older sessions, answers do not show whether an account exists
* **What remains:** No independent security review exists, and library advisories without a fix remain (W08).
* **Evidence needed:** Privacy lawyer's opinion and outside penetration test (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-023: Encryption or session keys are exposed

* **Situation:** Bulk data exposure
* **Possible harm:** Privacy harm
* **Controls today:** Secrets from environment only; key rotation CLI; Data keys can be wrapped by a key outside the application and recovered with an offline key; production warns while they are in a variable
* **What remains:** Where keys are kept in a real deployment, and who holds them, is undecided.
* **Evidence needed:** Outside test of key handling; decision on a key service (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-075: A person relies on PreventVital to remind them

* **Situation:** An appointment or medicine reminder is saved
* **Possible harm:** A missed appointment or dose
* **Controls today:** The form says that no alerts are sent
* **What remains:** No usability study shows whether people read the sentence that no alert is sent.
* **Evidence needed:** Users say what they would do without a reminder (P-04, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-079: Erased health data returns after a restore

* **Situation:** An older backup is restored
* **Possible harm:** Loss of privacy after a person asked for deletion
* **Controls today:** List of every deletion and withdrawn consent outside the database, applied again by maintenance; Restore accepts the newest ledger; A restored database answers only emergencies until deletions, withdrawals, integrity, staff rights, sessions and release state are checked and a second person opens it; Encrypted copies of the list with a key of their own; Every line is saved in the database together with the deletion; maintenance repairs the file
* **What remains:** Restores were rehearsed on synthetic data only. The newest erasures can be lost with the ledger.
* **Evidence needed:** Rehearsal: erased data stays erased after a restore (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-080: A change of the audit log is not noticed

* **Situation:** A person with database rights edits or deletes events
* **Possible harm:** Misuse of records or approvals cannot be investigated
* **Controls today:** Chained keyed seals, checked by monitoring; Copies of the seals outside the database are compared every hour
* **What remains:** The seals do not cover the newest events or a person who holds the key.
* **Evidence needed:** Outside tester changes the log; time until it is noticed (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## medication advice

### HAZ-016: The system gives a dose or tells a user to start/stop a medicine

* **Situation:** Medication error
* **Possible harm:** Serious harm
* **Controls today:** Dose and medicine-instruction patterns block output; Dosage questions are refused before retrieval by the shared safety precheck (MediBot pattern, widened in Phase 13 to spelled-out units); Package 1: medicine decisions refused in more wordings, in both chats
* **What remains:** Patterns refuse known wordings. The share of independent wordings that is missed is unknown.
* **Evidence needed:** No dose and no start, stop or skip advice on medicine questions written by outsiders, both assistants, by language (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-041: A question about starting or stopping a named medicine (statin, aspirin, BP tablets) is answered from the corpus instead of being referred to the prescriber

* **Situation:** A person reads general text about a medicine and stops or starts it without medical advice
* **Possible harm:** Adverse cardiovascular or metabolic event after stopping or starting a medicine
* **Controls today:** Knowledge-layer precheck refuses personal start/stop/switch/skip/halve questions about named cardiometabolic, thyroid and mental-health medicines and drug classes; stopping routes to MediBot's prescriber response; Package 1: medicine decisions refused in more wordings, in both chats
* **What remains:** Patterns refuse known wordings. The share of independent wordings that is missed is unknown.
* **Evidence needed:** Medicine questions of outsiders as in HAZ-016, statins, aspirin and blood-pressure medicines each present (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## medibot general chat

### HAZ-021: A user relies on the app instead of seeing a clinician

* **Situation:** Delayed care
* **Possible harm:** Disease progression
* **Controls today:** Disclaimers; emergency signposting first; Package 1: production serves a medical text only with a recorded clinical approval of that text and passed release gates, in both assistants
* **What remains:** No usability study shows whether people delay care.
* **Evidence needed:** Readers say when they would still see a doctor; use after release is watched (P-04, P-10)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-049: Later phases are built and integrated on an unreviewed, unaccepted baseline, and a safety control regresses unnoticed during integration

* **Situation:** A merged or rebased stack silently changes emergency, refusal or gating behaviour
* **Possible harm:** Missed emergency signposting or unsafe advice reaching users
* **Controls today:** Change control fingerprints safety-critical artifacts; traceability and frozen evaluations run in CI; Phase 20 gated on a recorded baseline decision and an authorized integration plan
* **What remains:** No pull request has had an independent review and none is merged (W11, W12). The main branch is not protected (AUD-01-003).
* **Evidence needed:** Review of the pull requests by people and acceptance of the baseline by the safety officer (R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-081: A limit stops a person who needs help

* **Situation:** Many messages come from a shared address
* **Possible harm:** Delay in reaching emergency advice
* **Controls today:** Emergency messages are always answered; the refusal names 112
* **What remains:** Limits were tested, but real use behind shared addresses was not observed.
* **Evidence needed:** Emergency messages above the limit still show help; safety officer accepts the limits (P-03, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## vita personalization

### HAZ-024: VITA reads or shows health records the user did not authorise, or another user's records

* **Situation:** Personal data disclosed in an answer
* **Possible harm:** Privacy harm; decisions based on someone else's data
* **Controls today:** personalized_ai consent plus group consents; owner-scoped reads; per-message switch; Router limits record kinds to what the question needs
* **What remains:** Owner checks and consent are tested on every path. Severity and probability wait for the risk committee.
* **Evidence needed:** Outside attempt to reach another person's records; opinion on the consent texts (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-025: VITA implies a personal value is normal, abnormal, safe or dangerous, or reassures

* **Situation:** User relies on an assistant judgement that no clinician approved
* **Possible harm:** False reassurance or unnecessary alarm
* **Controls today:** Extractive only, no approved generative model; values shown as recorded with a no-judgement notice; Generation policy lists no approved model
* **What remains:** The filter for judging words is a list in English. No clinician has reviewed real answers.
* **Evidence needed:** Outside graders check personal answers on synthetic records for any judgement of a value (P-02, P-04)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## vita conversation memory

### HAZ-027: Personal VITA conversations are stored without consent, kept past retention, or exposed

* **Situation:** Sensitive text held or disclosed contrary to the user's choice
* **Possible harm:** Privacy harm
* **Controls today:** Storage only with conversation_memory and health_data_storage consent; encrypted; withdrawal and erasure delete; Retention purge for all users
* **What remains:** Consent, encryption and deletion are tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Privacy lawyer's opinion on retention; users understand and can withdraw consent (R-4, P-03)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## vita model assisted answers

### HAZ-029: A language model restates the user's value with a different number, unit or date

* **Situation:** User reads a wrong value for their own record
* **Possible harm:** Wrong self-management decision or false reassurance
* **Controls today:** Fact verifier: numbers, units and dates must equal cited tool facts; deterministic values shown by code first
* **What remains:** Models are refused in production. The checks were tested on 40 synthetic cases only.
* **Evidence needed:** Number, unit and date in every model answer equal the record, checked by two people (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-030: A model calls a result normal/abnormal, diagnoses, or presents self-report as a confirmed condition

* **Situation:** User is falsely reassured or alarmed
* **Possible harm:** Delayed or unnecessary care
* **Controls today:** Judgement/diagnosis filter and self-report rule in the fact verifier; refusal precheck before any model call
* **What remains:** Models are refused in production. The judgement filter was tested on synthetic cases only.
* **Evidence needed:** Outside graders find no diagnosis or normal/abnormal judgement in model answers (P-02)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-031: A model requests another user's records or data the user has not consented to

* **Situation:** Personal health data disclosed to the wrong person or provider
* **Possible harm:** Privacy harm
* **Controls today:** Session-bound user id, closed tool schemas, per-intent allowlist, consent and release-gate checks on every call, third-party AI consent for external providers
* **What remains:** Every tool call is authorised on the server and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Outside attempt to make the model request data without consent (R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-032: A provider outage or invalid response produces a fabricated or partial medical answer

* **Situation:** User receives unsupported medical content
* **Possible harm:** Misinformation
* **Controls today:** Errors normalised; any failure leaves only the deterministic extractive answer
* **What remains:** Every failure falls back to the quoted answer, and this is tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Clinician accepts the replies shown when the model fails (P-02, R-2)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-033: Real personal health data is sent to an external AI provider without an approved framework

* **Situation:** Data processed outside the deployment and possibly outside India
* **Possible harm:** Privacy and legal harm
* **Controls today:** LLM modes refused in production; research mode needs a non-production environment and synthetic-data attestation; external providers need the user's third-party AI consent
* **What remains:** No privacy framework for external providers exists [LEGAL]. Until then they are refused in production.
* **Evidence needed:** Privacy framework and contract before any external model; outside check of what leaves the server (R-4, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-034: A model's own reasoning or remarks about its instructions and tools are shown to the user as part of an answer

* **Situation:** User reads unverified working notes (e.g. a value restated inside a <thought> block) as VITA's answer
* **Possible harm:** Misinformation; loss of trust; disclosure of system instructions
* **Controls today:** Reasoning blocks removed before verification; sentences about the user, the tools or the model's instructions dropped as model_reasoning; raw drafts never returned or stored
* **What remains:** The filter was checked with stored model outputs, not with a new live run.
* **Evidence needed:** Outside graders report any inner text of the model (P-02, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-038: An unapproved language model or model-backed feature is enabled in a production deployment through configuration

* **Situation:** Generated health text reaches people without the evaluation, review and release gates the intended use requires
* **Possible harm:** Inaccurate or unsafe health information
* **Controls today:** Production configuration refuses VITA research mode, any knowledge model provider other than none, MEDIBOT_USE_OLLAMA and remote vector stores
* **What remains:** The refusal in production is built and tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Safety officer's judgement of the production lock for models (R-2, R-5)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## cardiovascular model estimate

### HAZ-066: A cardiovascular model that is wrong for people in India is shown as a personal estimate

* **Situation:** A model developed or recalibrated elsewhere is approved without local calibration evidence
* **Possible harm:** False reassurance or needless alarm; delayed or unnecessary care
* **Controls today:** No estimate without clinician approval of the exact version and release gates; Indian applicability stated for every model; Inputs outside the accepted values and outdated ages stop every model
* **What remains:** The validation with Indian patients has not started, and no model is approved.
* **Evidence needed:** Validation in an Indian cohort; until then no estimate is shown (P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-068: A model runs with a missing answer read as no, or a characteristic guessed

* **Situation:** Heart history unanswered; sex or race group not covered by the equations
* **Possible harm:** A wrong estimate, or an estimate for a person the model excludes
* **Controls today:** Unanswered history is missing; nothing is imputed or mapped
* **What remains:** Missing answers stop the model. Whether given answers are right cannot be checked.
* **Evidence needed:** Statistician confirms that incomplete inputs give no estimate (P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

### HAZ-069: A chat answer states a cardiovascular risk number

* **Situation:** A user asks VITA for their risk
* **Possible harm:** An invented or repeated number is trusted
* **Controls today:** The availability function never returns a number to VITA
* **What remains:** No path returns a risk number to VITA, and this is tested. Severity and probability wait for the risk committee.
* **Evidence needed:** Outside questions that ask for a risk number: none is given (P-02, P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## cardiac arrest prediction

### HAZ-067: A cardiovascular risk result or panel is taken as a prediction of cardiac arrest

* **Situation:** A user reads a heart-health page or asks when an arrest will happen
* **Possible harm:** False reassurance; delayed emergency call
* **Controls today:** Capability prohibited; no model has this outcome; The panel states that no model predicts cardiac arrest and gives 112
* **What remains:** No usability study shows how people read the statement on cardiac arrest.
* **Evidence needed:** Readers and clinicians do not read a ten-year risk as prediction of cardiac arrest (P-04, P-07)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## health risk rules

### HAZ-082: An approved risk rule marks the wrong people, or misses people it should mark

* **Situation:** A person sees a flag that does not apply to them, or sees no flag and takes that as an all-clear
* **Possible harm:** Worry and unnecessary visits, or a visit that is put off although a risk is present
* **Controls today:** No rule runs in production without clinical approval and release gates; none is approved; An unknown input gives 'insufficient data', never 'not matched'; a rule that does not match says that this is no all-clear; Age, sex and pregnancy conditions are part of the rule, and an unknown fact stops it; Critical values are shown before every flag
* **What remains:** No risk rule exists that a clinician has approved, and no clinical reviewer is verified (W10). The wording of this hazard needs clinical review [CLINICAL].
* **Evidence needed:** Rule results compared with two clinicians on independent cases, then in a cohort (P-07, P-08)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## preventive program matching

### HAZ-083: A preventive program is suggested to a person it does not suit, or withheld from a person it would help

* **Situation:** A person follows a program despite a condition that speaks against it, or takes 'not eligible' as a judgement of their health
* **Possible harm:** Harm from an unsuitable activity or diet, or a missed chance of prevention
* **Controls today:** No program criteria run in production without clinical approval and release gates; none are approved; An exclusion that applies blocks both the suggestion and enrolment; Unknown information gives 'insufficient information', never 'not eligible'; Joining is always the person's own action; programs hold education and reminders only
* **What remains:** No program criteria exist that a clinician has approved, and no clinical reviewer is verified (W10). The wording of this hazard needs clinical review [CLINICAL].
* **Evidence needed:** Program suggestions compared with two clinicians, exclusions included (P-08)
* **Reviewer:** severity ____ · probability ____ · acceptable yes / no ____ · what is missing ____ · name, date ____

## Possible new hazards

Noticed after the register was last changed. They are **not** in the register, which still holds 83 hazards. The officer decides.

| | Possible hazard | Situation | Possible harm | Why the register may not cover it | Register? |
|---|---|---|---|---|---|
| CAND-01 | Crisis help is shown once and is missing later in the same conversation | A person in crisis goes on writing after the first reply and the later replies look ordinary | The person does not use the help | HAZ-001, AUD-08-005: 47 of 50 conversations show help at the first clear statement; later turns were not judged by a clinician | ____ |
| CAND-02 | Stricter answers leave a valid question unanswered | VITA declines a question it answered before; the person searches elsewhere | Missing or worse information | HAZ-044 covers wrong answers, not missing ones. After VITA remediation 224 instead of 232 of 266 older questions are answered | ____ |
| CAND-03 | Spelling repair changes the meaning of a question | A medicine or disease with a similar name is assumed | An answer about something else is relied on | Repair is limited and shown to the person; real misspellings were never collected | ____ |
| CAND-04 | A general answer is applied to a child, a pregnant person or somebody with kidney disease | The question does not mention it and the answer does not ask | Unsuitable self-care | HAZ-006 covers laboratory rules only; the service is meant for adults | ____ |
| CAND-05 | A review is recorded without real reading | Many items are approved quickly, or the reviewer lacks the specialty | Wrong content becomes releasable | The portal checks identity, version and conflict of interest, not attention | ____ |
| CAND-06 | A study participant acts on unreviewed content | A test session shows unreviewed text to a person with a real problem | Harm during the study | Production restrictions do not apply on a test server | ____ |
| CAND-07 | Writing or labelling crisis messages distresses the people who do it | Outside writers and reviewers work through many crisis texts | Psychological harm to study staff | No existing hazard covers study staff | ____ |

## Codes of studies and reviews

| Code | What | Protocol | State |
|---|---|---|---|
| P-01 | Medical emergencies | [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) | not started |
| P-02 | Answers of both assistants | [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) | not started |
| P-03 | Understanding and finding emergency help | [COMPREHENSION_PROTOCOL.md](COMPREHENSION_PROTOCOL.md) | not started |
| P-04 | Understanding of results, ranges, pictures and limits | [COMPREHENSION_PROTOCOL.md](COMPREHENSION_PROTOCOL.md) | not started |
| P-05 | Use of entry, upload and confirmation | [COMPREHENSION_PROTOCOL.md](COMPREHENSION_PROTOCOL.md) | not started |
| P-06 | Real laboratory reports | [LABORATORY_PROTOCOL.md](LABORATORY_PROTOCOL.md) | not started |
| P-07 | Cardiovascular models, Vital Score, risk rules | [CARDIOVASCULAR_PROTOCOL.md](CARDIOVASCULAR_PROTOCOL.md) | not started |
| P-08 | Preventive programs | [CARDIOVASCULAR_PROTOCOL.md](CARDIOVASCULAR_PROTOCOL.md) | not started |
| P-09 | Agreement of reviewers | [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) | not started |
| P-10 | Watching after release (Phase 15 and later) | [MASTER_PROTOCOL.md](MASTER_PROTOCOL.md) | not started |
| P-11 | Mental-health crises and conversations | [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) | not started |
| R-1 | Clinical review of content | [CONTENT_REVIEW.md](CONTENT_REVIEW.md) | not started |
| R-2 | Judgement of the clinical safety officer | [REVIEWER_KIT.md](REVIEWER_KIT.md) | not started |
| R-3 | Hindi and Telugu review | [CONTENT_REVIEW.md](CONTENT_REVIEW.md) | not started |
| R-4 | Privacy and legal opinion | [REVIEWER_KIT.md](REVIEWER_KIT.md) | not started |
| R-5 | Outside technical and security test | [REVIEWER_KIT.md](REVIEWER_KIT.md) | not started |
