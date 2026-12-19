"""Image/reference-to-video runs on LTX-2.5 (8188) and MiniMax H3 (8189) from the converted templates. Log in video/runs.jsonl.
python run_video.py ltx <seed> <variant>     variant: final (two stages, 0.9 MP) | preview (stage 1 only, half size)"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from comfy import Comfy

HERE = Path(__file__).parent
REF = HERE.parent / "character" / "reference.png"
PROMPT = ("Use the provided start image as the first frame. The young woman in the mustard beanie and green puffer jacket raises the red mug with two cream stripes, "
          "takes a slow sip, lowers it and smiles, then turns her head to look at the snowy forest on her left. Light snow falls. Static camera, her whole body stays in frame, "
          "photorealistic, natural motion.")


def ltx(ref_name, seed, variant, seconds=5):
    p = json.loads((HERE / "api_ltx25_i2v.json").read_text())
    for k in ("398:380", "398:381"):  # prompt enhancer is switched off in the template; drop it so it is not validated
        p.pop(k)
    p["398:382"]["inputs"].pop("on_true")
    p["395"]["inputs"]["image"] = ref_name
    p["398:366"]["inputs"]["batch_size"] = 1  # template widget values shift past a link-only input
    p["398:351"]["inputs"].update({"resize_type": "scale longer dimension", "resize_type.longer_size": 1536})
    p["403"]["inputs"].update({"aspect_ratio": "2:3 (Portrait Photo)", "megapixels": 0.9})
    p["398:376"]["inputs"]["value"] = PROMPT
    p["398:362"]["inputs"]["value"] = seconds
    p["398:339"]["inputs"]["noise_seed"] = seed
    p["398:338"]["inputs"]["noise_seed"] = seed
    p["75"]["inputs"]["filename_prefix"] = f"demo/ltx_{variant}"
    if variant == "preview":
        # decode the stage-1 latent at half size: skip the x2 upsampler and the 3-step refine
        p["398:374"]["inputs"]["samples"] = ["398:367", 0]
        p["398:358"]["inputs"]["samples"] = ["398:367", 1]
        for k in ("398:348", "398:349", "398:340", "398:396", "398:391", "398:341", "398:368", "398:369", "398:338", "398:371"):
            p.pop(k)
    return p


H3_PROMPT = ("Use <Picture 1> as the character reference. The young woman with a copper-red bob, mustard beanie with white pom-pom, dark green puffer jacket with a red zipper pull "
             "and cream cable-knit scarf stands in snow at blue dusk at the edge of a winter forest, holding a red mug with two thin cream stripes. She raises the mug, takes a slow sip, "
             "lowers it and smiles, then turns her head to look at the forest on her left. Light snow falls. Static camera, full body in frame, photorealistic, natural motion.")


def h3(ref_name, seed, variant, seconds=5):
    p = json.loads((HERE / "api_h3_r2v.json").read_text())
    p.pop("139")
    p["136"]["inputs"].pop("ref_images.ref_image_1")
    p["137"]["inputs"]["image"] = ref_name
    p["138"]["inputs"]["value"] = H3_PROMPT
    p["127"]["inputs"]["unet_name"] = "Minimax-h3_Singularity_ref2va_v2_int8.safetensors"
    p["128"]["inputs"]["clip_name"] = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"
    p["119"]["inputs"]["vae_name"] = "minimax_h3_video_vae_fp16.safetensors"
    p["145"]["inputs"]["lora_name"] = "MiniMaxH3/minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"
    p["146"]["inputs"]["value"] = True
    p["144"]["inputs"]["value"] = 8
    p["132"]["inputs"]["value"] = seconds
    p["129"]["inputs"]["noise_seed"] = seed
    p["115"]["inputs"].update({"aspect_ratio": "2:3 (Portrait Photo)", "megapixels": {"preview": 0.2, "final": 0.6}[variant]})
    p["92"]["inputs"]["filename_prefix"] = f"demo/h3_{variant}"
    return p


if __name__ == "__main__":
    # python run_video.py <ltx|h3> <first_seed> <last_seed> <variant> [<variant> ...]; one Clear_All per variant switch
    model, first, last, variants = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    c = Comfy(8188 if model == "ltx" else 8189)
    ref = c.upload(REF)
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    log = HERE / "runs.jsonl"
    done = {json.loads(l)["id"] for l in log.read_text().splitlines()} if log.exists() else set()
    for variant in variants:
        c.clear(ref)
        for seed in range(first, last + 1):
            vid = f"{model}_{variant}_{seed}"
            if vid in done:
                continue
            dt = c.run((ltx if model == "ltx" else h3)(ref, seed, variant), out / f"{vid}.mp4", timeout=3600)
            with log.open("a") as f:
                f.write(json.dumps({"id": vid, "model": model, "variant": variant, "seed": seed, "seconds": round(dt, 1)}) + "\n")
            print(vid, round(dt, 1), flush=True)
