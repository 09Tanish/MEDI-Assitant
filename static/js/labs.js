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
    await Promise.all([loadReports(), loadHistory(), loadTrendList()]);
  }

  $("authForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const r = await call("POST", "/auth/login", { email: $("email").value, password: $("password").value });
      if (r.second_factor) { location.href = "/overview"; return; }   // staff: the second sign-in step is there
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
    showUnread(report, editable);
    const body = $("obsBody");
    body.replaceChildren();
    obsData.observations.forEach((o) => body.appendChild(obsRow(o, editable)));
    $("confirmBtn").classList.toggle("d-none", !editable);
    if (report.status === "confirmed") await loadCards(id);
    else show("explainCard", false);
  }

  // Lines the reader did not use (AUD-03-001). Nothing is proposed: the person types what the report shows.
  let addingFrom = null;
  function chooseLine(line) {
    addingFrom = line;
    $("addResultForm").reset();
    $("addResultLine").textContent = line ? "From page " + line.page + ": " + line.text : "Type a result exactly as the report shows it.";
    if (line) $("addName").focus();
  }
  function showUnread(report, editable) {
    const u = report.unread_lines;
    show("unreadBox", !!u && (editable || u.total > 0));
    if (!u) return;
    $("unreadText").textContent = !u.checked ? "This report was read before missed lines were checked for. Compare it with the original yourself."
      : u.open ? u.open + " line(s) were not read. Compare each with your report before you confirm."
        : u.total ? "All lines that were not read have been checked."
          : "No unread line was found. A line the reader could not see at all is not listed, so compare the number of results with your report.";
    $("unreadList").replaceChildren(...u.lines.map((l) => {
      const li = el("li", { class: "mb-1", text: "p." + l.page + ": " + l.text + " " });
      if (l.decision || !editable) {
        li.appendChild(el("strong", { text: l.decision === "added" ? "(result added)" : l.decision ? "(not a result)" : "(not checked)" }));
        return li;
      }
      const add = el("button", { type: "button", class: "btn btn-sm btn-outline-primary me-1", text: "Add this result" });
      add.addEventListener("click", () => chooseLine(l));
      const no = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Not a result" });
      no.addEventListener("click", () => settleLines({ line_ids: [l.id] }));
      li.append(add, no);
      return li;
    }));
    $("unreadAll").classList.toggle("d-none", !(editable && u.open > 1));
    $("addResultForm").classList.toggle("d-none", !editable);
    chooseLine(null);
  }
  async function settleLines(body) {
    try {
      await call("POST", "/labs/reports/" + current + "/unread-lines", body);
      openReport(current);
    } catch (e) { alertMsg(e.message); }
  }
  $("unreadAll").addEventListener("click", () => {
    if (window.confirm("Did you compare all these lines with your report, and is none of them a result?")) settleLines({ all: true });
  });
  $("addResultForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = { printed_name: $("addName").value, value: $("addValue").value, unit: $("addUnit").value || null,
      reference_range: $("addRange").value || null };
    if (addingFrom) body.line_id = addingFrom.id;
    try {
      await call("POST", "/labs/reports/" + current + "/observations", body);
      alertMsg("Result added and marked as typed by you.", "success");
      openReport(current);
    } catch (e) { alertMsg(e.message); }
  });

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
      el("td", { class: "raw-cell", text: "p." + o.source_page + ": " + (o.raw.source === "user_entered" ? o.raw.printed_name + " (typed by you)" : o.raw.source_text) }),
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
      await Promise.all([openReport(current), loadReports(), loadHistory(), loadTrendList()]);
    } catch (e) {
      alertMsg(e.data && e.data.code === "unresolved_warnings"
        ? "Some results still have required fixes (highlighted). Correct or untick them, and enter the sample date." : e.message);
    }
  });

  $("deleteBtn").addEventListener("click", async () => {
    if (!window.confirm("Delete this report, its file and its results? This cannot be undone.")) return;
    try {
      await call("DELETE", "/labs/reports/" + current);
      current = null; show("reviewCard", false); show("explainCard", false);
      alertMsg("Report deleted.", "success");
      await Promise.all([loadReports(), loadHistory(), loadTrendList()]);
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

  // ------------------------------------------------- explanations (PR 4)
  // Wording never says "normal", "healthy" or names a disease; states come from the server's deterministic engine.
  const STATE_TEXT = {
    within_reference_range: "Within the range printed by the laboratory",
    above_reference_range: "Above the range printed by the laboratory",
    below_reference_range: "Below the range printed by the laboratory",
    outside_reference_range: "Different from the expected result printed by the laboratory",
    borderline: "Borderline (approved clinical rule)",
    critical: "Critical value (approved clinical rule): contact your doctor or the laboratory promptly",
    unknown: "Comparison not possible",
    insufficient_information: "Not enough information to compare",
  };
  const SVG = "http://www.w3.org/2000/svg";
  const svgEl = (tag, attrs, children) => {
    const n = document.createElementNS(SVG, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    (children || []).forEach((c) => n.appendChild(c));
    return n;
  };

  function rangeBar(cmp) {
    // Drawn only for a numeric two-sided printed range and a plain numeric value.
    const r = cmp.range_used;
    const v = parseFloat(cmp.value_used);
    if (!r || r.low == null || r.high == null || cmp.comparator || Number.isNaN(v)) return null;
    const lo = parseFloat(r.low), hi = parseFloat(r.high);
    const span = hi - lo || 1;
    const min = Math.min(lo - span * 0.5, v), max = Math.max(hi + span * 0.5, v);
    const x = (n) => 4 + ((n - min) / (max - min)) * 292;
    const svg = svgEl("svg", { class: "range-bar", viewBox: "0 0 300 28", role: "img",
      "aria-label": "Your value " + cmp.value_used + " against the printed range " + r.low + " to " + r.high });
    svg.appendChild(svgEl("rect", { class: "track", x: 4, y: 10, width: 292, height: 8, rx: 4 }));
    svg.appendChild(svgEl("rect", { class: "band", x: x(lo), y: 10, width: Math.max(2, x(hi) - x(lo)), height: 8 }));
    svg.appendChild(svgEl("rect", { class: "marker", x: x(v) - 1.5, y: 4, width: 3, height: 20 }));
    return svg;
  }

  function educationBlock(edu) {
    if (!edu || edu.status !== "available") {
      return el("p", { class: "small text-muted mb-1", text: (edu && edu.message) ||
        "Educational interpretation is unavailable. Your verified result is shown above." });
    }
    const kids = [el("div", { class: "label", text: "What this test measures (general information)" })];
    edu.sentences.forEach((s) => kids.push(el("p", { class: "small mb-1 quoted",
      text: s.text + " " + s.citations.map((n) => "[" + n + "]").join("") })));
    if (edu.message) kids.push(el("p", { class: "small text-warning-emphasis mb-1", text: edu.message }));
    kids.push(el("ol", { class: "citations" }, edu.citations.map((c) => {
      const li = el("li", {});
      const label = c.title + " — " + c.organization + (c.section ? ", " + c.section : "") +
        " (" + (c.review_status === "approved" ? "reviewer-approved source" : "NOT reviewed, development only") + ")";
      if (c.source_url && /^https?:\/\//.test(c.source_url)) {
        li.appendChild(el("a", { href: c.source_url, target: "_blank", rel: "noopener noreferrer", text: label }));
      } else li.textContent = label;
      return li;
    })));
    return el("div", {}, kids);
  }

  function resultCard(c) {
    const cmp = c.deterministic_comparison;
    const body = [
      el("h3", { class: "h6 mb-1", text: (c.test.catalogue_name || c.test.name_on_report || "Result") }),
      el("div", { class: "small", text: "Your confirmed value: " + (c.comparator || "") + c.confirmed_value +
        (c.unit ? " " + c.unit : "") + (c.sample_date ? " · sample " + c.sample_date : "") }),
      el("div", { class: "small", text: "Range printed by the laboratory: " + (c.reported_range || "none printed") +
        (c.printed_flag && c.printed_flag.text ? " · flag printed: " + c.printed_flag.text : "") }),
      el("div", { class: "fw-semibold small mt-1", text: STATE_TEXT[c.result_state] || c.result_state }),
      el("div", { class: "small text-muted", text: c.basis === "approved_clinical_rule"
        ? "Based on an approved clinical rule (see review status below)."
        : "Arithmetic comparison with the printed range, not a clinical interpretation." }),
    ];
    const bar = rangeBar(cmp);
    if (bar) body.push(bar);
    if (c.printed_flag && c.printed_flag.printed_critical) {
      body.push(el("div", { class: "alert alert-danger small py-1 my-1", role: "alert",
        text: "The laboratory marked this result as critical. Contact your doctor or the laboratory promptly. If you feel unwell, call 112." }));
    }
    body.push(el("div", { class: "small alert alert-secondary py-1 my-1", text: c.critical_screening.message }));
    body.push(educationBlock(c.education));
    if (c.history && c.history.length > 1) {
      body.push(el("div", { class: "small", text: "Earlier results: " + c.history.slice(0, -1).map((h) =>
        h.sample_date + " " + (h.comparator || "") + h.value_as_reported + " " + (h.unit_as_reported || "")).join("; ") }));
    }
    body.push(el("div", { class: "label mt-2", text: "Review status" }));
    body.push(el("ul", { class: "limits" }, [
      el("li", { text: "Comparison: " + c.clinical_review_status.comparison }),
      el("li", { text: "Clinical rules: " + c.clinical_review_status.rules }),
      el("li", { text: "Education: " + c.clinical_review_status.education.replace(/_/g, " ") }),
    ]));
    body.push(el("div", { class: "label", text: "Limitations" }));
    body.push(el("ul", { class: "limits" }, c.limitations.map((l) => el("li", { text: l.text }))));
    return el("div", { class: "col-md-6" }, [el("div", { class: "card result-card state-" + c.result_state }, [
      el("div", { class: "card-body py-2" }, body)])]);
  }

  async function loadCards(reportId) {
    show("explainCard", true);
    $("cardList").replaceChildren(el("p", { class: "small text-muted", text: "Loading…" }));
    try {
      const [cards, ready] = await Promise.all([
        call("GET", "/labs/reports/" + reportId + "/cards"), call("GET", "/clinical/readiness")]);
      $("readinessNote").textContent = ready.approved_rules_available
        ? "Some approved clinical rules are configured; each result shows whether one applied."
        : "No approved clinical rules are configured. Borderline and critical-value interpretation is unavailable, " +
          "and these results have NOT been automatically screened for critical values.";
      $("cardList").replaceChildren(...cards.cards.map(resultCard));
    } catch (e) {
      $("cardList").replaceChildren(el("p", { class: "small text-danger", text: e.message }));
    }
  }

  // ------------------------------------------------------- trends (PR 4)
  async function loadTrendList() {
    const data = await call("GET", "/labs/trends");
    show("trendCard", data.tests.length > 0);
    const sel = $("trendSelect");
    const keep = sel.value;
    sel.replaceChildren(...data.tests.map((t) => el("option", { value: t.test_id,
      text: t.test_name + " (" + t.results + ")" })));
    if (keep && data.tests.some((t) => t.test_id === keep)) sel.value = keep;
    if (data.tests.length) await loadTrend(sel.value);
  }

  function trendChart(t) {
    const pts = t.points.filter((p) => p.plotted);
    const box = $("trendChart");
    if (pts.length === 0) { box.replaceChildren(el("p", { class: "small text-muted", text: "Nothing to plot." })); return; }
    const W = 600, H = 220, L = 48, R = 12, T = 12, B = 36;
    const vals = pts.map((p) => parseFloat(p.plot_value));
    let lo = Math.min(...vals), hi = Math.max(...vals);
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.15; lo -= pad; hi += pad;
    const x = (i) => pts.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (pts.length - 1);
    const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
    const svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, role: "img" });
    svg.appendChild(svgEl("line", { class: "axis", x1: L, y1: H - B, x2: W - R, y2: H - B }));
    svg.appendChild(svgEl("line", { class: "axis", x1: L, y1: T, x2: L, y2: H - B }));
    [lo, (lo + hi) / 2, hi].forEach((v) => {
      const lbl = svgEl("text", { class: "lbl", x: L - 6, y: y(v) + 4, "text-anchor": "end" });
      lbl.textContent = Number(v.toPrecision(3)).toString();
      svg.appendChild(lbl);
    });
    if (pts.length > 1) {
      svg.appendChild(svgEl("polyline", { class: "line",
        points: pts.map((p, i) => x(i) + "," + y(parseFloat(p.plot_value))).join(" ") }));
    }
    pts.forEach((p, i) => {
      const c = svgEl("circle", { class: "pt", cx: x(i), cy: y(parseFloat(p.plot_value)), r: 4 });
      const tip = svgEl("title"); tip.textContent = p.sample_date + ": " + p.plot_value + " " + t.plot_unit;
      c.appendChild(tip); svg.appendChild(c);
      const d = svgEl("text", { class: "lbl", x: x(i), y: H - B + 16, "text-anchor": "middle" });
      d.textContent = p.sample_date; svg.appendChild(d);
    });
    const u = svgEl("text", { class: "lbl", x: L, y: H - 4 }); u.textContent = "Unit: " + t.plot_unit;
    svg.appendChild(u);
    box.replaceChildren(svg);
  }

  const EXCLUDED = { censored_value: "Reported as a limit (e.g. <), not plotted", unit_not_comparable: "Different unit, not plotted",
    unit_unknown: "Unit not recognised, not plotted", missing_sample_date: "No sample date, not plotted" };

  async function loadTrend(testId) {
    if (!testId) return;
    const t = await call("GET", "/labs/trends/" + encodeURIComponent(testId));
    $("trendNotice").textContent = t.notice;
    trendChart(t);
    $("trendBody").replaceChildren(...t.points.map((p) => el("tr", {}, [
      el("td", { text: p.sample_date || "" }), el("td", { text: (p.comparator || "") + p.value_as_reported }),
      el("td", { text: p.unit_as_reported || "" }), el("td", { text: p.plotted ? p.plot_value + " " + t.plot_unit : "—" }),
      el("td", { text: p.change_from_previous ? (p.change_from_previous.delta > 0 ? "+" : "") +
        p.change_from_previous.delta + " " + p.change_from_previous.unit : "—" }),
      el("td", { text: p.excluded_reason ? EXCLUDED[p.excluded_reason] || p.excluded_reason : "" }),
    ])));
  }
  $("trendSelect").addEventListener("change", (ev) => loadTrend(ev.target.value).catch((e) => alertMsg(e.message)));

  start().catch((e) => alertMsg(e.message));
})();
