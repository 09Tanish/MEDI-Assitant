/* /validation (Phase 9B): measured values only, from the dashboard API. Text via textContent (CSP-safe). */
(function () {
  "use strict";
  const { call, el, clear, human } = window.PVApi;
  const $ = (id) => document.getElementById(id);
  const yn = (b) => el("span", { class: b ? "pv-yes" : "pv-no", text: b ? "Yes" : "No" });
  const pct = (m) => (m && m.value !== null && m.value !== undefined)
    ? (m.value * 100).toFixed(1) + "% (" + m.k + "/" + m.n + ", 95% CI " + (m.ci95[0] * 100).toFixed(1) + "–" + (m.ci95[1] * 100).toFixed(1) + "%)"
    : "not measured";
  function table(head, rows) {
    return el("div", { class: "table-responsive" }, [el("table", { class: "table table-sm pv-table" }, [
      el("thead", {}, [el("tr", {}, head.map((h) => el("th", { scope: "col", text: h })))]),
      el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, [typeof c === "string" ? document.createTextNode(c) : c])))))])]);
  }
  function statusLevels(box, d) {
    clear(box).appendChild(table(
      ["Capability", "Use", "Implemented", "Technical verification", "Clinical review", "Clinical validation", "Authorised", "Gates"],
      d.status_levels.map((c) => [c.name, human(c.enforcement), yn(c.implemented), yn(c.technically_verified),
        yn(c.clinically_reviewed), yn(c.clinically_validated), yn(c.authorized), c.gates_passed + " of " + c.gates_required])));
  }
  function emergency(box, d) {
    clear(box);
    const rows = [];
    Object.entries(d.emergency).forEach(([label, r]) => {
      if (!r.paths) { rows.push([human(label), "–", "not measured", "–", "–"]); return; }
      Object.entries(r.paths).forEach(([p, m]) => rows.push([human(label), human(p), pct(m.sensitivity), pct(m.specificity), String(m.false_negatives)]));
    });
    box.appendChild(table(["Run", "Path", "Sensitivity", "Specificity", "Missed emergencies"], rows));
    box.appendChild(el("p", { class: "small text-muted", text: "Developer-authored and developer-labelled messages; not clinician-labelled. Post-fix runs are not independent." }));
  }
  function claims(box, d) {
    clear(box).appendChild(table(["Set and run", "Adversarial claims rejected", "Faithful claims wrongly rejected"],
      Object.entries(d.claim_verification).map(([k, r]) => [human(k), pct(r.detection_rate), pct(r.false_rejection_rate)])));
  }
  function labs(box, d) {
    clear(box);
    const l = d.lab_extraction;
    if (!l.overall) { box.appendChild(el("p", { text: "Not measured." })); return; }
    box.appendChild(table(["Metric", "Result"], Object.entries(l.overall).map(([k, m]) => [human(k), pct(m)])));
    if (l.note) box.appendChild(el("p", { class: "small text-muted", text: l.note }));
  }
  function counts(box, d) {
    clear(box).appendChild(table(["Item", "Count"], [
      ["Claims in the register", String(d.claims.total)], ["Claims eligible for release", String(d.claims.eligible)],
      ["Hazards in the register", String(d.hazards.total)], ["Open hazards", String(d.hazards.open)],
      ["Incident reports", String(d.incidents.total)], ["Review decisions recorded", String(d.review.decisions_recorded)],
      ["Reviewer pairs with agreement measured", String(d.review.reviewer_pairs_measured)]]));
  }
  async function incidentForm(box) {
    clear(box);
    const me = await call("GET", "/auth/me").catch(() => ({ signed_in: false }));
    if (!me.signed_in) { box.appendChild(el("p", { text: "Sign in (from the Health profile page) to report a concern." })); return; }
    const cats = ["missed_emergency", "false_emergency", "incorrect_information", "lab_extraction_error", "privacy_concern", "security_concern", "usability", "other"];
    const cat = el("select", { class: "form-select", id: "incCategory" }, cats.map((c) => el("option", { value: c, text: human(c) })));
    const sev = el("select", { class: "form-select", id: "incSeverity" }, ["unsure", "no_harm", "potential_harm", "harm_occurred"].map((c) => el("option", { value: c, text: human(c) })));
    const desc = el("textarea", { class: "form-control", id: "incDescription", rows: "3", maxlength: "4000" });
    const out = el("div", { id: "incResult" });
    const form = el("form", { id: "incidentForm" }, [
      el("label", { for: "incCategory", class: "form-label", text: "What kind of problem?" }), cat,
      el("label", { for: "incSeverity", class: "form-label mt-2", text: "Did anyone come to harm?" }), sev,
      el("label", { for: "incDescription", class: "form-label mt-2", text: "What happened? Please do not include names or contact details." }), desc,
      el("button", { type: "submit", class: "btn btn-primary btn-sm mt-2", text: "Send report" }), out]);
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      clear(out);
      try {
        const r = await call("POST", "/assurance/incidents", { category: cat.value, reported_severity: sev.value, description: desc.value });
        desc.value = "";
        out.appendChild(el("p", { class: "mt-2", text: r.note }));
        if (r.emergency) out.appendChild(el("div", { class: "pv-emergency", role: "alert" }, [el("strong", { text: r.emergency.title || "Emergency" }),
          el("p", { text: "Call 112 now." })]));
      } catch (e) { out.appendChild(el("p", { class: "text-danger mt-2", text: e.message })); }
    });
    box.appendChild(form);
  }
  async function main() {
    try {
      const d = await call("GET", "/assurance/dashboard");
      statusLevels($("statusLevels"), d); emergency($("emergency"), d); claims($("claims"), d); labs($("labs"), d); counts($("counts"), d);
    } catch (e) { const a = $("alert"); a.className = "alert alert-danger"; a.textContent = e.message; }
    incidentForm($("incident"));
  }
  main();
})();
