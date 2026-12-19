"""Compute (in final-render equivalents, from flops.json) to get one accepted sheet under different strategies, on the measured v2 verdicts."""
import json, random
from pathlib import Path

HERE = Path(__file__).parent
rep = json.loads((HERE / "cascade_report.json").read_text())["prompts"]["v2"]
flops = json.loads((HERE / "flops.json").read_text())
final = {int(s): f for s, f in rep["final"].items()}
seeds = sorted(final)
ok = {s: final[s]["verdict"] == "pass" for s in seeds}


def finals_only(order):
    for i, s in enumerate(order, 1):
        if ok[s]:
            return i
    return len(order)


def gated(order, prev, c):
    """Preview each seed in turn; render the final only when the preview passes; stop at the first accepted final."""
    cost = 0.0
    for s in order:
        cost += c
        if prev[s][1] == "pass":
            cost += 1
            if ok[s]:
                return cost
    return cost


def ranked(prev, c):
    """Preview every seed, then render finals best-first until one is accepted."""
    cost = len(seeds) * c
    for s in sorted(seeds, key=lambda s: -prev[s][0]):
        cost += 1
        if ok[s]:
            return cost, s
    return cost, None


random.seed(0)
orders = [random.sample(seeds, len(seeds)) for _ in range(20000)]
out = {"final_pass_rate": f"{sum(ok.values())}/{len(seeds)}",
       "finals_only": round(sum(finals_only(o) for o in orders) / len(orders), 2), "variants": {}}
for v, x in rep["variants"].items():
    c = flops[v]["share_of_final"]
    prev = {int(s): (p[0], p[1]) for s, p in x["per_seed"].items()}
    tp = sum(prev[s][1] == "pass" and ok[s] for s in seeds)
    fp = sum(prev[s][1] == "pass" and not ok[s] for s in seeds)
    fn = sum(prev[s][1] == "fail" and ok[s] for s in seeds)
    rc, pick = ranked(prev, c)
    out["variants"][v] = {"preview_cost": c, "agreement": x["verdict_agreement"], "spearman": round(x["spearman"], 2),
                          "kept_good": f"{tp}/{tp + fn}", "kept_bad": f"{fp}/{len(seeds) - tp - fn}",
                          "gated_sequential": round(sum(gated(o, prev, c) for o in orders) / len(orders), 2),
                          "preview_all_then_best_first": round(rc, 2), "first_accepted_seed": pick}
(HERE / "cascade_cost.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
