"""
The fixed files below static/ (OPT-01): compressed when the browser can take it, and kept for a year when the name of a
file changes with its content.

Only these files are compressed, never an answer of the API or a page: compressing text that holds a secret next to text
that somebody else chose lets the secret be guessed from the size of the answer (BREACH).
"""
from __future__ import annotations

import gzip
import os
import re

from flask import Flask, request, send_from_directory
from werkzeug.wrappers import Response
from werkzeug.security import safe_join

COMPRESSIBLE = (".js", ".css", ".svg", ".json", ".html", ".txt", ".map", ".webmanifest")
SMALLEST = 1024                 # below this, the headers outweigh the saving
# What Vite puts into the name: eight characters that follow from the content. Only below app/assets/.
HASHED = re.compile(r"^app/assets/.+-[A-Za-z0-9_-]{8}\.[A-Za-z0-9]+$")
KEEP = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"         # may be stored, has to be asked about before each use


def init_static(app: Flask) -> None:
    """Replace Flask's view for /static/<path>. What may be served at all is still decided before (server.py)."""
    ready: dict[str, tuple[int, int, bytes]] = {}      # path -> (modified, size, compressed); only files that exist

    def compressed(path: str) -> bytes:
        stat = os.stat(path)
        kept = ready.get(path)
        if kept is None or kept[:2] != (stat.st_mtime_ns, stat.st_size):
            with open(path, "rb") as f:
                kept = ready[path] = (stat.st_mtime_ns, stat.st_size, gzip.compress(f.read(), 9, mtime=0))
        return kept[2]

    root = str(app.static_folder)

    def serve(filename: str) -> Response:
        resp: Response = send_from_directory(root, filename)      # 404 outside the folder; ETag, ranges, HEAD
        cache = KEEP if HASHED.match(filename) else REVALIDATE
        if filename.endswith(COMPRESSIBLE):
            resp.vary.add("Accept-Encoding")
            path = safe_join(root, filename)
            # A part of a file (Range) is a part of the file as it is, so it is never compressed.
            if (resp.status_code in (200, 304) and path and "Range" not in request.headers
                    and request.accept_encodings["gzip"] > 0 and os.path.getsize(path) >= SMALLEST):
                resp = _gzipped(resp, compressed(path))
        resp.headers["Cache-Control"] = cache
        resp.headers.pop("Expires", None)
        return resp

    def _gzipped(plain: Response, body: bytes) -> Response:
        resp = Response(body, mimetype=plain.mimetype, content_type=plain.content_type)
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Vary"] = "Accept-Encoding"
        resp.last_modified = plain.last_modified
        tag, weak = plain.get_etag()
        if tag:
            resp.set_etag(f"{tag}-gzip", bool(weak))          # another form of the file, so another tag
        plain.close()
        return resp.make_conditional(request.environ)

    if "static" in app.view_functions:
        app.view_functions["static"] = serve
