/* Knowledge admin dashboard. Text is set with textContent only; links are http(s) only.
   Server-side role checks are authoritative; this page only hides controls a role cannot use. */
(function () {
  "use strict";
  const API = "/api/v1";
  let csrf = null;
  let roles = [];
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
  const safeUrl = (u) => (typeof u === "string" && /^https?:\/\//i.test(u) ? u : null);
  const panel = () => $("panel");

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

  function table(headers, rows) {
    const t = el("table", { class: "table table-sm small align-top" });
    t.appendChild(el("thead", {}, [el("tr", {}, headers.map((h) => el("th", { scope: "col", text: h })))]));
    const tb = el("tbody");
    rows.forEach((r) => tb.appendChild(el("tr", {}, r.map((c) => el("td", {}, [c == null ? "" : (c instanceof Node ? c : String(c))])))));
    t.appendChild(tb);
    return el("div", { class: "table-responsive" }, [t]);
  }
  const kv = (obj) => table(["", "count"], Object.entries(obj || {}).map(([k, v]) => [k, v]));

  const tabs = {
    async status() {
      const d = await call("GET", "/admin/knowledge/corpus");
      const h = d.health || {};
      const p = panel();
      p.appendChild(el("p", { text: "Sources in register: " + d.sources_total + " · corpus files: " + d.corpus_files }));
      p.appendChild(el("p", { class: "small", text: "Index: " + (h.ready ? "ready" : "not ready") + " · embedding model: " +
        (h.semantic_model ? h.embedding_model : "none (keyword retrieval only)") + " · vector store: " +
        (h.vector_store_ok ? "ok" : "unavailable") + " · documents approved " + ((h.documents || {}).approved || 0) +
        ", pending review " + ((h.documents || {}).pending_review || 0) }));
      const row = el("div", { class: "row" });
      [["Acquisition", d.sources_by_acquisition_status], ["Licensing", d.sources_by_licensing_status],
        ["Category", d.sources_by_category]].forEach(([t, o]) => row.appendChild(el("div", { class: "col-md-4" }, [el("h2", { class: "h6", text: t }), kv(o)])));
      p.appendChild(row);
      const rest = Object.fromEntries(Object.entries(d).filter(([k, v]) => typeof v === "number" && !["sources_total", "corpus_files"].includes(k)));
      if (Object.keys(rest).length) p.appendChild(kv(rest));
      if (roles.includes("admin")) {
        p.appendChild(el("button", { class: "btn btn-sm btn-outline-primary", type: "button", text: "Import shipped corpus (incremental)",
          onclick: async (ev) => {
            ev.target.disabled = true;
            try {
              const r = await call("POST", "/admin/knowledge/corpus/import", {});
              alertMsg("Import finished: " + JSON.stringify(r.result), "success");
            } catch (e) { alertMsg(e.message); } finally { ev.target.disabled = false; }
          } }));
      }
    },
    async register() {
      const d = await call("GET", "/admin/knowledge/register");
      const rows = (d.sources || []).map((s) => {
        const u = safeUrl(s.url);
        return [s.source_id, u ? el("a", { href: u, target: "_blank", rel: "noopener noreferrer", text: s.title }) : s.title,
          s.organization, s.category, s.acquisition_status, s.licensing_status, s.publication_date || "", s.retrieval_date || ""];
      });
      panel().appendChild(el("p", { class: "small text-muted", text: rows.length + " source(s). Provenance and licence status only; review decisions are recorded per document version." }));
      panel().appendChild(table(["id", "title", "organization", "category", "acquisition", "licence", "published", "retrieved"], rows));
    },
    async coverage() {
      const d = await call("GET", "/admin/knowledge/coverage");
      const rows = Object.entries(d.profile_counts || {}).map(([k, c]) => [k, c.complete, c.partial, c.missing]);
      panel().appendChild(el("p", { class: "small text-muted", text: "Missing means no acquired source section; nothing is generated to fill it." }));
      panel().appendChild(table(["condition", "complete", "partial", "missing"], rows));
    },
    async review() {
      const p = panel();
      const docs = await call("GET", "/admin/knowledge/documents?review_status=pending_review");
      p.appendChild(el("h2", { class: "h6", text: "Documents pending review: " + docs.count }));
      p.appendChild(table(["document", "version", "organization", "chunks"],
        (docs.documents || []).slice(0, 200).map((x) => [x.title + " (" + x.doc_key + ")", x.version, x.organization, x.chunk_count])));
      const cl = await call("GET", "/admin/knowledge/claims?claim_type=emergency_action");
      p.appendChild(el("h2", { class: "h6 mt-3", text: "Cardiac arrest pathway statements" }));
      const isClin = roles.includes("clinician");
      p.appendChild(table(["statement", "source", "verified in source", "status", ""], (cl.claims || []).map((c) => {
        const act = isClin ? el("span", {}, ["approved", "rejected"].map((dec) => el("button", {
          type: "button", class: "btn btn-sm btn-outline-secondary me-1", text: dec === "approved" ? "Approve" : "Reject",
          onclick: async () => {
            const name = window.prompt("Reviewer name and qualification");
            if (!name) return;
            try {
              await call("POST", "/admin/knowledge/claims/" + encodeURIComponent(c.claim_key) + "/review",
                { decision: dec, reviewer_name: name, statement_sha: c.statement_sha });
              alertMsg("Recorded.", "success"); open("review");
            } catch (e) { alertMsg(e.message); }
          } }))) : "clinician only";
        return [c.statement, c.source_id + " · " + (c.location || ""), c.verified_in_source ? "yes" : "NO", c.review_status, act];
      })));
    },
    async issues() {
      const p = panel();
      const [errs, dup, gaps] = await Promise.all([call("GET", "/admin/knowledge/errors"),
        call("GET", "/admin/knowledge/duplicates"), call("GET", "/admin/knowledge/gaps")]);
      p.appendChild(el("h2", { class: "h6", text: "Ingestion errors" }));
      p.appendChild(table(["stage", "source", "code", "message", "when"], (errs.errors || []).map((e) => [e.stage, e.source_id, e.error_code, e.message, e.occurred_at])));
      p.appendChild(el("h2", { class: "h6", text: "Possible duplicates" }));
      p.appendChild(el("p", { class: "small text-muted", text: (dup.count || 0) + " group(s). " + (dup.note || "") }));
      p.appendChild(table(["text hash", "documents (section)"], (dup.duplicate_groups || []).map((x) => [x.text_sha.slice(0, 12),
        (x.chunks || []).map((c) => c.doc_key + (c.section ? " (" + c.section + ")" : "")).join("; ")])));
      p.appendChild(el("h2", { class: "h6", text: "Blocked or failed sources" }));
      p.appendChild(table(["source", "status", "licence", "reason"], (gaps.blocked_or_failed_sources || []).map((b) => [b.title, b.status, b.licensing_status, b.reason])));
      p.appendChild(el("h2", { class: "h6", text: "Requested topics not acquired" }));
      const rna = gaps.requested_not_acquired || {};
      p.appendChild(table(["topic", "note"], (Array.isArray(rna) ? rna.map((x) => [x.topic || x.name || "", x.reason || x.note || ""]) : Object.entries(rna))));
    },
    async evaluation() {
      const d = await call("GET", "/admin/knowledge/evaluation");
      if (!d.available) { panel().appendChild(el("p", { text: "No committed evaluation results." })); return; }
      panel().appendChild(el("pre", { class: "small eval-json", text: JSON.stringify(d.results.summary || d.results, null, 2) }));
    },
    async submit() {
      const p = panel();
      if (!roles.includes("admin")) { p.appendChild(el("p", { text: "Only administrators can submit sources." })); return; }
      p.appendChild(el("p", { class: "small text-muted", text: "A submitted URL is checked against the fetch allowlist and private-network rules but is NOT fetched. Its licence must be verified and a manifest entry reviewed before acquisition." }));
      const f = el("form", { class: "row g-2" });
      [["url", "URL"], ["title", "Title"], ["organization", "Organization"], ["category", "Category (e.g. cardiovascular)"]].forEach(([n, l]) => {
        f.appendChild(el("div", { class: "col-md-6" }, [el("label", { class: "form-label small", for: "f_" + n, text: l }), el("input", { class: "form-control form-control-sm", id: "f_" + n, name: n, required: "required" })]));
      });
      f.appendChild(el("div", { class: "col-12" }, [el("button", { class: "btn btn-sm btn-primary", type: "submit", text: "Record candidate" })]));
      f.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const body = Object.fromEntries(new FormData(f).entries());
        try { const r = await call("POST", "/admin/knowledge/source-candidates", body); alertMsg(r.note + " (" + r.source_id + ")", "success"); }
        catch (e) { alertMsg(e.message); }
      });
      p.appendChild(f);
    },
  };

  async function open(name) {
    document.querySelectorAll("#tabs .nav-link").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
    panel().replaceChildren();
    try { await tabs[name](); } catch (e) { panel().appendChild(el("p", { class: "text-danger", text: e.message })); }
  }

  async function start() {
    document.querySelectorAll("#tabs .nav-link").forEach((b) => b.addEventListener("click", () => { alertMsg(""); open(b.dataset.tab); }));
    try {
      const me = await call("GET", "/auth/me");
      if (!me.signed_in || !me.user) {
        alertMsg("Sign in as an administrator or clinician to use this page.", "warning");
        return;
      }
      roles = me.user.roles || [];
      $("who").textContent = "Signed in with role(s): " + (roles.join(", ") || "none");
      if (!roles.includes("admin") && !roles.includes("clinician")) {
        alertMsg("This page is for administrators and clinicians.", "warning");
        return;
      }
      open("status");
    } catch (e) {
      alertMsg(e.status === 401 ? "Sign in as an administrator or clinician to use this page." : e.message, "warning");
    }
  }
  start();
})();
