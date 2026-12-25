"""
The description of the HTTP API, made from the application itself (audit package 6, AUD-01-010).

    python tools/api_contract.py build SHAPES...   # write docs/api/openapi.json and the frontend types
    python tools/api_contract.py types             # after a page asks for something new: only the frontend types
    python tools/api_contract.py check             # 1 when either differs from the routes of the application

Paths, methods, access rules, summaries and accepted body fields are read from the code. The form of each answer is what
the application gave during the whole test suite, recorded by tests/contract/recorder.py with synthetic data:

    PREVENTVITAL_RECORD_CONTRACT=/tmp/shapes python -m pytest -q && python tools/api_contract.py build /tmp/shapes

Only the form is kept (names and types), never a value. Afterwards every test run compares each answer with this
description, so a changed answer fails the test that got it until the description is made again and reviewed.

Limits, stated in the description too: an answer or a field that no test produces is not described, and `required` means
present in every recorded answer.
"""
from __future__ import annotations

import argparse
import ast
import inspect
import json
import os
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from tools import page_contract  # noqa: E402

SPEC = ROOT / "docs" / "api" / "openapi.json"
TYPES = ROOT / "frontend" / "src" / "lib" / "api.generated.ts"
MAX_FIELDS = 60     # an object with more different names than this is a table with names as keys
# Counters named by what the process has seen since its start. Which names occur depends on the tests that ran before in the same
# process, so no name is `required`; the form of every entry is still compared.
TABLES = {"GET /api/v1/admin/knowledge/evidence-intelligence 200": [("unanswered", "live", "real")]}
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


# ------------------------------------------------------------------ the form of a JSON value
def shape(value, depth: int = 0) -> dict:
    """{"t": types, "n": objects seen, "p": {name: [times seen, shape]}, "i": shape of the items}"""
    if value is None:
        return {"t": ["null"]}
    if isinstance(value, bool):
        return {"t": ["boolean"]}
    if isinstance(value, (int, float)):
        return {"t": ["integer" if isinstance(value, int) else "number"]}
    if isinstance(value, str):
        return {"t": ["string"]}
    if depth > 12:
        return {"t": ["any"]}
    if isinstance(value, list):
        out: dict = {"t": ["array"]}
        for v in value:
            out["i"] = merge(out.get("i"), shape(v, depth + 1))
        return out
    return {"t": ["object"], "n": 1, "p": {str(k): [1, shape(v, depth + 1)] for k, v in value.items()}}


def merge(a: dict | None, b: dict | None) -> dict:
    if not a or not b:
        return a or b or {}
    out: dict = {"t": sorted(set(a["t"]) | set(b["t"]))}
    if "integer" in out["t"] and "number" in out["t"]:
        out["t"].remove("integer")
    if "i" in a or "i" in b:
        out["i"] = merge(a.get("i"), b.get("i"))
    if "m" in a or "m" in b:                    # already known as a table
        out["m"] = merge(_values(a), _values(b))
    elif "p" in a or "p" in b:
        pa, pb = a.get("p", {}), b.get("p", {})
        out["n"] = a.get("n", 0) + b.get("n", 0)
        out["p"] = {k: [pa.get(k, [0])[0] + pb.get(k, [0])[0], merge(pa.get(k, [0, None])[1], pb.get(k, [0, None])[1])]
                    for k in {**pa, **pb}}
    return tidy(out)


def _values(s: dict) -> dict | None:
    if "m" in s:
        return s["m"]
    out = None
    for _n, v in s.get("p", {}).values():
        out = merge(out, v)
    return out


def tidy(s: dict) -> dict:
    """An object whose names are data (identifiers, counts per kind) is described as a table."""
    names = s.get("p", {})
    if names and (len(names) > MAX_FIELDS or not all(NAME.match(k) for k in names)):
        return {"t": s["t"], "m": _values(s)}
    return s


def schema(s: dict) -> dict:
    s = tidy(s)
    if not s or "any" in s["t"]:
        return {}
    types = s["t"]
    out: dict = {"type": types[0] if len(types) == 1 else types}
    if "array" in types:
        out["items"] = schema(s.get("i") or {})
    if "m" in s:
        out["additionalProperties"] = schema(s["m"] or {})
    elif "object" in types:
        names = s.get("p", {})
        out["properties"] = {k: schema(v) for k, (_n, v) in sorted(names.items())}
        required = sorted(k for k, (n, _v) in names.items() if n == s["n"])
        if required:
            out["required"] = required
    return out


