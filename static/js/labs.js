/* Minimal lab-report review flow. All text is written with textContent (no HTML injection). */
(function () {
  "use strict";
  const API = "/api/v1";
  let csrf = null;
  let catalogue = [];
  let current = null; // report id under review

  const $ = (id) => document.getElementById(id);
  const el = (tag, props, children) => {
    const node = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (k === "text") node.textContent = v;
      else if (k === "class") node.className = v;
      else node.setAttribute(k, v);
    });
    (children || []).forEach((c) => node.appendChild(c));
    return node;
  };
  const show = (id, on) => $(id).classList.toggle("d-none", !on);

  function alertMsg(text, kind) {
    const a = $("alert");
    a.className = "alert alert-" + (kind || "danger");
    a.textContent = text;
    if (!text) a.classList.add("d-none");
  }

  async function call(method, path, body, isForm) {
    if (!csrf && method !== "GET") await refreshCsrf();
    const opts = { method, headers: { Accept: "application/json" }, credentials: "same-origin" };
    if (method !== "GET") opts.headers["X-CSRF-Token"] = csrf;
    if (body && isForm) opts.body = body;
    else if (body) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    const res = await fetch(API + path, opts);
    let data = {};
    try { data = await res.json(); } catch (e) { data = {}; }
    if (data.csrf_token) csrf = data.csrf_token;
    if (!res.ok) {
      const err = new Error(data.error || data.message || ("Request failed (" + res.status + ")"));
      err.status = res.status; err.data = data;
      throw err;
    }
    return data;
  }
  async function refreshCsrf() { csrf = (await call("GET", "/auth/csrf")).csrf_token; }

  // ------------------------------------------------------------ start / auth
  async function start() {
    alertMsg("");
    await refreshCsrf();
    const me = await call("GET", "/auth/me");
    show("authSection", !me.signed_in);
    if (!me.signed_in) { show("consentSection", false); show("labsSection", false); return; }
    $("whoami").textContent = "Signed in as " + me.user.email;
    const consents = await call("GET", "/me/consents");
    const needed = ["health_data_storage", "lab_report_processing"].filter((p) => !consents.status[p].granted);
    if (needed.length) { await renderConsent(needed); return; }
    show("consentSection", false);
    show("labsSection", true);
    catalogue = (await call("GET", "/labs/catalogue")).tests;
    await Promise.all([loadReports(), loadHistory()]);
  }

  $("authForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const mode = ev.submitter && ev.submitter.dataset.mode === "register" ? "register" : "login";
    try {
      await call("POST", "/auth/" + mode, { email: $("email").value, password: $("password").value });
      $("password").value = "";
      await start();
    } catch (e) { alertMsg(e.message); }
  });
  $("logoutBtn").addEventListener("click", async () => { await call("POST", "/auth/logout", {}); current = null; start(); });

  // ----------------------------------------------------------------- consent
  async function renderConsent(needed) {
    const purposes = (await call("GET", "/consents/purposes")).purposes;
    const list = $("consentList");
    list.replaceChildren();
    purposes.filter((p) => needed.includes(p.purpose)).forEach((p) => {
      const id = "consent_" + p.purpose;
      const box = el("input", { type: "checkbox", class: "form-check-input", id });
      box.dataset.purpose = p.purpose; box.dataset.version = p.notice_version;
      list.appendChild(el("div", { class: "form-check mb-2" }, [
        box,
        el("label", { class: "form-check-label", for: id }, [
          el("strong", { text: p.title }), el("div", { class: "small text-muted", text: p.notice }),
        ]),
      ]));
    });
    show("consentSection", true); show("labsSection", false);
  }
  $("consentBtn").addEventListener("click", async () => {
    const boxes = Array.from(document.querySelectorAll("#consentList input:checked"));
    // health_data_storage must be granted before lab_report_processing (it is listed first).
    try {
      for (const b of boxes) {
        await call("POST", "/me/consents", { purpose: b.dataset.purpose, notice_version: b.dataset.version, granted: true });
      }
      await start();
    } catch (e) { alertMsg(e.message); }
  });

  // ------------------------------------------------------------------ upload
  $("uploadForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const file = $("fileInput").files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    alertMsg("Uploading and reading the report…", "info");
    try {
      const data = await call("POST", "/labs/reports", form, true);
      $("fileInput").value = "";
      if (data.report.status === "failed") alertMsg(data.report.error_message || "The report could not be read.", "warning");
      else alertMsg(data.notices.includes("duplicate_upload") ? "You already uploaded this file before." : "", "info");
      await loadReports();
      if (data.report.status === "review_required") openReport(data.report.id);
    } catch (e) { alertMsg(e.message); }
  });

  async function loadReports() {
    const reports = (await call("GET", "/labs/reports")).reports;
    const list = $("reportList");
    list.replaceChildren();
    $("reportEmpty").classList.toggle("d-none", reports.length > 0);
    reports.forEach((r) => {
      const btn = el("button", { class: "btn btn-sm btn-link", text: "Open" });
      btn.addEventListener("click", () => openReport(r.id));
      list.appendChild(el("li", { class: "list-group-item d-flex justify-content-between align-items-center" }, [
        el("span", { text: (r.original_filename || "report") + " — " + r.status.replace("_", " ") +
          (r.sample_date ? " — sample " + r.sample_date : "") + " — " + r.observation_count + " result(s)" }),
        btn,
      ]));
    });
  }

  // ------------------------------------------------------------------ review
  function warnList(items) {
    return el("ul", { class: "warn-list" }, items.map((w) =>
      el("li", { class: w.blocking ? "blocking" : "", text: w.message })));
  }

  async function openReport(id) {
    current = id;
    const [{ report }, obsData] = await Promise.all([
      call("GET", "/labs/reports/" + id), call("GET", "/labs/reports/" + id + "/observations")]);
    show("reviewCard", true);
    const editable = report.status === "review_required";
    $("reviewTitle").textContent = "Review: " + (report.original_filename || "report") + " (" + report.status.replace("_", " ") + ")";
    $("sourceLink").href = API + "/labs/reports/" + id + "/file";
    const meta = report.metadata ? report.metadata.effective : {};
    $("reportMeta").textContent = [
      meta.lab_name && "Laboratory: " + meta.lab_name, meta.patient_name && "Name on report: " + meta.patient_name,
      meta.patient_age != null && "Age: " + meta.patient_age, meta.patient_sex && "Sex: " + meta.patient_sex,
      report.error_message,
    ].filter(Boolean).join(" · ");
    $("sampleDate").value = meta.sample_date || "";
    $("labName").value = meta.lab_name || "";
    ["sampleDate", "labName"].forEach((f) => { $(f).disabled = !editable; });
    $("reportWarnings").replaceChildren(...(report.warnings || []).map((w) =>
      el("li", { text: w.message + (w.blocking ? " (required)" : "") })));
    const body = $("obsBody");
    body.replaceChildren();
    obsData.observations.forEach((o) => body.appendChild(obsRow(o, editable)));
    $("confirmBtn").classList.toggle("d-none", !editable);
  }

  function obsRow(o, editable) {
    const eff = o.effective;
    const cur = (field, fallback) => (field in o.corrections ? o.corrections[field] : fallback) || "";
    const include = el("input", { type: "checkbox", class: "form-check-input" });
    include.checked = o.status !== "rejected"; include.disabled = !editable; include.dataset.obs = o.id;
    const testSel = el("select", { class: "form-select form-select-sm" });
    testSel.appendChild(el("option", { value: "", text: "— not in catalogue —" }));
    catalogue.forEach((t) => testSel.appendChild(el("option", { value: t.id, text: t.name })));
    testSel.value = eff.test_id || "";
    const input = (val) => { const i = el("input", { class: "form-control form-control-sm cell" }); i.value = val; return i; };
    const value = input(cur("value", o.raw.value_text));
    const unit = input(cur("unit", o.raw.unit_text));
    const range = input(cur("reference_range", o.raw.reference_range_text));
    [testSel, value, unit, range].forEach((i) => { i.disabled = !editable; });
    const save = el("button", { class: "btn btn-sm btn-outline-primary", text: "Save" });
    save.disabled = !editable;
    save.addEventListener("click", async () => {
      const body = {};
      if ((testSel.value || null) !== (eff.test_id || null)) body.test_id = testSel.value || null;
      if (value.value !== cur("value", o.raw.value_text)) body.value = value.value;
      if (unit.value !== cur("unit", o.raw.unit_text)) body.unit = unit.value;
      if (range.value !== cur("reference_range", o.raw.reference_range_text)) body.reference_range = range.value;
      if (!Object.keys(body).length) { alertMsg("Nothing changed.", "info"); return; }
      try {
        await call("PATCH", "/labs/reports/" + current + "/observations/" + o.id, body);
        alertMsg("Correction saved. The original extracted value is kept.", "success");
        openReport(current);
      } catch (e) { alertMsg(e.message); }
    });
    const tr = el("tr", { class: o.status === "rejected" ? "rejected" : (o.blocking_warnings.length ? "blocking" : "") }, [
      el("td", {}, [include]),
      el("td", { class: "raw-cell", text: "p." + o.source_page + ": " + o.raw.source_text }),
      el("td", {}, [testSel]), el("td", {}, [value]), el("td", {}, [unit]), el("td", {}, [range]),
      el("td", { text: eff.printed_flag || "" }),
      el("td", {}, [warnList(o.warnings)]),
      el("td", {}, [save]),
    ]);
    if (o.status === "confirmed") tr.title = "Confirmed";
    return tr;
  }

  $("metaForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = {};
    if ($("sampleDate").value) body.sample_date = $("sampleDate").value;
    body.lab_name = $("labName").value;
    try {
      await call("PATCH", "/labs/reports/" + current + "/metadata", body);
      openReport(current);
      alertMsg("Details saved.", "success");
    } catch (e) { alertMsg(e.status === 400 && e.data.code === "no_changes" ? "Nothing changed." : e.message); }
  });

  $("confirmBtn").addEventListener("click", async () => {
    const exclude = Array.from(document.querySelectorAll("#obsBody input[type=checkbox]"))
      .filter((b) => !b.checked).map((b) => b.dataset.obs);
    try {
      await call("POST", "/labs/reports/" + current + "/confirm", { exclude });
      alertMsg("Results confirmed and saved to your history.", "success");
      await Promise.all([openReport(current), loadReports(), loadHistory()]);
    } catch (e) {
      alertMsg(e.data && e.data.code === "unresolved_warnings"
        ? "Some results still have required fixes (highlighted). Correct or untick them, and enter the sample date." : e.message);
    }
  });

  $("deleteBtn").addEventListener("click", async () => {
    if (!window.confirm("Delete this report, its file and its results? This cannot be undone.")) return;
    try {
      await call("DELETE", "/labs/reports/" + current);
      current = null; show("reviewCard", false);
      alertMsg("Report deleted.", "success");
      await Promise.all([loadReports(), loadHistory()]);
    } catch (e) { alertMsg(e.message); }
  });

  async function loadHistory() {
    const items = (await call("GET", "/labs/observations")).observations;
    $("historyBody").replaceChildren(...items.map((o) => el("tr", {}, [
      el("td", { text: o.sample_date }), el("td", { text: o.test_name }),
      el("td", { text: (o.comparator || "") + o.value }), el("td", { text: o.unit || "" }),
      el("td", { text: o.reference_range_text || "" }), el("td", { text: o.printed_flag || "" }),
    ])));
  }

  start().catch((e) => alertMsg(e.message));
})();
