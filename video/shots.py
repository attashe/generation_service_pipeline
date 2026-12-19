"""Mini-clip: four shots of the character, higher resolution and closer framing so the face gets enough pixels.
LTX-2.5 starts each shot from a GPT Image keyframe of the series; MiniMax H3 gets the character reference and the shot prompt.
python video/shots.py <ltx|h3> <seed,seed> <variant,variant> [megapixels] [tag]   -> video/shots/<model>_<shot>_<variant>_<seed>.mp4"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from comfy import Comfy
import run_video as rv

HERE = Path(__file__).parent
SERIES = HERE.parent / "series" / "images"
LOOK = ("a young woman with a copper-red bob and fringe, mustard knitted beanie with a white pom-pom, dark green quilted puffer jacket with a red zipper pull, "
        "cream cable-knit scarf, holding a glossy red mug with two cream stripes")
SHOTS = {
    "walk": ("a_walk_1", "Medium-wide shot. She walks slowly towards the camera along a snowy forest path at dusk, holding the red mug, her breath visible in the cold air. The camera slowly dollies back."),
    "sip": ("a_sip_1", "Medium close-up. She lifts the red mug with both hands, takes a slow sip, lowers it and smiles softly. Light snow falls. Static camera."),
    "face": ("a_face_1", "Close-up of her face. She looks up at the falling snow, blinks and breaks into a warm smile while snowflakes land on her beanie. Static camera."),
    "toast": ("a_toast_1", "Medium shot on the porch of a wooden cabin with warm window light. She raises the red mug towards the camera in a toast and laughs. Static camera."),
}
REALISM = " Photorealistic, natural motion, consistent face and outfit."


def ltx(img, shot, seed, variant, mp):
    p = rv.ltx(img, seed, variant)
    p["398:376"]["inputs"]["value"] = "Use the provided start image as the first frame. " + SHOTS[shot][1] + REALISM
    p["403"]["inputs"]["megapixels"] = mp
    return p


def h3(ref, shot, seed, variant, mp):
    p = rv.h3(ref, seed, variant)
    p["138"]["inputs"]["value"] = "Use <Picture 1> as the character reference: " + LOOK + ". " + SHOTS[shot][1] + REALISM
    p["115"]["inputs"]["megapixels"] = {"preview": mp / 3, "final": mp}[variant]
    return p


if __name__ == "__main__":
    model, seeds, variants = sys.argv[1], [int(s) for s in sys.argv[2].split(",")], sys.argv[3].split(",")
    mp = float(sys.argv[4]) if len(sys.argv) > 4 else 1.4
    tag = sys.argv[5] if len(sys.argv) > 5 else ""  # e.g. _2mp, keeps runs at another resolution apart
    c = Comfy(8188 if model == "ltx" else 8189)
    ref = c.upload(rv.REF)
    keys = {s: c.upload(SERIES / f"{k}.png") for s, (k, _) in SHOTS.items()}
    out = HERE / "shots"
    out.mkdir(exist_ok=True)
    log = HERE / "shots.jsonl"
    done = {json.loads(l)["id"] for l in log.read_text().splitlines()} if log.exists() else set()
    for variant in variants:
        c.clear(ref)
        for shot in SHOTS:
            for seed in seeds:
                vid = f"{model}_{shot}_{variant}_{seed}{tag}"
                if vid in done:
                    continue
                if model == "ltx":
                    c.clear(ref)  # free VRAM before every LTX run: memory creeps up across runs on the 24 GB card
                wf = ltx(keys[shot], shot, seed, variant, mp) if model == "ltx" else h3(ref, shot, seed, variant, mp)
                dt = c.run(wf, out / f"{vid}.mp4", timeout=3600)
                with log.open("a") as f:
                    f.write(json.dumps({"id": vid, "model": model, "shot": shot, "variant": variant, "seed": seed, "mp": mp, "seconds": round(dt, 1)}) + "\n")
                print(vid, round(dt, 1), flush=True)
