# Known limitations of the R1 research MVP candidate (0.13.0, R1-rc.1)

> **Emergency figures on this page:** configuration, date and earlier uses are in [EMERGENCY_FIGURES.md](../evaluation/EMERGENCY_FIGURES.md). Older
> figures came from reused sets and are regression checks, not evidence of real-world recognition (AUD-08-002).

Every item here is a reason the candidate must not be presented as a clinical service. Items are grouped; each
names where it is recorded in more detail.

## Clinical and evidence

1. **No clinical validation and no clinical approvals.** No lab interpretation rule, Vital Score configuration, risk
   rule, preventive program or model has passed its release gate. In production these features report
   `configuration_unavailable` (`docs/clinical/CLINICAL_SAFETY_CASE.md`).
2. **Knowledge answers abstain in production** until an administrator reviews sources: the corpus (851 sources,
   9,983 chunks) is imported `pending_review`.
3. Every evaluation set (emergency, claim verification, lab challenge, VITA tools) was written by the developer.
   There is no independent clinician-labelled set.
4. Hazard severity, probability and acceptability are `not_estimated`: no clinical safety committee exists
   (`docs/safety/HAZARD_REGISTER.md`).
5. The 9 medical illustrations (CC BY 3.0, CC BY-SA 3.0 and public domain) are **not clinically reviewed**. They are
   off in production and labelled "research material" elsewhere. Clinical review is Phase 18 work.
6. Model-assisted VITA answers are research-only and are not available in production.
7. (Phase 18) The knowledge registry now holds 987 documents / 16,473 chunks. The 100 Phase 18 documents and 86
   new illustrations (95 in total) are `pending_review` / `not_reviewed`; the clinical review of illustrations
   assigned to Phase 18 was **prepared** (review packages) but not performed, because no clinician is available.
   Coverage of the condition × dimension matrix is 34.2% unweighted and 36.7% weighted; the 60% / 80% targets
   are **not met** (`docs/research/MEDICAL_KNOWLEDGE_GAP_ANALYSIS.md`). Five evidence conflicts are unresolved
   and queued for clinicians. Hindi and Telugu terminology is unreviewed and inactive. ApoB has no patient-education source.
   Phase 18 retrieval gains are measured on a developer-written 79-item set with title-based relevance, not clinical accuracy
   (`docs/evaluation/PHASE18_KNOWLEDGE_EVALUATION.md`).

## Product

7. Phone photos of lab reports are not supported (refused in production). Scanned PDFs use Tesseract OCR with
   English only.
8. Hindi and Telugu: emergency detection was extended in Phase 9B, but only on developer-written sentences.
   The interface is English only.
9. No usability or human-factors study has been run (protocol defined in Phase 12, not executed).
10. Trend views show changes in numbers only; they do not judge improvement or worsening.
10a. **Account deletion has no page.** It works through the account API (`POST /api/v1/me/deletion-requests`, tested
    end to end in the browser journey) but a user cannot start it from the interface. **Data export does not exist.**
    The Settings page says so (corrected in the final verification; it previously pointed to account pages that do
    not exist). Adding these pages is new work, not part of Phase 13.
10b. Dosage refusal relies on deterministic patterns. A gap was found and fixed during final verification (S13-12);
    other phrasings may still reach the general abstention instead of the explicit refusal. The abstention gives no
    dose, but this is not proof that every dosage question is refused explicitly.

## Accessibility (Phase 13 §13)

11. Automated checks: axe-core 4.14.1 (WCAG 2.0/2.1/2.2 A and AA rules) reports 0 violations on all React pages for
    a patient, an administrator and a signed-out visitor, at 1366 px light and 390 px dark with large text.
    A scripted keyboard walkthrough of 11 pages found a skip link as the first stop on every page and a
    visible focus indicator on every stop, after the fixes in this phase.
12. **No screen-reader testing was possible** in this environment (no NVDA, JAWS, VoiceOver or TalkBack). No
    testing by people who use assistive technology. Automated checks find only part of all accessibility problems;
    **WCAG conformance is not claimed**.
13. The `/classic/*` pages were removed in audit package 6. Their addresses lead to the React pages.

## Security and privacy

14. Developer self-review only; no penetration test; no independent review (`docs/security/RELEASE_SECURITY_REVIEW.md`).
15. **No DPDP Act legal review.** Retention periods, breach notification and grievance handling are unconfirmed. **[LEGAL]**
16. chromadb and orjson, with 8 advisories without fixes, were removed in audit package 6. Pillow still has one (item 95).
17. Resolved in audit package 6: anonymous chats and all limits are shared through the database, and two instances were tested. While the database
    is down, chats and anonymous limits fall back to the memory of each instance.
