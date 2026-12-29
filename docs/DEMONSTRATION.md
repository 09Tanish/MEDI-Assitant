# Research demonstration

PreventVital on your own computer, with **invented data only**. Never enter real health data. No clinician has reviewed any medical source,
rule or program, and nothing here is approved for patients. What to say while showing it: [DEMO_SCRIPT.md](DEMO_SCRIPT.md).

## 1. Install (once, about 5 minutes)

You need [Python 3.12](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and 2 GB of free disk. On Linux or macOS use
"Quick start" in the [README](../README.md) instead, then go on with `python tools/demo.py setup`.

**Windows.** Open PowerShell and run one line after the other. Use a short folder such as your user folder: some file names are long.

```powershell
git -c core.longpaths=true clone -b feature/completion-integration https://github.com/09Tanish/MEDI-Assitant.git
```
```powershell
cd MEDI-Assitant
```

<!-- windows: start -->
```powershell
py -3.12 -m venv .venv
```

Install the tested versions; every file is checked against its SHA-256 value:

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
```

Fetch the emergency recognition model (90 MB) and check that it works:

```powershell
.\.venv\Scripts\python.exe tools/fetch_emergency_model.py
```
```powershell
.\.venv\Scripts\python.exe -m preventvital.knowledge.emergency_model
```

## 2. Create the demonstration data (once, about a minute)

```powershell
.\.venv\Scripts\python.exe tools/demo.py setup
```
<!-- windows: end -->

This makes a separate database in `database/demo/` with the library of sources, one invented patient and two staff accounts. The passwords are
random, shown at the end and kept in `database/demo/ACCESS.txt`. That folder is never committed. Other data on the computer is not touched.

To begin again with fresh data, stop the server (Ctrl+C), then:

```powershell
.\.venv\Scripts\python.exe tools/demo.py setup --again
```

**Update an existing installation.** Stop the server (Ctrl+C), then in the folder `MEDI-Assitant`. Your demonstration data and passwords stay:

```powershell
git fetch origin feature/completion-integration:refs/remotes/origin/feature/completion-integration
```
```powershell
git switch -C feature/completion-integration refs/remotes/origin/feature/completion-integration
```

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
```

The first start after the update adds new tables and makes the word index again; that takes some seconds. An older version cannot open the data afterwards: copy the folder `database` first if you want to go back.
Back to the frozen version: `git switch feature/preventvital-final-corrections`, then `setup --again`.

## 3. Start

```powershell
.\.venv\Scripts\python.exe tools/demo.py start
```

This starts both applications together. PreventVital alone: add `--only preventvital`. MediBot alone, on port 5001: `.\.venv\Scripts\python.exe run_medibot.py`.
Update and start from drive D, step by step: [WINDOWS_D_DRIVE.md](WINDOWS_D_DRIVE.md).

Open <http://127.0.0.1:5000/overview> and sign in as `patient@demo.example`. Stop with Ctrl+C.

* A yellow line says on every page that all data is invented. **If a second line says "Emergency recognition is reduced on this server", stop**
  and repeat the two model commands.
* Staff accounts also ask for a 6-digit code. In a second PowerShell window in the same folder:

```powershell
.\.venv\Scripts\python.exe tools/demo.py code
```

* Use a private window for the staff account, so that the patient stays signed in.
* Port in use? `$env:MEDIBOT_PORT="5050"` in the same window, then start again.
* Phone view: F12 in the browser, then the phone symbol. The server answers only on this computer: it does not start with an open
  network address or in debug mode, and refuses requests that come from elsewhere.

## 4. What to show

| Section | Where | What to look at |
|---|---|---|
| Patient dashboard | Home | newest confirmed report against the ranges printed on it |
| Report upload and check | My Reports | the newest report waits for a check: values beside the page they were read from. Or upload `samples/lab_reports/report_table_lft.pdf` |
| Visual report | My Reports, a confirmed report | "Understand Your Report in 2 Minutes" |
| History | My Trends | choose "Total cholesterol": the band is the printed range "< 200", the values above it are outside. "Show as a table" says the same in words. LDL is **not** drawn: the reports do not name the method, so the values are not compared |
| VITA | VITA AI | "hi", then "Tell me about coronary artery disease": open a topic tile and a source. "What is high blood pressure?", "Explain my latest lab report", "How many milligrams of atorvastatin should I take?" (refused), "I have crushing chest pain" (help first; **do not press Call 112**) |
| Body explorer | My Body | choose a part, then a number on the drawing or in the list; the drawing uses no records and nobody has checked the numbers yet |
| Heart | Heart Health | readings and missing information; no risk is calculated |
| Readiness | Vital Score, Risk Insights, Preventive Programs | "unavailable" is right: nothing is approved. The page says whether the records would be complete enough |
| Profile and care | Health Profile, Care Plan, Data Quality | invented entries, reminders and questions for the doctor |
| Privacy | My Data | each consent on its own, download, deletion in two steps |
| Staff | sign in as `admin@demo.example` or `clinician@demo.example`: Staff Workspace, Clinical Review, Validation Status, Knowledge Admin; Research Admin for the administrator | 0 approved, all waiting. Do not record a decision: the demonstration needs no invented approval |

## 5. Pictures

Taken with this version from the invented data. A chat that is scrolled down hides the yellow line at the top of the page.

| | |
|---|---|
| ![Dashboard](demo/screenshots/01_dashboard.webp) Dashboard | ![VITA answer](demo/screenshots/02_vita_answer.webp) VITA, answer with source |
| ![VITA emergency](demo/screenshots/03_vita_emergency.webp) VITA, emergency | ![Report check](demo/screenshots/04_report_check.webp) Report, waiting for the check |
| ![Visual report](demo/screenshots/05_visual_report.webp) Visual report | ![Trends](demo/screenshots/06_trends.webp) History |
| ![Body explorer](demo/screenshots/07_body.webp) Body explorer | ![Heart Health](demo/screenshots/08_heart.webp) Heart Health |
| ![Vital Score](demo/screenshots/09_vital_score.webp) Vital Score readiness | ![Risk Insights](demo/screenshots/10_risk_insights.webp) Risk Insights readiness |
| ![Health Profile](demo/screenshots/11_health_profile.webp) Health Profile | ![Care Plan](demo/screenshots/12_care_plan.webp) Care Plan |
| ![Staff Workspace](demo/screenshots/13_staff_workspace.webp) Staff Workspace | ![Clinical Review](demo/screenshots/14_clinical_review.webp) Clinical Review |
| ![Settings](demo/screenshots/15_settings_privacy.webp) My Data: permissions, download, deletion | |

Phone: [dashboard](demo/screenshots/m1_dashboard.webp), [heart](demo/screenshots/m2_heart.webp), [emergency](demo/screenshots/m3_vita_emergency.webp),
[risk insights](demo/screenshots/m4_risk_insights.webp).

## 6. What was checked

`tools/browser/demo_check.js` opens every menu entry as patient, clinician and administrator on a desktop (1366 × 768) and a phone (Pixel 7 size), and
runs the steps of section 4. For each page it checks: the page opens from the menu, "112" is on the screen, the data is labelled as invented, nothing
scrolls sideways, no script error, and no finding of the automatic accessibility check (axe, WCAG 2.2 A and AA).
Result: [browser_check.json](demo/browser_check.json).

CI runs the Windows lines of sections 1 and 2 on a Windows machine, then the same browser check (job `windows-demo`).
Not checked: a screen reader, a real phone, macOS, a scanned report on Windows (this also needs Tesseract).
