// AI-04: help that needs no recognition. On every page, at four widths, in both themes and with large text: both numbers in view
// without scrolling, large enough to touch, no sideways scrolling. In VITA: prominent for the rest of a conversation
// after an emergency reply or a message that got no answer, and WCAG 2.2 AA (axe). Local demonstration only (tools/demo.py).
// BASE=http://127.0.0.1:5000 ACCESS=../../database/demo/ACCESS.txt [OUT=dir for pictures] node help_check.js
const { chromium } = require("playwright"), fs = require("fs");
const { login } = require("./login"), axe = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT;
const [, email, password] = fs.readFileSync(process.env.ACCESS || "../../database/demo/ACCESS.txt", "utf8").match(/^(patient@\S+)\t(\S+)\t/m);
const PAGES = ["/overview", "/labs", "/trends", "/heart", "/care-plan", "/health-profile", "/data-quality", "/vital-score", "/risks", "/programs",
  "/body", "/knowledge", "/settings", "/my-data", "/vita", "/labs/no-such-page"];
const failed = []; let count = 0;
const check = (name, ok, why) => { count++; if (!ok) failed.push({ name, why }); };

// Both numbers as call links inside the visible part of the window, not covered, at least 44 px high.
const inView = (p) => p.evaluate(() => {
  const ok = (href) => [...document.querySelectorAll(`a[href="${href}"]`)].some((a) => {
    const r = a.getBoundingClientRect(), top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return r.height >= 43 && r.width >= 43 && r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth && !!top && (a === top || a.contains(top));
  });
  return { "112": ok("tel:112"), "14416": ok("tel:14416"), sideways: document.documentElement.scrollWidth > innerWidth + 1 };
});
async function seen(p, tag) {
  const v = await inView(p);
  check(`${tag}: 112 in view`, v["112"]); check(`${tag}: 14416 in view`, v["14416"]); check(`${tag}: no sideways scrolling`, !v.sideways);
}
async function rules(p, tag) {
  await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(300);   // not half under the message box
  await p.evaluate(axe);
  const run = () => p.evaluate(async () => (await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] })).violations
    .flatMap((v) => v.nodes.map((n) => `${v.id}: ${n.target}`.slice(0, 200))));
  let bad = await run();
  if (bad.some((x) => x.startsWith("target-size"))) {   // a button sliding under the fixed header measures too small; a small one stays small
    await p.evaluate(() => window.scrollBy(0, -90)); await p.waitForTimeout(300); const again = await run();
    bad = bad.filter((x) => !x.startsWith("target-size") || again.includes(x));
  }
  check(`${tag}: axe`, !bad.length, bad);
}
// On a small screen the row must not push the conversation away, and the 112 button of the header must not be cut off.
async function room(p, tag, selector) {
  const v = await p.evaluate((s) => { const e = document.querySelector(s), h = document.querySelector('header a[href="tel:112"]');
    return { share: e.getBoundingClientRect().height / innerHeight, cut: !!h && h.getBoundingClientRect().right > innerWidth }; }, selector);
  check(`${tag}: help row at most a fifth of the window`, v.share <= 0.2, v.share); check(`${tag}: 112 in the header not cut off`, !v.cut);
}
const shot = (p, name) => out && p.screenshot({ path: `${out}/${name}.png` });

async function chat(p, tag) {
  const bar = p.locator('[data-testid="help-now"]');
  const lasting = () => bar.evaluate((e) => e.dataset.lasting === "true");
  const box = p.locator("textarea").last();
  const say = async (text) => {
    const done = p.waitForResponse((r) => r.request().method() === "POST" && /\/(chat|messages?|ask)/.test(r.url()), { timeout: 30000 });
    await box.fill(text); await box.press("Enter"); await done; await p.waitForTimeout(900);
  };
  await say("What is anaemia?"); check(`${tag}: plain after an ordinary question`, !await lasting());
  await say("I have crushing chest pain and cannot breathe"); check(`${tag}: prominent after an emergency`, await lasting()); await seen(p, `${tag} emergency`);
  await say("What is anaemia?"); check(`${tag}: still prominent after the next message`, await lasting()); await seen(p, `${tag} later message`);
  await room(p, `${tag} later message`, '[data-testid="help-now"]');
  await rules(p, `${tag} later message`); await shot(p, `vita-${tag.replace(/\W+/g, "-")}-lasting`);
  await say("How many metformin tablets should I take?");
  check(`${tag}: medicine question says who can answer`, await p.getByRole("region", { name: "Who can answer this" }).isVisible());
    await rules(p, `${tag} medicine`); await shot(p, `vita-${tag.replace(/\W+/g, "-")}-medicine`);
  check(`${tag}: prominent to the end`, await lasting());
  await p.goto(base + "/vita"); await box.waitFor(); await p.route("**/vita/messages", (r) => r.abort());                    // a message without an answer
  await box.fill("What is anaemia?"); await box.press("Enter"); await p.waitForTimeout(900); await p.unroute("**/vita/messages");
  check(`${tag}: prominent when a message got no answer`, await lasting()); await seen(p, `${tag} no answer`);
}

(async () => {
  const b = await chromium.launch();
  const first = await b.newContext(), q = await first.newPage(); await login(q, base, email, password); const state = await first.storageState(); await first.close();
  const VIEWS = [[320, 640, "dark", true], [390, 844, "light", false], [768, 1024, "dark", false], [1366, 768, "light", true]];
  await Promise.all(VIEWS.map(async ([width, height, theme, large]) => {
    const c = await b.newContext({ viewport: { width, height }, colorScheme: theme, reducedMotion: "reduce", storageState: state, deviceScaleFactor: out ? 2 : 1, bypassCSP: true });
    await c.addInitScript(([t, l]) => { localStorage.setItem("pv-theme", t); localStorage.setItem("pv-large-text", l ? "1" : "0"); }, [theme, large]);
    const p = await c.newPage(), errors = []; p.on("pageerror", (e) => errors.push(e.message)); p.setDefaultTimeout(20000);
    for (const path of PAGES) {
      const tag = `${width} ${theme}${large ? " large text" : ""} ${path}`;
      try {
        await p.goto(base + path, { waitUntil: "load" }); await p.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(400);
        await seen(p, tag); if (["/overview", "/vita"].includes(path)) await rules(p, tag);
        if (path === "/overview") await shot(p, `overview-${width}`);
        if (path === "/vita") await chat(p, `${width} ${theme}`);
      } catch (e) { check(`${tag}: ran`, false, e.message.slice(0, 300)); }
    }
    check(`${width}: no script errors`, !errors.length, errors.slice(0, 3));
    const f = await c.newPage(); await f.emulateMedia({ forcedColors: "active" }); await f.goto(base + "/overview"); await f.waitForTimeout(900); await seen(f, `${width} forced colours`);
    await f.route("**/api/v1/auth/me*", (r) => r.abort()); await f.goto(base + "/overview"); await f.locator('a[href="tel:14416"]').first().waitFor({ timeout: 25000 }).catch(() => {}); await seen(f, `${width} server does not answer`);
    await c.close();
    const d = await b.newContext({ viewport: { width, height } }), s = await d.newPage(); await s.goto(base + "/overview"); await s.locator("input[type=password]").waitFor(); await s.waitForTimeout(300);
    await seen(s, `${width} sign-in page`); await d.close();
  }));
  await b.close(); console.log(JSON.stringify({ checks: count, failed }, null, 1)); process.exit(failed.length ? 1 : 0);
})();
