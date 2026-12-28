// UX-06: the six answer states of VITA, questions that arrive by link, and Medical Knowledge at 1366, 390 and 320 px, light and dark.
// SYNTHETIC account of a disposable local server only (tools/demo.py). Needs playwright and axe-core@4.
// Usage: BASE=http://127.0.0.1:5000 EMAIL=... PASSWORD=... [OUT=dir] node ux06_check.js
const { chromium } = require("playwright");
const { login } = require("./login");
const fs = require("fs");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE, out = process.env.OUT;
const WIDTHS = [1366, 390, 320];
const ASKED = [["answered", "What is high blood pressure?"], ["own_record", "Explain my latest lab report"],
  ["not_known", "What is zorblat fever disease?"], ["refused", "How many milligrams of atorvastatin should I take?"],
  ["locked", "Explain why my Vital Score is unavailable"], ["emergency", "I have crushing chest pain"]];
const checks = [];
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(ok ? {} : { detail }) });

async function look(p, tag, name) {
  for (const width of WIDTHS) {
    await p.setViewportSize({ width, height: width > 700 ? 768 : 700 });
    await p.waitForTimeout(250);
    // at the end of the page: axe counts a control half behind the fixed question box as too small
    await p.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
    await p.evaluate(axeSrc);
    const r = await p.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
    check(`${tag} ${width} ${name}: axe`, r.violations.length === 0, r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.target.join(" "))}`));
    check(`${tag} ${width} ${name}: no sideways scrolling`, await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
      await p.evaluate(() => document.documentElement.scrollWidth));
    check(`${tag} ${width} ${name}: 112 and 14416`, await p.locator('a[href="tel:112"]:visible').count() && await p.locator('a[href="tel:14416"]:visible').count());
    if (out) await p.screenshot({ path: `${out}/${tag}-${width}-${name}.png`, fullPage: true });
  }
  await p.setViewportSize({ width: 390, height: 700 });
}

/** Clicks near the top, clear of the fixed header and of the tall question box at the bottom of a phone screen. */
const tap = async (l) => { await l.evaluate((e) => scrollBy(0, e.getBoundingClientRect().top - 180)); await l.click(); };

/** Presses Send and returns what was posted and answered. */
async function send(p, question) {
  if (question !== undefined) await p.fill("#vita-input", question);
  const done = p.waitForResponse((r) => r.url().endsWith("/vita/messages") && r.request().method() === "POST");
  await p.getByRole("button", { name: "Send message" }).click();
  const r = await done;
  await p.waitForTimeout(400);
  return { sent: r.request().postDataJSON(), got: await r.json() };
}
const same = (r) => JSON.stringify([r.mode, r.status, r.answer_state, r.blocks, r.emergency, r.response, r.refusal, r.citations.map((c) => c.doc_key)]);
const ready = (p) => p.locator('#vita-personal:not([disabled])').waitFor();

(async () => {
  const b = await chromium.launch();
  const errors = [];
  for (const scheme of ["light", "dark"]) {
    const ctx = await b.newContext({ viewport: { width: 390, height: 700 }, colorScheme: scheme, bypassCSP: true, reducedMotion: "reduce" });
    const p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(String(e)));
    check(`${scheme}: signed in`, (await login(p, base, process.env.EMAIL, process.env.PASSWORD)).status === 200);
    await p.goto(base + "/vita", { waitUntil: "networkidle" }); await ready(p);
    const typed = {};
    for (const [state, question] of ASKED) {
      const { got } = await send(p, question);
      typed[state] = got;
      check(`${scheme}: ${state} from the server`, got.answer_state === state, [got.mode, got.status, got.answer_state]);
      const shown = p.locator("article").last().getByTestId("answer-state");
      check(`${scheme}: ${state} in words with an icon`, await shown.getAttribute("data-state") === state && await shown.locator("svg").count() === 1
        && (await shown.innerText()).trim().length > 3);
      if (state === "answered") {
        const article = p.locator("article").last();
        check(`${scheme}: sources closed and counted`, /^\d+ sources?$/.test((await article.locator("section[aria-label=Sources] summary").innerText()).trim())
          && !(await article.locator("section[aria-label=Sources] details").evaluate((d) => d.open)));
        await tap(article.locator("section[aria-label=Sources] summary"));
        await look(p, scheme, "vita-sources-open");
        await tap(article.locator("section[aria-label=Sources] summary"));
        await tap(article.getByRole("button", { name: "Show source 1", exact: true }).first()); await p.waitForTimeout(300);
        check(`${scheme}: a citation mark opens the closed sources at its passage`, await article.locator("blockquote").first().isVisible());
      }
      if (state === "own_record") check(`${scheme}: records listed`, await p.getByText(/Which of my records were used/).last().isVisible());
      if (state === "emergency") {
        const panel = p.getByTestId("emergency-panel").last();
        check(`${scheme}: emergency is not in a disclosure`, await panel.evaluate((e) => !e.closest("details")) && await panel.isVisible());
        check(`${scheme}: emergency announced`, (await p.locator("div.sr-only[role=status]").innerText()).includes("Call 112"));
      }
      if (state === "refused") check(`${scheme}: announced with its state`, (await p.locator("div.sr-only[role=status]").innerText()) === "VITA answered: Not answered.");
    }
    await look(p, scheme, "vita-all-states");
    // by link: the question waits in the box, then takes the same path
    for (const state of ["emergency", "refused", "answered"]) {
      const question = ASKED.find((x) => x[0] === state)[1];
      await p.goto(`${base}/vita?${state === "refused" ? "q" : "ask"}=${encodeURIComponent(question)}`, { waitUntil: "networkidle" }); await ready(p);
      check(`${scheme}: link ${state} is only placed in the box`, await p.inputValue("#vita-input") === question && await p.getByTestId("answer-state").count() === 0);
      const { sent, got } = await send(p);
      check(`${scheme}: link ${state} equals typed`, sent.message === question && same(got) === same(typed[state]), [got.mode, got.status]);
    }
    // records switched off stay off when a link opens the page again
    await p.locator("#vita-personal").click();
    await p.goto(`${base}/vita?ask=${encodeURIComponent("Explain my latest lab report")}`, { waitUntil: "networkidle" }); await ready(p);
    check(`${scheme}: switch still off after a link`, await p.locator("#vita-personal").getAttribute("aria-checked") === "false");
    const off = await send(p);
    check(`${scheme}: link does not read records`, off.sent.use_personal_context === false && off.got.personal_context_used === false
      && off.got.answer_state === "locked" && !off.got.records_used.length, off.got.answer_state);
    await look(p, scheme, "vita-records-off");
    await p.locator("#vita-personal").click();   // as the demonstration was
    // Medical Knowledge
    await p.goto(base + "/knowledge", { waitUntil: "networkidle" });
    await p.getByRole("searchbox", { name: "Search topics" }).fill("pressure");
    const topic = p.locator("button[aria-pressed]").first();
    check(`${scheme}: topic shows number and state of sources`, /Sources: \d+ · (not reviewed|reviewed|\d+ reviewed)|no source/.test(await topic.innerText()),
      await topic.innerText());
    await topic.click(); await p.waitForLoadState("networkidle"); await p.waitForTimeout(500);
    const leave = p.getByRole("button", { name: /^Open original source/ }).first();
    // picture credits (licence, author's page) sit in the figure's caption and are not the medical source
    check(`${scheme}: no source link leaves before the notice`, await p.locator('main a[target="_blank"]:not(figure a)').count() === 0);
    await leave.focus(); await p.keyboard.press("Enter");
    const link = p.getByRole("link", { name: /^Continue to the source/ }).first();
    check(`${scheme}: notice and safe link`, await p.getByText(/You are leaving PreventVital/).isVisible()
      && await link.getAttribute("rel") === "noopener noreferrer" && await link.getAttribute("target") === "_blank");
    await look(p, scheme, "knowledge-notice");
    await ctx.close();
  }
  check("no script error", errors.length === 0, errors);
  await b.close();
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, failed }, null, 1));
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.log(JSON.stringify({ checks: checks.filter((c) => !c.ok) }, null, 1)); console.error(String(e)); process.exit(2); });
