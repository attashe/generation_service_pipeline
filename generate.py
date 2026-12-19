"""Generate the banner set. Resumable: python generate.py flux_base flux_regions --n 20"""
import argparse, base64, hashlib, json, os, threading, time
from pathlib import Path
import requests
from comfy import Comfy, workflow_from_png
from spec import load_brief, ROOT
import workflows as wf

DATA = ROOT / "data"
IMAGES = DATA / "images"
LOG = DATA / "gen.jsonl"
W, H = 1344, 768
GENERATORS = {
    # name: (where, needs references)
    "flux_base": (8188, False),
    "flux_regions": (8188, False),
    "ideogram46": (8188, False),
    "qwen21": (8188, True),
    "klein9b": (8189, True),
    "gpt_image": ("openai", True),
}
lock = threading.Lock()


def log(row):
    with lock, LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def done():
    if not LOG.exists():
        return set()
    return {json.loads(l)["id"] for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()}


def comfy_prompt(name, seed, brief, refs):
    if name == "flux_base":
        return wf.from_template(workflow_from_png(ROOT / "templates/flux_baseline.png"), seed, W, H, "demo/flux_base")
    if name == "flux_regions":
        return wf.from_template(workflow_from_png(ROOT / "templates/flux_regions.png"), seed, W, H, "demo/flux_regions")
    if name == "ideogram46":
        return wf.ideogram46(wf.ideogram_caption(brief), seed, W, H)
    text = wf.brief_prompt(brief)
    if name == "qwen21":
        return wf.qwen21_refs(text.replace("image 1", "<image1>").replace("image 2", "<image2>"), refs, seed, W, H)
    return wf.klein_refs(text, refs, seed, W, H)


def gpt_image(brief, out):
    paths = [ROOT / brief["products"][0]["ref"], ROOT / brief["style"]["ref"]]
    files = [("image[]", (p.name, p.read_bytes(), "image/png")) for p in paths]
    r = requests.post("https://api.openai.com/v1/images/edits", timeout=600, files=files,
                      headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
                      data={"model": "gpt-image-2.6-sunburst", "prompt": wf.brief_prompt(brief), "size": "1536x864", "quality": "medium"})
    r.raise_for_status()
    j = r.json()
    out.write_bytes(base64.b64decode(j["data"][0]["b64_json"]))
    return j["usage"]


def worker(names, n, brief):
    have = done()
    for name in names:
        where, needs_refs = GENERATORS[name]
        if where != "openai":
            c = Comfy(where)
            refs = [c.upload(ROOT / brief["products"][0]["ref"]), c.upload(ROOT / brief["style"]["ref"])] if needs_refs else []
        for i in range(n):
            seed = 1000 + i
            gid = f"{name}_{seed}"
            if gid in have:
                continue
            out = IMAGES / f"{gid}.png"
            t = time.time()
            try:
                usage = gpt_image(brief, out) if where == "openai" else None
                if where != "openai":
                    c.run(comfy_prompt(name, seed, brief, refs), out)
            except Exception as e:
                print("FAIL", gid, str(e)[:300])
                continue
            dt = time.time() - t
            log({"id": gid, "generator": name, "seed": seed, "where": where, "seconds": round(dt, 2), "usage": usage,
                 "path": out.relative_to(ROOT).as_posix(), "ref": brief["products"][0]["ref"],
                 "shuffle": hashlib.md5(gid.encode()).hexdigest()})
            print(gid, round(dt, 1), "s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("generators", nargs="+", choices=list(GENERATORS))
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    IMAGES.mkdir(parents=True, exist_ok=True)
    brief = load_brief()
    queues = {}
    for g in a.generators:
        queues.setdefault(GENERATORS[g][0], []).append(g)
    threads = [threading.Thread(target=worker, args=(q, a.n, brief)) for q in queues.values()]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
