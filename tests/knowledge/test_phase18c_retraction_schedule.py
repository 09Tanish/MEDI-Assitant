"""Phase 18C (I05): scheduler tick, alerts, locking and quarantine verification. Records are synthetic; the
retraction metadata fixtures are the trimmed public ones used by the Phase 18B tests."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone

from preventvital.knowledge import eligibility as E
from preventvital.knowledge import retraction_schedule as RS

from .test_phase18b_governance import _fixture_fetch, rec

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _kw(tmp_path):
    return {"state_path": tmp_path / "state.json", "alerts_path": tmp_path / "alerts.json",
            "lock_path": tmp_path / "run.lock", "quarantine_path": tmp_path / "q.json",
            "eligibility_paths": [tmp_path / "r.json", tmp_path / "q.json", tmp_path / "g.json", tmp_path / "c.json"]}


def _retracted():
    return rec(source_id="syn_retracted", pmid="9500320", doi="10.1016/S0140-6736(97)11096-0")


def test_first_tick_runs_quarantines_verifies_and_alerts(tmp_path):
    kw = _kw(tmp_path)
    out = RS.scheduled_run([_retracted()], now=NOW, fetch=_fixture_fetch, today="2026-12-20", **kw)
    assert out["outcome"] == "ran" and out["verification"]["ok"] and out["verification"]["active_entries"] == 1
    assert [a["kind"] for a in out["alerts"]] == ["quarantine_applied"]
    state = json.loads(kw["state_path"].read_text())
    assert state["scheduler"]["configured"] is False and state["scheduler"]["verified"] is False
    assert state["scheduler"]["interval_days"] == 7 and not kw["lock_path"].exists()


def test_tick_is_skipped_until_due(tmp_path):
    kw = _kw(tmp_path)
    RS.scheduled_run([_retracted()], now=NOW, fetch=_fixture_fetch, **kw)
    last = json.loads(kw["state_path"].read_text())["last_run"]
    out = RS.scheduled_run([_retracted()], now=datetime.fromisoformat(last) + timedelta(days=3),
                           fetch=_fixture_fetch, **kw)
    assert out["outcome"] == "not_due"
    out = RS.scheduled_run([_retracted()], now=datetime.fromisoformat(last) + timedelta(days=8),
                           fetch=_fixture_fetch, **kw)
    assert out["outcome"] == "ran"


def test_outage_raises_error_alerts_and_overdue(tmp_path):
    kw = _kw(tmp_path)

    def broken(url, expect):
        raise OSError("synthetic outage")

    out = RS.scheduled_run([_retracted()], now=NOW, fetch=broken, **kw)
    kinds = {a["kind"]: a["severity"] for a in out["alerts"]}
    assert kinds == {"service_unavailable": "error"}  # one alert per service, all errors
    assert len([a for a in out["alerts"] if a["kind"] == "service_unavailable"]) == 3

    def crash(records, **_kw):
        raise RuntimeError("parser exploded")

    out = RS.scheduled_run([_retracted()], now=NOW + timedelta(days=30), run_fn=crash, force=True, **kw)
    assert out["outcome"] == "failed"
    assert [a["kind"] for a in out["alerts"]] == ["run_failed", "monitoring_overdue"]
    assert len(RS.open_alerts(kw["alerts_path"])) == 5


def test_overlapping_runs_are_prevented_and_stale_locks_taken_over(tmp_path):
    kw = _kw(tmp_path)
    kw["lock_path"].write_text("running")
    out = RS.scheduled_run([_retracted()], now=NOW, fetch=_fixture_fetch, **kw)
    assert out["outcome"] == "locked" and not kw["state_path"].exists()
    old = time.time() - RS.LOCK_STALE_SECONDS - 60
    os.utime(kw["lock_path"], (old, old))
    out = RS.scheduled_run([_retracted()], now=NOW, fetch=_fixture_fetch, **kw)
    assert out["outcome"] == "ran" and out["alerts"][0]["kind"] == "run_failed"
    assert "stale lock" in out["alerts"][0]["detail"] and not kw["lock_path"].exists()


def test_verification_detects_ineffective_or_released_quarantine(tmp_path):
    kw = _kw(tmp_path)
    state = {"findings": [{"source_id": "syn_missing", "action": "quarantine:retracted"}]}
    v = RS.verify_quarantine(state, quarantine_path=kw["quarantine_path"],
                             eligibility_paths=kw["eligibility_paths"])
    assert not v["ok"] and v["problems"][0]["problem"] == "finding_without_active_quarantine"
    # a tampered register: a retraction entry with a release next to it
    E.quarantine("syn_x", "retracted", "retraction reported by a synthetic service", path=kw["quarantine_path"])
    data = json.loads(kw["quarantine_path"].read_text())
    data["releases"].append({"entry_id": data["entries"][0]["entry_id"], "review_ref": "x", "actor": "x",
                             "note": "tampered", "released_on": "2026-12-20"})
    kw["quarantine_path"].write_text(json.dumps(data))
    v = RS.verify_quarantine({"findings": []}, quarantine_path=kw["quarantine_path"],
                             eligibility_paths=kw["eligibility_paths"])
    assert {p["problem"] for p in v["problems"]} == {"retraction_released"}


def test_only_an_operator_record_marks_the_schedule_verified(tmp_path):
    kw = _kw(tmp_path)
    RS.scheduled_run([_retracted()], now=NOW, fetch=_fixture_fetch, **kw)
    st = RS.status(now=NOW, state_path=kw["state_path"], alerts_path=kw["alerts_path"])
    assert st["scheduler"]["verified"] is False and st["due"] is False and st["open_alerts"] == 1
    sch = RS.record_schedule(description="cron hourly", seen_running_on="2026-12-21", actor="ops-1",
                             state_path=kw["state_path"])
    assert sch["verified"] is True and sch["configured"] is True
    a = RS.open_alerts(kw["alerts_path"])[0]
    RS.acknowledge(a["alert_id"], actor="ops-1", note="reviewed notice", path=kw["alerts_path"])
    assert RS.open_alerts(kw["alerts_path"]) == []


def test_committed_state_does_not_claim_a_verified_scheduler():
    st = json.loads((RS.R.STATE_PATH).read_text())
    assert (st.get("scheduler") or {}).get("verified") is not True
