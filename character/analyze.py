"""Does a cheap preview predict the final sheet? Gate every sheet with Jev and compare verdicts per seed."""
import json, os, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from gate_sheet import gate, EXPECTED

HERE = Path(__file__).parent
GATES = HERE / "sheet_gates.jsonl"
TEXTURE = ("_anatomy", "_face")  # judged only on the final render


def structural(checks):
    return {k: v for k, v in checks.items() if k in EXPECTED and not k.endswith(TEXTURE)}


def verdict(checks):
    s = structural(checks)
    return "fail" if any(p < 0.3 for p in s.values()) else "pass"


def spearman(a, b):
    def rank(x):
        order = sorted(range(len(x)), key=lambda i: x[i])
        r = [0] * len(x)
        for k, i in enumerate(order):
            r[i] = k
        return r
    ra, rb, n = rank(a), rank(b), len(a)
    return 1 - 6 * sum((x - y) ** 2 for x, y in zip(ra, rb)) / (n * (n * n - 1)) if n > 2 else None


if __name__ == "__main__":
    sheets = [json.loads(l) for l in (HERE / "sheets.jsonl").read_text().splitlines() if l.strip()]
    have = {json.loads(l)["id"]: json.loads(l) for l in GATES.read_text().splitlines()} if GATES.exists() else {}
    for s in sheets:
        if s["id"] not in have:
            g = gate(HERE / "sheets" / f"{s['id']}.png", HERE / "reference.png")
            have[s["id"]] = {"id": s["id"], **g}
            with GATES.open("a") as f:
                f.write(json.dumps(have[s["id"]]) + "\n")
    by = defaultdict(lambda: defaultdict(dict))
    secs = defaultdict(list)
    for s in sheets:
        g = have[s["id"]]
        sc = structural(g["checks"])
        suffix = s["id"].split("_")[-1] if s["id"].endswith("5090") else ""
        if not (s.get("prompt") == "v2" and s["port"] == 8188):
            secs[(s["variant"], "5090" if suffix or s["port"] == 8189 else "3090")].append(s["seconds"])
        if not suffix:
            by[s.get("prompt", "v1")][s["variant"]][s["seed"]] = {"score": sum(sc.values()) / len(sc), "verdict": verdict(g["checks"]), "fails": [k for k, p in sc.items() if p < 0.3]}
    out = {"seconds_median": {f"{v}@{gpu}": sorted(x)[len(x) // 2] for (v, gpu), x in sorted(secs.items())}, "prompts": {}}
    for prompt, variants in by.items():
        final = variants.get("final", {})
        out["prompts"][prompt] = res = {"final": final, "variants": {}}
        for v, seeds in variants.items():
            common = sorted(set(seeds) & set(final))
            if v == "final" or len(common) < 3:
                continue
            agree = sum(seeds[s]["verdict"] == final[s]["verdict"] for s in common)
            best_p = max(common, key=lambda s: seeds[s]["score"])
            best_f = max(common, key=lambda s: final[s]["score"])
            res["variants"][v] = {"seeds": len(common), "verdict_agreement": f"{agree}/{len(common)}",
                                  "spearman": spearman([seeds[s]["score"] for s in common], [final[s]["score"] for s in common]),
                                  "preview_best_seed": best_p, "final_best_seed": best_f,
                                  "final_score_of_preview_pick": round(final[best_p]["score"], 3),
                                  "per_seed": {s: [round(seeds[s]["score"], 3), seeds[s]["verdict"], round(final[s]["score"], 3), final[s]["verdict"]] for s in common}}
    (HERE / "cascade_report.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
