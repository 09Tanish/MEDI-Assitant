"""Writes frontend/src/lib/api.contract.ts: every answer type a page names, next to the description of that answer.

`npm run typecheck` then fails when the server no longer gives what a page reads. Used by tools/api_contract.py."""
from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend" / "src"
FILE = SRC / "lib" / "api.contract.ts"
#: Answers with several forms (a refused section, the kinds of VITA's blocks); see `Partly` below.
BY_KIND = {"GET /api/v1/data-quality/summary", "POST /api/v1/vita/messages", "GET /api/v1/vita/conversations/{conv_id}"}
CALL = re.compile(r'\(\s*"(GET|POST|PUT|PATCH|DELETE)",\s*[`"]([^`"]*)|\s*path="([^"]*)"|\("(/[^"]*)"\)')
HEAD = '''// Made by tools/api_contract.py; do not edit. The types that the pages use for the answers of the server, compared with the
// description of the API (audit package 6, AUD-01-010). An error here means: the server does not give what a page reads.
// `npm run typecheck` is the check; nothing of this file is in the bundle.
import type { Answers } from "@/lib/api.generated"'''
HELPERS = '''
/** Texts with a fixed set of values count as text: the description does not know the sets. */
type Loose<T> = unknown extends T ? any : T extends string ? string : T extends boolean ? boolean : T extends number ? number
  : T extends null | undefined ? T : T extends Array<infer U> ? Loose<U>[] : { [K in keyof T]: Loose<T[K]> }
declare function answer<K extends keyof Answers>(k: K): Loose<Answers[K]>
declare function page<T>(read: Loose<T>): void
/** The answer has several forms, and the description has them as one, with what only some forms have as optional. The page
 * looks at the kind first. So here: what is given has the type that the page reads. */
type Partly<T> = T extends Array<infer U> ? Partly<U>[] : T extends object ? { [K in keyof T]?: Partly<T[K]> } : T
declare function pageByKind<T>(read: Partly<Loose<Flat<T>>>): void
type Keys<T> = T extends unknown ? keyof T : never
type At<T, K extends PropertyKey> = T extends unknown ? K extends keyof T ? T[K] : never : never
/** A union of objects as one object with all their fields. */
type Flat<T> = T extends Array<infer U> ? Flat<U>[] : [T] extends [object | null | undefined]
  ? { [K in Keys<NonNullable<T>>]: Flat<At<NonNullable<T>, K>> } | Extract<T, null | undefined> : T

export function check() {'''


def _type_at(t: str, start: int) -> tuple[str, int]:
    """The text between the angle brackets that open at `start`, and where they end."""
    depth = 0
    for i in range(start, len(t)):
        depth += (t[i] == "<") - (t[i] == ">" and t[i - 1] != "=")
        if depth == 0:
            return t[start + 1:i], i + 1
    raise ValueError("unclosed type")


def calls(text: str) -> list[tuple[str, str, str]]:
    """(method, path, type) of every typed call in one file."""
    out = []
    for m in re.finditer(r"\b(?:api|Loader|g|opt)(?=<)", text):
        kind, end = _type_at(text, m.end())
        c = CALL.match(text, end)
        if c:
            out.append((c[1] or "GET", c[2] if c[1] else c[3] or c[4], kind.strip()))
    return out


def _operation(paths: dict, method: str, url: str) -> str | None:
    url = re.sub(r"\$\{.*$", "", "/api/v1" + re.sub(r"\$\{[^}]*\}", "x", url).split("?")[0])
    for p, ops in paths.items():
        if method.lower() in ops and re.fullmatch(re.sub(r"\\\{\w+\\\}", "[^/]+", re.escape(p)), url):
            return f"{method} {p}"
    return None


def pages_file(spec: dict) -> tuple[str, list[str]]:
    found, wrong = {}, []
    for f in sorted(SRC.rglob("*.ts*")):
        if "test" in f.relative_to(SRC).parts or f.name in ("api.generated.ts", "api.contract.ts"):
            continue
        for method, url, kind in calls(f.read_text()):
            op = _operation(spec["paths"], method, url)
            if op is None:
                wrong.append(f"{f.name}: {method} {url} is not in the description")
            else:
                found.setdefault((op, kind), f)
    names: dict[str, tuple[str, str]] = {}
    rows = []
    for (op, kind), f in sorted(found.items(), key=lambda x: x[0]):
        text = f.read_text()
        for name in dict.fromkeys(re.findall(r"\b[A-Z]\w+", kind)):
            if name in ("Record", "Array", "Partial"):
                continue
            real, module = name, "@/" + f.relative_to(SRC).with_suffix("").as_posix()
            own = re.search(rf"^(export )?(?:interface|type) {name}\b", text, re.M)
            if own is None:
                imported = re.search(rf'import [^"]*?\b(?:(\w+) as )?{name}\b[^"]*? from "([^"]+)"', text)
                if imported is None:
                    wrong.append(f"{f.name}: the type {name} was not found")
                    continue
                real, module = imported[1] or name, imported[2]
                if module.startswith("."):
                    module = "@/" + (f.parent / module).resolve().relative_to(SRC).as_posix()
            elif own[1] is None:
                wrong.append(f"{f.name}: export the type {name}, so that it can be checked")
            alias = real
            while names.setdefault(alias, (module, real)) != (module, real):
                alias += "_"
            if alias != name:
                kind = re.sub(rf"\b{name}\b", alias, kind)
        rows.append(f'  {"pageByKind" if op in BY_KIND and not kind.startswith("Dq") else "page"}<{kind}>(answer("{op}"))')
    by: dict[str, list[str]] = {}
    for alias, (module, real) in names.items():
        by.setdefault(module, []).append(real if alias == real else f"{real} as {alias}")
    imports = [f'import type {{ {", ".join(sorted(ns))} }} from "{module}"' for module, ns in sorted(by.items())]
    return "\n".join([HEAD, *imports, HELPERS, *rows, "}\n"]), wrong
