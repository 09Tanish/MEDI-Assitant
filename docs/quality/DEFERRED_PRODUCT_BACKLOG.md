# Deferred product backlog: interface and experience

**Proposals only. Nothing in the first table is authorized, scheduled or implemented** (repository owner, 2026-12-25: record, do not implement now).
The entries come from the project's own records and from the demonstration. No patient, clinician or designer has been asked, so the
order is a developer's opinion. On 2026-12-25 the owner accepted the present interface as the research prototype baseline and kept all
entries here; none was implemented during the [Phase 14 preparation](PHASE14_CLINICAL_VALIDATION_READINESS.md). The owner can add proposals of their own as new rows.
**Numbers:** the owner's twelve packages for version 2.0 are also called UX-01 to UX-12 and mean other things. The table of both is in the [PreventVital 2.0 backlog](../product/PREVENTVITAL_2_UI_UX_RESEARCH.md), section 3.

| ID | Proposal | Why (source) | Needs first |
|---|---|---|---|
| UX-01 | A page for deleting the whole account | Deletion exists, but not as a page ([handover](../HANDOVER.md), section 11) | Privacy review of the wording |
| UX-02 | Keep the "invented data" line visible while a chat scrolls | A scrolled chat hides it ([demonstration](../DEMONSTRATION.md)) | – |
| UX-03 | Shorter, plainer answers | Reading grade is above the target ([final evaluation](../audit/FINAL_POST_OPTIMIZATION_EVALUATION.md), AUD-05-002) | Clinical review of changed wording |
| UX-04 | Full interface and answers in Hindi and Telugu | Safety messages at best today (AUD-02-008); 0 of 73 texts approved | Translators and clinical reviewers |
| UX-05 | Improvements after a test with people who use a screen reader | Only automatic and keyboard checks so far (AUD-05-004) | The test itself |
| UX-06 | Clearer explanation of why a function is switched off | No usability test has checked that people understand it ([known limitations](KNOWN_LIMITATIONS.md), 106) | A comprehension study |
| UX-07 | Progress and an estimate during the import of the library | Part of **PO-06**, which stays in the [performance backlog](../audit/PERFORMANCE_BACKLOG.md) | Owner's decision on PO-06 |
| UX-08 | Review of all pages on real phones | Only simulated screen sizes so far ([demonstration](../DEMONSTRATION.md)) | Devices |

## Proposals of the repository owner (2026-12-25)

"Now" is what the authorized [VITA remediation](VITA_REMEDIATION.md) contains. "Deferred" is **not** authorized and not started.

| ID | Proposal | Now | Deferred | Needs first |
|---|---|---|---|---|
| UX-09 | Premium patient dashboard | – | All of it | Design, test with patients |
| UX-10 | Interactive biomarker cards | – | All of it (the visual report exists since #25) | Clinical review; no judging of results |
| UX-11 | Clickable anatomical illustrations | Link from an answer to the part on the page My Body | Clickable detailed drawings, more organs | Licensed drawings, clinical review of each |
| UX-12 | Interactive medical charts | – | All of it (trend charts exist since #14) | Clinical review of what a chart may suggest |
| UX-13 | Visual chatbot responses | Answer card in VITA: key point, topics, place in the body | Diagrams and charts inside answers; the original MediBot page | Clinical review |
| UX-14 | Expandable evidence and citation cards | In VITA, one card for each source | The same on the other pages | – |
| UX-15 | Progressive disclosure of medical information | In VITA answers and the health context | Reports, Heart Health, Knowledge | Test with patients |
| UX-16 | Patient-friendly medical terminology | – | Plain-word glossary (see UX-03) | Clinical and language review |
| UX-17 | Responsive mobile experience | The new parts fit a phone (simulated) | Review of every page on real phones (see UX-08) | Devices |
| UX-18 | Improved conversational intelligence | Greetings, thanks, questions about VITA, small spelling mistakes | Follow-up questions ("and its treatment?"), memory of the topic | Safety design: an emergency must never be read as small talk |
| UX-19 | Relevant and grounded medical answers | Condition asked, no repeats, matching sources | More approved sources; outside questions and graders (AUD-05-002) | Clinicians, 0 of 1,163 documents approved |

**Rules for any later work:** emergency help stays first and reachable without an account; no judging words about results; missing data
is never shown as good or bad health; consent is never preselected; release gates stay closed; each entry needs its own authorization,
tests and change-control record.
