/* /review (Phase 9B): clinician review portal. Every permission is enforced by the API; this page only renders. */
(function () {
  "use strict";
  const { call, el, clear, human, resetCsrf } = window.PVApi;
  const $ = (id) => document.getElementById(id);
  function notify(msg, kind) { const a = $("alert"); a.className = "alert alert-" + (kind || "info"); a.textContent = msg; }

  async function showItem(id) {
    const box = clear($("itemDetail"));
    const { item } = await call("GET", "/admin/assurance/review-items/" + encodeURIComponent(id));
    box.appendChild(el("h3", { class: "h6", text: item.title + " (" + human(item.item_type) + ", version " + item.version + ")" }));
    box.appendChild(el("p", { class: "pv-mono", text: "Content checksum " + item.content_checksum }));
    box.appendChild(el("pre", { class: "pv-mono border p-2", text: JSON.stringify(item.content, null, 2) }));
    const c = item.consensus;
    box.appendChild(el("p", { text: "Consensus: " + human(c.state) + " — " + c.independent_decisions + " independent of " + c.required_reviewers + " required; " + c.conflicted_decisions + " declared a conflict." }));
    item.decisions.forEach((d) => box.appendChild(el("p", { class: "small", text: d.reviewer_name + " (" + d.qualification + "): " + human(d.decision) + (d.coi_declared ? " — conflict declared: " + (d.coi_details || "") : "") + (d.comments ? " — " + d.comments : "") })));
    const decision = el("select", { class: "form-select", id: "decision" }, ["approve", "changes_requested", "reject"].map((v) => el("option", { value: v, text: human(v) })));
    const name = el("input", { class: "form-control", id: "reviewerName", maxlength: "200" });
    const qual = el("input", { class: "form-control", id: "qualification", maxlength: "200" });
    const comments = el("textarea", { class: "form-control", id: "comments", rows: "3" });
    const coiNo = el("input", { type: "radio", name: "coi", id: "coiNo", value: "no", class: "form-check-input" });
    const coiYes = el("input", { type: "radio", name: "coi", id: "coiYes", value: "yes", class: "form-check-input" });
    const coiDetails = el("input", { class: "form-control", id: "coiDetails", maxlength: "2000" });
    const form = el("form", { id: "decisionForm", class: "border p-2" }, [
      el("label", { for: "decision", class: "form-label", text: "Your decision" }), decision,
      el("label", { for: "reviewerName", class: "form-label mt-2", text: "Your name" }), name,
      el("label", { for: "qualification", class: "form-label mt-2", text: "Qualification and registration" }), qual,
      el("label", { for: "comments", class: "form-label mt-2", text: "Comments (required unless approving)" }), comments,
      el("fieldset", { class: "mt-2" }, [el("legend", { class: "form-label fs-6", text: "Do you have a conflict of interest? (choose one)" }),
        el("div", { class: "form-check" }, [coiNo, el("label", { for: "coiNo", class: "form-check-label", text: "No" })]),
        el("div", { class: "form-check" }, [coiYes, el("label", { for: "coiYes", class: "form-check-label", text: "Yes" })])]),
      el("label", { for: "coiDetails", class: "form-label mt-2", text: "Conflict details (if yes)" }), coiDetails,
      el("button", { type: "submit", class: "btn btn-primary btn-sm mt-2", text: "Record decision" })]);
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      if (!coiNo.checked && !coiYes.checked) { notify("Declare whether you have a conflict of interest.", "warning"); return; }
      try {
        await call("POST", "/admin/assurance/review-items/" + encodeURIComponent(id) + "/decisions", {
          decision: decision.value, reviewer_name: name.value, qualification: qual.value, comments: comments.value || null,
          coi_declared: coiYes.checked, coi_details: coiYes.checked ? coiDetails.value : null, content_checksum: item.content_checksum });
        notify("Decision recorded.", "success");
        await load(); await showItem(id);
      } catch (e) { notify(e.message, "danger"); }
    });
    box.appendChild(form);
  }
  async function load() {
    const box = clear($("items"));
    const { items } = await call("GET", "/admin/assurance/review-items");
    if (!items.length) { box.appendChild(el("p", { text: "No review items yet." })); return; }
    items.forEach((i) => {
      const b = el("button", { type: "button", class: "btn btn-link p-0", text: i.title + " — " + human(i.item_type) + " v" + i.version + " — " + human(i.consensus.state) });
      b.addEventListener("click", () => showItem(i.id).catch((e) => notify(e.message, "danger")));
      box.appendChild(el("div", {}, [b]));
    });
  }
  async function main() {
    const me = await call("GET", "/auth/me");
    if (!me.signed_in) { $("authSection").classList.remove("d-none"); return; }
    $("portal").classList.remove("d-none");
    $("who").textContent = "Signed in. Roles: " + (me.user && me.user.roles ? me.user.roles.join(", ") : "–");
    try { await load(); } catch (e) {
      notify(e.status === 403 ? "Your account does not have the clinician or administrator role needed for review." : e.message, "warning");
    }
  }
  $("authForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const r = await call("POST", "/auth/login", { email: $("email").value, password: $("password").value });
      if (r.second_factor) location.href = "/overview";   // staff: the second sign-in step is there
      else location.reload();
    }
    catch (e) { notify(e.message, "danger"); }
  });
  $("logoutBtn").addEventListener("click", async () => { await call("POST", "/auth/logout", {}); resetCsrf(); location.reload(); });
  main().catch((e) => notify(e.message, "danger"));
})();
