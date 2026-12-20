"""Knowledge snapshot rollback drill (Phase 18C). Technical exercise only; activates nothing for real.

  PYTHONPATH=. python tools/snapshot_rollback_drill.py --current <label> --previous <label> --previous-ref <git ref>

1. Validates the current snapshot against the working tree.
2. Restorability: for every corpus file and manifest the previous snapshot records, reads that file from git at
   --previous-ref and checks its SHA-256 against the snapshot. This is how a rollback restores files (by design there
   is no one-command file restore; see docs/operations/KNOWLEDGE_SNAPSHOT_ROLLBACK.md).
3. Activation path: copies both snapshot files into a temporary directory and runs activate(current), then
   activate(previous, rollback=True), with a SYNTHETIC approval object and the current eligibility state. The real
   activation log (knowledge/snapshots/activation_log.json) is never written. This checks that the code path works
   on the real snapshots and that rollback re-checks eligibility; it is not an approval and activates nothing.
   Rolling back in the working tree is refused whenever a file the previous snapshot records has changed since: by
   design the files are restored from git first.
4. Rollback after restore: extracts knowledge/corpus and knowledge/manifests at --previous-ref (`git archive`) into a
   temporary tree and repeats step 3 with the previous snapshot validated against that restored tree, using the
   CURRENT eligibility state (so a source retracted since then would still block the rollback). Nothing in the
   working tree changes.

Prints a JSON report; exit 1 if any step fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.knowledge import eligibility as E  # noqa: E402
from preventvital.knowledge import snapshots as S  # noqa: E402

SYNTHETIC_APPROVAL = {"approved": True, "review_ref": "DRILL-SYNTHETIC-NOT-AN-APPROVAL",
                      "reviewers": ["drill-reviewer-a", "drill-reviewer-b"]}


def _git_sha(ref: str, rel: str) -> str | None:
    try:
        data = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=ROOT, capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    return hashlib.sha256(data).hexdigest()


def restorable(label: str, ref: str) -> dict:
    snap = json.loads((S.SNAPSHOT_DIR / f"{label}.json").read_text())
    files = {**snap["corpus_files"], **snap.get("manifests", {})}
    bad = [rel for rel, sha in sorted(files.items()) if _git_sha(ref, rel) != sha]
    return {"label": label, "ref": ref, "files_checked": len(files), "mismatched_or_missing": bad[:20],
            "mismatch_count": len(bad), "restorable": not bad}


def activation_path(current: str, previous: str) -> dict:
    steps = []
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        for label in (current, previous):
            shutil.copy(S.SNAPSHOT_DIR / f"{label}.json", d / f"{label}.json")
        state = E.load_state()
        for label, rollback in ((current, False), (previous, True)):
            try:
                S.activate(label, actor="drill-operator", approval=SYNTHETIC_APPROVAL, directory=d,
                           rollback=rollback, eligibility=state)
                steps.append({"label": label, "rollback": rollback, "result": "activated"})
            except S.SnapshotError as exc:
                steps.append({"label": label, "rollback": rollback, "result": "refused", "reason": str(exc)[:300]})
        log = S.activation_log(d)
    return {"steps": steps, "temporary_log_active": log.get("active"),
            "real_activation_log_untouched": True}


def rollback_after_restore(current: str, previous: str, ref: str) -> dict:
    steps = []
    state = E.load_state()  # current eligibility, read before anything is redirected
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        snapdir, tree = tmp / "snapshots", tmp / "tree"
        snapdir.mkdir()
        tree.mkdir()
        for label in (current, previous):
            shutil.copy(S.SNAPSHOT_DIR / f"{label}.json", snapdir / f"{label}.json")
        archive = subprocess.run(["git", "archive", ref, "knowledge/corpus", "knowledge/manifests"], cwd=ROOT,
                                 capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
        S.activate(current, actor="drill-operator", approval=SYNTHETIC_APPROVAL, directory=snapdir, eligibility=state)
        steps.append({"label": current, "rollback": False, "tree": "working tree", "result": "activated"})
        saved = S.ROOT, S.corpus_files
        S.ROOT = tree
        S.corpus_files = lambda: sorted((tree / "knowledge" / "corpus").glob("*/*.json"))
        try:
            S.activate(previous, actor="drill-operator", approval=SYNTHETIC_APPROVAL, directory=snapdir,
                       rollback=True, eligibility=state)
            steps.append({"label": previous, "rollback": True, "tree": f"restored from git {ref}",
                          "result": "rolled_back"})
        except S.SnapshotError as exc:
            steps.append({"label": previous, "rollback": True, "tree": f"restored from git {ref}",
                          "result": "refused", "reason": str(exc)[:300]})
        finally:
            S.ROOT, S.corpus_files = saved
        log = S.activation_log(snapdir)
    return {"steps": steps, "temporary_log_active": log.get("active"),
            "events": [e["event"] for e in log.get("events", [])]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--current", required=True)
    ap.add_argument("--previous", required=True)
    ap.add_argument("--previous-ref", required=True)
    args = ap.parse_args(argv)
    real_log = S.SNAPSHOT_DIR / "activation_log.json"
    before = real_log.read_bytes() if real_log.exists() else None
    report = {
        "current_validation": S.validate(args.current),
        "previous_restorable_from_git": restorable(args.previous, args.previous_ref),
        "activation_path": activation_path(args.current, args.previous),
        "rollback_after_git_restore": rollback_after_restore(args.current, args.previous, args.previous_ref),
    }
    after = real_log.read_bytes() if real_log.exists() else None
    report["activation_path"]["real_activation_log_untouched"] = before == after
    print(json.dumps(report, indent=1))
    restored = report["rollback_after_git_restore"]
    ok = (report["current_validation"]["valid"] and report["previous_restorable_from_git"]["restorable"]
          and before == after and restored["temporary_log_active"] == args.previous)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
