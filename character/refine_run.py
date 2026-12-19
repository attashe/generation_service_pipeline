"""Cascade done right: refine each v2 1.5MP preview into a 6MP final (img2img), then gate both.
python character/refine_run.py 8189 [denoise] [steps] [prompt]"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from comfy import Comfy
from sheet import refine

HERE = Path(__file__).parent
LOG = HERE / "sheets.jsonl"

if __name__ == "__main__":
    port, denoise = int(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    steps = int(sys.argv[3]) if len(sys.argv) > 3 else 25  # KSampler runs all steps over the truncated schedule, so cost scales with steps, not denoise
    prompt = sys.argv[4] if len(sys.argv) > 4 else "v2"
    seeds = range(1, 17) if prompt == "v2" else range(1, 7)  # old-prompt previews exist for seeds 1-6 only
    c = Comfy(port)
    ref = c.upload(HERE / "reference.png")
    c.clear(ref)
    done = {json.loads(l)["id"] for l in LOG.read_text().splitlines() if l.strip()}
    tag = f"{prompt}_refine{int(denoise * 100)}" + ("" if steps == 25 else f"s{steps}")
    for seed in seeds:
        gid = f"{tag}_{seed}"
        if gid in done:
            continue
        prev = c.upload(HERE / "sheets" / (f"v2_p_low_{seed}.png" if prompt == "v2" else f"p_low_{seed}.png"))
        t = time.time()
        wf = refine(ref, prev, seed, prompt, denoise)
        wf["11"]["inputs"]["steps"] = steps
        c.run(wf, HERE / "sheets" / f"{gid}.png")
        row = {"id": gid, "variant": tag, "seed": seed, "prompt": prompt, "port": port, "seconds": round(time.time() - t, 1)}
        with LOG.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(gid, row["seconds"], flush=True)
