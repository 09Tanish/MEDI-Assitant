/*
 * Reusable Vital Score dashboard component (PR 5).
 *
 *   PreventVitalScore.mount(container, { fetchJson })
 *
 * `fetchJson(path)` must GET an /api/v1 path with the user's session and resolve to parsed JSON
 * (rejecting with err.status / err.data on failure). The component renders the score or the
 * unavailable state, domains, calculation date, confidence and coverage, parameters used and missing,
 * history, explanation and clinical validation status. All text uses textContent; charts are SVG
 * built with DOM calls (no inline styles or scripts, CSP-safe). It never colours a score as good or bad.
 */
(function (global) {
  "use strict";
  const SVG = "http://www.w3.org/2000/svg";
  const el = (tag, props, children) => {
    const n = document.createElement(tag);
    Object.entries(props || {}).forEach(([k, v]) => {
      if (v === null || v === undefined) return;
      if (k === "text") n.textContent = v; else if (k === "class") n.className = v; else n.setAttribute(k, v);
    });
    (children || []).forEach((c) => c && n.appendChild(c));
    return n;
  };
  const svgEl = (tag, attrs) => {
    const n = document.createElementNS(SVG, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    return n;
  };
  const pct = (x) => (x === null || x === undefined ? "–" : Math.round(parseFloat(x) * 100) + "%");
  const fmtDate = (iso) => (iso ? iso.slice(0, 10) : "–");
  const REASONS = {
    missing: "no confirmed result", outside_recency_window: "result too old for this formula",
    missing_sample_date: "no sample date", future_sample_date: "sample date after calculation date",
    censored_value: "reported as a limit (e.g. <)", unit_incompatible: "unit not usable by this formula",
    value_outside_normalization_range: "value outside the formula's defined range", not_numeric: "not a number",
  };

  function banner(data) {
    if (!data.demonstration) return null;
    return el("div", { class: "vs-demo-banner", role: "note", text: data.demonstration_label });
  }

  function validation(v) {
    const box = el("div", { class: "vs-validation" });
    if (!v) return box;
    if (v.status === "synthetic_demonstration") {
      box.appendChild(el("p", { text: "Clinical validation: none. This is a synthetic demonstration formula." }));
    } else if (v.status === "clinician_approved_configuration") {
      box.appendChild(el("p", { text: "Scoring configuration approved by " + v.approved_by + " on " +
        fmtDate(v.approval_date) + ". Approval of a configuration is not a diagnosis or a health assessment." }));
    } else {
      box.appendChild(el("p", { text: "No clinically approved scoring methodology is configured." }));
    }
    return box;
  }

  function gauge(score, scale) {
    const min = parseFloat(scale.min), max = parseFloat(scale.max);
    const frac = Math.max(0, Math.min(1, (parseFloat(score) - min) / (max - min)));
    const svg = svgEl("svg", { class: "vs-gauge", viewBox: "0 0 200 24", role: "img", preserveAspectRatio: "xMinYMid meet",
      "aria-label": "Score " + score + " on a scale of " + scale.min + " to " + scale.max });
    svg.appendChild(svgEl("rect", { class: "vs-track", x: 0, y: 8, width: 200, height: 8, rx: 4 }));
    svg.appendChild(svgEl("rect", { class: "vs-fill", x: 0, y: 8, width: (200 * frac).toFixed(1), height: 8, rx: 4 }));
    return svg;
  }

  function header(data) {
    const wrap = el("section", { class: "vs-header" });
    if (data.overall_score === null || data.overall_score === undefined) {
      const msg = data.status === "scoring_configuration_unavailable" ? data.message
        : data.status === "not_applicable" ? "No score: this formula does not apply to your profile."
        : "No overall score: not enough usable confirmed results for this formula. This is a data gap, not a health assessment.";
      wrap.appendChild(el("div", { class: "vs-unavailable", role: "status" }, [
        el("div", { class: "vs-unavailable-title", text: "Vital Score unavailable" }),
        el("p", { text: msg }),
        data.note ? el("p", { class: "vs-muted", text: data.note }) : null,
      ]));
      return wrap;
    }
    wrap.appendChild(el("div", { class: "vs-score-row" }, [
      el("div", { class: "vs-score", text: data.overall_score }),
      el("div", { class: "vs-scale", text: "on a " + data.scale.min + "–" + data.scale.max + " scale" }),
    ]));
    wrap.appendChild(gauge(data.overall_score, data.scale));
    return wrap;
  }

  function meta(data) {
    if (!data.coverage) return null;
    const c = data.coverage;
    const dl = el("dl", { class: "vs-meta" });
    const add = (k, v) => { dl.appendChild(el("dt", { text: k })); dl.appendChild(el("dd", { text: v })); };
    add("Calculated", fmtDate(data.calculated_at) + " (results up to " + data.as_of + ")");
    add("Input coverage", c.parameters_used + " of " + c.parameters_configured + " parameters · " +
      c.domains_scored + " of " + c.domains_configured + " domains · " + pct(c.value) + " weighted");
    add("Confidence", (data.confidence && data.confidence.label ? data.confidence.label + " · " : "") +
      "measured as input coverage " + pct(data.confidence && data.confidence.coverage));
    add("Formula", data.formula.formula_id + " v" + data.formula.version + " · engine " + data.formula.engine_version);
    return dl;
  }

  function domains(data) {
    if (!data.domains || !data.domains.length) return null;
    const box = el("section", { class: "vs-domains" }, [el("h3", { text: "Domains" })]);
    data.domains.forEach((d) => {
      const row = el("div", { class: "vs-domain" }, [
        el("div", { class: "vs-domain-head" }, [
          el("span", { class: "vs-domain-label", text: d.label }),
          el("span", { class: "vs-domain-score", text: d.score === null ? "not scored" : d.score }),
        ]),
        d.score === null ? null : gauge(d.score, data.scale),
        el("div", { class: "vs-muted", text: d.parameters_used + " of " + d.parameters_configured +
          " parameters · coverage " + pct(d.coverage) }),
      ]);
      box.appendChild(row);
    });
    return box;
  }

  function parameters(data) {
    if (!data.parameters) return null;
    const used = data.parameters.filter((p) => p.used);
    const missing = data.parameters.filter((p) => !p.used);
    const box = el("section", { class: "vs-params" }, [el("h3", { text: "Results used" })]);
    if (!used.length) box.appendChild(el("p", { class: "vs-muted", text: "None." }));
    else {
      const tb = el("tbody");
      used.forEach((p) => tb.appendChild(el("tr", {}, [
        el("td", { text: p.label }), el("td", { text: p.value_used + " " + p.unit }),
        el("td", { text: p.input && p.input.sample_date }), el("td", { text: p.parameter_score }),
        el("td", { text: p.contribution_to_overall === null ? "–" : p.contribution_to_overall }),
      ])));
      box.appendChild(el("table", { class: "table table-sm vs-table" }, [
        el("thead", {}, [el("tr", {}, ["Test", "Value used", "Sample date", "Parameter score", "Points in overall"]
          .map((h) => el("th", { text: h })))]), tb]));
    }
    if (missing.length) {
      box.appendChild(el("h3", { text: "Not used" }));
      box.appendChild(el("ul", { class: "vs-missing" }, missing.map((p) =>
        el("li", { text: p.label + " (" + p.domain + "): " + (REASONS[p.excluded_reason] || p.excluded_reason) }))));
      if (data.missing_data_note) box.appendChild(el("p", { class: "vs-muted", text: data.missing_data_note }));
    }
    return box;
  }

  function historyChart(hist) {
    const pts = hist.snapshots.filter((s) => s.overall_score !== null);
    const box = el("section", { class: "vs-history" }, [el("h3", { text: "History" })]);
    if (!pts.length) { box.appendChild(el("p", { class: "vs-muted", text: "No stored scores yet." })); return box; }
    const W = 600, H = 160, L = 36, R = 12, T = 10, B = 30;
    const min = parseFloat(pts[0].scale.min), max = parseFloat(pts[0].scale.max);
    const x = (i) => (pts.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (pts.length - 1));
    const y = (v) => T + (1 - (v - min) / (max - min)) * (H - T - B);
    const svg = svgEl("svg", { class: "vs-chart", viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": "Stored scores in date order" });
    svg.appendChild(svgEl("line", { class: "vs-axis", x1: L, y1: H - B, x2: W - R, y2: H - B }));
    svg.appendChild(svgEl("line", { class: "vs-axis", x1: L, y1: T, x2: L, y2: H - B }));
    [min, max].forEach((v) => { const t = svgEl("text", { class: "vs-lbl", x: L - 4, y: y(v) + 4, "text-anchor": "end" });
      t.textContent = String(v); svg.appendChild(t); });
    // Points from different formula versions are not joined: they are not comparable.
    for (let i = 1; i < pts.length; i++) {
      if (pts[i].formula.formula_id === pts[i - 1].formula.formula_id && pts[i].formula.version === pts[i - 1].formula.version) {
        svg.appendChild(svgEl("line", { class: "vs-line", x1: x(i - 1), y1: y(parseFloat(pts[i - 1].overall_score)),
          x2: x(i), y2: y(parseFloat(pts[i].overall_score)) }));
      }
    }
    pts.forEach((p, i) => {
      const c = svgEl("circle", { class: "vs-pt", cx: x(i), cy: y(parseFloat(p.overall_score)), r: 4 });
      const tip = svgEl("title"); tip.textContent = p.as_of + ": " + p.overall_score + " (" + p.formula.formula_id + " v" + p.formula.version + ")";
      c.appendChild(tip); svg.appendChild(c);
      const d = svgEl("text", { class: "vs-lbl", x: x(i), y: H - B + 16, "text-anchor": "middle" });
      d.textContent = p.as_of; svg.appendChild(d);
    });
    box.appendChild(svg);
    const tb = el("tbody");
    hist.snapshots.slice().reverse().forEach((s) => {
      const ch = s.change_from_previous;
      tb.appendChild(el("tr", {}, [el("td", { text: fmtDate(s.calculated_at) }),
        el("td", { text: s.overall_score === null ? "no score" : s.overall_score }),
        el("td", { text: !ch ? "–" : ch.comparable ? ch.delta : "not comparable (" + ch.reason.replace(/_/g, " ") + ")" }),
        el("td", { text: s.formula.formula_id + " v" + s.formula.version + (s.demonstration ? " (demo)" : "") })]));
    });
    box.appendChild(el("table", { class: "table table-sm vs-table" }, [el("thead", {}, [el("tr", {},
      ["Calculated", "Score", "Change", "Formula"].map((h) => el("th", { text: h })))]), tb]));
    box.appendChild(el("p", { class: "vs-muted", text: hist.change_note }));
    return box;
  }

  function explanation(data) {
    if (!data.explanation) return null;
    return el("section", { class: "vs-explain" }, [el("h3", { text: "How this was calculated" }),
      el("ul", {}, data.explanation.map((t) => el("li", { text: t }))),
      el("h3", { text: "Limitations" }), el("ul", { class: "vs-muted" }, (data.limitations || []).map((t) => el("li", { text: t })))]);
  }

  async function mount(container, opts) {
    const fetchJson = opts.fetchJson;
    container.replaceChildren(el("p", { class: "vs-muted", text: "Loading Vital Score…" }));
    let data, hist = null;
    try {
      data = await fetchJson("/vital-score");
      if (data.status !== "scoring_configuration_unavailable") hist = await fetchJson("/vital-score/history");
    } catch (e) {
      container.replaceChildren(el("div", { class: "alert alert-warning", text:
        e.status === 403 ? "Consent to store health information and process lab reports is needed to show a Vital Score."
          : "The Vital Score could not be loaded." }));
      return;
    }
    const root = el("div", { class: "vs-card" }, [
      banner(data),
      el("h2", { class: "vs-title", text: "Vital Score" }),
      header(data), meta(data), validation(data.clinical_validation), domains(data), parameters(data),
      hist ? historyChart(hist) : null, explanation(data), banner(data),
    ]);
    container.replaceChildren(root);
    return data;
  }

  global.PreventVitalScore = { mount };
})(window);
