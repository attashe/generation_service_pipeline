"""API prompts for the generators used in the demo."""
import json


def ideogram46(caption, seed, width, height, steps=12):
    """Ideogram 4.6 dev, caption sent verbatim (no magic prompt), as in the official template."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "ideogram_4.6_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "ideogram4", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": caption, "clip": ["2", 0]}},
        "5": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "Ideogram4Scheduler", "inputs": {"steps": steps, "width": width, "height": height, "mu": 1.25, "std": 2.25, "alpha": 0.25}},
        "7": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "8": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "9": {"class_type": "BasicGuider", "inputs": {"model": ["1", 0], "conditioning": ["4", 0]}},
        "10": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["7", 0], "guider": ["9", 0], "sampler": ["8", 0], "sigmas": ["6", 0], "latent_image": ["5", 0]}},
        "11": {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["3", 0]}},
        "12": {"class_type": "SaveImage", "inputs": {"images": ["11", 0], "filename_prefix": "demo/ideogram46"}},
    }


def ideogram_caption(brief):
    """Brief -> Ideogram 4 structured caption, bbox [y_min, x_min, y_max, x_max] on a 0-1000 grid."""
    def bbox(b):
        x1, y1, x2, y2 = b
        return [round(y1 * 1000), round(x1 * 1000), round(y2 * 1000), round(x2 * 1000)]
    elements = [{"type": "obj", "bbox": bbox(p["box"]), "desc": f"{p['description']}, handle pointing {p['handle']}, steam rising"}
                for p in brief["products"]]
    return json.dumps({
        "high_level_description": "Winter campaign banner: " + brief["scene"] + ". The middle third is calm and empty for a headline.",
        "background": "snowy winter forest at blue dusk, a snowy log across the foreground",
        "style": {"art_style": brief["style"]["description"]},
        "lighting": "golden rim light, blue dusk",
        "medium": "painting",
        "elements": elements,
    }, ensure_ascii=False)


def klein_refs(prompt, refs, seed, width, height, steps=4, cfg=1.0, unet="Flux2-Klein-9B-True-fp8.safetensors"):
    """FLUX.2 Klein 9B with reference images chained through ReferenceLatent (official edit template)."""
    p = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_8b_fp8mixed.safetensors", "type": "flux2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
    }
    pos, neg = ["4", 0], ["5", 0]
    for i, name in enumerate(refs):
        n = 10 + i * 5
        p[str(n)] = {"class_type": "LoadImage", "inputs": {"image": name}}
        p[str(n + 1)] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": [str(n), 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 1}}
        p[str(n + 2)] = {"class_type": "VAEEncode", "inputs": {"pixels": [str(n + 1), 0], "vae": ["3", 0]}}
        p[str(n + 3)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": pos, "latent": [str(n + 2), 0]}}
        p[str(n + 4)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": neg, "latent": [str(n + 2), 0]}}
        pos, neg = [str(n + 3), 0], [str(n + 4), 0]
    p.update({
        "50": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "51": {"class_type": "Flux2Scheduler", "inputs": {"steps": steps, "width": width, "height": height}},
        "52": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "53": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "54": {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": pos, "negative": neg, "cfg": cfg}},
        "55": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["52", 0], "guider": ["54", 0], "sampler": ["53", 0], "sigmas": ["51", 0], "latent_image": ["50", 0]}},
        "56": {"class_type": "VAEDecode", "inputs": {"samples": ["55", 0], "vae": ["3", 0]}},
        "57": {"class_type": "SaveImage", "inputs": {"images": ["56", 0], "filename_prefix": "demo/klein"}},
    })
    return p


def brief_prompt(brief):
    """Plain-text version of the brief for reference-based models."""
    red, blue = brief["products"]
    return (f"Wide 16:9 winter campaign banner, no text. Use the two mugs from image 1 and preserve their shapes and motifs. "
            f"Paint the scene in the style of image 2: {brief['style']['description']}. "
            f"Left third: {red['description']}, handle pointing outward to the left. "
            f"Right third: {blue['description']}, handle pointing outward to the right. "
            f"Keep the middle third quiet and empty for a headline. Scene: {brief['scene']}. No people.")


def from_template(png_prompt, seed, width, height, prefix):
    """Author's FLUX workflows (baseline and RegionAttention) taken from the PNG metadata; only seed and size change."""
    p = json.loads(json.dumps(png_prompt))
    for n in p.values():
        i = n["inputs"]
        if "noise_seed" in i:
            i["noise_seed"] = seed
        if n["class_type"] in ("EmptySD3LatentImage", "ModelSamplingFlux"):
            i["width"], i["height"] = width, height
        if n["class_type"] == "SaveImage":
            i["filename_prefix"] = prefix
    return p


def qwen21_refs(prompt, refs, seed, width, height, steps=25):
    """Qwen-Image 2.1 with reference images in the text encoder (official edit template, custom canvas size)."""
    p = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
        "5": {"class_type": "TextEncodeQwenImage21", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": 1024}},
        "6": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "7": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["6", 0],
                                                    "seed": seed, "steps": steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "demo/qwen21"}},
    }
    for i, name in enumerate(refs, 1):
        p[f"r{i}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
        p["5"]["inputs"][f"images.image_{i}"] = [f"r{i}", 0]
    return p
