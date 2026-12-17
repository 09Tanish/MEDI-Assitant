// Phase 12 accessibility check. Needs playwright and axe-core (npm i axe-core@4) in the working directory.
// Run against a local server with SYNTHETIC accounts only.
// node axe.js <width> <dark0/1> paths...   env: BASE, EMAIL, PASSWORD. Prints axe WCAG 2.2 A/AA violations.
const { chromium } = require("playwright");
const src = require("fs").readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const [, , width, dark, ...paths] = process.argv;
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: Number(width), height: 900 }, colorScheme: dark === "1" ? "dark" : "light", bypassCSP: true });
  const base = process.env.BASE || "http://127.0.0.1:5090";
  const p = await ctx.newPage();
  if (process.env.EMAIL) {
    const { csrf_token } = await (await p.request.get(base + "/api/v1/auth/csrf")).json();
    await p.request.post(base + "/api/v1/auth/login", { data: { email: process.env.EMAIL, password: process.env.PASSWORD }, headers: { "X-CSRF-Token": csrf_token } });
  }
  let total = 0;
  for (const path of paths) {
    await p.goto(base + path, { waitUntil: "networkidle" }); await p.waitForTimeout(700);
    await p.evaluate(src);
    const r = await p.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
    total += r.violations.length;
    console.log(path, width, dark ? "dark=" + dark : "", "violations", r.violations.length, "passes", r.passes.length);
    for (const v of r.violations) console.log("  -", v.id, v.impact, v.nodes.length, v.nodes.slice(0, 2).map((n) => n.target.join(" ") + " :: " + (n.failureSummary || "").split("\n")[1]).join(" | "));
  }
  console.log("TOTAL", total);
  await b.close();
})();
