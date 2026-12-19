"""Specialist detectors: YOLO finds mugs and people, SAM cuts each mug out, plain pixel code counts motifs."""
import numpy as np
from PIL import Image
from scipy import ndimage
from segment_anything import SamPredictor, sam_model_registry
from ultralytics import YOLO
from spec import ROOT

VESSELS = {"cup", "bowl", "vase", "wine glass"}
_models = {}


def models(device="cpu"):
    if not _models:
        _models["yolo"] = YOLO(str(ROOT / "weights/yolo11x.pt"))
        sam = sam_model_registry["vit_b"](checkpoint=str(ROOT / "weights/sam_vit_b_01ec64.pth")).to(device)
        _models["sam"] = SamPredictor(sam)
    return _models["yolo"], _models["sam"]


def cream(rgb):
    """Cream glaze: bright, low saturation, slightly warm."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    return (mx > 170) & ((mx - mn) < 80) & (r >= b)


def mug_color(rgb, mask):
    px = rgb[mask & ~cream(rgb)]
    if len(px) == 0:
        return "unknown"
    r, g, b = px.mean(0)
    return "red" if r > b * 1.2 else "blue" if b > r * 1.1 else "unknown"


def stripes(rgb, mask):
    """Count cream bands crossing the middle of the mug body."""
    ys, xs = np.nonzero(mask)
    x0, x1 = np.percentile(xs, 35), np.percentile(xs, 65)
    top, bottom = ys.min(), ys.max()
    y0, y1 = int(top + 0.12 * (bottom - top)), int(bottom - 0.08 * (bottom - top))  # skip the lit rim and the base
    rows = (cream(rgb) & mask)[y0:y1, int(x0):int(x1)].mean(1) > 0.5
    labels, n = ndimage.label(rows)
    if n == 0:
        return 0
    heights = ndimage.sum(rows, labels, range(1, n + 1))
    return int((heights >= max(2, 0.01 * (bottom - top))).sum())


def stars(rgb, mask):
    """Count cream blobs on the mug body (a star, or fragments of extra stars)."""
    body = ndimage.binary_erosion(mask, iterations=4)
    blobs = cream(rgb) & body
    labels, n = ndimage.label(blobs)
    if n == 0:
        return 0
    sizes = ndimage.sum(blobs, labels, range(1, n + 1))
    return int((sizes > mask.sum() * 0.01).sum())


def handle_side(mask):
    """The handle is a thin loop: the side with the sparser columns."""
    cols = mask.mean(0)
    xs = np.nonzero(cols)[0]
    w = xs[-1] - xs[0]
    left, right = cols[xs[0]:xs[0] + w // 4].mean(), cols[xs[-1] - w // 4:xs[-1] + 1].mean()
    return "left" if left < right else "right"


def gate(path, brief, device="cpu"):
    yolo, sam = models(device)
    im = Image.open(path).convert("RGB")
    rgb = np.asarray(im)
    h, w = rgb.shape[:2]
    det = yolo(im, conf=0.25, verbose=False, device=device)[0]
    names = det.names
    boxes = [(names[int(c)], b.tolist(), float(s)) for c, b, s in zip(det.boxes.cls, det.boxes.xyxy, det.boxes.conf)]
    vessels = [b for b in boxes if b[0] in VESSELS]
    people = [b for b in boxes if b[0] == "person"]
    sam.set_image(rgb)
    mugs = []
    for _, box, score in vessels:
        masks, q, _ = sam.predict(box=np.array(box), multimask_output=False)
        m = masks[0]
        color = mug_color(rgb, m)
        mug = {"box": [box[0] / w, box[1] / h, box[2] / w, box[3] / h], "color": color, "score": round(score, 2), "handle": handle_side(m)}
        if color == "red":
            mug["stripes"] = stripes(rgb, m)
        if color == "blue":
            mug["stars"] = stars(rgb, m)
        mugs.append(mug)
    red = [m for m in mugs if m["color"] == "red"]
    blue = [m for m in mugs if m["color"] == "blue"]
    x1, _, x2, _ = brief["headline_zone"]
    out = {
        "products_present": len(red) >= 1 and len(blue) >= 1,
        "has_extra_products": len(mugs) > 2,
        "has_people": len(people) > 0,
    }
    if red and blue:
        r, b = red[0], blue[0]
        out["layout"] = r["box"][2] <= x1 + 0.02 and b["box"][0] >= x2 - 0.02
        out["red_stripes"] = {0: "none", 1: "one", 2: "two"}.get(r["stripes"], "three or more")
        out["blue_star"] = {0: "none", 1: "one"}.get(b["stars"], "two or more")
        out["mirrored"] = b["handle"] != "left"
    return {"checks": out, "mugs": mugs, "people": len(people)}
