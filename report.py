"""Metrics against the reference labels (panel majority, human review overrides). Writes data/report.json."""
import json
from collections import Counter, defaultdict
from spec import NOTES, ROOT, checklist, decide, load_brief
import gate_code, panel

DATA = ROOT / "data"
PRICES = json.loads((ROOT / "prices.json").read_text())


def rows(p):
    p = DATA / p
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def reference(checks):
    """check pass/fail per banner: panel majority, replaced by the human answer where the banner was reviewed."""
    ref = {gid: {k: v["pass"] for k, v in a.items()} for gid, a in panel.aggregate(checks).items()}
    human = {}
    for r in rows("labels.jsonl"):
        human[r["id"]] = r
    for gid, r in human.items():
        # Accept keeps the pre-filled majority chips in label.py; the button is the reviewer's verdict, so it clears every gating defect
        ref[gid] = {c["id"]: c["id"] not in r["defects"] or (r["accept"] and c["id"] not in NOTES) for c in checks}
        if not r["accept"]:
            ref[gid]["reviewer"] = False  # rejected for a reason outside the checklist (style, unnatural staging) still counts as a reject
    return ref, set(human)


def gpt_cost(usage, model):
    if model == "qwen4-local":
        return 0.0  # llama.cpp on our own GPU, no API bill
    p = PRICES[model]
    cached = usage.get("input_tokens_details", {}).get("cached_tokens", 0)
    return ((usage["input_tokens"] - cached) * p["input"] + cached * p["cached"] + usage["output_tokens"] * p["output"]) / 1e6


def image_cost(usage):
    p = PRICES["gpt-image-2.6-sunburst"]
    d = usage["input_tokens_details"]
    return (d["text_tokens"] * p["text_input"] + d["image_tokens"] * p["image_input"] + usage["output_tokens"] * p["image_output"]) / 1e6


def score(name, results, ref, checks, main):
    """Per check: misses (defect passed), false alarms (good flagged), unsure share."""
    per = {}
    for c in checks:
        n = miss = fa = unsure = bad = 0
        for gid in main:
            if gid not in results or c["id"] not in results[gid] or gid not in ref:
                continue
            v, truth = results[gid][c["id"]], ref[gid][c["id"]]
            n += 1
            bad += not truth
            if v.get("unsure"):
                unsure += 1
            elif v["pass"] and not truth:
                miss += 1
            elif not v["pass"] and truth:
                fa += 1
        if n:
            per[c["id"]] = {"n": n, "defects": bad, "miss": miss, "false_alarm": fa, "unsure": unsure,
                            "miss_rate": round(miss / bad, 3) if bad else None, "false_alarm_rate": round(fa / (n - bad), 3) if n > bad else None}
    return per


def calibration(results, ref, main, bins=(0.5, 0.7, 0.9, 0.97, 1.01)):
    """Stated probability of the chosen answer vs how often it was right."""
    out = defaultdict(lambda: [0, 0])
    for gid in main:
        for k, v in results.get(gid, {}).items():
            if gid not in ref or k not in ref[gid]:
                continue
            p = v["p"] if v["p"] is not None else 0.5
            p = max(p, 1 - p) if isinstance(v["answer"], bool) else p  # noul p is P(yes); confidence of the chosen side
            b = next(x for x in bins if p < x)
            out[b][0] += 1
            out[b][1] += v["pass"] == ref[gid][k]
    return {str(b): {"n": n, "accuracy": round(ok / n, 3)} for b, (n, ok) in sorted(out.items())}


if __name__ == "__main__":
    brief, checks = load_brief(), checklist(load_brief())
    gen = {r["id"]: r for r in rows("gen.jsonl")}
    main = [g for g, r in gen.items() if not r["generator"].startswith("article1")]
    ref, reviewed = reference(checks)
    jev = {r["id"]: r for r in rows("checks_jev.jsonl")}
    gpt = {r["id"]: r for r in rows("checks_gpt.jsonl")}
    det = {r["id"]: r for r in rows("checks_detect.jsonl")}
    jev_v = {g: r["checks"] for g, r in jev.items()}
    gpt_v = {g: r["checks"] for g, r in gpt.items()}
    det_v = {g: {c["id"]: {"pass": r["checks"][c["id"]] == c["expected"]} for c in checks if c["id"] in r["checks"]} for g, r in det.items()}
    code_v = {}
    for g in main:
        if g in jev:
            code = gate_code.gate(ROOT / gen[g]["path"], brief, jev[g]["boxes"])
            code_v[g] = {"headline_zone": {"pass": code["headline_contrast"]["pass"]},
                         **({"layout": {"pass": code["mug_gap"]["pass"] and code["zone_free"]["pass"]}} if "mug_gap" in code else {})}

    # banner-level decisions
    ref_dec = {g: decide({k: {"pass": v} for k, v in ref[g].items()}) for g in main if g in ref}
    conf = {"jev": Counter(), "gpt": Counter()}
    for g, truth in ref_dec.items():
        if g in jev:
            code = gate_code.gate(ROOT / gen[g]["path"], brief, jev[g]["boxes"])
            v = {**jev_v[g], **{f"code_{k}": {"pass": x["pass"]} for k, x in code.items()}}
            conf["jev"][(truth, decide(v))] += 1
        if g in gpt:
            conf["gpt"][(truth, decide(gpt_v[g]))] += 1

    by_gen = defaultdict(lambda: {"n": 0, "accepted": 0, "review": 0, "seconds": [], "cost": []})
    for g in main:
        r = gen[g]
        s = by_gen[r["generator"]]
        s["n"] += 1
        d = ref_dec.get(g)
        s["accepted"] += d == "accept"
        s["review"] += d == "review"
        if r["seconds"]:
            s["seconds"].append(r["seconds"])
        if r["usage"]:
            s["cost"].append(image_cost(r["usage"]))
    for s in by_gen.values():
        sec = sorted(s.pop("seconds"))
        s["median_seconds"] = sec[len(sec) // 2] if sec else None
        cost = s.pop("cost")
        s["api_cost_per_image"] = round(sum(cost) / len(cost), 4) if cost else None

    panel_rows = rows("panel.jsonl")
    report = {
        "n_banners": len(main), "reviewed_by_human": len(reviewed & set(main)),
        "checks": {"jev": score("jev", jev_v, ref, checks, main), "gpt": score("gpt", gpt_v, ref, checks, main),
                   "detect": score("detect", det_v, ref, checks, main), "code": score("code", code_v, ref, checks, main)},
        "decisions": {k: {f"{a}->{b}": n for (a, b), n in v.items()} for k, v in conf.items()},
        "reference_decisions": dict(Counter(ref_dec.values())),
        "calibration": {"jev": calibration(jev_v, ref, main), "gpt": calibration(gpt_v, ref, main)},
        "latency": {"jev": sorted(r["latency"] for r in jev.values())[len(jev) // 2],
                    "gpt": sorted(r["latency"] for r in gpt.values())[len(gpt) // 2]},
        "cost_per_banner": {"jev": round(sum(r["cost"] for r in jev.values()) / len(jev), 6),
                            "gpt": round(sum(gpt_cost(r["usage"], "gpt-6.2-sol") for r in gpt.values()) / len(gpt), 6),
                            "panel": round(sum(gpt_cost(r["usage"], r["judge"]) for r in panel_rows) / max(1, len({r["id"] for r in panel_rows})), 5)},
        "generators": by_gen,
    }
    (DATA / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))
