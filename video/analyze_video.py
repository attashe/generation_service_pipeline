"""Gate every clip with Jev, compare preview and final verdicts per seed, time medians on warm runs. Writes video/video_report.json."""
import json, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from gate_video import gate

HERE = Path(__file__).parent
REF = HERE.parent / "character" / "reference.png"
GATES = HERE / "video_gates.jsonl"


def verdict(g):
    return "fail" if g["fails"] else "review" if g["unsure"] else "pass"


if __name__ == "__main__":
    runs = [json.loads(l) for l in (HERE / "runs.jsonl").read_text().splitlines() if l.strip()]
    have = {json.loads(l)["id"]: json.loads(l) for l in GATES.read_text().splitlines()} if GATES.exists() else {}
    for r in runs:
        if r["id"] not in have:
            g = gate(HERE / "out" / f"{r['id']}.mp4", REF)
            have[r["id"]] = {"id": r["id"], **g}
            with GATES.open("a") as f:
                f.write(json.dumps(have[r["id"]]) + "\n")
    out = {}
    for model in ("ltx", "h3"):
        mr = [r for r in runs if r["model"] == model]
        secs = defaultdict(list)
        for v in ("preview", "final"):
            xs = [r["seconds"] for r in mr if r["variant"] == v]
            secs[v] = sorted(xs[1:] if len(xs) > 2 else xs)  # first run of a batch loads the models
        by = {(r["variant"], r["seed"]): have[r["id"]] for r in mr}
        seeds = sorted({s for v, s in by if v == "final"} & {s for v, s in by if v == "preview"})
        rows = {}
        for s in seeds:
            p, f = by[("preview", s)], by[("final", s)]
            rows[s] = {"preview": [p["score"], verdict(p), p["fails"]], "final": [f["score"], verdict(f), f["fails"]]}
        med = {v: x[len(x) // 2] if x else None for v, x in secs.items()}
        fail_final = [s for s in seeds if rows[s]["final"][1] == "fail"]
        caught = [s for s in fail_final if rows[s]["preview"][1] == "fail"]
        false_rej = [s for s in seeds if rows[s]["preview"][1] == "fail" and rows[s]["final"][1] != "fail"]
        out[model] = {"median_seconds": med, "preview_share": round(med["preview"] / med["final"], 3) if med.get("final") else None,
                      "seeds": len(seeds), "final_verdicts": {k: sum(rows[s]["final"][1] == k for s in seeds) for k in ("pass", "review", "fail")},
                      "preview_verdicts": {k: sum(rows[s]["preview"][1] == k for s in seeds) for k in ("pass", "review", "fail")},
                      "final_fails_caught_by_preview": f"{len(caught)}/{len(fail_final)}", "preview_rejected_ok_final": len(false_rej),
                      "gate_latency": sorted(g["latency"] for g in have.values())[len(have) // 2],
                      "gate_tokens": sorted(g["tokens"] for g in have.values())[len(have) // 2], "per_seed": rows}
    (HERE / "video_report.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({m: {k: v for k, v in x.items() if k != "per_seed"} for m, x in out.items()}, indent=1))
    for m, x in out.items():
        for s, r in x["per_seed"].items():
            print(m, s, r["preview"][:2], r["preview"][2][:4], "|", r["final"][:2], r["final"][2][:4])
