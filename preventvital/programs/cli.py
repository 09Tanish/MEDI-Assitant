"""
flask --app app preventvital programs <command>

  import FILE                         submit a JSON program or prioritization policy (or a list) as DRAFT.
                                      Never approves. A policy is recognised by its `policy_id`.
  list                                stored programs and policies and their status
  readiness                           which programs and which policy are usable
  demo-activate KIND ID VERSION       NON-PRODUCTION ONLY: make a SYNTHETIC program / policy available for
                                      demonstration (KIND is program or policy)
  demo-deactivate KIND ID VERSION

There is no command to approve: approval needs a signed-in clinician account (not the submitter).
There is no command to enroll anyone: enrollment is always the user's own action.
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

programs_group = AppGroup("programs", help="Preventive programs (drafts, demonstration mode, readiness).")
_KIND = click.Choice(["program", "policy"])


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


@programs_group.command("import")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def import_cmd(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    failed = 0
    for item in data if isinstance(data, list) else [data]:
        item = item if isinstance(item, dict) else {}
        kind = "policy" if "policy_id" in item else "program"
        try:
            with independent_session() as s:
                rec = service.create_draft(s, _cfg(), kind, item, actor_user_id=None)
                key, ver = getattr(rec, service.REGISTRIES[kind].key), rec.version
            audit.record(f"program.{kind}.create", details={"rule_id": key, "version": ver, "method": "cli",
                                                            "kind": kind})
            click.echo(f"draft  {kind} {key} v{ver}")
        except service.ProgramConfigError as exc:
            failed += 1
            click.echo(f"REJECTED  {exc.code}: {exc.message}", err=True)
    if failed:
        raise SystemExit(1)


@programs_group.command("list")
def list_cmd():
    with independent_session() as s:
        n = 0
        for kind, reg in service.REGISTRIES.items():
            for r in s.scalars(select(reg.model).order_by(getattr(reg.model, reg.key), reg.model.version)).all():
                n += 1
                who = f" approved by {r.approver_name}" if r.status == "approved" else ""
                click.echo(f"{kind:<7} {getattr(r, reg.key)} v{r.version}  {r.status}"
                           f"{' SYNTHETIC' if r.synthetic else ''}{who}")
        if not n:
            click.echo("No programs or prioritization policies are stored.")


@programs_group.command("readiness")
def readiness_cmd():
    with independent_session() as s:
        out = service.readiness(s, _cfg())
    click.echo(f"Preventive programs: {out['status']}" + (f" ({out['mode']})" if out["mode"] else ""))
    if out["demonstration_label"]:
        click.echo(f"  {out['demonstration_label']}")
    for p in out["programs"]:
        click.echo(f"  {p['program_id']} v{p['version']}  {p['category']}  "
                   f"{'personalised eligibility' if p['personalized_eligibility'] else 'general education only'}")
    pol = out["prioritization_policy"]
    click.echo("  prioritization: " + (f"{pol['policy_id']} v{pol['version']}" if pol["status"] == "available"
                                       else "no approved policy (eligible programs listed unranked)"))
    if out["refused_configuration_codes"]:
        click.echo("  refused: " + ", ".join(out["refused_configuration_codes"]))
    click.echo(out["note"])


@programs_group.command("demo-activate")
@click.argument("kind", type=_KIND)
@click.argument("key")
@click.argument("version", type=int)
def demo_activate_cmd(kind, key, version):
    try:
        with independent_session() as s:
            service.demo_activate(s, _cfg(), kind, key, version)
    except service.ProgramConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    audit.record(f"program.{kind}.demo_activate",
                 details={"rule_id": key, "version": version, "method": "cli", "mode": "demonstration"})
    click.echo(f"demo_active  {kind} {key} v{version}  (synthetic; never available in production)")


@programs_group.command("demo-deactivate")
@click.argument("kind", type=_KIND)
@click.argument("key")
@click.argument("version", type=int)
def demo_deactivate_cmd(kind, key, version):
    try:
        with independent_session() as s:
            rec = service.REGISTRIES[kind].get(s, key, version)
            if rec.status != "demo_active":
                raise service.ProgramConfigError("not_demo_active", "This configuration is not demonstration-active.")
            service.retire(s, kind, key, version, actor_user_id=None)
    except service.ProgramConfigError as exc:
        click.echo(f"REFUSED  {exc.code}: {exc.message}", err=True)
        raise SystemExit(1) from exc
    click.echo(f"retired  {kind} {key} v{version}")
