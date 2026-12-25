# Pilot operations manual (CP-06)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

Says only what a pilot needs **in addition** to the manuals that exist. **No pilot server exists.**

| Topic | Manual |
|---|---|
| Installing, settings, checks | [Deployment](../../operations/DEPLOYMENT_RUNBOOK.md) |
| Backup and restore | [Backup](../../operations/BACKUP_AND_RECOVERY.md) |
| Alerts | [Monitoring](../../operations/MONITORING.md) |
| Faults, attacks, data leaks | [Technical incidents](../../operations/INCIDENT_RESPONSE.md) |
| Keys | [Keys](../../operations/KEY_MANAGEMENT.md) |
| Load | [Capacity](../../operations/CAPACITY.md) |
| Harm to persons | [Safety plan](SAFETY_PLAN.md) |

## 1. Server

| Requirement | Today |
|---|---|
| Own server and database, apart from demonstration and development; no synthetic persons beside real ones | None |
| Production mode, all gates active, version fixed and named | Release image exists; no accepted version |
| Place of the data and contract with the host decided by the privacy professional | Undecided; the template names no approved place |
| Registration for invited persons only | Built (SG-6), off; only invented people possible |
| Age asked and checked by the coordinator | Built (SG-7), with the criteria of the protocol as a proposal |
| One switch that leaves only emergency help | Built (SG-8); needs two administrators |
| Reading of reports, health records and saved conversations obey the gates | Built (SG-5); independent check open |
| Photos of reports refused | Exists, stays on |
| Data keys outside the machine; encrypted database disk | Keys: tested with a local stand-in only (AUD-06-010) |
| Twice the expected peak for 30 minutes on this host | Not measured (AUD-07-002). Expected peak of 180 people: at most 20 at the same time (assumption) |
| Independent security test on this host | None |

## 2. Who may do what

| Role | May | May not |
|---|---|---|
| Participant | Own records | Others' |
| Coordinator | Name list, appointments | See reports and chats |
| Study clinician | Flagged messages, with the participant's consent | Change records |
| Clinical safety officer | Events; pause | Approve own texts |
| Reviewer | Texts assigned to them | Approve alone |
| Administrator | Accounts, server | Read health data; approve clinical content |
| Analyst | Data without identity | Name list |

Everybody of the staff has their own account and a second factor. Rights are given by two people, checked each month, removed the same day somebody leaves. The roles in the software today are patient, clinician and administrator; **coordinator, analyst and safety officer
have no role of their own.** Until then they work outside the software.

## 3. Each day, week, month

| When | What | Who |
|---|---|---|
| Each study day | State of the server; night's alerts; signals and events; persons who did not answer | Technical person, doctor on duty |
| Each day | Backup made and checked | Technical person |
| Each week | Test alert reaches both persons within 5 minutes; restore of one backup to a test server; seals of the audit log; list of yellow events | Technical person, officer |
| Each month | Rights; vulnerabilities; approvals about to expire; copy of the audit seals outside | Both |
| Before each step | Numbers, events, corrections, decision in writing | Safety board |

**Limits (proposed, to be tested):** at most 24 hours of data lost, 4 hours until service is back, emergency texts reachable during a fault of the database. If not kept: people are called.

**Log.** Kept: who did what, when, on which record; approvals; consents; each look at a chat. Never: contents of reports or questions, names, passwords.

## 4. Support

Phone and mail in study hours, answer within one working day. Support staff give **no medical advice**; the first question is always "Are you in danger right now?" → 112. Three lists: technical, medical (to the doctor at once), privacy (to the data contact at once).
They never ask for a password and look into no account.

## 5. Training of clinicians and staff

| Part | Hours | Who |
|---|---:|---|
| What it can and cannot do; restricted functions; known weaknesses, shown openly | 1.5 | All |
| Emergency, crisis, first talk with a person in despair, with role play | 2 | Doctors, coordinators, support |
| Events: recognize, write down, report, pause | 1.5 | All |
| Consent, ask back, no pressure | 1.5 | Coordinators |
| Privacy, second factor, false mails | 1 | All |
| Do not believe the computer: 10 prepared cases, 3 of them wrong | 1.5 | Clinicians |

Test at the end: **all** emergency questions right, 80% of the others (proposed). Nobody works with participants without it. Again after every new version and after 6 months.

## 6. A participant's way

1. Notice, first talk, at least 24 hours, ask back, consent on paper.
2. Study number; account with own mail and password, made **by the participant**.
3. Consents inside the software, one at a time, none ticked.
4. Together: upload one *example* report, find a wrong value, correct it; find the emergency help; delete a report; leave the study.
5. Card with numbers. Call after 3 days.
6. End: talk, download, delete, confirmation, call after 2 weeks.

## 7. Fault

| | Example | First | Persons |
|---|---|---|---|
| 1 | Data seen by others, wrong person's report, emergency help missing | Pause at once; keep evidence | Technical person, officer, data contact, investigator. Red event |
| 2 | Service off, data lost, no sign-in | Restore; message to all with 112 and Tele-MANAS | Technical person within 1 hour; coordinator calls who is waiting |
| 3 | Slow, one function off | Next working day | Technical person |

**Rehearse before S5, with synthetic data, and write down the times:** loss of the database; restore; leaked password of staff; wrong text approved and withdrawn; message of a person in despair outside study hours; pause of everything; person on duty does not answer.

## 8. End

Notice 2 weeks before; new uploads off; download; deletion with proof; accounts closed; keys destroyed after the last backup expired; server removed; list of names deleted on its date; report.
