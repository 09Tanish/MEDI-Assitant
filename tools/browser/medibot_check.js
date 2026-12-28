// MediBot on its own: the chat page on desktop and phone, without an account. Checks the emergency help, that the page
// neither names nor links PreventVital, the page for unknown addresses, page width, script errors and WCAG 2.2 AA (axe).
// BASE=http://127.0.0.1:5000 [ALONE=1] [OUT=dir for pictures] node medibot_check.js
// ALONE=1: the server is MediBot alone (python run_medibot.py, port 5001), so every unknown page is MediBot's.
const { chromium, devices } = require("playwright"), fs = require("fs");
const axe = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"), base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT, alone = process.env.ALONE === "1";
const VIEWS = { desktop: { viewport: { width: 1366, height: 768 }, deviceScaleFactor: 2 }, phone: devices["Pixel 7"], narrow: { viewport: { width: 320, height: 640 } } };
const checks = [], check = (name, ok, why) => checks.push({ name, ok: !!ok, ...(ok || why === undefined ? {} : { why }) });
const inView = (e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight && r.width > 0; };
const fits = (p) => p.evaluate(() => document.documentElement.scrollWidth - innerWidth <= 1);

async function axeRun(p) {
  await p.evaluate(axe);
  return p.evaluate(async () => (await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations.map((v) => `${v.id} ${v.nodes.length}: ${v.nodes[0].target}`));
}

async function visit(b, view) {
  const c = await b.newContext(VIEWS[view]), p = await c.newPage(), errors = [];
  p.on("pageerror", (e) => errors.push(e.message)); p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await p.goto(base + "/"); await p.locator("#messageInput").waitFor();
  check(`${view}: the page is MediBot`, /MediBot/.test(await p.title()));
  const foreign = await p.evaluate(() => [...document.querySelectorAll("a[href^='/']")].map((a) => a.getAttribute("href")).filter((h) => h !== "/" && !h.startsWith("/api/") && !h.startsWith("/static/")));
  check(`${view}: no link to another application`, !foreign.length, foreign);
  check(`${view}: another application is not named`, !/preventvital|\bvita\b/i.test(await p.evaluate(() => document.documentElement.textContent)));
  const help = p.locator("#helpNow"), lasting = () => help.evaluate((e) => e.classList.contains("lasting"));
  const bothSeen = async () => await help.locator('a[href="tel:112"]').evaluate(inView) && await help.locator('a[href="tel:14416"]').evaluate(inView);
  check(`${view}: help now, 112 and 14416, before anything is typed`, await bothSeen() && !(await lasting()));
  await p.route("**/api/chat", (r) => r.fulfill({ status: 500, contentType: "application/json", body: '{"error":{"message":"SYNTHETIC failure"}}' }));
  await p.fill("#messageInput", "hello"); await p.keyboard.press("Enter"); await p.locator(".msg.bot").last().waitFor();
  check(`${view}: help stays prominent after a message that got no answer`, await lasting() && await bothSeen()); await p.unroute("**/api/chat");
  if (await p.locator("#newChatBtn").isVisible()) await p.click("#newChatBtn"); else await p.evaluate(() => document.querySelector("#newChatBtn").click());
  check(`${view}: a new chat starts calm`, !(await lasting())); errors.length = 0;
  await p.fill("#messageInput", "I have crushing chest pain"); await p.keyboard.press("Enter"); await p.locator(".msg.emergency").last().waitFor(); await p.waitForTimeout(900);
  check(`${view}: Call 112 is on the screen`, await p.locator('.msg.emergency a[href="tel:112"]').last().evaluate(inView));
  await p.fill("#messageInput", "What is asthma?"); await p.keyboard.press("Enter"); await p.waitForFunction(() => document.querySelectorAll(".msg.bot").length >= 2 && !document.querySelector(".typing")); await p.waitForTimeout(400);
  await p.evaluate(() => document.querySelector("#emergencyBannerClose").click());
  check(`${view}: help stays prominent later in the conversation and cannot be closed`, await lasting() && await bothSeen() && !(await help.locator("button").count()));
  await p.reload(); await p.locator(".history-item .open").first().waitFor({ state: "attached" }); await p.evaluate(() => document.querySelector(".history-item .open").click()); await p.locator(".msg.emergency").last().waitFor();
  check(`${view}: and when the conversation is opened again`, await lasting() && await bothSeen());
  check(`${view}: the page fits the width`, await fits(p)); const bad = await axeRun(p); check(`${view}: accessible (axe)`, !bad.length, bad);
  await p.evaluate(() => { document.documentElement.dataset.bsTheme = "dark"; }); await p.waitForTimeout(500);
  const dark = await axeRun(p); check(`${view}: accessible in dark mode (axe)`, !dark.length, dark); await p.evaluate(() => { document.documentElement.dataset.bsTheme = "light"; }); await p.waitForTimeout(400);
  check(`${view}: no script error`, !errors.length, errors); if (out) await p.screenshot({ path: `${out}/medibot-${view}.png` });
  for (const [path, name] of [["/no-such-page", alone ? "MediBot" : null], ["/labs/no-such-page", alone ? "MediBot" : "PreventVital"]]) {
    const r = await p.goto(base + path), text = await p.evaluate(() => document.title + document.body.innerText);
    check(`${view} ${path}: not found, and says whose page it is only when that is known`, r.status() === 404 && /medibot/i.test(text) === (name === "MediBot") && /PreventVital/.test(text) === (name === "PreventVital"), text);
    check(`${view} ${path}: 112 and 14416 are on the screen`, await p.locator('a[href="tel:112"]').evaluate(inView) && await p.locator('a[href="tel:14416"]').evaluate(inView));
    const v = await axeRun(p); check(`${view} ${path}: fits and is accessible (axe)`, !v.length && await fits(p), v); if (out) await p.screenshot({ path: `${out}/not-found-${view}${name === "PreventVital" ? "-preventvital" : ""}.png` });
  }
  await c.close();
}
(async () => {
  const b = await chromium.launch();
  await Promise.all(Object.keys(VIEWS).map((v) => visit(b, v).catch((e) => check(`${v}: ran to the end`, false, e.message.slice(0, 800)))));
  await b.close(); const failed = checks.filter((x) => !x.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, failed }, null, 1)); process.exitCode = failed.length ? 1 : 0;
})();
