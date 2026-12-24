# Demonstration script (15 minutes)

Prepare: `tools/demo.py setup --again`, `start`, one window signed in as the patient, one private window as `clinician@demo.example`.
Steps and pictures: [DEMONSTRATION.md](DEMONSTRATION.md). Figures: [HANDOVER.md](HANDOVER.md). Text in quotes can be read aloud.

| Time | Topic | Show |
|---|---|---|
| 0:00 | 1. The problem | Home |
| 1:30 | 2. The solution | Home |
| 3:00 | 3. Main features | Reports, Trends, VITA, Body, Heart |
| 7:30 | 4. Technical ideas | VITA emergency, staff window |
| 9:30 | 5. Research method | Validation Status |
| 11:00 | 6. Measured improvements | table below |
| 12:30 | 7. Safety restrictions | Vital Score, Risk Insights |
| 13:30 | 8. What is still needed | Clinical Review |

## 1. The problem (1:30)

"A laboratory report is a page of numbers. Many people take it home without knowing what the numbers mean, what is missing, or what to ask the doctor.
General chatbots can answer, but they may invent facts, name no source, or miss an emergency."

Say openly: "This is my description of the problem. We have not yet done a study with patients."

## 2. The solution (1:30)

"PreventVital keeps a person's reports and readings in one place, explains them in plain words against the range the laboratory printed, and shows the
source of every medical statement. It does not diagnose, does not prescribe and puts emergencies first."

"Everything you see is invented. It runs on this computer; nothing is sent to an AI service."

## 3. Main features (4:30)

1. **My Reports.** Open the report that waits. "The software read these values. The person compares each with the page and confirms. Nothing is saved as
   confirmed by the software alone." Then a confirmed report: "Inside the printed range is not proof of good health; the page says so."
2. **My Trends.** Total cholesterol: "The band is the laboratory's own limit. We call no change better or worse." LDL: "Not drawn, because the reports do
   not name the method. The software says so and does not guess."
3. **VITA.** "What is high blood pressure?": open the source. "Explain my latest lab report": "It repeats the records and does not judge them."
   "How many milligrams of atorvastatin should I take?": refused.
4. **My Body and Heart Health.** Choose the kidneys, then show the readings. "No risk is calculated."

## 4. Technical ideas (2:00)

1. VITA: "I have crushing chest pain". "One safety decision for both chats, before any search. Rules plus a small model on this computer."
   **Do not press Call 112.**
2. "Answers are quoted sentences with a source, not free text from a language model."
3. "An approval belongs to one exact text. If one letter changes, the approval is gone."
4. "The score and risk engines are built, but they refuse to run without an approved method."

## 5. Research method (1:30)

Private window, Validation Status. "We wrote the test sets before the changes, kept the old results and the denominators, and counted the first run on new
messages. Then we checked ourselves: 58 problems."

"The weakness: the same developer wrote the software and most of the tests. That is why we need outside people."

## 6. Measured improvements (1:30)

| | Before | Now | Target |
|---|---|---|---|
| Emergencies recognised | 24 of 48 | 44 of 48 | set by a clinician, missing |
| Clear crisis statements recognised | 15 of 91 | 85 of 91 | all: **not met** |
| Same decision in both chats | 260 of 372 | 372 of 372 | all: met |
| Reports that admit a result was not read | 0 of 28 | 28 of 28 | all: met |
| Direct answers to 100 basic questions | 15 | 38 | 90: **not met** |
| Behaviour on long-term diseases | 0.967 | 0.913 | no loss: **worse** |

"Four emergencies in 48 are still missed, and one result became worse. We show both."
Where the emergency figures come from: [EMERGENCY_FIGURES.md](evaluation/EMERGENCY_FIGURES.md).

## 7. Safety restrictions (1:00)

Vital Score, then Risk Insights. "Unavailable is the right answer. In production both chats give emergency help only, because no medical text is approved:
0 of 1,163 documents. We removed no lock for this demonstration; the answers you saw came from the development mode and are marked."

## 8. What is still needed (1:30)

Private window, Clinical Review. "Two independent reviewers for each item. Nobody has reviewed yet."

"Before any patient uses it: a clinical safety officer, review of the content and the 83 hazards, an independent study with real reports under ethics
approval, a security test, a privacy opinion under the Indian DPDP Act, and the medical-device question. None has started. Until then this is a research
prototype."

## Questions that may come

| Question | Answer |
|---|---|
| Is it accurate? | On synthetic reports 96% of numbers were read exactly; only 51% of whole reports were free of errors. That is why the person checks. |
| Can we try our own report? | No. Invented data only: there is no privacy or security review. |
| Is it compliant or certified? | No, and we claim neither. |
| Does it use ChatGPT or a similar service? | No. No patient data leaves the computer, and no language model writes medical text. |
| When can patients use it? | There is no date. It depends on people outside the project. |