def _entry_of_a_table(properties: dict) -> dict | None:
    """The form of each entry when an object is a table of counts by name, else None. Which names occur depends on what the
    process has seen, so another name is no change of the form. {} = no entry was ever seen, so nothing is known."""
    forms = list(properties.values())
    if not forms:
        return {}
    counts = forms[0].get("type") == "integer" or (forms[0].get("type") == "object" and forms[0].get("properties") and all(
        p.get("type") == "integer" for p in forms[0]["properties"].values()))
    return forms[0] if counts and all(f == forms[0] for f in forms) else None


def open_tables(sch: dict, places: list[tuple[str, ...]]) -> dict:
    """The object at each place becomes a table: any name, but every entry has the one form that was recorded."""
    for place in places:
        *above, last = place
        node = sch
        for name in above:
            node = node["properties"][name]
        if "properties" in node["properties"][last]:
            entry = _entry_of_a_table(node["properties"][last]["properties"])
            if not entry:
                raise SystemExit(f"{'.'.join(place)} is no table of counts any more: see TABLES")
            node["properties"][last] = {"type": "object", "additionalProperties": entry}
    return sch


def problems(value, sch: dict, where: str = "$") -> list[str]:
    """What in the value the description does not allow. Fields that were always there must still be there."""
    if not sch:
        return []
    have = shape(value, 99)["t"][0] if not isinstance(value, (list, dict)) else "array" if isinstance(value, list) else "object"
    types = [sch["type"]] if isinstance(sch["type"], str) else sch["type"]
    if have not in types and not (have == "integer" and "number" in types):
        return [f"{where} is {have}, described as {' or '.join(types)}"]
    out: list[str] = []
    if have == "array":
        for v in value:
            out += problems(v, sch["items"], f"{where}[]")
    elif have == "object" and "additionalProperties" in sch:
        for v in value.values():
            out += problems(v, sch["additionalProperties"], f"{where}.*")
    elif have == "object":
        entry = _entry_of_a_table(sch["properties"])
        out += [f"{where}.{k} is not described" for k, v in value.items()
                if k not in sch["properties"] and (entry is None or problems(v, entry))]
        out += [f"{where}.{k} is missing" for k in set(sch.get("required", ())) - value.keys()]
        for k in value.keys() & sch["properties"].keys():
            out += problems(value[k], sch["properties"][k], f"{where}.{k}")
    return sorted(set(out))


# ------------------------------------------------------------------ the routes
def _unwrap(view):
    while hasattr(view, "__wrapped__"):
        view = view.__wrapped__
    return view


def _fields(node, names: dict) -> set[str] | None:
    """The names in `{"a", "b"} | set(FIELDS)`. Nothing is executed."""
    if isinstance(node, (ast.Set, ast.Tuple, ast.List)):
        return {e.value for e in node.elts if isinstance(e, ast.Constant)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        a, b = _fields(node.left, names), _fields(node.right, names)
        return None if a is None or b is None else a | b
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "set":
        return _fields(node.args[0], names) if node.args else set()
    if isinstance(node, ast.Name) and isinstance(names.get(node.id), (set, frozenset, tuple, list, dict)):
        return set(names[node.id])
    return None


def request_body(view) -> dict | None:
    view = _unwrap(view)
    source = textwrap.dedent(inspect.getsource(view))
    calls = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)]
    for n in calls:
        if getattr(n.func, "id", "") == "json_body":
            allowed = _fields(n.args[0], view.__globals__)
            required = _fields(n.args[1], view.__globals__) if len(n.args) > 1 else set()
            if allowed is not None:
                body: dict = {"type": "object", "additionalProperties": False, "properties": {k: {} for k in sorted(allowed)}}
                if required:
                    body["required"] = sorted(required)
                return {"required": True, "content": {"application/json": {"schema": body}}}
    if "request.files" in source:
        names = sorted(set(re.findall(r'request\.files(?:\.get)?[\[(]\s*"(\w+)"', source))) or ["file"]
        return {"required": True, "content": {"multipart/form-data": {"schema": {
            "type": "object", "properties": {k: {"type": "string", "format": "binary"} for k in names}, "required": names}}}}
    if re.search(r"request\.get_json|_body\(|_json\(|_config_body|_payload\(", source):
        return {"required": False, "content": {"application/json": {"schema": {"type": "object"}}}}
    return None


