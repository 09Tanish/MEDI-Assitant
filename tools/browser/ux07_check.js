// UX-07 and UX-08: Heart Health, Care Plan, Preventive Programs and a participant's own study participation at 1366, 390
// and 320 px, light and dark. SYNTHETIC accounts of a disposable local server only (tools/demo.py). Needs playwright and
// axe-core@4. Usage: BASE=http://127.0.0.1:5000 EMAIL=patient@demo.example PASSWORD=... [OUT=dir] node ux07_check.js
// Two runs, because a server in pilot mode refuses every new entry of people outside the pilot:
//   1. a normal demonstration server, without the variables below: the three pages (lengths, axe, care plan by keyboard);
//   2. a server started with PREVENTVITAL_PILOT_MODE=synthetic that sends mail to tools/local_mailbox.py, with CLINICIAN,
//      CLINICIAN_PASSWORD, TOTP_SECRET and MAIL=<folder of the mailbox>: it invites, registers and enrols an invented
//      person, checks that person's participation and ends it in two steps. What a run leaves out is listed in notRun.
const { chromium } = require("playwright");
const { login, post, mail, link } = require("./login");
const fs = require("fs"), path = require("path");
const axeSrc = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const { BASE: base, OUT: out, EMAIL: email, PASSWORD: password, CLINICIAN, CLINICIAN_PASSWORD, MAIL } = process.env;
const checks = [], notRun = [], lengths = {};
const check = (name, ok, detail) => checks.push({ name, ok: !!ok, ...(ok ? {} : { detail }) });
const settle = async (p) => { await p.waitForLoadState("networkidle"); await p.waitForTimeout(600); };

