# Phase 16: regulatory readiness (R04)

2026-12-25. Papers for professionals; no change of the service. Built on #39, commit `5e90d27`. Record of the authorization:
[`phase16_preparation_authorization_2026-12-25.json`](../../governance/phase16_preparation_authorization_2026-12-25.json).

> **Not legal advice. No approval, no certificate, no licence, no statement of compliance.** Written by the developer. No regulatory, legal or clinical professional has read these papers. [LEGAL] [CLINICAL]

## 1. Result in short

| Question | Answer |
|---|---|
| **Are the papers ready for professionals?** | Yes. Ten papers, 42 requirements, 15 blockers, one checklist for each profession |
| **Is the product ready for the regulator or for people?** | **No.** 15 of 15 blockers open; 17 requirements must be met before any public use or pilot |
| **Is it a medical device?** | **Undecided.** Several functions probably are; all of those are locked or forbidden. The emergency help is uncertain and always on |
| **Is it lawful with regard to personal data?** | **Not assessed.** Technical protection is good; contact, age check, breach path, notices and place of data are missing |
| **Has anything been approved?** | Nothing: 0 clinical approvals, 0 passed gates, 0 of 12 conditions of the pilot, 0 of 12 of Phase 17 |

**Three levels that must not be mixed**

| Level | Who decides | State of the 42 requirements |
|---|---|---|
| Engineering readiness | Developer | 3 built and tested, 17 partly there, 12 prepared on paper, 9 missing, 1 blocked |
| Legal compliance | Lawyer, regulatory professional | **Not assessed: 42** |
| Regulatory authorization | Authority | **None: 42** |

## 2. The papers

| # | Paper | Task |
|---:|---|---|
| 1 | This report | RG-10 |
| 2 | [Intended use and classification](../regulatory/phase16/INTENDED_USE_AND_CLASSIFICATION.md) | RG-01 |
| 3 | [Indian rules](../regulatory/phase16/INDIAN_REQUIREMENTS.md), [readiness matrix](../regulatory/phase16/READINESS_MATRIX.md) | RG-02, RG-08 |
| 4 | [Standards gap](../regulatory/phase16/STANDARDS_GAP.md) | RG-03 |
| – | [From intended use to evidence](../regulatory/phase16/EVIDENCE_TRACEABILITY.md) | RG-04 |
| 5 | [Privacy impact and data protection](../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md) | RG-05 |
| 6 | [Content and licence register](../regulatory/phase16/LICENSING_REGISTER.md) | RG-06 |
| 7 | [Index of the technical documentation](../regulatory/phase16/TECHNICAL_DOCUMENTATION_INDEX.md) | RG-07 |
| 8 | [Checklist for professionals](../regulatory/phase16/EXTERNAL_REVIEW_CHECKLIST.md) | RG-10 |
| 9 | [Blockers](../regulatory/phase16/BLOCKER_REGISTER.md) | RG-10 |
| 10 | [Handover to Phase 17](../regulatory/phase16/PHASE17_HANDOVER.md) | RG-10 |
| – | [Backlog PreventVital 2.0](../product/PREVENTVITAL_2_UI_UX_RESEARCH.md) in the owner's twelve packages | RG-09 |

Matrix, blockers and evidence map are written from [one register](../../governance/phase16_regulatory_plan.json), so they cannot contradict each other; a test compares them with the registers of hazards, claims and functions.

## 3. What is new

1. **Deleting at once may break a coming rule.** From about 13 May 2027 rule 8(3) of the data protection rules asks for data and logs to be kept for one year, also after an account is deleted. PreventVital deletes at once and says so. A lawyer has to decide
   before notices or software change (RG-B07).
2. **A restored backup brings single deletions back.** Deleted accounts and conversations stay deleted. Single deleted reports or readings and withdrawn consents would return. Found by reading the code, recorded as limitation 172. Not corrected in Phase 16; corrected afterwards in [a package of its own](RESTORE_DELETIONS_CORRECTION.md).
3. **Three reporting clocks run together** after a leak: 6 hours to CERT-In (already binding), without delay to each person, 72 hours in detail to the Board (from May 2027). The plan and draft messages exist; nobody is named.
4. **The export is not a full answer to a request of access.** It lacks purposes, recipients and actions of staff, and withholds unreviewed results.
5. **Advertising is part of the intended use.** One sentence can turn a function into a medical device.
6. **Four functions have no recorded claim:** personal explanations, saved conversations, model answers and heart models. What they may say has to be written down before a professional can judge them.
7. **There is no library of PDF documents** in the repository; only permitted text was kept. The *software* that reads PDF has the open licence question. Two of its helper packages name no licence at all.
8. **Correction of an older paper:** the 90 days in the rules are the limit for answering complaints, not for every request.

