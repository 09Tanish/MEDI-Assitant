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
      } else if (b.kind === "sources") {
        container.appendChild(el("p", { class: "small fw-semibold mb-1", text: "Sources" }));
        const ul = el("ul", { class: "small" });
        (b.items || []).forEach((i) => {
          const u = safeUrl(i.url);
          const label = i.name || i.title || i.url || "";
          ul.appendChild(el("li", {}, [u ? el("a", { href: u, target: "_blank", rel: "noopener noreferrer", text: label }) : label]));
        });
        container.appendChild(ul);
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
    const banner = $("banner");
    banner.textContent = data.emergency_banner || "";
    show("banner", !!data.emergency_banner);
    const notes = $("notes");
    notes.replaceChildren();
    [...(data.topic_notices || []), ...(data.evidence_notes || [])].forEach((n) => notes.appendChild(el("li", { text: n })));
    show("notes", notes.children.length > 0);

    if (data.status === "emergency" || data.status === "refused") {
      show("safety", true); show("answer", false); show("citationsTitle", false);
      safety.className = data.status === "emergency" ? "card border-danger mb-3 p-3" : "card mb-3 p-3";
      renderBlocks(safety, data.response || {});
      return;
    }
    show("safety", false); show("answer", true);
    const sentences = (data.answer && data.answer.sentences) || [];
    const p = el("p", { class: "mb-0 quoted" });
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
      // Provenance only: retrieval similarity is never shown as confidence.
      const where = [c.organization, c.publication_date && ("dated " + c.publication_date), c.section,
        c.page ? "page " + c.page : null,
        (c.geography || []).length ? "geography: " + c.geography.join(", ") : null,
        (c.population || []).length ? "population: " + c.population.join(", ") : null,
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

  async function openTopic(id, btn) {
    document.querySelectorAll("#topicList .active").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    const box = $("topicDetail");
    box.replaceChildren(el("p", { text: "Loading…" }));
    try {
      const t = await call("GET", "/knowledge/topics/" + encodeURIComponent(id));
      box.replaceChildren();
      box.className = "topic-detail";
      box.appendChild(el("h3", { class: "h6", text: t.name }));
      if (t.applicability_note) box.appendChild(el("p", { class: "small text-muted", text: t.applicability_note }));
      const c = t.counts || {};
      box.appendChild(el("p", { class: "small", text: "Coverage of " + ((c.complete || 0) + (c.partial || 0) + (c.missing || 0)) +
        " topics: " + (c.complete || 0) + " covered, " + (c.partial || 0) + " partly covered, " + (c.missing || 0) + " missing." }));
      const dl = el("ul", { class: "small dims" });
      Object.entries(t.dimensions || {}).forEach(([k, v]) => {
        dl.appendChild(el("li", { class: "dim-" + v.status }, [el("span", { class: "badge me-1 " +
          (v.status === "complete" ? "text-bg-success" : v.status === "partial" ? "text-bg-warning" : "text-bg-secondary"),
          text: v.status }), k.replace(/_/g, " ")]));
      });
      box.appendChild(el("details", {}, [el("summary", { class: "small", text: "What the sources cover" }), dl]));
      box.appendChild(el("p", { class: "small text-muted", text: t.missing_note }));
      if (!(t.sources || []).length) {
        box.appendChild(el("p", { class: "alert alert-secondary small", text: "No source for this condition is available in this deployment." }));
        return;
      }
      const ol = el("ol", { class: "small topic-sources" });
      t.sources.forEach((src) => {
        const u = safeUrl(src.source_url);
        const facts = [src.organization, src.publication_date && ("dated " + src.publication_date),
          src.retrieval_date && ("retrieved " + src.retrieval_date),
          (src.geography || []).length ? "geography: " + src.geography.join(", ") : null,
          (src.population || []).length ? "population: " + src.population.join(", ") : null,
          src.review_status === "approved" ? "reviewer-approved" : "NOT reviewed (development only)"].filter(Boolean).join(" · ");
        const li = el("li", {}, [u ? el("a", { href: u, target: "_blank", rel: "noopener noreferrer", text: src.title }) : src.title,
          el("div", { class: "text-muted", text: facts })]);
        (src.limitations || []).forEach((l) => li.appendChild(el("div", { class: "text-muted fst-italic", text: "Limitation: " + l })));
        ol.appendChild(li);
      });
      box.appendChild(ol);
    } catch (e) {
      box.replaceChildren(el("p", { text: "Topic unavailable: " + e.message }));
    }
  }

  async function loadTopics() {
    const list = $("topicList");
    try {
      const data = await call("GET", "/knowledge/topics");
      list.replaceChildren();
      (data.categories || []).forEach((cat) => {
        list.appendChild(el("p", { class: "small fw-semibold mt-2 mb-1 text-capitalize", text: cat.category.replace(/_/g, " ") }));
        cat.conditions.forEach((c) => {
          const b = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary topic-btn" + (c.sources ? "" : " no-sources"),
            text: c.name + " (" + c.sources + ")" });
          b.addEventListener("click", () => openTopic(c.condition_id, b));
          list.appendChild(b);
        });
      });
    } catch (e) {
      list.textContent = "Topics unavailable.";
    }
  }

  async function start() {
    $("askForm").addEventListener("submit", ask);
    loadTopics();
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
