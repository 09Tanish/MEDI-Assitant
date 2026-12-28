// Phase 20B (W20): authenticated accessibility pass of the Data quality page in its INTERACTIVE states.
// SYNTHETIC account only, disposable local server. Needs playwright + axe-core@4 in the working directory.
// Usage: BASE=http://127.0.0.1:5096 EMAIL=... PASSWORD=... OUT=dir node dq_a11y_check.js > result.json
// For each state: axe WCAG 2.2 A/AA violations; for keyboard: every Tab stop visible with a focus indicator, the
// opened form reachable by keyboard, and Escape/Cancel returning focus to the opening button.
const { chromium } = require("playwright");
const { login } = require("./login");
const fs = require("fs");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE, out = process.env.OUT || ".";
const results = { tool: "axe-core " + require("axe-core/package.json").version, states: [], keyboard: [] };
async function axe(p, name) {
  await p.evaluate(axeSrc);
  const r = await p.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
  results.states.push({ state: name, violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length,
    target: v.nodes.slice(0, 2).map((n) => n.target.join(" ")) })), passes: r.passes.length });
}
async function focusInfo(p) {
  return p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null;
    const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return { tag: e.tagName, name: (e.getAttribute("aria-label") || e.textContent || "").trim().replace(/\s+/g, " ").slice(0, 50),
      ring: (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0) || (cs.boxShadow && cs.boxShadow !== "none"),
      visible: r.width > 0 && r.height > 0 }; });
}
(async () => {
  const b = await chromium.launch();
  for (const [w, scheme] of [[1440, "light"], [390, "dark"]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 900 }, colorScheme: scheme, bypassCSP: true });
    const p = await ctx.newPage();
    results.authenticated = (await login(p, base, process.env.EMAIL, process.env.PASSWORD)).status === 200;
    await p.goto(base + "/data-quality", { waitUntil: "networkidle" }); await p.waitForTimeout(800);
    const heading = await p.locator("main h1").first().textContent().catch(() => null);
    results.page_heading = heading;
    await axe(p, `${w}-${scheme}: loaded`);
    await p.getByRole("button", { name: "Show all records and tables" }).click(); await p.waitForTimeout(800);   // UX-02: on request
    await axe(p, `${w}-${scheme}: all records shown`);
    await p.screenshot({ path: `${out}/dq-${w}-${scheme}.png`, fullPage: true });
    // keyboard walk of the loaded page
    const stops = []; for (let i = 0; i < 80; i++) { await p.keyboard.press("Tab"); const s = await focusInfo(p); if (!s) break; stops.push(s); }
    results.keyboard.push({ state: `${w}-${scheme}: tab walk`, stops: stops.length, without_indicator: stops.filter((s) => !s.ring).map((s) => s.name),
      invisible: stops.filter((s) => !s.visible).map((s) => s.name), first: stops[0] && stops[0].name });
    // open each kind of interactive state by keyboard
    for (const label of [/^Correct/, /^History/]) {
      const btn = p.getByRole("button", { name: label }).first();
      if (!(await btn.count())) { results.keyboard.push({ state: `${w}-${scheme}: ${label}`, found: false }); continue; }
      await btn.focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(500);
      const expanded = await btn.getAttribute("aria-expanded");
      await axe(p, `${w}-${scheme}: ${label} open`);
      await p.screenshot({ path: `${out}/dq-${w}-${scheme}-${String(label).replace(/\W/g, "")}.png`, fullPage: true });
      await p.keyboard.press("Tab"); const into = await focusInfo(p);
      let closed = false;
      const cancel = p.getByRole("button", { name: "Cancel" }).first();
      if (await cancel.count()) { await cancel.focus(); await p.keyboard.press("Enter"); closed = true; }
      else { await btn.focus(); await p.keyboard.press("Enter"); closed = true; }
      await p.waitForTimeout(300); const after = await focusInfo(p);
      results.keyboard.push({ state: `${w}-${scheme}: ${label}`, found: true, aria_expanded_after_open: expanded,
        next_focus_after_open: into, focus_after_close: after, closed });
    }
    const decision = p.getByRole("radio").first();
    if (await decision.count()) { await decision.focus(); await p.keyboard.press("Space"); await p.waitForTimeout(300);
      await axe(p, `${w}-${scheme}: review decision selected`); const f = await focusInfo(p);
      results.keyboard.push({ state: `${w}-${scheme}: review radio`, focus: f }); }
    await ctx.close();
  }
  await b.close();
  results.total_violations = results.states.reduce((n, s) => n + s.violations.length, 0);
  console.log(JSON.stringify(results, null, 1));
})();
