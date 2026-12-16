/*
 * Reusable Preventive Programs component (PR 7).
 *
 *   PreventVitalPrograms.mount(container, { api, signedIn })
 *
 * `api(method, path, body)` calls an /api/v1 path with the user's session (and CSRF token for writes) and resolves
 * to parsed JSON, rejecting with err.status / err.code on failure. Renders: critical notices first; the
 * demonstration label when configurations are synthetic; the primary program (only with an approved policy) or an
 * unranked list; per program its eligibility state, why it appeared, the rule and evidence used, missing
 * information, sources, limitations, review status, activities and enrollment controls; the user's programs with
 * pause / resume / leave / delete, activity logging, goal check-ins and progress. Text only via textContent; no
 * inline styles or scripts (CSP-safe). No green "healthy" state and no claims of health improvement.
 */
(function (global) {
  "use strict";
  const el = (tag, props, children) => {
    const n = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (v === null || v === undefined || v === false) return;
      if (k === "text") n.textContent = v; else if (k === "class") n.className = v; else n.setAttribute(k, v);
    });
    (children || []).forEach((c) => c && n.appendChild(c));
    return n;
  };
  const add = (parent, child) => { if (child) parent.appendChild(child); };   // optional blocks may be null
  const STATE_TEXT = {
    eligible: "Matches approved criteria",
    not_eligible: "Criteria not met",
    insufficient_information: "Not enough information",
    not_applicable: "Does not apply to your profile",
    configuration_unavailable: "General education (no personal assessment)",
  };
  const STATUS_TEXT = { active: "Taking part", paused: "Paused", left: "Left" };
  const GOAL_STATUS = { not_started: "Not started", in_progress: "In progress", achieved: "Achieved (your report)",
    not_achieved: "Not achieved (your report)" };

  function list(items, cls) {
    return el("ul", { class: cls || "pp-list" }, (items || []).map((t) => el("li", { text: t })));
  }
  function label(text) { return el("div", { class: "pp-label", text }); }
  function sources(refs) {
    return list((refs || []).map((r) => r.title + " — " + r.organization + (r.section ? ", " + r.section : "")));
  }
  function demoBanner(data) {
    return data && data.demonstration ? el("div", { class: "pp-demo-banner", role: "note",
      text: data.demonstration_label }) : null;
  }
  function criticalBlock(data) {
    if (!data || !data.critical_notices || !data.critical_notices.length) return null;
    return el("section", { class: "pp-critical", role: "alert" }, [
      el("div", { class: "pp-critical-title", text: "Needs prompt attention" }),
      el("p", { text: data.critical_notice_text }),
      list(data.critical_notices.map((n) => (n.test_name || n.test_id) + ": " + n.value + " " + (n.unit || "") +
        " (" + n.sample_date + "). " + n.message)),
    ]);
  }

  function eligibilityBlock(p) {
    const e = p.eligibility;
    const box = el("div", { class: "pp-elig" });
    if (!e) return box;
    add(box, el("p", { class: "pp-why", text: p.why_shown }));
    if (e.note && e.state !== "eligible" && e.note !== p.why_shown) add(box, el("p", { class: "pp-note", text: e.note }));
    if (e.matched_conditions && e.matched_conditions.length) {
      add(box, label("Approved criteria met"));
      add(box, list(e.matched_conditions));
    }
    if (e.matched_exclusions && e.matched_exclusions.length) {
      add(box, label("Exclusion that applies"));
      add(box, list(e.matched_exclusions));
    }
    if (e.supporting_observations && e.supporting_observations.length) {
      const tb = el("tbody");
      e.supporting_observations.forEach((o) => add(tb, el("tr", {}, [
        el("td", { text: o.label }),
        el("td", { text: (o.comparator || "") + (o.value_as_reported || "") + " " + (o.unit_as_reported || "") }),
        el("td", { text: o.sample_date || "–" }),
        el("td", { text: o.usable ? "used" : "not usable" }),
      ])));
      add(box, label("Confirmed results read"));
      add(box, el("table", { class: "table table-sm pp-table" }, [el("thead", {}, [el("tr", {}, [
        el("th", { text: "Result" }), el("th", { text: "As reported" }), el("th", { text: "Sample date" }),
        el("th", { text: "" })])]), tb]));
    }
    if (e.risk_evidence && e.risk_evidence.length) {
      add(box, label("Risk rules read"));
      add(box, list(e.risk_evidence.map((r) => r.rule_id + (r.rule_version ? " v" + r.rule_version : "") +
        ": " + (r.risk_state ? r.risk_state.replace(/_/g, " ") : "not available") + (r.usable ? "" : " (not usable)"))));
    }
    if (e.missing_information && e.missing_information.length) {
      add(box, label("Missing or unusable information"));
      add(box, list(e.missing_information.map((m) => m.label + (m.required ? " (required)" : " (optional)") +
        ": " + m.explanation)));
    }
    if (e.follow_up_guidance && e.follow_up_guidance.length) {
      add(box, label("Follow-up guidance (from the approved program)"));
      add(box, list(e.follow_up_guidance));
    }
    return box;
  }

  function activitiesBlock(p) {
    return el("details", { class: "pp-details" }, [
      el("summary", { text: "Activities (" + p.activities.length + ")" + (p.duration ? " · " + p.duration.weeks +
        " weeks, as specified by the source" : "") }),
      list(p.activities.map((a) => a.kind_label + ": " + a.title + (a.repeat_interval_days ? " (every " +
        a.repeat_interval_days + " days" + (a.interval_source ? ", interval from " + a.interval_source.title : "") +
        ")" : ""))),
    ]);
  }

  function programCard(p, ctx) {
    const state = p.eligibility ? p.eligibility.state : null;
    const card = el("article", { class: "pp-program" + (state ? " pp-" + state : "") + (p.is_primary ? " pp-primary" : ""),
      "data-program": p.program_id });
    const head = el("div", { class: "pp-head" }, [
      el("span", { class: "pp-category", text: p.category_label }),
      p.is_primary ? el("span", { class: "pp-chip pp-chip-primary", text: "Primary suggestion" }) : null,
      state ? el("span", { class: "pp-chip pp-state-" + state, text: STATE_TEXT[state] || state }) : null,
      p.interest && p.interest.matches_stated_interest ? el("span", { class: "pp-chip", text: "Matches your interest" }) : null,
    ]);
    add(card, head);
    add(card, el("div", { class: "pp-name", text: p.name }));
    add(card, el("p", { class: "pp-desc", text: p.description }));
    if (p.interest && p.interest.note) add(card, el("p", { class: "pp-muted", text: p.interest.note }));
    add(card, eligibilityBlock(p));
    add(card, label("Educational goals"));
    add(card, list(p.educational_goals));
    add(card, activitiesBlock(p));
    add(card, label("Sources"));
    add(card, sources(p.clinical_references));
    add(card, el("details", { class: "pp-details" }, [el("summary", { text: "Limitations" }), list(p.limitations)]));
    add(card, el("div", { class: "pp-muted", text: "Review status: " + (p.review_status.status ===
      "synthetic_demonstration" ? "synthetic demonstration, not clinically reviewed." : "approved by " +
      p.review_status.approved_by + " on " + (p.review_status.approval_date || "").slice(0, 10) + ".") }));
    if (ctx.canEnroll) add(card, enrollControl(p, ctx));
    return card;
  }

  function enrollControl(p, ctx) {
    const wrap = el("div", { class: "pp-enroll" });
    if (p.enrollment) {
      add(wrap, el("div", { class: "pp-muted", text: "You joined this program (status: " +
        (STATUS_TEXT[p.enrollment.status] || p.enrollment.status).toLowerCase() + "). Manage it under My programs." }));
      return wrap;
    }
    const id = "join-" + p.program_id;
    const box = el("input", { type: "checkbox", id, class: "form-check-input" });   // never preselected
    const goal = el("input", { type: "text", class: "form-control form-control-sm pp-goal", maxlength: "200",
      placeholder: "Optional: a goal of your own", "aria-label": "Your goal for " + p.name });
    const btn = el("button", { type: "button", class: "btn btn-sm btn-outline-primary", text: "Join program" });
    const msg = el("div", { class: "pp-muted", role: "status" });
    btn.addEventListener("click", async () => {
      if (!box.checked) { msg.textContent = "Tick the box to confirm that you want to join."; return; }
      try {
        const body = { program_id: p.program_id, confirm: true };
        if (goal.value.trim()) body.goals = [goal.value.trim()];
        await ctx.api("POST", "/programs/enrollments", body);
        await ctx.reload();
      } catch (e) { msg.textContent = e.message; }
    });
    add(wrap, el("div", { class: "form-check" }, [box, el("label", { class: "form-check-label", for: id,
      text: "I want to join this educational program. I understand it is not treatment." })]));
    add(wrap, el("div", { class: "pp-enroll-row" }, [goal, btn]));
    add(wrap, msg);
    return wrap;
  }

  function selectionBlock(sel) {
    if (!sel) return null;
    return el("section", { class: "pp-selection" }, [
      el("div", { class: "pp-label", text: sel.primary ? "Primary suggestion" : "Suggestions" }),
      el("p", { text: sel.explanation }),
      sel.policy ? el("p", { class: "pp-muted", text: "Policy: " + sel.policy.title + " (" + sel.policy.policy_id +
        " v" + sel.policy.version + "). " + sel.policy.tie_break_text }) : null,
    ]);
  }

  function interestsBlock(programs, chosen, onChange) {
    const topics = Array.from(new Set(programs.flatMap((p) => p.interest_topics || []))).sort();
    if (!topics.length) return null;
    const boxes = topics.map((t) => {
      const id = "interest-" + t;
      const input = el("input", { type: "checkbox", class: "form-check-input", id, value: t });
      if (chosen.includes(t)) input.checked = true;
      return el("div", { class: "form-check form-check-inline" }, [input,
        el("label", { class: "form-check-label", for: id, text: t.replace(/_/g, " ") })]);
    });
    const btn = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Show my interests" });
    const box = el("section", { class: "pp-interests" }, [
      el("div", { class: "pp-label", text: "Topics you are interested in (optional, not stored)" }),
      el("div", {}, boxes), btn,
      el("div", { class: "pp-muted", text: "Interests only highlight programs. They never change eligibility." }),
    ]);
    btn.addEventListener("click", () => onChange(Array.from(box.querySelectorAll("input:checked")).map((i) => i.value)));
    return box;
  }

  async function myPrograms(ctx) {
    const sec = el("section", { class: "pp-mine" }, [el("h3", { text: "My programs" })]);
    let data;
    try { data = await ctx.api("GET", "/programs/enrollments"); } catch (e) {
      add(sec, el("p", { class: "pp-muted", text: e.status === 403 ? "Allow storing health information on " +
        "the lab reports page to take part in programs." : e.message }));
      return sec;
    }
    add(sec, el("p", { class: "pp-muted", text: data.note }));
    const open = data.enrollments.filter((e) => e.status !== "left");
    if (!data.enrollments.length) add(sec, el("p", { text: "You have not joined any program." }));
    for (const e of open) add(sec, await enrollmentCard(e, ctx));
    const left = data.enrollments.filter((e) => e.status === "left");
    if (left.length) {
      add(sec, el("details", { class: "pp-details" }, [el("summary", { text: "Programs you left (" + left.length + ")" }),
        el("div", {}, left.map((e) => el("div", { class: "pp-left-row" }, [
          el("span", { text: e.program.name + " — left " + (e.left_at || "").slice(0, 10) }),
          deleteButton(e, ctx)])))]));
    }
    return sec;
  }

  function deleteButton(e, ctx) {
    const b = el("button", { type: "button", class: "btn btn-sm btn-link pp-delete", text: "Delete participation data" });
    b.addEventListener("click", async () => {
      if (!global.confirm("Delete this participation and all its activity records? This cannot be undone.")) return;
      await ctx.api("DELETE", "/programs/enrollments/" + e.id);
      await ctx.reload();
    });
    return b;
  }

  async function enrollmentCard(e, ctx) {
    const card = el("article", { class: "pp-enrollment", "data-enrollment": e.id });
    const prog = await ctx.api("GET", "/programs/enrollments/" + e.id + "/progress");
    add(card, demoBanner(e));
    add(card, el("div", { class: "pp-head" }, [el("span", { class: "pp-category", text: e.program.category_label }),
      el("span", { class: "pp-chip", text: STATUS_TEXT[e.status] }),
      el("span", { class: "pp-chip", text: e.basis === "eligible" ? "Joined: matched approved criteria" :
        "Joined by your choice" })]));
    add(card, el("div", { class: "pp-name", text: e.program.name }));
    if (e.evidence_note) add(card, el("p", { class: "pp-note", text: e.evidence_note }));
    const s = prog.summary;
    add(card, el("div", { class: "pp-progress" }, [
      el("label", { for: "prog-" + e.id, text: "Activities completed: " + s.activities_completed + " of " +
        s.activities_total + " (" + s.activity_completion_percent + "%)" }),
      el("progress", { id: "prog-" + e.id, max: "100", value: String(s.activity_completion_percent) }),
    ]));
    add(card, el("p", { class: "pp-muted", text: prog.note }));
    if (prog.goals.length) { add(card, label("Your goals")); add(card, list(prog.goals)); }
    const tb = el("tbody");
    prog.activities.forEach((a) => {
      const cell = el("td");
      if (e.status === "active") {
        if (a.kind === "goal_check_in") {
          const sel = el("select", { class: "form-select form-select-sm pp-goal-status", "aria-label": "Goal status" },
            Object.entries(GOAL_STATUS).map(([k, v]) => el("option", { value: k, text: v })));
          const b = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Check in" });
          b.addEventListener("click", async () => {
            await ctx.api("POST", "/programs/enrollments/" + e.id + "/activities",
              { activity_id: a.activity_id, goal_status: sel.value });
            await ctx.reload();
          });
          add(cell, el("div", { class: "pp-enroll-row" }, [sel, b]));
        } else {
          const b = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text: "Mark done" });
          b.addEventListener("click", async () => {
            await ctx.api("POST", "/programs/enrollments/" + e.id + "/activities", { activity_id: a.activity_id });
            await ctx.reload();
          });
          add(cell, b);
        }
      }
      add(tb, el("tr", {}, [el("td", { text: a.kind_label + ": " + a.title }),
        el("td", { text: String(a.completions) }),
        el("td", { text: a.next_reminder_date ? "next reminder " + a.next_reminder_date : "" }), cell]));
    });
    add(card, el("table", { class: "table table-sm pp-table" }, [el("thead", {}, [el("tr", {}, [
      el("th", { text: "Activity" }), el("th", { text: "Done" }), el("th", { text: "Schedule" }),
      el("th", { text: "" })])]), tb]));
    if (prog.goal_check_ins.length) {
      add(card, label("Your check-ins (self-reported)"));
      add(card, list(prog.goal_check_ins.map((c) => c.at.slice(0, 10) + ": " +
        (GOAL_STATUS[c.goal_status] || "noted") + (c.note ? " — " + c.note : ""))));
    }
    if (prog.lab_history && prog.lab_history.length) {
      add(card, el("details", { class: "pp-details" }, [el("summary", { text: "Related lab results" }),
        el("p", { class: "pp-muted", text: prog.lab_history_note }),
        list(prog.lab_history.map((o) => (o.test_name || o.test_id) + ": " + (o.comparator || "") + o.value + " " +
          (o.unit || "") + " (" + o.sample_date + ")"))]));
    }
    const controls = el("div", { class: "pp-controls" });
    const act = (action, text) => {
      const b = el("button", { type: "button", class: "btn btn-sm btn-outline-secondary", text });
      b.addEventListener("click", async () => {
        if (action === "leave" && !global.confirm("Leave this program? Your progress stays until you delete it.")) return;
        await ctx.api("PATCH", "/programs/enrollments/" + e.id, { action });
        await ctx.reload();
      });
      return b;
    };
    if (e.status === "active") add(controls, act("pause", "Pause"));
    if (e.status === "paused") add(controls, act("resume", "Resume"));
    add(controls, act("leave", "Leave program"));
    add(controls, deleteButton(e, ctx));
    add(card, controls);
    return card;
  }

  async function mount(container, opts) {
    let interests = [];
    const ctx = { api: opts.api, canEnroll: false, reload: null };
    async function render() {
      const root = el("div", { class: "pp-card" });
      let catalogue = null;
      let recs = null;
      let note = null;
      try { catalogue = await ctx.api("GET", "/programs"); } catch (e) { note = e.message; }
      if (opts.signedIn) {
        try {
          const q = interests.length ? "?interests=" + encodeURIComponent(interests.join(",")) : "";
          recs = await ctx.api("GET", "/programs/recommendations" + q);
        } catch (e) {
          note = e.status === 403 ? "Allow storing health information and lab report processing on the lab reports " +
            "page to see whether approved eligibility criteria apply to you. Browsing never uses your health data." :
            e.message;
        }
      } else {
        note = "Sign in on the lab reports page to see personal eligibility and to join a program.";
      }
      const data = recs && recs.status === "evaluated" ? recs : null;
      const demo = data || catalogue;
      add(root, demoBanner(demo));
      add(root, criticalBlock(recs));
      add(root, el("h2", { class: "pp-title", text: "Preventive health programs" }));
      if (note) add(root, el("p", { class: "pp-note", text: note }));
      const programs = data ? data.programs : (catalogue && catalogue.programs) || [];
      if (!programs.length) {
        add(root, el("div", { class: "pp-unavailable" }, [
          el("div", { class: "pp-unavailable-title", text: "Programs unavailable" }),
          el("p", { text: (recs && recs.message) || (catalogue && catalogue.message) || "" }),
          el("p", { class: "pp-muted", text: (catalogue && catalogue.note) || "" })]));
      } else {
        add(root, el("p", { class: "pp-muted", text: (data || catalogue).note }));
        if (data) {
          add(root, interestsBlock(programs, interests, (chosen) => { interests = chosen; render(); }));
          add(root, selectionBlock(data.selection));
          add(root, el("p", { class: "pp-muted", text: "Evaluated " + data.evaluated_at.slice(0, 10) +
            " · engine " + data.engine_version }));
        } else {
          add(root, el("p", { class: "pp-muted", text: "General information only: no personal eligibility is shown." }));
        }
        ctx.canEnroll = !!opts.signedIn;
        const ordered = programs.slice().sort((a, b) => (b.is_primary ? 1 : 0) - (a.is_primary ? 1 : 0));
        ordered.forEach((p) => add(root, programCard(p, ctx)));
      }
      if (opts.signedIn && programs.length) add(root, await myPrograms(ctx));
      add(root, demoBanner(demo));
      container.replaceChildren(root);
    }
    ctx.reload = render;
    await render();
  }

  global.PreventVitalPrograms = { mount };
})(window);
