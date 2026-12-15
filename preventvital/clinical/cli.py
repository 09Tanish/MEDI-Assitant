"""
flask --app app preventvital clinical <command>

  import FILE     submit a JSON rule configuration (or a list of them) as DRAFT. Never approves.
  list            list stored configurations and their review status
  readiness       show which tests have approved critical-value / borderline rules

There is deliberately no command to approve a rule: approval needs a signed-in
clinician account through the API, so every approval has an accountable identity.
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
from .models import ClinicalRuleRecord

clinical_group = AppGroup("clinical", help="Clinical rule configurations (drafts, review status, readiness).")


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


@clinical_group.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def import_cmd(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data if isinstance(data, list) else [data]
    failed = 0
    for item in items:
        try:
            with independent_session() as s:
                rec = service.create_draft(s, _cfg(), item if isinstance(item, dict) else {}, actor_user_id=None)
                rule_id, version = rec.rule_id, rec.version
            audit.record("clinical.rule.create", details={"rule_id": rule_id, "version": version, "method": "cli"})
            click.echo(f"draft  {rule_id} v{version}")
        except service.ClinicalConfigError as exc:
            failed += 1
            click.echo(f"REJECTED  {exc.code}: {exc.message}", err=True)
    if failed:
        raise SystemExit(1)


@clinical_group.command("list")
def list_cmd():
    with independent_session() as s:
        rows = s.scalars(
            select(ClinicalRuleRecord).order_by(ClinicalRuleRecord.rule_id, ClinicalRuleRecord.version)
        ).all()
        if not rows:
            click.echo("No clinical rule configurations are stored.")
        for r in rows:
            who = f" approved by {r.approver_name}" if r.status == "approved" else ""
            click.echo(
                f"{r.rule_id} v{r.version}  {r.kind}  {r.test_id}  {r.status}{' SYNTHETIC' if r.synthetic else ''}{who}"
            )


@clinical_group.command("readiness")
def readiness_cmd():
    with independent_session() as s:
        out = service.readiness(s, _cfg())
    click.echo(out["note"])
    for t in out["tests"]:
        click.echo(
            f"{t['test_id']:<18} critical: {t['critical_value_screening']:<36} "
            f"borderline: {t['borderline_interpretation']}"
        )
