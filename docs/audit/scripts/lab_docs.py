"""Fresh exploratory laboratory documents for the audit (synthetic, invented people, laboratories and values).

    python docs/audit/scripts/lab_docs.py freeze            # writes datasets/lab_docs_v1.json (expected rows) + hash
    python docs/audit/scripts/lab_docs.py run OUT.json      # runs the frozen baseline once
Author: AI developer agent (also the implementer): not independent, not clinically validated. Page designs were
written for this audit without reusing the generators of tools/ocr_benchmark*.py or tools/lab_samples.py.
"""
import hashlib, io, json, random, sys
from pathlib import Path
sys.path[:0] = ["."]
import pymupdf
D = Path("docs/audit/datasets/lab_docs_v1.json")
C = lambda t, n, v, u, r: {"test": t, "name": n, "value": v, "unit": u, "range": r}   # noqa: E731
A = [C("hba1c", "Glycosylated Haemoglobin (HbA1c)", "7.3", "%", "4.0-5.6"), C("glucose_fasting", "Glucose - Fasting", "131", "mg/dl", "70-99"),
     C(None, "Glucose - Post Prandial", "204", "mg/dl", "70-140"), C("creatinine", "Creatinine, Serum", "0.92", "mg/dl", "0.60-1.10"),
     C(None, "Blood Urea Nitrogen", "13.1", "mg/dl", "7.0-18.0"), C(None, "Uric Acid", "5.7", "mg/dl", "2.6-6.0")]
B = [C("cholesterol_total", "Cholesterol, Total", "226", "mg/dL", "Upto 200"), C("triglycerides", "Triglyceride", "187", "mg/dL", "Upto 150"),
     C("hdl_cholesterol", "HDL Cholesterol - Direct", "39", "mg/dL", "40-60"), C("ldl_cholesterol", "LDL Cholesterol - Calculated", "149.6", "mg/dL", "Upto 100"),
     C(None, "VLDL Cholesterol", "37.4", "mg/dL", "10-30"), C(None, "Non-HDL Cholesterol", "187", "mg/dL", "Upto 130")]
H = [C("hemoglobin", "Hemoglobin", "10.8", "gm/dl", "12.0-15.0"), C(None, "Total Leucocyte Count", "7,400", "/cumm", "4,000-10,000"),
     C(None, "Platelet Count", "2.61", "lakh/cumm", "1.50-4.10"), C(None, "Packed Cell Volume", "33.9", "%", "36.0-46.0"),
     C(None, "Neutrophils", "61", "%", "40-80")]
T = [C("tsh", "Thyroid Stimulating Hormone (TSH)", "6.84", "uIU/ml", "0.35-4.94"), C(None, "Total T3", "1.02", "ng/ml", "0.58-1.59"),
     C(None, "Total T4", "7.10", "ug/dl", "4.87-11.72"), C("vitamin_d_25oh", "25-OH Vitamin D (Total)", "14.2", "ng/ml", "30.0-100.0"),
     C("vitamin_b12", "Vitamin B-12", "178", "pg/ml", "187-883")]
L = [C("alt", "S.G.P.T. (ALT)", "71", "IU/L", "0-45"), C("ast", "S.G.O.T. (AST)", "52", "IU/L", "0-40"), C(None, "Alkaline Phosphatase", "96", "IU/L", "40-129"),
     C(None, "Bilirubin - Total", "0.84", "mg/dl", "0.20-1.20"), C(None, "Albumin", "4.2", "g/dl", "3.5-5.2")]
DOCS = [(f"{n}_{lay}_{how}", lay, how, rows) for n, rows in (("sugar", A), ("lipid", B), ("blood", H), ("thyroid", T), ("liver", L))
        for lay, how in (("sections", "pdf"), ("dotted", "pdf"), ("range_first", "pdf"), ("sections", "scan"), ("sections", "photo"))]

def page(lay, rows):
    d = pymupdf.open(); p = d.new_page(width=595, height=842); t = lambda x, y, s, z=9.5, f="helv": p.insert_text((x, y), s, fontsize=z, fontname=f)
    t(40, 50, "NILGIRI TEST LAB (SYNTHETIC)", 14, "hebo"); t(40, 66, "Report of synthetic sample. Not a real person.", 8)
    t(40, 92, "Name : Test Person Q"); t(330, 92, "Reg. No : 000-SYN"); t(40, 107, "Age / Gender : 47 Years / Female"); t(330, 107, "Collected On : 09-Nov-2026 08:14")
    y = 142
    if lay == "sections":
        for x, s in zip((40, 262, 330, 420), ("INVESTIGATION", "RESULT", "UNITS", "BIOLOGICAL REF. INTERVAL")): t(x, y, s, 9, "hebo")
        y += 18; t(40, y, "BIOCHEMISTRY", 10, "hebo"); y += 18
        for i, r in enumerate(rows):
            for x, s in zip((48, 262, 330, 420), (r["name"], r["value"], r["unit"], r["range"])): t(x, y, s, 9.5, "hebo" if x == 262 else "helv")
            y += 11; t(56, y, "Method: Automated analyser", 6.5); y += 17
    elif lay == "dotted":
        for r in rows:
            t(40, y, r["name"] + " " + "." * (58 - len(r["name"]))); t(330, y, f'{r["value"]} {r["unit"]}'); t(440, y, f'(Normal: {r["range"]})'); y += 21
    else:
        for x, s in zip((40, 250, 360, 450), ("Test", "Reference", "Unit", "Observed Value")): t(x, y, s, 9, "hebo")
        y += 20
        for r in rows:
            for x, s in zip((40, 250, 360, 450), (r["name"], r["range"], r["unit"], r["value"])): t(x, y, s)
            y += 20
    t(40, y + 24, "Please correlate clinically. End of report.", 8); return d

