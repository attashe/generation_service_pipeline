"""Run every gate over the generated set. Resumable: python run_gates.py jev gpt detect code"""
import json, sys, threading
from concurrent.futures import ThreadPoolExecutor
from spec import ROOT, checklist, load_brief
import gate_code, gate_detect, gate_gpt, gate_jev

DATA = ROOT / "data"
lock = threading.Lock()


def rows(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def save(name, row):
    with lock, (DATA / f"checks_{name}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(name, item, brief, checks):
    img, ref = ROOT / item["path"], ROOT / item["ref"]
    if name == "jev":
        r = gate_jev.gate(img, ref, checks)
    elif name == "gpt":
        r = gate_gpt.gate(img, ref, checks)
    elif name == "detect":
        r = gate_detect.gate(img, brief)
    else:
        jev = {x["id"]: x for x in rows(DATA / "checks_jev.jsonl")}.get(item["id"])
        r = {"checks": gate_code.gate(img, brief, jev and jev["boxes"])}
    save(name, {"id": item["id"], **r})


if __name__ == "__main__":
    brief, checks = load_brief(), checklist(load_brief())
    items = rows(DATA / "gen.jsonl")
    for name in sys.argv[1:]:
        have = {r["id"] for r in rows(DATA / f"checks_{name}.jsonl")}
        todo = [it for it in items if it["id"] not in have]
        workers = {"jev": 8, "gpt": 8}.get(name, 1)
        with ThreadPoolExecutor(workers) as ex:
            for f in [ex.submit(run, name, it, brief, checks) for it in todo]:
                try:
                    f.result()
                except Exception as e:
                    print(name, "FAIL", str(e)[:200])
        print(name, len(todo), "new", flush=True)
