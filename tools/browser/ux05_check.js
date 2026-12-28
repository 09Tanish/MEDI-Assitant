// UX-05: the flat body explorer on My Body at 1366, 390 and 320 px, light and dark, with axe and the keyboard.
// SYNTHETIC account of a disposable local server only (tools/demo.py). Needs playwright and axe-core@4.
// Usage: BASE=http://127.0.0.1:5000 EMAIL=... PASSWORD=... [OUT=dir] node ux05_check.js
const { chromium } = require("playwright");
const { login } = require("./login");
const fs = require("fs");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE, out = process.env.OUT;
const PARTS = ["heart", "brain", "lungs", "liver", "kidneys", "pancreas", "digestive", "endocrine", "musculoskeletal"];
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
// Markers: inside the drawing, at least 24 px, and no centre covered by another one.
const markers = (p) => p.evaluate(() => {
  const group = document.querySelector('[role="group"][data-places]');
  if (!group) return { n: 0, bad: ["no markers"] };
  const img = group.parentElement.querySelector("img").getBoundingClientRect();
  const all = [...group.querySelectorAll("button")].map((b) => ({ name: b.getAttribute("aria-label"), r: b.getBoundingClientRect() }));
  const at = (r) => [r.x + r.width / 2, r.y + r.height / 2];
  const bad = all.filter(({ r }) => r.width < 23.9 || r.height < 23.9).map((a) => `small ${a.name}`);
  for (const [i, a] of all.entries()) {
    const [x, y] = at(a.r);
    if (x < img.left || x > img.right || y < img.top || y > img.bottom) bad.push(`outside ${a.name}`);
    for (const b of all.slice(i + 1)) if (Math.hypot(x - at(b.r)[0], y - at(b.r)[1]) < 23.9) bad.push(`covers ${a.name} / ${b.name}`);
  }
  return { n: all.length, bad };
});

(async () => {
  const b = await chromium.launch();
  const errors = [];
  for (const [width, height] of [[1366, 768], [390, 844], [320, 700]]) for (const scheme of ["light", "dark"]) {
    const tag = `${width} ${scheme}`;
    const ctx = await b.newContext({ viewport: { width, height }, colorScheme: scheme, bypassCSP: true, reducedMotion: "reduce" });
    const p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(String(e)));
    check(`${tag}: signed in`, (await login(p, base, process.env.EMAIL, process.env.PASSWORD)).status === 200);
    const list = p.getByRole("list", { name: "Numbered parts" }), group = p.getByRole("group", { name: "Numbered places on the drawing" });
    for (const part of PARTS) {
      await p.goto(`${base}/body?part=${part}`, { waitUntil: "networkidle" });
      await list.waitFor();
      await group.waitFor();
      await p.waitForFunction(() => [...document.images].every((i) => i.complete && i.naturalWidth));
      const m = await markers(p);
      check(`${tag} ${part}: markers`, m.n === await list.getByRole("button").count() && !m.bad.length, m);
      if (part === "heart" || part === "kidneys" || part === "digestive") {
        await group.getByRole("button").nth(1).click();
        check(`${tag} ${part}: drawing selects the list`, await list.getByRole("button").nth(1).getAttribute("aria-pressed") === "true");
        await look(p, `${tag} ${part}, a part open`);
        if (out) await p.screenshot({ path: `${out}/${width}-${scheme}-${part}.png`, fullPage: true });
      } else await look(p, `${tag} ${part}`);
    }
    // keyboard only
    await p.goto(`${base}/body?part=heart`, { waitUntil: "networkidle" });
    const first = list.getByRole("button").first();
    await first.focus();
    await p.keyboard.press("Enter");
    await p.keyboard.press("ArrowDown");
    const focused = () => p.evaluate(() => `${document.activeElement.dataset.place} ${document.activeElement.getAttribute("aria-pressed")}`);
    check(`${tag}: arrow key moves and selects`, await focused() === "2 true", await focused());
    check(`${tag}: list selects the drawing`, await group.getByRole("button").nth(1).getAttribute("aria-pressed") === "true");
    await p.keyboard.press("Tab");
    check(`${tag}: Tab moves on`, await focused() === "3 false", await focused());
    await p.keyboard.press("Escape");
    check(`${tag}: Escape closes`, await p.getByRole("button", { name: "Close" }).count() === 0);
    await group.getByRole("button").first().focus();
    await p.keyboard.press("Space");
    await p.keyboard.press("ArrowRight");
    check(`${tag}: keys on the drawing`, await focused() === "2 true", await focused());
    await ctx.close();
  }
  check("no script error", errors.length === 0, errors);
  await b.close();
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, failed: failed.slice(0, 25) }, null, 1));
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.log(JSON.stringify({ checks: checks.filter((c) => !c.ok) }, null, 1)); console.error(String(e)); process.exit(2); });
