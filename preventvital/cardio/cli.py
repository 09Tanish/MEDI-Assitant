"""
flask --app app preventvital cardio <command>

  reference      reproduce every published reference example (PCE Table A, Framingham reprint arithmetic, LE8
                 point tables) and print pass/fail. Mathematical reproduction only; not a clinical estimate.
  registry       print the clinical model registry status (implementation, verification, approval)

There is no command to approve a model or to calculate one for a person.
"""
from __future__ import annotations

import json

import click
from flask.cli import AppGroup

from . import reference, registry

cardio_group = AppGroup("cardio", help="Cardiovascular model registry and reference reproduction (no estimates).")


@cardio_group.command("reference")
def reference_cmd():
    results = reference.run_all()
    click.echo(json.dumps(results, indent=1))
    if not all(r["passed"] for r in results):
        raise SystemExit(1)


@cardio_group.command("registry")
def registry_cmd():
    for m in registry.load()["models"]:
        click.echo(f"{m['model_id']:36s} {m['implementation_status']:38s} {m['reference_verification']:44s} "
                   f"{m['approval']['status']}")
