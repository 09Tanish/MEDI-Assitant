"""
flask --app app preventvital score <command>

  import FILE                   submit a JSON scoring configuration (or a list) as DRAFT. Never approves.
  list                          stored configurations and their status
  readiness                     whether a usable scoring configuration exists
  demo-activate FORMULA VERSION NON-PRODUCTION ONLY: make a SYNTHETIC configuration available for demonstration
  demo-deactivate FORMULA VERSION

There is deliberately no command to approve a configuration: approval needs a signed-in clinician
account through the API, so every approval has an accountable identity distinct from the submitter.
"""

from __future__ import annotations

import json

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import select

from ..core import audit
from ..core.db import independent_session
from . import service
from .models import ScoringConfigRecord

score_group = AppGroup("score", help="Vital Score configurations (drafts, demonstration mode, readiness).")


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


@score_group.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def import_cmd(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    failed = 0
    for item in data if isinstance(data, list) else [data]:
        try:
            with independent_session() as s:
                rec = service.create_draft(s, _cfg(), item if isinstance(item, dict) else {}, actor_user_id=None)
                fid, ver = rec.formula_id, rec.version
            audit.record("vital_score.config.create", details={"formula_id": fid, "version": ver, "method": "cli"})
            click.echo(f"draft  {fid} v{ver}")
        except service.ScoreConfigError as exc:
            failed += 1
            click.echo(f"REJECTED  {exc.code}: {exc.message}", err=True)
    if failed:
        raise SystemExit(1)


@score_group.command("list")
def list_cmd():
    with independent_session() as s:
        rows = s.scalars(select(ScoringConfigRecord).order_by(ScoringConfigRecord.formula_id,
                                                              ScoringConfigRecord.version)).all()
        if not rows:
            click.echo("No scoring configurations are stored.")
        for r in rows:
            who = f" approved by {r.approver_name}" if r.status == "approved" else ""
            click.echo(f"{r.formula_id} v{r.version}  {r.status}{' SYNTHETIC' if r.synthetic else ''}{who}")


@score_group.command("readiness")
def readiness_cmd():
    with independent_session() as s:
        out = service.readiness(s, _cfg())
    click.echo(f"Vital Score: {out['status']}" + (f" ({out['mode']})" if out["mode"] else ""))
    if out["formula"]:
        click.echo(f"  formula {out['formula']['formula_id']} v{out['formula']['version']}")
    if out["demonstration_label"]:
        click.echo(f"  {out['demonstration_label']}")
    if out["refused_configuration_codes"]:
        click.echo("  refused: " + ", ".join(out["refused_configuration_codes"]))
    click.echo(out["note"])


@score_group.command("demo-activate")
@click.argument("formula_id")
@click.argument("version", type=int)
def demo_activate_cmd(formula_id, version):
    try:
        with independent_session() as s:
            service.demo_activate(s, _cfg(), formula_id, version)
    except service.ScoreConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    audit.record("vital_score.config.demo_activate",
                 details={"formula_id": formula_id, "version": version, "method": "cli", "mode": "demonstration"})
    click.echo(f"demo_active  {formula_id} v{version}  (synthetic; never available in production)")


@score_group.command("demo-deactivate")
@click.argument("formula_id")
@click.argument("version", type=int)
def demo_deactivate_cmd(formula_id, version):
    try:
        with independent_session() as s:
            rec = service.get_record(s, formula_id, version)
            if rec.status != "demo_active":
                raise service.ScoreConfigError("not_demo_active", "This configuration is not demonstration-active.")
            service.retire(s, formula_id, version, actor_user_id=None)
    except service.ScoreConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    click.echo(f"retired  {formula_id} v{version}")
