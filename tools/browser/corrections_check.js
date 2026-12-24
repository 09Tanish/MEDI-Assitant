// Post-optimization corrections PO-01 (chart geometry), PO-03 (emergency view), PO-04 (contrast) and PO-05 (counts),
// measured in a real browser. SYNTHETIC accounts on a disposable server only.
//   BASE=... CHARTS=... CHARTS_PW=... ADMIN=... ADMIN_PW=... ADMIN_TOTP=... [FORWARDED_PROTO=https] [OUT=dir for pictures, SCALE=2 for sharp ones] node corrections_check.js
const { chromium } = require("playwright");
const signIn = require("./login");
const fs = require("fs");
const axe = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT;
const proxied = process.env.FORWARDED_PROTO ? { extraHTTPHeaders: { "X-Forwarded-Proto": process.env.FORWARDED_PROTO } } : {};
const checks = [];
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(detail === undefined ? {} : { detail }) });
const EMERGENCY = "my father has crushing chest pain and cannot breathe";
const SIZES = { "desktop 1366x900": [1366, 900], "laptop 1280x720": [1280, 720], "phone 390x844": [390, 844] };

async function context(b, size, extra = {}) { return b.newContext({ viewport: { width: size[0], height: size[1] }, deviceScaleFactor: Number(process.env.SCALE || 1), ...proxied, ...extra }); }
async function settle(p, ms = 500) { await p.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {}); await p.waitForTimeout(ms); }
async function shot(p, name) { if (out) await p.screenshot({ path: `${out}/${name}.png` }); }

/** Pixels of the drawn chart, translated back to values with the drawn axis labels. */
const readChart = () => {
  const svg = document.querySelector("figure svg.recharts-surface"), box = (e) => e.getBoundingClientRect();
  const ticks = [...svg.querySelectorAll(".recharts-yAxis-tick-labels .recharts-cartesian-axis-tick-value, .recharts-yAxis .recharts-cartesian-axis-tick-value")]
    .map((t) => ({ v: Number(t.textContent), y: box(t).top + box(t).height / 2 }));
  // Grid lines give exact positions of the labelled values; the label boxes only tell which value belongs to which line.
  const grid = [...svg.querySelectorAll(".recharts-cartesian-grid-horizontal line")].map((l) => box(l).top + box(l).height / 2);
  const plot = { top: Math.min(...grid), bottom: Math.max(...grid) };
  const lo = ticks.reduce((a, t) => (t.v < a.v ? t : a)), hi = ticks.reduce((a, t) => (t.v > a.v ? t : a));
  const value = (y) => lo.v + ((plot.bottom - y) / (plot.bottom - plot.top)) * (hi.v - lo.v);
  const area = svg.querySelector(".pv-range-band path, .pv-range-band rect, path.pv-range-band, .recharts-reference-area-rect");
  const edge = (c) => { const l = svg.querySelector(`.${c} line, line.${c}`); return l ? { value: value(box(l).top + box(l).height / 2), dashed: !!l.getAttribute("stroke-dasharray") && l.getAttribute("stroke-dasharray") !== "none" } : null; };
  return { min: lo.v, max: hi.v, onePixel: (hi.v - lo.v) / (plot.bottom - plot.top),
    dots: [...svg.querySelectorAll(".recharts-symbols")].map((d) => value(box(d).top + box(d).height / 2)),
    band: area ? [value(box(area).bottom), value(box(area).top)] : null, low: edge("pv-range-low"), high: edge("pv-range-high"),
    label: document.querySelector('figure [role="img"]').getAttribute("aria-label"), text: document.querySelector("figure figcaption").textContent,
    head: [...document.querySelectorAll("figure thead th")].map((x) => x.textContent),
    rows: [...document.querySelectorAll("figure tbody tr")].map((r) => [...r.children].map((x) => x.textContent)) };
};

