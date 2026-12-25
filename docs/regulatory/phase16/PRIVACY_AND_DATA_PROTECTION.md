# Privacy impact assessment and data protection papers (RG-05)

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

Continues the [impact assessment of phase 9B](../../security/PRIVACY_IMPACT_ASSESSMENT.md), the [gap list](../../security/DPDP_GAP_ASSESSMENT.md) and the [detailed data page](../../security/DATA_PRIVACY.md).
Only invented data exists today. "Act" and "rules" are the DPDP Act 2023 and the DPDP Rules 2025, both read in the original.

## 1. Personal data, purposes, consent and keeping

"Proposed" is a proposal for the lawyer. The one-year question (section 3) can change every line of the last column.

| Data | Purpose | Consent or basis | Kept today | Proposed |
|---|---|---|---|---|
| Open chat, not saved | Answer; recognize emergencies | None asked. Basis open | 6 hours after last use | Same |
| Open chat, saved on request | Continue later | Person switches it on | Up to 365 days | Same, or shorter |
| Email, password digest, name, language | Account | Needed for the account; basis open | Until the account is deleted | Same |
| Health profile | Personal records | `health_data_storage` | Until withdrawal or deletion | Same; ask again after long silence |
| Report files and results, name printed on them | Read, check, history | `lab_report_processing` | Same | Same |
| Readings, habits, goals | Own history | `health_tracking` | Same | Same |
| History, **also of relatives** | Own history | `medical_history_storage`; relatives are not asked | Same | Same; no names of relatives |
| Appointments, reminders | Own plan | `care_planning` | Same | Same |
| VITA conversations | Continue later | `conversation_memory` | 90 days after last use | Same |
| Own records in an answer | Explain | `personalized_ai` | Not stored apart from the conversation | Same |
| Scores, risks, interpretations | Locked | As for reports | None in production | Until the source is deleted |
| Sessions, reset codes | Security | Basis open | 30 days after their end | One year if rule 6 means them |
| Counters against misuse | Security | Basis open | Up to 60 days | Same |
| List of actions (audit) | Security, proof | Basis open | **No end set** | One year at least; end to be decided |
| Access lines of the server | Security | Basis open | Host decides | One year, 180 days of it in India |
| Consent records | Proof | Basis open | **No end set** | As long as a claim is possible |
| Incident reports | Safety | Act of the person; basis open | Until the account is deleted | Longer may be needed for safety |
| Study number, invitations | Pilot, off | Study consent | Number stays without a person | As the ethics committee says |
| Names and qualifications of reviewers | Proof of review | Contract, missing | **No end set** | As long as the content is used, and after |

**Consent as built:** separate purposes, nothing preselected, version of the notice recorded, new notice asks again, withdrawal in one step. Sharing with employers cannot be switched on.
**Missing against rule 3:** a list of the data item by item, the link to complain to the Board, a listed Indian language, legal review of all nine texts.

## 2. Deletion: procedure and review

| Trigger | What happens |
|---|---|
| Delete one item, report or conversation | Gone at once, with everything computed from it |
| Withdraw one consent | Its data and what depends on it gone at once |
| Delete the account | Password and typed confirmation; at once (a delay can be set). Remains: a number without a person, consent records, list of actions |
| Withdraw from the pilot | Participation ends at once, in every state of the service. **The records of the account stay** until the person deletes them; the consent text must say so |
| Backup restored later | Everything a person deleted or withdrew is deleted or withdrawn again from a separate list, when `maintenance` runs |

**Finding P-1 (new, read in the code `preventvital/privacy/ledger.py`):** the last line. It is an example of the known hazard "erased health data returns after a restore" and was not written down so clearly before. **Corrected on 2026-12-25 in a package of its own**, after
the owner's decision: the list now covers every kind of deletion and withdrawal. What remains is in known limitation 172. The hazard stays open.

## 3. The one-year question

Rule 8(3), from about 13 May 2027: personal data, related traffic data and logs are kept **at least one year** from the processing, for the purposes of the seventh schedule (security of the State, duties under law, naming of large fiduciaries), then deleted unless another
law says otherwise. The example in the rule names a person who deletes her account.

PreventVital promises immediate deletion and does it. Three readings are possible: (a) everything is kept locked for a year, (b) only what identifies a transaction, (c) health data withdrawn by the person is outside. **The developer
does not choose.** If (a) or (b) holds, notices, software and backups change together, before that date. No code was changed.

## 4. Access and export: review

