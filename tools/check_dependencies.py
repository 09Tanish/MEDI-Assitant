"""
Fail when the packages below preventvital/ depend on each other in a circle (audit finding AUD-01-006).

    python tools/check_dependencies.py            # exit code 1 and the import lines when a circle exists
    python tools/check_dependencies.py --graph    # what each package depends on

Every import counts, also one inside a function: a late import hides a circle from Python, not from the reader.
`preventvital/__init__.py`, `cli.py`, `ops.py`, `models.py` and `migrate.py` assemble the application and may import
everything; no feature package may import them.
"""
from __future__ import annotations

import argparse
import ast
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "preventvital"


def _targets(node: ast.AST, package: list[str]) -> list[str]:
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    base = package[:len(package) - node.level + 1] if node.level else []
    module = ".".join(base + (node.module.split(".") if node.module else []))
    return [f"{module}.{a.name}" for a in node.names] if module == PACKAGE else [module]


def imports(root: Path = ROOT) -> dict[str, dict[str, list[str]]]:
    """{package: {package it depends on: ["file:line", ...]}}. A module directly below preventvital/ counts as one."""
    out: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for path in sorted((root / PACKAGE).rglob("*.py")):
        rel = path.relative_to(root)
        parts = list(rel.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        package = list(rel.parent.parts)
        source = parts[1] if len(parts) > 1 else "(start)"
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for target in _targets(node, package):
                names = target.split(".")
                if names[0] != PACKAGE:
                    continue
                wanted = names[1] if len(names) > 1 else "(start)"
                if wanted != source:
                    out[source][wanted].append(f"{rel}:{node.lineno}")   # type: ignore[attr-defined]
    return {k: dict(v) for k, v in out.items()}


def circles(graph: dict[str, dict[str, list[str]]]) -> list[list[str]]:
    """Groups of packages in which each one can be reached from every other one."""
    def reach(start: str) -> set[str]:
        seen: set[str] = set()
        todo = [start]
        while todo:
            for nxt in graph.get(todo.pop(), {}):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    reachable = {p: reach(p) for p in graph}
    groups = {frozenset({p} | {q for q in reachable[p] if p in reachable.get(q, set())})
              for p in graph if p in reachable[p]}
    return sorted(sorted(g) for g in groups)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", action="store_true")
    args = ap.parse_args(argv)
    graph = imports()
    if args.graph:
        for name in sorted(graph):
            print(f"{name}: {', '.join(sorted(graph[name]))}")
    found = circles(graph)
    for group in found:
        print("Circular dependency: " + ", ".join(group))
        for a in group:
            for b in sorted(set(graph[a]) & set(group)):
                print(f"  {a} -> {b}: {', '.join(graph[a][b][:5])}")
    print(f"{len(graph)} packages and modules, {len(found)} circular group(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
