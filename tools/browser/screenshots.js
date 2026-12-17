// Phase 12 screenshot and overflow check (playwright). Use SYNTHETIC accounts only.
// node shots.js <outdir> <width> <dark0/1> path1 path2 ...   env: BASE, EMAIL, PASSWORD
const { chromium } = require("playwright");
const [, , outdir, width, dark, ...paths] = process.argv;
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: Number(width), height: 900 }, colorScheme: dark === "1" ? "dark" : "light" });
  const base = process.env.BASE || "http://127.0.0.1:5090";
  const p = await ctx.newPage();
  if (process.env.EMAIL) {
    const r = await p.request.get(base + "/api/v1/auth/csrf");
    const { csrf_token } = await r.json();
    const lr = await p.request.post(base + "/api/v1/auth/login", { data: { email: process.env.EMAIL, password: process.env.PASSWORD }, headers: { "X-CSRF-Token": csrf_token } });
    if (!lr.ok()) console.log("login failed", lr.status());
  }
  for (const path of paths) {
    const errs = [];
    const onc = (m) => { if (m.type() === "error") errs.push(m.text()); };
    const one = (e) => errs.push(e.message);
    p.on("console", onc); p.on("pageerror", one);
    await p.goto(base + path, { waitUntil: "networkidle" });
    await p.waitForTimeout(700);
    const name = path.replace(/^\//, "").replace(/[/?=&]/g, "_") || "root";
    await p.screenshot({ path: `${outdir}/${name}-${width}${dark === "1" ? "-dark" : ""}.png`, fullPage: true });
    const ov = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    console.log(path, width, dark, "overflow", ov, "errors", JSON.stringify(errs.slice(0, 3)));
    p.off("console", onc); p.off("pageerror", one);
  }
  await b.close();
})();
