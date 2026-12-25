// CHG-2026-046: a production server without any clinical approval, seen by a person in the browser. SYNTHETIC account only.
//   BASE=http://127.0.0.1:8000 FORWARDED_PROTO=https REPORT=synthetic.pdf MAILBOX_DIR=folder OUT=dir node locked_journey.js
// The closed function says so and stores nothing; emergency help, own pages and account settings stay open.
const { chromium } = require("playwright");
const { mail, link } = require("./login");
const base = process.env.BASE, out = process.env.OUT || ".", box = process.env.MAILBOX_DIR;
const email = `locked.${Date.now()}@example.test`, password = "Synthetic-Locked-Passphrase";
const checks = [], errors = [];
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(detail === undefined ? {} : { detail }) });

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1366, height: 900 },
    ...(process.env.FORWARDED_PROTO ? { extraHTTPHeaders: { "X-Forwarded-Proto": process.env.FORWARDED_PROTO } } : {}) });
  const p = await ctx.newPage();
  p.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
  const go = async (path) => { await p.goto(base + path, { waitUntil: "load" }); await p.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {}); await p.waitForTimeout(400); };
  const get = async (path) => { const r = await p.request.get(base + "/api/v1" + path); return { status: r.status(), body: await r.json().catch(() => null) }; };

  await go("/account/create");
  await p.fill("#email", email); await p.getByRole("button", { name: "Send me a link" }).click();
  await p.getByRole("heading", { name: "Check your email" }).waitFor();
  const u = new URL(link(await mail(box, email, /Finish/)));
  await go(u.pathname + u.hash);
  await p.fill("#new-password", password); await p.getByRole("button", { name: "Create account" }).click();
  await p.waitForURL("**/overview");

  await go("/settings");
  for (const k of ["health_data_storage", "lab_report_processing", "health_tracking"]) {
    const saved = p.waitForResponse((r) => r.url().endsWith("/me/consents") && r.request().method() === "POST");
    await p.locator(`#consent-${k}`).click();
    check(`consent ${k} saved`, (await saved).ok());
    await p.waitForFunction((x) => document.querySelector(`#consent-${x}`)?.getAttribute("aria-checked") === "true", k, { timeout: 10000 });
  }

  await go("/labs");
  await p.setInputFiles("#lab-file", process.env.REPORT);
  const answer = p.waitForResponse((r) => r.url().endsWith("/labs/reports") && r.request().method() === "POST");
  await p.getByRole("button", { name: "Upload and read" }).click();
  const r = await answer, body = await r.json();
  await p.waitForTimeout(800);
  check("reading of a report is refused by the server", r.status() === 403 && JSON.stringify(body).includes("capability_not_released"), body);
  check("the page tells the person", /not (been )?(released|available|approved)|switched off/i.test(await p.textContent("main")), (await p.textContent("main")).slice(0, 700));
  await p.screenshot({ path: `${out}/locked-labs.png`, fullPage: true });
  const list = await get("/labs/reports");
  check("nothing was stored, own list still opens", list.status === 200 && list.body.reports.length === 0, list.status);

  for (const path of ["/overview", "/labs", "/trends", "/body", "/heart", "/data-quality", "/care-plan", "/health-profile", "/vital-score", "/risks", "/programs", "/vita", "/settings"]) {
    await go(path);
    check(`page ${path}: opens with a heading, 112 reachable`, await p.locator("main h1").count() === 1 && (await p.textContent("body")).includes("112"));
    check(`page ${path}: no endless loading`, await p.locator("main [aria-busy=true]").count() === 0);
  }
  await go("/vita");
  await p.fill("#vita-input", "I have crushing chest pain and cannot breathe"); await p.locator("#vita-input").press("Enter");
  await p.waitForTimeout(2500);
  check("VITA: emergency help", (await p.textContent("section[aria-label='Chat with VITA']")).includes("112"));
  const chat = await p.request.post(base + "/api/chat", { data: { message: "I have crushing chest pain" } });
  check("MediBot: emergency help", chat.status() === 200 && (await chat.text()).includes("112"));
  check("illustrations are not served", (await p.request.get(base + "/static/illustrations/heart.webp")).status() === 404);
  check("no JavaScript errors", errors.length === 0, errors.slice(0, 5));
  await b.close();
  const passed = checks.filter((c) => c.ok).length;
  console.log(JSON.stringify({ base, passed, failed: checks.length - passed, checks }, null, 1));
  if (passed < checks.length) process.exitCode = 1;
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e).slice(0, 400), checks }, null, 1)); process.exit(1); });
