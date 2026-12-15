"""
flask --app app preventvital risk <command>

  import FILE                    submit a JSON risk rule (or a list) as DRAFT. Never approves.
  list                           stored rules and their status
  readiness                      which categories have usable rules
  demo-activate RULE VERSION     NON-PRODUCTION ONLY: make a SYNTHETIC rule available for demonstration
  demo-deactivate RULE VERSION

There is no command to approve a rule: approval needs a signed-in clinician account (not the submitter).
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
from .models import RiskRuleRecord

risk_group = AppGroup("risk", help="Health risk rules (drafts, demonstration mode, readiness).")


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


@risk_group.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def import_cmd(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    failed = 0
    for item in data if isinstance(data, list) else [data]:
        try:
            with independent_session() as s:
                rec = service.create_draft(s, _cfg(), item if isinstance(item, dict) else {}, actor_user_id=None)
                rid, ver = rec.rule_id, rec.version
            audit.record("risk.rule.create", details={"rule_id": rid, "version": ver, "method": "cli"})
            click.echo(f"draft  {rid} v{ver}")
        except service.RiskConfigError as exc:
            failed += 1
            click.echo(f"REJECTED  {exc.code}: {exc.message}", err=True)
    if failed:
        raise SystemExit(1)


@risk_group.command("list")
def list_cmd():
    with independent_session() as s:
        rows = s.scalars(select(RiskRuleRecord).order_by(RiskRuleRecord.category, RiskRuleRecord.rule_id,
                                                         RiskRuleRecord.version)).all()
        if not rows:
            click.echo("No risk rules are stored.")
        for r in rows:
            who = f" approved by {r.approver_name}" if r.status == "approved" else ""
            click.echo(f"{r.category:<24} {r.rule_id} v{r.version}  {r.status}{' SYNTHETIC' if r.synthetic else ''}"
                       f"{who}")


@risk_group.command("readiness")
def readiness_cmd():
    with independent_session() as s:
        out = service.readiness(s, _cfg())
    click.echo(f"Health risk rules: {out['status']}" + (f" ({out['mode']})" if out["mode"] else ""))
    if out["demonstration_label"]:
        click.echo(f"  {out['demonstration_label']}")
    for c in out["categories"]:
        click.echo(f"  {c['category']:<24} {c['status']:<36} {', '.join(c['rules'])}")
    if out["refused_configuration_codes"]:
        click.echo("  refused: " + ", ".join(out["refused_configuration_codes"]))
    click.echo(out["note"])


@risk_group.command("demo-activate")
@click.argument("rule_id")
@click.argument("version", type=int)
def demo_activate_cmd(rule_id, version):
    try:
        with independent_session() as s:
            service.demo_activate(s, _cfg(), rule_id, version)
    except service.RiskConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    audit.record("risk.rule.demo_activate",
                 details={"rule_id": rule_id, "version": version, "method": "cli", "mode": "demonstration"})
    click.echo(f"demo_active  {rule_id} v{version}  (synthetic; never available in production)")


@risk_group.command("demo-deactivate")
@click.argument("rule_id")
@click.argument("version", type=int)
def demo_deactivate_cmd(rule_id, version):
    try:
        with independent_session() as s:
            rec = service.REGISTRY.get(s, rule_id, version)
            if rec.status != "demo_active":
                raise service.RiskConfigError("not_demo_active", "This rule is not demonstration-active.")
            service.retire(s, rule_id, version, actor_user_id=None)
    except service.RiskConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    click.echo(f"retired  {rule_id} v{version}")
