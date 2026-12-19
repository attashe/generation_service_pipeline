"""Silver labels: several strong VLMs answer the checklist; majority vote, disputes go to a human."""
import json, sys, threading, zlib
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from spec import ROOT, checklist, load_brief
import gate_gpt, gate_local

DATA = ROOT / "data"
OUT = DATA / "panel.jsonl"
JUDGES = ["gpt-6.3-astra", "gpt-6.1-terra", "gpt-5.5", "qwen4-local"]
MIN_CONF = 0.7
lock = threading.Lock()


def rows(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def judge(item, model, checks):
    if model == "qwen4-local":
        g = gate_local.gate(ROOT / item["path"], ROOT / item["ref"], checks, thinking=True)
    else:
        g = gate_gpt.gate(ROOT / item["path"], ROOT / item["ref"], checks, effort="high", model=model)
    row = {"id": item["id"], "judge": model, "checks": g["checks"], "latency": round(g["latency"], 2), "usage": g["usage"]}
    with lock, OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def aggregate(checks):
    """id -> {check: {"answer", "pass", "votes", "disputed"}}"""
    by = {}
    for r in rows(OUT):
        by.setdefault(r["id"], {})[r["judge"]] = r["checks"]
    out = {}
    for gid, js in by.items():
        if len(js) < len(JUDGES):
            continue
        agg = {}
        for c in checks:
            votes = [js[j][c["id"]] for j in JUDGES]
            passes = Counter(v["pass"] for v in votes)
            ok, n = passes.most_common(1)[0]
            tie = 2 * n == len(JUDGES)
            unsure_majority = min(v["p"] for v in votes if v["pass"] == ok) < MIN_CONF
            audit = n < len(JUDGES) and zlib.crc32(gid.encode()) % 4 == 0  # every 4th lone dissent: checks the majority, not only the dissenter
            agg[c["id"]] = {"pass": ok, "votes": [v["answer"] for v in votes], "disputed": tie or unsure_majority or audit}
        out[gid] = agg
    return out


if __name__ == "__main__":
    checks = checklist(load_brief())
    have = {(r["id"], r["judge"]) for r in rows(OUT)}
    todo = [(it, j) for it in rows(DATA / "gen.jsonl") for j in JUDGES if (it["id"], j) not in have]
    print(len(todo), "calls")
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as ex:
        for f in [ex.submit(judge, it, j, checks) for it, j in todo]:
            try:
                f.result()
            except Exception as e:
                print("FAIL", str(e)[:200])
    agg = aggregate(checks)
    disputed = sum(any(v["disputed"] for v in a.values()) for a in agg.values())
    print(len(agg), "items,", disputed, "with disputes")