Built: one file with all own records, consents, own actions; asks for the password; works when functions are locked; is not kept.

| Asked by section 11 and rule 14 | Today | Gap |
|---|---|---|
| Summary of the data | Complete records, technical JSON | No page; no plain summary; not in an Indian language |
| Summary of the processing | Names and versions of computations | **No list of purposes and processing** |
| Everybody the data was shared with, and what | Nobody, but the file **does not say so** | One line now; a list when a host or mail service is used |
| Results computed about the person | Named, text withheld because unreviewed | Is that allowed? |
| Actions of others on the account | Only the person's own actions are listed | Staff actions that concern the person are missing |
| Open chat | Not in the file; export in the chat | Must be explained on the page |
| How to ask, how long it takes | Not published | To be published by the operator |

## 5. Breach plan

**Whoever notices it** tells the person on duty at once. The clock starts with knowledge. Do not wait for certainty.

| When | What | Who |
|---|---|---|
| At once | Stop the leak: emergency stop, change keys, end sessions. Keep logs. Write down times | Technical person |
| Within 1 hour (proposed) | Is it a breach of personal data, a cyber incident, a danger to patients? In doubt: yes | Technical person, privacy person |
| **Within 6 hours** | CERT-In: incident@cert-in.org.in, with what is known | Named contact |
| **Without delay** | Each affected person | Privacy person |
| **Without delay** | The Board: what, how much, when, where, likely effect | Privacy person |
| **Within 72 hours** | The Board in detail: facts, cause, measures, findings on who did it, repeated safeguards, report on the messages to people | Privacy person |
| If patients are in danger | [Safety procedure](../../safety/INCIDENT_RESPONSE.md), ethics committee in a study | Clinical safety officer |
| 14 days (proposed) | Cause, correction, rehearsal | All |

The 6 hours bind already; the duties toward the Board and the people start in May 2027. Following them earlier is proposed. **No person is named for any line, and nothing was rehearsed** (RG-B09).

**Message to a person (draft).** "On [date, time] we learned that [what happened]. It concerns these data of yours: [list]. It can mean: [effects]. We have [measures]. You can: [steps, for example change your password]. Questions: [name, address, phone].
If you feel unwell or in danger, do not wait for us: 112. In a crisis: Tele-MANAS 14416."

**Message to the Board, first (draft).** "[Operator, contact]. Nature: […]. Extent: [people, kinds of data]. Time and place: […]. Likely effect: […]. Details follow within 72 hours."

## 6. Others who process the data

| Service | Today | Before use |
|---|---|---|
| Host, database, disk | **None chosen** | Contract, place, deletion, help with breaches, right to check |
| Mail (registration, password) | None; the software supports it. Sees the address and a link | Same |
| Key service, outside alarm | None | Same |
| Language model outside | None. Possible in the software only with its own consent; no model approved | Not planned; new assessment |
| Laboratories, clinics, employers, ABDM | None | Not planned |
| GitHub | Code and invented data only | No patient data, ever |
| Model and library download | While building only; no personal data | Checksums, already checked |

**The register is empty: no processor is under contract.**

## 7. Transfer abroad

Today none: everything runs on one server, pages load nothing from other addresses. The act allows transfer unless the Government restricts it; no order was found, which is no proof. CERT-In asks for logs within India. Proposal: application, database, backups and logs in India; if mail or
alarms run abroad, no health data in them.

## 8. Risks

Likelihood and effect stay empty for the privacy professional, as in the [earlier list](../../security/PRIVACY_IMPACT_ASSESSMENT.md) P1 to P12. In addition:

| | Risk | Control today | Open |
|---|---|---|---|
| P13 | Deleted data comes back after a restore | List of every deletion and withdrawal, applied again by `maintenance` | Remainder of limitation 172 |
| P14 | Deletion at once breaks the one-year rule, or keeping breaks the promise | None | Legal decision |
| P15 | A child uses the open chat or registers | Personal output excludes minors by stated use only | Age check, legal opinion |
| P16 | Family history is data of people who were not asked | Notice asks for no names | Basis |
| P17 | Export file lies open on a shared computer | Password before export, not kept on the server | Warning on the future page |
| P18 | An incident is reported late because no one is named | This plan | People, rehearsal |
| P19 | Real data enters tests or the public repository | Rules, automatic checks of review material | Training |

**Conclusion of the developer:** the software protects data with sound technical means, but the service is **not ready for a real person's data**: RG-B07 to RG-B10 are open.
