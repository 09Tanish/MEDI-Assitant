"""Which distortion makes a readable photo unreadable for the frozen baseline? One factor at a time."""
import io, json, sys; sys.path[:0] = [".", "tools", "docs/audit/scripts"]
import evaluate_phase21 as E, lab_docs as L
from PIL import Image, ImageFilter
px = L.page("sections", L.A)[0].get_pixmap(dpi=170); im = Image.frombytes("RGB", (px.width, px.height), px.samples); w, h = im.size
def enc(i): b = io.BytesIO(); i.save(b, "JPEG", quality=70); return b.getvalue()
persp = lambda i: i.transform((w, h), Image.PERSPECTIVE, (1.02, 0.02, -12, 0.012, 1.01, -8, 0.00001, 0.00002), Image.BICUBIC, fillcolor=(120, 110, 100))   # noqa: E731
def shade(i, lo): return Image.composite(i, Image.new("RGB", (w, h)), Image.linear_gradient("L").resize((w, h)).point(lambda v: lo + v * (255 - lo) // 255))
out = {}
for n, i in {"clean": im, "blur": im.filter(ImageFilter.GaussianBlur(0.8)), "slight perspective": persp(im), "shadow 150": shade(im, 150), "shadow 200": shade(im, 200), "shadow 230": shade(im, 230), "rotated 1 degree": im.rotate(1, fillcolor=(120, 110, 100)), "perspective, white background": im.transform((w, h), Image.PERSPECTIVE, (1.02, 0.02, -12, 0.012, 1.01, -8, 0.00001, 0.00002), Image.BICUBIC, fillcolor=(255, 255, 255))}.items():
    o = E.run_v2(enc(i), "x.jpeg"); out[n] = {"failed": o["failed"], "rows_of_6": len(o["observations"]), "values_right": sum(x["value"] == r["value"] for x in o["observations"] for r in L.A if x["name"].startswith(r["name"][:8]) and x["value"] == r["value"])}
print(json.dumps(out, indent=1))
