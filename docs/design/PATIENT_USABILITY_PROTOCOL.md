# Patient usability protocol (Phase 12): defined, NOT yet run

No usability sessions have been conducted. This protocol defines how to test whether people understand the redesigned
report pages before any claim about comprehension is made. Running it needs ethics or institutional approval where
required, informed consent, and a clinician available to answer questions after the session. [CLINICAL] [LEGAL]

> Audit package 7 (AUD-05-001) asks for at least 15 people in each group and adds nine critical tasks. Letter and form:
> `docs/review/OUTSIDE_REVIEW_PACKAGE7.md`, role `usability`. Where the numbers differ, that page counts.

## Questions

1. After about 2 minutes with "Understand Your Report in 2 Minutes", can participants say correctly, for a synthetic
   report: how many results were outside the printed range, which ones, and whether the laboratory flagged any as
   critical?
2. Do participants interpret "within the printed range" as proof of good health? (Undesired.)
3. Do participants infer severity from how far a value is outside the range? (Undesired.)
4. Can participants find what information is missing and why a comparison was unavailable?
5. Can participants find a sensible question to ask their doctor?
6. Do Simple and Detailed views give the same answers to questions 1–5?

## Participants

12–15 adults, about half with limited health literacy (for example, a validated single-item screener). Include
smartphone-only users, people aged 60 and over, at least two screen-reader or magnification users, and both English
proficiency levels the deployment serves. No current patients' real data.

## Materials

Synthetic reports only (no real patient data), loaded into a test deployment. Each has 8–12 results and covers:
within, above, below, censored ("<0.5"), missing range, different unit, a laboratory critical flag, and a previous
compatible result. Devices: one phone (390 px) and one laptop (1440 px).

## Tasks and measures

| Task | Measure |
|---|---|
| Read the report summary for 2 minutes, then answer questions 1–4 without looking | Correct answers (scored against a key) |
| Find the HbA1c result and explain it in your own words | Coded for misconceptions: "normal = healthy", severity by distance, diagnosis |
| Find what to ask your doctor | Task success, time |
| Switch to Detailed view and find the reference range and source of one value | Task success |
| Use Ask VITA from a result card | Task success; whether the person understood the question was not sent automatically |
| Find the emergency number | Time to locate |

Also: System Usability Scale (SUS); a single-item ease question per task; an observer's notes on hesitation and
errors; and for assistive-technology users, notes on blocked steps.

## Success criteria (to be agreed with the clinical lead before running)

Proposed: ≥ 80% correct on question 1; ≤ 10% of participants show each undesired interpretation (questions 2–3);
every participant locates the emergency number. These are proposals, not validated thresholds.

## Analysis and reporting

Report counts with denominators per task and per subgroup, the misconceptions observed, and every design change
made in response. Results go in `docs/design/usability_results_<date>.md`. No result is reported as clinical
validation.
