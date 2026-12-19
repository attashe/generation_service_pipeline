"""Character-sheet cascade: cheap previews for every seed, full 6 MP renders. Resumable.
python cascade.py 8188 p_low_fast p_low p_fast p_int8 --seeds 6     python cascade.py 8189 final --seeds 6"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from comfy import Comfy
from sheet import sheet

HERE = Path(__file__).parent
OUT = HERE / "sheets"
LOG = HERE / "sheets.jsonl"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("port", type=int)
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--prompt", default="v1")
    ap.add_argument("--suffix", default="", help="separate timing runs on another GPU, e.g. _5090")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    done = {json.loads(l)["id"] for l in LOG.read_text().splitlines()} if LOG.exists() else set()
    c = Comfy(a.port)
    ref = c.upload(HERE / "reference.png")
    for v in a.variants:
        c.clear(ref)
        for seed in range(1, a.seeds + 1):
            sid = f"{'' if a.prompt == 'v1' else a.prompt + '_'}{v}_{seed}{a.suffix}"
            if sid in done:
                continue
            dt = c.run(sheet(ref, seed, v, a.prompt), OUT / f"{sid}.png", timeout=3600)
            with LOG.open("a") as f:
                f.write(json.dumps({"id": sid, "variant": v, "seed": seed, "prompt": a.prompt, "port": a.port, "seconds": round(dt, 1)}) + "\n")
            print(sid, round(dt, 1), flush=True)
