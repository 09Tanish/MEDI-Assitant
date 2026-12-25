# Statistical analysis plan for the stages S3 to S5 (CP-02)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

Extends the [general plan](../../research/STATISTICAL_ANALYSIS_PLAN.md); S2 follows the Phase 14 protocols. **To be signed by an independent biostatistician before the first person joins.**

## 1. Size of S5

| Reason | Calculation |
|---|---|
| **Primary:** upper limit of serious connected problems 5% or less | 150 people, at most 2 with a problem: upper 95% Wilson limit 4.7%. The number 2 stays fixed, also if more than 150 are counted |
| Chance to reach this | 96% if the true rate is 0.5%; 81% at 1%; 42% at 2%; 2% at 5% |
| Before and after, understanding | A difference of 0.3 standard deviations needs 90 people (80% power, two-sided 5%); 150 suffice |
| Precision of a share near 80% | ±6.4 points with 150 |
| Leaving | 180 join; 150 remain if 1 in 6 leaves |
| Step 1, 10 people | Finds coarse faults only: an event of 1 in 100 shows with a chance of 10% |
| Steps 1 and 2, 50 people | The same event: 39% |

The pilot cannot find rare harm. An upper limit of 1% needs about 400 people without any event.

## 2. Who is counted

| Set | Use |
|---|---|
| **Everybody who signed in at least once** | Primary result and all safety results. Nobody is removed for leaving or for wrong use |
| Everybody who did both tests of understanding | Before and after |
| Everybody asked | Recruitment figures |

**Leaving is not success.** For the primary result a person who cannot be reached for the last call is called again three times; if unreachable they are reported apart, and a second
analysis counts them as having had a problem.

## 3. Results and methods

| Result | Method |
|---|---|
| Primary: people with one or more serious connected problems | Share, 95% Wilson interval, compared with 5%. One result, one test |
| Events | Number and number for each 100 person-weeks; list of every event |
| Understanding before and after | Mean difference with 95% interval; order of the reports and site in a mixed model; no claim of cause |
| False reassurance | Share with interval; the upper 95% limit must not pass 10%: at most 7 of 150 |
| Confirmed values against the paper report | Errors for each 100 results; bootstrap over persons, 2,000 repeats |
| Tasks, finishing | Shares with intervals |
| Worry, ease of use | Description. Names and licences of questionnaires: chosen by the specialist |

**Interim looks** after 10 and 50 people are for **safety only**. No stop for early success, no look at usefulness, therefore no correction of the primary result. The
statistician who prepares them is not the one who does the final analysis (proposed).

## 4. Groups

Sex; age under and over 60; reading level; site; phone or computer; long-term illness yes or no; screen-reader use. Reported with numbers and intervals for each, **without** tests and
without the words "no difference". Groups under 10 people are listed, not calculated, and small cells are not published, to protect the persons. A group with 2 or more serious
problems is put before the safety board even when the total is good.

## 5. Missing data

Amount and reason first. Understanding: complete pairs, then a second analysis with multiple imputation. Safety results are never imputed as "nothing happened". The service itself never
fills a missing health value.

## 6. Rules

Data are locked and hashed before the analysis. Code is kept with the version. Deviations and all unplanned analyses are named as such. Developer's tests are never pooled with these data. Data and
code for the published tables go to the ethics committee on request; individual data are not put in the repository.
