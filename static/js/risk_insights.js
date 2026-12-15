/*
 * Reusable Health Risk Insights component (PR 6).
 *
 *   PreventVitalRisks.mount(container, { fetchJson })
 *
 * `fetchJson(path)` GETs an /api/v1 path with the user's session and resolves to parsed JSON (rejecting with
 * err.status on failure). Renders: critical notices first; then, per category, each rule's evaluation state,
 * supporting observations with dates, matched conditions, missing information, citations, review status and
 * approved follow-up guidance; unavailable states; the demonstration label when rules are synthetic.
 * Text only via textContent; no inline styles or scripts (CSP-safe). Never shows a "healthy" or green state:
 * a rule that did not match is presented as "conditions not met", with a note that this is not an all-clear.
 */
(function (global) {
  "use strict";
  const el = (tag, props, children) => {
    const n = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (v === null || v === undefined) return;
      if (k === "text") n.textContent = v; else if (k === "class") n.className = v; else n.setAttribute(k, v);
    });
    (children || []).forEach((c) => c && n.appendChild(c));
    return n;
  };
  const STATE_TEXT = {
    rule_matched: "Flagged for follow-up",
    rule_not_matched: "Conditions not met",
    insufficient_data: "Not enough information",
    not_applicable: "Does not apply to your profile",
    clinical_configuration_unavailable: "No approved rule",
  };

  function demoBanner(data) {
    return data.demonstration ? el("div", { class: "ri-demo-banner", role: "note", text: data.demonstration_label }) : null;
  }

  function criticalBlock(data) {
    if (!data.critical_notices || !data.critical_notices.length) return null;
    return el("section", { class: "ri-critical", role: "alert" }, [
      el("div", { class: "ri-critical-title", text: "Needs prompt attention" }),
      el("p", { text: data.critical_notice_text }),
      el("ul", {}, data.critical_notices.map((n) => el("li", { text: (n.test_name || n.test_id) + ": " + n.value +
        " " + (n.unit || "") + " (" + n.sample_date + "). " + n.message + (n.source === "laboratory_printed_flag" ?
        " Source: the laboratory's printed flag." : " Source: an approved critical-value rule.") }))),
    ]);
  }

  function ruleCard(r) {
    const card = el("article", { class: "ri-rule ri-" + r.state });
    card.appendChild(el("div", { class: "ri-rule-head" }, [
      el("span", { class: "ri-state ri-state-" + r.state, text: STATE_TEXT[r.state] || r.state }),
      el("span", { class: "ri-rule-id", text: r.rule_id + " v" + r.version }),
    ]));
    card.appendChild(el("div", { class: "ri-rule-title", text: r.flag_label || r.title }));
    if (r.note) card.appendChild(el("p", { class: "ri-note", text: r.note }));
    if (r.supporting_observations && r.supporting_observations.length) {
      const tb = el("tbody");
      r.supporting_observations.forEach((o) => tb.appendChild(el("tr", {}, [
        el("td", { text: o.label }),
        el("td", { text: (o.comparator || "") + (o.value_as_reported || "") + " " + (o.unit_as_reported || "") }),
        el("td", { text: o.sample_date || "–" }),
        el("td", { text: o.usable ? "used" : "not usable" }),
      ])));
      card.appendChild(el("table", { class: "table table-sm ri-table" }, [el("thead", {}, [el("tr", {},
        ["Result", "As reported", "Sample date", ""].map((h) => el("th", { text: h })))]), tb]));
    }
    if (r.matched_conditions && r.matched_conditions.length) {
      card.appendChild(el("div", { class: "ri-label", text: "Conditions met" }));
      card.appendChild(el("ul", { class: "ri-list" }, r.matched_conditions.map((t) => el("li", { text: t }))));
    }
    if (r.missing_information && r.missing_information.length) {
      card.appendChild(el("div", { class: "ri-label", text: "Missing or unusable information" }));
      card.appendChild(el("ul", { class: "ri-list" }, r.missing_information.map((m) =>
        el("li", { text: m.label + (m.required ? " (required)" : " (optional)") + ": " + m.explanation }))));
    }
    if (r.follow_up_guidance && r.follow_up_guidance.length) {
      card.appendChild(el("div", { class: "ri-label", text: "Follow-up guidance (from the approved rule)" }));
      card.appendChild(el("ul", { class: "ri-list" }, r.follow_up_guidance.map((t) => el("li", { text: t }))));
    }
    card.appendChild(el("div", { class: "ri-label", text: "Sources" }));
    card.appendChild(el("ul", { class: "ri-list ri-muted" }, (r.clinical_references || []).map((c) =>
      el("li", { text: c.title + " — " + c.organization + (c.section ? ", " + c.section : "") +
        (c.version ? " (" + c.version + ")" : "") }))));
    card.appendChild(el("div", { class: "ri-muted ri-review", text: r.mode === "demonstration"
      ? "Review status: synthetic demonstration rule, not clinically reviewed."
      : "Review status: approved by " + r.approver_name + " on " + (r.approval_date || "").slice(0, 10) + "." }));
    card.appendChild(el("details", { class: "ri-muted" }, [el("summary", { text: "Limitations" }),
      el("ul", { class: "ri-list" }, (r.limitations || []).map((t) => el("li", { text: t })))]));
    return card;
  }

  function category(c) {
    const box = el("section", { class: "ri-category" }, [
      el("h3", { text: c.label }),
    ]);
    if (!c.rules.length) {
      box.appendChild(el("p", { class: "ri-muted", text: c.message }));
      return box;
    }
    c.rules.forEach((r) => box.appendChild(ruleCard(r)));
    return box;
  }

  async function mount(container, opts) {
    container.replaceChildren(el("p", { class: "ri-muted", text: "Loading health risk insights…" }));
    let data;
    try { data = await opts.fetchJson("/risks"); } catch (e) {
      container.replaceChildren(el("div", { class: "alert alert-warning", text: e.status === 403
        ? "Consent to store health information and process lab reports is needed to show risk insights."
        : "Health risk insights could not be loaded." }));
      return;
    }
    const root = el("div", { class: "ri-card" }, [demoBanner(data), el("h2", { class: "ri-title", text: "Health risk insights" })]);
    const crit = criticalBlock(data);
    if (crit) root.appendChild(crit);
    if (data.status === "clinical_configuration_unavailable") {
      root.appendChild(el("div", { class: "ri-unavailable", role: "status" }, [
        el("div", { class: "ri-unavailable-title", text: "Risk insights unavailable" }),
        el("p", { text: data.message }), el("p", { class: "ri-muted", text: data.note })]));
    } else {
      root.appendChild(el("p", { class: "ri-muted", text: data.note }));
      root.appendChild(el("p", { class: "ri-muted", text: "Evaluated " + data.evaluated_at.slice(0, 10) +
        " · engine " + data.engine_version }));
      const withRules = data.categories.filter((c) => c.rules.length);
      const without = data.categories.filter((c) => !c.rules.length);
      withRules.forEach((c) => root.appendChild(category(c)));
      if (without.length) {
        root.appendChild(el("section", { class: "ri-category" }, [el("h3", { text: "Not evaluated" }),
          el("p", { class: "ri-muted", text: "No approved rule exists for: " + without.map((c) => c.label).join(", ") +
            ". These were not evaluated, which says nothing about your health." })]));
      }
    }
    const demo = demoBanner(data);
    if (demo) root.appendChild(demo);
    container.replaceChildren(root);
    return data;
  }

  global.PreventVitalRisks = { mount };
})(window);
