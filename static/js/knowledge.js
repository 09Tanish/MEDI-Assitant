/* Grounded Q&A demo. All text is written with textContent (no HTML injection); links are http(s) only. */
(function () {
  "use strict";
  const API = "/api/v1";
  let csrf = null;
  const $ = (id) => document.getElementById(id);
  const el = (tag, props, children) => {
    const node = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (k === "text") node.textContent = v;
      else if (k === "class") node.className = v;
      else if (k === "onclick") node.addEventListener("click", v);
      else node.setAttribute(k, v);
    });
    (children || []).forEach((c) => node.appendChild(typeof c === "string" ? document.createTextNode(c) : c));
    return node;
  };
  const show = (id, on) => $(id).classList.toggle("d-none", !on);
  const safeUrl = (u) => (typeof u === "string" && /^https?:\/\//i.test(u) ? u : null);

  function alertMsg(text, kind) {
    const a = $("alert");
    a.className = "alert alert-" + (kind || "danger") + (text ? "" : " d-none");
    a.textContent = text || "";
  }

  async function call(method, path, body) {
    if (!csrf && method !== "GET") csrf = (await call("GET", "/auth/csrf")).csrf_token;
    const opts = { method, headers: { Accept: "application/json" }, credentials: "same-origin" };
    if (method !== "GET") {
      opts.headers["X-CSRF-Token"] = csrf;
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body || {});
    }
    const res = await fetch(API + path, opts);
    let data = {};
    try { data = await res.json(); } catch (e) { data = {}; }
    if (!res.ok) {
      const err = new Error(data.error || ("Request failed (" + res.status + ")"));
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function renderBlocks(container, resp) {
    // MediBot-format response (emergency or safety refusal)
    if (resp.title) container.appendChild(el("h2", { class: "h6", text: resp.title }));
    (resp.blocks || []).forEach((b) => {
      if (b.kind === "paragraph") container.appendChild(el("p", { text: b.text }));
      else if (b.kind === "warning") container.appendChild(el("div", { class: "alert alert-" + (b.level === "danger" ? "danger" : "info"), text: b.text }));
      else if (b.kind === "list") {
        if (b.title) container.appendChild(el("p", { class: "fw-semibold mb-1", text: b.title }));
        const list = el(b.ordered ? "ol" : "ul");
        (b.items || []).forEach((i) => list.appendChild(el("li", { text: i })));
        container.appendChild(list);
      }
    });
  }

  async function openSource(chunkId) {
    $("sourceTitle").textContent = "Loading…";
    const body = $("sourceBody");
    body.replaceChildren();
    const modal = bootstrap.Modal.getOrCreateInstance($("sourceModal"));
    modal.show();
    try {
      const data = await call("GET", "/knowledge/chunks/" + encodeURIComponent(chunkId));
      const src = data.source;
      $("sourceTitle").textContent = src.title;
      const facts = [src.organization, src.publication_date && ("published " + src.publication_date),
        src.guideline_version && ("version " + src.guideline_version), "document v" + src.version,
        data.chunk.section && ("section: " + data.chunk.section), data.chunk.page && ("page " + data.chunk.page),
        "review status: " + src.review_status].filter(Boolean).join(" · ");
      body.appendChild(el("p", { class: "small text-muted", text: facts }));
      body.appendChild(el("blockquote", { class: "source-excerpt", text: data.chunk.text }));
      const url = safeUrl(src.source_url);
      if (url) body.appendChild(el("p", {}, [el("a", { href: url, target: "_blank", rel: "noopener noreferrer", text: "Open the original source" })]));
      if (src.cited_sources && src.cited_sources.length) {
        body.appendChild(el("p", { class: "small mb-1", text: "This summary cites:" }));
        const ul = el("ul", { class: "small" });
        src.cited_sources.forEach((c) => {
          const u = safeUrl(c.url);
          ul.appendChild(el("li", {}, [u ? el("a", { href: u, target: "_blank", rel: "noopener noreferrer", text: c.title }) : c.title]));
        });
        body.appendChild(ul);
      }
      body.appendChild(el("p", { class: "small text-muted", text: "License: " + src.license }));
    } catch (e) {
      $("sourceTitle").textContent = "Source unavailable";
      body.appendChild(el("p", { text: e.message }));
    }
  }

  function render(data) {
    show("result", true);
    show("notice", !!data.unreviewed);
    $("notice").textContent = data.notice || "";
    const safety = $("safety");
    safety.replaceChildren();
    const answerBody = $("answerBody");
    answerBody.replaceChildren();
    $("citations").replaceChildren();
    $("meta").textContent = "";

    if (data.status === "emergency" || data.status === "refused") {
      show("safety", true); show("answer", false); show("citationsTitle", false);
      safety.className = data.status === "emergency" ? "card border-danger mb-3 p-3" : "card mb-3 p-3";
      renderBlocks(safety, data.response || {});
      return;
    }
    show("safety", false); show("answer", true);
    const sentences = (data.answer && data.answer.sentences) || [];
    const p = el("p", { class: "mb-0" });
    sentences.forEach((s, i) => {
      if (i) p.appendChild(document.createTextNode(" "));
      p.appendChild(document.createTextNode(s.text));
      (s.citations || []).forEach((n) => {
        const c = (data.citations || []).find((x) => x.n === n);
        p.appendChild(el("button", { type: "button", class: "cite", title: c ? c.title : "", "aria-label": "Source " + n,
          text: "[" + n + "]", onclick: () => c && openSource(c.chunk_id) }));
      });
    });
    answerBody.appendChild(p);
    if (data.status === "insufficient_evidence") answerBody.parentElement.className = "card mb-3 border-secondary insufficient";
    else answerBody.parentElement.className = "card mb-3";

    show("citationsTitle", (data.citations || []).length > 0);
    (data.citations || []).forEach((c) => {
      const where = [c.organization, c.section, c.page ? "page " + c.page : null,
        c.review_status === "approved" ? "reviewer-approved" : "NOT reviewed (development only)"].filter(Boolean).join(" · ");
      $("citations").appendChild(el("li", { value: String(c.n) }, [
        el("button", { type: "button", class: "btn btn-link p-0 align-baseline", text: c.title, onclick: () => openSource(c.chunk_id) }),
        el("div", { class: "small text-muted", text: where }),
      ]));
    });
    const r = data.retrieval || {}, g = data.generation || {};
    $("meta").textContent = [r.mode && ("retrieval: " + r.mode), r.embedding_model && ("embeddings: " + r.embedding_model),
      g.mode && ("answer: " + g.mode), r.semantic_available === false ? "semantic search unavailable (keyword only)" : null,
      data.disclaimer].filter(Boolean).join(" · ");
  }

  async function ask(ev) {
    ev.preventDefault();
    const q = $("question").value.trim();
    if (!q) return;
    alertMsg("");
    $("askBtn").disabled = true;
    try {
      render(await call("POST", "/knowledge/ask", { question: q }));
    } catch (e) {
      show("result", false);
      alertMsg(e.message + (e.status === 503 ? "" : ""), e.status === 429 ? "warning" : "danger");
    } finally {
      $("askBtn").disabled = false;
    }
  }

  async function start() {
    $("askForm").addEventListener("submit", ask);
    try {
      const h = await call("GET", "/knowledge/health");
      const d = h.documents || {};
      $("status").textContent = (h.ready ? "Ready" : "Not ready") + " · " + (d.approved || 0) + " reviewed source(s)" +
        (h.unreviewed_allowed ? " · development mode: " + (d.pending_review || 0) + " unreviewed source(s) usable, answers labelled" : "") +
        (h.semantic_model ? "" : " · keyword-style embeddings (no semantic model)");
    } catch (e) {
      $("status").textContent = "Knowledge service status unavailable.";
    }
  }
  start();
})();
