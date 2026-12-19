"""Character sheet with Qwen-Image 2.1 (author's 6MP 16-bit workflow), plus cheaper preview variants."""
import json, sys
from pathlib import Path

SHEET_V1 = json.loads((Path(__file__).parents[1] / "comfy_workflows" / "Character_Sheet_Simple_6MP_16bit.json").read_text(encoding="utf-8"))["609:600"]["inputs"]["value"]

JOY_V1 = "2. Joy: Gentle closed-mouth smile, relaxed cheeks, open eyes (no strain/crinkles)."
assert JOY_V1 in SHEET_V1
PROMPTS = {"v1": SHEET_V1,
           "v2": SHEET_V1.replace(JOY_V1, "2. Joy: Warm natural smile, corners of the mouth clearly raised, cheeks lifted, eyes slightly narrowed.")}

VARIANTS = {
    # name: (megapixels, steps, comfy kitchen int8 attention + int8 text encoder)
    "final": (6.0, 25, False),
    "p_int8": (6.0, 25, True),
    "p_fast": (6.0, 12, False),
    "p_low": (1.5, 25, False),
    "p_low_fast": (1.5, 12, True),
}


def sheet(ref_name, seed, variant, prompt="v1"):
    mp, steps, int8 = VARIANTS[variant]
    model = ["1", 0]
    p = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors" if int8 else "qwen3vl_8b_bf16.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "LoadImage", "inputs": {"image": ref_name}},
        "5": {"class_type": "ImageResizeKJv2", "inputs": {"image": ["4", 0], "width": 1536, "height": 1536, "upscale_method": "lanczos", "keep_proportion": "total_pixels",
                                                         "pad_color": "0, 0, 0", "crop_position": "center", "divisible_by": 8, "device": "cpu"}},
        "6": {"class_type": "TextEncodeQwenImage21", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "prompt": PROMPTS[prompt], "negative_prompt": "", "resolution": 1536, "images.image_1": ["5", 0]}},
        "7": {"class_type": "ResolutionSelector", "inputs": {"aspect_ratio": "3:2 (Photo)", "megapixels": mp, "multiple": 32}},
        "8": {"class_type": "EmptyLatentImage", "inputs": {"width": ["7", 0], "height": ["7", 1], "batch_size": 1}},
    }
    if int8:
        p["9"] = {"class_type": "ModelAttentionBackend", "inputs": {"model": model, "attention": "comfy kitchen attention"}}
        model = ["9", 0]
    p.update({
        "10": {"class_type": "QwenImage21Cache", "inputs": {"model": model, "device": "auto", "dtype": "default"}},
        "11": {"class_type": "KSampler", "inputs": {"model": ["10", 0], "positive": ["6", 0], "negative": ["6", 1], "latent_image": ["8", 0], "seed": seed, "steps": steps,
                                                    "cfg": 1.0, "sampler_name": "res_2m", "scheduler": "beta", "denoise": 1.0}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}},
        "13": {"class_type": "VAEDeGrid", "inputs": {"image": ["12", 0], "enabled": True, "mode": "auto", "limit": 0.02, "skip_when_clean": True, "grid_gain": 10, "grid_view": "4x zoom"}},
        "14": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": f"demo/sheet_{variant}"}},
    })
    return p


def refine(ref_name, preview_name, seed, prompt="v2", denoise=0.5):
    """Hires pass: the accepted 1.5MP preview is upscaled to 6MP and re-noised, so the final keeps the preview's composition."""
    p = sheet(ref_name, seed, "final", prompt)
    p["15"] = {"class_type": "LoadImage", "inputs": {"image": preview_name}}
    p["16"] = {"class_type": "ImageScale", "inputs": {"image": ["15", 0], "upscale_method": "lanczos", "width": ["7", 0], "height": ["7", 1], "crop": "disabled"}}
    p["8"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["16", 0], "vae": ["3", 0]}}
    p["11"]["inputs"]["denoise"] = denoise
    p["14"]["inputs"]["filename_prefix"] = "demo/sheet_refine"
    return p
