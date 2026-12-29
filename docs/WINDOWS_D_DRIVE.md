# Windows, D drive: update and start

For the owner's own computer. Research prototype with **invented data only**: never enter real health data, nothing here is approved for patients. Type each line in **PowerShell** and press Enter. Both applications
answer only on this computer. Install, setup and start of PreventVital run on a Windows machine of GitHub with every change. The update (part A) was tried with older demonstration data on Linux, not on Windows, and nothing on your computer.

## A. You have the project already

If your folder has another name, change only the first line.

```powershell
cd D:\MEDI-Assitant
```

Stop a running server first (Ctrl+C in its window). Look whether you changed files yourself:

```powershell
git status --short
```

**Nothing printed?** Go on. **Something printed?** Those are your own changes: keep a copy of the files before you go on.

```powershell
git -c core.longpaths=true fetch origin feature/completion-integration:refs/remotes/origin/feature/completion-integration
```
```powershell
git -c core.longpaths=true switch -C feature/completion-integration refs/remotes/origin/feature/completion-integration
```
```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
```

Your demonstration data and passwords stay in `database\demo`. The first start adds two new tables to it. **After that the older version cannot open this data any more**; copy the whole folder `database` before, if you want to go back (the key that opens the data is in it, beside `demo`).

## B. The project is not on this computer yet

You need [Python 3.12](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and 3 GB of free space on D.

```powershell
D:
```
```powershell
git -c core.longpaths=true clone -b feature/completion-integration https://github.com/09Tanish/MEDI-Assitant.git
```
```powershell
cd D:\MEDI-Assitant
```

Then the five commands between "Windows" and section 3 of [DEMONSTRATION.md](DEMONSTRATION.md).

## C. Start PreventVital

```powershell
.\.venv\Scripts\python.exe tools/demo.py start --only preventvital
```

Open <http://127.0.0.1:5000/overview>. Sign in as `patient@demo.example`; the password is printed in the window and stands in `database\demo\ACCESS.txt`.
Staff accounts also ask for a code. In a second PowerShell window in the same folder:

```powershell
.\.venv\Scripts\python.exe tools/demo.py code
```

## D. Start MediBot

In another PowerShell window in the same folder. It needs no account and no data, and can run at the same time:

```powershell
.\.venv\Scripts\python.exe run_medibot.py
```

Open <http://127.0.0.1:5001/>.

## E. If something goes wrong

| You see | Do |
|---|---|
| "Emergency recognition is reduced on this server" | stop, run `.\.venv\Scripts\python.exe tools/fetch_emergency_model.py`, start again |
| The port is in use | `$env:MEDIBOT_PORT="5050"` in the same window, then start again (for PreventVital through `tools/demo.py` and for MediBot) |
| "There is no demonstration data yet" | `.\.venv\Scripts\python.exe tools/demo.py setup` |
| The data is broken or you want to begin again | `.\.venv\Scripts\python.exe tools/demo.py setup --again`. This deletes only the invented data |
| Back to the frozen version | `git switch feature/preventvital-final-corrections`, then `tools/demo.py setup --again` |

Stop each application with Ctrl+C in its window.
