/* Shared session-aware API helper with CSRF (Phase 9B pages). window.PVApi.call(method, path, body) */
(function (global) {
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
      err.status = res.status; err.code = data.code; err.fields = data.fields;
      throw err;
    }
    return data;
  }
  function el(tag, props, children) {
    const n = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (v === null || v === undefined || v === false) return;
      if (k === "text") n.textContent = v; else if (k === "class") n.className = v; else n.setAttribute(k, v);
    });
    (children || []).forEach((c) => c && n.appendChild(typeof c === "string" ? document.createTextNode(c) : c));
    return n;
  }
  const clear = (n) => { while (n.firstChild) n.removeChild(n.firstChild); return n; };
  const human = (s) => String(s).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  global.PVApi = { call, el, clear, human, resetCsrf: () => { csrf = null; } };
})(window);
