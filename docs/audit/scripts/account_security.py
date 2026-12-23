"""Audit package 2: the same measurements before and after the change, on an isolated copy with synthetic accounts.

    PYTHONPATH=<checkout to measure> python docs/audit/scripts/account_security.py > result.json

Production configuration on a temporary SQLite file. No network: mail goes to a mailbox on this machine."""
import datetime, importlib.util, json, os, re, ssl, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("local_mailbox", HERE.parents[3] / "tools" / "local_mailbox.py")
local_mailbox = importlib.util.module_from_spec(spec); spec.loader.exec_module(local_mailbox)
TMP = Path(tempfile.mkdtemp()); PW = "Synthetic-Passw0rd-For-Tests"; out = {}
MAIL_DELAY = 0.15
box = local_mailbox.Mailbox(delay=MAIL_DELAY); box.__enter__()
ENV = {"PREVENTVITAL_ENV": "production", "MEDIBOT_SECRET_KEY": "synthetic-probe-signing-key-0123456789-abcdefghij",
       "PREVENTVITAL_DATA_KEYS": "synthetic-production-like-key-material-000000", "PREVENTVITAL_ALLOW_SQLITE": "1",
       "PREVENTVITAL_MAIL_TRANSPORT": "smtp", "PREVENTVITAL_SMTP_HOST": "127.0.0.1", "PREVENTVITAL_SMTP_PORT": str(box.port),
       "PREVENTVITAL_SMTP_FROM": "no-reply@example.test", "PREVENTVITAL_SMTP_SECURITY": "local",
       "PREVENTVITAL_PUBLIC_BASE_URL": "https://preventvital.example.test", "PREVENTVITAL_LAB_STORAGE_DIR": str(TMP / "files"),
       "PREVENTVITAL_KNOWLEDGE_DIR": str(TMP / "index"), "PREVENTVITAL_EMBEDDING_BACKEND": "hashing"}
os.environ.update(ENV)
from sqlalchemy import select
from app import create_app
from preventvital.models import Role, User

def start(limits=None):
    app = create_app(db_path=str(TMP / "p.db"), env="production", overrides={"AUTO_MIGRATE": True, **({"RATE_LIMITS": limits} if limits else {})})
    mailer = app.extensions["preventvital"].mailer
    if not hasattr(mailer, "security"):         # before the change the mailer always asks for STARTTLS; the mailbox has none
        def send(to, subject, body, _m=mailer):
            import smtplib
            with smtplib.SMTP(_m.host, _m.port) as s: s.sendmail(_m.sender, [to], f"Subject: {subject}\r\n\r\n{body}")
        mailer.send = send
    return app

class Browser:
    def __init__(self, app): self.c = app.test_client(); self.c.environ_base["HTTP_X_FORWARDED_PROTO"] = "https"
    def get(self, p): return self.c.get(p)
    def post(self, p, body):
        t = self.c.get("/api/v1/auth/csrf").get_json()["csrf_token"]
        return self.c.post("/api/v1" + p, json=body, headers={"X-CSRF-Token": t})

def add_user(app, email, role="patient"):
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        u = User(email=email, password_hash=ext.passwords.hash(PW)); u.roles.append(s.scalar(select(Role).where(Role.name == role)))
        s.add(u); s.commit()

def tries(app, email="known@example.test"):
    b, n = Browser(app), 0
    while n < 40 and b.post("/auth/login", {"email": email, "password": f"Wrong-Passw0rd-{n}"}).status_code == 401: n += 1
    return n

app = start(); add_user(app, "known@example.test"); add_user(app, "admin@example.test", "admin"); add_user(app, "second@example.test")
# AUD-06-003
first = tries(app); out["AUD-06-003"] = {"wrong_passwords_until_block": first, "more_after_a_restart": tries(start())}
a, b = start(), start(); out["AUD-06-003"]["with_two_processes"] = tries(a, "second@example.test") + tries(b, "second@example.test")
# AUD-06-002
b = Browser(app); out["AUD-06-002"] = {"reset_page_status": b.get("/account/reset-password").status_code}
wide = {k: (10**6, 60) for k in app.extensions["preventvital"].cfg["RATE_LIMITS"]}
app = start(wide); have = len(box.messages)
Browser(app).post("/auth/password/reset-request", {"email": "known@example.test"})
token = re.search(r"token=(\S+)", box.wait(have + 1)[-1]["body"]).group(1); codes = []
barrier = threading.Barrier(8)
def use(i):
    br = Browser(app); t = br.c.get("/api/v1/auth/csrf").get_json()["csrf_token"]; barrier.wait()
    codes.append(br.c.post("/api/v1/auth/password/reset", json={"token": token, "new_password": f"Brand-New-Synth3tic-{i}"}, headers={"X-CSRF-Token": t}).status_code)
