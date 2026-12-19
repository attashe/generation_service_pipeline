"""Routed gate: each check goes to the cheapest tier that handles it well; compare with a single VLM. Writes data/routing.json."""
import json, time
from collections import Counter
from spec import ROOT, checklist, decide, load_brief
from report import rows, reference, gpt_cost, DATA
import gate_detect

ROUTE = {"products_present": "detect", "has_people": "detect", "has_extra_products": "detect", "layout": "detect",
         "red_stripes": "jev", "blue_star": "jev", "blue_handle": "jev", "has_text": "jev", "malformed": "jev",
         "headline_zone": "code"}


def summary(conf, n):
    bad_acc = sum(v for (t, d), v in conf.items() if t == "reject" and d == "accept")
    good_rej = sum(v for (t, d), v in conf.items() if t == "accept" and d == "reject")
    review = sum(v for (t, d), v in conf.items() if d == "review")
    exact = sum(v for (t, d), v in conf.items() if t == d)
    return {"n": n, "bad_accepted": bad_acc, "good_rejected": good_rej, "to_review": review, "exact": exact,
            "confusion": {f"{t}->{d}": v for (t, d), v in sorted(conf.items())}}


if __name__ == "__main__":
    brief, checks = load_brief(), checklist(load_brief())
    gen = {r["id"]: r for r in rows("gen.jsonl")}
    main = [g for g, r in gen.items() if not r["generator"].startswith("article1")]
    ref, _ = reference(checks)
    jev = {r["id"]: r for r in rows("checks_jev.jsonl")}
    gpt = {r["id"]: r for r in rows("checks_gpt.jsonl")}
    det = {r["id"]: r for r in rows("checks_detect.jsonl")}
    code = {r["id"]: r["checks"] for r in rows("checks_code.jsonl")}
    expected = {c["id"]: c["expected"] for c in checks}
    ref_dec = {g: decide({k: {"pass": v} for k, v in ref[g].items()}) for g in main if g in ref}

    conf = {"routed": Counter(), "gpt": Counter(), "jev_code": Counter()}
    for g, truth in ref_dec.items():
        v = {}
        for k, tier in ROUTE.items():
            if tier == "detect":
                v[k] = {"pass": det[g]["checks"][k] == expected[k]}
            elif tier == "jev":
                v[k] = jev[g]["checks"][k]
            else:
                v[k] = {"pass": code[g]["headline_contrast"]["pass"]}
        v["code_aspect"] = {"pass": code[g]["aspect"]["pass"]}
        conf["routed"][(truth, decide(v))] += 1
        conf["gpt"][(truth, decide(gpt[g]["checks"]))] += 1
        conf["jev_code"][(truth, decide({**jev[g]["checks"], **{f"code_{k}": {"pass": x["pass"]} for k, x in code[g].items()}}))] += 1

    # detector latency on CPU (YOLO11x + SAM vit_b), a few banners
    t = time.time()
    sample = main[:5]
    for g in sample:
        gate_detect.gate(ROOT / gen[g]["path"], brief)
    det_s = (time.time() - t) / len(sample)

    jev_cost = sum(r["cost"] for r in jev.values()) / len(jev)
    gpt_c = sum(gpt_cost(r["usage"], "gpt-6.2-sol") for r in gpt.values()) / len(gpt)
    out = {"reference": dict(Counter(ref_dec.values())),
           "routed": {**summary(conf["routed"], len(ref_dec)), "api_cost_per_banner": round(jev_cost, 6),
                      "seconds_per_banner": round(det_s + sorted(r["latency"] for r in jev.values())[len(jev) // 2], 2), "detector_cpu_seconds": round(det_s, 2)},
           "jev_code": {**summary(conf["jev_code"], len(ref_dec)), "api_cost_per_banner": round(jev_cost, 6)},
           "gpt": {**summary(conf["gpt"], len(ref_dec)), "api_cost_per_banner": round(gpt_c, 6),
                   "seconds_per_banner": round(sorted(r["latency"] for r in gpt.values())[len(gpt) // 2], 2)}}
    (DATA / "routing.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