async function look(p, tag) {
  await p.evaluate(axeSrc);
  const r = await p.evaluate(() => axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
  check(`${tag}: axe`, r.violations.length === 0, r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.target.join(" "))}`));
  check(`${tag}: no sideways scrolling`, await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
    await p.evaluate(() => document.documentElement.scrollWidth));
  check(`${tag}: 112 and 14416`, await p.locator('a[href="tel:112"]:visible').count() && await p.locator('a[href="tel:14416"]:visible').count());
}
const shot = (p, name) => out && p.screenshot({ path: `${out}/${name}.png`, fullPage: true });

async function participant(browser) {
  const staff = await (await browser.newContext()).newPage();
  if ((await login(staff, base, CLINICIAN, CLINICIAN_PASSWORD)).status !== 200) throw new Error("clinician sign-in");
  const who = `ux07-${Date.now()}@pilot.test`, secret = `Invented-only-${Date.now()}`;
  const invited = await post(staff, base, "/admin/pilot/invitations", { email: who, screened: true });
  if (invited.status !== 201) throw new Error("invitation: " + JSON.stringify(invited.body));
  const p = await (await browser.newContext()).newPage();
  await post(p, base, "/auth/register", { email: who, invitation_code: invited.body.invitation.code });
  const token = decodeURIComponent(link(await mail(MAIL, who, /./)).split("#token=")[1]);
  const made = await post(p, base, "/auth/register/confirm", { token, password: secret });
  if (made.status !== 201) throw new Error("account: " + JSON.stringify(made.body));
  if ((await login(p, base, who, secret)).status !== 200) throw new Error("participant sign-in");
  const c = JSON.parse(fs.readFileSync(path.join(__dirname, "../../governance/pilot_eligibility.json"), "utf8"));
  const enrolled = await post(p, base, "/pilot/enrolment", { age: 40, consent: true, consent_version: c.consent_version,
    answers: Object.fromEntries(c.self_declared.map((q) => [q.id, q.required_answer])) });
  if (enrolled.status !== 201) throw new Error("enrolment: " + JSON.stringify(enrolled.body));
  return { email: who, password: secret };
}

(async () => {
  const b = await chromium.launch();
  const errors = [];
  const invented = CLINICIAN && MAIL ? await participant(b) : null;
  notRun.push(invented ? "heart, care plan and programs pages (run 1, without the pilot variables)" : "study participation (run 2, pilot server)");
  const open = async (width, scheme, who) => {
    const ctx = await b.newContext({ viewport: { width, height: width > 1000 ? 900 : 844 }, colorScheme: scheme, bypassCSP: true, reducedMotion: "reduce" });
    const p = await ctx.newPage();
    p.on("pageerror", (e) => errors.push(String(e)));
    check(`${scheme} ${width}: signed in`, (await login(p, base, who.email, who.password)).status === 200);
    return p;
  };
  for (const scheme of ["light", "dark"]) for (const width of [1366, 390, 320]) {
    const tag = (s) => `${scheme} ${width} ${s}`;
    if (!invented) {
    const p = await open(width, scheme, { email, password });
    await p.goto(base + "/heart"); await settle(p);
    const size = await p.evaluate(() => [document.documentElement.scrollHeight, window.innerHeight]);
    lengths[`heart ${width} ${scheme}`] = +(size[0] / size[1]).toFixed(1);
    if (width === 390) check(tag("Heart: at most 4 screens before anything is opened"), size[0] <= 4 * size[1], size);
    check(tag("Heart: 112 in the page itself, not in a disclosure"), await p.locator('main a[href="tel:112"]:visible').count() >= 1);
    check(tag("Heart: at most two charts"), await p.locator("main .recharts-wrapper").count() <= 2);
    await look(p, tag("Heart")); await shot(p, `${scheme}-${width}-heart`);
    for (const name of ["Blood fats", "Blood sugar", "Published methods and what they need"]) await p.getByRole("button", { name }).click();
    await settle(p); await look(p, tag("Heart, all opened"));

    await p.goto(base + "/care-plan"); await settle(p);
    const heads = await p.locator("main h2").allTextContents();
    check(tag("Care Plan: appointment and questions first"), heads[0] === "Next appointment" && heads[1] === "Questions for your doctor", heads);
    await look(p, tag("Care Plan")); await shot(p, `${scheme}-${width}-care-plan`);
    const title = `Invented check ${scheme} ${width}`;
    await p.getByRole("button", { name: "Add an entry" }).click();
    await p.getByLabel("Title").fill(title);
    await p.getByLabel("Date and time").fill("2028-03-01T10:00");
    await p.getByRole("button", { name: "Add", exact: true }).click();
    await p.getByText("Added.").waitFor();
    // the same by keyboard: cancel is asked for, undone, then the entry is edited and deleted
    const press = async (name) => { const x = p.getByRole("button", { name, exact: true }); await x.focus(); await p.keyboard.press("Enter"); };
    await press(`Cancel it: ${title}`);
    check(tag("Care Plan: cancel asks first, focus on the answer"), await p.getByRole("button", { name: "Yes, cancel it" }).evaluate((e) => e === document.activeElement));
    await look(p, tag("Care Plan, cancel step"));
    await p.keyboard.press("Enter");
    await p.getByText(`Cancelled: ${title}`).waitFor();
    await press("Undo");
    await p.getByText(`Planned again: ${title}`).waitFor();
    await press(`Edit: ${title}`);
    await look(p, tag("Care Plan, edit"));
    await p.keyboard.press("Escape");
    check(tag("Care Plan: focus back on Edit"), await p.getByRole("button", { name: `Edit: ${title}` }).evaluate((e) => e === document.activeElement));
    await press(`Delete: ${title}`);
    await p.keyboard.press("Enter");
    await p.getByText("Deleted.").waitFor();

    await p.goto(base + "/programs"); await settle(p);
    check(tag("Programs: locked with a reason"), await p.getByRole("heading", { name: "Preventive Programs is switched off" }).isVisible());
    check(tag("Programs: no study part without a participation"), await p.getByText("Your study participation").count() === 0);
    await look(p, tag("Programs")); await shot(p, `${scheme}-${width}-programs`);
    await p.context().close();
    }

    if (invented) {
      const q = await open(width, scheme, invented);
      await q.goto(base + "/programs"); await settle(q);
      check(tag("Study: own participation"), await q.getByText("You are taking part, since", { exact: false }).isVisible());
      check(tag("Study: no contact set is said"), await q.getByText("No contact is set on this server.").count() + Number(!!process.env.CONTACT_SET) >= 1);
      await look(q, tag("Study")); await shot(q, `${scheme}-${width}-study`);
      await q.getByRole("button", { name: "End participation" }).click();
      await look(q, tag("Study, confirm step"));
      await q.getByRole("button", { name: "Keep taking part" }).click();
      if (scheme === "dark" && width === 320) {          // last: it cannot be taken back
        let steps = 0;
        for (const name of ["End participation", "Yes, end participation"]) { await q.getByRole("button", { name }).click(); steps++; }
        await q.getByText("You left the pilot.", { exact: false }).waitFor();
        await q.getByText("You ended it.", { exact: false }).waitFor();
        check("Study: ended in two steps, no reason asked", steps === 2 && await q.getByRole("button", { name: "End participation" }).count() === 0);
        await look(q, tag("Study, ended")); await shot(q, `${scheme}-${width}-study-ended`);
      }
      await q.context().close();
    }
  }
  check("no script error", errors.length === 0, errors);
  await b.close();
  const failed = checks.filter((c) => !c.ok);
  console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, lengths, notRun, failed }, null, 1));
  process.exit(failed.length ? 1 : 0);
})().catch((e) => { console.log(JSON.stringify({ checks: checks.filter((c) => !c.ok) }, null, 1)); console.error(String(e)); process.exit(2); });
