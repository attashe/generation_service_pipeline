"""Jev gate for a character sheet: code crops the panels from the known layout, Jev answers per-panel questions."""
import io, json, os, sys, time, uuid
from pathlib import Path
import requests
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from spec_char import TRAITS

URL = "https://api.typesafe.ai/v1/systemone"
OUTFIT = ["hair", "beanie", "jacket", "scarf", "boots"]
VIEWS = ["front", "side", "back"]
EXPRESSIONS = ["neutral", "joy", "anger", "sorrow"]
BACK_HIDDEN = ("hair", "scarf")  # the hood covers them from behind


def panels(path):
    """Left 20%: four stacked portraits. Right 80%: front, side and back figures."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    out = {f"portrait_{i + 1}": im.crop((0, h * i // 4, int(w * 0.2), h * (i + 1) // 4)) for i in range(4)}
    for i, v in enumerate(VIEWS):
        out[v] = im.crop((int(w * (0.2 + 0.8 * i / 3)), 0, int(w * (0.2 + 0.8 * (i + 1) / 3)), h))
    return im, out


def jpeg(im, lo=320, hi=1280):
    im = im.copy()
    s = max(lo / min(im.size), 1.0)
    if s > 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    im.thumbnail((hi, hi))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return b.getvalue()


def questions():
    q = {"layout": {"type": "noul", "instructions": "The SHEET shows exactly four head-and-shoulders portraits in a left column and three full-body figures (front, side, back) on the right, on a plain light background."},
         "text": {"type": "noul", "instructions": "The SHEET contains text, labels, numbers, frames or a watermark."},
         "extra_people": {"type": "noul", "instructions": "The SHEET shows a person who is not the character from the REFERENCE, or more than seven figures in total."}}
    for v in VIEWS:
        q[f"{v}_view"] = {"type": "choice", "instructions": f"Which view of the character does the {v.upper()} panel show?",
                          "criteria": {"front": None, "side profile": None, "back": None, "no full figure": None}}
        for t in OUTFIT:
            if not (v == "back" and t in BACK_HIDDEN):
                q[f"{v}_{t}"] = {"type": "noul", "instructions": f"In the {v.upper()} panel: {TRAITS[t][0]} (as in the REFERENCE)"}
        q[f"{v}_anatomy"] = {"type": "noul", "instructions": f"In the {v.upper()} panel the body, hands or feet are malformed (extra, missing or fused parts)."}
    for i, e in enumerate(EXPRESSIONS, 1):
        q[f"portrait_{i}_same"] = {"type": "noul", "instructions": f"PORTRAIT_{i} shows the same woman as the REFERENCE (face, copper bob with fringe, beanie)."}
        q[f"portrait_{i}_expr"] = {"type": "choice", "instructions": f"Which facial expression does PORTRAIT_{i} show?",
                                   "criteria": {x: None for x in EXPRESSIONS}}
        q[f"portrait_{i}_face"] = {"type": "noul", "instructions": f"The face in PORTRAIT_{i} is distorted, noisy or blotchy."}
    return q


EXPECTED = {"layout": True, "text": False, "extra_people": False,
            **{f"{v}_view": {"front": "front", "side": "side profile", "back": "back"}[v] for v in VIEWS},
            **{f"{v}_{t}": True for v in VIEWS for t in OUTFIT if not (v == "back" and t in BACK_HIDDEN)},
            **{f"{v}_anatomy": False for v in VIEWS},
            **{f"portrait_{i}_same": True for i in range(1, 5)},
            **{f"portrait_{i}_expr": e for i, e in enumerate(EXPRESSIONS, 1)},
            **{f"portrait_{i}_face": False for i in range(1, 5)}}


def gate(path, ref):
    sheet, crops = panels(path)
    names = {"REFERENCE": Image.open(ref).convert("RGB"), "SHEET": sheet, **{k.upper(): v for k, v in crops.items()}}
    ids = {k: str(uuid.uuid4()) for k in names}
    state = []
    for k in names:
        state += [f"{k}:", ids[k]]
    req = {"model": "jev-1.16.0", "state": state, "questions": questions(),
           "assets": {ids[k]: {"type": "image", "part": k.lower()} for k in names}}
    files = {"request": (None, json.dumps(req), "application/json"), **{k.lower(): (k.lower() + ".jpg", jpeg(v), "image/jpeg") for k, v in names.items()}}
    t = time.time()
    r = requests.post(URL, files=files, timeout=120, headers={"Authorization": "Bearer " + os.environ["TYPESAFE_API_KEY"], "TypeSafe-Danger-Zone-Images": "true"})
    r.raise_for_status()
    ans = r.json()["answers"]
    checks = {}
    for k, want in EXPECTED.items():
        a = ans[k]
        if a["type"] == "noul":
            p_ok = a["noul"] if want else 1 - a["noul"]
        else:
            p_ok = a["probabilities"][want]
        checks[k] = round(p_ok, 3)
    score = sum(checks.values()) / len(checks)
    fails = [k for k, p in checks.items() if p < 0.3]
    unsure = [k for k, p in checks.items() if 0.3 <= p < 0.7]
    return {"score": round(score, 4), "fails": fails, "unsure": unsure, "checks": checks, "latency": round(time.time() - t, 2),
            "tokens": r.json()["usage"]["input_tokens"]}


if __name__ == "__main__":
    print(json.dumps(gate(sys.argv[1], sys.argv[2]), indent=1))
