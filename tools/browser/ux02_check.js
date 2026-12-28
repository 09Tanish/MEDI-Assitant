// UX-02: Home, My Data, Health Profile, Data Quality, Vital Score, Risk Insights and Settings at 320 px, light and dark.
// SYNTHETIC account of a disposable local server only (tools/demo.py). With DELETE=1 the account is deleted at the end.
// Needs playwright and axe-core@4. Usage: BASE=http://127.0.0.1:5000 EMAIL=... PASSWORD=... [OUT=dir] [DELETE=1] node ux02_check.js
const { chromium } = require("playwright");
const { login } = require("./login");
const fs = require("fs");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE, out = process.env.OUT, password = process.env.PASSWORD;
const PAGES = ["/overview", "/my-data", "/health-profile", "/data-quality", "/vital-score", "/risks", "/settings"];
const checks = [];
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(ok ? {} : { detail }) });

async function look(p, tag) {
  await p.evaluate(axeSrc);
  const r = await p.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
  check(`${tag}: axe`, r.violations.length === 0, r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.target.join(" "))}`));
  check(`${tag}: no sideways scrolling`, await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
    await p.evaluate(() => document.documentElement.scrollWidth));
  check(`${tag}: 112 and 14416`, await p.locator('a[href="tel:112"]:visible').count() && await p.locator('a[href="tel:14416"]:visible').count());
}

(async () => {
  const b = await chromium.launch();
  const errors = [];
  let p;
  for (const scheme of ["light", "dark"]) {
    const ctx = await b.newContext({ viewport: { width: 320, height: 700 }, colorScheme: scheme, bypassCSP: true, acceptDownloads: true, reducedMotion: "reduce" });
    p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(String(e)));
    check(`${scheme}: signed in`, (await login(p, base, process.env.EMAIL, password)).status === 200);
    for (const path of PAGES) {
      const asked = [];
      const count = (r) => { if (new URL(r.url()).pathname.startsWith("/api/")) asked.push(new URL(r.url()).pathname); };
      p.on("request", count);
      await p.goto(base + path, { waitUntil: "networkidle" }); await p.waitForTimeout(700);
      p.off("request", count);
      if (path === "/overview") check(`${scheme} Home: at most 6 requests`, asked.length <= 6, asked);
      await look(p, `${scheme} ${path}`);
      if (out) await p.screenshot({ path: `${out}/${scheme}${path.replace(/\//g, "-")}.png`, fullPage: true });
    }
    // the states behind a click
    await p.goto(base + "/overview", { waitUntil: "networkidle" });
    await p.getByRole("list", { name: "Results of this report" }).getByRole("button").first().click(); await p.waitForTimeout(300);
    await look(p, `${scheme} Home, one value open`);
    await p.goto(base + "/health-profile", { waitUntil: "networkidle" });
    for (const name of ["About you", "Measurements", "Family history"]) {
      await p.getByRole("tab", { name }).click(); await p.waitForTimeout(600);
      await look(p, `${scheme} Health Profile, ${name}`);
    }
    await p.goto(base + "/data-quality", { waitUntil: "networkidle" });
    await p.getByRole("button", { name: "Show all records and tables" }).click(); await p.waitForTimeout(800);
    await look(p, `${scheme} Data Quality, all`);
    await p.goto(base + "/my-data", { waitUntil: "networkidle" });
    await p.getByRole("button", { name: /^Withdraw / }).first().click(); await p.waitForTimeout(300);
    await look(p, `${scheme} My Data, withdraw dialog`);
    await p.getByRole("button", { name: "Keep" }).click();
    await p.getByRole("button", { name: "Delete my account…" }).click();
    await look(p, `${scheme} My Data, delete step two`);
  }
  // the three rights, without help
  await p.goto(base + "/my-data", { waitUntil: "networkidle" });
  await p.getByLabel("Your password").fill(password);
  const file = p.waitForEvent("download");
  await p.getByRole("button", { name: "Download my data" }).click();
  const saved = await (await file).path();
  check("download: the file holds the records", JSON.parse(fs.readFileSync(saved, "utf8")).records.consent_records.length > 0);
  await p.getByRole("button", { name: "Withdraw Keep my appointments and reminders" }).click();
  await p.getByRole("button", { name: "Withdraw and delete" }).click();
  await p.getByText("Withdrawn: Keep my appointments and reminders.", { exact: false }).waitFor();
  const read = p.getByRole("button", { name: "Read and allow Keep my appointments and reminders" });
  await read.click();
  check("allow: nothing preselected", !(await p.getByRole("checkbox", { name: "I have read this and I allow it" }).isChecked())
    && await p.getByRole("button", { name: "Allow", exact: true }).isDisabled());
  await look(p, "My Data, notice before allowing");
  if (process.env.DELETE === "1") {
    await p.getByRole("button", { name: "Delete my account…" }).click();
    await p.locator("#delete-password").fill(password);
    await p.locator("#delete-words").fill("DELETE MY ACCOUNT");
    await p.getByRole("button", { name: "Delete my account", exact: true }).click();
    await p.getByText("Your account has been deleted. You are signed out.").waitFor();
    check("delete: the account cannot sign in", (await login(p, base, process.env.EMAIL, password)).status === 401);
  }
  check("no script error", errors.length === 0, errors);
  await b.close();
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, failed }, null, 1));
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.log(JSON.stringify({ checks: checks.filter((c) => !c.ok) }, null, 1)); console.error(String(e)); process.exit(2); });
