/* /health-profile page (PR 9): session-aware API helper with CSRF, sign-in, then the reusable components. */
(function () {
  "use strict";
  const H = window.PreventVitalHealth;
  const $ = (id) => document.getElementById(id);
  let csrf = null;
  async function call(method, path, body) {
    const opts = { method, headers: { Accept: "application/json" }, credentials: "same-origin" };
    if (method !== "GET") {
      if (!csrf) csrf = (await call("GET", "/auth/csrf")).csrf_token;
      opts.headers["X-CSRF-Token"] = csrf;
      if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    }
    const res = await fetch("/api/v1" + path, opts);
    let data = {};
    try { data = await res.json(); } catch (e) { data = {}; }
    if (data.csrf_token) csrf = data.csrf_token;
    if (!res.ok) {
      const err = new Error(data.error || data.message || "Request failed");
      err.status = res.status; err.code = data.code; err.fields = data.fields;
      throw err;
    }
    return data;
  }
  function notify(msg, kind) {
    const a = $("alert");
    a.className = "alert alert-" + (kind || "info");
    a.textContent = msg;
  }
  const ctx = { api: call, notify, catalogue: null, emergency: (r) => H.emergencyCard($("emergencyCard"), r), refresh: null };

  async function refresh() {
    const granted = await H.privacy($("privacy"), ctx);
    const tracking = granted.has("health_data_storage") && granted.has("health_tracking");
    const history = granted.has("health_data_storage") && granted.has("medical_history_storage");
    document.querySelectorAll("[data-needs]").forEach((n) => {
      const on = n.dataset.needs === "tracking" ? tracking : history;
      n.classList.toggle("d-none", !on);
    });
    const jobs = [];
    if (tracking) {
      jobs.push(H.completeness($("completeness"), ctx), H.measurements($("measurements"), ctx), H.calculations($("calculations"), ctx),
        H.goals($("goals"), ctx), H.readiness($("readiness"), ctx));
      if (!$("bpForm")) {   // entry forms are drawn once, so a refresh keeps what the user is typing
        H.bloodPressure($("bpEntry"), ctx);
        H.measurement($("otherEntry"), ctx);
      }
      jobs.push(H.trend($("trends"), ctx), H.lifestyle($("sleep"), ctx, { domain: "sleep", title: "Sleep" }),
        H.lifestyle($("activity"), ctx, { domain: "physical_activity", title: "Physical activity" }),
        H.lifestyle($("lifestyle"), ctx));
    }
    if (history) jobs.push(H.medicalHistory($("medicalHistory"), ctx), H.familyHistory($("familyHistory"), ctx));
    await Promise.all(jobs);
  }
  ctx.refresh = refresh;

  async function start() {
    ctx.catalogue = await call("GET", "/health/catalogue");
    const me = await call("GET", "/auth/me");
    if (!me.signed_in) { $("authSection").classList.remove("d-none"); $("profile").classList.add("d-none"); return; }
    $("authSection").classList.add("d-none");
    $("profile").classList.remove("d-none");
    $("whoami").textContent = "Signed in as " + (me.user && me.user.email ? me.user.email : "you");
    await refresh();
  }

  $("authForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const r = await call("POST", "/auth/login", { email: $("email").value, password: $("password").value });
      if (r.second_factor) { location.href = "/overview"; return; }   // staff: the second sign-in step is there
      notify("Signed in.", "success");
      await start();
    } catch (e) { notify(e.message, "danger"); }
  });
  $("logoutBtn").addEventListener("click", async () => { await call("POST", "/auth/logout", {}); csrf = null; location.reload(); });
  start().catch((e) => notify(e.message, "danger"));
})();
