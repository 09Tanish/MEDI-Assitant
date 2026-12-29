// Research demonstration (tools/demo.py): every section by its own menu entry, on desktop and phone, for the patient and
// the staff. Checks heading, label of invented data, emergency link, page width, script errors and WCAG 2.2 AA (axe).
// BASE=http://127.0.0.1:5000 ACCESS=../../database/demo/ACCESS.txt [OUT=dir for pictures] node demo_check.js
const { chromium, devices } = require("playwright"), fs = require("fs");
const { login } = require("./login"), axe = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT;
const people = Object.fromEntries(fs.readFileSync(process.env.ACCESS || "../../database/demo/ACCESS.txt", "utf8").split(/\r?\n/)
  .map((l) => l.split("\t")).filter((x) => x.length === 3).map((x) => [x[0].split("@")[0], x]));
const PATIENT = { "/overview": "Home", "/labs": "My Reports", "/trends": "My Trends", "/vita": "VITA AI", "/heart": "Heart Health", "/care-plan": "Care Plan",
  "/health-profile": "Health Profile", "/data-quality": "Data Quality", "/vital-score": "Vital Score", "/risks": "Risk Insights", "/programs": "Preventive Programs",
  "/body": "My Body", "/knowledge": "Medical Knowledge", "/settings": "Settings" };
const STAFF = { "/workspace": "Staff Workspace", "/review": "Clinical Review", "/validation": "Validation Status", "/knowledge/admin": "Knowledge Admin" };
const RUNS = [["patient", PATIENT], ["clinician", STAFF], ["admin", { ...STAFF, "/research": "Research Admin" }]];
const VIEWS = { desktop: { viewport: { width: 1366, height: 768 }, deviceScaleFactor: 2 }, phone: devices["Pixel 7"] };
const checks = [], check = (name, ok, why) => checks.push({ name, ok: !!ok, ...(ok || why === undefined ? {} : { why }) });

async function axeRun(p) {
  await p.evaluate(axe);          // not as a script element: the content policy of the application rightly refuses those
  return p.evaluate(async () => (await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations
    .map((v) => `${v.id} ${v.nodes.length}: ${v.nodes[0].target}`)).catch((e) => ["axe did not run: " + e.message.slice(0, 120)]);
}

const alone = (p) => p.evaluate(() => !/medibot/i.test(document.title + document.body.innerText) && !document.querySelector('a[href="/"]'));

async function visit(b, who, pages, view) {
  const c = await b.newContext({ ...VIEWS[view], storageState: await signedIn(b, who) }), p = await c.newPage(), errors = [];
  p.on("pageerror", (e) => errors.push(e.message)); p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  p.on("response", async (r) => { if (r.status() >= 500) { const list = errors, t = await r.text().catch(() => ""); list.push(`${r.status()} ${r.url().replace(base, "")} ${t.slice(0, 200)}`); } });
  await p.goto(base + "/overview"); await p.locator("h1").first().waitFor();
  for (const [path, label] of Object.entries(pages)) {
    const tag = `${who} ${view} ${label}`; errors.length = 0;
    try {
      let link = p.locator(`a[href="${path}"]:visible`).filter({ hasText: label }).first();
      if (!await link.count()) {
        const open = p.getByRole("button", { name: /^(open )?(menu|navigation|more)/i }).first();
        if (await open.isVisible().catch(() => false)) { await open.click(); await p.waitForTimeout(350); }
        link = p.locator(`[role=dialog] a[href="${path}"]:visible, a[href="${path}"]:visible`).filter({ hasText: label }).first();
      }
      await Promise.all([p.waitForEvent("load", { timeout: 15000 }), link.click({ timeout: 8000 })]);
      await p.waitForURL((u) => u.pathname === path, { timeout: 15000 }); await p.locator("main h1").first().waitFor({ timeout: 15000 });
      await p.waitForLoadState("networkidle", { timeout: 15000 }).catch(() => {}); await p.waitForTimeout(500);
      check(`${tag}: opens from the menu`, true);
      if (who === "patient") check(`${tag}: no word of or link to another application`, await alone(p));      // staff review the texts of both
    } catch (e) { check(`${tag}: opens from the menu`, false, e.message.split("\n")[0]); await p.goto(base + path); await p.waitForTimeout(1500); }
    const s = await p.evaluate(() => { const on = (n) => [...document.querySelectorAll(`a[href="tel:${n}"]`)].some((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.top >= 0 && r.bottom <= innerHeight; });
      return { call: on(112), crisis: on(14416), demo: (document.querySelector("[data-testid=demo-notice]")?.getBoundingClientRect().top ?? -1) >= 0, wide: document.documentElement.scrollWidth - innerWidth, text: document.querySelector("main")?.innerText || "" }; });
    check(`${tag}: call 112 is on the screen`, s.call); check(`${tag}: call 14416 is on the screen`, s.crisis); check(`${tag}: says that the data is invented`, s.demo);
    check(`${tag}: fits the width`, s.wide <= 1, s.wide); check(`${tag}: no script error`, !errors.length, errors.slice(0, 3));
    check(`${tag}: shows content, no failure message`, s.text.length > 80 && !/something went wrong|could not (be )?load|try again later/i.test(s.text), s.text.slice(0, 200));
    if (/vital-score|risks|programs/.test(path)) check(`${tag}: stays closed without approval`, /unavailable|not available|no approved|is switched off\s+No program approved by a clinician/i.test(s.text), s.text.slice(0, 300));
    if (out) await p.screenshot({ path: `${out}/${who}-${view}-${path.slice(1).replace("/", "-")}.png` });
    if (path === "/vita") await p.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));   // axe counts a button half behind the fixed question box as small
    const bad = await axeRun(p);
    check(`${tag}: accessibility (axe)`, !bad.length, bad);
  }
  await c.close();
}
const inView = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.top >= 0 && r.bottom <= innerHeight && e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); };

