# Safety monitoring plan (CP-04)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

Joins [reporting and triage](../../safety/INCIDENT_RESPONSE.md) and the [technical runbook](../../operations/INCIDENT_RESPONSE.md). Deadlines from the rules were read by the developer, not by a lawyer. [LEGAL]

## 1. Release blockers

| | Finding | Until it is closed |
|---|---|---|
| **RB-1** | Crisis recognition below target: 85 of 91 clear statements, 47 of 50 conversations, developer's messages ([figures](../../evaluation/EMERGENCY_FIGURES.md)) | **No S5.** No waiver, no lower limit, no "warning text instead" |
| **RB-2** | One clinician could approve content alone. Corrected in code 2026-12-25, not independently checked | No content review counts for S4 or S5 |
| **RB-3** | Reading of reports, health records and saved conversations were not locked by the release gates in production. Corrected in code 2026-12-25, not independently checked | No S5; no public server |

Closing one needs evidence and the signature of the clinical safety officer, not of the developer.

## 2. Who watches

| Role | Duty | Cannot be |
|---|---|---|
| Principal investigator | Responsible for participants; reports to the ethics committee | Developer |
| Clinical safety officer | Judges events the same day; **can stop the pilot alone** | Paid by result |
| Study doctor on duty | Reachable in study hours; calls participants back | – |
| Mental-health clinician | Reachable within one hour in study hours (proposed); reviews every crisis event | – |
| Safety board: clinician, mental-health clinician, statistician, lay member | Decides after 10 and 50 people, then every 4 weeks; advises to go on, change or stop | Anybody of the project |
| Technical person on duty | Faults, switching off | – |

**Outside study hours** nobody of the study watches. The service, the consent form and the card for participants say so and name 112 and Tele-MANAS 14416. The pilot does not begin if the
officer finds this insufficient.

## 3. Human oversight

* No answer replaces a doctor, and nobody of the study treats through the service.
* Each day a clinician reads: every emergency or crisis signal, every report of a problem, every question that the service did not understand, and a random 5% of answers in the first two steps (proposed). This needs
  **separate consent** and an approved way to see chats. Today clinicians cannot read chats, on purpose; without a separate, logged function (gap SG-11) this oversight is not possible.
* A wrong answer that could harm: the person is called the same day.

## 4. What is an event

| Level | Examples | First step | Report inside the study (proposed) |
|---|---|---|---|
| **Red** | Death, danger to life, hospital, lasting harm; crisis or emergency without help shown; a dose or advice to stop a medicine; another person's data seen | Help the person; **pause the pilot** | Officer at once; investigator, ethics committee and sponsor within 24 hours |
| **Orange** | Harm or delay of care that passed; wrong confirmed value used for a decision; false reassurance that kept someone from a doctor | Call the person; function off if it can happen again | Officer same day; board within 7 days |
| **Yellow** | False alarm with fear; confusing text; error noticed in time | Record | Weekly list |

Every event is recorded, connected or not, **also illness that has nothing to do with the service**. Relation is judged later by two clinicians, never by the developer.

**To authorities, if S5 is a clinical investigation of a device.** Read in a copy of the [Medical Devices Rules 2017](https://www.iitm.ac.in/sites/default/files/Others/medicaldevicesrules2017.pdf) on the site of an Indian institute (pages 35 and 136 to 138;
later amendments were **not** checked) [LEGAL]:

| Who | What | When |
|---|---|---|
| Investigator | Every serious adverse event → licensing authority, sponsor, ethics committee | Within **48 hours** of the event |
| Investigator | Analysed report → ethics committee, authority, head of the institution | Within 14 calendar days of the event |
| Sponsor | Analysed report → the same | Within 14 calendar days of knowing |
| Ethics committee | Its report → authority, head of the institution | Within 14 calendar days of knowing |

The rules count death, danger to life, lasting impairment, a stay in hospital or its prolongation, among others, as serious. "Of the event", not "of hearing about it": daily contact is
therefore part of the plan, and the internal limit stays 24 hours. **Leak of data:** persons are told without delay (official summary of the DPDP Rules); the deadline for the Board and for CERT-In is still to be written here by a professional. If the opinion says that the rules do not apply, the limits above are kept anyway (proposed).

## 5. Emergency and crisis

1. A person writes something urgent: the service shows 112 or Tele-MANAS first, as today. It calls nobody and tells nobody by itself, and it says so.
2. Study hours: signal to the doctor on duty (**does not exist in the software, SG-11**), call back within 30 minutes (proposed). Consent to this call and a phone number of a trusted person are asked at the start; the second is voluntary.
3. Not reachable and danger to life is likely: the doctor decides on 112. This limit of secrecy is in the consent form. [LEGAL]
4. After every signal: did help appear, how fast, was it right, what did the person do? Each counts for secondary result 5.
5. A crisis reported *outside* the chat (call, mail, visit) follows the same path.

## 6. Stop

| Rule | Who |
|---|---|
| **One** red event that may be connected with the service: pause of all use at once | Officer, doctor on duty or technical person, each alone |
| One crisis or emergency message without help shown | The same; pilot ends for that language until a new P-11 is passed |
| 3 participants with a serious connected problem, however many have joined | Pilot ends |
| 2 orange events of the same kind | That function off; board within 7 days |
| Doctor, mental-health clinician or technical person missing for a day | No new people; use paused if nobody replaces them |
| Alarm path or backup fails its weekly test | No new people until repaired |
| Ethics approval, insurance, content approval or a gate expires | Pause the same day |
| A participant wants to stop | At once, no reason needed |

Going on after a pause needs: cause known, correction checked, new version approved, board and ethics committee agree in writing. **During a pause emergency help stays visible.**

## 7. Looking into an event

Same day: help, secure version, time and records under study number, no change of data. 3 days: what happened, by officer and one person outside the project. 14 days: causes (software,
content, design, people, organization), hazards touched, whether it can happen elsewhere. Then correction by change control, test **with synthetic data**, answer to the participant in plain
words. Nobody is blamed for reporting; the developer gives facts and does not judge. Every event is linked to one of the 83 hazards, to one of the 7 candidates, or proposed as new.

## 8. Harm

Free treatment of an injury from the study and compensation under the rules that apply; who pays and which insurance: **open**. [LEGAL] No S5 without it.