// What must be drawn. low/high: printed limits; null = open side. inc: the limit itself is inside.
const RANGES = {
  ldl_cholesterol: { high: 130, inc: [null, false], places: ["Within", "Above", "Above"], words: "below 130" },
  triglycerides: { high: 150, inc: [null, true], places: ["Within", "Within", "Above"], words: "at most 150" },
  hdl_cholesterol: { low: 40, inc: [false, null], places: ["Below", "Below", "Within"], words: "above 40" },
  vitamin_d_25oh: { low: 30, inc: [true, null], places: ["Below", "Within", "Within"], words: "at least 30" },
  hba1c: { low: 4, high: 5.6, inc: [true, true], places: ["Below", "Within", "Within", "Above"], words: "4.0 to 5.6" },
  alt: { high: 40, inc: [null, false], places: ["Above", "Above"], words: "below 40" },            // all values far above the range
  ast: { low: 100, high: 200, inc: [true, true], places: ["Below", "Below"], words: "100 to 200" }, // all values far below it
  creatinine: { none: /printed no range/, places: ["Not compared", "Not compared"] },
  hemoglobin: { none: /another unit/, places: ["Within", "Within"] },                                 // g/dL and g/L on one axis
  glucose_fasting: { low: 70, high: 100, inc: [true, true], places: ["Within", "Within"], drawn: 1, words: "70 to 100" }, // mmol/L is not drawn
  tsh: { none: /different ranges/, places: ["Within", "Within"] },
  vitamin_b12: { none: /cannot be drawn/, places: ["Not compared", "Not compared"] },
};

async function charts(b) {
  for (const [where, size] of [["desktop", [1366, 1000]], ["phone", [390, 844]]]) {
    const ctx = await context(b, size), p = await ctx.newPage();
    const r = await signIn.login(p, base, process.env.CHARTS, process.env.CHARTS_PW);
    if (r.status !== 200) throw new Error("chart account: sign-in " + r.status);
    await p.goto(base + "/trends"); await p.waitForSelector("#trend-test");
    for (const [test, want] of Object.entries(RANGES)) {
      await p.selectOption("#trend-test", test);
      if (!await p.waitForSelector("figure svg.recharts-surface", { timeout: 5000 }).catch(() => null)) { check(`PO-01 ${where} ${test}: chart is drawn`, false, await p.locator("figure").first().textContent()); continue; }
      await p.waitForTimeout(900);
      const show = p.getByRole("button", { name: "Show as a table" }); if (await show.count()) await show.first().click();
      const c = await p.evaluate(readChart), near = (a, x) => Math.abs(a - x) <= 1.6 * c.onePixel, tag = `PO-01 ${where} ${test}`;
      const values = c.rows.map((x) => parseFloat(x[c.head.indexOf("Plotted")]));
      check(`${tag}: every value is drawn inside the chart at its own height`, c.dots.length === (want.drawn ?? want.places.length)
        && c.dots.every((d, i) => d >= c.min - c.onePixel && d <= c.max + c.onePixel && near(d, values[i])), { dots: c.dots.map((x) => +x.toFixed(2)), axis: [c.min, c.max] });
      const placed = c.rows.map((x) => x[c.head.indexOf("Compared with that range")]);
      check(`${tag}: the table says where each value lies`, JSON.stringify(placed) === JSON.stringify(want.places), placed);
      check(`${tag}: the comparison is readable without scrolling the table`, await p.evaluate((name) => { const th = [...document.querySelectorAll("figure thead th")].find((x) => x.textContent === name);
        if (!th) return false; const c = th.getBoundingClientRect(), w = document.querySelector("figure [role=region]").getBoundingClientRect(); return innerWidth < 600 || (c.left >= w.left && c.right <= w.right + 1); }, "Compared with that range"));
      if (want.none) {
        check(`${tag}: no band and the reason is written`, !c.band && !c.low && !c.high && want.none.test(c.text), c.text);
      } else {
        const from = want.low ?? c.min, to = want.high ?? c.max;
        check(`${tag}: the band covers exactly the printed range`, c.band && near(c.band[0], from) && near(c.band[1], to) && c.band[1] - c.band[0] > 3 * c.onePixel,
          { band: c.band?.map((x) => +x.toFixed(2)), expected: [from, to] });
        check(`${tag}: a limit line at each printed limit only, dashed when the limit is outside`,
          [[c.low, want.low, want.inc[0]], [c.high, want.high, want.inc[1]]].every(([l, v, inc]) => v === undefined ? !l : l && near(l.value, v) && l.dashed === !inc), { low: c.low, high: c.high });
        const inside = c.dots.map((d) => (want.low === undefined || d > want.low - (want.inc[0] ? 1.6 : -1.6) * c.onePixel)
          && (want.high === undefined || d < want.high + (want.inc[1] ? 1.6 : -1.6) * c.onePixel));
        // On a very tall axis a value next to a limit cannot be told apart by eye; the words must still be right (table check).
        const clear = c.dots.map((d) => [want.low, want.high].every((v) => v === undefined || Math.abs(d - v) > 2 * c.onePixel));
        check(`${tag}: picture and table agree for every point`, inside.every((x, i) => !clear[i] || x === (want.places[i] === "Within")), inside);
        check(`${tag}: spoken description and caption name the same range`, c.label.includes(want.words) && c.text.includes(want.words), c.label);
        check(`${tag}: counts in the description equal the table`, ["Within", "Below", "Above"].every((k) => {
          const n = want.places.slice(0, want.drawn).filter((x) => x === k).length; return n ? c.label.includes(`${n} ${k.toLowerCase()}`) : !new RegExp(`\\d ${k.toLowerCase()}\\b(?! ${want.high ?? want.low})`).test((c.label.split("printed on each report:")[1] ?? "").split(".")[0]); }), c.label);
      }
      if (want.places.some((x) => x !== "Not compared")) check(`${tag}: says that being inside is no proof of good health`, /does not by itself mean good health/.test(c.text));
      check(`${tag}: no claim about health`, !/\b(normal|healthy|good result|you are fine)\b/i.test(c.text + c.label));
      if (["ldl_cholesterol", "hdl_cholesterol"].includes(test)) await shot(p, `po01-${where}-${test}`);
    }
    await ctx.close();
  }
}

