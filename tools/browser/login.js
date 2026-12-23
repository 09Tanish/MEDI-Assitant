// Sign-in for the browser checks (audit package 2). SYNTHETIC accounts on a test server only.
// Staff accounts need a code from an authenticator app: TOTP_SECRET is the key shown when the app was set up.
const crypto = require("crypto"), fs = require("fs"), path = require("path");

/** RFC 6238 code, the same calculation as an authenticator app. */
function totp(secret, steps = 0) {
  let bits = "";
  for (const c of secret.replace(/[\s=]/g, "")) bits += "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0");
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const msg = Buffer.alloc(8); msg.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + steps));
  const mac = crypto.createHmac("sha1", key).update(msg).digest(), at = mac[19] & 15;
  return String((mac.readUInt32BE(at) & 0x7fffffff) % 1e6).padStart(6, "0");
}
async function post(p, base, url, data) {
  const { csrf_token } = await (await p.request.get(base + "/api/v1/auth/csrf")).json();
  const r = await p.request.post(base + "/api/v1" + url, { data, headers: { "X-CSRF-Token": csrf_token } });
  return { status: r.status(), body: await r.json().catch(() => null) };
}
/** Signs in and, for staff, gives the second step. A code works once, so a second sign-in in the same 30 seconds waits. */
async function login(p, base, email, password, secret = process.env.TOTP_SECRET) {
  const r = await post(p, base, "/auth/login", { email, password });
  if (r.status !== 200 || r.body.second_factor !== "verify") return r;
  for (let i = 0; ; i++) {
    const v = await post(p, base, "/auth/second-factor/verify", { code: totp(secret) });
    if (v.status !== 400 || i === 3) return v;
    await new Promise((ok) => setTimeout(ok, 30000 - (Date.now() % 30000) + 200));
  }
}
/** First sign-in of a staff account with the setup code from the command line. Returns the key of the new app. */
async function setUp(p, base, email, password, setupCode) {
  await post(p, base, "/auth/login", { email, password });
  const { secret } = (await post(p, base, "/auth/second-factor/setup", { setup_code: setupCode })).body;
  const r = await post(p, base, "/auth/second-factor/setup/confirm", { setup_code: setupCode, code: totp(secret) });
  if (r.status !== 200) throw new Error("second step was not set up: " + r.status);
  return secret;
}
/** The newest message to this address, from the folder of tools/local_mailbox.py. */
async function mail(dir, email, subject, timeout = 20000) {
  for (const end = Date.now() + timeout; Date.now() < end; await new Promise((ok) => setTimeout(ok, 100)))
    for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".json")).sort().reverse()) {
      const m = JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
      if (m.to.includes(email) && subject.test(m.subject)) return m;
    }
  throw new Error("no message: " + subject);
}
const link = (m) => m.body.match(/https?:\/\/\S+#token=\S+/)[0];
module.exports = { totp, post, login, setUp, mail, link };