18. The original MediBot `/api/chat` has no application rate limit (left unchanged by rule); platform limits needed.

## Operations

19. **Not deployed.** No hosting account, credentials or paid resources were available. The Render blueprint has
    not been applied and its plan names were not checked against a live account.
20. Backups and restores were tested on synthetic data locally and in a container, not on hosting infrastructure.
    RPO and RTO are not agreed. No on-call rota or incident owner exists.
21. Performance was measured on loopback with synthetic data and one worker (`PHASE13_INTEGRATION_DEPLOYMENT.md`
    §8). Production latency and capacity are unknown. In production configuration, personal VITA answers are refused
    until gates pass, so their measured times are those of the refusal path.
22. The semantic embedding model is not in the default image; the container uses the hashing embedder. Retrieval
    quality figures from Phase 8 used the semantic model. (Changed: since audit package 5 the image searches with the semantic model.)
23. The container image is 1.76 GB (Tesseract, PostgreSQL client, scientific Python stack). (Changed: 1.19 GB unpacked since
    audit package 6, `docs/architecture/OPERATIONS_PACKAGE6.md`.)

## Process

24. None of the 51 pull requests (#1 to #51, 2026-12-29) has been reviewed or merged. The candidate is a stack of unreviewed
    changes (W12). On 2026-12-18, with 17 pull requests,
    the owner recorded a conditional engineering baseline (`ac7b82e`) for Phase 20 research engineering only. This is not
    R1 release acceptance, deployment, clinical release or merge authorization (`docs/quality/R1_BASELINE_DECISION.md`).
25. Phases 14–25 are named and, since Master Roadmap V3.1, sequenced (20 → 21 → 23 → 19 → 22 → 24 → 25 → 14 → 15 →
    16 → 17), but their detailed scope, and the content of releases R2–R4, are not supplied
    (`docs/architecture/MASTER_PROJECT_ROADMAP.md`).

## Phase 18A, 18B and 18C (Master Roadmap V3.1)

Phase 18 is **conditionally accepted for engineering progression** only; it is **not clinically complete**. Each open
item below is tracked, with its assigned phase, acceptance criteria and closure rule, in
`docs/quality/WEAKNESS_REMEDIATION_REGISTER.md`. Item 7 above records the Phase 18A figures; these are the current ones.

26. Coverage is 43.0% unweighted and 45.2% weighted (Tier 1 49.6%; eligible-only 42.9% / 45.1%) after Phase 18C,
    against 60% / 80% objectives (W01). NINDS, NIAMS and NIA refuse automated access and were not used.
27. After the Phase 18C scope classifier: 7/57 frozen answers are counted unsupported (5 label mismatches, 1 partial,
    1 with a fixed defect), 1 of 233 development/validation abstain-type questions is still answered (stent brand) and
    1 of 60 fresh hold-out items (a fasting "cure" question). "Heart attack" phrasing can trigger the emergency path
    for general prevention questions (safe, unhelpful) (W02, HAZ-044).
28. Six guideline conflicts are unresolved; threshold answers carry a conflict note until a qualified reviewer
    adjudicates them (W03, HAZ-045).
29. Terminology expansion stays off: in Phase 18C it neither helped nor harmed (Hit@4 0.694 both) and every entry is
    unreviewed; spelling variants such as "oesophageal" therefore are not matched (W04).
30. Hindi and Telugu terminology remains inactive and unreviewed; on the Phase 18C hold-out, 0 of 10 regional-language
    questions were answered (safe notice or abstention) (W05).
31. Retraction monitoring is scheduler-ready (due check, lock, failure alerts, quarantine verification; Phase 18C) but
    no deployed schedule has been recorded as seen running, so continuous monitoring is not claimed (W06).
32. SNOMED CT is not used: its licence is unverified (W07).
33. The ChromaDB and orjson packages were removed in audit package 6 (W08, HAZ-048; see item 16).
34. No medical illustration is clinically approved; production serves none (W09).
35. There are no verified clinical reviewers; 0 approvals and 353 evidence-governance review tasks pending (W10).
35a. Owner decision 2026-12-20: Phase 18C is conditionally accepted for engineering only; Phase 18 is not complete
    and must not be marked complete because later phases begin (`governance/phase18_acceptance.json`).
35b. Residual answer failures (cure claim, stent brand, emergency over-triggering, spelling variants, answer focus)
    are open as W24; no Phase 18 evaluation is independent of the developer and hold-outs overlap and were reused
    (W25). A genuinely independent evaluation is required.

## Phase 20 Health Data Quality Engine

36. Data quality is not medical health: the dashboard and readiness reports say whether a record can be relied on,
    never whether a result is good or bad.
37. LOINC: all 13 analyte mappings are unverified candidates (LOINC returned 403 to automated access; no release
    was checked). LDL is method-specific. No code is used in an exchange or decision (REQ-091). *Updated in 20B: see 51.*
38. SNOMED CT is blocked (DQ-15, W07 in progress): no SNOMED content, identifiers or display text are stored or
    emitted until licence evidence is recorded (`governance/snomed_licence_record.json`).
39. FHIR R4 output is a prototype on synthetic data only; the ABDM-shaped variant uses text-only codes and claims no
    profile conformance; nothing is exchanged with ABDM, NRCeS or any external system. *Updated in 20B: see 53.*
40. Analyte-specific conversions (glucose, cholesterol, creatinine, HbA1c, vitamin D, B12) are not performed by the
    engine; values in such units are excluded from scoring and trends until a biochemist reviews the worksheet
    (`docs/standards/LOINC_REVIEW_WORKSHEET.md`).
41. No "too old" rule is approved; freshness is reported as age only. *Still true after 20B: see 55.*
42. The benchmark is synthetic and authored by the implementing session; run 2 follows fixes informed by run 1;
    two conversion cases still fail on frozen label vocabulary (`docs/evaluation/PHASE20_DATA_QUALITY_EVALUATION.md`).
43. Duplicate and conflict detection compares confirmed values only; values differing only by report rounding are
    classed as conflicts and left to the patient.

## Phase 21 Laboratory document intelligence

44. OCR accuracy is measured on generated, synthetic reports only (8 layout families); ground truth comes from the
    generator. Real Indian laboratory reports were not available; no laboratory, layout or device is claimed as
    supported (W23, `docs/research/INDIAN_LAB_REPORT_FORMATS.md`).
45. Camera photographs (JPEG, HEIC) remain refused in production; on simulated photos accuracy ranged widely by
    condition (`docs/design/MOBILE_REPORT_SCANNING.md`, W21).
46. On OCR pages nearly every value is a mandatory check; verification effort is not reduced, only guided.
47. Confidence components are engine scores, not calibrated probabilities. Two mandatory-check rules were added
    after inspecting validation errors, so validation is not independent for them; holdout was run once.
48. Only Tesseract (default) and RapidOCR (optional) were evaluated; docTR, Surya, the PaddleOCR runtime and OpenCV
    text models were blocked by network or licence (`docs/research/OCR_TECHNOLOGY_COMPARISON.md`).
49. Extraction runs inside the upload request; scanned documents take seconds each (W22).
50. Printed methods are free text and unverified; they are not linked to LOINC codes (W13, W15).

## Phase 20B data-quality completion (2026-12-20/22)

51. LOINC: all 13 mappings were looked up in LOINC 2.83, but only automatically (tx.fhir.org, cross-checked with NLM
    Clinical Tables). Every code exists and is ACTIVE, and the axes match.
    * A lookup is not a review: 0 mappings are `verified_exact`, and none is used in exchange or decisions (W13).
    * The Phase 20 description of LDL 2089-1 as "direct" was wrong and has been corrected (direct assay is 18262-6).
52. SNOMED CT remains blocked (W07). India is a SNOMED International Member, but use requires an MLDS Affiliate
    Licence via NRCeS, and none is held.
53. FHIR: 0 errors against R4 core with the official HL7 validator.
    * Against the ABDM IG 6.5.0 there are 28 errors, so the output is NOT conformant (W18).
    * By decision DR-20B-ABDM-1, the app will not author ABDM diagnostic report documents.
    * Terminology bindings were not checked against a terminology server.
54. Analyte conversions: glucose, cholesterol fractions and creatinine use cited molar masses. They are not clinically
    approved, so they only annotate a conflict and are never merged, plotted or scored (W14, HAZ-063).
    * Triglyceride, vitamin D and B12 use conventions that are not performed.
    * The HbA1c equation is cited but not performed.
55. Freshness: research only, with quoted sources. No age limit is approved or applied (W16). ADA 2025 full text was
    not obtained (publisher restriction).
56. Evaluation: the fresh set (212 cases) was generated by the same author as the engine. Its pint oracle disagrees
    with UCUM on the mmHg definition (2 cases). It is not an independent evaluation (W17).
    * v2 has two authoring errors, recorded and not edited.
    * Same-day pair labels scored 12/24, against 24/24 annotation agreement.
57. Accessibility: automated axe-core plus a scripted keyboard pass while signed in. No named human tester and no
    screen-reader session yet (W20).
58. Concurrency and recovery were verified on PostgreSQL 16 in a test cluster with up to 6 concurrent writers.
    Production-scale load was not tested.
59. Phase 18 is NOT complete (owner decision 2026-12-20). Phase 20B does not change that; the combined acceptance
    gate still applies.

## Phase 21B OCR completion (2026-12-22)

60. OCR accuracy evidence is still synthetic only. On the fresh locked v2 hold-out (282 documents, run once) the
    default reached 0.799 complete recall and 0.514 whole-report exact. The optional PaddleOCR engine reached 0.905
    and 0.710. Neither meets the 0.98 / 0.90 targets. No real reports were available (W23).
61. On that hold-out, 12 wrong observations per configuration had no mandatory check. None was shown without a
    highlight.
    * 11 were rows on a duplicated page of a text PDF. Fixed after the hold-out and not re-measured.
    * 1 was a trimester-stratified TSH interval on a text PDF. Unchanged.
62. PaddleOCR is optional and off by default. It needs about 2 GB per worker and is about 3.5× slower than
    Tesseract. Its weight licence is unconfirmed [LEGAL]. Its confidences are uncalibrated, so every value, unit
    and interval it reads is a mandatory check: verification burden is not reduced (W26).
63. Photographs stay refused in production. The better synthetic-photo results are not evidence about camera
    photographs (W21).
64. The queued worker was tested on SQLite and on PostgreSQL 16 with up to six concurrent claims. A load test at
    release volumes has not been done (W22).
65. Garbled multiplier units (`1043/uL`, `103/uL`) are left unrecognised and mandatory; they are never mapped to
    10^3 or 10^6. Users therefore correct them by hand.
66. The v2 hold-out and the full v1 selection runs used OpenCV 4.10 / NumPy 2.3 from the PaddleOCR environment
    for every configuration, not the application's OpenCV 5.1 / NumPy 2.5. On the v1 splits this moved the default
    by up to 0.04 whole-report and 0.007 recall in either direction. The hold-out was not re-run.

## Phase 23 clinical research and cardiovascular methodology (2026-12-22)

67. No cardiovascular model is approved. No user sees an estimate, and no Vital Score methodology is active.
68. The Indian evidence for Globorisk is one rural cohort (102 events, 5 years), read as an abstract. Urban, national
    and 10-year accuracy are unknown.
69. WHO, PREVENT, SCORE2, SCORE2-OP, SCORE2 Asia-Pacific, QRISK3 and AICVD are not implemented: exact parameters or
    permissions were not available.
70. Framingham BMI coefficients were checked against a secondary source only, so that model cannot be approved yet.
71. The laboratory version of Globorisk accepts cholesterol only in mmol/L. Most Indian reports use mg/dL (W14).
72. Implemented models do not count smokeless tobacco, waist size or family history. Most start at age 40, although heart
    disease in India often starts earlier.
73. No published limit was found for how old a model input may be, so age is shown and never enforced (W16).
74. The research was done by one team without independent screening or a formal risk-of-bias rating.
75. The heart-health panel has automated tests only. No usability study was run.

## Phase 19 medical AI reliability (2026-12-22)

76. Every Phase 19 question was written by the developer. The hold-out has been run and later results on it are not
    independent (W25).
77. The hold-out showed 2 of 28 active emergencies missed. The layers added afterwards caught 34 of 35 unseen indirect
    descriptions, but these came from the same developer. A missed emergency remains possible (HAZ-070).
78. The semantic emergency check is English only and needs the embedding model. Without it, indirect wording mostly gets
    only the 112 notice. The first message after a restart waits while the model loads.
79. Some ordinary messages get an emergency response: 2 of 35 in the last round (HAZ-071). General statements about oneself
    get a 112 notice even when nothing is wrong.
80. Strict Hit@4 on the frozen Phase 18 set is 93.0%, below the 96.5% target.
81. Hindi and Telugu questions are not answered. Related English sources are offered in development only (W05).
82. Seven frozen answers cite documents that their label list does not include. The developer read them; nobody independent
    has (`governance/phase19_adjudication.json`).
83. The claim checker accepted 1 of 26 unseen false claims (a dropped population) and rejected 1 of 8 true ones.
84. Models were compared on 5,019 of 20,908 passages, not the full library.

## Phase 22

85. Accessibility was checked with axe and scripted keyboard tests only. No person using a screen reader has tested the new
    pages, so WCAG 2.2 AA conformance is not claimed (W20).
86. Hindi and Telugu menu labels are drafts written during development. No native speaker has reviewed them. They cover menus
    only and are off in production (W05).
87. The grouping of conditions and tests by body part has not been reviewed by a clinician.
88. In production the body explorer shows no quotes or illustrations until sources and images are approved (W09).
89. There is no secure sharing with a clinician. A person can save a PDF and choose whom to give it to; once saved, the file is
    outside PreventVital's control.
90. Care Plan entries send no alerts. The page says so.
91. LDL cholesterol results are not joined in a trend when the report does not print the test method. This is the Phase 20
    rule, now explained in words.
92. Speed was measured on one development machine with one user. These are not production figures.

### Phase 24 (2026-12-23)

93. No independent security review or penetration test has been done. The OWASP tables are a self-assessment.
94. Patients sign in with a password only. Staff need a code from an authenticator app since audit package 2; it is not
    phishing-resistant (`docs/security/ACCOUNT_SECURITY.md`).
95. One advisory in Pillow has no fixed release (nine with ChromaDB and orjson until audit package 6). It is judged not reachable, without independent
    confirmation (W08).
96. The weekly source and dependency checks run only after a merge to the default branch, so they have not been seen running (W06).
97. The load test used one machine and synthetic reports. No target load has been agreed (W22).
98. The red-team set has 36 prompts written by the developer. Emergency wording outside the known patterns can still be missed.
99. Security alerts are written to the log. Nobody is notified until an operator connects them.
100. The DPDP assessment is a list of gaps by the developer. There is no age check, grievance contact or breach contact.
101. After a worker crash a report waits up to five minutes before the next attempt.

### Phase 25 (2026-12-23)

102. The release drill, journey and timings used local containers and synthetic data. Nothing has run on a hosting platform.
103. The document-reading set was reused in the release image. It confirms the environment, not accuracy on unseen reports.
104. All releases since Phase 13 carry the same version label. Use the commit and image digest to tell them apart.
105. A row that a scan reads twice is only a hint, not a required check (one case in 282 synthetic documents).
106. A closed release gate is now named correctly in VITA, but no usability test has checked that people understand it.

## Audit package 2, accounts and sign-in

107. Registration and password recovery need an outgoing mail service. None has been chosen, so the journey was tested with a local
     mailbox only.
108. Passkeys are not built, because they belong to one final web address and that is not decided.
109. Staff accounts from before the package need a setup code, handed over in person, before they can sign in.
110. Somebody can block another person's sign-in for up to 15 minutes at a time, and after 100 failures until a password reset.
111. The account checks are the developer's own. There was no independent penetration test.

## Audit package 3, laboratory reports and inputs

112. Every measurement used synthetic reports made by the developer. No real laboratory report and no real photo was available.
113. A result line that text recognition does not find at all, or text inside a picture on a page with real text, cannot be listed as
     unread. In the second case the page says that a picture was not read.
114. The reader still reads only 97 of 210 results on unfamiliar page designs. The others are now visible, and the person has to type
     them in.
115. When a report prints earlier results next to the new one, the wrong column can be taken. Such a line is flagged and listed, but the
     person has to notice.
116. About one in eight complete scans lists a line that holds no result (17 of 135 in the known set).
117. Three of 63 unseen test names were not recognised (target: at most one). The names come from web pages, not printed reports.
118. The accepted input values of the cardiovascular models are partly the developer's and need a clinician. A range cannot find a wrong
     unit when the number stays inside it.
119. Ages stored before this package have no date and are not used until the person confirms them.
120. A scan with a strong shadow now counts as a photo and is refused in production.
121. The audit measured pictures with library defaults instead of the application's settings. Package 3 measured both.
122. No person has reviewed any of the 31 open requests, and `main` is unprotected. Package 4 prepared both; only the owner and a
     reviewer can do them.
123. The type check stops new findings only. 339 existing ones are recorded in `governance/type_findings.json` and not fixed. Most of the
     code has no type annotations inside its functions, so the check sees little of it.
124. The reasons why hazards are open and the wording of HAZ-082 and HAZ-083 come from the engineer. No risk committee has read them.
125. The browser journey in CI uses one browser, one text report and synthetic data. It is no test with patients.
126. The release label still reads 0.13.0 R1-rc.1. The health page now names the commit when the build passes it.
127. The vector search is approximate: in about 7% of the questions it misses at least one of the 20 best texts. Answers can differ slightly
     between two builds of the same index: two CI runs of one commit differed in one of 165 answers.

## Audit package 5, answer quality

128. On 100 questions written by others, the developer graded 38 answers as direct and 1 as about another condition (target: 90 and 0). No
     outside person has graded any answer.
129. VITA declines more often than before: 33 of those 100 questions, and five more answerable ones on the NCD held-out set. Some are gaps in the
     library, some are questions that the rules do not recognise.
130. The lists of synonyms and similar names in `preventvital/knowledge/passages.py` were written by the developer and need a clinician.
131. The reading grade depends on how lists are counted (7.6 or 12.4), fits English only and says nothing about understanding.
132. A database filled before this package shows lists as running text until its sources are imported again.
133. The question texts of the final set have no stated licence and are not in the repository. Others need the public source to repeat it.

## Audit package 6, operations and architecture

134. Speed was measured on one test machine for 40 seconds per level with a guessed number of users. No real host, no agreed target
     (`docs/operations/CAPACITY.md`).
135. Alerts were delivered to a local receiver only. Nobody is named to receive them, and no rehearsal with people took place.
136. No key management service is connected. The interface was tested against a local imitation; the design had no outside review.
137. Copies of the audit seals go to a directory. Whether that is outside the server depends on the hosting, which is not chosen.
138. Unsaved chats and the anonymous profile are now stored encrypted for six hours. The notice needs a legal review **[LEGAL]**.
139. With several instances, reports must be kept in the database, which grows with them. No object storage was built or tested.
140. The database itself is still one server. If it stops, only emergency answers, the original chat and public pages work.
141. If a report worker dies while reading a report, the alert and the next attempt come after up to five minutes.
142. The description of the API is made from the answers of the test suite. An answer that no test produces is not described.
143. The older text extractor of the laboratory reader stays, as a comparison and a way back; it is no second page.

## Audit package 7, outside people

144. No outside person has been named, asked or appointed for any of the 13 roles. The letters and forms are preparation, not review.
145. The emergency texts exist in English only. Hindi and Telugu messages are partly recognised, but the answer is in English.
146. The order in which sources are proposed for review comes from the developer's questions, not from use by people.
147. The published heart equations give a lower risk for a worse value in some cases: for the 2013 equations mostly cholesterol and HDL in women.
     The audit had named only age and smoking.
148. The CDSCO guidance of July 2026 was read in summaries only. Its server does not answer from the development environment.

## Final corrections (2026-12-24)

149. **Corrected in code on 2026-12-28 (AI-03), independent check open.** Before: importing the library with the search model shows no progress and keeps a SQLite database locked until it ends (PO-06, deferred by the owner;
     `docs/audit/PERFORMANCE_BACKLOG.md`).
150. The installation by the README is tested on Linux with Python 3.12 and 3.13 only. The lock file also covers macOS and Windows, untested.
151. On a tall axis a value directly next to a printed limit cannot be told apart by eye. The words and the table give the exact comparison.
152. The browser checks of the corrections were written by the developer. No patient, clinician or accessibility expert has looked at the result.

## VITA remediation (2026-12-25)

153. VITA quotes sentences of stored pages. The tiles group and count quotations; no one writes or checks a summary, and no clinician has read them.
154. The 98 questions, their labels and the automatic measure were written by the developer. A sentence counts as on topic when it names the condition.
155. "Stroke" and "stroke warning signs" show emergency help, not an explanation. The emergency rules were not changed.
156. Spelling repair changes one letter in names of conditions and tests, in English only. The page always says what was read.
157. Two answers of the older sets that were given before are now declined, and 8 of 266 older questions in balance
     (Phase 19 hold-out 49 to 47 of 58, Phase 8B 79 to 77 answered; `docs/quality/VITA_REMEDIATION.md`, section 2).
158. A sentence from a pop-up definition of a source can still appear beside the main point ("Proteins make up the structure of a cell" under cholesterol).
159. The drawing "Where in the body" is a schematic for 9 groups of organs. Conditions outside the page My Body have none.
160. Outside production the server refuses other computers. A forwarding program on the same computer that hides itself completely cannot be recognised.
161. **Corrected in code 2026-12-25, independent check open** ([report](CLINICAL_GOVERNANCE_CORRECTION.md)). Before: A single signed-in clinician can set a document to "approved". The software does not check that two reviewers agreed in the portal, that the clinician's
     qualification was verified, or that a conflict of interest was declared. Release gates still keep the content closed ([Phase 14 readiness](PHASE14_CLINICAL_VALIDATION_READINESS.md)).
162. **Corrected in code 2026-12-25.** Before: After a disagreement of reviewers the portal cannot record who settled it.
163. The Phase 14 protocols and their limits are drafts of the developer. No clinician, statistician or ethics committee has read them.
164. **Corrected in code 2026-12-25, independent check open.** Before: Reading of reports, health records and saved conversations are not refused in production when their release gates are closed
     (`release_checklist`: reported only). A pilot needs a real lock or a version without them (RB-3, `PHASE15_CLINICAL_PILOT_READINESS.md`).
165. **Partly corrected 2026-12-25: SG-9 and SG-11 are still missing.** Before: A pilot needs functions that do not exist: registration by invitation, age check, one switch that leaves only emergency help, study
     fields in incident reports, download of all data of a person, a signal to a doctor on duty (SG-6 to SG-11).
166. Whether a reviewer's qualification is genuine is checked by a person, not by the software. Several convincing false identities, or direct access to the
     database, defeat the rule of two reviewers ([report](CLINICAL_GOVERNANCE_CORRECTION.md), section 5).
167. Each release gate is still decided by one accountable person; only content and configurations need two reviewers.
168. Pilot, emergency stop, reviews of content and the export of all data have no pages yet; they work through the API. The registration page has no field for an
     invitation code.
169. The export of all data names computed results without their text, because that is unapproved interpretation. Whether this satisfies the right of access is undecided [LEGAL].
170. The browser check of the demonstration on Windows failed once in CI (commit `a329a8b`): the page My Trends did not show its list within 30 seconds. The same
     commit passed in the parallel run, and more than 260 page loads under load did not repeat it. **Cause unknown.** The check now records what the page showed.
171. **Corrected in Phase 17** ([measurement](../operations/phase17/PERFORMANCE.md)); each process now needs 20 connections. Earlier text: a request can use two database connections (the person's session and the request limiter or audit log). A development server without a limit on simultaneous
     requests can run out of its 15 connections and answers 503 after 30 seconds. The release server handles 4 requests at once and cannot reach this limit.
172. **Corrected after Phase 16, remainder open; since Phase 17 a restored database is closed until this is done, and removed roles, second factors and old passwords do not come back.** Single deletions and withdrawn consents are now also deleted and withdrawn again after a restore. Remaining: nothing is known of single deletions made before this change; the newest entries are lost if the list is
     lost; corrections, roles, blocked accounts and passwords go back to the state of the backup; until `maintenance` has run the data is there ([steps](../operations/BACKUP_AND_RECOVERY.md)).
173. The regulatory papers of Phase 16 were written without the CDSCO guidance of July 2026, the changes of the device rules after 2017, the IMDRF papers, the ABDM policy and the
     text of the ISO and IEC standards ([report](PHASE16_REGULATORY_READINESS.md), section 4).
174. From about 13 May 2027 the data protection rules ask for data and logs to be kept for one year; the service deletes at once and gives no end for its list of actions. **Undecided [LEGAL].**
175. The lock of a restored database is unknown to versions before Phase 17. An older image with such a database would answer. Only a closed network protects then
     ([runbook](../operations/DISASTER_RECOVERY_RUNBOOK.md), section 6).
176. A snapshot or point-in-time recovery of the provider is noticed only by comparing audit seals with their copies outside the database: not when it is younger than an hour, not without a
     separate safekeeping volume, and up to ten minutes late while the program runs.
177. The names of the two people in a recovery are typed in and not checked. After a restore, cancelled deletion requests, changed addresses and corrections are as in the backup; approvals withdrawn since then
     count again until a person withdraws them, so clinical functions stay stopped.
178. No backup, copy of the list of deletions, alert or exercise runs anywhere: no host, storage, schedule or person on duty exists. Limits for lost data and time are proposals (24 and 4 hours).
179. A rebuilt image has the newest system updates, a running one ages. Flaws without an update and the two PostgreSQL programs in the image are not listed by any check. No image is signed.
     The base image is fixed by its checksum since 2026-12-28 (E06); a person has to renew it.
180. **Corrected on 2026-12-28 (E06).** In production `maintenance` reports an unencrypted connection to a database on another computer. It reports it and does not refuse to start. An address of this computer counts as local; if something there passes the connection on to another computer, it is not noticed.
     Earlier text: The program does not check whether the connection to the database is encrypted.
181. Prices in the cost comparison were read through a search service; some could not be confirmed at the provider ([comparison](../operations/phase17/HOSTING_AND_COSTS.md)).
182. **Cause not found.** In 2 of 10 runs on the Windows test machine during Phase 17 the browser could not load one file (`ERR_NO_BUFFER_SPACE`, no memory for a connection in Windows). It was not seen
     in the runs before. The page then says that it could not be shown, names 112 and offers to load again. The check was not relaxed; a failed run has to be looked at and repeated. Seen again on 2026-12-27 in 1 of 2 runs of #45; the repeated run passed. Both first runs of #50 failed one page or step: one named this error, in the other the browser never sent the request that saves a report and the check did not say why. Since then it names refused and failed requests.
183. Help that is always visible (AI-04) does not make VITA recognise more messages: RB-1 is open and its figures are unchanged. Whether people in a crisis notice or use the row was never tested with anybody.
184. The names of medicines for which VITA asks back come from a short list and typical endings, written by the developer. Other names, brands above all, can still be repaired wrongly; the repair is shown (CAND-03).
185. Nobody outside the project has used the conversation kit or the grading pages.
186. PreventVital and MediBot share one safety part (SEP-2). A mistake in it reaches both at once; that is the price of not having two copies that drift apart. That results are unchanged was measured on the stored sentences of this repository, not on messages of people.
187. The store for MediBot's saved chats is MediBot's own code but still lies in the folder `preventvital/` and imports `chatbot.storage`. SEP-4 left it there; it is a wrong folder name, not a wrong right.
188. PreventVital and MediBot share one database, one backup, one service stop and one recovery lock. Since SEP-4 MediBot alone uses a role that the database refuses every health table and account. This holds only when each application runs alone: the joint start, still the default, is one program with one role.
189. While old chats exist, MediBot needs PreventVital's data keys to read them, and with them could read everything. Change MediBot to its own key and re-encrypt first (`medibot rotate-encryption`), then take PreventVital's keys away.
190. On one computer a browser sends the cookies of both applications to both ports; the names differ and MediBot does not read PreventVital's, but only two host names keep them apart. A change to separate starts ends sign-ins and unsaved chats once.
191. Before SEP-3, the frozen prototype included, an unreviewed illustration could be fetched in production by an address with `/../`. No page used such an address. Corrected in SEP-3; the frozen prototype is unchanged.
192. The other direction has no such wall: PreventVital's role owns all tables, because it deletes old chats and makes the backup. It cannot read chats that MediBot encrypted with its own key.
193. MediBot's role can add false lines to the audit log and can read names and registrations of reviewers and the reasons of releases and stops. The directory with the list of deletions is common to both applications; a stranger on MediBot's server could damage it. Only the encrypted copies protect it.
194. Roles were tested on PostgreSQL 16 on test machines, not at a hosting provider. Whether a provider lets the owner create a second role has to be checked there. In development without PostgreSQL there is no wall, only a file for each application; people who used a separate start before SEP-4 find a new, empty file, and the start names the old one.

## Completion run (2026-12-28)

195. Every line of the list of deletions is now also saved in the database, together with the deletion, and `maintenance` writes a missing line into the file. A full disk or a stop
     between the two loses nothing. **HAZ-079 stays open:** when the database and the file are lost together, the deletions since the newest encrypted copy are lost.
     Such copies must lie elsewhere, and no such place exists yet (178).
196. PreventVital and MediBot have separate images, versions and release lists (SEP-6), but both images still contain the program code of `preventvital/` and `chatbot/`.
197. Until 2026-12-28 an image built on a developer's computer also held the folder `database/demo` with the invented demonstration data and its sign-in. CI had no such folder. Images built
     locally before then should be deleted. Now only `medical_knowledge.json` is taken from that folder.
198. After documents were changed on a running server, the next question about the library builds the word index again (46 seconds seen once). Other such questions are then asked to try again;
     emergency messages are answered as always.
199. "Urgent" in the list of reviews (65 of 353) goes by the topic of the source. It also marks some articles about how often something happens. A clinician has to confirm the topics.
200. The numbers on the drawings of My Body were placed by the developer along the printed pointer lines. In a first version 26 of 62 stood beside or at the edge of their part and were moved. **No anatomist
     has checked them.** On a phone of 320 px a number covers a small part such as a valve; the list beside the drawing has the same names. In production no unchecked place is shown.
201. The words about a person's own study participation (Care Plan) say what the program stores. No ethics committee has seen them. No pilot is running.