ts = [threading.Thread(target=use, args=(i,)) for i in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
out["AUD-06-002"]["one_token_used_8_times_at_once"] = {str(c): codes.count(c) for c in sorted(set(codes))}
out["AUD-06-002"]["token_used_again_later"] = Browser(app).post("/auth/password/reset", {"token": token, "new_password": "Yet-Another-Synth3tic"}).status_code
# AUD-06-004
b = Browser(app); r = b.post("/auth/login", {"email": "admin@example.test", "password": PW})
out["AUD-06-004"] = {"sign_in_status": r.status_code, "admin_user_list_with_password_only": b.get("/api/v1/admin/users").status_code}
# AUD-06-006
def measure(path, body, n=40):
    known, unknown, answers = [], [], {"known": set(), "unknown": set()}
    for i in range(n):
        for kind, email, times in (("known", "second@example.test", known), ("unknown", f"nobody{i}@{path.strip(chr(47)).replace(chr(47), chr(45))}.example.test", unknown)):
            br = Browser(app); tok = br.c.get("/api/v1/auth/csrf").get_json()["csrf_token"]; t0 = time.perf_counter()
            r = br.c.post("/api/v1" + path, json=body(email), headers={"X-CSRF-Token": tok}); times.append((time.perf_counter() - t0) * 1000)
            j = r.get_json(); j.pop("csrf_token", None); answers[kind].add((r.status_code, json.dumps({k: (v if k != "user" else "account data") for k, v in j.items()}, sort_keys=True)))
        time.sleep(0.02)
    return {"same_answer": answers["known"] == answers["unknown"], "known": sorted(answers["known"])[0], "unknown": sorted(answers["unknown"])[0],
            "median_ms_known": round(statistics.median(known), 1), "median_ms_unknown": round(statistics.median(unknown), 1)}
probe = Browser(app).post("/auth/register", {"email": "probe@example.test", "password": PW})
with_pw = probe.status_code != 400
out["AUD-06-006"] = {"register": measure("/auth/register", (lambda e: {"email": e, "password": PW}) if with_pw else (lambda e: {"email": e})),
                     "reset_request": measure("/auth/password/reset-request", lambda e: {"email": e}),
                     "sign_in": measure("/auth/login", lambda e: {"email": e, "password": "Wrong-Passw0rd-1"})}
# AUD-06-005
def config(env, code="from preventvital.config import load_config; print('STARTS as', load_config()['ENV_NAME'])"):
    e = {k: v for k, v in os.environ.items() if k not in ENV} | env
    e["PYTHONPATH"] = os.path.abspath(os.environ["PYTHONPATH"])     # and not the folder this was started from
    p = subprocess.run([sys.executable, "-c", code], env=e, cwd=TMP, capture_output=True, text=True); return (p.stdout.strip() or "REFUSED: " + p.stderr.strip().splitlines()[-1])[:900]
out["AUD-06-005"] = {"no_environment_setting": config({}),
                     "weak_production_settings": config({**ENV, "MEDIBOT_SECRET_KEY": "x", "PREVENTVITAL_MAIL_TRANSPORT": "none", "PREVENTVITAL_PUBLIC_BASE_URL": "http://127.0.0.1:5000"})}
# AUD-06-009
r = Browser(app).c.get("/api/conversations"); out["AUD-06-009"] = {"cookies": [re.sub(r"=[^;]+", "=…", c, count=1) for c in r.headers.getlist("Set-Cookie")]}
# found during this package: does the mail client check who the mail server is?
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
key = ec.generate_private_key(ec.SECP256R1()); name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "somebody-else")]); now = datetime.datetime.now(datetime.timezone.utc)
cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=1)).sign(key, hashes.SHA256())
(TMP / "c.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(TMP / "c.pem")
with local_mailbox.Mailbox(tls=ctx) as impostor:
    os.environ["PREVENTVITAL_SMTP_PORT"] = str(impostor.port); os.environ["PREVENTVITAL_SMTP_SECURITY"] = "starttls"
    from preventvital.accounts.mailer import SMTPMailer
    try: SMTPMailer().send("known@example.test", "s", "b"); sent = "sent"
    except ssl.SSLError as exc: sent = "refused: " + type(exc).__name__
    out["mail_to_a_server_with_an_untrusted_certificate"] = {"client": sent, "messages_received": len(impostor.messages)}
print(json.dumps(out, indent=1, ensure_ascii=False)); os._exit(0)
