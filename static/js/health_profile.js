/*
 * Reusable health-profile components (PR 9), for /health-profile and the future unified dashboard.
 *
 *   const H = window.PreventVitalHealth;
 *   H.privacy(el, ctx)       consent purposes (never pre-ticked), withdrawal with a clear deletion warning
 *   H.completeness(el, ctx)  what has been recorded; missing means unknown
 *   H.bloodPressure(el, ctx) blood pressure (+ optional pulse) entry
 *   H.measurement(el, ctx)   any other measurement (heart rate, height, weight, ...)
 *   H.measurements(el, ctx)  history with provenance, confirm / correct / delete
 *   H.trend(el, ctx)         trend chart and arithmetic summary
 *   H.calculations(el, ctx)  BMI with formula, inputs and limitations (no category)
 *   H.lifestyle(el, ctx, {domain?, title?})  questionnaire generated from the catalogue + history
 *   H.medicalHistory(el, ctx), H.familyHistory(el, ctx), H.goals(el, ctx), H.readiness(el, ctx)
 *
 * ctx = { api(method, path, body) -> Promise<json>, catalogue, notify(msg, kind), emergency(card), refresh() }
 * Text only via textContent; no inline styles or scripts (CSP-safe). No colour or wording judges a value.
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
  const clear = (n) => { while (n.firstChild) n.removeChild(n.firstChild); return n; };
  const human = (s) => String(s).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  const when = (iso) => (iso ? new Date(iso).toLocaleString() : "–");
  const UNIT_TEXT = { Cel: "°C", degF: "°F", "/min": "per minute" };
  const INPUT_TEXT = { age: "Age", sex: "Sex", smoking_status: "Smoking status", systolic_bp: "Systolic blood pressure",
    diabetes_history: "Diabetes history", total_cholesterol: "Total cholesterol", bmi: "BMI" };
  let uid = 0;
  const nextId = (p) => p + "-" + (++uid);

  function field(label, input) {
    const id = input.id || nextId("hp");
    input.id = id;
    return el("div", { class: "mb-2" }, [el("label", { class: "form-label small mb-0", for: id, text: label }), input]);
  }
  function select(name, options, opts) {
    const s = el("select", { class: "form-select form-select-sm", name });
    if (!opts || opts.blank !== false) s.appendChild(el("option", { value: "", text: (opts && opts.blankText) || "—" }));
    options.forEach((o) => s.appendChild(el("option", { value: o, text: opts && opts.raw ? (UNIT_TEXT[o] || o) : human(o) })));
    return s;
  }
  function number(name, attrs) {
    return el("input", Object.assign({ class: "form-control form-control-sm", name, type: "number", step: "any",
      inputmode: "decimal" }, attrs || {}));
  }
  function textInput(name, max) { return el("input", { class: "form-control form-control-sm", name, maxlength: max }); }
  function nowLocal() {
    const d = new Date(); d.setSeconds(0, 0);
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  }
  function datetime(name) { return el("input", { class: "form-control form-control-sm", name, type: "datetime-local",
    value: nowLocal(), required: "required" }); }
  function isoFromLocal(v) { return new Date(v).toISOString(); }   // the browser's time zone, sent as UTC
  function button(text, cls, type) { return el("button", { class: "btn btn-sm " + (cls || "btn-primary"), type: type || "submit", text }); }

  async function submit(ctx, fn, ok) {
    try {
      const res = await fn();
      if (res && res.emergency) ctx.emergency(res.emergency);
      if (ok) ctx.notify(ok, "success");
      await ctx.refresh();
      return res;
    } catch (e) {
      ctx.notify(e.message + (e.fields ? " (" + e.fields.join(", ") + ")" : ""), "danger");
      return null;
    }
  }
  function tag(text, extra) { return el("span", { class: "hp-tag " + (extra || ""), text }); }
  function valueText(values) {
    const v = values || {};
    if (v.systolic) return v.systolic.value + "/" + v.diastolic.value + " " + v.systolic.unit;
    return v.value ? v.value.value + " " + (UNIT_TEXT[v.value.unit] || v.value.unit) : "–";
  }

  // ------------------------------------------------------------------------------------------ privacy
  async function privacy(box, ctx) {
    clear(box);
    const purposes = ctx.catalogue.consent_purposes;
    const mine = await ctx.api("GET", "/me/consents");
    const granted = new Set(Object.entries(mine.status || {}).filter(([, v]) => v.granted).map(([k]) => k));
    box.appendChild(el("h2", { class: "h6", text: "Privacy and consent" }));
    box.appendChild(el("p", { class: "hp-note", text: "Each box stays unticked until you choose. Withdrawing a " +
      "consent deletes the information it covers. Deleting your account deletes all of it." }));
    purposes.forEach((p) => {
      const has = granted.has(p.purpose);
      const cb = el("input", { class: "form-check-input", type: "checkbox", id: "consent-" + p.purpose,
        "data-purpose": p.purpose, "data-version": p.notice_version });
      if (has) { cb.checked = true; cb.disabled = true; }
      const row = el("div", { class: "hp-consent" }, [
        el("div", { class: "form-check" }, [cb, el("label", { class: "form-check-label fw-semibold", for: cb.id,
          text: p.title + (has ? " (given)" : "") })]),
        el("p", { class: "hp-note mb-1", text: p.notice }),
        p.requires.length ? el("p", { class: "hp-note mb-1", text: "Needs first: " + p.requires.map(human).join(", ") }) : null,
      ]);
      if (has) {
        const w = button("Withdraw and delete", "btn-outline-danger", "button");
        w.setAttribute("data-withdraw", p.purpose);
        w.addEventListener("click", async () => {
          if (!global.confirm("Withdraw \"" + p.title + "\"? The information it covers will be deleted. This cannot be undone.")) return;
          await submit(ctx, () => ctx.api("POST", "/me/consents/" + p.purpose + "/withdraw", {}), "Consent withdrawn; data deleted.");
        });
        row.appendChild(w);
      }
      box.appendChild(row);
    });
    const give = button("Give selected consent", "btn-primary", "button");
    give.id = "giveConsent";
    give.addEventListener("click", async () => {
      const picked = Array.from(box.querySelectorAll("input[data-purpose]:checked:not(:disabled)"));
      if (!picked.length) { ctx.notify("Tick at least one box first.", "warning"); return; }
      for (const cb of picked) {   // in catalogue order, so prerequisites come first
        const ok = await submit(ctx, () => ctx.api("POST", "/me/consents", { purpose: cb.dataset.purpose,
          notice_version: cb.dataset.version, granted: true }));
        if (!ok) return;
      }
      ctx.notify("Consent recorded.", "success");
    });
    box.appendChild(give);
    return granted;
  }

  // ------------------------------------------------------------------------------------- completeness
  async function completeness(box, ctx) {
    const data = await ctx.api("GET", "/health/completeness");
    clear(box);
    box.appendChild(el("h2", { class: "h6", text: "What you have recorded" }));
    box.appendChild(el("p", { class: "hp-note", text: data.note }));
    const groups = {};
    data.items.forEach((i) => { (groups[i.section] = groups[i.section] || []).push(i); });
    const row = el("div", { class: "row g-2" });
    Object.entries(groups).forEach(([section, items]) => {
      row.appendChild(el("div", { class: "col-md-6 col-xl-4" }, [
        el("div", { class: "hp-label", text: human(section) }),
        el("ul", { class: "list-unstyled small mb-0" }, items.map((i) => el("li", {}, [
          el("span", { text: i.label + ": " }),
          el("span", { "data-state": i.state, text: human(i.state) + (i.last_recorded ? " (" + when(i.last_recorded) + ")" : "") }),
          i.pending_confirmation ? tag(i.pending_confirmation + " waiting for confirmation", "hp-tag-pending") : null,
        ]))),
      ]));
    });
    box.appendChild(row);
  }

  // --------------------------------------------------------------------------------------- entry forms
  function kindOf(ctx, key) { return ctx.catalogue.kinds.find((k) => k.kind === key); }

  function contextFields(kind) {
    const out = [];
    Object.entries(kind.context || {}).forEach(([f, opts]) => out.push(field(human(f), select("ctx:" + f, opts))));
    Object.entries(kind.context_ints || {}).forEach(([f, b]) => out.push(field(human(f), number("ctxi:" + f,
      { min: b[0], max: b[1], step: "1" }))));
    return out;
  }
  function readContext(form) {
    const ctxo = {};
    Array.from(form.elements).forEach((i) => {
      if (!i.name || i.value === "") return;
      if (i.name.startsWith("ctx:")) ctxo[i.name.slice(4)] = i.value;
      if (i.name.startsWith("ctxi:")) ctxo[i.name.slice(5)] = parseInt(i.value, 10);
    });
    return ctxo;
  }

  function bloodPressure(box, ctx) {
    clear(box);
    const k = kindOf(ctx, "blood_pressure");
    const form = el("form", { id: "bpForm", class: "row g-2" });
    const sys = number("systolic", { required: "required", min: 1, "aria-describedby": "bpHelp" });
    const dia = number("diastolic", { required: "required", min: 1 });
    const pulse = number("pulse", { min: 1 });
    const unit = select("unit", k.components[0].units, { blank: false, raw: true });
    form.append(
      el("div", { class: "col-4" }, [field("Systolic (upper)", sys)]),
      el("div", { class: "col-4" }, [field("Diastolic (lower)", dia)]),
      el("div", { class: "col-4" }, [field("Unit", unit)]),
      el("div", { class: "col-6" }, [field("Pulse (optional, /min)", pulse)]),
      el("div", { class: "col-6" }, [field("Measured at", datetime("measured_at"))]),
      el("div", { class: "col-6" }, [field("Method", select("method", k.methods, { blank: false }))]),
      ...contextFields(k).map((f) => el("div", { class: "col-6" }, [f])),
      el("div", { class: "col-12" }, [field("Note (optional)", textInput("note", 200))]),
      el("div", { class: "col-12" }, [button("Save blood pressure")]),
    );
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const at = isoFromLocal(form.elements.measured_at.value);
      const body = { kind: "blood_pressure", values: { systolic: sys.value, diastolic: dia.value }, unit: unit.value,
        measured_at: at, method: form.elements.method.value, context: readContext(form) };
      if (form.elements.note.value) body.note = form.elements.note.value;
      const pulseValue = pulse.value;
      await submit(ctx, async () => {
        const res = await ctx.api("POST", "/health/vitals", body);
        if (pulseValue) {
          await ctx.api("POST", "/health/vitals", { kind: "heart_rate", values: { value: pulseValue }, unit: "/min",
            measured_at: at, method: "blood_pressure_monitor" });
        }
        [sys, dia, pulse, form.elements.note].forEach((i) => { i.value = ""; });   // before the refresh redraws
        return res;
      }, pulseValue ? "Blood pressure and pulse saved." : "Blood pressure saved.");
    });
    box.append(el("h2", { class: "h6", text: "Blood pressure" }),
      el("p", { class: "hp-note", id: "bpHelp", text: "Type the numbers as your monitor shows them. They are saved " +
        "as reported by you and are not checked against any limit other than typing errors." }), form);
  }

  function measurement(box, ctx) {
    clear(box);
    const kinds = ctx.catalogue.kinds.filter((k) => k.kind !== "blood_pressure");
    const kindSel = select("kind", kinds.map((k) => k.kind), { blank: false });
    kindSel.id = "measureKind";
    const dyn = el("div", { class: "row g-2" });
    const form = el("form", { id: "measureForm" }, [field("Measurement", kindSel), dyn]);
    function draw() {
      clear(dyn);
      const k = kindOf(ctx, kindSel.value);
      dyn.append(
        el("div", { class: "col-6" }, [field(k.components[0].label, number("value", { required: "required", min: 0 }))]),
        el("div", { class: "col-6" }, [field("Unit", select("unit", k.components[0].units, { blank: false, raw: true }))]),
        el("div", { class: "col-6" }, [field("Measured at", datetime("measured_at"))]),
        el("div", { class: "col-6" }, [field("Method", select("method", k.methods, { blank: false }))]),
        ...contextFields(k).map((f) => el("div", { class: "col-6" }, [f])),
        el("div", { class: "col-12" }, [field("Note (optional)", textInput("note", 200))]),
        el("div", { class: "col-12" }, [button("Save measurement")]),
      );
    }
    kindSel.addEventListener("change", draw);
    draw();
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const f = form.elements;
      const body = { kind: kindSel.value, values: { value: f.value.value }, unit: f.unit.value,
        measured_at: isoFromLocal(f.measured_at.value), method: f.method.value, context: readContext(form) };
      if (f.note.value) body.note = f.note.value;
      await submit(ctx, async () => {
        const res = await ctx.api("POST", "/health/vitals", body);
        f.value.value = ""; f.note.value = "";   // cleared before the refresh, so nothing typed meanwhile is lost
        return res;
      }, human(body.kind) + " saved.");
    });
    box.append(el("h2", { class: "h6", text: "Heart rate, height, weight and other measurements" }), form);
  }

  // ----------------------------------------------------------------------------------- history table
  async function measurements(box, ctx) {
    const data = await ctx.api("GET", "/health/vitals?include_superseded=1");
    clear(box);
    box.appendChild(el("h2", { class: "h6", text: "Measurement history" }));
    if (!data.observations.length) {
      box.appendChild(el("p", { class: "hp-note", text: "Nothing recorded yet." }));
      return;
    }
    const tb = el("tbody");
    data.observations.forEach((o) => {
      const p = o.provenance;
      const actions = el("td", { class: "text-nowrap" });
      if (p.status === "current" && p.confirmation === "pending_confirmation") {
        const c = button("Confirm", "btn-outline-primary", "button");
        c.addEventListener("click", () => submit(ctx, () => ctx.api("POST", "/health/vitals/" + o.id + "/confirm", {}), "Confirmed."));
        actions.appendChild(c);
      }
      if (p.status === "current") {
        const fix = button("Correct", "btn-outline-secondary ms-1", "button");
        fix.addEventListener("click", () => correct(ctx, o));
        const del = button("Delete", "btn-outline-danger ms-1", "button");
        del.addEventListener("click", async () => {
          if (!global.confirm("Delete this measurement and all its earlier versions?")) return;
          await submit(ctx, () => ctx.api("DELETE", "/health/vitals/" + o.id), "Deleted.");
        });
        actions.append(fix, del);
      }
      tb.appendChild(el("tr", { "data-id": o.id, class: p.status === "superseded" ? "text-muted" : null }, [
        el("td", { text: when(o.measured_at) }),
        el("td", { text: o.label }),
        el("td", { class: p.status === "superseded" ? "hp-tag-superseded" : null, text: valueText(o.values) }),
        el("td", {}, [tag(human(p.source_kind)), p.confirmation === "pending_confirmation" ? tag("Waiting for confirmation", "hp-tag-pending") : null,
          p.status === "superseded" ? tag("Corrected") : null, el("div", { class: "hp-note", text: p.verification })]),
        el("td", { text: human(o.method || "unknown") }),
        actions,
      ]));
    });
    box.appendChild(el("div", { class: "table-responsive" }, [el("table", { class: "table table-sm hp-table", id: "measurementTable" }, [
      el("thead", {}, [el("tr", {}, ["When", "What", "Value", "Source", "Method", ""].map((h) => el("th", { text: h })))]), tb])]));
  }

  async function correct(ctx, o) {
    const comps = Object.keys(o.values);
    const values = {};
    for (const c of comps) {
      const v = global.prompt("Corrected " + c + " (" + o.values[c].unit + ")", o.values[c].value);
      if (v === null) return;
      values[c] = v;
    }
    const reason = global.prompt("Reason for the correction (optional)", "") || undefined;
    const unit = o.values[comps[0]].unit;
    await submit(ctx, () => ctx.api("POST", "/health/vitals/" + o.id + "/corrections", { values, unit,
      measured_at: o.measured_at, method: o.method, context: o.context, reason }), "Corrected. The original is kept as an earlier version.");
  }

  // -------------------------------------------------------------------------------------------- trend
  const SVG = "http://www.w3.org/2000/svg";
  const svgEl = (tag, attrs) => { const n = document.createElementNS(SVG, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v)); return n; };

  function chart(points, keys) {
    const W = 640, H = 240, L = 46, R = 12, T = 12, B = 34;
    const svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Trend chart" });
    const vals = points.flatMap((p) => keys.map((k) => parseFloat(p.values[k])));
    let lo = Math.min(...vals), hi = Math.max(...vals);
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.1; lo -= pad; hi += pad;
    const t0 = new Date(points[0].measured_at).getTime(), t1 = new Date(points[points.length - 1].measured_at).getTime();
    const x = (p) => (points.length === 1 || t1 === t0) ? (L + W - R) / 2 : L + (new Date(p.measured_at).getTime() - t0) / (t1 - t0) * (W - L - R);
    const y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
    for (let i = 0; i <= 4; i++) {
      const v = lo + (hi - lo) * i / 4;
      svg.appendChild(svgEl("line", { class: "grid", x1: L, x2: W - R, y1: y(v), y2: y(v) }));
      const t = svgEl("text", { class: "lbl", x: L - 6, y: y(v) + 4, "text-anchor": "end" });
      t.textContent = v.toFixed(Math.abs(hi - lo) < 10 ? 1 : 0); svg.appendChild(t);
    }
    svg.appendChild(svgEl("line", { class: "axis", x1: L, y1: H - B, x2: W - R, y2: H - B }));
    [points[0], points[points.length - 1]].forEach((p, i) => {
      const t = svgEl("text", { class: "lbl", x: x(p), y: H - B + 16, "text-anchor": i ? "end" : "start" });
      t.textContent = new Date(p.measured_at).toLocaleDateString(); svg.appendChild(t);
    });
    keys.forEach((k, ki) => {
      if (points.length > 1) svg.appendChild(svgEl("polyline", { class: "line-" + ki,
        points: points.map((p) => x(p) + "," + y(parseFloat(p.values[k]))).join(" ") }));
      points.forEach((p) => {
        const c = svgEl("circle", { class: "pt-" + ki, cx: x(p), cy: y(parseFloat(p.values[k])), r: 3.5 });
        const tt = svgEl("title"); tt.textContent = new Date(p.measured_at).toLocaleString() + ": " + p.values[k];
        c.appendChild(tt); svg.appendChild(c);
      });
    });
    return svg;
  }

  function trend(box, ctx) {
    clear(box);
    const kindSel = select("kind", ctx.catalogue.kinds.map((k) => k.kind), { blank: false });
    kindSel.id = "trendKind";
    const daysSel = el("select", { class: "form-select form-select-sm", id: "trendDays" },
      [["30", "Last 30 days"], ["90", "Last 90 days"], ["365", "Last year"], ["all", "All"]].map(([v, t]) => el("option", { value: v, text: t })));
    daysSel.value = "all";
    const out = el("div", { class: "hp-chart", id: "trendOut" });
    async function draw() {
      const data = await ctx.api("GET", "/health/trends?kind=" + kindSel.value + "&days=" + daysSel.value);
      clear(out);
      if (!data.points.length) { out.appendChild(el("p", { class: "hp-note", text: data.missing })); return; }
      const keys = Object.keys(data.series);
      out.appendChild(chart(data.points, keys));
      out.appendChild(el("div", { class: "hp-legend" }, keys.map((k, i) => el("span", { class: "k" + i,
        text: data.series[k].label + " (" + data.series[k].unit + ")" }))));
      const tb = el("tbody");
      keys.forEach((k) => {
        const s = data.series[k].summary;
        tb.appendChild(el("tr", {}, [el("td", { text: data.series[k].label }), el("td", { text: s.count }),
          el("td", { text: s.first.value }), el("td", { text: s.latest.value }), el("td", { text: s.min + "–" + s.max }),
          el("td", { text: s.mean }), el("td", { text: s.difference_latest_minus_first || "–" })]));
      });
      out.appendChild(el("table", { class: "table table-sm hp-table mt-2", id: "trendSummary" }, [el("thead", {}, [el("tr", {},
        ["", "Readings", "First", "Latest", "Range", "Mean", "Latest − first"].map((h) => el("th", { text: h })))]), tb]));
      out.appendChild(el("p", { class: "hp-note", text: data.note }));
      const first = Object.values(data.series)[0].summary;
      if (first.difference_note) out.appendChild(el("p", { class: "hp-note", text: first.difference_note }));
    }
    kindSel.addEventListener("change", draw);
    daysSel.addEventListener("change", draw);
    box.append(el("h2", { class: "h6", text: "Trends" }), el("div", { class: "row g-2 mb-2" }, [
      el("div", { class: "col-sm-6" }, [field("Measurement", kindSel)]), el("div", { class: "col-sm-6" }, [field("Period", daysSel)])]), out);
    return draw();
  }

  // -------------------------------------------------------------------------------------- calculations
  async function calculations(box, ctx) {
    const data = await ctx.api("GET", "/health/calculations");
    clear(box);
    box.appendChild(el("h2", { class: "h6", text: "Body mass index (calculated)" }));
    if (!data.calculations.length) {
      box.appendChild(el("p", { class: "hp-note", text: "Record a height and a weight to see the calculated BMI." }));
      return;
    }
    const c = data.calculations[0];
    box.append(
      el("p", { id: "bmiValue", class: "mb-1", text: "Latest: " + c.value + " " + c.unit + " (" + c.formula + ", " + c.formula_version + ")" }),
      el("p", { class: "hp-note mb-1", text: "From weight " + c.inputs[0].value + " kg (" + when(c.inputs[0].measured_at) +
        ") and height " + c.inputs[1].value + " cm (" + when(c.inputs[1].measured_at) + "). Calculated " + when(c.calculated_at) + "." }),
      el("ul", { class: "hp-note" }, c.limitations.map((t) => el("li", { text: t }))),
    );
  }

  // ----------------------------------------------------------------------------------------- lifestyle
  function specInput(name, spec) {
    const kind = spec[0];
    if (kind === "enum") return select(name, spec[1]);
    if (kind === "enums") {
      // multiple is set before any option exists, so nothing is pre-selected (a single select would pick the first)
      const s = el("select", { class: "form-select form-select-sm", name, multiple: "multiple", size: Math.min(4, spec[1].length) });
      spec[1].forEach((o) => s.appendChild(el("option", { value: o, text: human(o) })));
      return s;
    }
    if (kind === "text") return textInput(name, spec[1]);
    return number(name, { min: spec[1], max: spec[2], step: kind === "int" ? "1" : "any" });
  }
  function readSpec(form, schema) {
    const out = {};
    Object.entries(schema).forEach(([name, spec]) => {
      const i = form.elements[name];
      if (!i) return;
      if (spec[0] === "enums") { const v = Array.from(i.selectedOptions).map((o) => o.value); if (v.length) out[name] = v; return; }
      if (i.value === "") return;
      out[name] = spec[0] === "int" ? parseInt(i.value, 10) : i.value;
    });
    return out;
  }

  async function lifestyle(box, ctx, opts) {
    if (box._reload) return box._reload();   // the form is drawn once; a refresh only reloads the history
    opts = opts || {};
    const domains = Object.keys(ctx.catalogue.lifestyle);
    clear(box);
    box.appendChild(el("h2", { class: "h6", text: opts.title || "Lifestyle questionnaire" }));
    box.appendChild(el("p", { class: "hp-note", text: ctx.catalogue.lifestyle_notice }));
    const domSel = select("domain", domains, { blank: false });
    if (opts.domain) domSel.value = opts.domain;
    else if (box.dataset.domain) domSel.value = box.dataset.domain;   // keep the chosen topic across refreshes
    const dyn = el("div", { class: "row g-2" });
    const form = el("form", { "data-lifestyle": opts.domain || "any" });
    if (!opts.domain) form.appendChild(field("Topic", domSel));
    form.appendChild(dyn);
    const date = el("input", { class: "form-control form-control-sm", type: "date", name: "recorded_for",
      value: nowLocal().slice(0, 10) });
    function draw() {
      clear(dyn);
      Object.entries(ctx.catalogue.lifestyle[domSel.value]).forEach(([name, spec]) =>
        dyn.appendChild(el("div", { class: "col-sm-6" }, [field(human(name), specInput(name, spec))])));
      dyn.appendChild(el("div", { class: "col-sm-6" }, [field("For date", date)]));
      dyn.appendChild(el("div", { class: "col-12" }, [button("Save answers")]));
    }
    domSel.addEventListener("change", () => { box.dataset.domain = domSel.value; draw(); list(); });
    const hist = el("div");
    async function list() {
      const data = await ctx.api("GET", "/health/lifestyle?domain=" + domSel.value);
      clear(hist);
      if (!data.entries.length) { hist.appendChild(el("p", { class: "hp-note", text: "No answers recorded for this topic yet." })); return; }
      hist.appendChild(el("div", { class: "hp-label", text: "History" }));
      hist.appendChild(el("ul", { class: "small list-unstyled" }, data.entries.slice(0, 10).map((e) => {
        const del = button("Delete", "btn-link btn-sm p-0 ms-2", "button");
        del.addEventListener("click", () => submit(ctx, () => ctx.api("DELETE", "/health/lifestyle/" + e.id), "Deleted."));
        return el("li", {}, [el("span", { text: e.recorded_for + ": " + Object.entries(e.answers).map(([k, v]) =>
          human(k) + " " + (Array.isArray(v) ? v.map(human).join(", ") : human(v))).join("; ") }), del]);
      })));
    }
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const answers = readSpec(form, ctx.catalogue.lifestyle[domSel.value]);
      await submit(ctx, () => ctx.api("POST", "/health/lifestyle", { domain: domSel.value, recorded_for: date.value, answers }),
        "Answers saved.");
    });
    draw();
    box.append(form, hist);
    box._reload = list;
    await list();
  }

  // ------------------------------------------------------------------------------- medical / family
  async function medicalHistory(box, ctx) {
    if (box._reload) return box._reload();
    const cats = ctx.catalogue.history;
    clear(box);
    box.append(el("h2", { class: "h6", text: "Medical history" }), el("p", { class: "hp-note", text: ctx.catalogue.history_label +
      " Record only what you want to keep here. Medicines are listed for your own record; PreventVital never advises " +
      "starting, stopping or changing them." }));
    const catSel = select("category", Object.keys(cats), { blank: false });
    catSel.id = "historyCategory";
    const dyn = el("div", { class: "row g-2" });
    const form = el("form", { id: "historyForm" }, [field("Category", catSel), dyn]);
    function draw() {
      clear(dyn);
      Object.entries(cats[catSel.value]).forEach(([n, spec]) => dyn.appendChild(el("div", { class: "col-sm-6" }, [field(human(n), specInput(n, spec))])));
      const none = button("Nothing to report for this category", "btn-outline-secondary", "button");
      none.addEventListener("click", () => submit(ctx, () => ctx.api("POST", "/health/history", { category: catSel.value, none_reported: true }), "Saved."));
      dyn.appendChild(el("div", { class: "col-12 d-flex gap-2" }, [button("Add entry"), none]));
    }
    if (box.dataset.category) catSel.value = box.dataset.category;
    catSel.addEventListener("change", () => { box.dataset.category = catSel.value; draw(); });
    draw();
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      await submit(ctx, () => ctx.api("POST", "/health/history", { category: catSel.value, details: readSpec(form, cats[catSel.value]) }), "Saved.");
    });
    box.appendChild(form);
    const ul = el("ul", { class: "small mt-2", id: "historyList" });
    box.appendChild(ul);
    box._reload = async () => {
      const data = await ctx.api("GET", "/health/history");
      clear(ul);
      data.entries.forEach((e) => {
        const del = button("Delete", "btn-link btn-sm p-0 ms-2", "button");
        del.addEventListener("click", () => submit(ctx, () => ctx.api("DELETE", "/health/history/" + e.id), "Deleted."));
        ul.appendChild(el("li", {}, [tag(human(e.category)), el("span", { text: e.none_reported ? "Nothing to report (your answer)"
          : Object.entries(e.details).map(([k, v]) => human(k) + ": " + human(v)).join("; ") }), tag("Reported by you"), del]));
      });
    };
    return box._reload();
  }

  async function familyHistory(box, ctx) {
    if (box._reload) return box._reload();
    clear(box);
    box.append(el("h2", { class: "h6", text: "Family history" }), el("p", { class: "hp-note", text:
      "This is information about other people. Record only the relationship and the condition, never names." }));
    const form = el("form", { id: "familyForm", class: "row g-2" });
    Object.entries(ctx.catalogue.family).forEach(([n, spec]) => form.appendChild(el("div", { class: "col-sm-6 col-lg-4" }, [field(human(n), specInput(n, spec))])));
    form.appendChild(el("div", { class: "col-12" }, [button("Add family history entry")]));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      await submit(ctx, () => ctx.api("POST", "/health/family-history", { details: readSpec(form, ctx.catalogue.family) }), "Saved.");
    });
    const q = select("answer", ctx.catalogue.premature_cvd_answers);
    q.id = "prematureAnswer";
    q.addEventListener("change", () => q.value && submit(ctx, () => ctx.api("POST", "/health/family-history",
      { entry_type: "premature_cvd_answer", answer: q.value }), "Answer saved."));
    box.append(form, el("div", { class: "mt-3" }, [field(ctx.catalogue.premature_cvd_question, q),
      el("p", { class: "hp-note", text: "Your own answer. PreventVital does not decide what counts as \"young\"." })]));
    const ul = el("ul", { class: "small mt-2", id: "familyList" });
    box.appendChild(ul);
    box._reload = async () => {
      const data = await ctx.api("GET", "/health/family-history");
      const current = data.entries.find((e) => e.entry_type === "premature_cvd_answer");
      q.value = current ? current.answer : "";
      clear(ul);
      data.entries.filter((e) => e.entry_type === "relative_condition").forEach((e) => {
        const del = button("Delete", "btn-link btn-sm p-0 ms-2", "button");
        del.addEventListener("click", () => submit(ctx, () => ctx.api("DELETE", "/health/family-history/" + e.id), "Deleted."));
        const d = e.details;
        ul.appendChild(el("li", {}, [el("span", { text: human(d.relative) + ": " + human(d.condition_other || d.condition) +
          (d.age_at_onset !== undefined ? " (age " + d.age_at_onset + ")" : "") }), tag("Reported by you"), del]));
      });
    };
    return box._reload();
  }

  // --------------------------------------------------------------------------------------------- goals
  async function goals(box, ctx) {
    if (box._reload) return box._reload();
    clear(box);
    box.append(el("h2", { class: "h6", text: "Your goals" }), el("p", { class: "hp-note", text: "Goals are yours to set. " +
      "Blood pressure, heart rate and oxygen targets are not offered: those are for your clinician to decide." }));
    const metrics = ctx.catalogue.goal_metrics;
    const form = el("form", { id: "goalForm", class: "row g-2" }, [
      el("div", { class: "col-sm-6" }, [field("Goal", el("input", { class: "form-control form-control-sm", name: "title", maxlength: 80, required: "required" }))]),
      el("div", { class: "col-sm-6" }, [field("Category", select("category", ctx.catalogue.goal_categories, { blank: false }))]),
      el("div", { class: "col-sm-4" }, [field("Track (optional)", select("metric", Object.keys(metrics)))]),
      el("div", { class: "col-sm-4" }, [field("Direction", select("direction", ["at_least", "at_most"]))]),
      el("div", { class: "col-sm-4" }, [field("Your target", number("target_value"))]),
      el("div", { class: "col-12" }, [button("Add goal")]),
    ]);
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const f = form.elements;
      const body = { title: f.title.value, category: f.category.value };
      if (f.metric.value) Object.assign(body, { metric: f.metric.value, direction: f.direction.value, target_value: f.target_value.value });
      await submit(ctx, async () => { const r = await ctx.api("POST", "/health/goals", body); form.reset(); return r; }, "Goal added.");
    });
    box.appendChild(form);
    const list = el("div", { class: "mt-3", id: "goalList" });
    box.appendChild(list);
    box._reload = async () => { const data = await ctx.api("GET", "/health/goals"); clear(list); data.goals.forEach((g) => {
      const row = el("div", { class: "border rounded p-2 mb-2", "data-goal": g.id }, [
        el("div", { class: "fw-semibold", text: g.title }), el("div", {}, [tag(human(g.category)), tag(human(g.status))])]);
      if (g.progress) {
        const p = g.progress;
        row.appendChild(el("div", { class: "hp-progress", text: p.latest_value === null ? p.missing :
          "Latest: " + p.latest_value + " " + p.unit + " · your target: " + human(p.direction) + " " + p.target_value + " " + p.unit +
          (p.status === "target_reached" ? " · target you set is reached" : " · " + p.remaining + " " + p.unit + " to go") }));
        row.appendChild(el("div", { class: "hp-note", text: p.note }));
      }
      const sa = select("self_assessment", ["on_track", "partly", "not_this_time"], { blank: false });
      const ci = button("Check in", "btn-outline-primary", "button");
      ci.addEventListener("click", () => submit(ctx, () => ctx.api("POST", "/health/goals/" + g.id + "/checkins", { self_assessment: sa.value }), "Check-in saved."));
      const done = button(g.status === "active" ? "Mark completed" : "Reopen", "btn-outline-secondary", "button");
      done.addEventListener("click", () => submit(ctx, () => ctx.api("PATCH", "/health/goals/" + g.id, { status: g.status === "active" ? "completed" : "active" })));
      const del = button("Delete", "btn-outline-danger", "button");
      del.addEventListener("click", () => submit(ctx, () => ctx.api("DELETE", "/health/goals/" + g.id), "Goal deleted."));
      row.appendChild(el("div", { class: "d-flex flex-wrap gap-2 mt-1 align-items-center" }, [el("div", { class: "w-auto" }, [sa]), ci, done, del]));
      if (g.checkins && g.checkins.length) row.appendChild(el("div", { class: "hp-note", text: g.checkins.length + " check-in(s); last: " +
        human(g.checkins[0].self_assessment) + " on " + when(g.checkins[0].at) }));
      list.appendChild(row);
    }); };
    return box._reload();
  }

  // ----------------------------------------------------------------------------------------- readiness
  async function readiness(box, ctx) {
    const r = await ctx.api("GET", "/health/cvd-input-readiness");
    clear(box);
    box.append(el("h2", { class: "h6", text: "Information available for a future, clinically approved heart-risk assessment" }),
      el("p", { class: "hp-note", text: r.model_status_text }),
      el("p", { class: "small mb-1", text: "Recorded: " + (r.non_laboratory_model_inputs_recorded.map((k) => INPUT_TEXT[k] || k).join(", ") || "none") }),
      el("p", { class: "small mb-1", text: "Not recorded: " + (r.non_laboratory_model_inputs_missing.map((k) => INPUT_TEXT[k] || k).join(", ") || "none") }),
      el("ul", { class: "hp-note" }, r.notes.map((n) => el("li", { text: n }))));
  }

  function emergencyCard(container, resp) {
    clear(container);
    const blocks = (resp.blocks || []).flatMap((b) => [b.title ? el("div", { class: "fw-semibold", text: b.title }) : null,
      ...(b.items || b.steps || []).map((t) => el("div", { text: typeof t === "string" ? t : (t.text || "") })),
      b.text ? el("div", { text: b.text }) : null]);
    container.appendChild(el("section", { class: "hp-emergency-card", role: "alert", id: "emergencyAlert" }, [
      el("div", { class: "fw-bold", text: resp.title || "This may be an emergency. Call 112 now." }),
      resp.message ? el("p", { class: "mb-1", text: resp.message }) : null, ...blocks]));
    container.scrollIntoView({ behavior: "smooth" });
  }

  global.PreventVitalHealth = { privacy, completeness, bloodPressure, measurement, measurements, trend, calculations,
    lifestyle, medicalHistory, familyHistory, goals, readiness, emergencyCard };
})(window);
