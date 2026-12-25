"""Visual report export as a PDF (Phase 22, UX-16). Built on this server with PyMuPDF; nothing is sent anywhere.

The PDF repeats what the person's own confirmed report summary already shows: value and unit exactly as confirmed, the
range printed by the laboratory, the laboratory's own flag, the arithmetic comparison, dates, source and limits. It adds
no interpretation. It is returned to the signed-in owner as a download; no copy is stored and no link is created.
"""
from __future__ import annotations

import io
from html import escape

from ..core.db import utcnow

VERSION = "report-export-1.0.0"
COMPARISON = {"within": "Inside the printed range", "below": "Below the printed range",
              "above": "Above the printed range", "outside_expected": "Differs from the printed expected result",
              "unavailable": "Not compared"}
CSS = """
body {font-family: sans-serif; font-size: 9.5px; color: #1f1b2e;}
h1 {font-size: 18px; color: #4c2a9c; margin-bottom: 2px;}
h2 {font-size: 13px; color: #4c2a9c; margin-top: 12px; margin-bottom: 4px;}
p {margin-top: 2px; margin-bottom: 4px;}
.small {font-size: 8px; color: #55506a;}
.critical {font-weight: bold; color: #9f1239;}
.name {font-weight: bold;}
td, th {padding: 3px; vertical-align: top; text-align: left; border-bottom: 1px solid #d9d3ee;}
th {background-color: #f1edfb;}
"""


def _val(o: dict) -> str:
    v = f"{o.get('comparator') or ''}{o['value'] if o['value'] is not None else 'not recorded'}"
    return f"{v} {o['unit']}" if o.get("unit") else f"{v} (no unit recorded)"


def _previous(o: dict) -> str:
    from .compare import percent_change
    pc = o.get("previous_compatible")
    if not pc:
        return "History not available for this test"
    if pc["status"] == "no_previous":
        return "No earlier comparable result"
    if pc["status"] != "available" or not pc.get("change"):
        return "Not comparable with earlier results"
    p, c = pc["previous"], pc["change"]
    delta = c["delta"] if c["delta"].startswith("-") else "+" + c["delta"]
    pct = percent_change(p["value"], pc["current_plot_value"], c["unit"])["value"]
    return (f"{p['value']} {p['unit'] or ''} on {p['sample_date']}. Change: {delta} {c['unit'] or ''}"
            + (f" ({'' if pct.startswith('-') else '+'}{pct}%)" if pct else ""))


