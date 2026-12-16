"""Program CLI: import as drafts only, list, readiness, demo activation refused in production."""

from __future__ import annotations

from tests.programs.conftest import FIXTURES, real_like


def test_import_list_readiness_and_demo(app, tmp_path):
    runner = app.test_cli_runner()
    out = runner.invoke(args=["preventvital", "programs", "import", str(FIXTURES / "synthetic_demo_programs.json")])
    assert out.exit_code == 0 and out.output.count("draft  program") == 5
    out = runner.invoke(args=["preventvital", "programs", "import", str(FIXTURES / "synthetic_demo_policy.json")])
    assert "draft  policy synthetic-demo-priority v1" in out.output
    assert "configuration_unavailable" in runner.invoke(args=["preventvital", "programs", "readiness"]).output
    out = runner.invoke(
        args=["preventvital", "programs", "demo-activate", "program", "synthetic-demo-heart-health", "1"]
    )
    assert out.exit_code == 0 and "never available in production" in out.output
    out = runner.invoke(args=["preventvital", "programs", "readiness"])
    assert "available (demonstration)" in out.output and "DEMONSTRATION ONLY" in out.output
    assert "no approved policy" in out.output
    listing = runner.invoke(args=["preventvital", "programs", "list"]).output
    assert "demo_active SYNTHETIC" in listing and "draft SYNTHETIC" in listing
    out = runner.invoke(
        args=["preventvital", "programs", "demo-deactivate", "program", "synthetic-demo-heart-health", "1"]
    )
    assert "retired" in out.output


def test_import_never_approves_and_production_refuses_demo(app, tmp_path, monkeypatch):
    import json

    path = tmp_path / "p.json"
    path.write_text(json.dumps(real_like()), encoding="utf-8")
    runner = app.test_cli_runner()
    assert (
        "draft  program test-governance-heart-program v1"
        in runner.invoke(args=["preventvital", "programs", "import", str(path)]).output
    )
    out = runner.invoke(
        args=["preventvital", "programs", "demo-activate", "program", "test-governance-heart-program", "1"]
    )
    assert out.exit_code == 1 and "not_synthetic" in out.output
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    path.write_text(json.dumps(real_like(program_id="synthetic-x-program", synthetic=True)), encoding="utf-8")
    out = runner.invoke(args=["preventvital", "programs", "import", str(path)])
    assert out.exit_code == 1 and "synthetic_rejected" in out.output
