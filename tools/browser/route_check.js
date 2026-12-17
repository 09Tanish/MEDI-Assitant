// Phase 13 §13: every React and /classic route at 1366 px light and 390 px dark + large text; status, h1, theme, horizontal scroll, JS errors.
// Usage (from a directory with playwright installed): BASE=http://127.0.0.1:5000 EMAIL=... PASSWORD=... OUT=shots node route_check.js > routes.json
const { chromium } = require("playwright");
const base = process.env.BASE || "http://127.0.0.1:5000", out = process.env.OUT || ".";
const routes = ["/overview","/labs","/trends","/vita","/health-profile","/vital-score","/risks","/programs","/knowledge","/settings","/review","/validation","/research","/knowledge/admin"];
const classic = ["labs","knowledge","knowledge/admin","vital-score","risks","programs","health-profile","validation","review"].map(r=>"/classic/"+r);
(async () => {
  const b = await chromium.launch(); const res = [];
  for (const [label, opts] of [["desktop-light",{viewport:{width:1366,height:900},colorScheme:"light"}],["mobile-dark",{viewport:{width:390,height:844},colorScheme:"dark",hasTouch:true,isMobile:true}]]) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage(); const errors = [];
    p.on("pageerror", e => errors.push(String(e).slice(0,160)));
    p.on("console", m => { if (m.type()==="error") errors.push(m.text().slice(0,160)); });
    if (process.env.EMAIL) {
      const { csrf_token } = await (await p.request.get(base + "/api/v1/auth/csrf")).json();
      const r = await p.request.post(base + "/api/v1/auth/login", { data: { email: process.env.EMAIL, password: process.env.PASSWORD }, headers: { "X-CSRF-Token": csrf_token } });
      res.push({label, login: r.status()});
    }
    await p.addInitScript((dark) => { try { localStorage.setItem("pv-theme", dark ? "dark" : "light"); localStorage.setItem("pv-large-text", dark ? "1" : "0"); } catch {} }, label.includes("dark"));
    for (const path of [...routes, ...classic]) {
      errors.length = 0;
      const r = await p.goto(base + path, { waitUntil: "load" }); await p.waitForLoadState("networkidle",{timeout:8000}).catch(()=>{}); await p.waitForTimeout(600);
      const info = await p.evaluate(() => ({
        h1: (document.querySelector("h1")||{}).textContent?.trim().slice(0,60) || null,
        dark: document.documentElement.classList.contains("dark"),
        large: document.documentElement.classList.contains("pv-large-text"),
        hscroll: document.documentElement.scrollWidth > window.innerWidth + 1,
        main: !!document.querySelector("main"),
        signin: !!document.querySelector("input[type=password]"),
        illus: document.querySelectorAll("figure img, [data-illustration]").length,
      }));
      res.push({ label, path, status: r.status(), ...info, errors: [...errors] });
      if (["/overview","/labs","/trends","/vita","/settings"].includes(path)) await p.screenshot({ path: `${out}/${label}${path.replace(/\//g,"_")}.png` });
    }
    await ctx.close();
  }
  console.log(JSON.stringify(res));
  await b.close();
})();
