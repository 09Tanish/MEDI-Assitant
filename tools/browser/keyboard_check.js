// Phase 13 §13: keyboard walkthrough. Skip link first, Tab order, visible focus indicator on every stop, skip link lands in main.
// Usage: BASE=http://127.0.0.1:5000 EMAIL=... PASSWORD=... node keyboard_check.js /overview /labs ...
const { chromium } = require("playwright");
const base = process.env.BASE;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1366, height: 900 } }); const p = await ctx.newPage();
  if (process.env.EMAIL) { const { csrf_token } = await (await p.request.get(base + "/api/v1/auth/csrf")).json();
    await p.request.post(base + "/api/v1/auth/login", { data: { email: process.env.EMAIL, password: process.env.PASSWORD }, headers: { "X-CSRF-Token": csrf_token } }); }
  for (const path of (process.argv.slice(2))) {
    await p.goto(base + path, { waitUntil: "load" }); await p.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(500);
    const stops = []; let noRing = 0;
    for (let i = 0; i < 60; i++) {
      await p.keyboard.press("Tab");
      const s = await p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null;
        const cs = getComputedStyle(e); const ring = (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0) || (cs.boxShadow && cs.boxShadow !== "none");
        const name = (e.getAttribute("aria-label") || e.textContent || e.getAttribute("placeholder") || e.id || e.tagName).trim().replace(/\s+/g, " ").slice(0, 40);
        const r = e.getBoundingClientRect(); return { tag: e.tagName, name, ring, visible: r.width > 0 && r.height > 0 }; });
      if (!s) break; if (!s.ring) noRing++; stops.push(s);
    }
    const first = stops[0] || {};
    const names = stops.map(s => s.name);
    console.log(JSON.stringify({ path, firstStop: first.name, skipFirst: /skip to content/i.test(first.name || ""), tabStops: stops.length, withoutFocusRing: noRing,
      noRingSample: stops.filter(s => !s.ring).slice(0, 4).map(s => s.tag + ":" + s.name), invisible: stops.filter(s => !s.visible).length, sample: names.slice(0, 8) }));
    // Enter on skip link moves focus into main
    if (/skip/i.test(first.name || "")) { await p.goto(base + path, { waitUntil: "load" }); await p.waitForTimeout(800); await p.keyboard.press("Tab"); await p.keyboard.press("Enter"); await p.keyboard.press("Tab");
      console.log("  after skip ->", await p.evaluate(() => { const e = document.activeElement; return (e.closest("main") ? "inside main: " : "OUTSIDE main: ") + (e.textContent || e.getAttribute("aria-label") || "").trim().slice(0, 40); })); }
  }
  await b.close();
})();
