"""Deterministic checks: format and headline zone readability. Mug boxes come from Jev."""
import numpy as np
from PIL import Image

MIN_CONTRAST = 3.0  # WCAG ratio for large text, white headline over the brightest 10% of the zone
MIN_GAP = 0.15      # free space between the mugs, fraction of frame width


def luminance(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def gate(path, brief, boxes=None):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    aspect = w / h
    target = brief["format"]["width"] / brief["format"]["height"]
    x1, y1, x2, y2 = brief["headline_zone"]
    zone = luminance(np.asarray(im.crop((int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))), dtype=np.float32))
    bright = float(np.percentile(zone, 90))
    contrast = 1.05 / (bright + 0.05)
    out = {
        "aspect": {"value": round(aspect, 3), "pass": abs(aspect - target) / target < 0.03},
        "headline_contrast": {"value": round(contrast, 2), "pass": contrast >= MIN_CONTRAST},
    }
    if boxes and len(boxes) == 2:
        left, right = sorted(boxes.values(), key=lambda b: b["left"])
        gap = right["left"] - left["right"]
        intrusion = max(0.0, left["right"] - x1) + max(0.0, x2 - right["left"])
        out["mug_gap"] = {"value": round(gap, 3), "pass": gap >= MIN_GAP}
        out["zone_free"] = {"value": round(intrusion, 3), "pass": intrusion < 0.10}
    return out
