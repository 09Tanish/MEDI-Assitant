// Audit package 3 through the browser: lines that were not read block confirmation, a missing result is typed in by hand,
// and an age is asked for again when it is out of date. SYNTHETIC account and report, disposable server and database.
// Usage: BASE=http://127.0.0.1:5093 MAILBOX_DIR=folder-of-tools/local_mailbox.py \
//   REPORT=synthetic_with_unread_lines.pdf OUT=dir node lab_review_journey.js
const { chromium } = require("playwright");
const signIn = require("./login");
const base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT || ".";
let axeSource = "";                                    // the accessibility checks run only when axe-core is installed
try { axeSource = require("fs").readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"); } catch { /* optional */ }
const checks = [];
const check = (name, ok, detail) => { checks.push({ name, ok: !!ok, ...(detail === undefined ? {} : { detail }) }); };
async function settle(p) { await p.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {}); await p.waitForTimeout(300); }
async function go(p, path) { await p.goto(base + path, { waitUntil: "load" }); await settle(p); }
async function accessible(p, where) {
  if (!axeSource) return;
  await p.evaluate(axeSource);
  const v = await p.evaluate(async () => (await axe.run(document, { runOnly: { type: "tag",
    values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } })).violations.map((x) => [x.id, x.nodes[0].target.join(" ")]));
  check(`${where}: no accessibility violation found by axe`, v.length === 0, v);
}
async function apiGet(p, path) { return (await p.request.get(base + "/api/v1" + path)).json(); }
async function apiSend(p, method, path, data) {
  const t = (await apiGet(p, "/auth/csrf")).csrf_token;
  const r = await p.request.fetch(base + "/api/v1" + path, { method, data, headers: { "X-CSRF-Token": t } });
  return { status: r.status(), body: await r.json().catch(() => null) };
}

