/* /risks page: signed-in check, then mounts the reusable Health Risk Insights component. */
(function () {
  "use strict";
  async function fetchJson(path) {
    const res = await fetch("/api/v1" + path, { headers: { Accept: "application/json" }, credentials: "same-origin" });
    let data = {};
    try { data = await res.json(); } catch (e) { data = {}; }
    if (!res.ok) { const err = new Error(data.message || "Request failed"); err.status = res.status; throw err; }
    return data;
  }
  (async function start() {
    const me = await fetchJson("/auth/me");
    if (!me.signed_in) { document.getElementById("signedOut").classList.remove("d-none"); return; }
    await window.PreventVitalRisks.mount(document.getElementById("riskInsights"), { fetchJson });
  })();
})();