def render(lay, how, rows, seed):
    d = page(lay, rows)
    if how == "pdf": return d.tobytes(), "pdf"
    from PIL import Image, ImageFilter
    px = d[0].get_pixmap(dpi=200 if how == "scan" else 170); im = Image.frombytes("RGB", (px.width, px.height), px.samples); rnd = random.Random(seed)
    if how == "scan":
        im = im.convert("L").rotate(rnd.uniform(-1.2, 1.2), expand=True, fillcolor=250).filter(ImageFilter.GaussianBlur(0.5)); b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue(), "png"
    w, h = im.size; im = im.transform((w, h), Image.PERSPECTIVE, (1.02, 0.02, -12, 0.012, 1.01, -8, 0.00001, 0.00002), Image.BICUBIC, fillcolor=(120, 110, 100))
    shade = Image.linear_gradient("L").resize((w, h)).point(lambda v: 150 + v * 105 // 255); im = Image.composite(im, Image.new("RGB", (w, h)), shade).filter(ImageFilter.GaussianBlur(0.8))
    b = io.BytesIO(); im.save(b, "JPEG", quality=70); return b.getvalue(), "jpeg"

if __name__ == "__main__":
    spec = {"version": "lab_docs_v1", "author": "AI developer agent; synthetic; not independent", "documents": [{"id": i, "layout": l, "render": h, "rows": r} for i, l, h, r in DOCS]}
    if sys.argv[1] == "freeze":
        D.write_text(json.dumps(spec, indent=0) + "\n"); print(hashlib.sha256(D.read_bytes()).hexdigest(), len(DOCS), sum(len(r) for *_, r in DOCS)); sys.exit()
    assert json.loads(D.read_text()) == spec, "documents changed after freezing"
    import concurrent.futures as cf
    def one(a):
        sys.path[:0] = ["tools"]; import evaluate_phase21 as E
        n, (i, l, h, rows) = a; data, kind = render(l, h, rows, n); o = E.run_v2(data, f"x.{kind}"); return i, o
    norm = lambda s: "".join(str(s or "").lower().replace("µ", "u").split()); out = []  # noqa: E731
    with cf.ProcessPoolExecutor(4) as ex:
        for (i, l, h, rows), (_, o) in zip(DOCS, ex.map(one, enumerate(DOCS))):
            obs = o["observations"]; used = set(); rec = []
            for r in rows:
                key = norm(r["name"])
                m = next((k for k, x in enumerate(obs) if k not in used and (norm(x["name"]) == key or norm(x["name"]).startswith(key[:8]))), None)
                if m is None: rec.append({"name": r["name"], "found": False, "test": r["test"]}); continue
                used.add(m); x = obs[m]
                rec.append({"name": r["name"], "found": True, "test": r["test"], "mapped": x["test_id"], "value_ok": norm(x["value"]) == norm(r["value"]), "unit_ok": norm(x["unit"]) == norm(r["unit"]),
                            "range_ok": norm(x["range"]).replace("–", "-") == norm(r["range"]), "review": x["needs_review"], "read": [x["value"], x["unit"], x["range"]]})
            out.append({"id": i, "layout": l, "render": h, "failed": o["failed"], "extra": [[x["name"], x["value"]] for k, x in enumerate(obs) if k not in used], "rows": rec})
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")
    for lay, how in sorted({(d["layout"], d["render"]) for d in out}):
        g = [r for d in out if (d["layout"], d["render"]) == (lay, how) for r in d["rows"]]; f = [r for r in g if r["found"]]
        print(lay, how, "rows", len(g), "found", len(f), "value", sum(r["value_ok"] for r in f), "unit", sum(r["unit_ok"] for r in f), "range", sum(r["range_ok"] for r in f),
              "wrong value not flagged", sum(not r["value_ok"] and not r["review"] for r in f), "wrong test", sum(r["mapped"] != r["test"] for r in f), "extra", sum(len(d["extra"]) for d in out if (d["layout"], d["render"]) == (lay, how)), "failed", sum(bool(d["failed"]) for d in out if (d["layout"], d["render"]) == (lay, how)))
