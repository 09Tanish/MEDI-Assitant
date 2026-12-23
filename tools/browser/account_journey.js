// Audit package 2: accounts driven through the browser, from the sent e-mail to the sign-in. SYNTHETIC accounts only.
// Usage (from a directory with playwright installed; server in production or development mode with tools/local_mailbox.py):
//   BASE=http://127.0.0.1:5093 MAILBOX_DIR=folder ADMIN=... ADMIN_PW=... SETUP_CODE=code-from-create-admin OUT=dir \\
//   node account_journey.js > account_journey.json
const { chromium } = require("playwright");
const { post, login, mail, link, totp } = require("./login");
const base = process.env.BASE, box = process.env.MAILBOX_DIR, out = process.env.OUT || ".";
const email = `account.${Date.now()}@example.test`, first = "Synthetic-First-Passphrase", second = "Synthetic-Second-Passphrase";
const checks = [], errors = [];
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(detail === undefined ? {} : { detail }) });

(async () => {
  const b = await chromium.launch();
  // The server is reached over plain HTTP here; in real use a proxy in front of it ends HTTPS and sets this header.
  const browser = async (mobile) => {
    const ctx = await b.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1366, height: 900 },
      ...(process.env.FORWARDED_PROTO ? { extraHTTPHeaders: { "X-Forwarded-Proto": process.env.FORWARDED_PROTO } } : {}) });
    const p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
    return p;
  };
  const go = async (p, path) => { await p.goto(base + path, { waitUntil: "networkidle" }); };
  const heading = (p, name) => p.getByRole("heading", { name }).waitFor({ timeout: 15000 });
  const me = async (p) => (await p.request.get(base + "/api/v1/auth/me")).json();
  const follow = async (p, m) => { const u = new URL(link(m)); await go(p, u.pathname + u.hash); return u; };
  const signIn = async (p, who, pw) => { await go(p, "/overview"); await p.fill("#email", who); await p.fill("#password", pw);
    await p.getByRole("button", { name: "Sign in" }).click(); };
  const shot = (p, name) => p.screenshot({ path: `${out}/account-${name}.png`, fullPage: true });

  // ------------------------------------------------------------ create an account
  const p = await browser();
  await go(p, "/overview"); await shot(p, "sign-in");
  await p.getByRole("link", { name: "Create an account" }).click();
  await p.waitForSelector("#email"); await p.fill("#email", email);
  await p.getByRole("button", { name: "Send me a link" }).click();
  await heading(p, "Check your email");
  await follow(p, await mail(box, email, /Finish/));
  await p.waitForSelector("#new-password");
  check("registration: the token left the address bar", !p.url().includes("token"), p.url().replace(base, ""));
  await p.fill("#new-password", first); await p.getByRole("button", { name: "Create account" }).click();
  await p.waitForURL("**/overview"); await p.waitForLoadState("networkidle");
  check("registration: signed in as a patient", JSON.stringify((await me(p)).user?.roles) === '["patient"]');

  // ------------------------------------------------------------ forget, receive mail, set, sign in; old sessions end
  const q = await browser(true);
  await go(q, "/overview"); await q.getByRole("link", { name: "Forgot password?" }).click();
  await q.waitForSelector("#email"); await q.fill("#email", email);
  await q.getByRole("button", { name: "Send me a link" }).click();
  await heading(q, "Check your email"); await shot(q, "forgot-sent-mobile");
  const m = await mail(box, email, /Reset/), url = await follow(q, m);
  await q.waitForSelector("#new-password"); await shot(q, "reset-mobile");
  check("recovery: the token left the address bar", !q.url().includes("token"));
  await q.fill("#new-password", second); await q.getByRole("button", { name: "Change password" }).click();
  await heading(q, "Password changed");
  check("recovery: a reset does not sign anybody in", !(await me(q)).signed_in);
  check("recovery: the session from before the reset ended", !(await me(p)).signed_in);
  await signIn(q, email, second); await q.waitForSelector("#email", { state: "detached" });
  check("recovery: sign-in with the new password", (await me(q)).signed_in);
  const old = await browser();
  check("recovery: the old password is refused", (await login(old, base, email, first)).status === 401);
  await go(old, url.pathname + url.hash); await old.waitForSelector("#new-password");
  await old.fill("#new-password", first); await old.getByRole("button", { name: "Change password" }).click();
  check("recovery: the link works once", /invalid or has expired/.test(await old.getByRole("alert").textContent()));
  check("recovery: the owner is told", /was changed/.test((await mail(box, email, /was changed/)).body));

  // ------------------------------------------------------------ the same words for an unknown address
  const answer = async (who) => { const u = await browser(); await go(u, "/account/forgot-password"); await u.fill("#email", who);
    await u.getByRole("button", { name: "Send me a link" }).click(); await heading(u, "Check your email");
    return (await u.textContent("main")).replace(who, "ADDRESS"); };
  check("enumeration: same page for a known and an unknown address", (await answer(email)) === (await answer("nobody@example.test")));

  // ------------------------------------------------------------ settings
  await go(q, "/settings"); await q.getByRole("button", { name: "Sign out other devices" }).waitFor();
  const third = await browser(); await login(third, base, email, second);
  await q.getByRole("button", { name: "Sign out other devices" }).click();
  await q.getByText("Signed out on 1 other device.").waitFor();
  check("settings: other devices are signed out", !(await me(third)).signed_in && (await me(q)).signed_in);

  // ------------------------------------------------------------ staff: second step
  const a = await browser();
  await signIn(a, process.env.ADMIN, process.env.ADMIN_PW);
  await heading(a, "Set up your authenticator app"); await shot(a, "setup-code");
  check("staff: the password alone does not sign in", !(await me(a)).signed_in);
  check("staff: direct call to an admin route is refused", (await a.request.get(base + "/api/v1/admin/users")).status() === 401);
  await go(a, "/classic/review");
  check("staff: an older page shows its sign-in form", await a.locator("#authForm").isVisible());
  await go(a, "/workspace"); await a.fill("#setup-code", process.env.SETUP_CODE); await a.getByRole("button", { name: "Continue" }).click();
  await a.getByRole("img", { name: /QR code/ }).waitFor();
  check("staff: the QR code is drawn", await a.getByRole("img", { name: /QR code/ }).evaluate((i) => i.complete && i.naturalWidth > 100));
  const secret = (await a.locator("form code").textContent()).replace(/ /g, "");
  const used = totp(secret); await a.fill("#first-code", used); await a.getByRole("button", { name: "Finish" }).click();
  await heading(a, "Keep these recovery codes");
  const codes = await a.getByRole("list", { name: "Recovery codes" }).locator("li").allTextContents();
  check("staff: ten recovery codes are shown", codes.length === 10);
  await a.getByRole("button", { name: "I have saved these codes" }).click(); await a.waitForSelector("text=I have saved these codes", { state: "detached" });
  check("staff: signed in after the second step", (await me(a)).user?.roles.includes("admin"));

  const c = await browser(true);
  await signIn(c, process.env.ADMIN, process.env.ADMIN_PW);
  await heading(c, "Second sign-in step"); await shot(c, "second-step-mobile");
  await c.fill("#app-code", used); await c.getByRole("button", { name: "Continue" }).click();
  check("staff: a code that was used already is refused", /already used/.test(await c.getByRole("alert").textContent()));
  await c.getByRole("button", { name: "Use a recovery code" }).click(); await c.fill("#recovery-code", codes[0]);
  await c.getByRole("button", { name: "Continue" }).click(); await c.waitForSelector("#recovery-code", { state: "detached" });
  check("staff: a recovery code signs in", (await me(c)).signed_in);
  await go(c, "/settings"); await c.getByText("9 of 10 recovery codes are left").waitFor(); await shot(c, "settings-staff-mobile");
  check("staff: the owner is told about the recovery code", !!(await mail(box, process.env.ADMIN, /recovery code was used/)));

  check("no page error", errors.length === 0, errors);
  await b.close();
  console.log(JSON.stringify({ checks, passed: checks.filter((x) => x.ok).length, total: checks.length }, null, 1));
  if (checks.some((x) => !x.ok)) process.exit(1);
})().catch((e) => { console.log(JSON.stringify({ checks, failed: String(e).slice(0, 600) }, null, 1)); process.exit(1); });
