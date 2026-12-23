"""Repeated blocks (8+ equal normalised lines) between Python files."""
import collections, hashlib, pathlib, re
N = 8; seen = collections.defaultdict(set); L = {}
for p in [*pathlib.Path("preventvital").rglob("*.py"), *pathlib.Path("chatbot").rglob("*.py")]:
    ls = [re.sub(r"\s+", " ", re.sub(r"#.*", "", x)).strip() for x in p.read_text().splitlines()]
    ls = [x for x in ls if x and not x.startswith(("import ", "from ", '"""'))]; L[p] = ls
    for i in range(len(ls) - N + 1): seen[hashlib.md5("\n".join(ls[i:i+N]).encode()).hexdigest()].add((str(p), i))
pairs = collections.Counter(); lines = collections.defaultdict(set)
for v in seen.values():
    fs = {f for f, _ in v}
    if len(fs) > 1:
        for f, i in v: lines[f] |= set(range(i, i + N))
        for a in fs:
            for b in fs:
                if a < b: pairs[a, b] += 1
print("total lines", sum(map(len, L.values())), "in repeated blocks", sum(map(len, lines.values())))
for (a, b), n in pairs.most_common(22): print(n, a, b)
