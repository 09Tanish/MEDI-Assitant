# Intended use and classification (RG-01)

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

## 1. Intended use, draft

| | Draft 0.1.0, not approved ([register](../../../governance/intended_use.json)) |
|---|---|
| **Purpose** | Help adults in India understand general health information, keep their own health records in order, and know when to get urgent help |
| **Users** | Adults with their own data; clinicians and administrators for review, without access to patient records |
| **People it is about** | Adults in India. Not for children, adolescents or pregnancy when output is personal |
| **Place** | Private browser at home. No clinic, no link to hospital records |
| **Languages** | Answers in English; emergency help also in Hindi and Telugu |
| **Not for** | Diagnosis, treatment, medicines, triage, watching an unstable illness, decisions of employers or insurers, replacing 112 |

**Open point.** The software does not check age (RR-23), so "adults only" is a sentence, not a control.

## 2. Research-only restrictions today

* Research prototype. No patient, no study, no public server. The frozen version is `b7dc8fb`.
* In production every medical function is locked until all its release gates are passed. **None is passed.** Only the emergency help is always on.
* Medical texts and pictures appear in production only after two verified reviewers. **0 of 1,163 documents and 0 of 95 pictures are approved.**
* Diagnosis, medicine advice and prediction of a cardiac arrest are forbidden and cannot be opened by any gate.
* Photos of reports are refused in production. The pilot mode is off and cannot admit real people.

## 3. What decides the question

* **The stated purpose decides, not the technology.** The rules of 2017 count labels, instructions **and advertising** as part of the intended use (rule 3(v)). One sentence in an advertisement can turn information
  into a device.
* **Software can be a device by itself.** A notification of 11 February 2020, S.O. 648(E), extended the definition to software, from 1 April 2020
  ([summary by a law firm](https://trilegal.com/knowledge-repository/medical-devices-including-software-used-for-disease-prevention-to-be-regulated-as-drugs/)). Its text was not read here.
* **Classes A to D** follow the purpose and the risk; if several rules fit, the strictest one counts (First Schedule, read in a copy of 2017).
* **The guidance of 21 July 2026** (CDSCO/MD/GD/MDSW/01/2026) is the text that matters most and **could not be opened**. Reports about it say: general wellness software that names no disease is outside; so is
  software that only stores or passes on data; other software is classed by how serious the condition is and how much its result weighs
  ([Lexology](https://www.lexology.com/library/detail.aspx?g=0049fff8-5f9c-469c-8701-0a30b009a4c5), [National Law Review](https://natlawreview.com/article/code-compliance-decoding-indias-medical-device-software-guidance)).
  Guidance explains the rules; it is not a new law.
* **Internationally** the IMDRF asks two things: does the software treat or diagnose, drive a decision, or only inform; and how serious is the situation. From general knowledge; its papers could not be opened.

## 4. Each function

**Developer's view, for the professional to correct. No function has been classified by anybody qualified.**

| Function | Medical purpose? | Device? | Why | What follows |
|---|---|---|---|---|
| MediBot general health chat (original chatbot) | Non-medical if general | Likely outside | General information, same for everybody | Keep wording general; get the opinion before release |
| Grounded answers from the medical knowledge corpus | Non-medical if general | Likely outside | General information with sources; names diseases | Keep wording general; get the opinion before release |
| Emergency signposting (112, Tele-MANAS 14416) | Uncertain | Uncertain | Judges one person's message; a miss can cost a life | Always on for safety; **the first question to the professional** |
| Laboratory report extraction and organisation | Uncertain | Uncertain | Copies values and asks for a check; a wrong value can mislead | Stays locked until the opinion is there |
| Vital signs, lifestyle, history, BMI and goals | Uncertain | Uncertain | Stores and calculates BMI; no judgement | Stays locked until the opinion is there |
| Lab result interpretation by approved clinical rules | Medical | Likely a device | Interprets one person's result | Stays locked; needs clinical evidence and probably a licence |
| Vital Score | Uncertain | Depends on wording | A score of health measures; safe only if no disease is named | Stays locked; wording and formula decided together |
| Health risk rules | Medical | Likely a device | Individual risk | Stays locked; needs clinical evidence and probably a licence |
| Preventive program eligibility and matching | Medical | Likely a device | Suggests measures to one person | Stays locked; needs clinical evidence and probably a licence |
| WHO / other CVD risk-model estimate | Medical | Likely a device | Individual risk; does not exist | Stays locked; needs clinical evidence and probably a licence |
| VITA explanations of the user's own records | Uncertain | Uncertain | Explains one's own records; near to interpretation | Stays locked until the opinion is there |
| Saved conversations of VITA and MediBot (consent-gated, encrypted) | Non-medical | Likely outside | Stores text | Keep wording general; get the opinion before release |
| VITA answers drafted by a language model with tools (Phase 11) | Uncertain | Uncertain | Text by a language model; no model approved | Stays locked until the opinion is there |
| Diagnosis of a disease or condition | Medical | Would be a device | Forbidden | Stays forbidden |
| Medication or treatment instructions (doses, starting, stopping) | Medical | Would be a device | Forbidden | Stays forbidden |
| Published cardiovascular risk-model estimate (Phase 23 registry models) | Medical | Likely a device | Individual risk | Stays locked; needs clinical evidence and probably a licence |
| Individual cardiac arrest or sudden cardiac death prediction | Medical | Would be a device | Forbidden | Stays forbidden |

**The emergency help is the hardest case.** It reads the message of one person and decides what is shown, in the most serious situation there is. Switching it off would be more dangerous than
keeping it. Known today: 85 of 91 clear crisis statements recognized, on the developer's own messages ([figures](../../evaluation/EMERGENCY_FIGURES.md)); the target is all.

**One product or several?** Information, records, scores and risks sit in one application. Whether one device function draws the whole application into the rules is an open question. The software can switch each function
off separately, so a first version without any likely device function is technically possible.

## 5. Questions for the regulatory professional

1. Which functions of section 4 are medical devices under the text in force on the day of the opinion? Which class?
2. Can the emergency help stay on in a product that is otherwise only information?
3. Does copying values from a laboratory report, checked by the user, count as storing or as processing for a medical purpose? Does a trend chart change the answer?
4. Which words may a Vital Score use without naming a disease? Is a score possible at all outside the rules?
5. Does one device function make the whole application a device?
6. Who is the manufacturer if the project stays open source, and what may be offered free of charge?
7. Is the planned pilot a clinical investigation (form MD-22)? Can its data be used later for a licence?
8. Which rules hold for advertisements about health and diseases?
