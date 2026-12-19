"""How to ask a decision model about identity: three phrasings to Jev vs AuraFace cosine, on labelled pairs.
python face_eval.py   -> data/face_eval.jsonl (cached per item) and a summary"""
import io, json, os, sys, time, uuid
from pathlib import Path
import requests
from PIL import Image
import face

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "face_eval.jsonl"
URL = "https://api.typesafe.ai/v1/systemone"
QUESTIONS = {
    "mixed": "IMAGE shows the same woman as the REFERENCE (face, copper bob with fringe, beanie).",
    "face_only": "Judge only facial features (face shape, eyes, nose, mouth, eyebrows, freckles) and ignore clothing, hat, hairstyle, pose, expression and background. "
                 "The person in IMAGE is the same individual as the person in REFERENCE.",
    "outfit": "The person in IMAGE wears the same beanie, jacket and scarf as the person in REFERENCE.",
}


def jpeg(im, side=1024):
    im = im.convert("RGB")
    im.thumbnail((side, side))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return b.getvalue()


def ask(ref, img):
    ids = {"REFERENCE": str(uuid.uuid4()), "IMAGE": str(uuid.uuid4())}
    req = {"model": "jev-1.16.0", "state": ["REFERENCE:", ids["REFERENCE"], "IMAGE:", ids["IMAGE"]],
           "questions": {k: {"type": "noul", "instructions": q} for k, q in QUESTIONS.items()},
           "assets": {v: {"type": "image", "part": k.lower()} for k, v in ids.items()}}
    files = {"request": (None, json.dumps(req), "application/json"), "reference": ("r.jpg", jpeg(ref), "image/jpeg"), "image": ("i.jpg", jpeg(img), "image/jpeg")}
    t = time.time()
    r = requests.post(URL, files=files, timeout=120, headers={"Authorization": "Bearer " + os.environ["TYPESAFE_API_KEY"], "TypeSafe-Danger-Zone-Images": "true"})
    r.raise_for_status()
    body = r.json()
    return {k: round(body["answers"][k]["noul"], 3) for k in QUESTIONS}, round(time.time() - t, 2), body["usage"]["input_tokens"]


def items():
    """(id, image, same_person, same_outfit, group)"""
    ser = ROOT / "series" / "images"
    for p in sorted(ser.glob("*.png")):
        n = p.stem
        if n.startswith("a_"):
            yield n, Image.open(p), True, True, "series: same woman"
        elif n.startswith("l_"):
            yield n, Image.open(p), False, True, "series: lookalike, same outfit"
        elif n.startswith("h_"):
            yield n, Image.open(p), False, True, "series: same hair and outfit, different face"
        elif n.startswith(("b_", "c_")):
            yield n, Image.open(p), False, False, "series: other person"
    for c in sorted((ROOT / "character" / "candidates").glob("*.png")):
        if c.stem != "gpt_image_1":
            yield "cand_" + c.stem, Image.open(c), None, True, "reference candidates"
    for s in range(1, 17):
        im = Image.open(ROOT / "character" / "sheets" / f"v2_final_{s}.png").convert("RGB")
        w, h = im.size
        for i in range(4):
            yield f"sheet_{s}_p{i + 1}", im.crop((0, h * i // 4, int(w * 0.2), h * (i + 1) // 4)), True, True, "sheet portraits"


if __name__ == "__main__":
    ref = Image.open(ROOT / "character" / "reference.png")
    done = {json.loads(l)["id"] for l in OUT.read_text().splitlines()} if OUT.exists() else set()
    for gid, im, same, outfit, group in items():
        if gid in done:
            continue
        jev, dt, tok = ask(ref, im)
        e, _ = face.embed(im)
        row = {"id": gid, "group": group, "same_person": same, "same_outfit": outfit, "jev": jev, "latency": dt, "tokens": tok,
               "auraface": None if e is None else round(float(e @ face.embed(ref)[0]), 4)}
        with OUT.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(gid, group, jev, row["auraface"], flush=True)