(async () => {
  const b = await chromium.launch();
  const errors = [];
  const ctx = await b.newContext({ viewport: { width: 1366, height: 900 }, bypassCSP: !!axeSource });
  const p = await ctx.newPage();
  p.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
  const email = `lab.${Date.now()}@example.test`;
  await go(p, "/overview");
  await p.getByRole("link", { name: "Create an account" }).click();
  await p.waitForSelector("#email"); await settle(p);
  await p.fill("#email", email);
  await p.getByRole("button", { name: "Send me a link" }).click();
  await p.getByRole("heading", { name: "Check your email" }).waitFor();
  const link = new URL(signIn.link(await signIn.mail(process.env.MAILBOX_DIR, email, /Finish/)));
  await go(p, link.pathname + link.hash);
  await p.fill("#new-password", "Synthetic-Review-Passphrase");
  await p.getByRole("button", { name: "Create account" }).click();
  await p.waitForSelector("input[type=password]", { state: "detached", timeout: 15000 }); await settle(p);
  const { status } = await apiGet(p, "/me/consents");
  for (const purpose of ["health_data_storage", "health_tracking", "lab_report_processing"])
    await apiSend(p, "POST", "/me/consents", { purpose, notice_version: status[purpose].current_notice_version, granted: true });

  // ------------------------------------------------------------ review page
  await go(p, "/labs");
  await p.setInputFiles("#lab-file", process.env.REPORT);
  await p.getByRole("button", { name: "Upload and read" }).click();
  await p.getByRole("heading", { name: "Is a result missing?" }).waitFor({ timeout: 60000 });
  await settle(p);
  const id = (await apiGet(p, "/labs/reports")).reports[0].id;
  const before = (await apiGet(p, `/labs/reports/${id}`)).report;
  const lines = p.getByRole("list", { name: "Lines that were not read" }).locator("> li");
  check("every line the server lists is on the page", (await lines.count()) === before.unread_lines.lines.length && before.unread_lines.open > 0,
    before.unread_lines.lines.map((l) => l.text));
  await p.fill("#r-date", "2026-12-02");
  await p.getByRole("button", { name: "Save details" }).click(); await settle(p);
  for (let i = 0; i < 60; i++) {
    const v = p.getByRole("button", { name: /^matches report/i });
    if (!(await v.count())) break;
    await v.first().click(); await settle(p);
  }
  await p.getByRole("button", { name: /Confirm and save/ }).click(); await settle(p);
  check("confirming is refused while a line is open", (await apiGet(p, `/labs/reports/${id}`)).report.status === "review_required");
  check("the page says why", (await p.textContent("body")).includes("check the lines that were not read"));
  await lines.first().getByRole("button", { name: /^Show on page/ }).click();
  await p.locator('img[alt*="with this line outlined"]').waitFor();
  await p.waitForFunction(() => document.querySelector('img[alt*="with this line outlined"]')?.naturalWidth > 0);
  check("the line is outlined on the page of the report", await lines.first().getByTestId("hl-field").count() === 1);
  await accessible(p, "review with open lines");
  await p.screenshot({ path: `${out}/unread-lines.png`, fullPage: true });
  await lines.first().getByRole("button", { name: /^Show on page/ }).click();
  await lines.first().getByRole("button", { name: /^Add this result/ }).click();
  const dlg = p.getByRole("dialog");
  check("nothing is proposed", (await dlg.locator("input").evaluateAll((e) => e.map((x) => x.value).join(""))) === "");
  await accessible(p, "form for a missing result");
  await dlg.getByLabel("Test name on the report").fill("Potassium");
  await dlg.getByLabel("Value").fill("5.3");
  await dlg.getByLabel("Unit").fill("mmol/L");
  await dlg.getByLabel("Printed range").fill("3.5 - 5.1");
  await dlg.getByRole("button", { name: "Add result" }).click();
  await dlg.waitFor({ state: "hidden" }); await settle(p);
  check("the typed result is in the list and marked", await p.getByRole("list", { name: "Results read from the report" })
    .locator("li", { hasText: "Potassium" }).getByText("Typed by you").count() === 1);

  // ------------------------------------------------------------ the classic page shows the same open lines
  const classic = await ctx.newPage();
  classic.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
  await go(classic, "/classic/labs");
  await classic.locator("#reportList button").first().click(); await settle(classic);
  const openNow = (await apiGet(p, `/labs/reports/${id}`)).report.unread_lines.open;
  check("classic page: the open lines are listed", openNow > 0 && await classic.locator("#unreadBox").isVisible()
    && (await classic.locator("#unreadList").getByRole("button", { name: /Not a result/ }).count()) === openNow, openNow);
  await classic.locator("#unreadList").getByRole("button", { name: /Not a result/ }).first().click(); await settle(classic);
  check("classic page: a line can be settled there", (await apiGet(p, `/labs/reports/${id}`)).report.unread_lines.open === openNow - 1);
  await classic.close(); await p.reload({ waitUntil: "load" }); await settle(p);
  await p.locator("button", { hasText: "Needs your review" }).first().click().catch(() => {}); await settle(p);

  for (let i = 0; i < 40; i++) {
    const no = lines.getByRole("button", { name: /^Not a result/ });
    if (!(await no.count())) break;
    await no.first().click(); await settle(p);
  }
  check("no line is open any more", (await apiGet(p, `/labs/reports/${id}`)).report.unread_lines.open === 0);
  await p.getByRole("button", { name: /Confirm and save/ }).click(); await settle(p);
  const last = await apiGet(p, `/labs/reports/${id}/observations`);
  check("nothing else blocks the report", last.observations.every((o) => !o.blocking_warnings.length),
    last.observations.map((o) => [o.raw.printed_name, o.blocking_warnings]));
  await p.getByRole("heading", { name: "Understand Your Report in 2 Minutes" }).waitFor({ timeout: 30000 });
  check("the report can be confirmed afterwards", (await apiGet(p, `/labs/reports/${id}`)).report.status === "confirmed");

  // ------------------------------------------------------------ age with a date
  await go(p, "/health-profile");
  await p.getByRole("heading", { name: "About you" }).waitFor();
  await p.getByLabel("Age in years").fill("47");
  await p.getByLabel("Sex").selectOption("female");
  await p.locator("form", { has: p.locator("#ay-age") }).getByRole("button", { name: "Save" }).click();
  await p.getByText(/Age given on/).waitFor(); await settle(p);
  const prof = (await apiGet(p, "/me/profile")).profile;
  check("the server records the day the age was given", prof.health.age === 47 && /^\d{4}-\d\d-\d\d$/.test(prof.health.age_recorded_on || "")
    && prof.age_status === "current", prof.health.age_recorded_on);
  await accessible(p, "profile with a dated age");
  await p.screenshot({ path: `${out}/about-you.png` });

  // ------------------------------------------------------------ narrow screen: nothing runs off the side
  await p.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/labs", "/health-profile"]) {
    await go(p, path);
    check(`${path}: no sideways scrolling at 390 px`, await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
  }
  check("no script error on any page", errors.length === 0, errors);
  await b.close();
  const bad = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - bad.length, total: checks.length, failed: bad, checks }, null, 1));
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.log(JSON.stringify({ checks }, null, 1)); console.error(String(e)); process.exit(2); });
