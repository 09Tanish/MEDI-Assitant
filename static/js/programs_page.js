/* /programs page: session-aware API helper with CSRF for writes, then mounts the reusable Programs component. */
(function () {
  "use strict";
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
      err.status = res.status; err.code = data.code;
      throw err;
    }
    return data;
  }
  (async function start() {
    const me = await call("GET", "/auth/me");
    await window.PreventVitalPrograms.mount(document.getElementById("programs"), { api: call, signedIn: me.signed_in });
  })();
})();