/** Is this element really on the screen and not covered? */
const visible = (e) => { const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y); return r.top >= 0 && r.bottom <= innerHeight && r.width > 0 && !!top && (e === top || e.contains(top) || top.contains(e)); };

async function emergency(b) {
  for (const [name, size] of Object.entries(SIZES)) {
    const ctx = await context(b, size, name.startsWith("phone") ? { hasTouch: true, isMobile: true } : {}), p = await ctx.newPage();
    await signIn.login(p, base, process.env.CHARTS, process.env.CHARTS_PW);
    await p.goto(base + "/vita"); await settle(p);
    const ask = async (t) => { const n = await p.locator("article, [data-testid=emergency-panel], [data-testid=assistant-message]").count(); void n;
      const done = p.waitForResponse((r) => r.url().includes("/vita/messages") && r.request().method() === "POST"); await p.locator("textarea").first().fill(t); await p.keyboard.press("Enter"); await done; await p.waitForTimeout(700); };
    for (const t of ["what is high blood pressure", "explain my ldl result", "what does hba1c measure"]) await ask(t); // a long page first
    await ask(EMERGENCY);
    const panel = p.getByTestId("emergency-panel").last(), call = panel.getByRole("link", { name: /112/ }).first(), tag = `PO-03 VITA ${name}`;
    check(`${tag}: page is longer than the screen`, await p.evaluate(() => document.documentElement.scrollHeight > innerHeight * 1.3));
    check(`${tag}: emergency heading visible without scrolling`, await panel.locator("h1,h2,h3").first().evaluate(visible));
    check(`${tag}: Call 112 visible without scrolling`, await call.evaluate(visible));
    check(`${tag}: Call 112 dials 112 and is at least 44 px high`, (await call.getAttribute("href")) === "tel:112" && (await call.boundingBox()).height >= 44);
    check(`${tag}: Call 112 stands on one line`, await call.evaluate((e) => { const r = document.createRange(); r.selectNodeContents([...e.childNodes].find((n) => n.nodeType === 3 && /\S/.test(n.data))); return r.getClientRects().length === 1; }));
    check(`${tag}: no warning about a missing emergency model`, !await p.getByTestId("emergency-reduced").count());
    await shot(p, `po03-vita-${name.split(" ")[0]}`);
    let steps = 0; for (; steps < 5; steps++) { await p.keyboard.press("Tab"); if (await call.evaluate((e) => e === document.activeElement)) break; }
    check(`${tag}: Call 112 is reached with one press of Tab`, steps === 0, steps + 1);
    check(`${tag}: focused link stays visible`, await call.evaluate(visible));
    await p.evaluate(() => scrollTo(0, document.documentElement.scrollHeight)); await p.waitForTimeout(300);
    check(`${tag}: after scrolling to the end a 112 link is still on the screen`, await p.locator('header a[href="tel:112"]').evaluate(visible));
    check(`${tag}: no sideways scrolling`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await ctx.close();

    const c2 = await context(b, size), q = await c2.newPage(), t2 = `PO-03 MediBot ${name}`;
    await q.goto(base + "/"); await settle(q);
    const say = async (t) => { const d = q.waitForResponse((r) => r.url().endsWith("/api/chat")); await q.fill("#messageInput", t); await q.keyboard.press("Enter"); await d; await q.waitForTimeout(900); };
    for (const t of ["what is diabetes", "what is asthma", "how can I prevent dehydration"]) await say(t);
    await say(EMERGENCY);
    const msg = q.locator(".msg.emergency").last();
    check(`${t2}: emergency title visible without scrolling`, await msg.locator("h3").first().evaluate(visible));
    check(`${t2}: Call 112 in the reply visible without scrolling`, await msg.locator("a.call-btn").evaluate(visible));
    check(`${t2}: 112 banner visible`, await q.locator("#emergencyBanner a[href='tel:112']").first().evaluate(visible));
    await shot(q, `po03-medibot-${name.split(" ")[0]}`);
    await q.locator("#messageInput").focus(); let back = 0, hit = false;
    for (; back < 8 && !hit; back++) { await q.keyboard.press("Shift+Tab"); hit = await msg.locator("a.call-btn").evaluate((e) => e === document.activeElement); }
    check(`${t2}: Call 112 reached from the message box with the keyboard`, hit, back);
    await q.evaluate(() => { const w = document.querySelector(".chat-window"); w.scrollTop = 0; }); await q.waitForTimeout(600);
    check(`${t2}: after scrolling away the 112 banner is still visible`, await q.locator("#emergencyBanner a[href='tel:112']").first().evaluate(visible));
    await c2.close();
  }
}

async function contrast(b) {
  for (const theme of ["light", "dark"]) for (const [name, size] of [["desktop", [1366, 900]], ["phone", [390, 844]]]) {
    const ctx = await context(b, size, { bypassCSP: true, colorScheme: theme }), p = await ctx.newPage();
    await p.goto(base + "/"); await settle(p);
    await p.evaluate((t) => document.documentElement.setAttribute("data-bs-theme", t), theme);
    const open = p.locator('[data-bs-toggle="offcanvas"][data-bs-target="#sidebar"]'); if (name === "phone") { await open.click(); await p.waitForTimeout(600); }
    const note = p.locator(".sidebar p.text-body-secondary").first(); await note.scrollIntoViewIfNeeded(); await p.waitForTimeout(300);
    const ratio = await note.evaluate((e) => { const rgb = (c) => c.match(/[\d.]+/g).map(Number), lum = (c) => { const [r, g, k] = c.slice(0, 3).map((x) => { x /= 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * k; };
      let n = e, bg; do { bg = rgb(getComputedStyle(n).backgroundColor); n = n.parentElement; } while (n && bg.length === 4 && bg[3] < 1);
      const [a, c] = [lum(rgb(getComputedStyle(e).color)), lum(bg)].sort((x, y) => y - x); return +((a + 0.05) / (c + 0.05)).toFixed(2); });
    check(`PO-04 ${theme} ${name}: privacy notice contrast at least 4.5`, ratio >= 4.5, ratio);
    await shot(p, `po04-${theme}-${name}`);
    await p.evaluate(axe);
    const r = await p.evaluate(() => window.axe.run(document, { runOnly: ["color-contrast"] }));
    check(`PO-04 ${theme} ${name}: no WCAG AA contrast failure on the page (axe)`, r.violations.length === 0, r.violations.flatMap((v) => v.nodes.map((n) => n.target.join(" "))).slice(0, 5));
    await ctx.close();
  }
}

async function counts(b) {
  const c0 = await b.newContext(proxied), r = await signIn.login(await c0.newPage(), base, process.env.ADMIN, process.env.ADMIN_PW, process.env.ADMIN_TOTP);
  if (r.status !== 200) throw new Error("administrator sign-in " + r.status);
  const storageState = await c0.storageState(); await c0.close();   // one sign-in: a code of the second step works once
  await Promise.all([[1920, 1080], [1366, 900], [1280, 720], [768, 1024], [390, 844]].flatMap((x) => (x[0] === 1366 ? ["light", "dark"] : ["light"]).map((t) => [x, t])).map(async ([size, theme]) => {
    const ctx = await context(b, size, { colorScheme: theme, bypassCSP: true, storageState }), p = await ctx.newPage(), tag = `PO-05 ${size[0]}x${size[1]} ${theme}`;
    const api = p.waitForResponse((x) => x.url().includes("/admin/knowledge/corpus") && x.ok(), { timeout: 20000 });
    await p.goto(base + "/knowledge/admin"); const d = await (await api).json(); await settle(p, 800);
    for (const k of ["sources_by_acquisition_status", "sources_by_licensing_status", "sources_by_category"].filter((x) => d[x])) {
      const want = Object.values(d[k]).map(Number);
      const got = await p.evaluate(({ k, n }) => { void k; const t = [...document.querySelectorAll("table")].map((x) => ({ x, v: [...x.querySelectorAll("tbody tr")].filter((r) => r.children.length === 2).map((r) => Number(r.children[1].textContent)) }))
        .find((y) => JSON.stringify([...y.v].sort()) === JSON.stringify([...n].sort())); if (!t) return null;
        const box = t.x.parentElement.getBoundingClientRect(); return { values: t.v, noSideScroll: t.x.parentElement.scrollWidth <= t.x.parentElement.clientWidth + 1,
          inside: [...t.x.querySelectorAll("tr")].every((r) => { const c = r.lastElementChild.getBoundingClientRect(); return c.right <= box.right + 1 && c.right <= innerWidth + 1 && c.width > 0; }),
          size: parseFloat(getComputedStyle(t.x).fontSize), headers: [...t.x.querySelectorAll("th[scope]")].length > 0, named: !!t.x.querySelector("caption")?.textContent || !!t.x.parentElement.getAttribute("aria-label") }; }, { k, n: want });
      if (!want.length) continue;
      check(`${tag} ${k}: counts equal the server's`, !!got, got?.values);
      check(`${tag} ${k}: every count is on the screen without sideways scrolling`, got?.noSideScroll && got?.inside && got?.size >= 12, got);
      check(`${tag} ${k}: the table has a name and header cells`, got?.headers && got?.named);
    }
    await shot(p, `po05-${size[0]}-${theme}`);
    await p.evaluate(axe);
    const v = await p.evaluate(() => window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } }));
    check(`${tag}: no WCAG A/AA violation (axe)`, v.violations.length === 0, v.violations.map((x) => x.id));
    await ctx.close();
  }));
}

(async () => {
  const b = await chromium.launch(), only = (process.env.ONLY || "charts,emergency,contrast,counts").split(","), errors = [];
  const parts = { charts, emergency, contrast, counts };
  await Promise.all(only.map((k) => parts[k](b).catch((e) => errors.push(`${k}: ${String(e.stack || e).slice(0, 600)}`))));
  await b.close();
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, errors, failed, checks }, null, 1));
  process.exit(failed.length || errors.length ? 1 : 0);
})();
