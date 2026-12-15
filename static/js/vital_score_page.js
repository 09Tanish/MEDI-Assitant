/* /vital-score page: signs-in check, then mounts the reusable component. */
(function () {
  "use strict";
  async function fetchJson(path) {
    const res = await fetch("/api/v1" + path, { headers: { Accept: "application/json" }, credentials: "same-origin" });
    let data = {};
    try { data = await res.json(); } catch (e) { data = {}; }
    if (!res.ok) { const err = new Error(data.message || "Request failed"); err.status = res.status; err.data = data; throw err; }
    return data;
  }
  async function start() {
    const me = await fetchJson("/auth/me");
    const box = document.getElementById("vitalScore");
    if (!me.signed_in) {
      document.getElementById("signedOut").classList.remove("d-none");
      box.replaceChildren();
      return;
    }
    await window.PreventVitalScore.mount(box, { fetchJson });
  }
  start();
})();
