"""
Development and testing servers answer on this computer only (VITA remediation, IR-06).

Outside production, unreviewed medical sources, synthetic rules and generated keys are allowed. Such a server must not be
reached by anyone else, whatever started it. There is no setting that switches this off. Three checks:
  1. `serving_problems`: the start stops when the address to listen on is not this computer, or when a debugger is asked
     for in a way that others could reach;
  2. `install`: every request is refused unless it comes from this computer, directly and under a local name. That holds for
     servers whose address cannot be read, for a tunnel or a proxy, and for a web page that points its own name here;
  3. the debugger never runs code typed into the browser (`DEBUGGER`).
Production is not affected: it has its own checks (`config.validate_config`).
"""
from __future__ import annotations

import ipaddress
import os
import re
import sys
from pathlib import PurePath

from flask import Flask, Response, request

LOCAL_NAMES = ("localhost", "127.0.0.1", "::1")
DEBUGGER = {"use_evalex": False}      # a debug page may show an error, but never offers a Python console
_FORWARDED = ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-Ip", "Cf-Connecting-Ip", "True-Client-Ip", "Via")
REFUSED = ("This is a development server. It answers only on the computer it runs on, because its medical content has not been "
           "clinically reviewed. In an emergency call 112.\n")


def is_local(host: str | None) -> bool:
    """A name or address that only this computer can reach. An empty address means every network address."""
    name = (host or "").strip().strip("[]").lower()
    if name == "localhost":
        return True
    try:
        address = ipaddress.ip_address(name)
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    return (mapped or address).is_loopback


def _host_of(bind: str) -> str:
    if bind.startswith("unix:"):
        return "localhost"
    m = re.fullmatch(r"\[(.+)\](?::\d+)?|([^:]*)(?::\d+)?", bind)
    return (m.group(1) or m.group(2) or "") if m else bind


def addresses_asked_for(argv: list[str] | None = None, env: dict | None = None) -> list[str]:
    """The addresses named on the command line of `flask run` or gunicorn, or in their own variables."""
    argv, env = sys.argv if argv is None else argv, dict(os.environ) if env is None else env
    program = PurePath(argv[0]).name.lower() if argv else ""
    if program == "__main__.py":
        program = PurePath(argv[0]).parent.name.lower()
    flask, gunicorn = program.startswith("flask") and "run" in argv, program.startswith("gunicorn")
    if not (flask or gunicorn):
        return []
    args = argv[1:] + (env.get("GUNICORN_CMD_ARGS", "").split() if gunicorn else [])
    long, short = ("--host", "-h") if flask else ("--bind", "-b")
    found = [args[i + 1] for i, a in enumerate(args[:-1]) if a in (long, short)]
    found += [a.split("=", 1)[1] for a in args if a.startswith(long + "=")]
    if flask and not found and env.get("FLASK_RUN_HOST"):
        found = [env["FLASK_RUN_HOST"]]
    return [x if flask else _host_of(x) for x in found]


def debug_asked_for(env: dict | None = None) -> bool:
    env = dict(os.environ) if env is None else env
    return any(env.get(k, "").strip().lower() in ("1", "true", "yes", "on") for k in ("MEDIBOT_DEBUG", "PREVENTVITAL_DEBUG", "FLASK_DEBUG"))


def serving_problems(env_name: str, hosts: list[str], debug: bool, demo: bool) -> list[str]:
    """Why a server outside production must not start like this; empty when it may."""
    if env_name == "production":
        return []
    problems = [f"a {env_name} server must listen on 127.0.0.1, not on {h or 'every address'}: its medical content is not clinically "
                "reviewed. For other computers use PREVENTVITAL_ENV=production" for h in hosts if not is_local(h)]
    if debug and env_name != "development":
        problems.append("MEDIBOT_DEBUG and FLASK_DEBUG are for PREVENTVITAL_ENV=development only")
    if debug and demo:
        problems.append("MEDIBOT_DEBUG and FLASK_DEBUG must be off for the demonstration")
    return problems


def _from_this_computer() -> bool:
    return is_local(request.remote_addr) and is_local(_host_of(request.host)) and not any(h in request.headers for h in _FORWARDED)


def install(app: Flask, env_name: str) -> None:
    if env_name == "production":
        return

    @app.before_request
    def refuse_other_computers():
        return None if _from_this_computer() else Response(REFUSED, 403, mimetype="text/plain")