## 4. What could not be read

| Text | Reason | Consequence |
|---|---|---|
| **CDSCO guidance on medical device software, 21 July 2026** | All official addresses broke off the connection | **The most important text is missing.** Everything about it comes from law firms |
| Changes of the Medical Devices Rules after 2017, notification S.O. 648(E) | Same server | The copy read may be outdated |
| IMDRF papers | Site not reachable | Categories from general knowledge |
| Policy of the national health network (ABDM) | Site refused | State of the draft of 2022 unknown |
| ICMR guidelines 2017 and 2026 | Only the list was read | For the investigator |
| ISO and IEC standards | Sold; nothing was bought | Gap assessment without the text |
| IT rules of 2011 on sensitive data | Not looked for in the original | Duties before May 2027 unclear |

Read in the original: data protection act and rules, CERT-In directions, ICMR guidelines on AI. In a copy: Medical Devices Rules 2017.

## 5. Blockers

| | | Who can close it |
|---|---|---|
| **RG-B01** | **Crisis recognition: 85 of 91 clear statements, developer's messages; target all (RB-01)** | Clinical safety officer, independent evaluation |
| RG-B02 to B04 | No opinion on device status, intended use not approved, no legal operator | Regulatory professional, owner |
| RG-B05, B06 | No clinical evidence; 83 hazards and 7 candidates not judged | Clinicians |
| RG-B07 to B10 | One-year question; contact, complaints, age; breach reporting; place of data | Data-protection lawyer, owner |
| RG-B11, B12 | Licences of software and repository; content not reviewed | Licence lawyer, clinical reviewers |
| RG-B13, B14 | No quality system; no outside security test, no human review of the code | Specialists, owner |
| RG-B15 | RB-02 and RB-03 corrected by the developer, not checked by others | Person outside the development |

**The developer can close none of them.** The cheapest first step is the same as in Phase 14 and 15: a regulatory professional and a clinical safety officer.

## 6. Kept unchanged

83 hazards, 7 candidates, 28 weaknesses, 68 audit findings, PO-06, the missed research targets, all locks, the frozen prototype `b7dc8fb`. RB-01 open; RB-02 and RB-03 wait for an independent check. No component was installed, no page was built, no patient was asked, nothing was
merged, deployed or bought.

## 7. Backlog PreventVital 2.0

The twelve packages now carry the owner's names and order. New: five components (Astryx, Bklit UI, React Bits, Magic UI, 21st.dev) and Samsung Health; principle *visual summary first, detailed information on click*; pages for
double review, invitations and emergency suspension in UX-10; withdrawal, export and invitation code in the patient packages. **Beware of the numbers:** the older list of proposals also uses UX-01 to UX-19 for other things; the page contains a table of both.

## 8. Checks

| Check | Result |
|---|---|
| New comparison of papers and registers: `tests/assurance/test_phase16_plan.py`, `tools/build_regulatory_docs.py --check` | 9 tests pass; pages current |
| Full regression with PostgreSQL | 3,120 tests pass, 4 skipped, no failure (2026-12-25) |
| Both CI workflows | See the pull request |
| Failure in the first CI run (`244467f`) | One of 32 checks. The API description demanded the names of live counters that exist only if certain tests ran before in the same process; the new test file changed the division of the tests. Corrected in `tools/api_contract.py`: any name, every entry still compared, own test. The service is unchanged |
| Safety files | None changed; no change record needed |

## 9. Next decision of the owner

Phase 17 is **not** authorized and not ready. Useful next: name the people of the first line in the [checklist](../regulatory/phase16/EXTERNAL_REVIEW_CHECKLIST.md), and decide whether finding 2 may be corrected as a small package of its own.