def access(view) -> dict:
    source = inspect.getsource(_unwrap(view))
    roles = re.search(r"@roles_required\(([^)]*)\)", source)
    if roles:
        found = re.findall(r'"(\w+)"', roles[1])
        return {"signed_in": True, "roles": found or [roles[1].strip()]}
    signed = re.search(r"@login_required|@recent_second_factor|\b_user\(|current_user\(|require_user\(|_patient\(", source)
    return {"signed_in": bool(signed)}


def summary(view, endpoint: str) -> str:
    doc = (inspect.getdoc(_unwrap(view)) or "").split("\n\n")[0].replace("\n", " ").strip()
    return doc or endpoint.split(".")[-1].replace("_", " ").capitalize() + "."


CONVERTERS = {"IntegerConverter": "integer", "FloatConverter": "number"}


def routes(app) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        if not rule.rule.startswith("/api"):
            continue
        view = app.view_functions[rule.endpoint]
        path = re.sub(r"<(?:[^:<>]+:)?(\w+)>", r"{\1}", rule.rule)
        for method in sorted((rule.methods or set()) - {"HEAD", "OPTIONS"}):
            op: dict = {"operationId": f"{method.lower()}_{rule.endpoint.split('.')[-1]}", "summary": summary(view, rule.endpoint),
                        "x-access": access(view)}
            if rule.arguments:
                op["parameters"] = [{"name": a, "in": "path", "required": True,
                                     "schema": {"type": CONVERTERS.get(type(rule._converters[a]).__name__, "string")}}
                                    for a in sorted(rule.arguments)]
            query = sorted(set(re.findall(r'request\.args(?:\.get)?[\[(]\s*"(\w+)"', inspect.getsource(_unwrap(view)))))
            if query:
                op.setdefault("parameters", []).extend(
                    {"name": q, "in": "query", "required": False, "schema": {"type": "string"}} for q in query)
            body = request_body(view) if method in ("POST", "PUT", "PATCH", "DELETE") else None
            if body:
                op["requestBody"] = body
            out.setdefault(path, {})[method.lower()] = op
    return out


def application():
    os.environ.setdefault("PREVENTVITAL_ENV", "testing")
    from app import create_app
    return create_app()