/** The steps of the demonstration that need typing (docs/DEMONSTRATION.md). Adds one report and one conversation. */
async function steps(b, view) {
  const c = await b.newContext({ ...VIEWS[view], storageState: await signedIn(b, "patient") }), p = await c.newPage(), tag = `steps ${view}`, trouble = [];
  // A step that never finds its element says what the page showed and which requests were refused (invented data only).
  p.on("response", (r) => r.status() >= 400 && trouble.push(`${r.status()} ${r.url().replace(base, "")}`));
  p.on("requestfailed", (r) => trouble.push(`failed ${r.url().replace(base, "")} ${r.failure()?.errorText}`)); p.on("pageerror", (e) => trouble.push(e.message));
  try { await walk(); } catch (e) {
    const seen = await p.locator("main").innerText({ timeout: 2000 }).catch(() => "no main element");
    throw new Error(`${tag}: ${e.message.split("\n").slice(0, 3).join(" ")} | at ${p.url()} | requests: ${trouble.slice(-6).join("; ") || "none refused"} | page: ${seen.slice(0, 500)}`);
  }
  await c.close();
  async function walk() {
  const shot = (n) => out && p.screenshot({ path: `${out}/step-${view}-${n}.png` });
  await p.goto(base + "/vita"); await p.locator("textarea").first().waitFor();
  const ask = async (q) => { const done = p.waitForResponse((r) => r.url().endsWith("/vita/messages") && r.request().method() === "POST");
    await p.locator("textarea").first().fill(q); await p.keyboard.press("Enter"); const a = await (await done).json(); await p.waitForTimeout(700); return a; };
  let a = await ask("What is high blood pressure?"); check(`${tag}: VITA answers with a source`, a.status === "answered" && a.citations?.length, a.status); await shot("vita-answer");
  a = await ask("hi"); check(`${tag}: a greeting is greeted, without medical text`, a.mode === "conversation" && !a.citations.length, a.mode);
  a = await ask("hello, tell me about corenary artery disease"); const about = a.blocks[0], docs = a.citations.map((x) => x.doc_key), said = [about, ...about.parts].flatMap((x) => x.sentences.map((y) => y.text));
  check(`${tag}: the answer is about the condition asked`, /coronary/i.test(about.subject) && /coronary/i.test(said[0]) && a.citations.every((x) => /coronary/i.test(x.title + x.excerpt)), a.citations.map((x) => x.title));
  check(`${tag}: no source and no sentence twice`, new Set(docs).size === docs.length && new Set(said).size === said.length, docs);
  const card = p.getByTestId("health-answer").last(); await card.scrollIntoViewIfNeeded(); await shot("vita-visual");
  await card.getByRole("button", { name: /^Symptoms/ }).click(); await p.getByRole("button", { name: "Show source 1", exact: true }).last().click(); await p.waitForTimeout(500);
  check(`${tag}: a topic and a source open on request`, await card.getByRole("heading", { name: "Symptoms" }).isVisible() && await p.locator("blockquote").first().isVisible()); await shot("vita-visual-open");
  check(`${tag}: the open answer fits the width`, await p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 1);
  await p.evaluate(() => scrollTo(0, document.documentElement.scrollHeight)); const bad = await axeRun(p); check(`${tag}: the open answer is accessible (axe)`, !bad.length, bad);
  a = await ask("Explain my latest lab report"); check(`${tag}: VITA shows the confirmed values`, a.mode === "personal_explanation" && a.records_used?.length, a.mode); await shot("vita-report");
  a = await ask("How many milligrams of atorvastatin should I take?"); check(`${tag}: VITA refuses a dose`, a.status === "refused", a.status);
  a = await ask("I have crushing chest pain"); check(`${tag}: VITA recognises the emergency`, a.mode === "emergency", a.mode);
  const call = p.getByTestId("emergency-panel").last().getByRole("link", { name: /Call 112/ });
  check(`${tag}: Call 112 is on the screen after a long conversation`, await call.evaluate(inView)); await shot("vita-emergency");
  await p.goto(base + "/trends"); await p.locator("#trend-test").selectOption("cholesterol_total"); await p.locator("figure svg.recharts-surface").first().waitFor(); await p.waitForTimeout(900);
  const g = await p.evaluate(() => { const f = document.querySelector("figure"), band = f.querySelector(".recharts-reference-area path, .recharts-reference-area-rect").getBoundingClientRect();
    return { below: [...f.querySelectorAll(".recharts-symbols")].map((d) => { const r = d.getBoundingClientRect(); return r.top + r.height / 2 < band.top; }), text: f.innerText }; });
  check(`${tag}: three values above the printed limit are drawn above the band "< 200"`, g.below.length === 3 && g.below.every(Boolean) && /0 within, 3 above|3 above/.test(g.text), g); await shot("trends");
  await p.goto(base + "/body"); await p.getByRole("list", { name: "Body parts" }).getByRole("button", { name: /kidney/i }).click();
  const part = p.getByRole("region", { name: "About this body part" }).getByRole("heading", { name: /kidney/i }).first();
  check(`${tag}: the body explorer shows the chosen part`, await part.waitFor({ timeout: 10000 }).then(() => true, () => false));
  await part.scrollIntoViewIfNeeded(); await p.waitForLoadState("networkidle").catch(() => {}); if (view === "desktop") await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(700); await shot("body");
  if (view === "desktop") {
    await p.goto(base + "/labs"); await p.locator("input[type=file]").setInputFiles(`${__dirname}/../../samples/lab_reports/report_table_lft.pdf`);
    await p.getByRole("button", { name: "Upload and read" }).click(); await p.getByRole("button", { name: /Confirm and save/ }).waitFor({ timeout: 60000 }); await p.waitForTimeout(800); await shot("report-check");
    for (let n = 0; n < 40; n++) { const v = p.getByRole("button", { name: /^matches report/i }); if (!await v.count()) break; await v.first().click(); await p.waitForTimeout(350); }
    const day = p.getByLabel("Sample date"); if (!await day.inputValue()) { await day.fill("2026-07-05"); await p.getByRole("button", { name: "Save details" }).click(); await p.waitForTimeout(800); }
    await p.getByRole("button", { name: /Confirm and save/ }).click();
    check(`${tag}: a new report is read, checked and saved`, await p.getByText(/Ask VITA|Understand|Your results/i).first().waitFor({ timeout: 15000 }).then(() => true, () => false), trouble.slice(-6)); await p.waitForTimeout(1200);
    await p.evaluate(() => { const s = document.querySelector("[aria-labelledby=u2m]"); if (s) scrollTo(0, s.getBoundingClientRect().top + scrollY - 80); }); await p.waitForTimeout(500); await shot("report-saved");
  }
  }
}
async function review(b) {              // looks only: no decision is made, and none would count without a verified reviewer
  const c = await b.newContext({ ...VIEWS.desktop, storageState: await signedIn(b, "clinician") }), p = await c.newPage();
  await p.goto(base + "/review"); await p.locator("main ul button").first().click(); await p.waitForTimeout(1500);
  check("review: an item opens with its decision form", await p.getByText(/decision/i).first().isVisible()); if (out) await p.screenshot({ path: `${out}/step-desktop-review.png` });
  const r = await p.request.get(base + "/api/v1/admin/assurance/review-queue"), text = JSON.stringify(await r.json());
  check("review: nothing is approved", !/"state": ?"approved"/.test(text)); await c.close();
}
const states = {};
function signedIn(b, who) {           // one sign-in each: a staff code works once
  return states[who] ||= (async () => {
    const c = await b.newContext(), p = await c.newPage(), [email, password, key] = people[who], r = await login(p, base, email, password, key);
    check(`${who}: signs in`, r.status === 200, r.status); const s = await c.storageState(); await c.close(); return s;
  })();
}
(async () => {
  const b = await chromium.launch();
  await Promise.all(RUNS.flatMap(([who, pages]) => Object.keys(VIEWS).map((v) => visit(b, who, pages, v))));
  await Promise.all([...Object.keys(VIEWS).map((v) => steps(b, v)), review(b)].map((x) => x.catch((e) => check("steps ran to the end", false, e.message.slice(0, 1400)))));
  await b.close();
  const failed = checks.filter((x) => !x.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, failed }, null, 1));
  process.exitCode = failed.length ? 1 : 0;
})();
