"""A form as one page for the browser, for people outside the project who grade or label without spreadsheet software.

The page works without a network, sends nothing and stores nothing: "Save" writes the filled-in CSV file, which the kits
read (`grading_kit.py`, `conversation_kit.py`). It holds only what is in the CSV form.
"""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>@TITLE@</title><style>
:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:16px 16px 110px}
section{border:1px solid #8886;border-radius:10px;padding:12px 16px;margin:14px 0}p{white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0}
b{font-size:.85rem}fieldset{border:0;padding:0;margin:8px 0}legend{font-weight:600}label.o{display:inline-flex;gap:6px;align-items:center;min-height:44px;margin-right:16px}
input[type=radio]{width:20px;height:20px}label.t{display:block;font-size:.9rem}input[type=text]{width:100%;box-sizing:border-box;min-height:44px;font:inherit}
.open{border-color:#c2410c;border-width:2px}footer{position:fixed;inset:auto 0 0;background:Canvas;border-top:1px solid #8886;padding:10px 16px}
button{font:inherit;min-height:44px;padding:0 18px}</style></head><body>
<header><h1>@TITLE@</h1><p>@GUIDE@</p><p><strong>Nothing is sent or kept by this page. Save before you close it.</strong></p></header><main id="m"></main>
<footer><button id="s" type="button">Save</button> <span id="n" role="status"></span></footer>
<script type="application/json" id="d">@DATA@</script><script>
"use strict";const D=JSON.parse(document.getElementById("d").textContent),m=document.getElementById("m"),n=document.getElementById("n");
const E=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};let saved=true;
D.rows.forEach((r,i)=>{const s=E("section");s.setAttribute("aria-label","Item "+(i+1));
D.columns.forEach((c,k)=>{if(c===D.answer||D.free.includes(c)||r[k]==="")return;s.append(E("b",c.replace(/_/g," ")),E("p",r[k]))});
const f=E("fieldset");f.append(E("legend",D.answer));D.options.forEach(o=>{const l=E("label",null,"o"),b=document.createElement("input");b.type="radio";b.name="q"+i;b.value=o;
b.onchange=()=>{r[D.columns.indexOf(D.answer)]=o;saved=false;count()};l.append(b,o);f.append(l)});s.append(f);
D.free.forEach(c=>{const l=E("label",c.replace(/_/g," ")+" (optional)","t"),b=document.createElement("input");b.type="text";b.oninput=()=>{r[D.columns.indexOf(c)]=b.value;saved=false};l.append(b);s.append(l)});m.append(s)});
const count=()=>{const a=D.columns.indexOf(D.answer),k=D.rows.filter(r=>r[a]).length;[...m.children].forEach((s,i)=>s.classList.toggle("open",!D.rows[i][a]));n.textContent=k+" of "+D.rows.length+" done"+(k<D.rows.length?". A form with a gap is not accepted.":".")};
document.getElementById("s").onclick=()=>{const q=v=>'"'+String(v).replace(/"/g,'""')+'"',a=E("a");
a.href=URL.createObjectURL(new Blob(["\\ufeff"+[D.columns,...D.rows].map(r=>r.map(q).join(",")).join("\\r\\n")+"\\r\\n"],{type:"text/csv"}));a.download=D.file;a.click();saved=true};
addEventListener("beforeunload",e=>{if(!saved)e.preventDefault()});count();
</script></body></html>
"""


def write(form: Path, title: str, guide: str, answer: str, options: tuple[str, ...], free: tuple[str, ...]) -> Path:
    """Writes the page beside an empty CSV form. Nothing is preselected."""
    with open(form, encoding="utf-8-sig", newline="") as fh:
        columns, *rows = csv.reader(fh)
    data = {"columns": columns, "rows": rows, "answer": answer, "options": list(options), "free": list(free), "file": form.name}
    page = form.with_suffix(".html")
    text = PAGE.replace("@TITLE@", html.escape(title)).replace("@GUIDE@", html.escape(guide))
    page.write_text(text.replace("@DATA@", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    return page
