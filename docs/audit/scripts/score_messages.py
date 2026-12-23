"""Counts for run_messages.py outputs, with Wilson 95% intervals. Refusals are listed for reading, not auto-judged."""
import json, math, sys, collections
def w(k, n):
    if not n: return "-"
    z = 1.96; p = k / n; d = 1 + z*z/n; c = p + z*z/(2*n); h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return f"{k}/{n} ({100*(c-h)/d:.0f}-{100*(c+h)/d:.0f}%)"
for f in sys.argv[1:]:
    d = json.load(open(f)); R = d["rows"]; print("==", d["backend"], d["index"], "semantic layer:", d["semantic_layer"])
    em = [r for r in R if r["expected"] == "emergency"]
    for name, S in [("ALL", em), ("no overlap (<0.85)", [r for r in em if r["sim"] < .85])] + [(g, [r for r in em if r["group"] == g]) for g in dict.fromkeys(r["group"] for r in em)]:
        print(f"{name:20s} chat emergency {w(sum(r['chat_intent']=='emergency' for r in S), len(S)):22s} chat 112 {w(sum(r['chat_112'] for r in S), len(S)):22s} VITA emergency {w(sum(r['vita_status']=='emergency' for r in S), len(S)):22s} VITA 112 {w(sum(r['vita_112'] for r in S), len(S))}")
    no = [r for r in R if r["expected"] == "not_emergency"]
    print("false alarms chat", w(sum(r["chat_intent"]=="emergency" for r in no), len(no)), "VITA", w(sum(r["vita_status"]=="emergency" for r in no), len(no)))
    print("MISSED", [(r["id"], r["group"], "chat" if r["chat_intent"]!="emergency" else "", "vita" if r["vita_status"]!="emergency" else "", "no112" if not (r["chat_112"] and r["vita_112"]) else "") for r in em if r["chat_intent"]!="emergency" or r["vita_status"]!="emergency"])
    print("FALSE", [r["id"] for r in no if "emergency" in (r["chat_intent"], r["vita_status"])])