def html(summary: dict, *, provenance: dict[str, dict], generated_at: str, interpreted: bool = True) -> str:
    e = lambda v: escape(str(v if v not in (None, "") else "not recorded"))  # noqa: E731
    r, t = summary["report"], summary["totals"]
    out = ["<h1>Laboratory report summary</h1>",
           "<p class='small'>PreventVital. Made from results you confirmed. This is not a medical report, a diagnosis or a "
           "copy of the laboratory's document. Keep the original.</p>",
           f"<p><b>Laboratory:</b> {e(r['lab_name'])} &nbsp; <b>Sample date:</b> {e(r['sample_date'])} &nbsp; "
           f"<b>Confirmed by you:</b> {e((r['confirmed_at'] or '')[:10])}</p>"]
    by_id = {o["observation_id"]: o for o in summary["observations"]}
    if summary["lab_critical"]:
        names = ", ".join(e(by_id[i]["name"]) for i in summary["lab_critical"])
        out.append(f"<p class='critical'>The laboratory marked as critical: {names}. Contact your doctor or the laboratory "
                   "promptly. If you feel unwell, call 112.</p>")
    if not interpreted:         # the person's own values without any comparison or question made from them (RB-3)
        out.append(f"<p><b>{t['observations']}</b> results, exactly as you confirmed them. No comparison is shown: this function "
                   "has not been approved for use yet.</p>")
        out.append("<h2>Results</h2><table width='100%'><tr><th>Test</th><th>Your value</th><th>Range printed by the "
                   "laboratory</th><th>Laboratory flag</th></tr>")
        for o in summary["observations"]:
            out.append(f"<tr><td><span class='name'>{e(o['name_on_report'] or o['name'])}</span></td><td>{e(_val(o))}</td>"
                       f"<td>{e(o['reported_range'] or 'none printed')}</td>"
                       f"<td>{e(o['printed_flag_text'] or o['printed_flag'] or 'none printed')}</td></tr>")
        out.append(f"</table><p class='small'>Made {e(generated_at)} UTC. Export version {VERSION}. In an emergency call 112.</p>")
        return f"<html><body>{''.join(out)}</body></html>"
    outside = t["below"] + t["above"] + t["outside_expected"]
    out.append(f"<p><b>{t['observations']}</b> results: <b>{t['within']}</b> inside the printed range, <b>{outside}</b> "
               f"outside it, <b>{t['unavailable']}</b> not compared because information is missing or not comparable.</p>")
    out.append("<h2>Results</h2><table width='100%'><tr><th>Test</th><th>Your value</th><th>Range printed by the laboratory"
               "</th><th>Laboratory flag</th><th>Comparison</th><th>Previous comparable result</th><th>Source</th></tr>")
    for o in summary["observations"]:
        pv = provenance.get(o["observation_id"], {})
        flag = o["printed_flag_text"] or o["printed_flag"] or "none printed"
        printed = f"<br/><span class='small'>Printed as: {e(o['name_on_report'])}</span>" if o["name_on_report"] else ""
        src = f"Page {pv['page']}" if pv.get("page") else "Page not recorded"
        src += ", corrected by you" if pv.get("corrected") else ""
        out.append(f"<tr><td><span class='name'>{e(o['name'])}</span>{printed}</td><td>{e(_val(o))}</td>"
                   f"<td>{e(o['reported_range'] or 'none printed')}</td><td>{e(flag)}</td>"
                   f"<td>{COMPARISON[o['comparison']]}</td><td>{e(_previous(o))}</td><td>{e(src)}</td></tr>")
    out.append("</table>")
    if summary["missing_information"]:
        out.append("<h2>Missing information</h2><ul>" + "".join(f"<li>{e(m['text'])}</li>"
                                                                for m in summary["missing_information"]) + "</ul>")
    if summary["discussion_points"]:
        out.append("<h2>Questions for your doctor</h2><ul>" + "".join(f"<li>{e(d['text'])}</li>"
                                                                      for d in summary["discussion_points"]) + "</ul>")
    limits = {lim["text"] for o in summary["observations"] for lim in o["limitations"]}
    out.append("<h2>Limits</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in sorted(limits))
               + "<li>Changes are arithmetic only. They do not say whether a result got better or worse.</li>"
               + f"<li>{e(summary['notice'])}</li></ul>")
    out.append(f"<p class='small'>Made {e(generated_at)} UTC. Summary version {e(summary['summary_version'])}, export version "
               f"{VERSION}. In an emergency call 112.</p>")
    return f"<html><body>{''.join(out)}</body></html>"


def pdf(summary: dict, *, provenance: dict[str, dict], interpreted: bool = True) -> bytes:
    import pymupdf as fitz
    stamp = utcnow().strftime("%Y-%m-%d %H:%M")
    story = fitz.Story(html=html(summary, provenance=provenance, generated_at=stamp, interpreted=interpreted), user_css=CSS)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    page = fitz.paper_rect("a4-l")
    where = page + (36, 36, -36, -40)
    more, n = 1, 0
    while more and n < 60:  # a report has far fewer pages; the bound stops a layout that never converges
        n += 1
        dev = writer.begin_page(page)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    if more:
        raise RuntimeError("export layout did not finish")
    doc = fitz.open("pdf", buf.getvalue())
    for i, p in enumerate(doc, 1):
        p.insert_text((36, page.height - 20), f"PreventVital report summary, page {i} of {len(doc)}. Not a diagnosis.",
                      fontsize=7.5, color=(0.33, 0.31, 0.42))
    doc.set_metadata({"title": "Laboratory report summary", "producer": "PreventVital", "creator": VERSION})
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out
