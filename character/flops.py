"""Analytic compute per sheet for Qwen-Image 2.1: linear layers from the checkpoint shapes plus attention, per denoising step."""
import json, struct, sys
from collections import defaultdict
from pathlib import Path

CKPT = Path(__file__).parents[3] / "models/diffusion_models/qwen_image_2.1_bf16.safetensors"
PX_PER_TOKEN = 16  # latent /16, one token per latent pixel
REF_TOKENS = (1536 // PX_PER_TOKEN) ** 2  # reference resized to 1536 px, its K/V cached by QwenImage21Cache
TEXT_TOKENS = 600  # sheet prompt plus chat template, rough


def header(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        return json.loads(f.read(n))


def block_params(h):
    """Linear weight params per transformer block, split by stream (img vs txt), from block 0."""
    p = defaultdict(int)
    for k, v in h.items():
        if k.startswith("transformer_blocks.0.") and k.endswith(".weight") and len(v["shape"]) == 2:
            stream = "txt" if ".txt_" in k or "add_" in k else "img"
            p[stream] += v["shape"][0] * v["shape"][1]
    return p


def config(h):
    layers = 1 + max(int(k.split(".")[1]) for k in h if k.startswith("transformer_blocks."))
    dim = h["img_in.weight"]["shape"][0]
    return layers, dim


def tflops(mp, steps, h):
    layers, dim = config(h)
    p = block_params(h)
    w, hgt = mp_dims(mp)
    n_img = (w // PX_PER_TOKEN) * (hgt // PX_PER_TOKEN)
    n_all = n_img + REF_TOKENS + TEXT_TOKENS
    linear = 2 * p["img"] * n_img + 2 * p["txt"] * TEXT_TOKENS
    attn = 4 * n_img * n_all * dim  # QK^T and AV for the image queries over all keys
    return steps * layers * (linear + attn) / 1e12, {"layers": layers, "dim": dim, "img_tokens": n_img, "block_params_img": p["img"]}


def mp_dims(mp):
    """What ResolutionSelector (3:2, multiple 32) produced for the sheets."""
    return {6.0: (3072, 2048), 1.5: (1536, 1024)}[mp]


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from sheet import VARIANTS
    h = header(CKPT)
    out = {}
    for v, (mp, steps, _) in VARIANTS.items():
        t, info = tflops(mp, steps, h)
        out[v] = {"tflops": round(t), **info}
    final = out["final"]["tflops"]
    for v in out:
        out[v]["share_of_final"] = round(out[v]["tflops"] / final, 3)
    (Path(__file__).parent / "flops.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
