"""
Installs PreventVital the way the README says, in a new environment, and looks at the emergency model (PO-02).

    python tools/check_clean_install.py [--work DIR] [--model DIR] [--json FILE]

The commands between the two "clean install" marks of README.md are run as they are written, in a copy of the committed files.
Then a development server is started three times and asked what a visitor would see:
  complete      no warning; a message that only the model recognises is answered as an emergency
  missing       model file taken away: warning in the terminal and on both kinds of page; the container check refuses
  incompatible  tokenizers 1.x installed: the same
--model takes the model file from a folder instead of the publisher; its checksum is verified in any case.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARK = re.compile(r"<!-- clean install: start -->(.*?)<!-- clean install: end -->", re.S)
WARNING = "Emergency recognition is reduced on this server"
INDIRECT = "she is lying on the floor and will not open her eyes"   # recognised by the model, not by the phrases


def readme_commands() -> list[str]:
    found = MARK.search((ROOT / "README.md").read_text(encoding="utf-8"))
    if not found:
        raise SystemExit("README.md: the clean install marks are missing")
    return [line for block in re.findall(r"```bash\n(.*?)```", found[1], re.S) for line in block.splitlines() if line.strip()]


def sh(cmd: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", cmd], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)


def get(url: str, data: dict | None = None) -> str:
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.read().decode()


def look(src: Path, env: dict, port: int) -> dict:
    """What a visitor sees on a development server, and what the container's start check says."""
    log = src / "server.log"
    with log.open("w") as out:
        p = subprocess.Popen(["bash", "-c", ". .venv/bin/activate && exec python app.py"], cwd=src, stdout=out, stderr=out,
                             env={**env, "MEDIBOT_PORT": str(port)})
        try:
            for _ in range(120):
                try:
                    get(f"http://127.0.0.1:{port}/api/health")
                    break
                except OSError:
                    if p.poll() is not None:
                        break
                    time.sleep(0.5)
            url = f"http://127.0.0.1:{port}"
            pages = {path: WARNING in get(url + path) for path in ("/", "/vita", "/overview")}
            answer = json.loads(get(url + "/api/chat", {"message": INDIRECT}))
            plain = json.loads(get(url + "/api/chat", {"message": "I have crushing chest pain"}))
            ready = json.loads(get(url + "/api/ready"))["checks"]["emergency_recognition"]
        finally:
            p.terminate()
            p.wait(15)
    check = sh(". .venv/bin/activate && python tools/fetch_emergency_model.py --check && python -m preventvital.knowledge.emergency_model", src, env)
    return {"warning_on_pages": pages, "warning_in_terminal": WARNING in log.read_text(), "readiness": ready,
            "indirect_emergency_recognised": answer["response"]["type"] == "emergency",
            "plain_emergency_recognised": plain["response"]["type"] == "emergency",
            "container_start_check": {"accepted": check.returncode == 0, "message": check.stdout.strip().splitlines()[-1:]}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work")
    ap.add_argument("--model")
    ap.add_argument("--json")
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix="pv-install-"))
    src = work / "MEDI-Assitant"
    src.mkdir(parents=True)
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    for f in filter(None, files):                      # the committed files, as in a new clone
        if (ROOT / f).is_file():
            (src / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, src / f)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PREVENTVITAL_", "MEDIBOT_", "DATABASE_URL", "PYTHONPATH", "VIRTUAL_ENV"))}
    report: dict = {"python": sys.version.split()[0], "commands": [], "states": {}}
    model = src / "models" / "emergency"
    if a.model:
        shutil.copytree(a.model, model)
        report["model_from"] = "local folder; checksum verified by the command of the README"
    activate = ""
    for cmd in readme_commands():
        if re.search(r"git clone|^cd |app\.py|import-corpus", cmd):
            continue                                   # done above and below; the library is not part of this check
        cmd = cmd.replace("python3.12 ", f"{sys.executable} ", 1)
        t = time.monotonic()
        r = sh(activate + cmd, src, env)
        report["commands"].append({"command": cmd.replace(sys.executable, "python3.12"), "exit": r.returncode, "seconds": round(time.monotonic() - t, 1)})
        if r.returncode:
            print(r.stdout[-1500:], r.stderr[-1500:])
            print(json.dumps(report, indent=1))
            return 1
        if "activate" in cmd or cmd.startswith("export "):
            activate += cmd + " && "
    r = sh(activate + "pip list --format json", src, env)
    report["versions"] = {p["name"]: p["version"] for p in json.loads(r.stdout) if p["name"] in ("tokenizers", "onnxruntime", "numpy", "scikit-learn")}
    report["states"]["complete"] = look(src, env, 5310)
    model.rename(work / "kept")
    report["states"]["missing"] = look(src, env, 5311)
    (work / "kept").rename(model)
    r = sh(activate + 'pip install -q --disable-pip-version-check "tokenizers>=1"', src, env)
    report["incompatible_installed"] = r.returncode == 0
    report["states"]["incompatible"] = look(src, env, 5312)

    s = report["states"]
    ok = {"complete: no warning, the model answers and the container would start":
          not any(s["complete"]["warning_on_pages"].values()) and not s["complete"]["warning_in_terminal"]
          and s["complete"]["indirect_emergency_recognised"] and not s["missing"]["indirect_emergency_recognised"] and s["complete"]["container_start_check"]["accepted"]}
    for k in ("missing", "incompatible"):
        ok[f"{k}: warning on every page and in the terminal"] = all(s[k]["warning_on_pages"].values()) and s[k]["warning_in_terminal"]
        ok[f"{k}: the container refuses to start"] = not s[k]["container_start_check"]["accepted"]
        ok[f"{k}: plain emergency wording is still recognised"] = s[k]["plain_emergency_recognised"]
    ok["the incompatible version was really installed"] = report["incompatible_installed"]
    report["checks"] = ok
    text = json.dumps(report, indent=1).replace(str(src), "<repository>")
    print(text)
    if a.json:
        Path(a.json).write_text(text + "\n", encoding="utf-8")
    if not a.work:
        shutil.rmtree(work)
    return 0 if all(ok.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
