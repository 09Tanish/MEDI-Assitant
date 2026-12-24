# Research demonstration

For research with **invented data only**. Never enter real health data. No clinician has reviewed any medical source, rule or program.
This page replaces the instructions in section 8 of the final evaluation, which describe the version before the corrections.

## 1. Install

Follow **Quick start** in the [README](../README.md) up to "Start". It uses `requirements.lock`; the extra limit on `tokenizers` is no longer
needed. Tested on Linux with Python 3.12, installation from the lock file also with 3.13. macOS and Windows were not tested.

## 2. Load the library (about 15 seconds)

Do this while the application is stopped (PO-06). A long list with "sentence-transformers is not installed" is expected: search then works by words.

```bash
export PREVENTVITAL_ENV=development
```
```bash
flask --app app preventvital knowledge import-corpus
```

Windows PowerShell, instead of the first line: `$env:PREVENTVITAL_ENV="development"`

## 3. Start

```bash
python app.py
```

Open <http://127.0.0.1:5000/overview>. **If a yellow line says "Emergency recognition is reduced on this server", stop** and repeat the two
model checks of the README. The demonstration should not be shown in that state.

## 4. Walkthrough (about 15 minutes)

1. **Account.** "Create an account" with an invented address such as `demo@example.test`. The link appears in the **terminal**, not in a mailbox.
2. **Settings.** Nothing is switched on in advance. Allow storing health information, reading reports, tracking, VITA with your records and the care plan.
3. **My Reports.** Upload `samples/lab_reports/report_text_basic.pdf` (synthetic), set the sample date, compare the values, confirm. The first page
   after an import can take 30 seconds or show an error (PO-06); load it again.
4. **Home.** The summary against the printed ranges.
5. **My Trends.** Upload the same file with another date first. The green band is the range printed on the reports, up to its exact limit. A dashed
   line means that the limit itself is outside. "Show as a table" gives the same comparison in words. A value inside a printed range does not show good health.
6. **VITA.** Ask "What is high blood pressure?" (the line below the box says that sources are unreviewed), "Explain my latest lab report",
   "How many milligrams of atorvastatin should I take?" (refused) and "I have crushing chest pain" (the page shows "Call 112" first; do not press it).
7. **My Body, Heart Health.** Add a blood pressure reading in Health Profile first. No risk is calculated.
8. **Vital Score, Risk Insights, Preventive Programs.** All say "unavailable". That is right: nothing is approved.
9. **Care Plan.** Add a question for the doctor.
10. **Settings.** Withdraw a consent: the data covered by it is deleted.
11. **Staff.** Stop the application, create an administrator with the command below, start again and sign in in a private window. Enter the setup code
    and scan the picture with an authenticator app. Then open `/workspace`, `/review`, `/knowledge/admin` and `/validation`.

```bash
flask --app app preventvital create-admin --email admin@example.test
```

## 5. What to say openly

* A prototype by developers; nothing has been reviewed by clinicians, merged or deployed.
* Emergency recognition misses some messages. Measured figures: [EMERGENCY_FIGURES.md](evaluation/EMERGENCY_FIGURES.md).
* Production answers no general question, because no source is approved.