# ------------------------------------------------------------------ writing
def load_shapes(folders: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for folder in folders:
        for f in sorted(Path(folder).glob("*.json")):
            for key, s in json.loads(f.read_text()).items():
                old = out.get(key)
                out[key] = {"type": s["type"], "shape": merge(old["shape"], s["shape"]) if old else s["shape"]}
    return out


ERROR = {"type": "object", "properties": {"error": {"type": "string"}, "code": {"type": "string"}}, "required": ["error"]}


def specification(app, shapes: dict[str, dict]) -> dict:
    paths = routes(app)
    for path, ops in paths.items():
        for method, op in ops.items():
            responses: dict = {}
            for key, s in sorted(shapes.items()):
                m, p, status = key.split(" ")
                if (m.lower(), p) != (method, path):
                    continue
                if int(status) >= 400 and s["type"] == "application/json" and "error" in s["shape"].get("p", {}):
                    responses[status] = {"$ref": "#/components/responses/Error"}
                    continue
                content = {"schema": open_tables(schema(s["shape"]), TABLES.get(key, []))} if s["type"] == "application/json" else {}
                responses[status] = {"description": "Success" if int(status) < 400 else "Refused",
                                     **({"content": {s["type"]: content}} if s["type"] else {})}
            op["responses"] = responses or {"default": {"description": "Not produced by any test, so not described."}}
    return {"openapi": "3.1.0",
            "info": {"title": "PreventVital API", "version": "1", "description":
                     "Made by tools/api_contract.py from the routes and from the answers of the test suite (synthetic data). Do "
                     "not edit. A field is `required` when every recorded answer had it. Reading an answer does not make its "
                     "content clinically approved: see the release gates."},
            "paths": paths,
            "components": {"responses": {"Error": {
                "description": "Refused. `code` is stable, `error` is a text for people. Some refusals add fields.",
                "content": {"application/json": {"schema": ERROR}}}}}}


def typescript(sch: dict, indent: int = 0) -> str:
    if not sch:
        return "unknown"
    pad, parts = "  " * (indent + 1), []
    for t in [sch["type"]] if isinstance(sch["type"], str) else sch["type"]:
        if t in ("integer", "number"):
            parts.append("number")
        elif t == "array":
            inner = typescript(sch["items"], indent)
            parts.append(f"Array<{inner}>")
        elif t == "object" and "additionalProperties" in sch:
            parts.append(f"Record<string, {typescript(sch['additionalProperties'], indent)}>")
        elif t == "object":
            need = set(sch.get("required", ()))
            body = "".join(f"{pad}{k}{'' if k in need else '?'}: {typescript(v, indent + 1)}\n" for k, v in sch["properties"].items())
            parts.append("{\n" + body + "  " * indent + "}" if body else "Record<string, never>")
        else:
            parts.append(t)
    return " | ".join(dict.fromkeys(parts))


def types_file(spec: dict) -> str:
    out = ["// Made by tools/api_contract.py from docs/api/openapi.json. Do not edit.", "",
           "/** The successful answers of the API, by method and path. */", "export interface Answers {"]
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            found = []
            for status, r in op["responses"].items():
                sch = r.get("content", {}).get("application/json", {}).get("schema")
                if status.startswith("2") and sch is not None:
                    found.append(typescript(sch, 1))
            if found:
                out.append(f'  "{method.upper()} {path}": ' + " | ".join(dict.fromkeys(found)))
    return "\n".join([*out, "}", "", "export type Answer<K extends keyof Answers> = Answers[K]", ""])


def text(spec: dict) -> str:
    return json.dumps(spec, indent=1, ensure_ascii=False) + "\n"


def without_answers(paths: dict) -> dict:
    return {p: {m: {k: v for k, v in op.items() if k != "responses"} for m, op in ops.items()} for p, ops in paths.items()}


def check() -> list[str]:
    if not SPEC.exists():
        return [f"{SPEC.relative_to(ROOT)} is missing"]
    spec = json.loads(SPEC.read_text())
    now, then = routes(application()), without_answers(spec["paths"])
    out = [f"{p}: {'not described' if p not in then else 'described but gone' if p not in now else 'differs from the code'}"
           for p in sorted(now.keys() | then.keys()) if now.get(p) != then.get(p)]
    out += [f"{m.upper()} {p}: no successful answer is described" for p, ops in spec["paths"].items() for m, op in ops.items()
            if not any(status.startswith("2") for status in op["responses"])]
    if not TYPES.exists() or TYPES.read_text() != types_file(spec):
        out.append(f"{TYPES.relative_to(ROOT)} does not match the description")
    pages, wrong = page_contract.pages_file(spec)
    out += wrong
    if not page_contract.FILE.exists() or page_contract.FILE.read_text() != pages:
        out.append(f"{page_contract.FILE.relative_to(ROOT)} does not match the calls of the pages: run tools/api_contract.py types")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("build", "types", "check"))
    ap.add_argument("shapes", nargs="*", help="folders written by the recorder")
    args = ap.parse_args()
    if args.command == "build":
        spec = specification(application(), load_shapes(args.shapes))
        SPEC.parent.mkdir(parents=True, exist_ok=True)
        SPEC.write_text(text(spec))
    if args.command != "check":
        spec = json.loads(SPEC.read_text())
        TYPES.write_text(types_file(spec))
        page_contract.FILE.write_text(page_contract.pages_file(spec)[0])
    found = check()
    spec = json.loads(SPEC.read_text()) if SPEC.exists() else {"paths": {}}
    ops = [op for ops in spec["paths"].values() for op in ops.values()]
    for line in found:
        print(line)
    print(f"API description: {len(ops)} operations on {len(spec['paths'])} paths, {len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
