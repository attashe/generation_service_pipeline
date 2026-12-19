"""Quick per-generator decision table from the batch results."""
import json
from collections import Counter, defaultdict
from spec import ROOT, decide, load_brief
import gate_code

DATA = ROOT / "data"
rows = lambda p: [json.loads(l) for l in (DATA / p).read_text(encoding="utf-8").splitlines() if l.strip()]
brief = load_brief()
gen = {r["id"]: r for r in rows("gen.jsonl")}
jev = {r["id"]: r for r in rows("checks_jev.jsonl")}
gpt = {r["id"]: r for r in rows("checks_gpt.jsonl")}
table = defaultdict(Counter)
fails = defaultdict(Counter)
for gid, j in jev.items():
    code = gate_code.gate(ROOT / gen[gid]["path"], brief, j["boxes"])
    v = {**j["checks"], **{f"code_{k}": {"pass": x["pass"]} for k, x in code.items()}}
    g = gen[gid]["generator"]
    table[g]["jev_" + decide(v)] += 1
    table[g]["gpt_" + decide(gpt[gid]["checks"])] += 1
    for k, x in v.items():
        if not x["pass"]:
            fails[g][k] += 1
for g in sorted(table):
    print(f"{g:18}", dict(sorted(table[g].items())))
    print(" " * 18, dict(fails[g].most_common(6)))
