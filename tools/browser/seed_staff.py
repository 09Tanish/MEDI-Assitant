"""Synthetic staff for the browser checks: prints shell exports. Runs against a test server on this machine only.

    docker exec -i pv python - < tools/browser/seed_staff.py > staff.sh      (this folder is not part of the image)
"""
import base64
import os
import secrets
import shlex
import sys
from urllib.parse import urlsplit

sys.path.insert(0, os.getcwd())
if urlsplit(os.environ.get("PREVENTVITAL_PUBLIC_BASE_URL", "")).hostname not in ("localhost", "127.0.0.1"):
    raise SystemExit("refused: this server has a public address")

from sqlalchemy import select  # noqa: E402

from app import create_app  # noqa: E402
from preventvital.core.db import transaction, utcnow  # noqa: E402
from preventvital.models import Role, StaffSecondFactor, User  # noqa: E402

app = create_app()
with app.app_context(), transaction() as s:
    for role, name in (("admin", "ADMIN"), ("clinician", "CLIN")):
        email, password = f"seed-{role}-{secrets.token_hex(4)}@example.test", secrets.token_urlsafe(18)
        u = User(email=email, password_hash=app.extensions["preventvital"].passwords.hash(password))
        u.roles.append(s.scalar(select(Role).where(Role.name == role)))
        s.add(u)
        s.flush()
        key = base64.b32encode(secrets.token_bytes(20)).decode()
        s.add(StaffSecondFactor(user_id=u.id, secret=key, confirmed_at=utcnow(), last_step=0))
        print(f"export {name}={email} {name}_PW={shlex.quote(password)} {name}_TOTP={key}")
