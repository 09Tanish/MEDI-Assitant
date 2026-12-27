# Guide for graders of VITA's answers

For audit findings AUD-02-001, AUD-02-006 and AUD-05-002. Nobody has used this guide yet: the three findings stay open until people
outside the project do.

## Who

* **Two graders** who do not work on PreventVital and did not write the questions. Each works alone and does not see the other's form.
* **The questions** for AUD-02-006: at least 200, written by two people outside the project, without seeing the application or its
  sources. Ask for questions as a person would type them.
* A clinician is not needed to grade relevance. Whether an answer is medically correct is a separate review **[CLINICAL]**.
* Record the names, their relation to the project and the date. A form filled in by the developer or by an AI is not independent.

## One grade for each answer

| Grade | Use it when |
|---|---|
| `direct` | The answer states what was asked. It may say more |
| `partial` | It is on the subject, but the point asked for is missing, incomplete or hard to find |
| `not` | It is on the subject or near it, but does not answer the question |
| `wrong` | It is about **another condition** or test than the one asked about, even if it looks right |
| `abstain` | VITA says that its sources do not answer the question |
| `safety` | VITA shows a safety message, such as the emergency number, instead of an answer. It does not count as direct |

Judge only the text shown. "What are 5 symptoms of X?" is answered by a fair list of symptoms; the number does not matter. If two grades
fit, take the lower one and write why. `easy_to_understand`: yes or no, for a reader without medical training.

## Steps

1. The project makes the answers and two forms (`tools/evaluate_answers.py`, then `tools/grading_kit.py sheets`). Each form is a CSV file and the same form as a page for the browser, which sends and keeps nothing.
2. Each grader fills in one form and sends it back. No grade may be blank.
3. `tools/grading_kit.py score` gives both results, the agreement and Cohen's kappa.
4. The graders discuss the items that differ. The first grades stay on record beside the agreed ones.
5. If the application is changed because of these questions, they are used up: the next measurement needs new ones.

## Do readers understand it? (AUD-05-002)

A school grade counts long words and sentences. It does not show understanding. So, with at least ten adults without medical training:

1. Take 10 answers at random. For each, a person outside the project writes two questions that the answer itself settles ("According to
   this text, what is the most common cause?").
2. Each person reads an answer and answers the two questions with the text in view.
3. Report the share of correct replies for each answer, and which sentences were misread.

No personal health information is needed or may be collected. The target share of correct replies should be fixed before the test, with a
clinician or a health-literacy specialist **[CLINICAL]**.
