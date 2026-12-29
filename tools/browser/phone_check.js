// UX-09: every patient page on an imitated cheap phone (360 x 640, touch, slow processor, slow network), then lying on
// its side and without a connection. An imitation in a desktop browser: it does not replace real phones and real people.
// SYNTHETIC account of a disposable local server only (tools/demo.py). Usage: BASE=... EMAIL=... PASSWORD=... node phone_check.js
const { chromium } = require("playwright");
const { login } = require("./login");
const base = process.env.BASE;
const PAGES = ["/overview", "/labs", "/trends", "/vita", "/body", "/heart", "/health-profile", "/care-plan", "/data-quality", "/vital-score",
  "/risks", "/programs", "/knowledge", "/settings", "/my-data"];
const SLOW = { offline: false, latency: 300, downloadThroughput: 700 * 128, uploadThroughput: 300 * 128 };   // 700 and 300 kbit/s
const checks = [], measured = {};
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(ok ? {} : { detail }) });

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true, bypassCSP: true, reducedMotion: "reduce" });
  const p = await ctx.newPage(), errors = [];
  p.on("pageerror", (e) => errors.push(String(e)));
  check("signed in", (await login(p, base, process.env.EMAIL, process.env.PASSWORD)).status === 200);
  for (const path of PAGES) {
    await p.goto(base + path, { waitUntil: "networkidle" }); await p.waitForTimeout(400);
    const r = await p.evaluate(() => {
      const seen = (e) => { const s = getComputedStyle(e), q = e.getBoundingClientRect(); return q.width > 1 && q.height > 1 && s.visibility !== "hidden" && !e.closest("[inert],[aria-hidden=true]"); };
      const name = (e) => (e.getAttribute("aria-label") || e.textContent || e.name || "").trim().slice(0, 40);
      const inText = (e) => e.tagName === "A" && getComputedStyle(e).display === "inline";
      const all = [...document.querySelectorAll("button, a[href], input, select, textarea, [role=tab]")].filter(seen).filter((e) => !inText(e) && !(e.type && ["checkbox", "radio", "hidden", "file"].includes(e.type)));
      return { wide: document.documentElement.scrollWidth,
        small: all.filter((e) => { const q = e.getBoundingClientRect(); if (q.width >= 24 && q.height >= 24) return false;
          e.scrollIntoView({ block: "center" });       // a small switch may have a larger area around it that reacts
          const c = e.getBoundingClientRect(), x = c.x + c.width / 2, y = c.y + c.height / 2;
          return ![[x - 11, y], [x + 11, y], [x, y - 11], [x, y + 11]].every(([a, d]) => { const h = document.elementFromPoint(a, d); return h && (h === e || e.contains(h)); }); }).map((e) => `${name(e)} ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`),
        zoom: [...document.querySelectorAll("input:not([type=checkbox]):not([type=radio]):not([type=file]), select, textarea")].filter(seen).filter((e) => parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => name(e) || e.id) };
    });
    check(`${path}: no sideways scrolling`, r.wide <= 361, r.wide);
    check(`${path}: every control at least 24 px`, r.small.length === 0, r.small.slice(0, 6));
    check(`${path}: fields in 16 px, so the phone does not zoom`, r.zoom.length === 0, r.zoom.slice(0, 6));
    check(`${path}: 112 and 14416`, await p.locator('a[href="tel:112"]:visible').count() && await p.locator('a[href="tel:14416"]:visible').count());
  }
  // lying on its side: the numbers can still be reached without scrolling
  await p.setViewportSize({ width: 640, height: 360 });
  for (const path of ["/overview", "/vita"]) {
    await p.goto(base + path, { waitUntil: "networkidle" }); await p.waitForTimeout(300);
    const y = await p.evaluate(() => [...document.querySelectorAll('a[href="tel:112"]')].map((e) => e.getBoundingClientRect()).some((q) => q.height > 1 && q.top >= 0 && q.bottom <= innerHeight));
    check(`${path} on its side: 112 on the screen`, y);
    check(`${path} on its side: no sideways scrolling`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  }
  await p.setViewportSize({ width: 360, height: 640 });
  // slow network and processor, nothing in the cache
  for (const path of ["/overview", "/vita"]) {
    const q = await ctx.newPage(), cdp = await ctx.newCDPSession(q);
    let bytes = 0, n = 0;
    await cdp.send("Network.enable"); await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
    await cdp.send("Network.emulateNetworkConditions", SLOW); await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    cdp.on("Network.loadingFinished", (e) => { bytes += e.encodedDataLength; n++; });
    const t0 = Date.now();
    q.goto(base + path).catch(() => {});
    await q.locator('a[href="tel:112"]:visible').first().waitFor({ timeout: 60000 }); const help = (Date.now() - t0) / 1000;
    await q.locator("h1").first().waitFor({ timeout: 60000 }); const title = (Date.now() - t0) / 1000;
    await q.waitForLoadState("networkidle"); const all = (Date.now() - t0) / 1000 - 0.5;
    measured[path] = { help_s: +help.toFixed(1), title_s: +title.toFixed(1), complete_s: +all.toFixed(1), kB: Math.round(bytes / 1024), requests: n };
    check(`${path} slow: 112 within 10 s`, help <= 10, help);
    await q.close();
  }
  // the connection is lost while a page is open
  await p.goto(base + "/overview", { waitUntil: "networkidle" });
  await ctx.setOffline(true); await p.waitForTimeout(500);
  check("offline: 112 and 14416 stay", await p.locator('a[href="tel:112"]:visible').count() && await p.locator('a[href="tel:14416"]:visible').count());
  await p.locator('nav a[href="/labs"]:visible').first().click().catch(() => {}); await p.waitForTimeout(2500);
  check("offline: the next page keeps 112", await p.locator('a[href="tel:112"]:visible').count());
  check("offline: it says that there is no connection", /connection|offline|could not be loaded/i.test(await p.locator("body").innerText()), (await p.locator("body").innerText()).slice(0, 300));
  await ctx.setOffline(false);
  check("no script errors", errors.length === 0, errors);
  await b.close();
  const bad = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - bad.length, of: checks.length, measured, failed: bad }, null, 1));
  process.exit(bad.length ? 1 : 0);
})();
