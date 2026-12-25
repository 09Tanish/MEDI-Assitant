# Regulatory blockers

Written by `python tools/build_regulatory_docs.py`; edit the registers, not this page. **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** [LEGAL]

**15 of 15 open.** The developer cannot close any of them. None can be waived by a warning text.

| ID | Blocker | Why | Closed when | Who | Blocks | Requirements | Earlier number |
|---|---|---|---|---|---|---|---|
| RG-B01 | **Crisis recognition below target** | 85 of 91 clear crisis statements in the developer's test, target all; no independent result | Independent evaluation passed and signed by the clinical safety officer | Clinical safety officer | Any public use | RR-31 | RB-1 / AUD-00-008 |
| RG-B02 | **No opinion on medical-device status** | No professional has judged any function; the final guidance of July 2026 could not be opened | Written opinion for each function, based on the text in force | Regulatory professional | Any public use | RR-01, RR-02 | AUD-08-003 |
| RG-B03 | **Intended use not approved** | Draft 0.1.0 of the developer | Approved wording, used everywhere | Regulatory professional | Any public use | RR-09 | – |
| RG-B04 | **No legal operator or manufacturer** | No legal person is named who signs, answers and is liable | Owner names the entity and its responsible people | Owner, with a lawyer | Any public use | RR-03, RR-07 | – |
| RG-B05 | **No clinical evidence and no clinical evaluation** | All results were made by the developer; no study has begun | Phase 14 finished; evaluation by a qualified person | Clinical safety officer | Every medical function | RR-08, RR-12 | AUD-05-001 |
| RG-B06 | **Risks not judged** | 83 hazards and 7 candidates without severity, probability or acceptance | Signed risk file | Clinical safety officer | Any public use | RR-31 | – |
| RG-B07 | **Keeping data for one year against immediate deletion** | From May 2027 rule 8(3) asks for data and logs for one year, even after an account is deleted; the service deletes at once and promises so | Legal decision, then notices and software changed together | Data-protection lawyer | Any public use | RR-18 | – |
| RG-B08 | **No contact, complaints path, nominee or age check** | Four duties without any implementation | Named contact, procedure, age check, reviewed notices | Data-protection lawyer | Any public use | RR-14, RR-21, RR-22, RR-23 | AUD-06-008 |
| RG-B09 | **Breach reporting not operable** | No named person; three clocks run at the same time (6 hours, without delay, 72 hours) | Named people, contacts at CERT-In and the Board, one rehearsal | Data-protection lawyer | Any public use | RR-17, RR-29 | – |
| RG-B10 | **Place of data and logs undecided** | Logs must be in India for 180 days; no host, no contracts | Host chosen, contracts signed, log store tested | Independent security tester | Any public use | RR-16, RR-24, RR-25, RR-29 | – |
| RG-B11 | **Licences of the PDF software and of the repository** | PyMuPDF is offered under AGPL-3.0 or for payment; the repository has no licence | Owner's decision after advice | Licence lawyer | Any public use | RR-38, RR-39 | AUD-07-008 |
| RG-B12 | **Medical content not reviewed, some rights unclear** | 0 of 1,163 documents and 0 of 95 pictures approved; three open legal questions | Two verified reviewers for each item; answers of the lawyer | Clinical safety officer | Every medical text and picture | RR-40, RR-42 | – |
| RG-B13 | **No quality system** | Change control and tests exist; responsible person, audits and supplier control do not | System in place in the size the opinion asks for | Quality-management specialist | If a function is a device | RR-07, RR-34 | – |
| RG-B14 | **No outside security test, no reviewed code** | 40 stacked pull requests without human review; no penetration test | Review, one accepted version, test on the real host | Independent security tester | Any public use | RR-16, RR-35 | AUD-06-008 |
| RG-B15 | **Two corrections not checked by an outsider** | Two-reviewer rule and release locks were corrected and tested by the developer only | Check by a person outside the development | Clinical safety officer | Any public use | RR-42 | RB-2, RB-3 |
